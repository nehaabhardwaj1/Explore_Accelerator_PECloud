#!/usr/bin/env bash
#
# deploy.sh — build and deploy the Explore Accelerator to SAP BTP Kyma.
#
# No local Docker needed. The image is built inside the cluster by kaniko and
# pushed to the Kyma Docker Registry module, which the cluster then pulls from.
#
#   Usage:  bash k8s/deploy.sh
#
#   Run it from the repo root, with a Kyma kubeconfig active:
#     export KUBECONFIG=~/.kube/kyma-config.yaml
#
# Prerequisites, checked below and reported if missing:
#   - kubectl on PATH, with a working cluster login
#   - the Docker Registry module enabled in the Kyma dashboard
#   - the aicore-credentials secret created (see k8s/README.md)
#
set -euo pipefail

# Deploys alongside llm-gateway, brain and the other agents, which is also where
# the shared aicore-key secret lives.
NS=${NS:-s4pc}
APP=explore-accelerator
BUILD_POD="build-${APP}"
KANIKO_IMAGE="gcr.io/kaniko-project/executor:debug"
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORK="$(mktemp -d)"

cleanup() {
  # The build pod is deleted whether the build worked or not, so a failed run
  # never leaves a pod holding cluster resources.
  kubectl -n "$NS" delete pod "$BUILD_POD" --ignore-not-found --wait=false >/dev/null 2>&1 || true
  rm -rf "$WORK"
}
trap cleanup EXIT

say() { printf '\n\033[1m==> %s\033[0m\n' "$*"; }
die() { printf '\n\033[31mERROR: %s\033[0m\n' "$*" >&2; exit 1; }

# ─────────────────────────────────────────────────────────────────────────────
say "1/8  Preflight"

command -v kubectl >/dev/null 2>&1 || die "kubectl not found on PATH.
       It is installed at 'C:\\Program Files\\WinGet\\Links\\kubectl.exe'.
       Open a NEW terminal so PATH picks it up, then re-run."

kubectl version --request-timeout=30s >/dev/null 2>&1 \
  || die "Cannot reach the cluster. Check KUBECONFIG is set and that the
       browser sign-in completed:  kubectl cluster-info"

cd "$REPO_ROOT"
git rev-parse --verify HEAD >/dev/null 2>&1 || die "Not a git repository."

# git archive packages COMMITTED files only — anything uncommitted will not be
# in the image. Warn loudly rather than silently shipping stale code.
if ! git diff-index --quiet HEAD -- 2>/dev/null; then
  printf '\033[33mWARNING: you have uncommitted changes. They will NOT be in the image.\033[0m\n'
  git status --short
  read -r -p "Continue with the last commit anyway? [y/N] " ans
  [[ "$ans" == "y" || "$ans" == "Y" ]] || die "Aborted. Commit your changes first."
fi
echo "Building from commit: $(git rev-parse --short HEAD) $(git log -1 --pretty=%s)"

# ─────────────────────────────────────────────────────────────────────────────
say "2/8  Reading the Docker Registry module"

kubectl get dockerregistry default -n docker-registry >/dev/null 2>&1 \
  || die "Docker Registry module not installed.
       Kyma dashboard -> Cluster Details -> Modules -> Add -> docker-registry
       Then wait for it to report Ready and re-run."

STATE=$(kubectl get dockerregistry default -n docker-registry -o jsonpath='{.status.state}')
[ "$STATE" = "Ready" ] || die "Docker Registry module state is '$STATE', not Ready."

# Both addresses are assigned per cluster — the node pull port in particular is
# not fixed, so they are read here rather than hardcoded anywhere.
#
# Newer module versions nest these under status.internalAccess; older ones put
# them directly on status. Try both rather than pinning to one shape.
reg_addr() {
  kubectl get dockerregistry default -n docker-registry \
    -o jsonpath="{.status.internalAccess.$1}{.status.$1}" 2>/dev/null
}
PUSH_ADDR=$(reg_addr pushAddress)
PULL_ADDR=$(reg_addr pullAddress)
[ -n "$PUSH_ADDR" ] && [ -n "$PULL_ADDR" ] || die "Registry addresses missing from the DockerRegistry status.
       Inspect it with:  kubectl get dockerregistry default -n docker-registry -o yaml"
echo "push: $PUSH_ADDR"
echo "pull: $PULL_ADDR"

# ─────────────────────────────────────────────────────────────────────────────
say "3/8  Namespace"

# s4pc already exists and carries istio-injection. Only create one if the target
# namespace is missing, which happens when NS is overridden to something new.
if kubectl get ns "$NS" >/dev/null 2>&1; then
  INJ=$(kubectl get ns "$NS" -o jsonpath='{.metadata.labels.istio-injection}')
  echo "namespace $NS exists (istio-injection=${INJ:-none})"
  [ "$INJ" = "enabled" ] || printf '\033[33mWARNING: istio-injection is not enabled — the APIRule cannot route to the pod.\033[0m\n'
