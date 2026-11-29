<#
.SYNOPSIS
    Pushes your local Vprofitables V2-Hyper data (Silver Parquet Lakehouse, Gold V-Tensor,
    and optionally market_data_v2.db) from Windows to your Oracle Cloud VM over SSH/SCP.

.EXAMPLE
    # Initial full upload (SQLite DB + 253 MB Silver Parquet + 167 MB V-Tensor):
    .\deploy\cloud\sync_local_data_to_cloud.ps1 -ServerHost ubuntu@140.238.x.x -SshKey "$env:USERPROFILE\.ssh\oracle_vm.key" -IncludeSqlite

.EXAMPLE
    # Fast residential NSE delta push (only Silver Parquet + Gold V-Tensor, ~20-60s):
    .\deploy\cloud\sync_local_data_to_cloud.ps1 -ServerHost ubuntu@140.238.x.x -SshKey "$env:USERPROFILE\.ssh\oracle_vm.key"
#>
param(
    [Parameter(Mandatory = $true)][string]$ServerHost,
    [Parameter(Mandatory = $true)][string]$SshKey,
    [string]$RemoteDir = "/opt/vprofitables",
    [switch]$IncludeSqlite
)

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path "$PSScriptRoot\..\..").Path

Write-Host "============================================================================" -ForegroundColor Cyan
Write-Host "  VPROFITABLES V2-HYPER — Local -> Oracle Cloud Data Sync" -ForegroundColor Cyan
Write-Host "  Target: ${ServerHost}:${RemoteDir}" -ForegroundColor Cyan
Write-Host "============================================================================" -ForegroundColor Cyan

ssh -i $SshKey $ServerHost "mkdir -p $RemoteDir/data_lake $RemoteDir/logs"

Write-Host "[1/3] Uploading Silver Parquet Lakehouse & Gold V-Tensor (data_lake/)..." -ForegroundColor Yellow
scp -i $SshKey -C -r "$Root\data_lake\*" "${ServerHost}:${RemoteDir}/data_lake/"

if ($IncludeSqlite) {
    Write-Host "[2/3] Uploading SQLite master database (market_data_v2.db, compressed over SSH)..." -ForegroundColor Yellow
    scp -i $SshKey -C "$Root\market_data_v2.db" "${ServerHost}:${RemoteDir}/market_data_v2.db"
} else {
    Write-Host "[2/3] Skipping 2.55 GB SQLite DB (pass -IncludeSqlite for initial upload)." -ForegroundColor DarkGray
}

Write-Host "[3/3] Refreshing live cloud V-Hyper Gateway cache (if running)..." -ForegroundColor Yellow
ssh -i $SshKey $ServerHost "docker exec vprofitables-vhyper-5050 curl -fsS 'http://127.0.0.1:5050/api/v2/brain/opportunities?refresh=1' >/dev/null 2>&1 || true"

Write-Host "[DONE] Cloud data sync complete!" -ForegroundColor Green
