"""Measured footprint of one reply + "what if you had used Instant" (CLAUDE.md v2 sections 4.1, 4.2, 4.4).

    seconds = measured generation time (browser or SDK)   -> energy / CO2 / water -> grade, grade range (U_min, U_max)
    saving  = the measured footprint vs the dataset's reference for Instant at the same answer length
              (``site_reference[site|no_thinking][length]``; the length class is the one nearest to the reply's tokens)

The saving is always reported when a thinking mode was used and Instant would have been cheaper ("with Instant this would
have been ~B").  It counts as WASTE (grade penalty, dashboard "saved") only when the policy says Instant is enough for the
task (``policy_approved``): hard maths on Thinking is not waste.

Browser timing includes network delay and rendering, so it slightly OVER-estimates server time (conservative).
"""
from __future__ import annotations

from . import grading, policy
from .footprint import site_footprint
from .tips import measure_tips

# Rule of thumb for English text (not from our dataset): ~4 characters per token.  The engine only receives the
# length of the answer (never its text), so this is the one place where tokens are estimated.  It only picks the
# length class of the "with Instant" comparison, never the measured footprint (which uses seconds).
CHARS_PER_TOKEN = 4.0

NO_SAVING = {"mode": None, "pct": 0.0, "co2_g": 0.0, "water_ml": 0.0, "energy_wh": 0.0, "grade": None,
             "length_class": None, "policy_approved": False, "evidence": None}


def resolve_mode(mode: str, thinking_s: float | None) -> str:
    """ChatGPT "Auto" only reveals its mode after the reply: a "Thought for N s" line means it thought."""
    if mode != "auto":
        return mode
    return "thinking" if thinking_s and thinking_s > 0 else "no_thinking"


def saving_if_instant(site: str, mode: str, task: str | None, tokens: float, used: dict) -> dict:
    """What Instant would have saved on this reply.  ``used`` is the MEASURED footprint (``site_footprint(total_s, site)``)."""
    if policy.thinking_family(mode) == "no_thinking":
        return dict(NO_SAVING)
    length = policy.length_class_from_tokens(tokens)
    ref = policy.footprint_for(site, "no_thinking", length)
    if ref is None or used["co2_g"] <= 0 or ref["co2_g"] >= used["co2_g"]:
        return dict(NO_SAVING)
    return {
        "mode": "no_thinking",
        "pct": 100 * (1 - ref["co2_g"] / used["co2_g"]),
        "co2_g": used["co2_g"] - ref["co2_g"],
        "water_ml": used["water_ml"] - ref["water_ml"],
        "energy_wh": used["energy_wh"] - ref["energy_wh"],
        "grade": ref["grade"],  # "with Instant this would have been ~X"
        "length_class": length,
        "policy_approved": policy.policy_mode(task) == "instant",
        "evidence": policy.EVIDENCE.get(task),
    }


def measure(*, site: str, mode: str, total_s: float, output_chars: int = 0, task: str | None = None,
            thinking_s: float | None = None) -> dict:
    """Footprint, grade and counterfactual of one measured reply (everything /api/measure returns except the event id)."""
    mode = resolve_mode(mode, thinking_s)
    tokens = output_chars / CHARS_PER_TOKEN
    fp = site_footprint(total_s, site)
    saving = saving_if_instant(site, mode, task, tokens, fp)

    waste = saving["pct"] / 100 if saving["policy_approved"] else 0.0  # share of CO2 a policy-approved alternative would have saved
    pts = grading.grade_points(fp["co2_g"], fp["water_ml"], waste)
    plain_pts = grading.grade_points(fp["co2_g"], fp["water_ml"])
    return {
        "site": site,
        "mode": mode,
        "seconds": total_s,
        "energy_wh": fp["energy_wh"],
        "co2_g": fp["co2_g"],
        "water_ml": fp["water_ml"],
        "grade": grading.GRADES[pts],
        "grade_range": list(grading.grade_range(fp["co2_range"], fp["water_range"], waste)),
        "waste_penalty": pts - plain_pts,
        "output_tokens": tokens,
        "saving_if_instant": saving,
        "tips": measure_tips(site=site, mode=mode, task=task, tokens=tokens, saving=saving),
    }
