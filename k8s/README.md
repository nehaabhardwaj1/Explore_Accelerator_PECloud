# Deploying Explore Accelerator to SAP BTP Kyma

Deploys the Explore Accelerator (Python/FastAPI) to a Kyma runtime, with LLM calls
going through SAP AI Core instead of the local Claude CLI.

## Prerequisites

| What | Why |
|---|---|
| `kubectl` + `kubectl-oidc_login` | Kyma uses OIDC auth; the plugin is what makes `kubectl` able to log in |
| Kyma kubeconfig | Download from the Kyma dashboard, then `export KUBECONFIG=<path>` |
| The **Docker Registry** Kyma module, enabled and Ready | The image is built and stored inside the cluster — no external registry, no local Docker |
| SAP AI Core service key as the `aicore-key` secret | Already present in `s4pc`, shared with `llm-gateway`, `brain` and `user-story-agent` |
| An orchestration deployment in AI Core | Already present: `d7a005b00314155c`, scenario `orchestration`, resource group `default` |
| The Claude model deployed in that resource group | `anthropic--claude-4.5-haiku` (default), `anthropic--claude-4.6-sonnet`, `anthropic--claude-4.8-opus` |

Everything in that list is already in place on the `a0967b4` cluster — the values
are baked into `k8s/deployment.yaml`. On a different cluster, substitute your own.

Note that **no container engine is needed on your machine**. The image is built in
the cluster by kaniko, which needs no Docker daemon.

Confirm `kubectl` can reach the cluster before going further:

```bash
export KUBECONFIG=~/.kube/kyma-config.yaml
kubectl cluster-info
```

The first command opens a browser for the SAP sign-in. Once that completes, the
token is cached and later commands run without prompting.

Enable the registry module in the Kyma dashboard — **Cluster Details â†’ Modules â†’
Add â†’ docker-registry** — and wait for it to report Ready:

```bash
kubectl get dockerregistry default -n docker-registry
```

> The Docker Registry module is intended for development, not production. For a
> productive deployment, point the build at a proper highly-available registry
> instead (see "Using an external registry" below).

## 1. Namespace and credentials

The app deploys into **`s4pc`**, alongside `llm-gateway`, `brain`, `ricefw-builder`
and `sap-cra`. That namespace already exists and already carries
`istio-injection: enabled`, which the APIRule needs in order to route to the pod.

It also already holds the `aicore-key` secret — the AI Core service-key JSON under
the key `key.json`. The Deployment mounts it read-only at `/etc/aicore/key.json`
and sets `AICORE_KEY_FILE` to that path, which is the convention every other
workload in the namespace follows. `ai_core_client.py` expands the file into the
`AICORE_CLIENT_ID` / `AICORE_CLIENT_SECRET` / `AICORE_AUTH_URL` / `AICORE_BASE_URL`
variables the SDK reads.

**So there is no secret to create.** Confirm it is there:

```bash
kubectl get secret aicore-key -n s4pc
```

The service key is never committed and never baked into the image — it exists
only as that cluster secret.

To deploy into a namespace of your own instead, create it and copy the secret:

```bash
NS=explore-accelerator
kubectl apply -f k8s/namespace.yaml
kubectl get secret aicore-key -n s4pc -o yaml \
  | sed "s/namespace: s4pc/namespace: $NS/" | kubectl apply -f -
NS=$NS bash k8s/deploy.sh
```

## 2. Build and deploy

One command does everything — build the image in the cluster, push it to the
Kyma registry, and roll out the Deployment, Service and APIRule:

```bash
bash k8s/deploy.sh
```

### What the script does

1. **Packages the code.** `git archive` makes a `.tar` of the **committed files
   only**. This is why you must commit before building — uncommitted work is not
   in the image, and the script warns you if the tree is dirty.
