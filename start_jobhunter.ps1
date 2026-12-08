$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $RootDir "backend"
$FrontendDir = Join-Path $RootDir "frontend"
$VenvPython = Join-Path $BackendDir "venv\Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    Write-Error "No se encontró el entorno virtual de Python en: $VenvPython"
    exit 1
}

if (-not (Test-Path (Join-Path $FrontendDir "node_modules"))) {
    Write-Host "Instalando dependencias de frontend..." -ForegroundColor Yellow
    Push-Location $FrontendDir
    npm install
    Pop-Location
}

Write-Host "Iniciando Backend de JobHunter en http://127.0.0.1:8090 ..." -ForegroundColor Cyan
$BackendCmd = "Set-Location '$BackendDir'; & '$VenvPython' -m uvicorn server:app --host 127.0.0.1 --port 8090"
Start-Process powershell -ArgumentList "-NoExit", "-Command", $BackendCmd

Write-Host "Iniciando Frontend de JobHunter en http://localhost:5173 ..." -ForegroundColor Cyan
$FrontendCmd = "Set-Location '$FrontendDir'; npm run dev -- --host localhost --port 5173"
Start-Process powershell -ArgumentList "-NoExit", "-Command", $FrontendCmd

Write-Host "Esperando a que los servidores respondan..." -ForegroundColor Gray
$backendReady = $false
$frontendReady = $false

for ($i = 0; $i -lt 30; $i++) {
    if (-not $backendReady) {
        try {
            $resp = Invoke-WebRequest -Uri "http://127.0.0.1:8090/api/health" -UseBasicParsing -TimeoutSec 2
            if ($resp.StatusCode -eq 200) { $backendReady = $true }
        } catch {}
    }
    if (-not $frontendReady) {
        try {
            $resp = Invoke-WebRequest -Uri "http://localhost:5173/agents" -UseBasicParsing -TimeoutSec 2
            if ($resp.StatusCode -eq 200) { $frontendReady = $true }
        } catch {}
    }
    if ($backendReady -and $frontendReady) { break }
    Start-Sleep -Seconds 1
}

if ($backendReady -and $frontendReady) {
    Write-Host "JobHunter listo. Abriendo navegador en http://localhost:5173 ..." -ForegroundColor Green
    Start-Process "http://localhost:5173"
} else {
    Write-Warning "Uno de los servicios tardó en responder (Backend=$backendReady, Frontend=$frontendReady). Revisa las ventanas abiertas."
}
