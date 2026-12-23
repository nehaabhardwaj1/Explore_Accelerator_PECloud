# Deploying Explore Accelerator to SAP BTP Kyma

Follows the **Kyma Agent Deployment Runbook**. The app runs behind its own
approuter and its own XSUAA, and reuses the namespace's shared `aicore-key` and
`dockerregistry-config` secrets.

**URL: https://explore-accelerator.a0967b4.kyma.ondemand.com/explore-accelerator/**
— keep the trailing slash. Every URL in `public/` is relative, so they resolve
against that path; without the slash they would resolve to the host root and 404.

## Layout

| Path | What |
|---|---|
| `k8s/kyma/xsuaa.yaml` | ServiceInstance + ServiceBinding |
| `k8s/kyma/app.yaml` | PVC, Deployment, Service, NetworkPolicy |
| `k8s/kyma/approuter.yaml` | ConfigMap, Deployment, Service, APIRule, NetworkPolicy |
| `k8s/approuter/Dockerfile` | The approuter image |
| `k8s/build-image.ps1` | In-cluster kaniko build |
| `k8s/deploy.sh` | bash equivalent of the whole sequence |

## Parameters

| Placeholder | Value here |
|---|---|
| `__NS__` | `s4pc` |
| `__DOMAIN__` | `a0967b4.kyma.ondemand.com` |
| `__APP__` | `explore-accelerator` |
| `__AGENT__` | `ExploreAccelerator` |
| `__PORT__` | `3000` |
| `__HEALTH__` | `/health` |
| `__REG__` | `localhost:32137` |

## Prerequisites

All of these are already in place on the `a0967b4` cluster:

- `kubectl` with the kubelogin plugin. On this machine it is at
  `C:\Program Files\WinGet\Links\kubectl.exe` and `kubectl-oidc_login` at
  `%USERPROFILE%\.local\bin\`. If the browser login times out when a script runs
  `kubectl`, log in once yourself — kubelogin caches the token.
- The **docker-registry** Kyma module, Ready.
- `aicore-key` (key `key.json`) and `dockerregistry-config` in `s4pc`.
- The `services.cloud.sap.com` and `apirules.gateway.kyma-project.io` CRDs.

No container engine is needed locally — kaniko builds in the cluster.

```bash
export KUBECONFIG=~/.kube/kyma-config.yaml
kubectl cluster-info          # opens the browser sign-in; the token then caches
```

## Build and deploy

PowerShell, as the runbook specifies:

```powershell
.\k8s\build-image.ps1 -Name explore-accelerator           -Namespace s4pc
.\k8s\build-image.ps1 -Name explore-accelerator-approuter -Namespace s4pc -Tree HEAD:k8s/approuter
kubectl apply -f k8s/kyma/xsuaa.yaml
kubectl -n s4pc wait --for=condition=Ready serviceinstance/explore-accelerator-xsuaa servicebinding/explore-accelerator-xsuaa --timeout=300s
kubectl apply -f k8s/kyma/app.yaml -f k8s/kyma/approuter.yaml
kubectl -n s4pc rollout status deploy/explore-accelerator --timeout=300s
kubectl -n s4pc rollout status deploy/explore-accelerator-approuter --timeout=300s
```

Or the whole thing in one go:

```bash
bash k8s/deploy.sh
```

Both build from **committed files only** (`git archive`), so commit first.

## Verify

```bash
kubectl -n s4pc get pods -l app=explore-accelerator
kubectl -n s4pc logs deploy/explore-accelerator -c app | grep 'LLM backend'
```

Expect `LLM backend: SAP AI Core`. `Claude CLI` means the AI Core credentials are
not reaching the pod — the app falls back to the CLI, which is not in the image.

Unauthenticated requests should be refused:

```bash
B=https://explore-accelerator.a0967b4.kyma.ondemand.com
curl -s -o /dev/null -w '%{http_code}\n' -H 'X-Requested-With: XMLHttpRequest' \
  "$B/explore-accelerator/api/status"      # 401
