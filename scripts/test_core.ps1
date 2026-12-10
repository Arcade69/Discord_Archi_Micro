$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot

Push-Location $projectRoot
try {
    if (-not (Test-Path ".env")) {
        throw "Fichier .env absent. Copiez d'abord .env.example vers .env puis remplissez les variables Firebase et POSTGRES_PASSWORD."
    }

    cmd.exe /d /s /c "docker compose config --quiet >nul 2>&1"
    if ($LASTEXITCODE -ne 0) {
        throw "Le fichier .env est incomplet. Renseignez POSTGRES_PASSWORD et toutes les variables VITE_FIREBASE_* requises."
    }

    docker compose exec -T core python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health/ready', timeout=3)"
    if ($LASTEXITCODE -ne 0) {
        throw "Le conteneur core n'est pas pret. Lancez d'abord: docker compose up --build -d"
    }

    $keepTestData = if ($env:KEEP_TEST_DATA) { $env:KEEP_TEST_DATA } else { "0" }
    Get-Content -Raw (Join-Path $PSScriptRoot "test_core.py") |
        docker compose exec -T -e "KEEP_TEST_DATA=$keepTestData" core python -

    if ($LASTEXITCODE -ne 0) {
        throw "Le test du Core a echoue."
    }
}
finally {
    Pop-Location
}
