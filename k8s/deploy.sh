#!/usr/bin/env bash
#
# deploy.sh — bash equivalent of sections 3 and 4 of the Kyma Agent Deployment
# Runbook, for anyone not working in PowerShell. It does exactly what these do:
#
#   .\k8s\build-image.ps1 -Name explore-accelerator           -Namespace s4pc
#   .\k8s\build-image.ps1 -Name explore-accelerator-approuter -Namespace s4pc -Tree HEAD:k8s/approuter
#   kubectl apply -f k8s/kyma/xsuaa.yaml
#   kubectl -n s4pc wait --for=condition=Ready serviceinstance/... servicebinding/... --timeout=300s
#   kubectl apply -f k8s/kyma/app.yaml -f k8s/kyma/approuter.yaml
#   kubectl -n s4pc rollout status deploy/... --timeout=300s
#
#   Usage:  export KUBECONFIG=~/.kube/kyma-config.yaml && bash k8s/deploy.sh
#
set -euo pipefail

NS=${NS:-s4pc}
APP=explore-accelerator
DOMAIN=a0967b4.kyma.ondemand.com
KANIKO_IMAGE="gcr.io/kaniko-project/executor:debug"
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORK="$(mktemp -d)"
BUILD_POD=""

cleanup() {
  [ -n "$BUILD_POD" ] && kubectl -n "$NS" delete pod "$BUILD_POD" --ignore-not-found --wait=false >/dev/null 2>&1 || true
  rm -rf "$WORK"
}
trap cleanup EXIT

say() { printf '\n\033[1m==> %s\033[0m\n' "$*"; }
die() { printf '\n\033[31mERROR: %s\033[0m\n' "$*" >&2; exit 1; }

# ─────────────────────────────────────────────────────────────────────────────
say "1/5  Preflight"

command -v kubectl >/dev/null 2>&1 || die "kubectl not found on PATH.
       It is installed at 'C:\\Program Files\\WinGet\\Links\\kubectl.exe'.
       Open a NEW terminal so PATH picks it up, then re-run."
kubectl version --request-timeout=30s >/dev/null 2>&1 \
  || die "Cannot reach the cluster. Check KUBECONFIG and that the browser
       sign-in completed:  kubectl cluster-info"

cd "$REPO_ROOT"

# Runbook prerequisites.
kubectl -n "$NS" get secret aicore-key            >/dev/null 2>&1 || die "secret aicore-key missing in $NS"
kubectl -n "$NS" get secret dockerregistry-config >/dev/null 2>&1 || die "secret dockerregistry-config missing in $NS"
kubectl get crd serviceinstances.services.cloud.sap.com >/dev/null 2>&1 || die "SAP BTP Operator CRDs missing"
kubectl get crd apirules.gateway.kyma-project.io        >/dev/null 2>&1 || die "APIRule CRD missing"

# git archive takes COMMITTED files only.
if ! git diff-index --quiet HEAD -- 2>/dev/null; then
  printf '\033[33mWARNING: uncommitted changes will NOT be in the image.\033[0m\n'
  git status --short
  read -r -p "Continue with the last commit anyway? [y/N] " ans
  [[ "$ans" == "y" || "$ans" == "Y" ]] || die "Aborted. Commit your changes first."
fi
echo "building from: $(git rev-parse --short HEAD) $(git log -1 --pretty=%s)"

PUSH_ADDR=$(kubectl get dockerregistry default -n docker-registry \
  -o jsonpath='{.status.internalAccess.pushAddress}{.status.pushAddress}' 2>/dev/null)
[ -n "$PUSH_ADDR" ] || die "docker-registry module not Ready. Enable it in the Kyma dashboard."
echo "registry: $PUSH_ADDR"

# ─────────────────────────────────────────────────────────────────────────────
say "2/5  Building the images"

