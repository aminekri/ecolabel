---
name: sync-extension-data
description: >-
  Synchronize EcoLabel derived tables and validate model.json inside extension/
  using scripts/sync_extension_data.py, then confirm sync and JS/Python parity.
  Use after re-running notebook 02 or notebook 03, or whenever --check reports STALE.
---

# Sync Extension Data

Copy `data/derived/extension_tables.json` into `extension/extension_tables.json` (adding `per_second_range` from `engine.footprint`) and validate `extension/model.json` (< 3 MB, valid schema and task classes).

## Steps

1. **Sync tables and validate `model.json`:**
   ```powershell
   .venv\Scripts\python.exe scripts/sync_extension_data.py
   ```
   - To install a newly exported model from another path at the same time:
     ```powershell
     .venv\Scripts\python.exe scripts/sync_extension_data.py --model PATH_TO_MODEL.json
     ```

2. **Confirm sync status (read-only check):**
   ```powershell
   .venv\Scripts\python.exe scripts/sync_extension_data.py --check
   ```
   - Expected: exit code `0`, `ok` for both files.

3. **Re-verify JS/Python parity:**
   ```powershell
   node tests/parity/parity.js
   ```
   - If `data/derived/*.json` or `extension/model.json` changed intentionally, refresh fixtures first with `.venv\Scripts\python.exe tests/parity/make_fixtures.py` and re-run `node tests/parity/parity.js`.
