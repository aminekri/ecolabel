"""SQLite event store (stdlib ``sqlite3``): one row per measured reply.

Only labels, timings and numbers are stored, never prompt text (CLAUDE.md rule 4).

    save_event(event) -> id
    stats()           -> totals, savings, equivalents, grade counts, last 50 events (newest first)

``savings`` are POTENTIAL savings: what Instant would have avoided on the measured replies where the policy says Instant
is enough for the task.  They only become real if the user follows the advice.
"""
from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from . import config

GRADES = config.TABLES["grade_thresholds"]["grades"]
SCALE_REPLIES = (1_000, 1_000_000, 1_000_000_000)  # "if this many replies looked like yours"; 1B is the dataset's own equivalence scale

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    ts            TEXT NOT NULL,       -- ISO 8601, UTC
    source        TEXT,                -- extension | popup | sdk | ...
    site          TEXT,
    mode          TEXT,
    task          TEXT,
    ttft_s        REAL,
    total_s       REAL,
    thinking_s    REAL,
    output_chars  INTEGER,
    output_tokens REAL,
    energy_wh     REAL NOT NULL,
    co2_g         REAL NOT NULL,
    water_ml      REAL NOT NULL,
    grade         TEXT NOT NULL,
    grade_min     TEXT,
    grade_max     TEXT,
    saving_mode   TEXT,                -- mode behind the saving (no_thinking = Instant), NULL if none
    saving_pct    REAL DEFAULT 0,      -- 0..100
    saving_co2_g  REAL DEFAULT 0,
    saving_water_ml REAL DEFAULT 0,
    saving_energy_wh REAL DEFAULT 0
)
"""

EVENT_FIELDS = (
    "ts", "source", "site", "mode", "task", "ttft_s", "total_s", "thinking_s", "output_chars", "output_tokens",
    "energy_wh", "co2_g", "water_ml", "grade", "grade_min", "grade_max",
    "saving_mode", "saving_pct", "saving_co2_g", "saving_water_ml", "saving_energy_wh",
)


class EventStore:
    """One SQLite file.  A connection is opened per call: events are rare (one per reply) and this is thread-safe."""

    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else config.DB_PATH

    def _connect(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.path, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute(SCHEMA)
        return conn

    def save_event(self, event: dict) -> int:
        """Insert one measured event and return its id.  Unknown keys are ignored; ``ts`` defaults to now (UTC)."""
        row = {k: event.get(k) for k in EVENT_FIELDS}
        row["ts"] = row["ts"] or datetime.now(timezone.utc).isoformat(timespec="milliseconds")
        for k in ("saving_pct", "saving_co2_g", "saving_water_ml", "saving_energy_wh"):
            row[k] = row[k] or 0.0
        for k in ("energy_wh", "co2_g", "water_ml", "grade"):
            if row[k] is None:
                raise ValueError(f"event is missing {k!r}")
        sql = f"INSERT INTO events ({', '.join(EVENT_FIELDS)}) VALUES ({', '.join('?' * len(EVENT_FIELDS))})"
        with closing(self._connect()) as conn, conn:
            return conn.execute(sql, [row[k] for k in EVENT_FIELDS]).lastrowid

    def clear(self) -> None:
        """Delete every event (tests and demo resets)."""
        with closing(self._connect()) as conn, conn:
            conn.execute("DELETE FROM events")

    def stats(self, last: int = 50) -> dict:
        with closing(self._connect()) as conn:
            tot = conn.execute(
                """SELECT COUNT(*) AS events,
                          COALESCE(SUM(energy_wh), 0) AS energy_wh, COALESCE(SUM(co2_g), 0) AS co2_g,
                          COALESCE(SUM(water_ml), 0) AS water_ml, COALESCE(SUM(total_s), 0) AS seconds,
                          COALESCE(SUM(saving_energy_wh), 0) AS s_energy, COALESCE(SUM(saving_co2_g), 0) AS s_co2,
                          COALESCE(SUM(saving_water_ml), 0) AS s_water,
                          COALESCE(SUM(saving_co2_g > 0), 0) AS s_events
                   FROM events"""
            ).fetchone()
            by_grade = {g: 0 for g in GRADES}
            for r in conn.execute("SELECT grade, COUNT(*) AS n FROM events GROUP BY grade"):
                by_grade[r["grade"]] = r["n"]
            rows = conn.execute("SELECT * FROM events ORDER BY id DESC LIMIT ?", (last,)).fetchall()

        n = tot["events"]
        totals = {"events": n, "energy_wh": tot["energy_wh"], "co2_g": tot["co2_g"],
                  "water_ml": tot["water_ml"], "seconds": tot["seconds"]}
        savings = {
            "kind": "potential: what Instant would have avoided on these replies, where it is enough for the task",
            "energy_wh": tot["s_energy"], "co2_g": tot["s_co2"], "water_ml": tot["s_water"],
            "events_with_saving": tot["s_events"],
            "pct_of_co2": (100 * tot["s_co2"] / tot["co2_g"]) if tot["co2_g"] > 0 else 0.0,
        }
        per_event = ({"energy_wh": totals["energy_wh"] / n, "co2_g": totals["co2_g"] / n,
                      "water_ml": totals["water_ml"] / n, "seconds": totals["seconds"] / n,
                      "saving_co2_g": savings["co2_g"] / n} if n else None)
        return {
            "totals": totals,
            "savings": savings,
            "per_event": per_event,
            "by_grade": by_grade,
            "equivalents": equivalents(totals, savings),
            "scale_up": scale_up(totals, savings),
            "events": [dict(r) for r in rows],
        }


def equivalents(totals: dict, savings: dict) -> dict | None:
    """Totals and savings expressed in the dataset's own equivalence units (factors from equivalents.json)."""
    eq = config.EQUIVALENTS
    if not eq:
        return None
    to_base = eq["to_base_unit"]
    measure_key = {"co2": "co2_g", "energy": "energy_wh", "water": "water_ml"}

    def convert(amounts: dict) -> dict:
        return {name: amounts[measure_key[f["measure"]]] * to_base[measure_key[f["measure"]]] * f["per_base_unit"]
                for name, f in eq["factors"].items()}

    return {
        "source": eq["source"],
        "snapshot_date": eq["snapshot_date"],
        "total": convert(totals),
        "saving": convert(savings),
        # per unit: 1 equivalent = this many tCO2e / MWh / kL (for the dashboard's scale-up box)
        "factors": {name: {"per_base_unit": f["per_base_unit"], "base_unit": f["base_unit"],
                           "measure": f["measure"], "dataset_column": f["dataset_column"]}
                    for name, f in eq["factors"].items()},
    }


