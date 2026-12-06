"""T15: pre-send prediction and the two tips (engine.predict, engine.tips, POST /api/predict) - CLAUDE.md v2, 4.2-4.6."""
import pytest
from fastapi.testclient import TestClient

from engine import policy, tips
from engine import predict as predict_mod
from engine.api import app
from engine.predict import predict

client = TestClient(app)
SHORT_TRANSLATION = "Translate this paragraph into French: Bonjour tout le monde, comment allez-vous aujourd'hui ?"


class StubModel:
    """A fixed classifier, to test the policy and the tips without depending on a trained model."""

    def __init__(self, label, confidence=0.95, words=None):
        self.label, self.confidence, self.words = label, confidence, words

    def features(self, text):
        return []

    def classify(self, text, feats=None):
        return {"label": self.label, "confidence": self.confidence, "probs": {self.label: self.confidence}}

    def predict_words(self, text, feats=None):
        return self.words


def tip_ids(result):
    return [t["id"] for t in result["tips"]]


# --- the mode tip --------------------------------------------------------------------------------------------------
def test_translation_in_thinking_mode_proposes_instant_short():
    # GPT-6.1 Terra (xhigh -> non-reasoning) Short from data/derived/site_reference.json: 39.2 s -> 7.1 s (-82 %, ~5x faster)
    ref_t = policy.SITE_REFERENCE["chatgpt|thinking"]["Short"]
    ref_i = policy.SITE_REFERENCE["chatgpt|no_thinking"]["Short"]
    r = predict(SHORT_TRANSLATION, "chatgpt", "thinking", StubModel("rewrite_translate", words=200))
    assert (r["task"], r["length_class"], r["length_source"]) == ("rewrite_translate", "Short", "model")
    assert r["predicted"]["grade"] == ref_t["grade"] and r["predicted"]["co2_g"] == pytest.approx(ref_t["co2_g"], abs=0.01)
    assert r["predicted"]["grade_range"] == ref_t["grade_range"]
    assert r["recommended_mode"] == "no_thinking" and r["if_recommended"]["grade"] == ref_i["grade"]
    tip = r["tips"][0]
    assert tip["id"] == "mode" and tip["kind"] == "saving" and tip["action"]["type"] == "tell_user"
    assert tip["label"] == "Switch to Instant: −82 % CO₂, ~5× faster"
    assert tip["co2_saving_pct"] == pytest.approx(100 * (1 - ref_i["seconds"] / ref_t["seconds"]), abs=0.2) and tip["grade_after"] == ref_i["grade"]
    assert (tip["seconds_before"], tip["seconds_after"]) == (ref_t["seconds"], ref_i["seconds"])
    assert tip_ids(r) == ["mode"]  # a Short reply: nothing to cut


def test_medium_reply_mode_tip_is_63_percent_and_2x():
    # GPT-6.1 Terra Medium: 49.6 s -> 18.3 s (-63 % CO2, ~2x faster)
    r = predict("Summarize this article about glaciers for me please", "chatgpt", "thinking", StubModel("summarize_extract", words=600))
    assert r["length_class"] == "Medium"
    assert r["tips"][0]["label"] == "Switch to Instant: −63 % CO₂, ~2× faster"


def test_same_prompt_in_instant_mode_is_B_with_no_mode_tip():
    r = predict(SHORT_TRANSLATION, "chatgpt", "no_thinking", StubModel("rewrite_translate", words=200))
    assert r["predicted"]["grade"] == "B" and r["recommended_mode"] == "no_thinking"
    assert r["tips"] == []


def test_thinking_extended_counts_as_thinking():
    # GPT-6.1 Terra (max -> non-reasoning) Short: 177.3 s -> 7.1 s (-96 % CO2, ~24x faster)
    r = predict(SHORT_TRANSLATION, "chatgpt", "thinking_extended", StubModel("rewrite_translate", words=200))
    assert r["tips"][0]["label"] == "Switch to Instant: −96 % CO₂, ~24× faster"
    assert predict("Solve 3x + 5 = 20", "chatgpt", "thinking_extended", StubModel("math"))["tips"] == []


def test_hard_math_on_instant_is_advice_not_a_saving():
    ref_t = policy.SITE_REFERENCE["chatgpt|thinking"]["Short"]
    r = predict("Prove that the sum of two even numbers is even", "chatgpt", "no_thinking", StubModel("math", 0.9, words=200))
    assert r["recommended_mode"] == "thinking" and r["if_recommended"]["grade"] == ref_t["grade"]
    tip = r["tips"][0]
    assert tip["id"] == "mode" and tip["kind"] == "advice" and tip["co2_extra_pct"] > 0
    assert "CritPt" in tip["evidence"] and "worth the extra energy" in tip["label"]
    assert tip_ids(r) == ["mode"]  # never a length tip on maths


