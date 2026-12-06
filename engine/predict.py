"""Pre-send prediction for ``POST /api/predict`` (CLAUDE.md v2, 4.2-4.6): the Python twin of the browser logic.

    task + confidence   <- classifier (extension/model.json)
    length class        <- rules, then the length model, then a default            (policy.length_class)
    predicted footprint <- the mode's reference seconds x per-second cost          (policy.footprint_for)
    recommended mode    <- thinking policy, only if confidence >= 0.70             (policy.advised_mode)
    tips                <- the mode tip and the length tip                         (tips.pre_send_tips)

If the classifier was not trained yet (T20) the footprint is still predicted, with task = null and a warning.
The prompt text is used in memory and never stored.
"""
from __future__ import annotations

from . import policy, tips
from .classifier import TextModel, get_model

MODEL_MISSING = "classifier model not found (extension/model.json): train it with notebook 03 (T20); task, advice and tips are unavailable"


def _range_prediction(site: str, length: str) -> dict:
    """ChatGPT Auto: the mode is unknown before sending, so report the span between Instant and Thinking."""
    modes = [m for m in ("no_thinking", "thinking") if policy.footprint_for(site, m, length)]
    fps = [policy.footprint_for(site, m, length) for m in modes]
    if not fps:
        return {}
    lo, hi = min(fps, key=lambda f: f["co2_g"]), max(fps, key=lambda f: f["co2_g"])
    return {"mode": "auto", "length_class": length, "grade": None,
            "grade_range": [lo["grade_range"][0], hi["grade_range"][1]],
            "co2_g": None, "water_ml": None, "energy_wh": None, "seconds": None,
            "co2_g_range": [lo["co2_g"], hi["co2_g"]], "seconds_range": [min(f["seconds_range"][0] for f in fps), max(f["seconds_range"][1] for f in fps)],
            "modes_considered": modes}


def predict(text: str, site: str, mode: str, model: TextModel | None = None) -> dict:
    model = model or get_model()
    warnings: list[str] = []

    task = confidence = None
    probs = None
    feats = None
    if model:
        feats = model.features(text)
        cls = model.classify(text, feats)
        task, confidence, probs = cls["label"], cls["confidence"], cls["probs"]
    else:
        warnings.append(MODEL_MISSING)

    predicted_words = model.predict_words(text, feats) if model else None
    length, source = policy.length_class(text, predicted_words)

    advised = policy.advised_mode(task, text)
    confident = task is not None and confidence >= policy.MIN_CONFIDENCE
    recommended = advised if confident else None

    if mode == "auto":
        predicted = _range_prediction(site, length) or None
    else:
        predicted = policy.footprint_for(site, mode, length)
        if predicted is None:
            warnings.append(f"the dataset has no reference for {site} / {mode}: no footprint can be predicted")
    if_rec = policy.footprint_for(site, recommended, length) if recommended else None

    return {
        "task": task,
        "task_confidence": confidence,
        "task_probs": probs,
        "length_class": length,
        "length_source": source,
        "predicted_words": predicted_words,
        "recommended_mode": recommended,
        "predicted": predicted,
        "if_recommended": if_rec,
        "tips": tips.pre_send_tips(site=site, mode=mode, task=task, confidence=confidence or 0.0, length=length, advised=advised),
        "model_loaded": model is not None,
        "warnings": warnings,
    }
