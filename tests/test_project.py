import json
import os
import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
from generate_dataset import generate  # noqa: E402
from helpers import load, queries, run  # noqa: E402
from pension_age import rule, time_left  # noqa: E402
from sizing import build, frames, metrics  # noqa: E402

TODAY = date(2026, 12, 26)
needs_db = pytest.mark.skipif(not os.environ.get("DATABASE_URL") and not (ROOT / ".env").exists(),
                              reason="needs DATABASE_URL (Neon)")


def test_data_reproduces(tmp_path):
    generate(out=tmp_path)
    generate()
    for f in ("sipp_customers.csv", "calls.csv"):
        assert (tmp_path / f).read_text() == (ROOT / "data" / f).read_text()


# The date rule is what the screen tells a customer about their money, so its edges are pinned down.
@pytest.mark.parametrize("dob, protected, segment, start, closes", [
    (date(1960, 1, 1), False, "now", date(2015, 1, 1), None),
    (date(1971, 4, 6), False, "now", date(2026, 4, 6), None),             # 57 on the change day: no gap
    (date(1971, 4, 7), False, "window", date(2026, 4, 7), date(2028, 4, 5)),
    (date(1973, 4, 5), False, "window", date(2028, 4, 5), date(2028, 4, 5)),  # a one-day window
    (date(1973, 4, 6), False, "rises_57", date(2030, 4, 6), None),
    (date(1980, 2, 29), True, "protected", date(2035, 3, 1), None),       # 29 Feb birthday falls on 1 March
])
def test_access_rule(dob, protected, segment, start, closes):
    assert rule(dob, protected, TODAY) == (segment, start, closes)


def test_window_closes_after_the_change():
    assert rule(date(1972, 7, 16), False, date(2028, 4, 6)) == ("rises_57", date(2029, 7, 16), None)


def test_time_left():
    assert time_left(date(2030, 4, 6), TODAY) == (3, 3)
    assert time_left(date(2020, 1, 1), TODAY) == (0, 0)


def test_app_json_is_current():
    """app/sipp.json (what the prototype shows) must match a fresh run of sizing.py."""
    generate()
    shipped = json.loads((ROOT / "app" / "sipp.json").read_text())
    assert shipped == json.loads(json.dumps(build(), default=float))


def test_team_view_counts_match_metrics():
    """The prototype recomputes from the day counts in agg; at 7 days they must give the headline."""
    out = json.loads((ROOT / "app" / "sipp.json").read_text())
    for arm in ("today", "plain_words"):
        n = sum(out["agg"][s][arm]["viewers"] for s in out["agg"])
        calls = sum(d[0] for s in out["agg"] for d in out["agg"][s][arm]["days"][:7])
        assert 1000 * calls / n == pytest.approx(out["summary"][arm]["per_1000"])


# Three scenarios that differ from the main data (PLAN.md).
def scenario(tmp_path, **kw):
    generate(out=tmp_path, **kw)
    return metrics(*frames(tmp_path))


def test_scenario_everyone_past_the_date(tmp_path):
    main = metrics(*frames(ROOT / "data"))
    s = scenario(tmp_path, born=(date(1956, 1, 1), date(1965, 12, 31)), mode=None)
    assert s["fewer_per_1000"] < main["fewer_per_1000"] / 2


def test_scenario_screen_has_no_effect(tmp_path):
    s = scenario(tmp_path, effect=0)
    assert s["ci95_per_1000"][0] < 0 < s["ci95_per_1000"][1] and not s["ship"]


def test_scenario_everyone_waits_for_57(tmp_path):
    main = metrics(*frames(ROOT / "data"))
    s = scenario(tmp_path, born=(date(1974, 1, 1), date(1985, 12, 31)), mode=None)
    assert s["fewer_per_1000"] > main["fewer_per_1000"] and s["ship"]


@needs_db
def test_every_query_runs_on_neon():
    generate()
    load()
    for name in queries():
        assert len(run(name)), f"{name} returned no rows"


@needs_db
def test_sql_matches_python():
    generate()
    load()
    m = metrics(*frames(ROOT / "data"))
    sql = run("pension_calls_per_1000").set_index("arm")
    for arm in ("today", "plain_words"):
        assert sql.loc[arm, "called_7d"] == m[arm]["calls"]
        assert float(sql.loc[arm, "per_1000"]) == pytest.approx(m[arm]["per_1000"], abs=.05)
    mins = run("minutes_per_1000").set_index("arm")
    assert float(mins.loc["today", "agent_min_per_1000"]) == pytest.approx(m["today"]["agent_min_per_1000"], abs=.5)
