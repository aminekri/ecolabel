"""T21: the browser logic (extension/classifier.js, extension/engine_logic.js) gives the same answers as the Python engine.

* ``tests/parity/expected.json`` holds the Python answers for a fixed set of cases; it must be fresh, so retraining the model
  or rebuilding the tables without regenerating it fails here (run ``python tests/parity/make_fixtures.py``).
* ``node tests/parity/parity.js`` replays the same cases through the JavaScript and must report no difference.
"""
import importlib.util
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PARITY = ROOT / "tests" / "parity"
MODEL = ROOT / "extension" / "model.json"

pytestmark = pytest.mark.skipif(not MODEL.exists(), reason="run notebooks/03_train_prompt_models.ipynb first")


def load_make_fixtures():
    spec = importlib.util.spec_from_file_location("make_fixtures", PARITY / "make_fixtures.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_expected_json_is_fresh():
    built = json.loads(json.dumps(load_make_fixtures().build(), ensure_ascii=False))
    current = json.loads((PARITY / "expected.json").read_text(encoding="utf-8"))
    stale = [key for key in built if built[key] != current.get(key)]
    assert not stale, f"tests/parity/expected.json is stale for {stale}: run  python tests/parity/make_fixtures.py"


def test_the_fixtures_cover_what_the_task_asks_for():
    expected = json.loads((PARITY / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["predict"]) >= 20 and len(expected["footprint"]) >= 10  # T21: 20 parity prompts, 10 footprint cases
    assert len(expected["classifier"]) >= 20
    # both tips, both kinds of mode tip, and the length rules / 10 % rule / 0.70 gate tested at their boundaries
    ids = {t["id"] for case in expected["tips"] for t in case["result"]}
    kinds = {t["kind"] for case in expected["tips"] for t in case["result"]}
    assert ids == {"mode", "length"} and kinds == {"saving", "advice"}
    assert {c["confidence"] for c in expected["tips"]} >= {0.69, 0.70}
    assert len(expected["length_words"]) >= 6 and len(expected["length_tokens"]) >= 6 and len(expected["length"]) >= 20


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is not installed")
def test_javascript_gives_the_same_answers_as_python():
    run = subprocess.run(["node", str(PARITY / "parity.js")], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert run.returncode == 0, run.stdout + run.stderr
    assert "PARITY OK" in run.stdout and "FAIL" not in run.stdout
