"""Thinking policy, answer-length rules and the pre-send footprint prediction (CLAUDE.md v2, 4.2, 4.4, 4.5).

Everything here uses only ``extension_tables.json`` (the same compact table the browser loads) and plain regular
expressions that are portable to JavaScript, so ``engine_logic.js`` is an exact twin:

    length    = rules (below) -> else the length model -> else a default class
    seconds   = site_reference[site|mode][length].seconds        (average over the 5 latency-percentile pairs)
    range     = site_reference[site|mode][length].seconds_range  (P25-P75 of the daily snapshots)
    footprint = seconds x per_second[site]                       (the grade range = the grades at the two ends of the range)

Prompt text is only ever read, never stored.
"""
from __future__ import annotations

import re
from bisect import bisect_right

from . import grading
from .config import TABLES

ET: dict = TABLES["extension_tables"]
SITE_REFERENCE: dict = ET["site_reference"]
OUTPUT_TOKENS: dict = ET["output_tokens"]
PER_SECOND: dict = ET["per_second"]
WRITING_S_PER_TOKEN: dict = ET["writing_s_per_token"]  # "site|mode" -> length -> seconds of writing per output token
POLICY: dict = ET["policy"]  # task -> "thinking" | "thinking_if_cues" | "instant"
EVIDENCE: dict = ET["policy_evidence"]
RULES: dict = ET["rules"]

LENGTHS = tuple(OUTPUT_TOKENS)  # ("Short", "Medium", "Long") = 300 / 1000 / 1500 output tokens in the dataset
DEFAULT_LENGTH = "Medium"  # used only when neither a rule nor the length model can say (flagged length_source="default")
WORDS_PER_TOKEN = 0.75  # rule of thumb for English (100 tokens ~ 75 words); not from the dataset
LONG_INPUT_WORDS = 6000  # CLAUDE.md 4.5: an input of more than ~6,000 words is the dataset's "Long" case
CODE_LONG_LINES = 15  # CLAUDE.md 4.4: code with more than 15 lines counts as a hard coding prompt
MIN_CONFIDENCE: float = RULES["tip_min_confidence"]  # mode tip only above this classifier confidence (0.70)
LENGTH_TIP_MIN_SAVING: float = RULES["length_tip_min_saving"]  # length tip only if it saves >= 10 % of the predicted footprint
LENGTH_TIP_WORDS = 100  # "Keep it under 100 words."

# A reply of N tokens belongs to the nearest dataset class: the cut points are the midpoints of 300 / 1000 / 1500
_TOKEN_EDGES = [(OUTPUT_TOKENS[a] + OUTPUT_TOKENS[b]) / 2 for a, b in zip(LENGTHS, LENGTHS[1:])]

_NUMBERS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
_NUM = r"(\d{1,2}|" + "|".join(_NUMBERS) + ")"

# --- length rules (all matched on the lower-cased prompt) -------------------------------------------------------
WORDS_LIMIT = re.compile(
    r"\b(?:in|within|under|less than|fewer than|no more than|at most|max(?:imum)?(?: of)?) (\d{1,5}) words?\b")
BULLETS = re.compile(r"\b" + _NUM + r" bullet(?:ed)?(?:[ -](?:points?|items?)|s)?\b")  # "5 bullet points", "three bullets"
SHORT_CUES = re.compile(
    r"\bbrief(?:ly)?\b|\bone[- ]sentence\b|\bin (?:a|one|1) (?:sentence|line|word)\b|\byes[ /]or[ /]no\b")
LONG_CUES = re.compile(
    r"\bdetailed\b|\bin (?:great |full |more )?detail\b|\bin[- ]depth\b|\bessays?\b|\bfull report\b|\bcomplete code\b"
    r"|\bcomprehensive\b|\bstep[- ]by[- ]step\b")

# --- thinking policy cues for code (CLAUDE.md 4.4) -----------------------------------------------------------------
ERROR_TRACE = re.compile(
    r"traceback \(most recent call last\)|\bstack ?trace\b|\bexception\b|\berror:|\bsegmentation fault\b"
    r"|\bat \S+\(\S+:\d+\)|file \".+\", line \d+")
ALGORITHM_CUES = re.compile(r"\balgorithm|\boptimi[sz]|\bdebug")
FENCE = re.compile(r"```[^\n`]*\n?(.*?)```", re.S)  # a fenced block; its first line (```python) is not code


def word_count(text: str) -> int:
    return len(text.split())