curl -s "$B/explore-accelerator/" | grep -o 'oauth/authorize'   # login redirect
```

> The runbook says a browser request returns `302`. This approuter instead returns
> `200` carrying a JavaScript redirect to `/oauth/authorize` — that is how
> `@sap/approuter` preserves the URL fragment across login. Both mean the same
> thing. An XHR-style request returns a plain `401`.

## Authentication

The APIRule is `noAuth: true` on purpose: the **approuter** authenticates, not the
APIRule. Three things together make it unbypassable:

1. The APIRule points at the approuter, never at the app.
2. `explore-accelerator-approuter-ingress` lets only the Istio ingress gateway
   reach the approuter.
3. `explore-accelerator-ingress` lets only the approuter reach the app.

Routes in `xs-app.json`, matched in order:

| Route | Auth | Why |
|---|---|---|
| `/.well-known/agent.json` | none | A2A discovery expects the card at the host root |
| `/a2a*` | none | Agent-to-agent callers, by explicit decision |
| `/explore-accelerator/*` | xsuaa, scope `$XSAPPNAME.User` | The UI and all `/api/*` |

**`/a2a` is an unauthenticated write path.** Anything that can reach the URL can
trigger generation and spend AI Core tokens. Narrow it if that is not wanted.

The app reads the user from the JWT the approuter forwards — see `auth.py` and
`GET /api/me`. The signature is not re-verified: the approuter already validated
it and the app is reachable from nowhere else.

## Manual step

Assign the role collection, or a successful login still returns 403:

**BTP cockpit → Security → Users → assign `Z_ExploreAccelerator_User`**

Optional: a Work Zone URL tile pointing at the URL above.

## Configuration

| Variable | Value | Purpose |
|---|---|---|
| `DATA_DIR` | `/data` | Output, cache, decisions and the catalog. Must match the volume mount. |
| `AICORE_KEY_FILE` | `/etc/aicore/key.json` | Mounted service key, expanded at startup into the SDK's `AICORE_CLIENT_ID` / `CLIENT_SECRET` / `AUTH_URL` / `BASE_URL`. |
| `AICORE_RESOURCE_GROUP` | `default` | Holds the orchestration deployment. |
| `AICORE_ORCHESTRATION_URL` | deployment `d7a005b00314155c` | Generative AI Hub orchestration. |
| `AICORE_MODEL` | `anthropic--claude-4.5-haiku` | Also deployed: `anthropic--claude-4.6-sonnet`, `anthropic--claude-4.8-opus`. |
| `AICORE_MAX_TOKENS` | `8000` | KDD generation returns 15 records, so do not set this low. |
| `AICORE_TEMPERATURE` | `0.2` | Low by design: output is parsed as JSON. |

## State

Generated Excel/PPTX, the decisions library and saved projects live on the PVC at
`/data`. The claim is `ReadWriteOnce`, so **one replica only**, with
`strategy: Recreate` to stop two pods contending during a rollout. Deleting the
PVC deletes every saved project and the decisions library.

The catalog ships inside the image and is copied to the volume on first boot;
after that the volume's copy wins, so catalog uploads through the UI persist.

## Update and remove

- **Code change:** commit, rebuild the app image, then
  `kubectl -n s4pc rollout restart deploy/explore-accelerator`.
- **Approuter config change:** apply `approuter.yaml`, then
  `rollout restart deploy/explore-accelerator-approuter` — it reads its config
  only at start.
- **Remove:** `kubectl delete -f k8s/kyma/`, which takes the PVC and its data too.

## Troubleshooting

| Symptom | Cause |
|---|---|
| `kubectl` hangs, or `authcode-browser ... deadline exceeded` | Log in once yourself in a terminal |
| `You must be logged in to the server (Unauthorized)` mid-build | OIDC token expired. Re-run `kubectl cluster-info`, then retry |
| Approuter fails to start | `httpHeaders` must be an env var, not in `xs-app.json`; `COOKIES` must not contain `Secure` |
| `redirect_uri` error at login | `redirect-uris` must match the host |
| `403` after login | Assign `Z_ExploreAccelerator_User` |
| `503` / `upstream connect error` | NetworkPolicy `from` labels. `s4pc` denies ingress by default |
| Assets or API calls 404 | Use relative URLs, and open the URL with its trailing slash |
| `ImagePullBackOff` | Wrong registry address, or `imagePullSecrets` missing |
| Build missing the latest change | Commit before building |
| `chdir to cwd ("/workspace")` | Two builds in one kaniko pod. One pod per image |
| Long LLM calls cut off at ~60s | Keep APIRule `timeout: 900` and destination `timeout: 900000` |
| `LLM backend: Claude CLI` | AI Core credentials not reaching the pod |
| `SAP AI Core SDK not installed` | Image built without `sap-ai-sdk-gen`; rebuild |
