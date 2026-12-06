"""T12: grade A-E, grade range, waste penalty (CLAUDE.md section 4.1)."""
import math

import pytest

from engine.config import TABLES
from engine.footprint import footprint
from engine.grading import CO2_CUTS, WATER_CUTS, grade, grade_points, grade_range, points


def model_short(name):
    m = next(m for m in TABLES["model_table"] if m["model"] == name)
    return m["footprint"]["Short"]


def test_thresholds_are_the_dataset_quintiles():
    # From data/derived/grade_thresholds.json (active models in artificialanalysis_cumulative, 2026-12-06)
    thr = TABLES["grade_thresholds"]
    assert CO2_CUTS == thr["co2_g"] == [0.463, 0.939, 1.84, 4.894]
    assert WATER_CUTS == thr["water_ml"] == [3.83, 13.02, 28.26, 67.21]


def test_chatgpt_instant_short_is_B():
    # From data/derived/site_reference.json: chatgpt|no_thinking = GPT-6.1 Terra (non-reasoning)
    ref = TABLES["site_reference"]["sites"]["chatgpt|no_thinking"]["by_length"]["Short"]
    assert ref["co2_g"] == pytest.approx(0.488, abs=0.005) and ref["seconds"] == pytest.approx(7.1, abs=0.05)
    assert grade(ref["co2_g"], ref["water_ml"]) == ref["grade"] == "B"
    assert ref["grade_range"] == ["B", "B"]


def test_chatgpt_thinking_short_is_D():
    # From data/derived/site_reference.json: chatgpt|thinking = GPT-6.1 Terra (xhigh)
    ref = TABLES["site_reference"]["sites"]["chatgpt|thinking"]["by_length"]["Short"]
    assert ref["co2_g"] == pytest.approx(2.699, abs=0.005) and ref["seconds"] == pytest.approx(39.2, abs=0.05)
    assert grade(ref["co2_g"], ref["water_ml"]) == ref["grade"] == "D"
    assert ref["grade_range"] == ["D", "D"]


def test_reference_grades_of_the_three_chatgpt_modes():
    # From data/derived/site_reference.json (GPT-6.1 Terra non-reasoning / xhigh / max under 2026-12-06 quintiles)
    want = {"chatgpt|no_thinking": "BCC", "chatgpt|thinking": "DDD", "chatgpt|thinking_extended": "EEE"}
    for key, grades in want.items():
        by_length = TABLES["site_reference"]["sites"][key]["by_length"]
        assert [by_length[L]["grade"] for L in ("Short", "Medium", "Long")] == list(grades), key


def test_deepseek_thinking_short_is_E():
    # From data/derived/site_reference.json: deepseek|thinking = DeepSeek V4 Pro 0813 (high)
    assert grade(8.5, 99) == "E"
    ref_model = TABLES["site_reference"]["sites"]["deepseek|thinking"]["reference_model"]
    fp = model_short(ref_model)
    assert grade(fp["co2_g"], fp["water_ml"]) == "E"


def test_fast_active_model_short_is_A():
    # Small/fast active model in data/derived/model_table.json (Gemini 3.5 Flash-Lite AI Studio)
    fp = model_short("Gemini 3.5 Flash-Lite AI Studio")
    assert grade(fp["co2_g"], fp["water_ml"]) == "A"


def test_every_stored_grade_is_reproduced():
    """The grade stored in model_table.json for every (model, length) pair."""
    n = 0
    for m in TABLES["model_table"]:
        for length, fp in m["footprint"].items():
            assert grade(fp["co2_g"], fp["water_ml"]) == fp["grade"], (m["model"], length)
            n += 1
    assert n >= 150  # 136 active models x 3 lengths = 408
    # and the grades stored in site_reference.json
    for key, entry in TABLES["site_reference"]["sites"].items():
        for length, d in entry["by_length"].items():
            assert grade(d["co2_g"], d["water_ml"]) == d["grade"], (key, length)


def test_points_count_thresholds_strictly_below():
    c0, c3 = CO2_CUTS[0], CO2_CUTS[3]
    assert points(0, CO2_CUTS) == 0
    assert points(c0, CO2_CUTS) == 0  # equal to a threshold is NOT above it
    assert points(c0 + 0.0001, CO2_CUTS) == 1
    assert points(c3, CO2_CUTS) == 3
    assert points(c3 + 0.0001, CO2_CUTS) == 4
    assert points(1e6, WATER_CUTS) == 4


