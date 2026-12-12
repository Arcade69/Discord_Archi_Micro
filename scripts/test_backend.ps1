$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot

Push-Location $projectRoot
try {
    & (Join-Path $PSScriptRoot "test_core.ps1")
    if ($LASTEXITCODE -ne 0) {
        throw "La suite Core a echoue."
    }

    Get-Content -Raw (Join-Path $PSScriptRoot "..\tests\backend\test_gateway.py") |
        docker compose exec -T gateway python -
    if ($LASTEXITCODE -ne 0) {
        throw "La suite Gateway a echoue."
    }

    Get-Content -Raw (Join-Path $PSScriptRoot "..\tests\backend\test_realtime.py") |
        docker compose exec -T realtime python -
    if ($LASTEXITCODE -ne 0) {
        throw "La suite Realtime a echoue."
    }

    Write-Host "OK: suites Core, Gateway et Realtime reussies."
}
finally {
    Pop-Location
}
