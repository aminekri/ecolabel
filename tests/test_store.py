"""T13: SQLite event store, totals, potential savings and equivalents."""
from pathlib import Path

import pytest

from engine import config, store
from engine.store import EventStore


def fake_event(**kw):
    base = dict(source="extension", site="chatgpt", mode="no_thinking", task="factual_simple", ttft_s=1.0, total_s=5.0,
                thinking_s=None, output_chars=1200, output_tokens=300.0,
                energy_wh=1.0, co2_g=0.34, water_ml=5.0, grade="B", grade_min="B", grade_max="B")
    base.update(kw)
    return base


@pytest.fixture
def three_events(tmp_path):
    s = EventStore(tmp_path / "events.db")
    s.save_event(fake_event(energy_wh=8.0, co2_g=2.5, water_ml=37.0, total_s=40.0, grade="E", grade_min="E", grade_max="E",
                            mode="thinking", task="rewrite_translate", saving_mode="no_thinking", saving_pct=85.0,
                            saving_co2_g=2.0, saving_water_ml=30.0, saving_energy_wh=6.5))
    s.save_event(fake_event(energy_wh=1.0, co2_g=0.5, water_ml=5.0, total_s=5.0, grade="B"))
    s.save_event(fake_event(source="sdk", site="deepseek", energy_wh=3.0, co2_g=1.0, water_ml=20.0, total_s=15.0, grade="C"))
    return s


def test_tests_never_touch_the_real_database():
    assert config.DB_PATH != Path(config.__file__).resolve().parent / "ecolabel.db"
    assert store.get_store().path == config.DB_PATH


def test_empty_database(tmp_path):
    st = EventStore(tmp_path / "empty.db").stats()
    assert st["totals"] == {"events": 0, "energy_wh": 0, "co2_g": 0, "water_ml": 0, "seconds": 0}
    assert st["events"] == [] and st["per_event"] is None
    assert st["savings"]["pct_of_co2"] == 0
    assert st["by_grade"] == dict.fromkeys("ABCDE", 0)


def test_three_events_totals(three_events):
    st = three_events.stats()
    assert st["totals"]["events"] == 3
    assert st["totals"]["energy_wh"] == pytest.approx(12.0)
    assert st["totals"]["co2_g"] == pytest.approx(4.0)
    assert st["totals"]["water_ml"] == pytest.approx(62.0)
    assert st["totals"]["seconds"] == pytest.approx(60.0)
    assert st["by_grade"] == {"A": 0, "B": 1, "C": 1, "D": 0, "E": 1}
    assert st["per_event"]["co2_g"] == pytest.approx(4.0 / 3)


def test_savings_are_summed_and_labelled_potential(three_events):
    sv = three_events.stats()["savings"]
    assert sv["co2_g"] == pytest.approx(2.0)
    assert sv["water_ml"] == pytest.approx(30.0)
    assert sv["energy_wh"] == pytest.approx(6.5)
    assert sv["events_with_saving"] == 1
    assert sv["pct_of_co2"] == pytest.approx(50.0)  # 2.0 of 4.0 g
    assert "potential" in sv["kind"]


def test_last_events_newest_first_and_capped(tmp_path):
    s = EventStore(tmp_path / "many.db")
    for i in range(60):
        s.save_event(fake_event(total_s=float(i)))
    st = s.stats()
    assert st["totals"]["events"] == 60  # totals cover every event...
    assert len(st["events"]) == 50  # ...the list only the last 50
    assert [e["total_s"] for e in st["events"][:3]] == [59.0, 58.0, 57.0]
    assert len(s.stats(last=5)["events"]) == 5


def test_event_fields_roundtrip(three_events):
    first = three_events.stats()["events"][-1]  # oldest of the three
    assert first["mode"] == "thinking" and first["task"] == "rewrite_translate"
    assert first["saving_mode"] == "no_thinking" and first["saving_pct"] == 85.0
    assert first["ts"].endswith("+00:00")  # UTC timestamp added by the store
    sdk = three_events.stats()["events"][0]
    assert sdk["source"] == "sdk" and sdk["saving_mode"] is None and sdk["saving_co2_g"] == 0


def test_equivalents_use_the_datasets_factors(three_events):
    eq = three_events.stats()["equivalents"]
    assert eq is not None, "run scripts/build_equivalents.py"
    f = {k: v["per_base_unit"] for k, v in config.EQUIVALENTS["factors"].items()}
    # 4.0 g CO2 = 4e-6 tCO2e ; 12 Wh = 12e-6 MWh ; 62 mL = 62e-6 kL
    assert eq["total"]["atlantic_flights"] == pytest.approx(4e-6 * f["atlantic_flights"])
    assert eq["total"]["gasoline_cars"] == pytest.approx(4e-6 * f["gasoline_cars"])
    assert eq["total"]["household_energy"] == pytest.approx(12e-6 * f["household_energy"])
    assert eq["total"]["olympic_pools"] == pytest.approx(62e-6 * f["olympic_pools"])
    assert eq["total"]["people_drinking_water"] == pytest.approx(62e-6 * f["people_drinking_water"])
    assert eq["saving"]["atlantic_flights"] == pytest.approx(2e-6 * f["atlantic_flights"])
    assert eq["snapshot_date"] == config.EQUIVALENTS["snapshot_date"]


def test_equivalent_factors_match_the_dataset_columns():
    """The documented relations between the dataset's equivalence columns and its base columns."""
    f = {k: v["per_base_unit"] for k, v in config.EQUIVALENTS["factors"].items()}
    assert 1 / f["gasoline_cars"] == pytest.approx(4.6)
    assert 1 / f["olympic_pools"] == pytest.approx(2500)
    assert 1 / f["people_drinking_water"] == pytest.approx(1.2)
    assert 1 / f["atlantic_flights"] == pytest.approx(504)  # latest value (it was 60 until 2025-11-23)


def test_missing_required_fields_are_rejected(tmp_path):
    s = EventStore(tmp_path / "bad.db")
    with pytest.raises(ValueError):
        s.save_event({"site": "chatgpt", "grade": "B"})
    assert s.stats()["totals"]["events"] == 0


def test_default_store_module_functions(clean_store):
    assert isinstance(store.save_event(fake_event()), int)  # ids keep counting after clear(): AUTOINCREMENT
    assert store.stats()["totals"]["events"] == 1


def test_scale_up_multiplies_the_average_reply(three_events):
    st = three_events.stats()
    su = {row["replies"]: row for row in st["scale_up"]}
    assert set(su) == {1_000, 1_000_000, 1_000_000_000}
    # average reply = 4.0 g / 3 events; saving = 2.0 g / 3 events (the two replies without a saving count as zero)
    assert su[1_000]["total"]["co2_g"] == pytest.approx(4.0 / 3 * 1_000)
    assert su[1_000]["saving"]["co2_g"] == pytest.approx(2.0 / 3 * 1_000)
    assert su[1_000_000_000]["total"]["co2_g"] == pytest.approx(4.0 / 3 * 1e9)
    # same factors as the totals' equivalents: 1 reply scaled by 1 = the plain equivalents / events
    flights = st["equivalents"]["total"]["atlantic_flights"] / 3
    assert su[1_000]["total"]["equivalents"]["atlantic_flights"] == pytest.approx(flights * 1_000)
    assert su[1_000]["saving"]["co2_g"] <= su[1_000]["total"]["co2_g"]
    assert {"atlantic_flights", "olympic_pools", "household_energy"} <= set(su[1_000]["total"]["equivalents"])


def test_scale_up_is_none_without_events(tmp_path):
    assert EventStore(tmp_path / "empty.db").stats()["scale_up"] is None
