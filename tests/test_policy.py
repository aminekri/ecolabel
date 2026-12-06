"""T15: length rules, thinking policy and the pre-send footprint prediction (CLAUDE.md v2, 4.2, 4.4, 4.5)."""
import pytest

from engine import policy
from engine.config import TABLES
from engine.policy import advised_mode, footprint_for, length_class, length_class_from_tokens, length_class_from_words

SHORT_TEXT = "Translate this paragraph into French: Bonjour tout le monde."


def test_token_class_edges_are_the_midpoints_of_the_dataset_sizes():
    assert policy.OUTPUT_TOKENS == {"Short": 300, "Medium": 1000, "Long": 1500}
    assert [length_class_from_tokens(t) for t in (0, 300, 649.9)] == ["Short"] * 3
    assert [length_class_from_tokens(t) for t in (650, 1000, 1249.9)] == ["Medium"] * 3
    assert [length_class_from_tokens(t) for t in (1250, 1500, 5000)] == ["Long"] * 3


def test_word_to_class_edges():
    # 100 tokens ~ 75 words: 487 words = 649 tokens (Short), 488 words = 651 tokens (Medium), 937 / 938 for Medium / Long
    assert [length_class_from_words(w) for w in (1, 200, 487)] == ["Short"] * 3
    assert [length_class_from_words(w) for w in (488, 750, 937)] == ["Medium"] * 3
    assert [length_class_from_words(w) for w in (938, 1125, 5000)] == ["Long"] * 3


@pytest.mark.parametrize("text, words, expected", [
    # rules win over the model
    ("Explain photosynthesis briefly", 1100, ("Short", "rule")),
    ("Answer in one sentence: why is the sky blue?", 1100, ("Short", "rule")),
    ("Is Paris in France, yes or no?", 1100, ("Short", "rule")),
    ("Explain recursion in 50 words", 1100, ("Short", "rule")),
    ("Explain recursion in 700 words", 10, ("Medium", "rule")),
    ("Describe the Roman empire in 1000 words", 10, ("Long", "rule")),
    ("List the causes of WW1. Answer in 5 bullet points.", 1100, ("Short", "rule")),
    ("Give me three bullets on caching", 1100, ("Short", "rule")),
    ("Give me 25 bullet points on caching", None, ("Medium", "default")),  # more than 10 bullets: not short
    ("Write a detailed essay about the French revolution", 50, ("Long", "rule")),
    ("Explain how vaccines work in great detail", 50, ("Long", "rule")),
    ("Give me the full report and the complete code", 50, ("Long", "rule")),
    ("word " * 6001, 50, ("Long", "rule")),  # a 6,000+ word input is the dataset's Long case
    ("word " * 6001 + " briefly", 50, ("Long", "rule")),  # ... and wins over "briefly"
    ("word " * 6000, 50, ("Short", "model")),  # exactly 6,000 words is not "more than"
    ("Write a detailed answer but keep it brief", 50, ("Short", "rule")),  # briefly beats a Long cue
    # v2: no special rule for translation or "only the output": the model decides
    (SHORT_TEXT, 1100, ("Long", "model")),
    # no rule: the model, then the default
    ("Tell me about dinosaurs", 200, ("Short", "model")),
    ("Tell me about dinosaurs", 600, ("Medium", "model")),
    ("Tell me about dinosaurs", None, ("Medium", "default")),
])
def test_length_rules(text, words, expected):
    assert length_class(text, words) == expected


