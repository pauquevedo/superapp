"""The daily job: GitHub sometimes skips or delays a scheduled run (it skipped the first one, 10 Dec 2026),
so the morning has several tries, only the first one builds, and "Run workflow" always builds."""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = yaml.safe_load((ROOT / ".github" / "workflows" / "superapp.yml").read_text(encoding="utf-8"))
TRIGGERS = WORKFLOW.get("on", WORKFLOW.get(True))  # PyYAML reads the key `on` as True


def _hour_utc(cron):
    minute, hour, *_ = cron.split()
    return int(hour) + int(minute) / 60


def test_the_morning_has_several_scheduled_tries():
    hours = sorted(_hour_utc(s["cron"]) for s in TRIGGERS["schedule"])
    assert len([h for h in hours if 3 <= h < 7]) >= 3  # 04:00-08:00 in Berlin in winter, 05:00-09:00 in summer
    assert all(not s["cron"].startswith("0 ") for s in TRIGGERS["schedule"])  # the top of the hour is busiest


def test_an_afternoon_try_is_the_last_safety_net():
    hours = [_hour_utc(s["cron"]) for s in TRIGGERS["schedule"]]
    assert any(13 <= h < 17 for h in hours)


def test_manual_runs_still_exist():
    assert "workflow_dispatch" in TRIGGERS


def test_a_scheduled_try_only_builds_what_is_not_from_today():
    step = next(s for s in WORKFLOW["jobs"]["tests"]["steps"] if s.get("id") == "list")
    assert "--only-stale" in step["run"]
    assert '"$EVENT" = "schedule"' in step["run"]  # Run workflow and pull requests always build everything


def test_nothing_is_saved_or_published_when_a_try_has_nothing_to_build():
    assert "needs.tests.outputs.tabs != '[]'" in WORKFLOW["jobs"]["commit"]["if"]
