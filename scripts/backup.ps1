# Резервне копіювання БД «Кафе» (pg_dump у custom-форматі)
# Запуск: .\scripts\backup.ps1
$stamp = Get-Date -Format "yyyyMMdd_HHmm"
$file = "cafe_$stamp.dump"
New-Item -ItemType Directory -Force "$PSScriptRoot\..\backups" | Out-Null
docker compose exec -T db pg_dump -U cafe_owner -d cafe -F c -f "/backups/$file"
if ($LASTEXITCODE -eq 0) { Write-Host "Резервну копію збережено: backups\$file" }
