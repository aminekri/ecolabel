"""T22: scripts/sync_extension_data.py copies and validates the extension's two data files."""
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("sync_extension_data", ROOT / "scripts" / "sync_extension_data.py")
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)

REAL_TABLES = ROOT / "data" / "derived" / "extension_tables.json"
REAL_MODEL = ROOT / "extension" / "model.json"
needs_model = pytest.mark.skipif(not REAL_MODEL.exists(), reason="run notebooks/03_train_prompt_models.ipynb first")


@pytest.fixture
def root(tmp_path):
    """A throw-away repo layout holding only the derived tables."""
    (tmp_path / "data" / "derived").mkdir(parents=True)
    (tmp_path / "data" / "derived" / sync.TABLES_NAME).write_bytes(REAL_TABLES.read_bytes())
    return tmp_path


def run(root, **kw):
    lines = []
    code = sync.run(root, out=lines.append, **kw)
    return code, "\n".join(lines)


def test_copies_the_tables_adds_the_per_second_range_and_warns_when_there_is_no_model(root):
    code, out = run(root)
    assert code == 0
    copy = json.loads((root / "extension" / sync.TABLES_NAME).read_text(encoding="utf-8"))
    derived = json.loads(REAL_TABLES.read_text(encoding="utf-8"))
    assert {k: v for k, v in copy.items() if k != "per_second_range"} == derived  # nothing else is touched
    assert set(copy["per_second_range"]) == set(derived["per_second"])
    for site, rng in copy["per_second_range"].items():
        lo, hi = rng["co2_g"]
        assert lo < derived["per_second"][site]["co2_g"] < hi  # the combined value lies between U_min and U_max
        assert rng["water_ml"][0] < derived["per_second"][site]["water_ml"] < rng["water_ml"][1]
    assert "updated extension" in out and "model.json" in out and "not trained yet" in out


def test_the_per_second_range_comes_from_the_engine_formula():
    from engine.footprint import footprint

    fp = footprint(1.0, "Azure", "Large")
    got = sync.per_second_range()["chatgpt"]
    assert got["co2_g"] == [round(x, 5) for x in fp["co2_range"]] and got["water_ml"] == [round(x, 5) for x in fp["water_range"]]


def test_second_run_is_a_no_op(root):
    run(root)
    target = root / "extension" / sync.TABLES_NAME
    before = target.stat().st_mtime_ns
    code, out = run(root)
    assert code == 0 and "up to date" in out and target.stat().st_mtime_ns == before


def test_a_rebuilt_table_replaces_the_stale_copy(root):
    run(root)
    src = root / "data" / "derived" / sync.TABLES_NAME
    data = json.loads(src.read_text(encoding="utf-8"))
    data["thresholds"] = {"rebuilt": True}
    src.write_text(json.dumps(data), encoding="utf-8")
    assert run(root)[0] == 0
    assert json.loads((root / "extension" / sync.TABLES_NAME).read_text(encoding="utf-8"))["thresholds"] == {"rebuilt": True}


def test_check_mode_reports_a_stale_copy_and_changes_nothing(root):
    run(root)
    target = root / "extension" / sync.TABLES_NAME
    target.write_text("{}", encoding="utf-8")
    code, out = run(root, check=True)
    assert code == 1 and "STALE" in out and target.read_text(encoding="utf-8") == "{}"
    assert run(root)[0] == 0 and run(root, check=True)[0] == 0  # fixed by a normal run


def test_check_mode_does_not_create_the_copy(root):
    code, out = run(root, check=True)
    assert code == 1 and "STALE" in out and not (root / "extension" / sync.TABLES_NAME).exists()


def test_missing_source_is_an_error(tmp_path):
    code, out = run(tmp_path)
    assert code == 1 and "notebooks/02_build_tables.ipynb" in out


def test_a_broken_source_never_overwrites_a_good_copy(root):
    run(root)
    good = (root / "extension" / sync.TABLES_NAME).read_bytes()
    (root / "data" / "derived" / sync.TABLES_NAME).write_text(json.dumps({"per_second": {}}), encoding="utf-8")
    code, out = run(root)
    assert code == 1 and "missing keys" in out
    assert (root / "extension" / sync.TABLES_NAME).read_bytes() == good


@needs_model
def test_a_valid_model_is_accepted(root):
    (root / "extension").mkdir()
    (root / "extension" / sync.MODEL_NAME).write_bytes(REAL_MODEL.read_bytes())
    code, out = run(root)
    assert code == 0 and "classes" in out and "length model yes" in out


@needs_model
@pytest.mark.parametrize("damage,message", [
    (lambda m: m["coef"].pop(), "coef / intercept"),
    (lambda m: m["idf"].pop(), "vocabulary has"),
    (lambda m: m.update(classes=m["classes"][:-1] + ["poetry"]), "are not the engine's task labels"),
    (lambda m: m["length"]["coef"].pop(), "length.coef"),
    (lambda m: m.pop("intercept"), "missing keys"),
])
def test_a_malformed_model_is_rejected(root, damage, message):
    model = json.loads(REAL_MODEL.read_text(encoding="utf-8"))
    damage(model)
    (root / "extension").mkdir()
    (root / "extension" / sync.MODEL_NAME).write_text(json.dumps(model), encoding="utf-8")
    code, out = run(root)
    assert code == 1 and message in out


def test_an_oversize_model_is_rejected(root):
    (root / "extension").mkdir()
    (root / "extension" / sync.MODEL_NAME).write_bytes(b" " * sync.MAX_MODEL_BYTES)
    code, out = run(root)
    assert code == 1 and "limit is 3 MB" in out


@needs_model
def test_model_flag_installs_a_validated_model(root, tmp_path_factory):
    elsewhere = tmp_path_factory.mktemp("trained") / "my_model.json"
    elsewhere.write_bytes(REAL_MODEL.read_bytes())
    assert run(root, model=elsewhere, check=True)[0] == 1  # --check never installs (and the tables are not synced yet)
    assert not (root / "extension" / sync.MODEL_NAME).exists()
    code, out = run(root, model=elsewhere)
    assert code == 0 and (root / "extension" / sync.MODEL_NAME).read_bytes() == REAL_MODEL.read_bytes()


def test_model_flag_rejects_a_bad_or_missing_file(root, tmp_path_factory):
    bad = tmp_path_factory.mktemp("bad") / "m.json"
    bad.write_text(json.dumps({"classes": []}), encoding="utf-8")
    assert run(root, model=bad)[0] == 1 and not (root / "extension" / sync.MODEL_NAME).exists()
    assert run(root, model=bad.parent / "nope.json")[0] == 1


def test_the_repo_copy_is_in_sync_with_the_derived_table():
    """Re-running notebook 02 without running the sync script would leave the extension with old numbers."""
    code, out = run(ROOT, check=True)
    assert code == 0, out