else
  sed "s|name: explore-accelerator|name: $NS|" k8s/namespace.yaml | kubectl apply -f -
fi

# ─────────────────────────────────────────────────────────────────────────────
say "4/8  Registry credentials for kaniko"

# The module creates dockerregistry-config in every namespace. Its key layout is
# not documented, so handle both shapes and normalise to a config.json that
# kaniko reads from /kaniko/.docker.
kubectl -n "$NS" get secret dockerregistry-config >/dev/null 2>&1 \
  || die "Secret 'dockerregistry-config' not found in namespace $NS.
       The Docker Registry module should create it automatically — check the
       module is Ready, then re-run."

SECRET_KEYS=$(kubectl -n "$NS" get secret dockerregistry-config \
  -o go-template='{{range $k, $v := .data}}{{$k}}{{"\n"}}{{end}}')

if grep -qx '\.dockerconfigjson' <<<"$SECRET_KEYS"; then
  kubectl -n "$NS" get secret dockerregistry-config \
    -o jsonpath='{.data.\.dockerconfigjson}' | base64 -d > "$WORK/config.json"
elif grep -qx 'username' <<<"$SECRET_KEYS" && grep -qx 'password' <<<"$SECRET_KEYS"; then
  U=$(kubectl -n "$NS" get secret dockerregistry-config -o jsonpath='{.data.username}' | base64 -d)
  P=$(kubectl -n "$NS" get secret dockerregistry-config -o jsonpath='{.data.password}' | base64 -d)
  AUTH=$(printf '%s:%s' "$U" "$P" | base64 -w0 2>/dev/null || printf '%s:%s' "$U" "$P" | base64)
  printf '{"auths":{"%s":{"auth":"%s"}}}' "$PUSH_ADDR" "$AUTH" > "$WORK/config.json"
else
  die "Unrecognised dockerregistry-config layout. Keys found:
$SECRET_KEYS"
fi

kubectl -n "$NS" create secret generic kaniko-docker-config \
  --from-file=config.json="$WORK/config.json" \
  --dry-run=client -o yaml | kubectl apply -f -

# ─────────────────────────────────────────────────────────────────────────────
say "5/8  Packaging the build context"

# Committed files only. .dockerignore still applies — kaniko honours it — so the
# chrome-extension zip, batch files and k8s manifests stay out of the image.
git archive --format=tar HEAD -o "$WORK/context.tar"
echo "context: $(du -h "$WORK/context.tar" | cut -f1)"

# ─────────────────────────────────────────────────────────────────────────────
say "6/8  Building and pushing the images"

# One pod per image, deliberately. Kaniko unpacks the base image over the
# container's own filesystem, so /workspace does not survive a build — a second
# build in the same pod fails with 'chdir to cwd ("/workspace")'. A fresh pod per
# image is the supported way to build more than one.
build_image() {
  local dockerfile="$1" tag="$2"
  echo
  echo "--- ${tag}  (${dockerfile}) ---"

  kubectl -n "$NS" delete pod "$BUILD_POD" --ignore-not-found --wait=true >/dev/null 2>&1 || true

  # The :debug tag is required: it ships busybox, so the shell and tar below
  # exist. The plain executor image is distroless and has neither. The Istio
  # sidecar is disabled — it would intercept the registry push and keep the pod
  # from ever terminating cleanly.
  kubectl -n "$NS" apply -f - <<EOF
apiVersion: v1
kind: Pod
metadata:
  name: $BUILD_POD
  annotations:
    sidecar.istio.io/inject: "false"
spec:
  restartPolicy: Never
  containers:
    - name: kaniko
      image: $KANIKO_IMAGE
      command: ["/busybox/sh", "-c", "mkdir -p /workspace && sleep 3600"]
      volumeMounts:
        - name: docker-config
          mountPath: /kaniko/.docker
      resources:
        requests: {cpu: 500m, memory: 1Gi}
        limits:   {cpu: "2",  memory: 4Gi}
  volumes:
    - name: docker-config
      secret:
        secretName: kaniko-docker-config
EOF

  kubectl -n "$NS" wait --for=condition=Ready "pod/$BUILD_POD" --timeout=300s \
    || die "Build pod never became ready. Inspect it:
       kubectl -n $NS describe pod $BUILD_POD"

  # The tar is streamed through exec rather than `kubectl cp`. On Windows, cp is
  # given a path like C:/Users/... and reads the drive colon as the pod:path
  # separator — "one of src or dest must be a local file specification". Piping
  # avoids local paths altogether and behaves the same on every platform.
  #
  # MSYS_NO_PATHCONV/MSYS2_ARG_CONV_EXCL stop Git Bash rewriting the paths meant
  # for INSIDE the container: without them /busybox/sh is handed to kubectl as
  # C:/Users/.../Git/busybox/sh. Set per command, not globally, because the local
  # paths elsewhere in this script do need the conversion. The input redirect is
  # handled by the shell, so it is unaffected.
  MSYS_NO_PATHCONV=1 MSYS2_ARG_CONV_EXCL='*' \
  kubectl -n "$NS" exec -i "$BUILD_POD" -- /busybox/sh -c \
    "tar -xf - -C /workspace && ls /workspace/${dockerfile}" < "$WORK/context.tar"

  # The in-cluster registry is plain HTTP on :5000, so TLS is waived — but only
  # for that host. The base image still comes from Docker Hub over verified TLS.
  # No --cleanup: it wipes the filesystem the build is running from.
  MSYS_NO_PATHCONV=1 MSYS2_ARG_CONV_EXCL='*' \
  kubectl -n "$NS" exec "$BUILD_POD" -- /kaniko/executor \
    --context=dir:///workspace \
    --dockerfile="/workspace/${dockerfile}" \
    --destination="${PUSH_ADDR}/${tag}:latest" \
    --insecure-registry="${PUSH_ADDR}" \
    --skip-tls-verify-registry="${PUSH_ADDR}" \
    --single-snapshot
}