def test_factual_hard_on_instant_gets_the_thinking_advice():
    r = predict("Why exactly does the Casimir effect depend on plate geometry?", "chatgpt", "no_thinking", StubModel("factual_hard", words=200))
    assert r["tips"][0]["kind"] == "advice" and "hard factual questions" in r["tips"][0]["label"]
    assert "HLE" in r["tips"][0]["evidence"]


def test_math_in_thinking_mode_needs_no_tip():
    r = predict("Solve 3x + 5 = 20", "chatgpt", "thinking", StubModel("math", 0.9))
    assert r["recommended_mode"] == "thinking" and r["tips"] == []


def test_low_confidence_gives_no_advice_and_no_tips():
    ref_tm = policy.SITE_REFERENCE["chatgpt|thinking"]["Medium"]
    r = predict(SHORT_TRANSLATION, "chatgpt", "thinking", StubModel("rewrite_translate", confidence=0.69))
    assert r["task"] == "rewrite_translate" and r["recommended_mode"] is None and r["if_recommended"] is None
    assert r["tips"] == [] and r["predicted"]["grade"] == ref_tm["grade"]  # the footprint is still predicted
    edge = predict(SHORT_TRANSLATION, "chatgpt", "thinking", StubModel("rewrite_translate", confidence=0.70))
    assert edge["recommended_mode"] == "no_thinking" and tip_ids(edge) == ["mode", "length"]  # >= 0.70


def test_auto_mode_reports_a_range_and_no_mode_tip():
    ref_i = policy.SITE_REFERENCE["chatgpt|no_thinking"]["Short"]
    ref_t = policy.SITE_REFERENCE["chatgpt|thinking"]["Short"]
    r = predict(SHORT_TRANSLATION, "chatgpt", "auto", StubModel("rewrite_translate", words=200))
    p = r["predicted"]
    assert p["mode"] == "auto" and p["grade"] is None and p["co2_g"] is None
    assert p["grade_range"] == [ref_i["grade"], ref_t["grade"]]
    assert p["co2_g_range"][0] == pytest.approx(ref_i["co2_g"], abs=0.005)
    assert p["co2_g_range"][1] == pytest.approx(ref_t["co2_g"], abs=0.01)
    assert p["seconds_range"] == [ref_i["seconds_range"][0], ref_t["seconds_range"][1]]
    assert "mode" not in tip_ids(r)  # the mode is unknown before sending
    assert r["recommended_mode"] == "no_thinking"


# --- the length tip ------------------------------------------------------------------------------------------------
def test_length_tip_on_a_long_instant_reply_is_big():
    # GPT-6.1 Terra (non-reasoning) Long: 26.3 s, writing_s_per_token = 1/63.0 -> cutting 1367 tokens saves ~82 %
    r = predict("Write a story about dragons", "chatgpt", "no_thinking", StubModel("writing_brainstorm", words=1100))
    assert r["length_class"] == "Long" and tip_ids(r) == ["length"]
    tip = r["tips"][0]
    assert tip["label"] == "Add “Keep it under 100 words.”: −82 % CO₂"
    assert tip["action"] == {"type": "insert", "phrase": "Keep it under 100 words."}
    assert tip["length_after"] == "Short" and tip["grade_after"] == "B"  # 4.6 s: 0.32 g CO2 (0 pts) + 4.31 mL water (1 pt) -> B


def test_length_tip_in_thinking_mode_is_small_and_second():
    # GPT-6.1 Terra (xhigh) Long: 56.8 s, writing_s_per_token = 1/66.0 -> cutting 1367 tokens saves ~36 % (stays D)
    r = predict("Write a story about dragons", "chatgpt", "thinking", StubModel("writing_brainstorm", words=1100))
    assert tip_ids(r) == ["mode", "length"]  # at most 2 tips: mode first
    assert r["tips"][1]["label"] == "Add “Keep it under 100 words.”: −36 % CO₂" and r["tips"][1]["grade_after"] == "D"


def test_length_tip_needs_a_medium_or_long_prediction():
    assert tips.length_tip("chatgpt", "no_thinking", "writing_brainstorm", "Short") is None


@pytest.mark.parametrize("task", ["code", "math"])
def test_no_length_tip_for_code_and_math(task):
    assert tips.length_tip("chatgpt", "no_thinking", task, "Long") is None


def test_length_tip_is_dropped_below_ten_percent():
    # GPT-6.1 Terra (max), Medium: 867 tokens x (1/68.0) s = 12.7 s of 187.2 s = 6.8 % < 10 %
    assert tips.length_tip("chatgpt", "thinking_extended", "writing_brainstorm", "Medium") is None
    # Long: 1367 tokens x (1/68.0) s = 20.1 s of 194.2 s = 10.3 % >= 10 %
    assert tips.length_tip("chatgpt", "thinking_extended", "writing_brainstorm", "Long")["label"].endswith("−10 % CO₂")


