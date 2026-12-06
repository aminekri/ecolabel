"""T15: the Python runner of model.json matches scikit-learn (so the JS runner can be checked against it, T21)."""
import json
import math

import numpy as np
import pytest
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression, Ridge

from engine import classifier, config
from engine.classifier import TextModel, char_wb_ngrams, export_model, get_model

TOY = {  # (task, prompt, words in a typical reply): tiny, only to exercise the code path
    "math": [("Solve the equation 3x + 5 = 20 for x", 60), ("What is the integral of x squared from 0 to 3?", 80),
             ("Prove that the square root of 2 is irrational", 150), ("Compute 15% of 240 and show the calculation", 50),
             ("Find the derivative of sin(x) * e^x", 70), ("If a train travels 60 km in 45 minutes what is its speed", 55)],
    "code": [("Write a python function that reverses a linked list", 120), ("Why does my javascript loop throw a TypeError", 140),
             ("Fix this bug in my C++ pointer code", 130), ("Implement binary search in Java with unit tests", 200),
             ("Convert this SQL query into a pandas dataframe expression", 90), ("Debug the stack trace from my python script", 110)],
    "rewrite_translate": [("Translate this paragraph into French", 40), ("Rewrite this sentence to sound more polite", 25),
                          ("Translate the following text to Spanish please", 45), ("Paraphrase this email for my manager", 60),
                          ("Correct the grammar of the following text", 35), ("Translate into German: good morning my friend", 10)],
    "summarize_extract": [("Summarize this article in a few sentences", 70), ("Extract all the dates mentioned in the text below", 30),
                          ("Give me a short summary of the following report", 80), ("List the key points of this meeting transcript", 90),
                          ("Extract the names of people from this paragraph", 25), ("Summarize the main idea of this chapter", 60)],
    "writing_brainstorm": [("Write a short poem about the sea", 120), ("Brainstorm ten names for my coffee shop", 80),
                           ("Write a story about a dragon who learns to cook", 400), ("Give me ideas for a birthday party", 150),
                           ("Draft a cover letter for a marketing job", 250), ("Write a catchy slogan for a bakery", 20)],
    "factual_simple": [("What is the capital of Australia?", 12), ("Who wrote the novel Don Quixote?", 15),
                   ("When did the Berlin wall fall?", 14), ("How many moons does Jupiter have?", 20),
                   ("What is the boiling point of water at sea level?", 18), ("Who painted the Mona Lisa?", 10)],
}
NEW_PROMPTS = [
    "Translate this to Italian: where is the train station?", "Solve 2x + 7 = 19", "Summarize the following paragraph for me",
    "Write a python script to sort a list", "What is the tallest mountain in the world?", "Brainstorm slogans for a gym",
    "  Multiple   spaces\tand\nnewlines in this   prompt  ", "Café naïve résumé — Привет 日本語 テスト", "§§ ¶¶", "ok",
]


@pytest.fixture(scope="module")
def fitted():
    texts = [t for rows in TOY.values() for t, _ in rows]
    labels = [task for task, rows in TOY.items() for _ in rows]
    words = [w for rows in TOY.values() for _, w in rows]
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), lowercase=True, sublinear_tf=True, max_features=20000)
    X = vec.fit_transform(texts)
    clf = LogisticRegression(max_iter=2000, class_weight="balanced").fit(X, labels)
    ridge = Ridge().fit(X, np.log(words))
    return vec, clf, ridge


@pytest.mark.parametrize("text", NEW_PROMPTS + ["", "a", "ab", "abc", "Hello, World! It's 3.14 o'clock.", "x" * 40])
def test_char_wb_ngrams_match_scikit_learn(text):
    expected = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), lowercase=True).build_analyzer()(text)
    assert char_wb_ngrams(text, 3, 5) == expected


