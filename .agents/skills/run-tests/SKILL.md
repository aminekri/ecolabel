---
name: run-tests
description: >-
  Run the full EcoLabel verification suite on Windows PowerShell: Python pytest
  suite, Node JS/Python parity check, and extension data sync check. Use whenever
  verifying changes, after regenerating derived tables, or before reporting a task.
---

# Run EcoLabel Tests

Run all three verification checks in order using Windows PowerShell syntax (do not chain with `&&`; check `$LASTEXITCODE` after each step).

## Steps

1. **Python unit & API tests:**
   ```powershell
   .venv\Scripts\python.exe -m pytest -q
   ```
   - On Windows, run with `BypassSandbox: true` (FastAPI `TestClient` triggers `asyncio.ProactorEventLoop._make_self_pipe` → loopback `socketpair`, which blocks inside the Windows sandbox).
   - Baseline expectation (before CSV update): `243 passed, 2 xfailed` on Python 3.11 (on Python 3.12, `test_expected_json_is_fresh` reports a 1-ULP `1e-15` float diff until `make_fixtures.py` is re-run; the 2 xfails are deliberate T20 classifier accuracy/math-prompt records).

2. **JS / Python parity tests:**
   ```powershell
   node tests/parity/parity.js
   ```
   - Expected final line: `PARITY OK: the browser logic gives the same answers as the Python engine`.
   - If derived tables or `extension/model.json` changed, regenerate parity fixtures first:
     ```powershell
     .venv\Scripts\python.exe tests/parity/make_fixtures.py
     ```

3. **Extension data sync check:**
   ```powershell
   .venv\Scripts\python.exe scripts/sync_extension_data.py --check
   ```
   - Expected: `ok` for both `extension/extension_tables.json` and `extension/model.json`, exit code `0`.
   - If `STALE`, run `/sync-extension-data` before re-checking.

## Reporting

Report exact pass/fail counts and exit codes for all three checks. Never summarize a failure as passing.