def test_length_tip_saving_arithmetic():
    seconds = policy.seconds_for("chatgpt", "no_thinking", "Medium")
    s_per_token = policy.WRITING_S_PER_TOKEN["chatgpt|no_thinking"]["Medium"]
    saved = (1000 - 100 / 0.75) * s_per_token
    tip = tips.length_tip("chatgpt", "no_thinking", "writing_brainstorm", "Medium")
    assert tip["seconds_after"] == pytest.approx(seconds - saved)
    assert tip["co2_saving_pct"] == pytest.approx(100 * saved / seconds)
    assert tip["co2_saving_g"] == pytest.approx(saved * policy.PER_SECOND["chatgpt"]["co2_g"])


def test_length_tip_in_auto_mode_is_judged_on_the_instant_slope():
    tip = tips.length_tip("chatgpt", "auto", "writing_brainstorm", "Long")
    assert tip["label"].endswith("−82 % CO₂") and tip["grade_after"] is None


# --- no tip without a task, other sites, no model -------------------------------------------------------------------
def test_pre_send_tips_need_a_task_and_a_confident_classifier():
    kw = dict(site="chatgpt", mode="thinking", length="Medium", advised="no_thinking")
    assert tips.pre_send_tips(task=None, confidence=0.99, **kw) == []
    assert tips.pre_send_tips(task="rewrite_translate", confidence=0.6999, **kw) == []
    assert len(tips.pre_send_tips(task="rewrite_translate", confidence=0.70, **kw)) == 2
    assert tips.pre_send_tips(task="rewrite_translate", confidence=0.9, advised=None, **{k: v for k, v in kw.items() if k != "advised"}) \
        [0]["id"] == "length"


def test_without_a_trained_model_only_the_footprint_is_predicted(monkeypatch):
    monkeypatch.setattr(predict_mod, "get_model", lambda: None)
    r = predict("Tell me about dinosaurs", "chatgpt", "no_thinking")
    assert r["model_loaded"] is False and r["task"] is None and r["recommended_mode"] is None and r["tips"] == []
    assert r["length_class"] == "Medium" and r["length_source"] == "default" and r["predicted"]["grade"] == "C"
    assert any("model.json" in w for w in r["warnings"])


def test_site_without_a_reference_for_the_mode():
    r = predict(SHORT_TRANSLATION, "deepseek", "thinking_extended", StubModel("rewrite_translate"))
    assert r["predicted"] is None and any("no reference" in w for w in r["warnings"])


def test_other_sites_use_their_own_host_factors():
    # DeepSeek V4 Pro 0813 (high -> non-reasoning) Short from site_reference.json: 8.22 g -> 0.90 g (-89 %)
    ref_ds = policy.SITE_REFERENCE["deepseek|thinking"]["Short"]
    r = predict("Tell me about dinosaurs briefly", "deepseek", "thinking", StubModel("factual_simple"))
    assert r["predicted"]["co2_g"] == pytest.approx(ref_ds["co2_g"], abs=0.05) and r["predicted"]["grade"] == "E"
    assert r["tips"][0]["label"].startswith("Switch to standard mode: −89 %")


def test_result_has_no_profile_or_chips():
    r = predict(SHORT_TRANSLATION, "chatgpt", "thinking", StubModel("rewrite_translate"))
    assert "profile" not in r and "chips" not in r  # eco-profiles were withdrawn in v2


# --- the HTTP endpoint ---------------------------------------------------------------------------------------------
def test_api_predict(monkeypatch, clean_store):
    monkeypatch.setattr(predict_mod, "get_model", lambda: StubModel("rewrite_translate", words=200))
    ref_t = policy.SITE_REFERENCE["chatgpt|thinking"]["Short"]
    r = client.post("/api/predict", json={"text": SHORT_TRANSLATION, "site": "chatgpt", "mode": "thinking"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["task"] == "rewrite_translate" and body["predicted"]["grade"] == ref_t["grade"]
    assert body["tips"][0]["label"] == "Switch to Instant: −82 % CO₂, ~5× faster"
    assert {"task", "task_confidence", "length_class", "recommended_mode", "predicted", "if_recommended", "tips"} <= set(body)
    # privacy: nothing is stored and the text is not echoed back
    assert "Bonjour" not in r.text
    assert client.get("/api/stats").json()["totals"]["events"] == 0


def test_api_predict_without_model_still_answers(monkeypatch):
    monkeypatch.setattr(predict_mod, "get_model", lambda: None)
    r = client.post("/api/predict", json={"text": "hello there", "site": "chatgpt", "mode": "no_thinking"})
    assert r.status_code == 200 and r.json()["model_loaded"] is False and r.json()["predicted"]["grade"] == "C"


@pytest.mark.parametrize("bad", [{"text": ""}, {"site": "bing"}, {"mode": "turbo"}, {"text": "x" * 200_001}, {}])
def test_api_predict_validation(bad):
    body = {"text": "hello", "site": "chatgpt", "mode": "thinking"}
    body = {**body, **bad} if bad else {"site": "chatgpt"}
    assert client.post("/api/predict", json=body).status_code == 422
