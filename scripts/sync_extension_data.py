"""Copy the data files the Chrome extension needs into ``extension/`` (and check them).

    python scripts/sync_extension_data.py                  copy extension_tables.json, then validate model.json
    python scripts/sync_extension_data.py --check          change nothing; exit 1 if the extension copy is stale or a file is invalid
    python scripts/sync_extension_data.py --model PATH     also install a model.json from PATH (validated first)

* ``data/derived/extension_tables.json`` (built by notebook 02) is copied to ``extension/extension_tables.json`` with ONE
  addition: ``per_second_range`` (CO2 and water per second at the minimum and maximum GPU utilisation of each site's host,
  from the same formula as the engine, ``engine.footprint``).  The browser's offline "measured grade" needs it for the
  grade range; the prediction range comes from the table's own ``seconds_range`` (P25-P75).  Run this after every re-run
  of notebook 02.
* ``extension/model.json`` is written there directly by the training notebook.  If it is missing the script only warns
  ("not trained yet"); if it exists it must be a well-formed model under 3 MB, otherwise the script fails.

The extension is plain JavaScript with no bundler, so these two files are its whole data layer.  Nothing here reads the
75 MB CSV and nothing is invented: the table is copied, the added ranges come from the engine's formula, and a malformed
file is rejected, never repaired.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))  # so `engine` imports when run as a script

TABLES_NAME = "extension_tables.json"
MODEL_NAME = "model.json"
MAX_MODEL_BYTES = 3_000_000  # TASKS.md T20: model.json < 3 MB (it is downloaded with the extension)
TABLE_KEYS = {"per_second", "thresholds", "site_reference", "writing_s_per_token", "output_tokens", "policy", "policy_evidence", "rules"}
MODEL_KEYS = {"ngram_range", "vocabulary", "idf", "classes", "coef", "intercept"}  # "length" is optional


def _load(path: Path) -> dict:
    with path.open(encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError("top level is not a JSON object")
    return data


def validate_tables(path: Path) -> list[str]:
    """Problems with an extension_tables.json (empty list = fine)."""
    try:
        data = _load(path)
    except (OSError, ValueError) as e:
        return [f"{path.name}: cannot read it ({e})"]
    missing = sorted(TABLE_KEYS - set(data))
    return [f"{path.name}: missing keys {missing}"] if missing else []


def per_second_range() -> dict:
    """CO2 (g) and water (mL) per second at U_min and U_max for each site, 5 decimals like ``per_second``."""
    from engine.config import SITE_HOST
    from engine.footprint import footprint

    out = {}
    for site, (host, size) in SITE_HOST.items():
        fp = footprint(1.0, host, size)
        out[site] = {"co2_g": [round(x, 5) for x in fp["co2_range"]], "water_ml": [round(x, 5) for x in fp["water_range"]]}
    return out


def validate_model(path: Path) -> list[str]:
    """Problems with a model.json (empty list = fine): size, keys and the shapes the JS runner indexes into."""
    from engine import config

    if path.stat().st_size >= MAX_MODEL_BYTES:
        return [f"{path.name}: {path.stat().st_size / 1e6:.2f} MB, the limit is {MAX_MODEL_BYTES / 1e6:.0f} MB"]
    try:
        m = _load(path)
    except (OSError, ValueError) as e:
        return [f"{path.name}: cannot read it ({e})"]
    missing = sorted(MODEL_KEYS - set(m))
    if missing:
        return [f"{path.name}: missing keys {missing}"]
    problems = []
    n_feat, n_cls = len(m["idf"]), len(m["classes"])
    if len(m["vocabulary"]) != n_feat:
        problems.append(f"vocabulary has {len(m['vocabulary'])} entries but idf has {n_feat}")
    if len(m["coef"]) != n_cls or any(len(row) != n_feat for row in m["coef"]) or len(m["intercept"]) != n_cls:
        problems.append("coef / intercept do not match (classes x features)")
    unknown = sorted(set(m["classes"]) - set(config.TASKS))
    if unknown:
        problems.append(f"classes {unknown} are not the engine's task labels {sorted(config.TASKS)}")
    length = m.get("length")
    if length is not None and len(length.get("coef", [])) != n_feat:
        problems.append("length.coef does not match the number of features")
    return [f"{path.name}: {p}" for p in problems]


def build_tables(root: Path) -> tuple[str | None, list[str]]:
    """The text of ``extension/extension_tables.json`` (derived table + ``per_second_range``), or the problems that prevent it."""
    src = root / "data" / "derived" / TABLES_NAME
    problems = validate_tables(src) if src.exists() else [f"{src} not found: run notebooks/02_build_tables.ipynb"]
    if problems:
        return None, problems
    tables = _load(src)
    tables["per_second_range"] = per_second_range()
    return json.dumps(tables, indent=1, ensure_ascii=False) + "\n", []


def run(root: Path = ROOT, model: Path | None = None, check: bool = False, out=print) -> int:
    """Sync (or just check) ``root``'s extension data.  Returns the exit code: 0 fine, 1 a problem was found."""
    src = root / "data" / "derived" / TABLES_NAME
    ext = root / "extension"
    dst, model_dst = ext / TABLES_NAME, ext / MODEL_NAME
    failed = False

    # 1. extension_tables.json
    text, problems = build_tables(root)
    if problems:
        out("ERROR " + "; ".join(problems))
        failed = True
    else:
        same = dst.exists() and dst.read_bytes().decode("utf-8") == text
        if same:
            out(f"ok      {dst.relative_to(root)} is up to date ({dst.stat().st_size:,} bytes)")
        elif check:
            out(f"STALE   {dst.relative_to(root)} differs from {src.relative_to(root)}: run scripts/sync_extension_data.py")
            failed = True
        else:
            ext.mkdir(parents=True, exist_ok=True)
            with dst.open("w", encoding="utf-8", newline="\n") as f:
                f.write(text)
            out(f"updated {dst.relative_to(root)} <- {src.relative_to(root)} + per_second_range ({dst.stat().st_size:,} bytes)")

    # 2. model.json
    if model is not None:
        problems = validate_model(model) if model.exists() else [f"{model} not found"]
        if problems:
            out("ERROR " + "; ".join(problems))
            failed = True
        elif check:
            out(f"ok      {model} is a valid model (--check: not installed)")
        elif model.resolve() != model_dst.resolve():
            ext.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(model, model_dst)
            out(f"updated {model_dst.relative_to(root)} <- {model}")
    if model is None or model.resolve() == model_dst.resolve():
        if not model_dst.exists():
            out(f"warning {model_dst.relative_to(root)} is missing (not trained yet: run the training notebook); "
                "the extension cannot classify prompts without it")
        else:
            problems = validate_model(model_dst)
            if problems:
                out("ERROR " + "; ".join(problems))
                failed = True
            else:
                m = _load(model_dst)
                out(f"ok      {model_dst.relative_to(root)}: {model_dst.stat().st_size / 1e6:.2f} MB, {len(m['vocabulary']):,} features, "
                    f"{len(m['classes'])} classes, length model {'yes' if m.get('length') else 'no'}")
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true", help="change nothing; exit 1 if the extension copy is stale or a file is invalid")
    ap.add_argument("--model", type=Path, help="install this model.json into extension/ (validated first)")
    args = ap.parse_args(argv)
    return run(ROOT, args.model, args.check)


if __name__ == "__main__":
    sys.exit(main())