def scale_up(totals: dict, savings: dict, replies=SCALE_REPLIES) -> list[dict] | None:
    """What N replies like the ones measured so far would add up to, in the dataset's equivalence units.

    The average measured reply (totals / events) is multiplied by N; the saving is the average POTENTIAL saving per reply
    (savings / events, counting replies with none as zero), so it is never larger than what the policy approved.
    ``None`` until there is a measured reply or when the equivalence table was not built.
    """
    n = totals["events"]
    if not n or not config.EQUIVALENTS:
        return None
    out = []
    for r in replies:
        scaled_total = {k: totals[k] / n * r for k in ("energy_wh", "co2_g", "water_ml")}
        scaled_saving = {k: savings[k] / n * r for k in ("energy_wh", "co2_g", "water_ml")}
        eq = equivalents(scaled_total, scaled_saving)
        out.append({"replies": r, "total": {**scaled_total, "equivalents": eq["total"]},
                    "saving": {**scaled_saving, "equivalents": eq["saving"]}})
    return out


# --- module-level convenience: one default store at config.DB_PATH (engine/ecolabel.db, gitignored) -------------
_default: EventStore | None = None


def get_store() -> EventStore:
    global _default
    if _default is None:
        _default = EventStore()
    return _default


def save_event(event: dict) -> int:
    return get_store().save_event(event)


def stats(last: int = 50) -> dict:
    return get_store().stats(last)