@pytest.mark.parametrize("text", NEW_PROMPTS)
def test_probabilities_match_scikit_learn(fitted, text):
    vec, clf, _ = fitted
    model = TextModel(export_model(vec, clf, round_digits=None))
    ref = clf.predict_proba(vec.transform([text]))[0]
    got = model.classify(text)
    assert [got["probs"][c] for c in clf.classes_] == pytest.approx(list(ref), abs=1e-9)
    assert got["label"] == clf.classes_[int(np.argmax(ref))]
    assert got["confidence"] == pytest.approx(ref.max(), abs=1e-9)


def test_rounded_export_stays_within_1e_4(fitted):
    vec, clf, ridge = fitted
    model = TextModel(export_model(vec, clf, ridge))  # default: 6 significant digits, like model.json
    for text in NEW_PROMPTS:
        ref = clf.predict_proba(vec.transform([text]))[0]
        assert [model.classify(text)["probs"][c] for c in clf.classes_] == pytest.approx(list(ref), abs=1e-4)


@pytest.mark.parametrize("text", NEW_PROMPTS)
def test_length_model_matches_ridge(fitted, text):
    vec, clf, ridge = fitted
    model = TextModel(export_model(vec, clf, ridge, round_digits=None))
    ref = math.exp(min(max(float(ridge.predict(vec.transform([text]))[0]), 0.0), classifier.MAX_LOG_WORDS))
    assert model.predict_words(text) == pytest.approx(ref, rel=1e-9)


def test_no_length_model_gives_none(fitted):
    vec, clf, _ = fitted
    model = TextModel(export_model(vec, clf))
    assert model.predict_words("Translate this") is None


def test_model_json_roundtrip_and_format(fitted):
    vec, clf, ridge = fitted
    data = json.loads(json.dumps(export_model(vec, clf, ridge)))
    assert set(data) == {"ngram_range", "vocabulary", "idf", "classes", "coef", "intercept", "length"}
    assert data["ngram_range"] == [3, 5] and sorted(data["classes"]) == sorted(TOY)
    assert len(data["coef"]) == 6 and len(data["coef"][0]) == len(data["idf"]) == len(data["vocabulary"])
    assert len(data["length"]["coef"]) == len(data["idf"])
    a, b = TextModel(data), TextModel(export_model(vec, clf, ridge))
    assert a.classify("Translate this to French")["probs"] == b.classify("Translate this to French")["probs"]


def test_get_model_missing_then_loaded_then_reloaded(fitted, tmp_path, monkeypatch):
    vec, clf, ridge = fitted
    path = tmp_path / "model.json"
    monkeypatch.setattr(config, "MODEL_PATH", path)
    assert get_model() is None  # not trained yet (T20): the engine degrades instead of failing
    path.write_text(json.dumps(export_model(vec, clf)), encoding="utf-8")
    first = get_model()
    assert first is not None and first.length_coef is None
    assert get_model() is first  # cached while the file does not change
    path.write_text(json.dumps(export_model(vec, clf, ridge)), encoding="utf-8")
    import os
    os.utime(path, (path.stat().st_atime, path.stat().st_mtime + 5))
    assert get_model().length_coef is not None  # reloaded after the notebook re-exports it


def test_endpoint_end_to_end_with_a_model_file(fitted, tmp_path, monkeypatch):
    """model.json on disk -> get_model() -> /api/predict (no stub): task, length model, advice, chips."""
    from fastapi.testclient import TestClient

    from engine.api import app

    vec, clf, ridge = fitted
    path = tmp_path / "model.json"
    path.write_text(json.dumps(export_model(vec, clf, ridge)), encoding="utf-8")
    monkeypatch.setattr(config, "MODEL_PATH", path)
    body = {"text": "Translate this paragraph into French: Bonjour tout le monde", "site": "chatgpt", "mode": "thinking"}
    r = TestClient(app).post("/api/predict", json=body).json()
    assert r["model_loaded"] is True and r["warnings"] == []
    assert r["task"] == "rewrite_translate" and r["length_class"] == "Short"
    assert r["predicted_words"] is not None and abs(sum(r["task_probs"].values()) - 1) < 1e-9
    want_grade = config.TABLES["site_reference"]["sites"]["chatgpt|thinking"]["by_length"]["Short"]["grade"]
    assert r["predicted"]["grade"] == want_grade
