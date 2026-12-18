# MAVRICK — local-first starter

This is the first foundation milestone: a single-chat React UI, FastAPI backend,
Ollama connection, streaming responses and persistent SQLite conversation history.

## Requirements
- Windows 10/11
- Docker Desktop running with Linux containers
- Ollama running on Windows
- `qwen3:1.7b` available locally (`ollama list`)

## Start
Open PowerShell in this folder and run:

```powershell
.\start.ps1
```

Then open http://localhost:8000.

## Stop
```powershell
docker compose down
```

## Logs
```powershell
docker compose logs -f
```

## Data
Conversation history is stored in `.\data\mavrick.db` on the Windows host.
Rebuilding containers does not remove this folder.

## Current limitations
This starter does NOT yet control the Windows desktop, browse websites, create
accounts, use email services, or autonomously learn new skills. Those are later
modules. It is intentionally honest about its current capabilities.

## Security
The app is currently intended for localhost use only. Do not expose port 8000
to the Internet. Do not put passwords or API keys into chat. Desktop control
and credential storage must be implemented as separately permissioned modules.
