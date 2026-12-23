# Deploying Explore Accelerator to SAP BTP Kyma

Deploys the Explore Accelerator (Python/FastAPI) to a Kyma runtime, with LLM calls
going through SAP AI Core instead of the local Claude CLI.

## Prerequisites

| What | Why |
|---|---|
| `kubectl` + `kubectl-oidc_login` | Kyma uses OIDC auth; the plugin is what makes `kubectl` able to log in |
| Kyma kubeconfig | Download from the Kyma dashboard, then `export KUBECONFIG=<path>` |
| A container registry the cluster can pull from | e.g. Docker Hub, GitHub Container Registry, or your corporate registry |
| SAP AI Core service key | From BTP cockpit → AI Core instance → Service Keys |
| An orchestration deployment in AI Core | The Generative AI Hub orchestration deployment; note its URL |
| The Claude model enabled in your AI Core resource group | Default here is `anthropic--claude-4.5-haiku` |

Confirm `kubectl` can reach the cluster before going further:

```bash
kubectl cluster-info
```

## 1. Create the namespace

```bash
kubectl apply -f k8s/namespace.yaml
```

The namespace carries `istio-injection: enabled`, which the APIRule needs in order
to route traffic to the pod.

## 2. Create the AI Core secret

The app reads AI Core credentials from environment variables injected from this
secret. `serviceKey` is the **entire service-key JSON**, pasted as one value.

```bash
kubectl create secret generic aicore-credentials \
  --namespace explore-accelerator \
  --from-file=serviceKey=./aicore-service-key.json \
  --from-literal=resourceGroup=default \
  --from-literal=orchestrationUrl=https://api.ai.<region>.aws.ml.hana.ondemand.com/v2/inference/deployments/<deployment-id>
```

Do not commit the service key or check it into the image — it only ever exists as
a cluster secret.

## 3. Build and push the image

Replace `<YOUR_REGISTRY>` with your registry path.

```bash
docker build -t <YOUR_REGISTRY>/explore-accelerator:1.0.0 .
docker push <YOUR_REGISTRY>/explore-accelerator:1.0.0
```

Then set the same value in `k8s/deployment.yaml` (the `image:` field still holds
the `<YOUR_REGISTRY>` placeholder).

If the registry is private, add a pull secret and reference it under
`spec.template.spec.imagePullSecrets`.

## 4. Deploy

```bash
kubectl apply -f k8s/deployment.yaml
kubectl apply -f k8s/apirule.yaml
```

## 5. Verify

```bash
kubectl -n explore-accelerator rollout status deployment/explore-accelerator
kubectl -n explore-accelerator logs deployment/explore-accelerator | head -20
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
kubectl -n explore-accelerator get apirule explore-accelerator -o jsonpath='{.status.state}{"\n"}'
kubectl -n explore-accelerator get apirule explore-accelerator -o jsonpath='{.spec.hosts[0]}{"\n"}'
```

## Configuration reference

Set these on the Deployment's `env:` block.

| Variable | Default | Purpose |
|---|---|---|
| `DATA_DIR` | `/data` | Where output, cache, decisions and the catalog are written. Must match the volume mount. |
| `AICORE_MODEL` | `anthropic--claude-4.5-haiku` | AI Core model name. Others: `anthropic--claude-4.5-sonnet`, `anthropic--claude-4.6-sonnet`, `anthropic--claude-4.6-opus`. Must be enabled in your resource group. |
| `AICORE_MAX_TOKENS` | `8000` | Per-response cap. KDD generation returns 15 records, so do not set this low. |
| `AICORE_TEMPERATURE` | `0.2` | Low by design: output is parsed as JSON. |
| `AICORE_SERVICE_KEY` | — | Full service-key JSON, from the secret. |
| `AICORE_RESOURCE_GROUP` | — | AI Core resource group. |
| `AICORE_ORCHESTRATION_URL` | — | Orchestration deployment URL. |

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
| `LLM backend: Claude CLI` in logs | AI Core env vars absent — secret not mounted or misnamed |
| `SAP AI Core SDK not installed` | Image built without `sap-ai-sdk-gen`; rebuild |
| `SAP AI Core auth failed` | Bad service key, wrong resource group, or expired credentials |
| Generation times out at ~180s | `timeout` missing from the APIRule; it is set to 3600 here |
| Pod `CrashLoopBackOff` on first boot | Volume not writable — check the PVC bound and the `fsGroup`/permissions |
| Saved projects vanish after redeploy | Running without the PVC, or the claim was recreated |
