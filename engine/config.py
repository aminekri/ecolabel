"""EcoLabel engine configuration: paths, the site -> host/size map, and the derived tables.

Every number the engine uses comes from ``data/derived/*.json`` (built by
``notebooks/02_build_tables.ipynb`` from the organisers' dataset).  Nothing is hard-coded here
except the *mapping* from a chat site to the dataset's host and size class.

``TABLES`` is loaded once, at import time.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DERIVED_DIR = ROOT / "data" / "derived"
STATIC_DIR = Path(__file__).resolve().parent / "static"

# SQLite file for the event store (gitignored: ``engine/*.db``).  ECOLABEL_DB overrides it (tests, demos).
DB_PATH = Path(os.environ.get("ECOLABEL_DB", Path(__file__).resolve().parent / "ecolabel.db"))

# Task classifier + length regressor exported by notebook 03 (T20); optional until it is trained.
MODEL_PATH = Path(os.environ.get("ECOLABEL_MODEL", ROOT / "extension" / "model.json"))

# The 9 derived tables of v2, keyed by file stem (CLAUDE.md section 3).
TABLE_NAMES = (
    "host_factors",
    "grade_thresholds",
    "site_reference",
    "thinking_value",
    "model_table",
    "ml_report",
    "extension_tables",
    "model_names",
    "time_split",
)


def load_tables(directory: Path = DERIVED_DIR) -> dict:
    """Read every derived JSON table once.  Fails loudly if one is missing: rebuild with notebook 02."""
    tables = {}
    for name in TABLE_NAMES:
        path = directory / f"{name}.json"
        if not path.exists():
            raise FileNotFoundError(
                f"{path} is missing. Rebuild it with: "
                "jupyter nbconvert --to notebook --execute --inplace notebooks/02_build_tables.ipynb"
            )
        with open(path, encoding="utf-8") as f:
            tables[name] = json.load(f)
    return tables


TABLES = load_tables()


def load_equivalents(directory: Path = DERIVED_DIR) -> dict | None:
    """Real-world equivalence factors taken from the dataset's own columns (scripts/build_equivalents.py).

    Optional: ``None`` if the file was not built, in which case ``stats()`` simply omits the equivalents.
    """
    path = directory / "equivalents.json"
    if not path.exists():
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


EQUIVALENTS = load_equivalents()

# A chat site -> (dataset host, size class).  ChatGPT = OpenAI models hosted on Azure, size class Large
# (CLAUDE.md section 3).  DeepSeek and Claude are backups only.
SITE_HOST = {
    "chatgpt": ("Azure", "Large"),
    "deepseek": ("DeepSeek", "Large"),
    "claude": ("Anthropic", "Large"),
}

SITES = tuple(SITE_HOST)

# Modes of a chat site.  "auto" is ChatGPT's Auto: the real mode is only known after the reply.
MODES = ("no_thinking", "thinking", "thinking_extended")

# Answer-length classes of the dataset (Short = 300 output tokens, Medium = 1000, Long = 1500).
LENGTH_CLASSES = tuple(TABLES["site_reference"]["output_tokens"])

# The 7 task labels of v2 (CLAUDE.md 4.4).  factual_hard = multi-step reasoning or expert knowledge, factual_simple = a lookup.
TASKS = ("math", "code", "factual_hard", "factual_simple", "rewrite_translate", "summarize_extract", "writing_brainstorm")
