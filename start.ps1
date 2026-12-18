$ErrorActionPreference = "Stop"
Write-Host ""
Write-Host "  MAVRICK - Local AI workspace" -ForegroundColor Cyan
Write-Host "  --------------------------------" -ForegroundColor DarkCyan

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    throw "Docker command not found. Install/start Docker Desktop first."
}
docker info *> $null
if ($LASTEXITCODE -ne 0) {
    throw "Docker Desktop is not running. Start Docker Desktop and run this script again."
}

try {
    $tags = Invoke-RestMethod "http://localhost:11434/api/tags" -TimeoutSec 5
} catch {
    throw "Ollama is not reachable at localhost:11434. Start Ollama first."
}
$model = "qwen3:1.7b"
if (-not ($tags.models | Where-Object { $_.name -eq $model })) {
    throw "Model $model is not installed. Run: ollama pull $model"
}

Write-Host "Building and starting MAVRICK..." -ForegroundColor Yellow
docker compose up -d --build
if ($LASTEXITCODE -ne 0) { throw "Docker Compose failed. See the error above." }

Write-Host ""
Write-Host "MAVRICK is starting. Open http://localhost:8000" -ForegroundColor Green
Write-Host "To view logs: docker compose logs -f"
Write-Host "To stop:      docker compose down"
Start-Sleep -Seconds 3
Start-Process "http://localhost:8000"
