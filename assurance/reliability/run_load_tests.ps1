$root = (Get-Location).Path
$reportPath = "$root\evidence\reports\load"

New-Item -ItemType Directory -Path $reportPath -Force | Out-Null

$levels = @(
    @{Users=10; Rate=2; Duration="60s"},
    @{Users=50; Rate=5; Duration="60s"},
    @{Users=100; Rate=10; Duration="60s"},
    @{Users=500; Rate=25; Duration="120s"}
)

$results = @()

foreach ($level in $levels) {

    $users = $level.Users

    Write-Host ""
    Write-Host "===================================" -ForegroundColor Cyan
    Write-Host "Testing $users concurrent users" -ForegroundColor Cyan
    Write-Host "===================================" -ForegroundColor Cyan

    docker run --rm `
        --mount "type=bind,source=$root\assurance\reliability,target=/scripts,readonly" `
        --mount "type=bind,source=$reportPath,target=/reports" `
        locustio/locust:2.32.10 `
        -f /scripts/locustfile.py `
        --headless `
        --host http://host.docker.internal:8095 `
        -u $users `
        -r $level.Rate `
        -t $level.Duration `
        --stop-timeout 15 `
        --csv "/reports/users_$users" `
        --html "/reports/users_$users.html"

    $exitCode = $LASTEXITCODE

    $results += [PSCustomObject]@{
        Users = $users
        ExitCode = $exitCode
        ReportExists = (Test-Path "$reportPath\users_${users}_stats.csv")
    }

    Write-Host "Docker exit code: $exitCode"
    Start-Sleep -Seconds 5
}

Write-Host ""
Write-Host "LOAD TEST EXECUTION SUMMARY" -ForegroundColor Cyan
$results | Format-Table -AutoSize
$results | ConvertTo-Json | Set-Content "$reportPath\execution_summary.json"
