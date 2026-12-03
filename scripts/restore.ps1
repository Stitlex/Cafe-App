# Відновлення БД «Кафе» з резервної копії
# Запуск: .\scripts\restore.ps1 cafe_20261129_2100.dump
param([Parameter(Mandatory = $true)][string]$File)
docker compose stop app
docker compose exec -T db pg_restore -U cafe_owner -d cafe --clean --if-exists --single-transaction "/backups/$File"
docker compose start app
if ($LASTEXITCODE -eq 0) { Write-Host "Базу відновлено з backups\$File" }