# One pod per image: kaniko unpacks the base image over the container's own
# filesystem, so /workspace does not survive a build.
build_image() {
  local name="$1" tree="$2"
  BUILD_POD="build-${name}"
  echo
  echo "--- ${name}  (${tree}) ---"

  git archive --format=tar "$tree" -o "$WORK/context.tar"

  kubectl -n "$NS" delete pod "$BUILD_POD" --ignore-not-found --wait=true >/dev/null 2>&1 || true

  # The :debug tag ships busybox, so the shell and tar below exist; the plain
  # executor image is distroless. The Istio sidecar is disabled — it would
  # intercept the registry push and keep the pod from terminating.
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
    # The module's own secret, remapped: it stores credentials under
    # .dockerconfigjson, and kaniko reads /kaniko/.docker/config.json.
    - name: docker-config
      secret:
        secretName: dockerregistry-config
        items:
          - key: .dockerconfigjson
            path: config.json
EOF

  kubectl -n "$NS" wait --for=condition=Ready "pod/$BUILD_POD" --timeout=300s \
    || die "Build pod never became ready: kubectl -n $NS describe pod $BUILD_POD"

  # Streamed through exec rather than `kubectl cp`: on Windows cp is handed a
  # path like C:/Users/... and reads the drive colon as its pod:path separator.
  # MSYS_NO_PATHCONV stops Git Bash rewriting the in-container paths; it is set
  # per command because local paths elsewhere here do need the conversion.
  MSYS_NO_PATHCONV=1 MSYS2_ARG_CONV_EXCL='*' \
  kubectl -n "$NS" exec -i "$BUILD_POD" -- /busybox/sh -c \
    'tar -xf - -C /workspace && ls /workspace/Dockerfile' < "$WORK/context.tar"

  # TLS waived for the in-cluster registry only; the base image still comes from
  # Docker Hub over verified TLS. No --cleanup: it wipes the build filesystem.
  MSYS_NO_PATHCONV=1 MSYS2_ARG_CONV_EXCL='*' \
  kubectl -n "$NS" exec "$BUILD_POD" -- /kaniko/executor \
    --context=dir:///workspace \
    --dockerfile=/workspace/Dockerfile \
    --destination="${PUSH_ADDR}/${name}:latest" \
    --insecure-registry="${PUSH_ADDR}" \
    --skip-tls-verify-registry="${PUSH_ADDR}" \
    --single-snapshot

  kubectl -n "$NS" delete pod "$BUILD_POD" --ignore-not-found --wait=false >/dev/null 2>&1 || true
  BUILD_POD=""
  echo "Built and pushed: ${PUSH_ADDR}/${name}:latest"
}

build_image "$APP"             HEAD
build_image "${APP}-approuter" HEAD:k8s/approuter

# ─────────────────────────────────────────────────────────────────────────────
say "3/5  XSUAA"

# First: the approuter will not start without its binding secret.
sed "s|namespace: s4pc|namespace: $NS|" k8s/kyma/xsuaa.yaml | kubectl apply -f -
kubectl -n "$NS" wait --for=condition=Ready \
  "serviceinstance/${APP}-xsuaa" "servicebinding/${APP}-xsuaa" --timeout=300s \
  || die "XSUAA did not become Ready. Inspect it:
       kubectl -n $NS describe serviceinstance ${APP}-xsuaa"

# ─────────────────────────────────────────────────────────────────────────────
say "4/5  App and approuter"

sed "s|namespace: s4pc|namespace: $NS|" k8s/kyma/app.yaml       | kubectl apply -f -
sed "s|namespace: s4pc|namespace: $NS|" k8s/kyma/approuter.yaml | kubectl apply -f -

# The pre-approuter APIRule was named after the app and claimed the same host as
# the new one. Two rules on one host conflict, so retire it. Ours only — nothing
# belonging to another agent is touched.
if kubectl -n "$NS" get apirule "$APP" >/dev/null 2>&1; then
  echo "removing the superseded APIRule ${APP} (replaced by ${APP}-approuter)"
  kubectl -n "$NS" delete apirule "$APP"
fi

# The tag does not change between builds, so force a fresh pull.
kubectl -n "$NS" rollout restart deploy/"$APP" deploy/"${APP}-approuter"
kubectl -n "$NS" rollout status  deploy/"$APP"              --timeout=300s
kubectl -n "$NS" rollout status  deploy/"${APP}-approuter"  --timeout=300s

# ─────────────────────────────────────────────────────────────────────────────
say "5/5  Verify"

kubectl -n "$NS" get pods -l app="$APP"
kubectl -n "$NS" get pods -l app="${APP}-approuter"
echo
echo "APIRule: $(kubectl -n "$NS" get apirule "${APP}-approuter" -o jsonpath='{.status.state}')"
echo
URL="https://${APP}.${DOMAIN}/${APP}/"
CODE=$(curl -s -o /dev/null -w '%{http_code}' --max-time 45 "$URL" || echo "---")
echo "GET $URL  ->  HTTP $CODE   (302 = redirect to the XSUAA login, which is correct)"
echo
echo "Still to do by hand:"
echo "  BTP cockpit -> Security -> Users: assign role collection Z_ExploreAccelerator_User"
echo "  Until then a successful login still returns 403."