def length_class_from_words(words: float) -> str:
    """Dataset class (Short / Medium / Long) of an answer of ``words`` words."""
    return length_class_from_tokens(words / WORDS_PER_TOKEN)


def length_class_from_tokens(tokens: float) -> str:
    """Dataset class nearest to an answer of ``tokens`` tokens."""
    return LENGTHS[bisect_right(_TOKEN_EDGES, tokens)]


def _bullets_count(low: str) -> int | None:
    m = BULLETS.search(low)
    if not m:
        return None
    n = m.group(1)
    return _NUMBERS.get(n) or int(n)


def length_class(text: str, predicted_words: float | None) -> tuple[str, str]:
    """(class, source) with source in {"rule", "model", "default"}.  The rules win over the model (CLAUDE.md 4.5)."""
    low = text.lower()
    if word_count(text) > LONG_INPUT_WORDS:
        return "Long", "rule"
    m = WORDS_LIMIT.search(low)
    if m:
        return length_class_from_words(int(m.group(1))), "rule"
    bullets = _bullets_count(low)
    if SHORT_CUES.search(low) or (bullets is not None and 1 <= bullets <= 10):
        return "Short", "rule"
    if LONG_CUES.search(low):
        return "Long", "rule"
    if predicted_words is not None:
        return length_class_from_words(predicted_words), "model"
    return DEFAULT_LENGTH, "default"


def code_needs_thinking(text: str) -> bool:
    """CLAUDE.md 4.4 for ``code``: Thinking if > 15 lines of code, an error trace, or "algorithm / optimise / debug"."""
    low = text.lower()
    fenced = FENCE.findall(text)
    lines = [ln for block in fenced for ln in block.splitlines() if ln.strip()] if fenced else \
        [ln for ln in text.splitlines() if ln.strip()]
    return len(lines) > CODE_LONG_LINES or bool(ERROR_TRACE.search(low)) or bool(ALGORITHM_CUES.search(low))


def policy_mode(task: str | None) -> str | None:
    """The policy's raw value for a task: "thinking", "thinking_if_cues" or "instant" (None if unknown)."""
    return POLICY.get(task) if task else None


def advised_mode(task: str | None, text: str) -> str | None:
    """The thinking policy as a site mode: "thinking" or "no_thinking" (None if there is no task)."""
    p = policy_mode(task)
    if p is None:
        return None
    if p == "thinking_if_cues":
        return "thinking" if code_needs_thinking(text) else "no_thinking"
    return {"thinking": "thinking", "instant": "no_thinking"}[p]


def thinking_family(mode: str) -> str:
    """ChatGPT's choice is Instant vs Thinking: both reasoning levels (medium, high) count as "thinking"."""
    return "thinking" if mode in ("thinking", "thinking_extended") else mode


def seconds_for(site: str, mode: str, length: str) -> float | None:
    """Expected generation time of a reply of class ``length``: the latency-percentile average of the dataset (None if no reference)."""
    ref = (SITE_REFERENCE.get(f"{site}|{mode}") or {}).get(length)
    return ref["seconds"] if ref else None


def footprint_at(seconds: float, site: str) -> dict:
    """Footprint (energy, CO2, water) of ``seconds`` of generation: seconds x the site's per-second cost."""
    ps = PER_SECOND[site]
    return {"energy_wh": seconds * ps["energy_wh"], "co2_g": seconds * ps["co2_g"], "water_ml": seconds * ps["water_ml"]}


def footprint_for(site: str, mode: str, length: str) -> dict | None:
    """Predicted footprint and grade of a reply of class ``length`` in ``mode`` (None if the dataset has no reference).

    ``grade_range`` = the grades at the two ends of ``seconds_range`` (P25-P75 of the daily snapshots).
    """
    ref = (SITE_REFERENCE.get(f"{site}|{mode}") or {}).get(length)
    if not ref:
        return None
    seconds = ref["seconds"]
    lo, hi = ref["seconds_range"]
    fp, fp_lo, fp_hi = footprint_at(seconds, site), footprint_at(lo, site), footprint_at(hi, site)
    return {
        "mode": mode, "length_class": length, "seconds": seconds, "seconds_range": [lo, hi],
        "energy_wh": fp["energy_wh"], "co2_g": fp["co2_g"], "water_ml": fp["water_ml"],
        "grade": grading.grade(fp["co2_g"], fp["water_ml"]),
        "grade_range": [grading.grade(fp_lo["co2_g"], fp_lo["water_ml"]), grading.grade(fp_hi["co2_g"], fp_hi["water_ml"])],
    }
