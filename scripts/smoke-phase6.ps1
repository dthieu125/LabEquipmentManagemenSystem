param(
    [int]$Port = 8769
)

$ErrorActionPreference = 'Stop'
$workspaceRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$backendRoot = Join-Path $workspaceRoot 'backend'
$pythonPath = Join-Path $backendRoot '.venv\Scripts\python.exe'
$stdoutPath = Join-Path $backendRoot 'smoke-phase6-server.out.log'
$stderrPath = Join-Path $backendRoot 'smoke-phase6-server.err.log'
$baseUrl = "http://127.0.0.1:$Port"

if (-not (Test-Path -LiteralPath $pythonPath)) {
    throw 'Backend virtual environment is missing. Follow CONTRIBUTING.md first.'
}

Push-Location $backendRoot
$serverProcess = $null
try {
    $env:DJANGO_SETTINGS_MODULE = 'config.settings.test'
    & $pythonPath manage.py migrate --noinput | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Database migration failed.' }

    $createAdmin = "from apps.accounts.models import User; u,_=User.objects.get_or_create(email='phase6-smoke@example.com'); u.set_password('SmokeTestPassword123'); u.is_active=True; u.is_staff=True; u.is_superuser=True; u.save()"
    & $pythonPath manage.py shell --settings=config.settings.test -c $createAdmin | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Smoke administrator setup failed.' }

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

    $loginBody = @{ email = 'phase6-smoke@example.com'; password = 'SmokeTestPassword123' } | ConvertTo-Json
    $token = Invoke-RestMethod -Method Post -Uri "$baseUrl/api/v1/auth/token/" -ContentType 'application/json' -Body $loginBody
    $headers = @{ Authorization = "Bearer $($token.access)" }
    $suffix = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()

    $profile = Invoke-RestMethod -Uri "$baseUrl/api/v1/auth/me/" -Headers $headers
    if ('roles.manage' -notin $profile.permissions) { throw 'Administrator permission catalog is incomplete.' }

    $roles = Invoke-RestMethod -Uri "$baseUrl/api/v1/auth/roles/" -Headers $headers
    $viewer = $roles.results | Where-Object { $_.name -eq 'Viewer' } | Select-Object -First 1
    if (-not $viewer) { throw 'Seeded Viewer role was not returned.' }

    $userBody = @{
        email = "phase6-user-$suffix@example.com"
        display_name = 'Phase 6 Smoke Viewer'
        password = 'SmokeViewerPassword123'
        role_ids = @($viewer.id)
        is_active = $true
    } | ConvertTo-Json -Depth 4
    $accessUser = Invoke-RestMethod -Method Post -Uri "$baseUrl/api/v1/auth/access-users/" -Headers $headers -ContentType 'application/json' -Body $userBody
    if ('equipment.view' -notin $accessUser.effective_permissions) { throw 'Viewer effective permissions were not applied.' }

    $categoryBody = @{ code = "P6-$suffix"; name = 'Phase 6 Smoke Category'; is_active = $true } | ConvertTo-Json
    $category = Invoke-RestMethod -Method Post -Uri "$baseUrl/api/v1/inventory/categories/" -Headers $headers -ContentType 'application/json' -Body $categoryBody
    $equipmentBody = @{ equipment_id = "P6-EQ-$suffix"; name = 'Phase 6 Smoke Equipment'; category = $category.id; status = 'available'; custom_fields = @{} } | ConvertTo-Json -Depth 4
    $equipment = Invoke-RestMethod -Method Post -Uri "$baseUrl/api/v1/inventory/equipment/" -Headers $headers -ContentType 'application/json' -Body $equipmentBody

    $scheduledDate = [DateTime]::UtcNow.AddDays(1).ToString('yyyy-MM-dd')
    $calibrationBody = @{ equipment = $equipment.id; scheduled_date = $scheduledDate } | ConvertTo-Json
    $calibration = Invoke-RestMethod -Method Post -Uri "$baseUrl/api/v1/servicing/calibrations/" -Headers $headers -ContentType 'application/json' -Body $calibrationBody
    $calibration = Invoke-RestMethod -Method Post -Uri "$baseUrl/api/v1/servicing/calibrations/$($calibration.id)/start/" -Headers $headers -ContentType 'application/json' -Body '{}'
    $completeCalibration = @{ result = 'passed'; provider = 'Smoke Calibration Lab'; certificate_number = "CERT-$suffix"; notes = 'Smoke verification' } | ConvertTo-Json
    $calibration = Invoke-RestMethod -Method Post -Uri "$baseUrl/api/v1/servicing/calibrations/$($calibration.id)/complete/" -Headers $headers -ContentType 'application/json' -Body $completeCalibration
    if ($calibration.status -ne 'completed') { throw 'Calibration workflow did not complete.' }

    $maintenanceBody = @{ equipment = $equipment.id; maintenance_type = 'inspection'; title = 'Phase 6 smoke inspection'; description = 'Verify servicing API'; scheduled_date = $scheduledDate } | ConvertTo-Json
    $maintenance = Invoke-RestMethod -Method Post -Uri "$baseUrl/api/v1/servicing/maintenance/" -Headers $headers -ContentType 'application/json' -Body $maintenanceBody
    $maintenance = Invoke-RestMethod -Method Post -Uri "$baseUrl/api/v1/servicing/maintenance/$($maintenance.id)/start/" -Headers $headers -ContentType 'application/json' -Body '{}'
    $completeMaintenance = @{ resolution = 'Inspection completed successfully.'; cost = 0; return_to_service = $true } | ConvertTo-Json
    $maintenance = Invoke-RestMethod -Method Post -Uri "$baseUrl/api/v1/servicing/maintenance/$($maintenance.id)/complete/" -Headers $headers -ContentType 'application/json' -Body $completeMaintenance
    if ($maintenance.status -ne 'completed') { throw 'Maintenance workflow did not complete.' }

    Write-Output "SMOKE_OK user=$($accessUser.email) calibration=$($calibration.status) maintenance=$($maintenance.status)"
}
finally {
    if ($serverProcess -and -not $serverProcess.HasExited) { Stop-Process -Id $serverProcess.Id -Force }
    Start-Sleep -Milliseconds 300
    if (Test-Path -LiteralPath $stdoutPath) { Remove-Item -LiteralPath $stdoutPath }
    if (Test-Path -LiteralPath $stderrPath) { Remove-Item -LiteralPath $stderrPath }
    Pop-Location
}
