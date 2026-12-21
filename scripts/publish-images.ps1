# Build the SPM images from this checkout (branch main) and publish them to Docker Hub.
# Run `docker login` first.
#   .\scripts\publish-images.ps1 0.2.0 [docker.io/edwardgordin]
# Publishes <prefix>/spm-<service>:<version> and :latest. The prod branch runs these images.
param(
    [Parameter(Mandatory = $true)][string]$Version,
    [string]$Prefix = "docker.io/edwardgordin"
)
$ErrorActionPreference = "Stop"
$env:SPM_IMAGE_PREFIX = $Prefix
$env:SPM_VERSION = $Version
Set-Location (Join-Path $PSScriptRoot "..")

$services = @("admin", "catalog", "shell", "mfe-market", "funds", "mfe-funds", "mfe-data", "mfe-admin")
$images = @("spm-admin", "spm-catalog", "spm-web-shell", "spm-web-mfe-market", "spm-funds", "spm-web-mfe-funds", "spm-web-mfe-data", "spm-web-mfe-admin")

function Invoke-Step([string]$Exe, [string[]]$Arguments) {
    & $Exe @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Exe $($Arguments -join ' ') failed with exit code $LASTEXITCODE" }
}

# one image at a time: parallel frontend builds need a lot of memory
foreach ($svc in $services) { Invoke-Step docker @("compose", "build", $svc) }
Invoke-Step docker (@("compose", "push") + $services)
foreach ($img in $images) {
    Invoke-Step docker @("tag", "$Prefix/${img}:$Version", "$Prefix/${img}:latest")
    Invoke-Step docker @("push", "$Prefix/${img}:latest")
}
Write-Host "Published $Version and latest to $Prefix"
