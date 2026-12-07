"""Exercise the pipeline and compile every chart spec without starting Streamlit.

Altair only validates a chart when it is serialised, so building each chart and
calling .to_dict() catches encoding mistakes that would otherwise only appear as
a red box in the browser.

    python scripts/smoke_test.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd                                           # noqa: E402

from src import viz                                           # noqa: E402
from src.data_gen import load_tables                          # noqa: E402
from src.features import build_features                       # noqa: E402
from src.mastery import mastery_summary, subject_mastery, topic_mastery  # noqa: E402
from src.planner import make_plan                             # noqa: E402

FAILURES: list[str] = []


def check(name: str, fn) -> None:
    try:
        chart = fn()
        spec = viz.style(chart).to_dict()
        assert spec.get("$schema"), "no vega schema emitted"
        print(f"  ok   {name}")
    except Exception as exc:                                   # noqa: BLE001
        FAILURES.append(f"{name}: {type(exc).__name__}: {exc}")
        print(f"  FAIL {name}: {type(exc).__name__}: {exc}")


def main() -> None:
    print("pipeline")
    tables = load_tables()
    df = build_features(tables)
    mastery = topic_mastery(tables["students"], tables["topics"], tables["quiz_attempts"])
    subj = subject_mastery(mastery)
    sid = "STU003"
    summary = mastery_summary(mastery, sid)
    plan, schedule, psum = make_plan(mastery, sid, weekly_hours=10)
    print(f"  features {df.shape}  mastery {mastery.shape}  "
          f"plan {len(plan)} topics / {len(schedule)} sessions")
    assert not plan.empty and not schedule.empty, "planner produced nothing"
    assert psum["hours"] > 0

    print("charts")
    bands = df.assign(band="On track").groupby("band").size().reset_index()
    bands.columns = ["risk_band", "students"]
    check("columns", lambda: viz.columns(bands, "risk_band", "students"))
    check("columns + rule", lambda: viz.columns(
        bands, "risk_band", "students", rule=5, rule_label="target"))

    by_subject = subj.groupby("subject", as_index=False)["mastery"].mean().round(1)
    check("ranked_bars", lambda: viz.ranked_bars(by_subject, "mastery", "subject"))
    check("ranked_bars + colour field", lambda: viz.ranked_bars(
        by_subject, "mastery", "subject", color_field="subject",
        color_map=viz.SUBJECT_COLORS))

    weekly = (tables["study_sessions"].query("student_id == @sid")
              .groupby("week", as_index=False)["minutes"].sum()
              .assign(hours=lambda d: d["minutes"] / 60))
    check("trend", lambda: viz.trend(weekly, "week", "hours"))

    ws = (tables["study_sessions"].query("student_id == @sid")
          .groupby(["week", "subject"], as_index=False)["minutes"].sum()
          .assign(hours=lambda d: d["minutes"] / 60))
    check("stacked_area", lambda: viz.stacked_area(
        ws, "week", "hours", "subject", color_map=viz.SUBJECT_COLORS))
    check("trend multi-series", lambda: viz.trend(
        ws, "week", "hours", series="subject", color_map=viz.SUBJECT_COLORS))

    m = mastery.query("student_id == @sid").assign(
        topic_label=lambda d: d["topic_name"].str.slice(0, 24))
    check("heatmap", lambda: viz.heatmap(m, "subject", "topic_label", "mastery"))

    alloc = plan.groupby("subject", as_index=False)["allocated_hours"].sum()
    check("donut", lambda: viz.donut(alloc, "subject", "allocated_hours",
                                     color_map=viz.SUBJECT_COLORS))

    pts = df.reset_index().assign(band="On track")
    check("scatter", lambda: viz.scatter(
        pts, "avg_weekly_hours", "average_mark", series="band",
        tooltip=["student_name", "avg_weekly_hours"], color_map=viz.STATUS_COLORS,
        rule_y=40, rule_label="pass mark"))
    check("gauge_bar", lambda: viz.gauge_bar(62.0, 70.0, label="mastery"))

    cm = pd.DataFrame([{"Actual": a, "Predicted": p, "n": 5}
                       for a in ["Passed", "Failed"] for p in ["Passed", "Failed"]])
    check("confusion heatmap", lambda: viz.heatmap(
        cm, "Predicted", "Actual", "n", domain=(0, 5)))

    print()
    if FAILURES:
        print(f"{len(FAILURES)} chart(s) failed")
        sys.exit(1)
    print("all charts compiled")


if __name__ == "__main__":
    main()
