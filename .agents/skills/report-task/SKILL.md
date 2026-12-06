---
name: report-task
description: >-
  Format and deliver a concise EcoLabel task completion report to P1 following
  CLAUDE.md section 10, after verifying tests and updating TASKS.md. Use at the
  end of every completed task or milestone step.
---

# Report Finished Task to P1

Use this checklist whenever wrapping up a task for P1.

## Before writing the report

1. Update the completed task's status in `TASKS.md` (`✅` done, `🔄` built/open decision, or `⛔` blocked with exact blocker).
2. Update Antigravity's checklist (`update_steps`) so all finished steps are marked `done`.
3. Verify no unapproved dependencies were added, no unapproved files were deleted, and no `git commit` or `git push` was run.

## Required report format (`CLAUDE.md` §10)

Keep it concise, factual, and direct. Never hedge a verified result and never overstate an unverified one.

1. **Files built:** clickable file links to every created or modified file.
2. **How to check:** exact PowerShell command(s) or UI click path, plus the exact output P1 should see.
3. **Test results:** exact counts from `pytest -q`, `node tests/parity/parity.js`, and `sync_extension_data.py --check` (or note why any check was skipped).
4. **Assumptions and anything unverified:** list open decisions, missing inputs, or untested paths plainly.
5. **Next task ID:** name the next task ID from `TASKS.md` (or ask for the specific approval/input needed to proceed).
