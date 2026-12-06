"""Test setup: point the engine at a throw-away SQLite file BEFORE ``engine`` is imported,
so the tests can never touch the real ``engine/ecolabel.db``."""
import atexit
import os
import shutil
import tempfile
from pathlib import Path

_TMP = tempfile.mkdtemp(prefix="ecolabel-tests-")
os.environ["ECOLABEL_DB"] = str(Path(_TMP) / "test.db")
atexit.register(shutil.rmtree, _TMP, ignore_errors=True)

import pytest  # noqa: E402


@pytest.fixture
def clean_store():
    """The default event store (engine.store.get_store()), emptied before and after the test."""
    from engine import store

    store.get_store().clear()
    yield store.get_store()
    store.get_store().clear()
