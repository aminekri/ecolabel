"""T19: scripts/get_wildchat.py and the sample it produces (data/external/wildchat_sample.parquet)."""
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("get_wildchat", ROOT / "scripts" / "get_wildchat.py")
gw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gw)

SAMPLE = ROOT / "data" / "external" / "wildchat_sample.parquet"
INFO = ROOT / "data" / "external" / "wildchat_sample_info.json"
needs_sample = pytest.mark.skipif(not SAMPLE.exists(), reason="run scripts/get_wildchat.py first")


def test_first_turn_needs_a_user_message_answered_by_the_assistant():
    ok = [{"role": "user", "content": "Hi"}, {"role": "assistant", "content": "Hello"}]
    assert gw.first_turn(ok) == ("Hi", "Hello")
    assert gw.first_turn(ok + [{"role": "user", "content": "more"}]) == ("Hi", "Hello")  # later turns are ignored
    assert gw.first_turn(ok[:1]) is None and gw.first_turn([]) is None and gw.first_turn(None) is None
    assert gw.first_turn(list(reversed(ok))) is None
    assert gw.first_turn([{"role": "user", "content": None}, {"role": "assistant", "content": None}]) == ("", "")


def test_normalise_ignores_case_and_whitespace():
    assert gw.normalise("  Hello\n  WORLD ") == gw.normalise("hello world")


def test_only_the_columns_that_are_needed_are_read():
    leaves = " ".join(gw.COLUMNS)
    for private in ("hashed_ip", "country", "state", "header"):
        assert private not in leaves  # never read, so never stored
    assert gw.shard_path(3) == "datasets/allenai/WildChat-1M/data/train-00003-of-00014.parquet"


@needs_sample
def test_sample_has_the_documented_columns_and_no_private_ones():
    import pandas as pd

    df = pd.read_parquet(SAMPLE)
    assert list(df.columns) == ["conversation_hash", "shard", "row_group", "model", "language", "timestamp", "prompt", "prompt_words",
                                "prompt_chars", "answer_chars", "answer_words", "answer_tokens_est", "to_label"]


@needs_sample
def test_sample_follows_the_t19_rules():
    import pandas as pd

    df = pd.read_parquet(SAMPLE)
    assert len(df) == 20_000 and int(df.to_label.sum()) == 1_800  # T19 (a) and (b)
    assert set(df.language) == {"English", "French"}
    assert df.prompt_words.between(1, 6000).all()  # prompts over 6,000 words are dropped
    assert (df.answer_chars > 0).all() and (df.prompt.str.strip() != "").all()
    assert not df.conversation_hash.duplicated().any()
    assert not df.prompt.map(gw.normalise).duplicated().any()  # one row per distinct prompt
    assert (df.prompt_words == df.prompt.str.split().str.len()).all()
    assert (df.answer_tokens_est - df.answer_chars / gw.CHARS_PER_TOKEN).abs().max() < 0.06  # rounded to 0.1
    assert df.shard.nunique() == 14  # the whole period is covered


@needs_sample
def test_info_file_matches_the_sample():
    import pandas as pd

    df = pd.read_parquet(SAMPLE)
    info = json.loads(INFO.read_text(encoding="utf-8"))
    assert info["licence"] == "ODC-BY 1.0" and info["rows"] == len(df) and info["to_label"] == int(df.to_label.sum())
    assert info["by_language"] == df.language.value_counts().to_dict()
    assert info["counts"]["rows_read"] >= info["counts"]["kept_before_sampling"] >= info["rows"]


def test_parquet_files_are_git_ignored_but_the_info_file_is_not():
    ignore = (ROOT / ".gitignore").read_text(encoding="utf-8", errors="replace")
    assert "data/external/*.parquet" in ignore and "wildchat_sample_info" not in ignore
