"""Derive the real-world equivalence factors from the dataset's own "Equivalent" columns.

The CSV has 18 equivalence columns (flights, gasoline cars, household and university energy, swimming pools,
drinking water) at three scales (1B / 50B / 100B prompts).  Each is a constant multiple of the matching base
column (carbon, energy or water of N billion prompts), so we keep ONE factor per equivalent instead of the
raw columns.  Factors are taken from the latest snapshot; ``history`` lists every distinct value the dataset
ever used (the Atlantic-flight factor was revised on 2025-11-24).

    python scripts/build_equivalents.py        ->  data/derived/equivalents.json

Not part of notebook 02 on purpose (notebook 02 is verified, we do not touch it); fold it in later if you like.
Never invent a factor: if a column is missing from the CSV this script fails.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
CSV = ROOT / "data" / "raw" / "master_environmental_dataset.csv"
OUT = ROOT / "data" / "derived" / "equivalents.json"

CARBON_1B = "Carbon Emissions of 1 Billion Prompts (TonsCO2e)"
ENERGY_1B = "Energy Consumption of 1 Billion Prompts (MWh)"
WATER_1B = "Water Consumption of 1 Billion Prompts (Kiloliter)"

# key -> (equivalence column, base column, measure the base column is in, unit of the base column)
EQUIVALENTS = {
    "atlantic_flights": ("Atlantic Flight Equiv. – 1B Prompts (TonsCO2e)", CARBON_1B, "co2", "tCO2e"),
    "gasoline_cars": ("Gasoline Car Equiv. – 1B Prompts (TonsCO2e)", CARBON_1B, "co2", "tCO2e"),
    "household_energy": ("Household Energy Equiv. – 1B Prompts (MWh)", ENERGY_1B, "energy", "MWh"),
    "university_energy": ("University Energy Equiv. – 1B Prompts (MWh)", ENERGY_1B, "energy", "MWh"),
    "olympic_pools": ("Olympic Swimming Pools Equiv. – 1B Prompts (kL)", WATER_1B, "water", "kL"),
    "people_drinking_water": ("People Annual Drinking Water Equiv. – 1B Prompts (kL)", WATER_1B, "water", "kL"),
}


def main() -> int:
    if not CSV.exists():
        print(f"missing {CSV}: put the organisers' CSV in data/raw/", file=sys.stderr)
        return 1
    cols = ["SnapshotDate", CARBON_1B, ENERGY_1B, WATER_1B] + [c for c, *_ in EQUIVALENTS.values()]
    df = pd.read_csv(CSV, usecols=cols)
    df["date"] = pd.to_datetime(df["SnapshotDate"], format="%m/%d/%Y")
    for c in cols[1:]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    last_date = df["date"].max()

    factors = {}
    for key, (eq_col, base_col, measure, unit) in EQUIVALENTS.items():
        ratio = (df[eq_col] / df[base_col]).where(df[base_col] > 0)
        latest = ratio[df["date"] == last_date].dropna()
        if latest.empty:
            raise SystemExit(f"no usable rows for {eq_col} on {last_date.date()}")
        if latest.max() / latest.min() - 1 > 1e-6:
            raise SystemExit(f"{eq_col} is not a constant multiple of {base_col} in the latest snapshot")
        history = []
        for value, g in df.assign(ratio=ratio.round(8)).dropna(subset=["ratio"]).groupby("ratio"):
            history.append({"factor": float(value), "from": str(g["date"].min().date()),
                            "to": str(g["date"].max().date()), "rows": int(len(g))})
        history.sort(key=lambda h: h["from"])
        factor = float(latest.median())
        factors[key] = {
            "dataset_column": eq_col, "base_column": base_col, "measure": measure, "base_unit": unit,
            "per_base_unit": factor,                 # equivalents per 1 tCO2e / MWh / kL
            "base_units_per_equivalent": 1 / factor,  # e.g. tCO2e behind one Atlantic flight
            "history": history,
        }

    out = {
        "source": "master_environmental_dataset.csv, equivalence columns (1B-prompt scale), latest snapshot",
        "snapshot_date": str(last_date.date()),
        "to_base_unit": {"co2_g": 1e-6, "energy_wh": 1e-6, "water_ml": 1e-6,
                         "note": "g -> tCO2e, Wh -> MWh, mL -> kL"},
        "factors": factors,
        "note": ("The dataset labels the flight and car columns 'TonsCO2e' but they are counts of equivalents: "
                 "value = tCO2e x factor. We only apply the dataset's own factors; we do not interpret the units further."),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
        f.write("\n")
    print(f"saved {OUT.relative_to(ROOT)} (snapshot {out['snapshot_date']})")
    for k, v in factors.items():
        print(f"  {k:22s} {v['per_base_unit']:.8g} per {v['base_unit']}  (1 equivalent = {v['base_units_per_equivalent']:.6g} {v['base_unit']}; "
              f"{len(v['history'])} distinct value(s) in the dataset)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
