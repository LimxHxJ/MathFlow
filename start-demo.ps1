# Run from PowerShell at the project root, after installing backend requirements.
$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot 'backend')
$python = Join-Path $PWD '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw '먼저 README의 백엔드 설치를 완료하세요.' }
$db = Join-Path $PWD 'mathflow_demo.db'
if (-not (Test-Path $db)) { & $python -m app.demo_data; if ($LASTEXITCODE -ne 0) { throw '시연용 DB 생성 실패' } }
$env:MATHFLOW_DATABASE_URL = 'sqlite:///' + ($db -replace '\\','/')
$env:MATHFLOW_SHOWCASE = '1'
Remove-Item Env:MATHFLOW_SERVE_UI -ErrorAction SilentlyContinue
& $python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
