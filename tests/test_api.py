"""T14: FastAPI app (/health, /api/measure, /api/stats, /api/ml, /dashboard, CORS) - CLAUDE.md v2."""
import pytest
from fastapi.testclient import TestClient

from engine.api import app
from engine.config import TABLES
from engine.footprint import footprint

client = TestClient(app)
PER_SECOND = TABLES["extension_tables"]["per_second"]["chatgpt"]
INSTANT_SHORT = TABLES["site_reference"]["sites"]["chatgpt|no_thinking"]["by_length"]["Short"]

# the request quoted in TASKS.md T14 (v2): ChatGPT Thinking, 36.5 s before the first word, 43.0 s in total, ~300 tokens of answer
ACCEPTANCE = {"source": "sdk", "site": "chatgpt", "mode": "thinking", "ttft_s": 36.5, "total_s": 43.0, "output_chars": 1200}


def post(**overrides):
    return client.post("/api/measure", json={**ACCEPTANCE, **overrides})


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok" and len(body["tables"]) == 9


def test_measure_acceptance_example(clean_store):
    r = post()
    assert r.status_code == 200, r.text
    m = r.json()
    assert m["co2_g"] == pytest.approx(2.96, abs=0.01)  # 43.0 s x Azure per-second CO2 (0.0689 g/s)
    assert m["grade"] == "D"  # under 2026-12-06 active-model quintiles (grade_thresholds.json: D = [1.84, 4.894] g)
    assert m["grade_range"] == ["D", "D"]
    assert m["energy_wh"] == pytest.approx(43.0 * PER_SECOND["energy_wh"], rel=0.001)
    assert m["water_ml"] == pytest.approx(43.0 * PER_SECOND["water_ml"], rel=0.001)
    assert m["seconds"] == 43.0 and m["mode"] == "thinking" and isinstance(m["event_id"], int)
    # Instant would have cost site_reference["chatgpt|no_thinking"]["Short"] (GPT-6.1 Terra non-reasoning: 0.488 g, grade B)
    s = m["saving_if_instant"]
    expected_pct = 100 * (1 - INSTANT_SHORT["co2_g"] / m["co2_g"])
    assert s["mode"] == "no_thinking" and s["length_class"] == "Short" and s["grade"] == INSTANT_SHORT["grade"]
    assert s["pct"] == pytest.approx(expected_pct, abs=0.2)
    assert s["co2_g"] == pytest.approx(m["co2_g"] - INSTANT_SHORT["co2_g"], abs=0.01)
    # no task was sent: nothing is claimed as waste, no advice tip
    assert s["policy_approved"] is False and m["waste_penalty"] == 0 and m["tips"] == []


def test_measure_uses_the_formula():
    m = post(total_s=12.5, site="deepseek", mode="thinking").json()
    fp = footprint(12.5, "DeepSeek")
    assert m["co2_g"] == pytest.approx(fp["co2_g"]) and m["water_ml"] == pytest.approx(fp["water_ml"])


def test_measure_translation_in_thinking_mode_shows_the_instant_saving(clean_store):
    m = post(task="rewrite_translate").json()
    s = m["saving_if_instant"]
    expected_saving = m["co2_g"] - INSTANT_SHORT["co2_g"]
    expected_pct = 100 * expected_saving / m["co2_g"]  # ~83.5 % vs GPT-6.1 Terra (non-reasoning)
    assert s["mode"] == "no_thinking" and s["policy_approved"] is True
    assert s["pct"] == pytest.approx(expected_pct, abs=0.2)
    assert s["co2_g"] == pytest.approx(expected_saving, abs=0.01)
    assert s["grade"] == INSTANT_SHORT["grade"]  # "with Instant this would have been ~B"
    assert m["grade"] == "E"  # D + 2 waste penalty (>= 80 % saving) -> capped at E
    assert any("Instant" in t and f"{s['pct']:.0f} %" in t for t in m["tips"])


def test_measure_instant_factual_is_already_the_right_mode(clean_store):
    m = post(mode="no_thinking", total_s=5.4, task="factual_simple").json()
    assert m["grade"] == "B" and m["saving_if_instant"]["mode"] is None
    assert any("right mode" in t for t in m["tips"])


