param([ValidateSet('api','worker','seed','migrate','test')][string]$Task='api')
$ErrorActionPreference='Stop'
Push-Location (Split-Path $PSScriptRoot -Parent)
Get-Content .env | ForEach-Object { if ($_ -match '^([^#=]+)=(.*)$') { [Environment]::SetEnvironmentVariable($matches[1],$matches[2],'Process') } }
$env:DATABASE_URL="postgresql+psycopg://$($env:POSTGRES_USER):$($env:POSTGRES_PASSWORD)@localhost:5432/$($env:POSTGRES_DB)"
$env:MONGO_URL='mongodb://localhost:27017'
$env:REDIS_URL='redis://localhost:6379/0'
Set-Location backend
$pythonPath=Join-Path (Split-Path $PSScriptRoot -Parent) '.venv/Scripts/python.exe'
switch ($Task) {
    api { & $pythonPath -m uvicorn app.main:app --host 127.0.0.1 --port 8000 }
    worker { & $pythonPath -m app.worker }
    seed { & $pythonPath -m app.seed }
    migrate { & $pythonPath -m alembic upgrade head }
    test { & $pythonPath -m pytest -q --junitxml=../docs/evidence/pytest.xml }
}
$resultCode=$LASTEXITCODE
Pop-Location
if ($resultCode -ne 0) { throw "Backend $Task failed with exit code $resultCode" }
