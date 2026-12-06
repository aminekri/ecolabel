---
name: start-engine
description: >-
  Start the local EcoLabel FastAPI engine on port 8000 or the demo-database
  rehearsal server on port 8001 (replaces .claude/launch.json). Use when the user
  wants to run the API, view /dashboard or /docs, or rehearse with engine/demo.db.
---

# Start EcoLabel Engine

Replaces the two server entries from `.claude/launch.json` (`ecolabel-engine` on port 8000 and `ecolabel-demo-db` on port 8001).

## Commands (Windows PowerShell)

### 1. Default engine (port 8000)
```powershell
.venv\Scripts\python.exe -m uvicorn engine.api:app --port 8000
```
- Dashboard: `http://localhost:8000/dashboard`
- API docs: `http://localhost:8000/docs`
- Health check: `http://localhost:8000/health`

### 2. Demo database rehearsal server (port 8001)
Uses `engine/demo.db` via `ECOLABEL_DB` without touching the default database:
```powershell
.venv\Scripts\python.exe -c "import os, uvicorn; os.environ['ECOLABEL_DB'] = os.path.abspath('engine/demo.db'); uvicorn.run('engine.api:app', port=8001)"
```
- Dashboard: `http://localhost:8001/dashboard`
- API docs: `http://localhost:8001/docs`

## Sandbox & verification notes on Windows

- **If the user wants to open `localhost:8000` or `localhost:8001` in their own browser:** inform the user it must run outside the sandbox and launch with `BypassSandbox: true` and `IsDaemon: true`.
- **If only testing endpoints automatically inside the sandbox:** start the server and probe `/health` within the same command, then stop it (Windows sandboxed servers are not reachable from subsequent commands or the host browser).
- To load the unpacked Chrome extension (once T30+ exist): open `chrome://extensions` → enable Developer mode → Load unpacked → select `extension/`.