def test_measure_math_on_thinking_is_not_waste(clean_store):
    # hard maths: Instant loses substantial score on CritPt/HLE, so saving is shown but NOT counted as waste
    m = post(task="math").json()
    assert m["saving_if_instant"]["mode"] == "no_thinking" and m["saving_if_instant"]["policy_approved"] is False
    assert m["waste_penalty"] == 0
    assert any("Thinking is the right mode" in t and "CritPt" in t for t in m["tips"])


def test_measure_math_on_instant_gets_a_thinking_tip():
    m = post(mode="no_thinking", total_s=5.4, task="math").json()
    assert m["saving_if_instant"]["mode"] is None  # more thinking is advice, not a saving
    assert any("Thinking" in t and "CritPt" in t for t in m["tips"])


def test_waste_penalty_makes_the_grade_worse():
    # Thinking for a translation that took 20 s (C on its own under 2026 quintiles): Instant saves ~64 % -> +1 -> D
    m = post(mode="thinking", total_s=20, task="rewrite_translate").json()
    assert 50 <= m["saving_if_instant"]["pct"] < 80
    assert m["waste_penalty"] == 1 and m["grade"] == "D"
    plain = post(mode="thinking", total_s=20).json()  # same reply, no task -> nothing is called waste
    assert plain["waste_penalty"] == 0 and plain["grade"] == "C"


def test_waste_penalty_is_capped_at_E():
    # 100 s on Azure (~6.89 g) is already E on its own; >= 80 % saving stays capped at E (penalty delta = 0)
    m = post(mode="thinking", total_s=100, task="rewrite_translate").json()
    assert m["grade"] == "E" and m["waste_penalty"] == 0


def test_thinking_that_was_cheaper_than_instant_claims_no_saving():
    # a Thinking reply that took 1 s cannot have been wasteful
    m = post(mode="thinking", total_s=1.0, output_chars=4000, task="rewrite_translate").json()
    assert m["saving_if_instant"]["mode"] is None and m["waste_penalty"] == 0


def test_auto_mode_is_resolved_with_thinking_seconds():
    assert post(mode="auto", thinking_s=30).json()["mode"] == "thinking"
    assert post(mode="auto", thinking_s=0).json()["mode"] == "no_thinking"
    assert post(mode="auto").json()["mode"] == "no_thinking"


def test_long_answers_get_a_length_tip():
    m = post(mode="no_thinking", total_s=20, output_chars=5000).json()
    assert any("per 100 tokens" in t for t in m["tips"])


def test_measure_event_appears_in_stats(clean_store):
    assert client.get("/api/stats").json()["totals"]["events"] == 0
    first = post(task="rewrite_translate").json()
    post(mode="no_thinking", total_s=5.4, source="extension")
    st = client.get("/api/stats").json()
    assert st["totals"]["events"] == 2
    assert st["totals"]["co2_g"] == pytest.approx(43.0 * PER_SECOND["co2_g"] + 5.4 * PER_SECOND["co2_g"], abs=0.01)
    assert st["by_grade"]["E"] == 1 and st["by_grade"]["B"] == 1
    newest = st["events"][0]
    assert newest["source"] == "extension" and newest["mode"] == "no_thinking" and newest["grade"] == "B"
    assert st["events"][1]["saving_mode"] == "no_thinking" and st["events"][1]["saving_pct"] == pytest.approx(first["saving_if_instant"]["pct"], abs=0.1)
    assert st["savings"]["co2_g"] == pytest.approx(st["events"][1]["saving_co2_g"])
    assert st["equivalents"]["total"]["atlantic_flights"] > 0


def test_savings_only_count_policy_approved_waste(clean_store):
    post(task="math")  # Thinking for hard maths: right choice, saves nothing on the dashboard
    post()  # no task: unknown, nothing claimed
    assert client.get("/api/stats").json()["savings"]["co2_g"] == 0
    m = post(task="factual_simple").json()
    expected_saving = m["co2_g"] - INSTANT_SHORT["co2_g"]  # ~2.47 g vs GPT-6.1 Terra (non-reasoning)
    assert client.get("/api/stats").json()["savings"]["co2_g"] == pytest.approx(expected_saving, abs=0.01)


def test_prompt_text_is_never_stored(clean_store):
    r = post(text="my secret prompt", prompt="my secret prompt too")
    assert r.status_code == 200
    stats = client.get("/api/stats")
    assert "secret" not in stats.text and "secret" not in r.text


