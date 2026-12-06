"""T19L: data/external/wildchat_labels.csv and scripts/check_labels.py."""
import csv
import hashlib
import importlib.util
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


gw, cl = load("get_wildchat"), load("check_labels")
SAMPLE = ROOT / "data" / "external" / "wildchat_sample.parquet"
needs_sample = pytest.mark.skipif(not SAMPLE.exists(), reason="run scripts/get_wildchat.py first")


@pytest.fixture(scope="module")
def labels():
    with cl.LABELS.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_label_file_format(labels):
    assert list(labels[0]) == ["conversation_hash", "language", "label", "labeler", "cluster_id", "cluster_size"]  # no prompt text
    assert len(labels) == 1800 and len({r["conversation_hash"] for r in labels}) == 1800  # T19 (b): 1,800 rows
    assert {r["label"] for r in labels} <= set(cl.CLASSES) and {r["label"] for r in labels} == set(cl.CLASSES)
    assert {r["labeler"] for r in labels} == {"claude"} and {r["language"] for r in labels} == {"English", "French"}


def test_label_counts_are_the_reported_ones(labels):
    assert Counter(r["label"] for r in labels) == {
        "writing_brainstorm": 1011, "factual_simple": 222, "code": 217, "other": 106, "rewrite_translate": 99,
        "factual_hard": 67, "math": 39, "summarize_extract": 39}


@needs_sample
def test_labels_belong_to_the_to_label_rows_and_the_clusters_are_reproducible(labels):
    import pandas as pd

    df = pd.read_parquet(SAMPLE)
    marked = df[df.to_label]
    assert set(marked.conversation_hash) == {r["conversation_hash"] for r in labels}
    by_hash = dict(zip(df.conversation_hash, df.prompt))
    size = Counter(hashlib.md5(gw.cluster_key(t).encode("utf-8")).hexdigest()[:10] for t in df.prompt)
    for r in labels:
        cid = hashlib.md5(gw.cluster_key(by_hash[r["conversation_hash"]]).encode("utf-8")).hexdigest()[:10]
        assert r["cluster_id"] == cid and int(r["cluster_size"]) == size[cid]


@needs_sample
def test_midjourney_template_rows_are_writing(labels):
    import pandas as pd

    df = pd.read_parquet(SAMPLE)
    template = set(df[df.prompt.str.startswith("As a prompt generator for a generative AI called")].conversation_hash)
    got = {r["label"] for r in labels if r["conversation_hash"] in template}
    assert got == {"writing_brainstorm"} and sum(r["conversation_hash"] in template for r in labels) == 302


def test_cluster_key_groups_near_duplicates():
    a = gw.cluster_key("As a prompt generator for a generative AI called Midjourney, you will create image prompts ... A")
    b = gw.cluster_key("AS A PROMPT GENERATOR   for a generative AI called 'Midjourney', ... B")
    assert a == b and len(a) == 35
    assert gw.cluster_key("Solve 3x+5=20") != gw.cluster_key("Translate to French: hi")


def test_label_normalisation():
    assert cl.normalise_label("M") == "math" and cl.normalise_label(" w ") == "writing_brainstorm"
    assert cl.normalise_label("Factual-Hard") == "factual_hard" and cl.normalise_label("factual simple") == "factual_simple"
    assert cl.normalise_label("") is None and cl.normalise_label("poetry") == "?poetry"
    assert set(cl.QUOTA) == set(cl.CLASSES) and sum(cl.QUOTA.values()) == 100


def write_sheet(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["id", "conversation_hash", "language", "prompt", "your_label"])
        w.writeheader()
        w.writerows(rows)


def test_check_reports_agreement_and_exit_code(tmp_path, labels, capsys):
    truth = labels[:20]
    sheet = [{"id": i, "conversation_hash": r["conversation_hash"], "language": r["language"], "prompt": "x", "your_label": r["label"]}
             for i, r in enumerate(truth)]
    f = tmp_path / "ok.csv"
    write_sheet(f, sheet)
    assert cl.check([f]) == 0 and "20/20 = 100.0%" in capsys.readouterr().out
    for i in range(3):  # 17/20 = 85 %
        sheet[i]["your_label"] = "other" if truth[i]["label"] != "other" else "math"
    write_sheet(f, sheet)
    assert cl.check([f]) == 1 and "BELOW TARGET" in capsys.readouterr().out


def test_check_accepts_exactly_the_target(tmp_path, labels):
    truth = labels[:20]
    sheet = [{"id": i, "conversation_hash": r["conversation_hash"], "language": r["language"], "prompt": "x", "your_label": r["label"]}
             for i, r in enumerate(truth)]
    sheet[0]["your_label"] = "other" if truth[0]["label"] != "other" else "math"
    sheet[1]["your_label"] = "other" if truth[1]["label"] != "other" else "math"
    f = tmp_path / "edge.csv"
    write_sheet(f, sheet)
    assert cl.check([f], min_agreement=0.90) == 0  # 18/20 = 90.0 %: at the target
    assert cl.check([f], min_agreement=0.91) == 1


def test_check_rejects_bad_input(tmp_path, labels, capsys):
    f = tmp_path / "bad.csv"
    write_sheet(f, [{"id": 1, "conversation_hash": labels[0]["conversation_hash"], "language": "English", "prompt": "x", "your_label": "poetry"}])
    assert cl.check([f]) == 1 and "unknown labels" in capsys.readouterr().out
    write_sheet(f, [{"id": 1, "conversation_hash": "nope", "language": "English", "prompt": "x", "your_label": "math"}])
    assert cl.check([f]) == 1 and "unknown conversation_hash" in capsys.readouterr().out
    write_sheet(f, [{"id": 1, "conversation_hash": labels[0]["conversation_hash"], "language": "English", "prompt": "x", "your_label": ""}])
    assert cl.check([f]) == 1 and "no filled rows" in capsys.readouterr().out


@needs_sample
def test_make_writes_a_blind_stratified_sheet(tmp_path, labels):
    out = tmp_path / "sheet.csv"
    assert cl.make(out) == 0
    with out.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    by_hash = {r["conversation_hash"]: r for r in labels}
    assert len(rows) == 100 and all(r["your_label"] == "" for r in rows)
    assert list(rows[0]) == ["id", "conversation_hash", "language", "prompt", "your_label"]  # Claude's label is not in the sheet
    assert Counter(by_hash[r["conversation_hash"]]["label"] for r in rows) == cl.QUOTA
    assert len({by_hash[r["conversation_hash"]]["cluster_id"] for r in rows}) == 100  # one prompt per near-duplicate cluster