2. **Starts a temporary build pod** in the namespace, called
   `build-explore-accelerator` (in `s4pc`). The pod runs
   [kaniko](https://github.com/GoogleContainerTools/kaniko)
   (`gcr.io/kaniko-project/executor:debug`), which builds images from a
   Dockerfile without a Docker daemon. The registry credentials from the
   `dockerregistry-config` secret are mounted into it.
3. **Copies the code into the pod** with `kubectl cp` and unpacks it there.
4. **Builds and pushes.** Kaniko reads the `Dockerfile`, builds the image, and
   pushes it to the in-cluster registry at the module's push address — typically
   `dockerregistry.docker-registry.svc.cluster.local:5000/explore-accelerator:latest`.
5. **Deletes the build pod**, whether the build worked or not.
6. **Deploys.** The cluster pulls the image from the node-local pull address,
   typically `localhost:32137/explore-accelerator:latest`.

`deployment.yaml` holds the image as `__PULL_ADDR__/explore-accelerator:latest`.
The script substitutes the real address at apply time, because **the pull port is
assigned per cluster** — do not hardcode `32137`. To see your cluster's values:

```bash
kubectl get dockerregistry default -n docker-registry \
  -o jsonpath='{.status.pushAddress}{"\n"}{.status.pullAddress}{"\n"}'
```

### Using an external registry instead

If you would rather push to Docker Hub, GitHub Container Registry or a corporate
registry, skip `deploy.sh` and do it the conventional way:

```bash
docker build -t <YOUR_REGISTRY>/explore-accelerator:1.0.0 .
docker push <YOUR_REGISTRY>/explore-accelerator:1.0.0
sed 's|__PULL_ADDR__/explore-accelerator:latest|<YOUR_REGISTRY>/explore-accelerator:1.0.0|' \
  k8s/deployment.yaml | kubectl apply -f -
kubectl apply -f k8s/apirule.yaml
```

Change `imagePullSecrets` in `deployment.yaml` to your own pull secret, and do
this on a machine that has Docker.

## 3. Verify

```bash
kubectl -n s4pc rollout status deployment/explore-accelerator
kubectl -n s4pc logs deployment/explore-accelerator | head -20
```

The startup log should report:

```
LLM backend: SAP AI Core
Data dir: /data
Catalog loaded: <n> items
```

If it says `LLM backend: Claude CLI`, the secret is not reaching the pod — the app
falls back to the CLI when it sees no AI Core credentials, and the CLI does not
exist in the image. Check the secret name and keys.

Get the public URL:

```bash
kubectl -n s4pc get apirule explore-accelerator -o jsonpath='{.status.state}{"\n"}'
kubectl -n s4pc get apirule explore-accelerator -o jsonpath='{.spec.hosts[0]}{"\n"}'
```

## Configuration reference

Set these on the Deployment's `env:` block.

| Variable | Default | Purpose |
|---|---|---|
| `DATA_DIR` | `/data` | Where output, cache, decisions and the catalog are written. Must match the volume mount. |
| `AICORE_MODEL` | `anthropic--claude-4.5-haiku` | AI Core model name. Others deployed here: `anthropic--claude-4.6-sonnet`, `anthropic--claude-4.8-opus`. |
| `AICORE_MAX_TOKENS` | `8000` | Per-response cap. KDD generation returns 15 records, so do not set this low. |
| `AICORE_TEMPERATURE` | `0.2` | Low by design: output is parsed as JSON. |
| `AICORE_KEY_FILE` | `/etc/aicore/key.json` | Mounted AI Core service key, from the `aicore-key` secret. Expanded at startup into the SDK's `AICORE_CLIENT_ID` / `CLIENT_SECRET` / `AUTH_URL` / `BASE_URL`. |
| `AICORE_RESOURCE_GROUP` | `default` | Resource group holding the orchestration deployment. |
| `AICORE_ORCHESTRATION_URL` | deployment `d7a005b00314155c` | Generative AI Hub orchestration deployment. |

## State and the volume

Generated Excel/PPTX files, the decisions library, and saved projects all live on
the PersistentVolumeClaim at `/data`. Two consequences:

- **One replica only.** The claim is `ReadWriteOnce`, so a second pod cannot mount
  it. The Deployment uses `strategy: Recreate` so a rollout never has two pods
  contending for the volume.
- **The volume is the backup.** Projects are derived from `kdd-data-*.json` files
  on it. Deleting the PVC deletes every saved project and the decisions library.

The catalog (`scope-catalog.json`) ships inside the image and is copied to the
volume on first boot. After that, the copy on the volume wins, so catalog uploads
through the UI persist.

## Before non-trial use

`k8s/apirule.yaml` uses `noAuth: true`, which exposes the app publicly, and the
application itself has no login. Anyone with the URL can read generated KDDs and
the decisions library, and can spend AI Core tokens.

Replace the rule with a JWT handler pointing at your identity provider before the
URL is shared beyond a trial.

## Troubleshooting

| Symptom | Cause |
|---|---|
| `Docker Registry module not installed` | Enable the `docker-registry` module in the Kyma dashboard and wait for Ready |
| `kubectl not found on PATH` | It is at `C:\Program Files\WinGet\Links\kubectl.exe` — open a new terminal so PATH refreshes |
| Build pod stuck `ImagePullBackOff` | The cluster cannot reach `gcr.io`. Check egress, or mirror the kaniko image |
| Kaniko fails pulling `python:3.12-slim` | The cluster has no outbound access to Docker Hub |
| `kubectl cp` fails with "tar: not found" | The pod is running the non-`:debug` kaniko image, which has no shell |
| Pod `ErrImagePull` on `localhost:NNNNN` | Pull address substituted wrongly, or the image push did not finish |
| Pod healthy and APIRule `Ready`, but every request 503s with `connection timeout` | Missing NetworkPolicy. `s4pc` denies ingress by default — apply `k8s/networkpolicy.yaml` |
| `LLM backend: Claude CLI` in logs | AI Core env vars absent — secret not mounted or misnamed |
| `SAP AI Core SDK not installed` | Image built without `sap-ai-sdk-gen`; rebuild |
| `SAP AI Core auth failed` | Bad service key, wrong resource group, or expired credentials |
| Generation times out at ~180s | `timeout` missing from the APIRule; it is set to 3600 here |
| Pod `CrashLoopBackOff` on first boot | Volume not writable — check the PVC bound and the `fsGroup`/permissions |
| Saved projects vanish after redeploy | Running without the PVC, or the claim was recreated |
