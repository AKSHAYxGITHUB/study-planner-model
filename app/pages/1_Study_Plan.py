"""The dated revision schedule built from the profile the student entered."""
import sys
from pathlib import Path

_ROOT = next(p for p in Path(__file__).resolve().parents if (p / "src").is_dir())
sys.path.insert(0, str(_ROOT))

import altair as alt                                          # noqa: E402
import pandas as pd                                           # noqa: E402
import streamlit as st                                        # noqa: E402

from src import ui, viz                                       # noqa: E402
from src.app_state import get_models, get_tables, render      # noqa: E402
from src.config import MASTERY_TARGET, SUBJECTS               # noqa: E402
from src.planner import make_plan                             # noqa: E402
from src.profile import StudentInput, assess                  # noqa: E402

ui.setup("Study plan", ":material/calendar_month:")
ui.nav("plan")

profile = ui.require_profile()
inp = StudentInput.from_dict(profile)
tables, models = get_tables(), get_models()
result = assess(inp, tables["topics"], models)
mastery = result["mastery"]

DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

# -------------------------------------------------------------- live controls
with st.sidebar:
    ui.rail_caption("Adjust the plan")
    weekly_hours = st.slider("Hours per week", 2.0, 30.0, float(inp.plan_hours), 0.5)
    weeks = st.slider("Weeks until exam", 1, 12, int(inp.weeks_to_exam))
    target = st.slider("Target mastery per topic", 50, 95, MASTERY_TARGET, 5)
    picked = st.multiselect("Study days", DAY_NAMES,
                            default=[DAY_NAMES[i] for i in inp.study_days])
    st.divider()
    ui.rail_caption("Weight a subject")
    weights = {s: st.slider(s, 0.5, 2.0, 1.0, 0.1, key=f"w_{s}") for s in SUBJECTS}

ui.page_header("Step 3 of 4 · Study plan", "Your revision schedule",
               "Hours are split across topics in proportion to "
               "exam weight × mastery gap × difficulty, then laid out on real "
               "dates. Every allocation states its reason.")
ui.stepper(active=2, completed=1)

study_days = [DAY_NAMES.index(d) for d in picked]
if not study_days:
    ui.callout("Pick at least one study day in the sidebar.", "warning")
    st.stop()

plan, schedule, summary = make_plan(mastery, "YOU", weekly_hours, weeks,
                                    target_mastery=target, subject_weights=weights,
                                    study_days=study_days)
if plan.empty:
    ui.empty_state("Nothing left to schedule",
                   "Every topic already sits at or above the target mastery. "
                   "Raise the target in the sidebar to push further.")
    st.stop()

ui.stat_row([
    {"label": "Topics in plan", "value": f"{summary['topics']}",
     "caption": "of 30 on the syllabus", "accent": "blue"},
    {"label": "Hours allocated", "value": f"{summary['hours']:.0f}", "unit": " h",
     "caption": f"{weekly_hours:g} h/week over {weeks} weeks", "accent": "aqua"},
    {"label": "Study sessions", "value": f"{summary['sessions']}",
     "caption": "45–90 minute blocks", "accent": "yellow"},
    {"label": "Projected lift", "value": f"+{summary['lift']:.1f}",
     "caption": "mean mastery points on planned topics", "accent": "good"},
    {"label": "Left over", "value": f"{summary['unscheduled_hours']:.1f}", "unit": " h",
     "caption": "did not fit the calendar", "accent": "orange"},
])
st.write("")

# ------------------------------------------------------------------ allocation
left, right = st.columns([1.25, 1], gap="medium")
with left, ui.panel("Hours per topic", "The twelve topics taking the most time."):
    top = plan.head(12).copy()
    top["topic_label"] = top["topic_name"].str.slice(0, 26)
    render(viz.ranked_bars(top, "allocated_hours", "topic_label",
                           value_title="hours", fmt=".1f", height=355,
                           color_field="subject", color_map=viz.SUBJECT_COLORS))
