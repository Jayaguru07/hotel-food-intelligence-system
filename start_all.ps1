# Starts MySQL 8.0 (port 3307), FastAPI Backend (port 8000), and React Frontend (port 5173)
$root = Split-Path -Parent $MyInvocation.MyCommand.Path

$mysqlListening = Test-NetConnection -ComputerName 127.0.0.1 -Port 3307 -InformationLevel Quiet
if (-not $mysqlListening) {
  Write-Host "Starting local MySQL 8.0 on port 3307..."
  Start-Process -FilePath "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysqld.exe" `
    -ArgumentList '--no-defaults', "--datadir=$root/.mysql_data", '--port=3307', '--bind-address=127.0.0.1', '--log-error-verbosity=3' `
    -WindowStyle Minimized
  Start-Sleep -Seconds 3
}

$apiListening = Test-NetConnection -ComputerName 127.0.0.1 -Port 8000 -InformationLevel Quiet
if (-not $apiListening) {
  Write-Host "Starting FastAPI backend on http://127.0.0.1:8000..."
  Start-Process -FilePath "$root\backend\.venv\Scripts\uvicorn.exe" `
    -ArgumentList 'app.main:app', '--reload', '--host', '127.0.0.1', '--port', '8000' `
    -WorkingDirectory "$root\backend"
  Start-Sleep -Seconds 2
}

Write-Host "Starting React frontend on http://localhost:5173..."
Set-Location "$root\frontend"
npm run dev
