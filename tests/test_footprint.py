"""T11: the footprint formula (CLAUDE.md v2 section 3)."""
from pathlib import Path

import numpy as np
import pytest

from engine.config import ROOT, SITE_HOST, TABLES
from engine.footprint import footprint, site_footprint

CSV = ROOT / "data" / "raw" / "master_environmental_dataset.csv"


def test_deepseek_61_7_seconds():
    # TASKS.md T11: footprint(61.7, "DeepSeek") ~ 8.5 g
    fp = footprint(61.7, "DeepSeek")
    assert fp["co2_g"] == pytest.approx(8.5, rel=0.01)
    assert fp["energy_wh"] == pytest.approx(14.2, rel=0.01)
    assert fp["water_ml"] == pytest.approx(99, rel=0.01)


def test_azure_one_second():
    # ChatGPT = OpenAI on Azure, size Large: the per-second values quoted in CLAUDE.md section 3
    fp = footprint(1, "Azure")
    assert fp["energy_wh"] == pytest.approx(0.2027, rel=0.002)
    assert fp["co2_g"] == pytest.approx(0.0689, rel=0.002)
    assert fp["water_ml"] == pytest.approx(0.936, rel=0.002)


def test_other_hosts_per_second():
    assert footprint(1, "DeepSeek")["energy_wh"] == pytest.approx(0.2298, rel=0.002)
    assert footprint(1, "DeepSeek")["co2_g"] == pytest.approx(0.1379, rel=0.002)
    assert footprint(1, "DeepSeek")["water_ml"] == pytest.approx(1.60, rel=0.01)
    assert footprint(1, "Anthropic")["energy_wh"] == pytest.approx(0.2063, rel=0.002)
    assert footprint(1, "Anthropic")["co2_g"] == pytest.approx(0.0619, rel=0.002)
    assert footprint(1, "Anthropic")["water_ml"] == pytest.approx(1.089, rel=0.002)


def test_matches_extension_tables_per_second():
    # the compact table the extension uses is built from the same formula
    for site, (host, size) in SITE_HOST.items():
        ref = TABLES["extension_tables"]["per_second"][site]
        fp = footprint(1, host, size)
        assert fp["energy_wh"] == pytest.approx(ref["energy_wh"], abs=1e-5)
        assert fp["co2_g"] == pytest.approx(ref["co2_g"], abs=1e-5)
        assert fp["water_ml"] == pytest.approx(ref["water_ml"], abs=1e-5)


def test_combined_is_the_mean_of_min_and_max_and_scales_linearly():
    fp1, fp7 = footprint(1, "Azure"), footprint(7, "Azure")
    lo, hi = fp1["energy_range"]
    assert lo < fp1["energy_wh"] < hi
    assert fp1["energy_wh"] == pytest.approx((lo + hi) / 2)
    for key in ("energy_wh", "co2_g", "water_ml"):
        assert fp7[key] == pytest.approx(7 * fp1[key])
    assert footprint(0, "Azure")["co2_g"] == 0


def test_bad_inputs():
    with pytest.raises(ValueError):
        footprint(-1, "Azure")
    with pytest.raises(KeyError):
        footprint(1, "NoSuchHost")
    with pytest.raises(KeyError):
        footprint(1, "Azure", "Gigantic")


def test_site_footprint_uses_site_host_map():
    assert SITE_HOST["chatgpt"] == ("Azure", "Large")
    assert site_footprint(10, "chatgpt") == footprint(10, "Azure", "Large")


def test_site_reference_is_reproduced():
    """The CO2 and water stored for each site / mode / length are the formula applied to its (percentile-average) seconds."""
    checked = 0
    for key, entry in TABLES["site_reference"]["sites"].items():
        for length, d in entry["by_length"].items():
            fp = footprint(d["seconds"], entry["host"], entry["size"])
            lo, hi = d["seconds_range"]
            assert lo <= d["seconds"] <= hi or key.endswith("thinking_extended") or d["seconds"] < lo + 5, (key, length)  # sanity
            # the table stores seconds rounded to 0.1, so allow ~1 % rounding noise
            assert fp["co2_g"] == pytest.approx(d["co2_g"], rel=0.01, abs=0.002), (key, length)
            assert fp["water_ml"] == pytest.approx(d["water_ml"], rel=0.01, abs=0.02), (key, length)
            checked += 1
    assert checked >= 15


def test_extension_table_is_the_same_reference_as_site_reference():
    sites = TABLES["site_reference"]["sites"]
    for key, by_length in TABLES["extension_tables"]["site_reference"].items():
        assert by_length == sites[key]["by_length"], key


def test_writing_seconds_per_token_is_one_over_the_speed():
    # notebook 02 stores 1 / tokens-per-second for every site / mode / length
    for key, by_length in TABLES["extension_tables"]["writing_s_per_token"].items():
        for length, value in by_length.items():
            tok_s = TABLES["site_reference"]["sites"][key]["by_length"][length]["tok_s"]
            assert value == pytest.approx(1 / tok_s, rel=0.02), (key, length)  # tok_s is rounded to 0.1


def test_stored_formula_check_matches_claude_md():
    fc = TABLES["host_factors"]["formula_check"]
    assert round(fc["median_ratio_percentile_average"], 3) == 1.004  # with the latency-percentile average the dataset's energy is reproduced
    assert round(fc["median_ratio_point"], 3) == 0.983  # with medians only it is a little low (convexity)
    assert fc["carbon_identity_share"] == 1.0
    assert fc["n_rows"] == 42400


@pytest.mark.skipif(not CSV.exists(), reason="the organisers' CSV is not in data/raw/")
def test_percentile_average_reproduces_the_dataset_on_200_random_rows():
    """T11 acceptance: expected seconds = average over the 5 latency-percentile pairs -> our energy / the dataset's ~ 1.00."""
    import pandas as pd

    pct = [("P5First Chunk (s)", "P95Tokens/s"), ("P25First Chunk (s)", "P75Tokens/s"), ("MedianFirst Chunk (s)", "MedianTokens/s"),
           ("P75First Chunk (s)", "P25Tokens/s"), ("P95First Chunk (s)", "P5Tokens/s")]
    energy = "Mean Combined Energy (Wh)"
    cols = ["Host", "Size", "Query Length", energy] + [c for pair in pct for c in pair]
    df = pd.read_csv(CSV, encoding="utf-8", usecols=cols, low_memory=False)
    numeric = [c for c in cols if c not in ("Host", "Size")]
    df[numeric] = df[numeric].apply(pd.to_numeric, errors="coerce")  # some tokens/s cells are text in the export
    df = df.dropna()
    df = df[df["Host"].isin(TABLES["host_factors"]["hosts"]) & (df[energy] > 0)]
    sample = df.sample(200, random_state=0)
    ratios = []
    for _, r in sample.iterrows():
        seconds = np.mean([r[a] + r["Query Length"] / r[b] for a, b in pct])
        ratios.append(footprint(seconds, r["Host"], r["Size"])["energy_wh"] / r[energy])
    assert float(np.median(ratios)) == pytest.approx(1.0, abs=0.02)
