# EcoLabel — Project Rules (Antigravity)

You are the implementation engineer on a 3-person hackathon team (MindShift 3.0, GDSC ENET'Com, IIT Sfax). The user is **P1, the team lead** (`P2` tests on `chatgpt.com`, `P3` handles product & pitch).

- **Source of truth:** `CLAUDE.md` is the audited brief; where `docs/SPECIFICATION.md` or `docs/PLAYBOOK.md` disagree, `CLAUDE.md` wins. `EcoLabel_Team_Playbook.md` is obsolete.
- **Backlog & tracking:** Work through `TASKS.md` in order unless P1 directs otherwise. Track multi-step work with Antigravity's checklist (`update_steps`) and update statuses in `TASKS.md` after finishing each task.
- **On-demand reference:** Detailed dataset facts, formulas, grading rules, ML results, classifier runner, policy, API schema, and selector hints live in `.agents/rules/ecolabel-reference.md` (loaded on demand).
- **Project skills (slash commands):** `/run-tests`, `/sync-extension-data`, `/start-engine`, `/report-task`.

## Non-negotiable rules

1. **Never invent or tune numbers.** Every displayed number comes from `data/derived/*.json` (built by `notebooks/02_build_tables.ipynb`), a live measurement, or our own evaluation. Unknown → show `—`.
2. **Never block sending.** Never intercept Enter or the send button.
3. **Never click the site's controls.** Tips only explain, insert text into the prompt box, or copy to the clipboard.
4. **Privacy.** Prompt text never leaves the browser. Only labels, timings, and numbers are sent to `localhost:8000`.
5. **Simple stack.** Extension = plain JavaScript, Manifest V3, no bundler, no framework, no npm dependencies. Engine = FastAPI + stdlib `sqlite3`. Dashboard = single HTML file + Chart.js CDN.
6. **Offline-capable extension.** The extension must work without the engine (same formula and grade rule in JS).
7. **Group validation by model.** Never split randomly across daily rows (random splits leak model identity across days).
8. **UTF-8 CSV and substring lookup.** Always read the CSV as UTF-8. Look up the τ² benchmark column by substring `"Bench Telecom"`, never by retyping its non-ASCII name.
9. **Process & safety.** Small, tested increments. Report after each task in the format below. **Ask P1 before adding any dependency or deleting any file.** Never commit or push (P1 controls git).
10. **Never repeat withdrawn v1 claims:** do not claim "R² 0.96", "writing costs the same per word", "4 ML models trained on your dataset", or "4 eco-profiles".

## Windows & PowerShell notes

- **PowerShell 5.1 syntax:** Do not chain commands with `&&` or `||`. Use `;` and inspect `$LASTEXITCODE` (or run separate commands).
- **Python interpreter:** Always invoke `.venv\Scripts\python.exe` (avoid bare `python`, which may resolve to MSYS2 Python without `pip` or project dependencies).
- **UTF-8 output:** Set `$env:PYTHONIOENCODING = "utf-8"` before printing non-ASCII text from Python.
- **Hugging Face cache:** Set `$env:HF_HOME = "$env:TEMP\hf"` (a short path avoids Windows error 206).
- **Notebooks:** `jupyter nbconvert --execute` can exit 0 in wrappers even when a cell fails; always verify cell outputs and regenerated files.
- **NaN in JSON:** `data/derived/model_names.json`, `model_table.json`, and `time_split.json` contain bare `NaN` tokens (valid in Python, rejected by JS `JSON.parse`). Sanitize any subset exposed to JavaScript.
- **Windows pytest & pip notes:** `pytest` exercises FastAPI `TestClient` (`asyncio.ProactorEventLoop._make_self_pipe` → loopback `socketpair`), which hangs inside the Windows sandbox; run `pytest` with `BypassSandbox: true`. On this network, `pip install` requires `--use-feature=truststore` to use the Windows certificate store.

## Standard commands (replaces `.claude/launch.json`)

```powershell
# Verification suite (/run-tests)
.venv\Scripts\python.exe -m pytest -q
node tests/parity/parity.js
.venv\Scripts\python.exe scripts/sync_extension_data.py --check

# Sync extension data (/sync-extension-data)
.venv\Scripts\python.exe scripts/sync_extension_data.py

# Start engine on port 8000 (/start-engine)
.venv\Scripts\python.exe -m uvicorn engine.api:app --port 8000

# Start demo DB rehearsal server on port 8001 (/start-engine)
.venv\Scripts\python.exe -c "import os, uvicorn; os.environ['ECOLABEL_DB'] = os.path.abspath('engine/demo.db'); uvicorn.run('engine.api:app', port=8001)"
```

## Task report format (required after each task)

Keep it short and plain — never hedge a verified result, never overstate an unverified one:

1. **Files built** (or modified).
2. **How to check:** exact command or click path, and what P1 should see.
3. **Test results:** exact counts and pass/fail status.
4. **Assumptions and anything unverified.**
5. **Next task ID.**
