param(
    [int]$Port = 8768
)

$ErrorActionPreference = 'Stop'
$workspaceRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$backendRoot = Join-Path $workspaceRoot 'backend'
$pythonPath = Join-Path $backendRoot '.venv\Scripts\python.exe'
$stdoutPath = Join-Path $backendRoot 'smoke-realtime-server.out.log'
$stderrPath = Join-Path $backendRoot 'smoke-realtime-server.err.log'
$baseUrl = "http://127.0.0.1:$Port"
$suffix = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()
$webSocketOutput = Join-Path $backendRoot 'smoke-realtime-result.json'
$webSocketClient = Join-Path $PSScriptRoot 'smoke-realtime-client.py'
$webSocketError = Join-Path $backendRoot 'smoke-realtime-client.err.log'

if (-not (Test-Path -LiteralPath $pythonPath)) {
    throw 'Backend virtual environment is missing. Follow CONTRIBUTING.md first.'
}

Push-Location $backendRoot
$serverProcess = $null
$webSocketProcess = $null
try {
    $env:DJANGO_SETTINGS_MODULE = 'config.settings.test'
    & $pythonPath manage.py migrate --noinput | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Database migration failed.' }

    $createUsers = "from apps.accounts.models import User; admin,_=User.objects.get_or_create(email='realtime-smoke@example.com'); admin.set_password('SmokeTestPassword123'); admin.is_active=True; admin.is_staff=True; admin.is_superuser=True; admin.save(); borrower,_=User.objects.get_or_create(email='realtime-borrower@example.com'); borrower.display_name='Realtime Borrower'; borrower.is_active=True; borrower.save()"
    & $pythonPath manage.py shell --settings=config.settings.test -c $createUsers | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Smoke user setup failed.' }

    $serverProcess = Start-Process `
        -FilePath $pythonPath `
        -ArgumentList 'manage.py', 'runserver', "127.0.0.1:$Port", '--noreload', '--settings=config.settings.test' `
        -PassThru `
        -WindowStyle Hidden `
        -RedirectStandardOutput $stdoutPath `
        -RedirectStandardError $stderrPath

    $ready = $false
    for ($attempt = 1; $attempt -le 20; $attempt++) {
        try {
            $health = Invoke-RestMethod -Uri "$baseUrl/api/v1/health/" -TimeoutSec 2
            if ($health.status -eq 'healthy') { $ready = $true; break }
        }
        catch { Start-Sleep -Milliseconds 500 }
    }
    if (-not $ready) { throw 'Smoke server did not become ready.' }

    $token = Invoke-RestMethod `
        -Method Post `
        -Uri "$baseUrl/api/v1/auth/token/" `
        -ContentType 'application/json' `
        -Body (@{ email='realtime-smoke@example.com'; password='SmokeTestPassword123' } | ConvertTo-Json)
    $headers = @{ Authorization = "Bearer $($token.access)" }
    $dashboardBefore = Invoke-RestMethod -Uri "$baseUrl/api/v1/dashboard/summary/" -Headers $headers

    $webSocketProcess = Start-Process `
        -FilePath $pythonPath `
        -ArgumentList "`"$webSocketClient`"", "`"ws://127.0.0.1:$Port/ws/events/?token=$($token.access)`"", "`"$webSocketOutput`"" `
        -PassThru `
        -WindowStyle Hidden `
        -RedirectStandardError $webSocketError
    Start-Sleep -Milliseconds 800

    $category = Invoke-RestMethod `
        -Method Post `
        -Uri "$baseUrl/api/v1/inventory/categories/" `
        -Headers $headers `
        -ContentType 'application/json' `
        -Body (@{ code="RT-$suffix"; name='Realtime Smoke Category'; is_active=$true } | ConvertTo-Json)
    $location = Invoke-RestMethod `
        -Method Post `
        -Uri "$baseUrl/api/v1/inventory/locations/" `
        -Headers $headers `
        -ContentType 'application/json' `
        -Body (@{ code="RTL-$suffix"; name='Realtime Smoke Lab'; location_type='lab'; is_active=$true } | ConvertTo-Json)
    $equipment = Invoke-RestMethod `
        -Method Post `
        -Uri "$baseUrl/api/v1/inventory/equipment/" `
        -Headers $headers `
        -ContentType 'application/json' `
        -Body (@{ equipment_id="RT-EQ-$suffix"; name='Realtime Smoke Equipment'; category=$category.id; status='available'; current_location=$location.id; custom_fields=@{} } | ConvertTo-Json -Depth 5)

    if (-not $webSocketProcess.HasExited) { Wait-Process -Id $webSocketProcess.Id -Timeout 20 }
    if (-not (Test-Path -LiteralPath $webSocketOutput)) {
        if (Test-Path -LiteralPath $webSocketError) { Get-Content -LiteralPath $webSocketError }
        throw 'WebSocket smoke client failed.'
    }
    $realtimeResult = Get-Content -LiteralPath $webSocketOutput -Raw | ConvertFrom-Json
    if ($realtimeResult.connected.event -ne 'realtime.connected') { throw 'WebSocket did not authenticate.' }
    if ($realtimeResult.event.event -ne 'equipment.created' -or $realtimeResult.event.entity_id -ne $equipment.id) {
        throw 'WebSocket did not receive the equipment-created event.'
    }

    $dashboard = Invoke-RestMethod -Uri "$baseUrl/api/v1/dashboard/summary/" -Headers $headers
    if (
        $dashboard.metrics.total_equipment -ne ($dashboardBefore.metrics.total_equipment + 1) -or
        $dashboard.metrics.category_count -ne ($dashboardBefore.metrics.category_count + 1)
    ) {
        throw 'Dashboard did not include the created equipment.'
    }

    $borrowerList = Invoke-RestMethod `
        -Uri "$baseUrl/api/v1/auth/users/?search=realtime-borrower%40example.com" `
        -Headers $headers
    $checkout = Invoke-RestMethod `
        -Method Post `
        -Uri "$baseUrl/api/v1/custody/transactions/" `
        -Headers $headers `
        -ContentType 'application/json' `
        -Body (@{ borrower=$borrowerList.results[0].id; items=@(@{equipment=$equipment.id; checkout_condition='Operational'}); purpose='Realtime notification smoke test'; due_at=[DateTime]::UtcNow.AddDays(7).ToString('o'); destination_type='outside_lab'; destination_location=$null; external_destination='Realtime Customer Site'; notes='' } | ConvertTo-Json -Depth 6)
    if ($checkout.status -ne 'open') { throw 'Checkout did not complete.' }

    $borrowerTokenSetup = "from apps.accounts.models import User; u=User.objects.get(email='realtime-borrower@example.com'); u.set_password('BorrowerPassword123'); u.save()"
    & $pythonPath manage.py shell --settings=config.settings.test -c $borrowerTokenSetup | Out-Null
    $borrowerToken = Invoke-RestMethod `
        -Method Post `
        -Uri "$baseUrl/api/v1/auth/token/" `
        -ContentType 'application/json' `
        -Body (@{ email='realtime-borrower@example.com'; password='BorrowerPassword123' } | ConvertTo-Json)
    $borrowerHeaders = @{ Authorization = "Bearer $($borrowerToken.access)" }
    $notifications = Invoke-RestMethod -Uri "$baseUrl/api/v1/notifications/?unread=true" -Headers $borrowerHeaders
    if ($notifications.count -lt 1 -or $notifications.results[0].title -ne 'Equipment checked out') {
        throw 'Borrower notification was not created.'
    }

    Write-Output "SMOKE_OK equipment_id=$($equipment.equipment_id) event=$($realtimeResult.event.event) total=$($dashboard.metrics.total_equipment) notifications=$($notifications.count)"
}
finally {
    if ($webSocketProcess -and -not $webSocketProcess.HasExited) { Stop-Process -Id $webSocketProcess.Id -Force }
    if ($serverProcess -and -not $serverProcess.HasExited) { Stop-Process -Id $serverProcess.Id -Force }
    Start-Sleep -Milliseconds 300
    if (Test-Path -LiteralPath $stdoutPath) { Remove-Item -LiteralPath $stdoutPath }
    if (Test-Path -LiteralPath $stderrPath) { Remove-Item -LiteralPath $stderrPath }
    if (Test-Path -LiteralPath $webSocketOutput) { Remove-Item -LiteralPath $webSocketOutput }
    if (Test-Path -LiteralPath $webSocketError) { Remove-Item -LiteralPath $webSocketError }
    Pop-Location
}