@pytest.mark.parametrize("task, text, expected", [
    ("math", "Solve 2x + 3 = 7", "thinking"),
    ("factual_hard", "Why exactly does ice float?", "thinking"),
    ("factual_simple", "What is the capital of France?", "no_thinking"),
    ("rewrite_translate", SHORT_TEXT, "no_thinking"),
    ("summarize_extract", "Summarize this article", "no_thinking"),
    ("writing_brainstorm", "Write a poem", "no_thinking"),
    ("code", "How do I print hello in python?", "no_thinking"),
    ("code", "Why is this slow? Please optimise it", "thinking"),
    ("code", "Please optimize this", "thinking"),
    ("code", "Help me debug this", "thinking"),
    ("code", "What algorithm should I use here?", "thinking"),
    ("code", 'Traceback (most recent call last):\n  File "a.py", line 3, in <module>\nValueError', "thinking"),
    ("code", "Fix this: NullPointerException at Foo.bar(Foo.java:12)", "thinking"),
    ("code", "Fix this:\n" + "\n".join(f"x{i} = {i}" for i in range(16)), "thinking"),  # 16 lines of code
    ("code", "Fix this:\n```python\n" + "\n".join(f"x{i} = {i}" for i in range(15)) + "\n```", "no_thinking"),  # 15 lines: not > 15
    ("code", "Fix this:\n```python\n" + "\n".join(f"x{i} = {i}" for i in range(16)) + "\n```", "thinking"),
    (None, "anything", None),
    ("unknown_label", "anything", None),
])
def test_thinking_policy(task, text, expected):
    assert advised_mode(task, text) == expected


def test_policy_table_is_the_one_from_the_dataset():
    assert policy.POLICY == {"math": "thinking", "code": "thinking_if_cues", "factual_hard": "thinking", "factual_simple": "instant",
                             "rewrite_translate": "instant", "summarize_extract": "instant", "writing_brainstorm": "instant"}
    assert set(policy.POLICY) == set(policy.EVIDENCE)
    assert policy.MIN_CONFIDENCE == 0.70 and policy.LENGTH_TIP_MIN_SAVING == 0.10
    # the evidence quoted for the dataset-backed rows (2026 benchmark suite from thinking_value.json)
    assert "CritPt" in policy.EVIDENCE["math"] and "HLE" in policy.EVIDENCE["factual_hard"]


def test_thinking_family():
    assert policy.thinking_family("thinking") == "thinking" == policy.thinking_family("thinking_extended")
    assert policy.thinking_family("no_thinking") == "no_thinking" and policy.thinking_family("auto") == "auto"


def test_footprint_for_the_site_reference_cases():
    # Derived from data/derived/site_reference.json (GPT-6.1 Terra non-reasoning / xhigh / max)
    sites = TABLES["site_reference"]["sites"]
    for mode, length in [("no_thinking", "Short"), ("thinking", "Short"), ("thinking_extended", "Short"),
                         ("no_thinking", "Medium"), ("no_thinking", "Long")]:
        ref = sites[f"chatgpt|{mode}"]["by_length"][length]
        got = footprint_for("chatgpt", mode, length)
        assert got["co2_g"] == pytest.approx(ref["co2_g"], rel=0.01, abs=0.005)
        assert got["seconds"] == ref["seconds"] and got["seconds_range"] == ref["seconds_range"]
        assert got["grade"] == ref["grade"] and got["grade_range"] == ref["grade_range"]


def test_footprint_for_reproduces_every_site_reference_row():
    n = 0
    for key, by_length in TABLES["extension_tables"]["site_reference"].items():
        site, mode = key.split("|")
        for length, d in by_length.items():
            fp = footprint_for(site, mode, length)
            assert fp["co2_g"] == pytest.approx(d["co2_g"], rel=0.01, abs=0.002), (key, length)
            assert fp["water_ml"] == pytest.approx(d["water_ml"], rel=0.01, abs=0.02), (key, length)
            assert fp["grade"] == d["grade"], (key, length)
            assert fp["grade_range"] == d["grade_range"], (key, length)  # P25-P75 range
            assert fp["seconds_range"] == d["seconds_range"]
            n += 1
    assert n == 24  # 8 site|mode references (chatgpt x3, deepseek x2, claude x3) x 3 lengths


def test_footprint_for_unknown_cases():
    assert footprint_for("deepseek", "thinking_extended", "Short") is None  # no reference model in the dataset
    assert footprint_for("chatgpt", "no_such_mode", "Short") is None


def test_grade_range_contains_the_grade():
    for key, by_length in TABLES["extension_tables"]["site_reference"].items():
        site, mode = key.split("|")
        for length in by_length:
            fp = footprint_for(site, mode, length)
            lo, hi = fp["grade_range"]
            assert lo <= fp["grade"] <= hi, (key, length)
