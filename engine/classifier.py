"""Python runner of ``extension/model.json``: task classifier + answer-length regressor (CLAUDE.md 4.4, 4.5).

The JSON is exported from scikit-learn by notebook 03 (``export_model`` below) and run here and in
``extension/classifier.js`` with the same arithmetic, so both give the same labels:

    TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), lowercase=True, sublinear_tf=True, max_features=20000)
    + LogisticRegression(max_iter=2000, class_weight="balanced")            -> task label + probabilities
    + Ridge on the same TF-IDF vector, target log(words in the response)    -> answer length  (trained on WildChat)

model.json = {ngram_range, vocabulary, idf, classes, coef, intercept, length: {coef, intercept}}
``length`` is optional: without it the engine falls back to rules and a default length class.

Privacy: the text is processed in memory only.  Nothing here stores or logs it.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

from . import config

_WHITESPACE_RUN = re.compile(r"\s\s+")  # same as scikit-learn's _white_spaces
MAX_LOG_WORDS = 20.0  # numerical guard for exp(); far beyond any real answer


def char_wb_ngrams(text: str, min_n: int, max_n: int) -> list[str]:
    """scikit-learn's ``analyzer="char_wb"`` (with lowercase=True): n-grams inside each word padded with spaces."""
    out: list[str] = []
    for raw in _WHITESPACE_RUN.sub(" ", text.lower()).split():
        w = " " + raw + " "
        w_len = len(w)
        for n in range(min_n, max_n + 1):
            offset = 0
            out.append(w[offset:offset + n])
            while offset + n < w_len:
                offset += 1
                out.append(w[offset:offset + n])
            if offset == 0:  # a word shorter than n is counted once
                break
    return out


class TextModel:
    """The exported TF-IDF + logistic regression (+ optional length ridge)."""

    def __init__(self, data: dict):
        self.ngram_range = tuple(data["ngram_range"])
        self.vocabulary: dict[str, int] = data["vocabulary"]
        self.idf: list[float] = data["idf"]
        self.classes: list[str] = data["classes"]
        self.coef: list[list[float]] = data["coef"]
        self.intercept: list[float] = data["intercept"]
        length = data.get("length")
        self.length_coef: list[float] | None = length["coef"] if length else None
        self.length_intercept: float = length["intercept"] if length else 0.0

    def features(self, text: str) -> list[tuple[int, float]]:
        """L2-normalised sublinear TF-IDF of ``text``: [(feature index, value)]."""
        counts: dict[int, int] = {}
        for gram in char_wb_ngrams(text, *self.ngram_range):
            idx = self.vocabulary.get(gram)
            if idx is not None:
                counts[idx] = counts.get(idx, 0) + 1
        feats = [(idx, (1 + math.log(c)) * self.idf[idx]) for idx, c in counts.items()]
        norm = math.sqrt(sum(v * v for _, v in feats)) or 1.0
        return [(idx, v / norm) for idx, v in feats]

    def classify(self, text: str, feats: list[tuple[int, float]] | None = None) -> dict:
        feats = self.features(text) if feats is None else feats
        scores = [b + sum(row[idx] * v for idx, v in feats) for row, b in zip(self.coef, self.intercept)]
        top = max(scores)
        exps = [math.exp(s - top) for s in scores]
        total = sum(exps)
        probs = [e / total for e in exps]
        best = probs.index(max(probs))
        return {"label": self.classes[best], "confidence": probs[best], "probs": dict(zip(self.classes, probs))}

    def predict_words(self, text: str, feats: list[tuple[int, float]] | None = None) -> float | None:
        """Predicted number of words in the answer (exp of the ridge output), or None without a length model."""
        if self.length_coef is None:
            return None
        feats = self.features(text) if feats is None else feats
        log_words = self.length_intercept + sum(self.length_coef[idx] * v for idx, v in feats)
        return math.exp(min(max(log_words, 0.0), MAX_LOG_WORDS))


def _round(values, digits):
    if digits is None:
        return values
    if isinstance(values, (list, tuple)):
        return [_round(v, digits) for v in values]
    return float(f"{values:.{digits}g}")


def export_model(vectorizer, clf, ridge=None, round_digits: int | None = 6) -> dict:
    """Notebook 03: fitted scikit-learn objects -> the model.json dict.  Keeps the format in one place.

    ``round_digits`` (significant digits) keeps model.json small; use None for an exact export.
    """
    data = {
        "ngram_range": list(vectorizer.ngram_range),
        "vocabulary": {k: int(v) for k, v in vectorizer.vocabulary_.items()},
        "idf": _round(vectorizer.idf_.tolist(), round_digits),
        "classes": [str(c) for c in clf.classes_],
        "coef": _round(clf.coef_.tolist(), round_digits),
        "intercept": _round(clf.intercept_.tolist(), round_digits),
    }
    if ridge is not None:
        data["length"] = {"coef": _round(ridge.coef_.ravel().tolist(), round_digits),
                          "intercept": _round(float(ridge.intercept_), round_digits),
                          "target": "log(words in the response); words = 0.75 x estimated tokens"}
    return data


_cache: tuple[Path, float, TextModel] | None = None


def get_model(path: Path | None = None) -> TextModel | None:
    """The model at ``config.MODEL_PATH`` (reloaded when the file changes), or None if it was not trained yet (T20)."""
    global _cache
    path = Path(path or config.MODEL_PATH)
    try:
        mtime = path.stat().st_mtime
    except FileNotFoundError:
        return None
    if _cache is None or _cache[0] != path or _cache[1] != mtime:
        with open(path, encoding="utf-8") as f:
            _cache = (path, mtime, TextModel(json.load(f)))
    return _cache[2]
