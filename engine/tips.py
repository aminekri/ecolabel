"""Human-readable advice.  Every number in a tip is computed from the derived tables or from the measurement.

    pre_send_tips:  the two tips shown while typing (CLAUDE.md 4.6): the MODE tip and the LENGTH tip
    measure_tips:   the tips shown after a measured reply

MODE tip    policy mode != current mode and classifier confidence >= 0.70.  Saving = the reference time of the current mode vs
            the advised one at the same answer length (``site_reference``); both on the same host, so the CO2, water and
            energy savings are the same percentage.  It only EXPLAINS where to switch: we never click the site's controls.
LENGTH tip  "Keep it under 100 words.": predicted length Medium/Long, task not code/math, saving >= 10 % of the predicted
            footprint.  Saved seconds = (predicted answer tokens - the cap in tokens) x ``writing_s_per_token``.

The v1 "only the translation" and "remove verbosity" tips are gone (their savings cannot be quantified from the dataset).
``engine_logic.js`` (extension) is the JS twin of this file: keep the two in sync.
"""
from __future__ import annotations

import math

from . import grading, policy
from .policy import PER_SECOND, WORDS_PER_TOKEN

TASK_LABELS = {
    "math": "maths problems",
    "code": "coding",
    "factual_hard": "hard factual questions",
    "factual_simple": "simple factual questions",
    "rewrite_translate": "rewriting and translation",
    "summarize_extract": "summaries and extraction",
    "writing_brainstorm": "writing and brainstorming",
}

MODE_NAMES = {  # how each site calls its modes; unknown combinations fall back to a generic name
    "chatgpt": {"no_thinking": "Instant", "thinking": "Thinking", "thinking_extended": "Thinking (extended)"},
    "deepseek": {"no_thinking": "standard mode", "thinking": "DeepThink"},
    "claude": {"no_thinking": "standard mode", "thinking": "extended thinking"},
}
SITE_NAMES = {"chatgpt": "ChatGPT", "deepseek": "DeepSeek", "claude": "Claude"}

MAX_TIPS = 2
LENGTH_PHRASE = f"Keep it under {policy.LENGTH_TIP_WORDS} words."
NO_LENGTH_TIP_TASKS = ("code", "math")  # a short answer would hurt these


def mode_name(site: str, mode: str) -> str:
    return MODE_NAMES.get(site, {}).get(mode, mode.replace("_", " "))


def _saving(site: str, seconds_before: float, seconds_after: float) -> dict:
    """The saving of generating for ``seconds_after`` instead of ``seconds_before``: seconds x the site's per-second cost."""
    d = seconds_before - seconds_after
    ps = PER_SECOND[site]
    return {"co2_saving_pct": 100 * d / seconds_before, "co2_saving_g": d * ps["co2_g"],
            "water_saving_ml": d * ps["water_ml"], "energy_saving_wh": d * ps["energy_wh"],
            "seconds_before": seconds_before, "seconds_after": seconds_after}


def mode_tip(site: str, mode: str, task: str, advised: str, length: str) -> dict | None:
    """Switch mode: the policy's mode differs from the current one.  A saving, or "worth the extra energy" advice."""
    if mode == "auto" or policy.thinking_family(mode) == advised:
        return None  # Auto: the mode is unknown before sending; Thinking (medium or high) already counts as thinking
    s_cur, s_new = policy.seconds_for(site, mode, length), policy.seconds_for(site, advised, length)
    if not s_cur or not s_new:
        return None
    name = mode_name(site, advised)
    after = policy.footprint_for(site, advised, length)
    base = {"id": "mode", "action": {"type": "tell_user", "hint": f"Choose {name} in the model picker"},
            "mode_after": advised, "grade_after": after["grade"] if after else None}
    if s_new < s_cur:
        saving = _saving(site, s_cur, s_new)
        speedup = s_cur / s_new
        label = f"Switch to {name}: −{saving['co2_saving_pct']:.0f} % CO₂"
        if speedup >= 1.5:
            label += f", ~{math.floor(speedup)}× faster"  # rounded down: "at least ~N times", never an over-claim
        return {**base, "kind": "saving", "label": label, **saving, "speedup": speedup}
    return {**base, "kind": "advice", "label": f"{name} is worth the extra energy for {TASK_LABELS[task]}",
            "co2_extra_pct": 100 * (s_new / s_cur - 1), "evidence": policy.EVIDENCE[task]}


