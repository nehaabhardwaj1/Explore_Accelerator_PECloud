<#
.SYNOPSIS
  Build a container image inside the Kyma cluster with kaniko. No local Docker.

.DESCRIPTION
  Packages COMMITTED files with git archive, streams them into a short-lived
  kaniko pod, builds, pushes to the Kyma Docker Registry module, and deletes the
  pod. Kaniko writes progress to stderr, so red text is not an error.

.PARAMETER Name
  Image name, also the Dockerfile's folder when -Tree is used. e.g. explore-accelerator

.PARAMETER Namespace
  Target namespace. Default s4pc.

.PARAMETER Tree
  git tree-ish for the build context. Default HEAD (repo root).
  Use HEAD:k8s/approuter to build from that subfolder.

.EXAMPLE
  .\k8s\build-image.ps1 -Name explore-accelerator           -Namespace s4pc
  .\k8s\build-image.ps1 -Name explore-accelerator-approuter -Namespace s4pc -Tree HEAD:k8s/approuter
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory = $true)][string]$Name,
  [string]$Namespace = 's4pc',
  [string]$Tree      = 'HEAD'
)

$ErrorActionPreference = 'Stop'
$BuildPod    = "build-$Name"
$KanikoImage = 'gcr.io/kaniko-project/executor:debug'
$RepoRoot    = Split-Path -Parent $PSScriptRoot
$Work        = Join-Path ([System.IO.Path]::GetTempPath()) ("kaniko-" + [guid]::NewGuid().ToString('N'))

function Remove-BuildPod {
  kubectl -n $Namespace delete pod $BuildPod --ignore-not-found --wait=false 2>$null | Out-Null
}

try {
  Set-Location $RepoRoot
  New-Item -ItemType Directory -Force -Path $Work | Out-Null

  # ---- registry addresses -------------------------------------------------
  # Read at runtime: the node pull port is assigned per cluster. Newer module
  # versions nest these under status.internalAccess, older ones put them on
  # status directly, so ask for both.
  $push = (kubectl get dockerregistry default -n docker-registry `
            -o 'jsonpath={.status.internalAccess.pushAddress}{.status.pushAddress}')
  if (-not $push) { throw "Registry push address not found. Is the docker-registry module Ready?" }
  Write-Host "registry: $push"

  # ---- build context ------------------------------------------------------
  # git archive takes COMMITTED files only, so commit before building.
  $tar = Join-Path $Work 'context.tar'
  git archive --format=tar $Tree -o $tar
  if ($LASTEXITCODE -ne 0) { throw "git archive $Tree failed" }
  Write-Host ("context : {0:N1} MB ({1})" -f ((Get-Item $tar).Length / 1MB), $Tree)

  # ---- build pod ----------------------------------------------------------
  # One pod per image: kaniko unpacks the base image over the container's own
  # filesystem, so /workspace does not survive a build.
  # The :debug tag ships busybox, so the shell and tar below exist; the plain
  # executor image is distroless. The Istio sidecar is disabled — it would
  # intercept the registry push and keep the pod from terminating.
  Remove-BuildPod
  kubectl -n $Namespace wait --for=delete "pod/$BuildPod" --timeout=120s 2>$null | Out-Null

  @"
apiVersion: v1
kind: Pod
metadata:
  name: $BuildPod
  annotations:
    sidecar.istio.io/inject: "false"
spec:
  restartPolicy: Never
  containers:
    - name: kaniko
      image: $KanikoImage
      command: ["/busybox/sh", "-c", "mkdir -p /workspace && sleep 3600"]
      volumeMounts:
        - name: docker-config
          mountPath: /kaniko/.docker
      resources:
        requests: {cpu: 500m, memory: 1Gi}
        limits:   {cpu: "2",  memory: 4Gi}
  volumes:
    # The module's own secret, remapped: it stores the credentials under
    # .dockerconfigjson, and kaniko looks for /kaniko/.docker/config.json.
    - name: docker-config
      secret:
        secretName: dockerregistry-config
        items:
          - key: .dockerconfigjson
            path: config.json
"@ | kubectl -n $Namespace apply -f -

  kubectl -n $Namespace wait --for=condition=Ready "pod/$BuildPod" --timeout=300s
  if ($LASTEXITCODE -ne 0) { throw "Build pod never became ready. kubectl -n $Namespace describe pod $BuildPod" }

  # ---- upload + build -----------------------------------------------------
  # Streamed through exec rather than `kubectl cp`: on Windows cp is handed a
  # path like C:\... and reads the drive colon as its pod:path separator.
  Get-Content $tar -AsByteStream -Raw | `
    kubectl -n $Namespace exec -i $BuildPod -- /busybox/sh -c 'tar -xf - -C /workspace'
  if ($LASTEXITCODE -ne 0) { throw "Uploading the build context failed" }

  # TLS is waived for the in-cluster registry only (plain HTTP on :5000); the
  # base image still comes from Docker Hub over verified TLS.
  # No --cleanup: it wipes the filesystem the build runs from.
  kubectl -n $Namespace exec $BuildPod -- /kaniko/executor `
    --context=dir:///workspace `
    --dockerfile=/workspace/Dockerfile `
    --destination="$push/${Name}:latest" `
    --insecure-registry="$push" `
    --skip-tls-verify-registry="$push" `
    --single-snapshot
  if ($LASTEXITCODE -ne 0) { throw "kaniko build failed for $Name" }

  Write-Host "Built and pushed: $push/${Name}:latest" -ForegroundColor Green
}
finally {
  Remove-BuildPod
  if (Test-Path $Work) { Remove-Item -Recurse -Force $Work -ErrorAction SilentlyContinue }
}
