param(
    [switch]$Build,
    [switch]$Stop,
    [switch]$Logs
)

$ErrorActionPreference = 'Stop'
$workspaceRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path

if ($Stop) {
    & docker compose -f (Join-Path $workspaceRoot 'docker-compose.yml') down
    exit $LASTEXITCODE
}

$composeArgs = @('-f', (Join-Path $workspaceRoot 'docker-compose.yml'))
if ($Build) {
    $composeArgs += 'up', '--build', '-d'
}
else {
    $composeArgs += 'up', '-d'
}

& docker compose @composeArgs
if ($LASTEXITCODE -ne 0) {
    throw 'docker compose up failed. Run with -Build if images are missing or out of date.'
}

if ($Logs) {
    & docker compose -f (Join-Path $workspaceRoot 'docker-compose.yml') logs -f
    exit $LASTEXITCODE
}

$expected = @('db', 'redis', 'backend', 'worker', 'beat', 'frontend')
$maxAttempts = 30
for ($attempt = 1; $attempt -le $maxAttempts; $attempt++) {
    $status = & docker compose -f (Join-Path $workspaceRoot 'docker-compose.yml') ps --format json
    $state = $status | ConvertFrom-Json
    $running = $state | Where-Object { $_.State -eq 'running' }
    if ($running.Count -ge $expected.Count) {
        Write-Output 'All services are up.'
        Write-Output "  Backend : http://localhost:8000"
        Write-Output "  Frontend: http://localhost:5173"
        exit 0
    }
    if ($state | Where-Object { $_.State -in @('exited', 'restarting', 'dead') -and $_.Health -ne 'healthy' }) {
        & docker compose -f (Join-Path $workspaceRoot 'docker-compose.yml') ps
        throw 'One or more services failed to start.'
    }
    Start-Sleep -Seconds 2
}
& docker compose -f (Join-Path $workspaceRoot 'docker-compose.yml') ps
throw 'Services did not become ready in time.'
