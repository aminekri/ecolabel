"""Build tests/parity/expected.json: what the PYTHON engine answers for a fixed set of cases.

    python tests/parity/make_fixtures.py            rewrite expected.json (do this after retraining the model or rebuilding the tables)
    python tests/parity/make_fixtures.py --check    exit 1 if expected.json is out of date

``tests/parity/parity.js`` replays the same cases through extension/classifier.js + extension/engine_logic.js and compares.
tests/test_parity.py fails when expected.json is stale, so the JS and Python twins cannot silently drift apart.

Cases: the 26 hand-picked "parity prompts" (modes, sites, rules, tips), every evaluation and "wild" prompt for the classifier,
edge-case strings, grading boundaries, footprint and measure cases, number formatting, the length rules at their class
boundaries, the thinking-policy cues, and the tips with synthetic task / confidence / length (independent of the model).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from engine import classifier, config, grading, measure as measure_mod, policy, tips  # noqa: E402
from engine.footprint import site_footprint  # noqa: E402
from engine.predict import predict  # noqa: E402

OUT = Path(__file__).resolve().parent / "expected.json"

TRANSLATION = "Translate this paragraph into French: The meeting has been moved to Thursday at 3 pm. Please confirm your attendance before Friday."
LONG_TRANSLATION = "Translate to French: " + "bonjour mes amis " * 700
LONG_REWRITE = "Rewrite this to sound more polite: " + "give me the report now " * 150
GLACIERS = "Summarize this article about glaciers for me:\n" + "Glaciers around the world are retreating faster than at any time on record, according to new satellite data. " * 8
TRACE = ("I get this error when I run my script:\nTraceback (most recent call last):\n  File \"main.py\", line 14, in <module>\n"
         "    result = compute(data)\nKeyError: 'price'\nWhat does it mean and how do I fix it?")
LONG_CODE = "Fix this python code:\n```python\n" + "\n".join(f"x{i} = compute({i})" for i in range(20)) + "\nprint(x0)\n```"
MULTI_PART = "1. Who wrote Hamlet?\n2. When was it first performed?\n3. Why is it still studied?"

# (text, site, mode): the parity prompts
PREDICT_CASES = [
    (TRANSLATION, "chatgpt", "thinking"), (TRANSLATION, "chatgpt", "no_thinking"), (TRANSLATION, "chatgpt", "auto"),
    (TRANSLATION, "chatgpt", "thinking_extended"),
    (LONG_TRANSLATION, "chatgpt", "no_thinking"), (LONG_REWRITE, "chatgpt", "no_thinking"), (GLACIERS, "chatgpt", "thinking"),
    ("Solve 3x + 5 = 20 for x", "chatgpt", "no_thinking"), ("Solve 3x + 5 = 20 for x", "chatgpt", "thinking"),
    ("Prove that the sum of two even numbers is even", "chatgpt", "no_thinking"),
    ("Write a python function that merges two sorted lists", "chatgpt", "no_thinking"), (TRACE, "chatgpt", "no_thinking"),
    (LONG_CODE, "chatgpt", "no_thinking"), ("What is the capital of Australia?", "chatgpt", "thinking"),
    ("Explain how rainbows form in great detail", "chatgpt", "no_thinking"), ("Explain recursion step by step in great detail", "chatgpt", "thinking"),
    ("Write a short story about a robot who wants to become a chef", "chatgpt", "no_thinking"),
    ("Give me 3 bullet points on why sleep matters", "chatgpt", "no_thinking"), ("Answer in under 50 words: why is the sky blue?", "chatgpt", "thinking"),
    ("Tell me about dinosaurs briefly", "deepseek", "thinking"), (TRANSLATION, "claude", "no_thinking"), (TRANSLATION, "claude", "thinking"),
    ("Summarize this: " + "the committee approved the budget. " * 40, "chatgpt", "thinking_extended"), (MULTI_PART, "chatgpt", "no_thinking"),
    ("Traduis ce texte en anglais : Bonjour tout le monde, ça va très bien aujourd’hui ! 🌍", "chatgpt", "thinking"),
    ("ok", "chatgpt", "auto"), ("  Brainstorm\tten   names\nfor a coffee shop  ", "chatgpt", "thinking"),
]

EDGE_TEXTS = ["", " ", "\t\n", "a", "ab", "é", "ok", "Café naïve résumé — Привет 日本語 テスト", "§§ ¶¶", "🌍🌍 hello 🌍", "ALL CAPS PROMPT HERE",
              "a    b\t\tc\n\n\nd", "İstanbul is in Türkiye", "𝔘𝔫𝔦𝔠𝔬𝔡𝔢 text", "non breaking spaces here", "x" * 3000,
              "Hello, World! It's 3.14 o'clock.", "What's 15% of 240?", "<script>alert('hi')</script>", "SELECT * FROM users WHERE id = 1;"]

GRADING_CASES = (
    [(c, w, 0.0) for c, w in [(0, 0), (0.257, 3.17), (0.2571, 3.1701), (0.704, 9.36), (0.7041, 9.3601), (1.336, 19.5), (1.3361, 19.5001),
                              (2.438, 38.07), (2.4381, 38.0701), (0.393, 5.34), (2.963, 40.25), (8.5, 99), (0.1, 50), (50, 0.1), (1e6, 1e6)]]
    + [(0.393, 5.34, s) for s in (0.0, 0.49, 0.5, 0.79, 0.8, 0.95, 1.0)] + [(2.963, 40.25, s) for s in (0.5, 0.8)] + [(0.3, 4.0, 0.8), (1.0, 12.0, 0.5)]
)
FOOTPRINT_CASES = [("chatgpt", s) for s in (0, 0.5, 5.7, 16.1, 43.0, 90.6, 120)] + [("deepseek", 61.7), ("deepseek", 3.0), ("claude", 20.0), ("claude", 75.5)]

MEASURE_CASES = [  # (site, mode, total_s, output_chars, task, thinking_s)
    ("chatgpt", "thinking", 43.0, 1200, "rewrite_translate", None), ("chatgpt", "no_thinking", 5.7, 1200, "rewrite_translate", None),
    ("chatgpt", "thinking", 36.5, 1200, None, None), ("chatgpt", "no_thinking", 12.5, 800, "math", None), ("chatgpt", "thinking", 60, 4000, "math", None),
    ("chatgpt", "auto", 45.2, 2500, "summarize_extract", 31), ("chatgpt", "auto", 8.1, 3000, "factual_simple", None), ("chatgpt", "no_thinking", 22.0, 6500, "writing_brainstorm", None),
    ("chatgpt", "thinking_extended", 100.0, 9000, "code", None), ("chatgpt", "thinking", 2.0, 100, "factual_simple", None), ("chatgpt", "thinking", 50, 4000, "factual_hard", None),
    ("chatgpt", "thinking", 5.0, 0, "rewrite_translate", None), ("chatgpt", "thinking", 20, 10000, "writing_brainstorm", None),
    ("deepseek", "thinking", 61.7, 5000, "rewrite_translate", None), ("deepseek", "no_thinking", 9.0, 1000, "math", None),
    ("claude", "no_thinking", 15.0, 2000, "summarize_extract", None), ("claude", "thinking", 30.0, 2000, "math", None),
    ("chatgpt", "no_thinking", 0.0, 0, "math", None),
]
FIXED_CASES = [(0.5, 0), (1.5, 0), (2.5, 0), (3.5, 0), (0.4999, 0), (2.4999, 0), (86.7, 0), (7.4, 0), (0.125, 2), (0.375, 2), (2.675, 2), (0.126, 2), (1.005, 2), (0.05, 1), (0.25, 1)]

# --- length rules, straight at the class boundaries (the model's own predictions are all small, so predict() never reaches them) ---
LENGTH_WORDS = [0, 1, 10, 100, 200, 300, 486, 487, 488, 600, 936, 937, 938, 1000, 5000]
LENGTH_TOKENS = [0, 1, 300, 649, 649.99, 650, 651, 1000, 1249, 1250, 1251, 5000]
LENGTH_CASES = [  # (text, predicted_words)
    ("Answer in under 490 words: why is the sky blue?", None), ("Answer in under 480 words: why is the sky blue?", None),
    ("Answer in 950 words: why is the sky blue?", None), ("Answer in 900 words: why is the sky blue?", None),
    ("Answer within 50 words: why is the sky blue?", 900), ("Tell me about whales", 480), ("Tell me about whales", 490),
    ("Tell me about whales", 600), ("Tell me about whales", 936), ("Tell me about whales", 940), ("Tell me about whales", 0.5), ("Tell me about whales", None),
    ("Translate this: " + "word " * 500, 10), ("Translate this: hello", 600), ("Explain this in great detail", 10), ("Briefly explain essays", 900),
    ("Give me 5 bullet points on sleep", 900), ("Give me 12 bullet points on sleep", 10), ("Give me three bullets on sleep", 900),
    ("Give me 0 bullet points on sleep", 10), ("Yes or no: is the sky blue?", 900), ("Write a comprehensive guide", 10),
    ("Explain it step-by-step", 10), ("a " * 6001, 10), ("a " * 6000, 10), ("Keep it under 100 words.", 900), ("Keep it under 100 words.", None),
]
ADVISED_CASES = [  # (task, text)
    ("math", "Solve 3x + 5 = 20"), ("code", "write a function"), ("code", "Please debug this"), ("code", "use an efficient algorithm"), ("code", "Optimise my loop"),
    ("code", "I got a KeyError: 'x'\nTraceback (most recent call last):\n  File \"a.py\", line 1, in <module>"), ("code", "java.lang.NullPointerException at Main.run(Main.java:12)"),
    ("code", "Fix this:\n```python\n" + "\n".join(f"a{i} = {i}" for i in range(15)) + "\n```"), ("code", "Fix this:\n```python\n" + "\n".join(f"a{i} = {i}" for i in range(16)) + "\n```"),
    ("code", "\n".join(f"line {i}" for i in range(16))), ("factual_hard", "Why exactly is the sky blue?"), ("factual_simple", "What is the capital of Peru?"),
    ("rewrite_translate", "Translate this"), ("summarize_extract", "Summarize"), ("writing_brainstorm", "Write a poem"), ("not_a_task", "Hello"), (None, "Hello"),
]
CODE_ERROR = "Traceback (most recent call last):\n  File \"a.py\", line 1, in <module>\nKeyError: 'x'"
TIP_CASES = [  # (text, site, mode, task, confidence, length)
    ("Translate this into French: hello", "chatgpt", "thinking", "rewrite_translate", 0.9, "Short"),
    ("Translate this into French: hello", "chatgpt", "thinking_extended", "rewrite_translate", 0.9, "Short"),
    ("Translate this into French: hello", "chatgpt", "no_thinking", "rewrite_translate", 0.9, "Short"),
    ("Translate this into French: hello", "chatgpt", "thinking", "rewrite_translate", 0.9, "Medium"),
    ("Translate this into French: hello", "chatgpt", "thinking", "rewrite_translate", 0.9, "Long"),
    ("Summarize this article about glaciers", "chatgpt", "no_thinking", "summarize_extract", 0.9, "Medium"),
    ("Summarize this article about glaciers", "chatgpt", "no_thinking", "summarize_extract", 0.9, "Long"),
    ("Summarize this article about glaciers", "chatgpt", "auto", "summarize_extract", 0.9, "Medium"),
    ("Summarize this article about glaciers", "chatgpt", "thinking", "summarize_extract", 0.69, "Medium"),
    ("Summarize this article about glaciers", "chatgpt", "thinking", "summarize_extract", 0.70, "Medium"),
    ("Summarize this article about glaciers", "chatgpt", "thinking_extended", "summarize_extract", 0.9, "Medium"),
    ("Summarize this article about glaciers", "chatgpt", "thinking_extended", "summarize_extract", 0.9, "Long"),
    ("Prove that the sum of two even numbers is even", "chatgpt", "no_thinking", "math", 0.9, "Short"),
    ("Prove that the sum of two even numbers is even", "chatgpt", "no_thinking", "math", 0.9, "Long"),
    ("Solve 3x + 5 = 20", "chatgpt", "thinking", "math", 0.9, "Medium"),
    ("Explain why the sky is blue to me", "chatgpt", "no_thinking", "factual_hard", 0.9, "Medium"),
    ("Explain why the sky is blue to me", "chatgpt", "thinking", "factual_hard", 0.9, "Medium"),
    ("What is the capital of Peru?", "chatgpt", "thinking", "factual_simple", 0.9, "Short"),
    ("Write a poem about the sea", "chatgpt", "no_thinking", "writing_brainstorm", 0.8, "Long"),
    ("Write a poem about the sea", "deepseek", "thinking", "writing_brainstorm", 0.8, "Long"),
    ("Write a poem about the sea", "deepseek", "no_thinking", "writing_brainstorm", 0.8, "Medium"),
    ("Hello there", "claude", "thinking", "factual_simple", 0.9, "Short"), ("Hello there", "claude", "no_thinking", "writing_brainstorm", 0.9, "Medium"),
    ("Fix my loop", "chatgpt", "thinking", "code", 0.9, "Medium"), ("Fix my loop", "chatgpt", "no_thinking", "code", 0.9, "Medium"),
    ("Debug this: " + CODE_ERROR, "chatgpt", "no_thinking", "code", 0.9, "Medium"), ("Debug this: " + CODE_ERROR, "chatgpt", "thinking", "code", 0.9, "Long"),
    ("Anything", "chatgpt", "thinking", None, 0.9, "Short"), ("Anything", "chatgpt", "thinking", "rewrite_translate", 0.0, "Medium"),
]


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def build() -> dict:
    model = classifier.get_model()
    if model is None:
        raise SystemExit("extension/model.json is missing: run the training notebook first")
    ev = [p["prompt"] for p in read_jsonl(ROOT / "eval" / "prompts.jsonl")]
    wild = [p["text"] for name in ("wild_prompts.jsonl", "wild_b_prompts.jsonl") for p in read_jsonl(ROOT / "eval" / name)]
    texts = [c[0] for c in PREDICT_CASES] + ev + wild + EDGE_TEXTS

    cls = []
    for text in dict.fromkeys(texts):  # unique, in order
        c = model.classify(text)
        cls.append({"text": text, "label": c["label"], "confidence": c["confidence"], "probs": c["probs"], "words": model.predict_words(text)})

    return {
        "meta": {"classes": model.classes, "tables": "extension/extension_tables.json", "model": "extension/model.json"},
        "classifier": cls,
        "predict": [{"text": t, "site": s, "mode": m, "result": predict(t, s, m, model)} for t, s, m in PREDICT_CASES],
        "grading": [{"co2_g": c, "water_ml": w, "waste": s, "grade": grading.grade(c, w, s), "points": grading.grade_points(c, w, s)} for c, w, s in GRADING_CASES],
        "footprint": [{"site": site, "seconds": s, **(fp := site_footprint(s, site)),
                       "grade": grading.grade(fp["co2_g"], fp["water_ml"]),
                       "grade_range": list(grading.grade_range(fp["co2_range"], fp["water_range"]))} for site, s in FOOTPRINT_CASES],
        "measure": [{"args": {"site": site, "mode": mode, "total_s": t, "output_chars": chars, "task": task, "thinking_s": th},
                     "result": measure_mod.measure(site=site, mode=mode, total_s=t, output_chars=chars, task=task, thinking_s=th)}
                    for site, mode, t, chars, task, th in MEASURE_CASES],
        "fixed": [{"x": x, "digits": d, "text": f"{x:.{d}f}"} for x, d in FIXED_CASES],
        "length_words": [{"words": w, "class": policy.length_class_from_words(w)} for w in LENGTH_WORDS],
        "length_tokens": [{"tokens": t, "class": policy.length_class_from_tokens(t)} for t in LENGTH_TOKENS],
        "length": [{"text": t, "predicted_words": pw, "result": list(policy.length_class(t, pw))} for t, pw in LENGTH_CASES],
        "advised": [{"task": task, "text": t, "result": policy.advised_mode(task, t)} for task, t in ADVISED_CASES],
        "tips": [{"text": t, "site": s, "mode": m, "task": task, "confidence": conf, "length": length, "advised": policy.advised_mode(task, t),
                  "result": tips.pre_send_tips(site=s, mode=m, task=task, confidence=conf, length=length, advised=policy.advised_mode(task, t))}
                 for t, s, m, task, conf, length in TIP_CASES],
        "tasks": list(config.TASKS),
    }


def main() -> int:
    data = json.loads(json.dumps(build(), ensure_ascii=False))  # tuples -> lists, like the file
    if "--check" in sys.argv:
        current = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else None
        if current != data:
            print("tests/parity/expected.json is out of date: run  python tests/parity/make_fixtures.py")
            return 1
        print("tests/parity/expected.json is up to date")
        return 0
    with OUT.open("w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        f.write("\n")
    print(f"wrote {OUT.relative_to(ROOT)}: {len(data['classifier'])} classifier texts, {len(data['predict'])} predict cases, "
          f"{len(data['grading'])} grading, {len(data['footprint'])} footprint, {len(data['measure'])} measure, {len(data['tips'])} tips "
          f"({OUT.stat().st_size / 1e3:.0f} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
