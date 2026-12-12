param(
    [Parameter(Mandatory=$true)][string]$Python,
    [Parameter(Mandatory=$true)][string]$Uv,
    [Parameter(Mandatory=$true)][string]$Wheel,
    [Parameter(Mandatory=$true)][string]$Root
)
$ErrorActionPreference = 'Stop'
$Repo = Split-Path -Parent $PSScriptRoot
& $Python -I -m animation_studio.runtime.setup --profile math-2d --profile-dir (Join-Path $Repo 'profiles/math-2d') --root $Root --uv $Uv --wheel $Wheel
exit $LASTEXITCODE
