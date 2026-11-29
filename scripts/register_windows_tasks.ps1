param(
    [Parameter(Mandatory = $true)][string]$PythonExe,
    [Parameter(Mandatory = $true)][string]$WorkDir
)

$ErrorActionPreference = 'Stop'

$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -ExecutionTimeLimit (New-TimeSpan -Hours 1) `
    -MultipleInstances IgnoreNew `
    -Priority 6

$jobs = @(
    @{
        Name = 'VPROFITABLES-PreOpen-0845'
        Time = '8:45AM'
        Args = '-X utf8 update_all.py --preopen'
        Desc = 'Vprofitables V2-Hyper 08:45 IST Pre-Open News, US Overnight Macro, Official Flows, Filings RAG & Lakehouse'
    },
    @{
        Name = 'VPROFITABLES-PostClose-1545'
        Time = '3:45PM'
        Args = '-X utf8 update_all.py --postclose'
        Desc = 'Vprofitables V2-Hyper 15:45 IST Post-Close Prices, Deals, Official Flows, Free Alpha & Lakehouse'
    },
    @{
        Name = 'GANN-ASTRO-Daily-Update'
        Time = '9:00PM'
        Args = '-X utf8 update_all.py'
        Desc = 'Vprofitables V2-Hyper 21:00 IST Full 5-Stage Institutional Rebuild, Silver Parquet, Pandera & Gold V-Tensor'
    }
)

foreach ($j in $jobs) {
    $action  = New-ScheduledTaskAction -Execute $PythonExe -Argument $j.Args -WorkingDirectory $WorkDir
    $trigger = New-ScheduledTaskTrigger -Daily -At $j.Time
    Register-ScheduledTask `
        -TaskName $j.Name `
        -Description $j.Desc `
        -Action $action `
        -Trigger $trigger `
        -Settings $settings `
        -Force | Out-Null
    Write-Host ("[SUCCESS] Registered " + $j.Name + " @ " + $j.Time + " (Catch-Up=ON)")
}