def length_tip(site: str, mode: str, task: str, length: str) -> dict | None:
    """Add "Keep it under 100 words.": the predicted answer is long and writing it dominates the time."""
    if task in NO_LENGTH_TIP_TASKS or length not in ("Medium", "Long"):
        return None
    use = "no_thinking" if mode == "auto" else mode  # Auto: judged on the Instant slope, the lower bound
    seconds = policy.seconds_for(site, use, length)
    s_per_token = (policy.WRITING_S_PER_TOKEN.get(f"{site}|{use}") or {}).get(length)
    if not seconds or not s_per_token:
        return None
    delta_tokens = policy.OUTPUT_TOKENS[length] - policy.LENGTH_TIP_WORDS / WORDS_PER_TOKEN
    if delta_tokens <= 0:
        return None
    saved = min(delta_tokens * s_per_token, seconds)
    if saved / seconds < policy.LENGTH_TIP_MIN_SAVING:
        return None
    saving = _saving(site, seconds, seconds - saved)
    after = policy.footprint_at(seconds - saved, site)
    return {"id": "length", "kind": "saving", "label": f"Add “{LENGTH_PHRASE}”: −{saving['co2_saving_pct']:.0f} % CO₂",
            "action": {"type": "insert", "phrase": LENGTH_PHRASE}, **saving, "length_after": "Short",
            "grade_after": grading.grade(after["co2_g"], after["water_ml"]) if mode != "auto" else None}


def pre_send_tips(*, site: str, mode: str, task: str | None, confidence: float, length: str, advised: str | None) -> list[dict]:
    """Up to 2 tips while typing: the mode tip first, then the length tip.  Needs a task (the classifier was trained)."""
    if task is None or confidence < policy.MIN_CONFIDENCE:
        return []  # a tip needs a confident task: the mode advice depends on it, the length tip must not hit code or maths
    out: list[dict] = []
    if advised is not None:
        tip = mode_tip(site, mode, task, advised, length)
        if tip:
            out.append(tip)
    tip = length_tip(site, mode, task, length)
    if tip:
        out.append(tip)
    return out[:MAX_TIPS]


def measure_tips(*, site: str, mode: str, task: str | None, tokens: float, saving: dict) -> list[str]:
    """Up to 3 short tips for a measured reply: thinking advice (both ways), then answer length."""
    tips: list[str] = []
    label = TASK_LABELS.get(task)
    pol = policy.policy_mode(task)
    evidence = policy.EVIDENCE.get(task)

    if saving.get("mode") and saving.get("policy_approved"):
        tips.append(
            f"For {label}, {mode_name(site, saving['mode'])} is enough: about {saving['pct']:.0f} % less CO₂ "
            f"({saving['co2_g']:.2f} g saved on this reply). Evidence: {evidence}."
        )
    elif pol == "thinking" and policy.thinking_family(mode) == "no_thinking":
        tips.append(
            f"For {label}, {mode_name(site, 'thinking')} is worth the extra energy. "
            f"Evidence: {evidence}. Double-check this answer or retry with it."
        )
    elif pol in ("thinking", "instant") and policy.thinking_family(mode) == {"thinking": "thinking", "instant": "no_thinking"}[pol]:
        tips.append(f"{mode_name(site, mode)} is the right mode for {label}. Evidence: {evidence}.")

    length = policy.length_class_from_tokens(tokens)
    s_per_token = (policy.WRITING_S_PER_TOKEN.get(f"{site}|{mode}") or {}).get(length)
    if s_per_token and tokens >= policy.OUTPUT_TOKENS["Medium"]:
        wh_per_100 = 100 * s_per_token * PER_SECOND[site]["energy_wh"]
        tips.append(
            f"Long answers add up: about {wh_per_100:.2f} Wh per 100 tokens on {SITE_NAMES.get(site, site)} "
            f"{mode_name(site, mode)}. Ask for a shorter answer when you can."
        )
    return tips
