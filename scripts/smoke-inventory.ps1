param(
    [int]$Port = 8765
)

$ErrorActionPreference = 'Stop'
$workspaceRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$backendRoot = Join-Path $workspaceRoot 'backend'
$pythonPath = Join-Path $backendRoot '.venv\Scripts\python.exe'
$stdoutPath = Join-Path $backendRoot 'smoke-server.out.log'
$stderrPath = Join-Path $backendRoot 'smoke-server.err.log'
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

    $createUser = "from apps.accounts.models import User; u,_=User.objects.get_or_create(email='smoke@example.com'); u.set_password('SmokeTestPassword123'); u.is_active=True; u.is_staff=True; u.is_superuser=True; u.save()"
    & $pythonPath manage.py shell --settings=config.settings.test -c $createUser | Out-Null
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
            if ($health.status -eq 'healthy') {
                $ready = $true
                break
            }
        }
        catch {
            Start-Sleep -Milliseconds 500
        }
    }
    if (-not $ready) { throw 'Smoke server did not become ready.' }

    $loginBody = @{
        email = 'smoke@example.com'
        password = 'SmokeTestPassword123'
    } | ConvertTo-Json
    $token = Invoke-RestMethod `
        -Method Post `
        -Uri "$baseUrl/api/v1/auth/token/" `
        -ContentType 'application/json' `
        -Body $loginBody
    $headers = @{ Authorization = "Bearer $($token.access)" }
    $suffix = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()

    $categoryBody = @{
        code = "SMOKE-$suffix"
        name = 'Smoke Test Category'
        is_active = $true
    } | ConvertTo-Json
    $category = Invoke-RestMethod `
        -Method Post `
        -Uri "$baseUrl/api/v1/inventory/categories/" `
        -Headers $headers `
        -ContentType 'application/json' `
        -Body $categoryBody

    $locationBody = @{
        code = "SMK-$suffix"
        name = 'Smoke Test Lab'
        location_type = 'lab'
        is_active = $true
    } | ConvertTo-Json
    $location = Invoke-RestMethod `
        -Method Post `
        -Uri "$baseUrl/api/v1/inventory/locations/" `
        -Headers $headers `
        -ContentType 'application/json' `
        -Body $locationBody

    $fieldKey = "smoke_part_$suffix"
    $fieldBody = @{
        field_key = $fieldKey
        label = 'Smoke Part Number'
        field_type = 'text'
        scope = 'category'
        category = $category.id
        required = $true
        is_reusable = $true
        is_active = $true
    } | ConvertTo-Json
    Invoke-RestMethod `
        -Method Post `
        -Uri "$baseUrl/api/v1/inventory/custom-fields/" `
        -Headers $headers `
        -ContentType 'application/json' `
        -Body $fieldBody | Out-Null

    $customValues = @{}
    $customValues[$fieldKey] = 'PN-SMOKE'
    $equipmentBody = @{
        equipment_id = "EQ-$suffix"
        name = 'Smoke Test Equipment'
        category = $category.id
        status = 'available'
        current_location = $location.id
        custom_fields = $customValues
    } | ConvertTo-Json -Depth 5
    $equipment = Invoke-RestMethod `
        -Method Post `
        -Uri "$baseUrl/api/v1/inventory/equipment/" `
        -Headers $headers `
        -ContentType 'application/json' `
        -Body $equipmentBody

    $list = Invoke-RestMethod `
        -Uri "$baseUrl/api/v1/inventory/equipment/?search=$($equipment.equipment_id)" `
        -Headers $headers
    if ($list.count -ne 1) { throw 'Created equipment was not returned by search.' }

    Write-Output "SMOKE_OK equipment_id=$($equipment.equipment_id) custom_field=$fieldKey count=$($list.count)"
}
finally {
    if ($serverProcess -and -not $serverProcess.HasExited) {
        Stop-Process -Id $serverProcess.Id -Force
    }
    Start-Sleep -Milliseconds 300
    if (Test-Path -LiteralPath $stdoutPath) { Remove-Item -LiteralPath $stdoutPath }
    if (Test-Path -LiteralPath $stderrPath) { Remove-Item -LiteralPath $stderrPath }
    Pop-Location
}