def test_half_points_round_up():
    c_mid = [(0 + CO2_CUTS[0]) / 2, (CO2_CUTS[0] + CO2_CUTS[1]) / 2, (CO2_CUTS[1] + CO2_CUTS[2]) / 2,
             (CO2_CUTS[2] + CO2_CUTS[3]) / 2, CO2_CUTS[3] + 1.0]
    w_mid = [(0 + WATER_CUTS[0]) / 2, (WATER_CUTS[0] + WATER_CUTS[1]) / 2, (WATER_CUTS[1] + WATER_CUTS[2]) / 2,
             (WATER_CUTS[2] + WATER_CUTS[3]) / 2, WATER_CUTS[3] + 10.0]
    # co2 1 point + water 0 points = 0.5 -> rounds up to 1 -> B (and the mirror case)
    assert grade_points(c_mid[1], w_mid[0]) == 1
    assert grade_points(c_mid[0], w_mid[1]) == 1
    # 1 + 2 = 1.5 -> 2 -> C
    assert grade_points(c_mid[1], w_mid[2]) == 2
    # 4 + 3 = 3.5 -> 4 -> E ; 3 + 3 = 3 -> D
    assert grade_points(c_mid[4], w_mid[3]) == 4
    assert grade_points(c_mid[3], w_mid[3]) == 3


def test_all_five_grades_reachable():
    c_vals = [0.1, (CO2_CUTS[0] + CO2_CUTS[1]) / 2, (CO2_CUTS[1] + CO2_CUTS[2]) / 2, (CO2_CUTS[2] + CO2_CUTS[3]) / 2, CO2_CUTS[3] + 1.0]
    w_vals = [1.0, (WATER_CUTS[0] + WATER_CUTS[1]) / 2, (WATER_CUTS[1] + WATER_CUTS[2]) / 2, (WATER_CUTS[2] + WATER_CUTS[3]) / 2, WATER_CUTS[3] + 10.0]
    assert [grade(c, w) for c, w in zip(c_vals, w_vals)] == list("ABCDE")


def test_waste_penalty_tiers():
    assert grade(0.1, 1) == "A"
    assert grade(0.1, 1, waste_saving=0.0) == "A"
    assert grade(0.1, 1, waste_saving=0.49) == "A"
    assert grade(0.1, 1, waste_saving=0.50) == "B"  # >= 50 % saved -> +1
    assert grade(0.1, 1, waste_saving=0.79) == "B"
    assert grade(0.1, 1, waste_saving=0.80) == "C"  # >= 80 % saved -> +2
    assert grade(0.1, 1, waste_saving=1.0) == "C"
    assert grade(0.6, 8, waste_saving=0.6) == "C"  # B + 1


def test_grade_is_capped_at_E():
    assert grade(2.5, 40, waste_saving=0.6) == "E"  # D + 1
    assert grade(2.5, 40, waste_saving=0.9) == "E"  # D + 2 -> capped
    assert grade(6.0, 80, waste_saving=0.9) == "E"  # E stays E
    assert grade_points(6.0, 80, waste_saving=0.9) == 4


def test_grade_range_uses_min_and_max_scenarios():
    fp = footprint(14.9, "Azure")  # ChatGPT near a threshold
    best, worst = grade_range(fp["co2_range"], fp["water_range"])
    assert best <= grade(fp["co2_g"], fp["water_ml"]) <= worst  # letters compare alphabetically
    assert best == grade(fp["co2_range"][0], fp["water_range"][0])
    assert worst == grade(fp["co2_range"][1], fp["water_range"][1])
    # a clear-cut E case has a one-grade range (120 s on Azure > 4.894 g even at U_min)
    fp = footprint(120, "Azure")
    assert grade_range(fp["co2_range"], fp["water_range"]) == ("E", "E")


def test_range_with_waste_penalty():
    fp = footprint(5.4, "Azure")
    plain = grade_range(fp["co2_range"], fp["water_range"])
    penalised = grade_range(fp["co2_range"], fp["water_range"], waste_saving=0.6)
    assert [chr(ord(g) + 1) for g in plain] == list(penalised)


@pytest.mark.parametrize("bad", [-1.0, float("nan"), math.nan])
def test_rejects_negative_and_nan(bad):
    with pytest.raises(ValueError):
        grade(bad, 1.0)
    with pytest.raises(ValueError):
        grade(1.0, bad)
