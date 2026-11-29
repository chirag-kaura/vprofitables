<#
.SYNOPSIS
    1-Click Cardless Deploy from Windows to HuggingFace (Zero Credit Card, Zero Debit Card).
    1) Creates/Updates your Private HuggingFace Dataset with data_lake/ + market_data_v2.db.
    2) Creates/Updates your Private HuggingFace Docker Space (16 GB RAM Free Forever).

.EXAMPLE
    $env:HF_TOKEN = "hf_your_write_token_here"
    .\deploy\hf_space\deploy_to_hf_space.ps1 -HfUsername "your_hf_username"
#>
param(
    [Parameter(Mandatory = $true)][string]$HfUsername,
    [string]$SpaceName = "vprofitables-v2-hyper",
    [string]$DatasetName = "vprofitables-lakehouse",
    [string]$SyncSecret = "",
    [switch]$SkipDataUpload
)

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path "$PSScriptRoot\..\..").Path

if (-not $env:HF_TOKEN) {
    throw "Please set `$env:HF_TOKEN = 'hf_...' first (Create a Write token at https://huggingface.co/settings/tokens)."
}

$DatasetRepo = "$HfUsername/$DatasetName"
$SpaceRepo   = "$HfUsername/$SpaceName"
if (-not $SyncSecret) {
    $SyncSecret = [guid]::NewGuid().ToString("N")
}

Write-Host "============================================================================" -ForegroundColor Cyan
Write-Host "  VPROFITABLES V2-HYPER — Cardless 16 GB HuggingFace Cloud Deployer" -ForegroundColor Cyan
Write-Host "  Private Dataset : $DatasetRepo" -ForegroundColor Cyan
Write-Host "  Private Space   : $SpaceRepo (16 GB RAM, Free Forever)" -ForegroundColor Cyan
Write-Host "============================================================================" -ForegroundColor Cyan

# Ensure huggingface_hub is installed locally
python -c "import huggingface_hub" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "[0/3] Installing huggingface_hub locally..." -ForegroundColor Yellow
    pip install --quiet --upgrade huggingface_hub
}

# 1. Push Private Dataset (Silver Parquet + Gold V-Tensor + SQLite)
if (-not $SkipDataUpload) {
    Write-Host "[1/3] Uploading Silver Parquet, Gold V-Tensor & SQLite DB to Private Dataset $DatasetRepo..." -ForegroundColor Yellow
    $env:HF_DATASET_REPO = $DatasetRepo
    python -X utf8 "$Root\deploy\hf_space\sync_hf_lakehouse.py" --push --include-sqlite
    if ($LASTEXITCODE -ne 0) { throw "Dataset upload failed." }
} else {
    Write-Host "[1/3] Skipping dataset upload (-SkipDataUpload specified)." -ForegroundColor DarkGray
}

# 2. Push Code + HuggingFace Dockerfile + Space README to Private Docker Space
Write-Host "[2/3] Creating & uploading Private HuggingFace Docker Space $SpaceRepo..." -ForegroundColor Yellow
$pyDeploy = @"
import os
from pathlib import Path
from huggingface_hub import HfApi

root = Path(r'$Root')
api = HfApi(token=os.environ['HF_TOKEN'])
space_id = '$SpaceRepo'
dataset_id = '$DatasetRepo'
sync_secret = '$SyncSecret'

api.create_repo(repo_id=space_id, repo_type='space', space_sdk='docker', private=True, exist_ok=True)

# Configure Space Secrets & Variables automatically so Space boots connected to your Private Dataset!
api.add_space_secret(repo_id=space_id, key='HF_TOKEN', value=os.environ['HF_TOKEN'])
api.add_space_secret(repo_id=space_id, key='HF_SYNC_SECRET', value=sync_secret)
api.add_space_variable(repo_id=space_id, key='HF_DATASET_REPO', value=dataset_id)

# Upload Space metadata README.md and root Dockerfile (HF Space builds /Dockerfile)
api.upload_file(path_or_fileobj=str(root / 'deploy/hf_space/SPACE_README.md'), path_in_repo='README.md', repo_id=space_id, repo_type='space', commit_message='Configure HF Space metadata')
api.upload_file(path_or_fileobj=str(root / 'deploy/hf_space/Dockerfile'), path_in_repo='Dockerfile', repo_id=space_id, repo_type='space', commit_message='Configure HF 16GB Docker runtime')

# Upload clean source tree (excluding DBs, Parquet, node_modules, logs, .git)
api.upload_folder(
    folder_path=str(root),
    repo_id=space_id,
    repo_type='space',
    commit_message='Deploy Vprofitables V2-Hyper source code',
    ignore_patterns=[
        '.git*', '__pycache__/**', '*.pyc', '*.db', '*.db-wal', '*.db-shm',
        'data_lake/**', 'logs/**', 'backups/**', 'frontend/node_modules/**',
        'frontend/dist/**', '.env', '.env.*', '*.log', '*.tmp', 'Dockerfile', 'README.md',
        '*.pkl', '*.joblib', '*.onnx', '*.gguf', '*.zip'
    ],
)
print('SPACE_UPLOAD_OK')
"@
python -X utf8 -c $pyDeploy
if ($LASTEXITCODE -ne 0) { throw "Space upload failed." }

$SpaceHost = ($HfUsername.ToLower() + "-" + $SpaceName.ToLower()) -replace "_", "-"
Write-Host ""
Write-Host "============================================================================" -ForegroundColor Green
Write-Host "  DEPLOYED! Your Cardless 16 GB Cloud App is Building on HuggingFace:" -ForegroundColor Green
Write-Host "  - Space Dashboard : https://huggingface.co/spaces/$SpaceRepo" -ForegroundColor Green
Write-Host "  - Direct App URL  : https://$SpaceHost.hf.space/#/my-dashboard" -ForegroundColor Green
Write-Host "  - Save this HF_SYNC_SECRET for GitHub Actions Secrets:" -ForegroundColor Yellow
Write-Host "    HF_SYNC_SECRET = $SyncSecret" -ForegroundColor Yellow
Write-Host "============================================================================" -ForegroundColor Green
