param(
    [int]$Port = 8766
)

$ErrorActionPreference = 'Stop'
$workspaceRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$backendRoot = Join-Path $workspaceRoot 'backend'
$pythonPath = Join-Path $backendRoot '.venv\Scripts\python.exe'
$stdoutPath = Join-Path $backendRoot 'smoke-custody-server.out.log'
$stderrPath = Join-Path $backendRoot 'smoke-custody-server.err.log'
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

    $createUsers = "from apps.accounts.models import User; admin,_=User.objects.get_or_create(email='custody-smoke@example.com'); admin.set_password('SmokeTestPassword123'); admin.is_active=True; admin.is_staff=True; admin.is_superuser=True; admin.save(); borrower,_=User.objects.get_or_create(email='smoke-borrower@example.com'); borrower.display_name='Alex Smoke Borrower'; borrower.is_active=True; borrower.save()"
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
        email = 'custody-smoke@example.com'
        password = 'SmokeTestPassword123'
    } | ConvertTo-Json
    $token = Invoke-RestMethod `
        -Method Post `
        -Uri "$baseUrl/api/v1/auth/token/" `
        -ContentType 'application/json' `
        -Body $loginBody
    $headers = @{ Authorization = "Bearer $($token.access)" }
    $suffix = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()

    $borrowers = Invoke-RestMethod `
        -Uri "$baseUrl/api/v1/auth/users/?search=smoke-borrower%40example.com" `
        -Headers $headers
    if ($borrowers.count -ne 1) { throw 'Smoke borrower was not returned by the directory.' }
    $borrower = $borrowers.results[0]

    $categoryBody = @{
        code = "CUST-$suffix"
        name = 'Custody Smoke Category'
        is_active = $true
    } | ConvertTo-Json
    $category = Invoke-RestMethod `
        -Method Post `
        -Uri "$baseUrl/api/v1/inventory/categories/" `
        -Headers $headers `
        -ContentType 'application/json' `
        -Body $categoryBody

    $locationBody = @{
        code = "RET-$suffix"
        name = 'Custody Smoke Return Lab'
        location_type = 'lab'
        is_active = $true
    } | ConvertTo-Json
    $location = Invoke-RestMethod `
        -Method Post `
        -Uri "$baseUrl/api/v1/inventory/locations/" `
        -Headers $headers `
        -ContentType 'application/json' `
        -Body $locationBody

    $equipmentBody = @{
        equipment_id = "CUST-EQ-$suffix"
        name = 'Custody Smoke Equipment'
        category = $category.id
        status = 'available'
        current_location = $location.id
        custom_fields = @{}
    } | ConvertTo-Json -Depth 5
    $equipment = Invoke-RestMethod `
        -Method Post `
        -Uri "$baseUrl/api/v1/inventory/equipment/" `
        -Headers $headers `
        -ContentType 'application/json' `
        -Body $equipmentBody

    $checkoutBody = @{
        borrower = $borrower.id
        items = @(
            @{
                equipment = $equipment.id
                checkout_condition = 'Operational'
            }
        )
        purpose = 'Custody HTTP smoke test'
        due_at = [DateTime]::UtcNow.AddDays(7).ToString('o')
        destination_type = 'outside_lab'
        destination_location = $null
        external_destination = 'Customer Site Smoke'
        notes = 'Automated smoke checkout'
    } | ConvertTo-Json -Depth 6
    $checkout = Invoke-RestMethod `
        -Method Post `
        -Uri "$baseUrl/api/v1/custody/transactions/" `
        -Headers $headers `
        -ContentType 'application/json' `
        -Body $checkoutBody
    if ($checkout.status -ne 'open' -or $checkout.open_item_count -ne 1) {
        throw 'Checkout transaction did not remain open with one outstanding item.'
    }

    $checkedOutEquipment = Invoke-RestMethod `
        -Uri "$baseUrl/api/v1/inventory/equipment/$($equipment.id)/" `
        -Headers $headers
    if ($checkedOutEquipment.status -ne 'checked_out') { throw 'Equipment was not checked out.' }
    if ($checkedOutEquipment.current_custodian -ne $borrower.id) {
        throw 'Equipment custodian was not updated.'
    }
    if ($checkedOutEquipment.current_external_location -ne 'Customer Site Smoke') {
        throw 'External destination was not stored.'
    }
    if ($null -ne $checkedOutEquipment.current_location) {
        throw 'Outside-lab equipment still has an internal location.'
    }

    $checkoutMovements = Invoke-RestMethod `
        -Uri "$baseUrl/api/v1/custody/movements/?equipment=$($equipment.id)" `
        -Headers $headers
    if ($checkoutMovements.count -ne 1 -or $checkoutMovements.results[0].movement_type -ne 'checkout') {
        throw 'Checkout movement was not recorded.'
    }

    $returnBody = @{
        return_location = $location.id
        items = @(
            @{
                item_id = $checkout.items[0].id
                return_condition = 'good'
                return_notes = 'Returned by automated smoke test'
            }
        )
    } | ConvertTo-Json -Depth 5
    $returned = Invoke-RestMethod `
        -Method Post `
        -Uri "$baseUrl/api/v1/custody/transactions/$($checkout.id)/return/" `
        -Headers $headers `
        -ContentType 'application/json' `
        -Body $returnBody
    if ($returned.status -ne 'returned' -or $returned.open_item_count -ne 0) {
        throw 'Return did not close the transaction.'
    }

    $returnedEquipment = Invoke-RestMethod `
        -Uri "$baseUrl/api/v1/inventory/equipment/$($equipment.id)/" `
        -Headers $headers
    if ($returnedEquipment.status -ne 'available') { throw 'Returned equipment is not available.' }
    if ($null -ne $returnedEquipment.current_custodian) { throw 'Custodian was not cleared.' }
    if ($returnedEquipment.current_location -ne $location.id) { throw 'Return location was not stored.' }
    if ($returnedEquipment.current_external_location -ne '') {
        throw 'External destination was not cleared.'
    }

    $allMovements = Invoke-RestMethod `
        -Uri "$baseUrl/api/v1/custody/movements/?equipment=$($equipment.id)" `
        -Headers $headers
    $movementTypes = @($allMovements.results | ForEach-Object { $_.movement_type })
    if ($allMovements.count -ne 2 -or 'checkout' -notin $movementTypes -or 'return' -notin $movementTypes) {
        throw 'Complete checkout and return movement history was not recorded.'
    }

    Write-Output "SMOKE_OK transaction=$($checkout.transaction_number) equipment_id=$($equipment.equipment_id) movements=$($allMovements.count) status=$($returned.status)"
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
