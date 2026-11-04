# FILE | Menjalankan Flask dengan database XAMPP

$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$taskflowPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'

# BAGIAN | Periksa virtual environment
if (-not (Test-Path -LiteralPath $taskflowPython)) {
    throw 'Virtual environment belum tersedia. Ikuti setup pada README.md.'
}

# BAGIAN | Periksa koneksi sebelum server mulai
& $taskflowPython -m flask --app app check-db
if ($LASTEXITCODE -ne 0) { throw 'Jalankan MySQL di XAMPP Control Panel, lalu periksa .env dan hasil import SQL.' }

# BAGIAN | Jalankan server lokal
Write-Host 'Database memakai server yang sudah dijalankan di XAMPP; launcher tidak menyalakan server port 3307.'
Write-Host 'TaskFlow: http://127.0.0.1:5000. Tekan Ctrl+C untuk menghentikan Flask. Kelola database melalui XAMPP.'
& $taskflowPython -m flask --app app run --host 127.0.0.1 --port 5000