build_image Dockerfile           "${APP}"
build_image Dockerfile.approuter "${APP}-approuter"

# ─────────────────────────────────────────────────────────────────────────────
say "7/8  Images pushed"
echo "  ${PUSH_ADDR}/${APP}:latest"
echo "  ${PUSH_ADDR}/${APP}-approuter:latest"

# ─────────────────────────────────────────────────────────────────────────────
say "8/8  Deploying"

if ! kubectl -n "$NS" get secret aicore-key >/dev/null 2>&1; then
  printf '\033[33mWARNING: secret "aicore-key" is missing — the app will start but every\033[0m\n'
  printf '\033[33m         KDD generation will fail. See k8s/README.md.\033[0m\n'
fi

# The pull address carries a per-cluster port, so the manifest keeps a
# placeholder and it is substituted here.
# XSUAA first: the approuter will not start without its binding secret.
sed "s|namespace: s4pc|namespace: $NS|" k8s/xsuaa.yaml | kubectl apply -f -
echo "waiting for the XSUAA binding secret…"
for _ in $(seq 1 60); do
  kubectl -n "$NS" get secret explore-accelerator-xsuaa-binding >/dev/null 2>&1 && break
  sleep 5
done
kubectl -n "$NS" get secret explore-accelerator-xsuaa-binding >/dev/null 2>&1 \
  || die "XSUAA binding secret never appeared after 5 minutes. Check it with:
       kubectl -n $NS get serviceinstance,servicebinding | grep explore-accelerator"

sed "s|__PULL_ADDR__|${PULL_ADDR}|g" k8s/deployment.yaml | kubectl apply -f -
sed -e "s|__PULL_ADDR__|${PULL_ADDR}|g" -e "s|namespace: s4pc|namespace: $NS|" \
  k8s/approuter.yaml | kubectl apply -f -
kubectl apply -f k8s/apirule.yaml
# Required: the namespace has a default-deny-ingress policy, so without these the
# pods are healthy and the APIRule Ready, yet every request times out.
sed "s|namespace: s4pc|namespace: $NS|" k8s/networkpolicy.yaml | kubectl apply -f -

# The tag does not change between builds, so force a fresh pull.
kubectl -n "$NS" rollout restart deployment/"$APP" deployment/"${APP}-approuter"
kubectl -n "$NS" rollout status  deployment/"$APP"              --timeout=600s
kubectl -n "$NS" rollout status  deployment/"${APP}-approuter"  --timeout=600s

# The APIRule host is fully qualified, matching the other rules on this cluster.
HOST=$(kubectl -n "$NS" get apirule "$APP" -o jsonpath='{.spec.hosts[0]}' 2>/dev/null || true)
STATE=$(kubectl -n "$NS" get apirule "$APP" -o jsonpath='{.status.state}' 2>/dev/null || true)

say "Done"
kubectl -n "$NS" get pods -l app="$APP"
if [ -n "$HOST" ]; then
  echo
  echo "URL:      https://${HOST}"
  echo "APIRule:  ${STATE:-pending}"
fi
echo
echo "Confirm the LLM backend:"
echo "  kubectl -n $NS logs deployment/$APP | grep 'LLM backend'"
echo "  (expect: 'LLM backend: SAP AI Core' — 'Claude CLI' means the secret is not wired)"