@pytest.mark.parametrize("bad", [
    {"site": "bing"}, {"mode": "turbo"}, {"task": "poetry"}, {"total_s": -1}, {"total_s": 99999},
    {"ttft_s": -0.1}, {"output_chars": -5}, {"source": "Not Valid!"}, {"output_chars": "many"},
])
def test_invalid_requests_are_rejected_and_not_stored(clean_store, bad):
    assert post(**bad).status_code == 422
    assert client.get("/api/stats").json()["totals"]["events"] == 0


def test_the_seven_v2_task_labels_are_accepted(clean_store):
    for task in ("math", "code", "factual_hard", "factual_simple", "rewrite_translate", "summarize_extract", "writing_brainstorm"):
        assert post(task=task).status_code == 200, task
    assert post(task="factual_qa").status_code == 422  # split in v2 into factual_hard / factual_simple


def test_missing_required_fields_and_nan(clean_store):
    assert client.post("/api/measure", json={"site": "chatgpt", "mode": "thinking"}).status_code == 422
    r = client.post("/api/measure", content='{"site":"chatgpt","mode":"thinking","total_s":NaN}',
                    headers={"content-type": "application/json"})
    assert r.status_code == 422
    assert client.get("/api/stats").json()["totals"]["events"] == 0


def test_ml_endpoint_serves_the_report():
    r = client.get("/api/ml")
    assert r.status_code == 200 and r.json() == TABLES["ml_report"]
    ml = r.json()
    # Validated numbers from data/derived/ml_report.json (docs/csv_update_report.md, 2026-12-06 dataset)
    assert ml["formula_check"]["median_ratio_percentile_average"] == pytest.approx(1.004, abs=0.0005)
    assert ml["formula_check"]["new_csv_overlap"]["median_ratio_same_host"] == pytest.approx(1.000, abs=0.005)
    assert ml["skill_imputer"]["models"] == 135 and ml["skill_imputer"]["missing_cells"] == 215 and ml["skill_imputer"]["models_with_missing"] == 60
    mae = {row["method"]: row["mae"] for row in ml["skill_imputer"]["mae_random15"]}
    assert mae["iterative + BayesianRidge"] == 4.42 and mae["two-way additive"] == 8.45 and mae["column mean"] == 13.3
    assert ml["skill_imputer"]["mae_leave_one_cell_out"]["iterative + BayesianRidge"] == 3.92
    assert ml["grouping"]["best_k"] == 2 and ml["grouping"]["crosstab"]["false"] == {"Instant-type": 7, "Thinking-type": 0}
    assert ml["grouping"]["crosstab"]["true"]["Thinking-type"] == 46
    assert ml["greener_finder"]["coverage"] == 0.922 and ml["greener_finder"]["median_top_saving"] == 0.564
    assert ml["honest_checks"]["leakage_r2_random_rows"] == 0.86 and ml["honest_checks"]["r2_unseen_models"] == 0.78
    assert ml["thinking"]["reference_family"] == "GPT-6.1 Terra" and ml["thinking"]["co2_top_vs_lowest_level"]["GPT-6.1 Terra"] == 10.2
    # withdrawn in v2, must never come back
    assert not {"ml1_cost_decomposition", "ml3_eco_profiles", "ml4_recommender"} & set(ml)
    assert "R²" not in ml["wording"].replace("No regression R² claims", "")


def test_dashboard_and_docs_are_served():
    d = client.get("/dashboard")
    assert d.status_code == 200 and d.headers["content-type"].startswith("text/html") and "EcoLabel" in d.text
    root = client.get("/", follow_redirects=False)
    assert root.status_code in (302, 307) and root.headers["location"] == "/dashboard"
    assert client.get("/docs").status_code == 200
    paths = client.get("/openapi.json").json()["paths"]
    assert {"/health", "/api/measure", "/api/predict", "/api/stats", "/api/ml"} <= set(paths)


def test_cors_allows_any_origin():
    r = client.options("/api/measure", headers={"Origin": "https://chatgpt.com", "Access-Control-Request-Method": "POST",
                                                "Access-Control-Request-Headers": "content-type"})
    assert r.status_code == 200 and r.headers["access-control-allow-origin"] == "*"
    r = client.get("/health", headers={"Origin": "chrome-extension://abc"})
    assert r.headers["access-control-allow-origin"] == "*"
