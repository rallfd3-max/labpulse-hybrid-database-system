$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
if (!(Test-Path -LiteralPath '.env')) {
    $jwtKey = [Convert]::ToHexString([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
    $simKey = [Convert]::ToHexString([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(24))
    $dbKey = [Convert]::ToHexString([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(16))
    $demoKey = 'LabPulse-Demo-2026!'
    @("POSTGRES_USER=labpulse", "POSTGRES_DB=labpulse", "POSTGRES_PASSWORD=$dbKey", "JWT_SECRET=$jwtKey", "SIMULATOR_API_KEY=$simKey", "DEMO_PASSWORD=$demoKey") | Set-Content -LiteralPath '.env' -Encoding utf8
}
docker compose up -d --build
if ($LASTEXITCODE -ne 0) { throw 'Compose startup failed' }
docker compose exec api python -m app.seed
docker compose exec api python -m app.catalog_seed