with right, ui.panel("Where your time goes", "Share of planned hours by subject."):
    by_subject = (plan.groupby("subject", as_index=False)["allocated_hours"].sum()
                  .round(1).sort_values("allocated_hours", ascending=False))
    render(viz.donut(by_subject, "subject", "allocated_hours", height=355,
                     color_map=viz.SUBJECT_COLORS))

# --------------------------------------------------------------- before/after
st.write("")
with ui.panel("What the plan should buy you",
              "Diminishing returns: each focused hour closes about 14% of the "
              "remaining gap, so treat this as an estimate, not a promise."):
    ba = plan.head(12)[["topic_name", "mastery", "projected_mastery"]].copy()
    ba["topic_name"] = ba["topic_name"].str.slice(0, 26)
    long = ba.melt("topic_name", var_name="stage", value_name="score")
    long["stage"] = long["stage"].map({"mastery": "Now",
                                       "projected_mastery": "After plan"})
    order = ba.sort_values("projected_mastery", ascending=False)["topic_name"].tolist()
    render(alt.Chart(long).mark_bar(cornerRadiusEnd=3).encode(
        y=alt.Y("topic_name:N", sort=order, title=None),
        x=alt.X("score:Q", title="mastery"),
        yOffset=alt.YOffset("stage:N", sort=["Now", "After plan"]),
        color=alt.Color("stage:N", sort=["Now", "After plan"],
                        scale=alt.Scale(domain=["Now", "After plan"],
                                        range=[viz.C_ORANGE, viz.C_BLUE]),
                        legend=alt.Legend(title=None)),
        tooltip=["topic_name:N", "stage:N", alt.Tooltip("score:Q", format=".1f")]
    ).properties(height=400))

# ------------------------------------------------------------------- schedule
ui.section("Your schedule",
           f"{len(schedule)} sessions between now and the exam.",
           eyebrow="Calendar")
tab_week, tab_list, tab_why = st.tabs(["By week", "Session list", "Why these topics"])

with tab_week:
    sched = schedule.copy()
    sched["date"] = pd.to_datetime(sched["date"])
    sched["wk"] = ((sched["date"] - sched["date"].min()).dt.days // 7) + 1
    by_week = sched.groupby(["wk", "subject"], as_index=False)["hours"].sum().round(2)
    by_week["label"] = "Week " + by_week["wk"].astype(str)
    doms = sorted(by_week["subject"].unique())
    sort_order = list(dict.fromkeys(by_week.sort_values("wk")["label"]))
    render(alt.Chart(by_week).mark_bar(cornerRadiusEnd=3, size=42).encode(
        x=alt.X("label:N", title=None, sort=sort_order, axis=alt.Axis(labelAngle=0)),
        y=alt.Y("hours:Q", title="hours"),
        color=alt.Color("subject:N", scale=alt.Scale(
            domain=doms, range=[viz.SUBJECT_COLORS[s] for s in doms]),
            legend=alt.Legend(title=None)),
        tooltip=["label:N", "subject:N", alt.Tooltip("hours:Q", format=".1f")]
    ).properties(height=320))
    st.caption("Study hours per week, stacked by subject.")

with tab_list:
    show = schedule[["date", "weekday", "subject", "topic_name", "minutes"]].copy()
    show.columns = ["Date", "Day", "Subject", "Topic", "Minutes"]
    st.dataframe(show, width="stretch", hide_index=True, height=430)
    st.download_button("Download schedule (CSV)",
                       show.to_csv(index=False).encode("utf-8"),
                       file_name="my_study_plan.csv", mime="text/csv", type="primary")

with tab_why:
    why = plan[["subject", "topic_name", "mastery", "gap", "difficulty",
                "exam_weight", "priority", "allocated_hours", "reason"]].copy()
    why["priority"] = why["priority"].round(4)
    why.columns = ["Subject", "Topic", "Mastery", "Gap", "Difficulty", "Exam weight",
                   "Priority", "Hours", "Why it earned the time"]
    st.dataframe(why, width="stretch", hide_index=True, height=430)

st.divider()
ui.nav_link("pages/2_Progress_Analyzer.py", "Next: track my progress")
