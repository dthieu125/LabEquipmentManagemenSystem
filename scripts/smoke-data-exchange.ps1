param(
    [int]$Port = 8767
)

$ErrorActionPreference = 'Stop'
$workspaceRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$backendRoot = Join-Path $workspaceRoot 'backend'
$pythonPath = Join-Path $backendRoot '.venv\Scripts\python.exe'
$stdoutPath = Join-Path $backendRoot 'smoke-data-exchange-server.out.log'
$stderrPath = Join-Path $backendRoot 'smoke-data-exchange-server.err.log'
$baseUrl = "http://127.0.0.1:$Port"
$suffix = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()
$tempRoot = Join-Path ([System.IO.Path]::GetTempPath()) "lab-equipment-phase4-$suffix"

if (-not (Test-Path -LiteralPath $pythonPath)) {
    throw 'Backend virtual environment is missing. Follow CONTRIBUTING.md first.'
}
if (-not (Get-Command curl.exe -ErrorAction SilentlyContinue)) {
    throw 'curl.exe is required for the multipart upload smoke test.'
}

New-Item -ItemType Directory -Path $tempRoot | Out-Null
$csvPath = Join-Path $tempRoot 'equipment-import.csv'
$exportPath = Join-Path $tempRoot 'equipment-export.csv'

Push-Location $backendRoot
$serverProcess = $null
try {
    $env:DJANGO_SETTINGS_MODULE = 'config.settings.test'
    & $pythonPath manage.py migrate --noinput | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Database migration failed.' }

    $createUser = "from apps.accounts.models import User; u,_=User.objects.get_or_create(email='exchange-smoke@example.com'); u.set_password('SmokeTestPassword123'); u.is_active=True; u.is_staff=True; u.is_superuser=True; u.save()"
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
        email = 'exchange-smoke@example.com'
        password = 'SmokeTestPassword123'
    } | ConvertTo-Json
    $tokenResponse = Invoke-RestMethod `
        -Method Post `
        -Uri "$baseUrl/api/v1/auth/token/" `
        -ContentType 'application/json' `
        -Body $loginBody
    $headers = @{ Authorization = "Bearer $($tokenResponse.access)" }

    $categoryBody = @{
        code = "EXCH-$suffix"
        name = 'Data Exchange Smoke Category'
        is_active = $true
    } | ConvertTo-Json
    $category = Invoke-RestMethod `
        -Method Post `
        -Uri "$baseUrl/api/v1/inventory/categories/" `
        -Headers $headers `
        -ContentType 'application/json' `
        -Body $categoryBody

    $locationBody = @{
        code = "EX-LAB-$suffix"
        name = 'Data Exchange Smoke Lab'
        location_type = 'lab'
        is_active = $true
    } | ConvertTo-Json
    $location = Invoke-RestMethod `
        -Method Post `
        -Uri "$baseUrl/api/v1/inventory/locations/" `
        -Headers $headers `
        -ContentType 'application/json' `
        -Body $locationBody

    $equipmentPrefix = "EXIMP-$suffix"
    $csvLines = @(
        'Equipment ID,Name,Category,Location,Manufacturer',
        "$equipmentPrefix-1,Imported Power Supply,$($category.code),$($location.code),Example Instruments",
        "$equipmentPrefix-2,Imported Oscilloscope,$($category.code),$($location.code),Example Instruments"
    )
    Set-Content -LiteralPath $csvPath -Value $csvLines -Encoding UTF8

    $uploadJson = & curl.exe `
        --silent `
        --show-error `
        --fail `
        -X POST `
        -H "Authorization: Bearer $($tokenResponse.access)" `
        -F "file=@$csvPath;type=text/csv" `
        "$baseUrl/api/v1/data-exchange/imports/preview/"
    if ($LASTEXITCODE -ne 0) { throw 'Import preview upload failed.' }
    $preview = $uploadJson | ConvertFrom-Json
    if ($preview.status -ne 'preview_ready' -or $preview.summary.total_rows -ne 2) {
        throw 'Import preview did not detect two rows.'
    }

    $confirmBody = @{
        mode = 'upsert'
        column_mapping = @{
            'Equipment ID' = 'equipment_id'
            'Name' = 'name'
            'Category' = 'category'
            'Location' = 'location'
            'Manufacturer' = 'manufacturer'
        }
    } | ConvertTo-Json -Depth 6
    $importResult = Invoke-RestMethod `
        -Method Post `
        -Uri "$baseUrl/api/v1/data-exchange/imports/$($preview.id)/confirm/" `
        -Headers $headers `
        -ContentType 'application/json' `
        -Body $confirmBody
    if ($importResult.status -ne 'completed' -or $importResult.summary.created -ne 2) {
        throw 'Import did not create both equipment records.'
    }

    $equipmentList = Invoke-RestMethod `
        -Uri "$baseUrl/api/v1/inventory/equipment/?search=$equipmentPrefix" `
        -Headers $headers
    if ($equipmentList.count -ne 2) { throw 'Imported equipment was not returned by search.' }

    $exportBody = @{
        file_format = 'csv'
        selected_fields = @('equipment_id', 'name', 'category', 'location', 'manufacturer')
        filters = @{ search = $equipmentPrefix }
    } | ConvertTo-Json -Depth 5
    $exportJob = Invoke-RestMethod `
        -Method Post `
        -Uri "$baseUrl/api/v1/data-exchange/exports/" `
        -Headers $headers `
        -ContentType 'application/json' `
        -Body $exportBody
    if ($exportJob.status -ne 'completed' -or $exportJob.row_count -ne 2) {
        throw 'Filtered export did not produce two rows.'
    }

    Invoke-WebRequest `
        -Uri "$baseUrl/api/v1/data-exchange/exports/$($exportJob.id)/download/" `
        -Headers $headers `
        -OutFile $exportPath `
        -UseBasicParsing
    $exportContent = Get-Content -LiteralPath $exportPath -Raw
    if ($exportContent -notmatch "$equipmentPrefix-1" -or $exportContent -notmatch "$equipmentPrefix-2") {
        throw 'Downloaded export does not contain both imported devices.'
    }

    Write-Output "SMOKE_OK import_job=$($preview.id) created=$($importResult.summary.created) export_job=$($exportJob.id) rows=$($exportJob.row_count)"
}
finally {
    if ($serverProcess -and -not $serverProcess.HasExited) {
        Stop-Process -Id $serverProcess.Id -Force
    }
    Start-Sleep -Milliseconds 300
    if (Test-Path -LiteralPath $stdoutPath) { Remove-Item -LiteralPath $stdoutPath }
    if (Test-Path -LiteralPath $stderrPath) { Remove-Item -LiteralPath $stderrPath }
    Pop-Location

    if (Test-Path -LiteralPath $tempRoot) {
        $resolvedTempRoot = (Resolve-Path -LiteralPath $tempRoot).Path
        $systemTempRoot = [System.IO.Path]::GetFullPath([System.IO.Path]::GetTempPath())
        if (-not $resolvedTempRoot.StartsWith($systemTempRoot)) {
            throw "Unexpected temporary path: $resolvedTempRoot"
        }
        Remove-Item -LiteralPath $resolvedTempRoot -Recurse
    }
}
