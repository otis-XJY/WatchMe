Param(
    [string]$EnvName = "watchme",
    [string]$ConfigFile = "config.yaml"
)

$ErrorActionPreference = "Stop"

Write-Host "[WatchMe] Checking conda..."
if (-not (Get-Command conda -ErrorAction SilentlyContinue)) {
    throw "conda not found. Please install Miniconda/Anaconda first."
}

Write-Host "[WatchMe] Creating/updating conda environment: $EnvName"
$envExists = conda env list | Select-String -Pattern "^\s*$EnvName\s+"
if ($envExists) {
    conda env update -n $EnvName -f environment.yml --prune
}
else {
    conda env create -n $EnvName -f environment.yml
}

Write-Host "[WatchMe] Installing project dependencies with pip"
conda run -n $EnvName python -m pip install --upgrade pip
conda run -n $EnvName python -m pip install -r requirements.txt

if (-not (Test-Path $ConfigFile)) {
    Write-Host "[WatchMe] Initializing $ConfigFile from config.example.yaml"
    Copy-Item -Path "config.example.yaml" -Destination $ConfigFile
}
else {
    Write-Host "[WatchMe] Found existing $ConfigFile, skipping init"
}

Write-Host "[WatchMe] Bootstrap complete."
Write-Host "Next:"
Write-Host "  conda activate $EnvName"
Write-Host "  python scripts/healthcheck.py"
Write-Host "  python -m watchme"
