# Chạy dashboard tại http://localhost:8000
$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
& "$root\.venv\Scripts\python.exe" -m uvicorn app.main:app --app-dir "$root\backend" --host 0.0.0.0 --port 8000
