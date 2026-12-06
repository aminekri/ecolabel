"""T40: engine/static/dashboard.html (one HTML file, Chart.js from cdn.jsdelivr.net, polls /api/stats).

The page itself was checked in the browser pane (empty state, six events, the 1,000 / 1 million / 1 billion buttons, a new
reply visible within 1 s, engine stopped, Chart.js blocked).  These tests keep the rules of CLAUDE.md that can be checked
without a browser.
"""
import re
import shutil
import subprocess

import pytest

from engine import config

HTML = (config.STATIC_DIR / "dashboard.html").read_text(encoding="utf-8")


def test_nutri_score_colours_are_the_specified_ones():
    for colour in ("#038141", "#85BB2F", "#FECB02", "#EE8100", "#E63E11"):  # TASKS.md T40: A..E
        assert colour.lower() in HTML.lower()


def test_one_file_with_chartjs_from_jsdelivr_and_nothing_else_external():
    """CLAUDE.md rule 5: one HTML file + Chart.js from cdn.jsdelivr.net; no other host (no fonts, no analytics)."""
    hosts = set(re.findall(r'(?:src|href)\s*=\s*"https?://([^/"]+)', HTML))
    assert hosts == {"cdn.jsdelivr.net"}
    assert "chart.js@4" in HTML and "<canvas" in HTML
    assert len(re.findall(r"new Chart\(", HTML)) == 1  # T40: one Chart.js chart


def test_polls_the_stats_endpoint_within_two_seconds():
    assert 'fetch("/api/stats"' in HTML
    poll = int(re.search(r"POLL_MS\s*=\s*(\d+)", HTML).group(1))
    assert poll <= 1000  # a new reply must show "within 2 s": worst case = one poll + the request


def test_table_cards_and_scale_up_are_there():
    for needle in ("Replies by grade", "Latest replies", "If many replies looked like these", "Potential saving",
                   "scale_up", "by_grade", "saving_pct", "1000000000"):
        assert needle in HTML
    assert "placeholder" not in HTML.lower()


def test_never_reads_or_sends_prompt_text():
    assert "/api/predict" not in HTML and "prompt-textarea" not in HTML and "localStorage" not in HTML


def test_engine_values_are_escaped_before_going_into_the_table():
    """Task / site / source strings come from the engine: every one of them goes through esc()."""
    rows_fn = HTML[HTML.index("function renderRows"):HTML.index("function renderChart")]
    for field in ("e.site", "e.task", "e.source", "e.grade", "e.mode"):
        for use in re.findall(r"\$\{([^}]*" + re.escape(field) + r"[^}]*)\}", rows_fn):
            assert "esc(" in use, use


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_inline_script_is_valid_javascript(tmp_path):
    script = re.search(r"<script>\n(.*?)</script>", HTML, re.S).group(1)
    f = tmp_path / "dashboard.js"
    f.write_text(script, encoding="utf-8")
    done = subprocess.run(["node", "--check", str(f)], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr


def test_dashboard_is_served_by_the_engine():
    from fastapi.testclient import TestClient

    from engine.api import app

    r = TestClient(app).get("/dashboard")
    assert r.status_code == 200 and "Latest replies" in r.text and r.headers["content-type"].startswith("text/html")
