"""Profile intake: the student types their marks, and gets an instant assessment."""
import sys
from pathlib import Path

_ROOT = next(p for p in Path(__file__).resolve().parents if (p / "src").is_dir())
sys.path.insert(0, str(_ROOT))

import altair as alt                                          # noqa: E402
import pandas as pd                                           # noqa: E402
import streamlit as st                                        # noqa: E402

from src import ui, viz                                       # noqa: E402
from src.app_state import get_features, get_models, get_tables, render  # noqa: E402
from src.config import MASTERY_TARGET, PASS_MARK, SUBJECTS    # noqa: E402
from src.profile import (FEATURE_NOTES, StudentInput, assess,
                         percentile)                          # noqa: E402

ui.setup("Profile", ":material/person:")
ui.nav("profile")

DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
TRENDS = ["Increasing", "Steady", "Decreasing"]

SAMPLES = {
    "Struggling student": dict(
        name="Sample — struggling",
        subject_marks={"Mathematics": 42.0, "Physics": 38.0, "Chemistry": 55.0,
                       "Computer Science": 48.0, "English": 60.0},
        recent_test={"Mathematics": 40.0, "Physics": 36.0, "Chemistry": 52.0,
                     "Computer Science": 45.0, "English": 58.0},
        attendance=62.0, weekly_hours=5.0, active_weeks=5, focus=2,
        trend="Decreasing", syllabus_coverage=0.35, retry_rate=1.1,
        target_mark=60.0, plan_hours=8.0, weeks_to_exam=4),
    "Average student": dict(
        name="Sample — average",
        subject_marks={"Mathematics": 68.0, "Physics": 72.0, "Chemistry": 65.0,
                       "Computer Science": 70.0, "English": 74.0},
        recent_test={"Mathematics": 66.0, "Physics": 70.0, "Chemistry": 64.0,
                     "Computer Science": 72.0, "English": 75.0},
        attendance=79.0, weekly_hours=10.0, active_weeks=9, focus=3,
        trend="Steady", syllabus_coverage=0.6, retry_rate=1.4,
        target_mark=78.0, plan_hours=10.0, weeks_to_exam=4),
    "High performer": dict(
        name="Sample — high performer",
        subject_marks={"Mathematics": 88.0, "Physics": 91.0, "Chemistry": 85.0,
                       "Computer Science": 94.0, "English": 87.0},
        recent_test={"Mathematics": 90.0, "Physics": 92.0, "Chemistry": 86.0,
                     "Computer Science": 95.0, "English": 89.0},
        attendance=93.0, weekly_hours=16.0, active_weeks=12, focus=5,
        trend="Increasing", syllabus_coverage=0.9, retry_rate=1.8,
        target_mark=92.0, plan_hours=14.0, weeks_to_exam=4),
}

# Streamlit restores a widget's value from its key on every rerun, so a fixed key
# would ignore new defaults and the sample buttons would silently do nothing.
# Bumping this version changes every key, which genuinely reloads the form.
version = st.session_state.setdefault("form_v", 0)


def wkey(name: str) -> str:
    return f"{name}__v{version}"


def reload_form(prefill: dict | None) -> None:
    for key in ("profile", "prefill", "progress_log", "hours_log"):
        st.session_state.pop(key, None)
    if prefill is not None:
        st.session_state["prefill"] = prefill
    st.session_state["form_v"] = version + 1
    st.rerun()


with st.sidebar:
    ui.rail_caption("Sample profiles")
    for label, data in SAMPLES.items():
        if st.button(label, width="stretch", key=f"sample_{label}"):
            reload_form({**StudentInput().to_dict(), **data})
    if "profile" in st.session_state:
        st.divider()
        ui.rail_note("Loaded", st.session_state["profile"]["name"])
        if st.button("Clear and start again", width="stretch"):
            reload_form(None)

has_profile = "profile" in st.session_state
ui.page_header("Step 1 of 4 · Profile", "Build your study profile",
               "Enter your subject marks and study habits. The app estimates how "
               "well you know each of the 30 syllabus topics, predicts your risk of "
               "falling short, and builds a revision schedule you can follow.")
ui.stepper(active=0, completed=0 if has_profile else -1)

tables = get_tables()
topics = tables["topics"]
models = get_models()
cohort = get_features()

defaults = StudentInput.from_dict(
    st.session_state.get("prefill") or st.session_state.get("profile")
    or StudentInput().to_dict())

# ============================================================== the intake form
with st.form(f"intake__v{version}", border=False):
    ui.section("Your marks", "For each subject: your most recent term mark, and your "
               "score in the latest class test. If you have not sat a test, leave "
               "the two equal.", eyebrow="Section 1")
    cols = st.columns(5, gap="small")
    marks, recent = {}, {}
    for col, subject in zip(cols, SUBJECTS):
        with col, ui.panel(subject):
            marks[subject] = st.number_input(
                "Term mark", 0.0, 100.0,
                float(defaults.subject_marks.get(subject, 65.0)), step=1.0,
                format="%.0f", key=wkey(f"mark_{subject}"))
            recent[subject] = st.number_input(
                "Latest test", 0.0, 100.0,
                float(defaults.recent_test.get(subject, 65.0)), step=1.0,
                format="%.0f", key=wkey(f"test_{subject}"))

    ui.section("How you have been studying", "Think about the last twelve weeks.",
               eyebrow="Section 2")
    c1, c2, c3, c4 = st.columns(4, gap="small")
    with c1, ui.panel("Time"):
        attendance = st.slider("Class attendance (%)", 0, 100,
                               int(defaults.attendance), key=wkey("att"))
        weekly_hours = st.slider("Study hours per week", 0.0, 40.0,
                                 float(defaults.weekly_hours), 0.5, key=wkey("wh"))
    with c2, ui.panel("Consistency"):
        active_weeks = st.slider("Weeks you actually studied (of 12)", 0, 12,
                                 int(defaults.active_weeks), key=wkey("aw"))
        focus = st.slider("Focus while studying (1–5)", 1, 5,
                          int(defaults.focus), key=wkey("fo"))
    with c3, ui.panel("Coverage"):
        trend = st.selectbox("Recent study trend", TRENDS,
                             index=TRENDS.index(defaults.trend), key=wkey("tr"))
        coverage = st.slider("Syllabus covered so far (%)", 0, 100,
                             int(defaults.syllabus_coverage * 100), 5, key=wkey("cv"))
    with c4, ui.panel("Habit and goal"):
        retry = st.slider("Times you redo a topic", 1.0, 4.0,
                          float(defaults.retry_rate), 0.1, key=wkey("rt"))
        target = st.slider("Target final mark", 40, 100,
                           int(defaults.target_mark), key=wkey("tg"))

    ui.section("Your revision window", "Used to lay out the schedule.",
               eyebrow="Section 3")
    c1, c2, c3 = st.columns([1, 1, 2], gap="small")
    with c1, ui.panel("Weekly capacity"):
        plan_hours = st.slider("Hours free per week", 2.0, 30.0,
                               float(defaults.plan_hours), 0.5, key=wkey("ph"))
    with c2, ui.panel("Deadline"):
        weeks = st.slider("Weeks until the exam", 1, 12,
                          int(defaults.weeks_to_exam), key=wkey("wk"))
    with c3, ui.panel("Availability"):
        picked = st.multiselect("Days you can study", DAY_NAMES,
                                default=[DAY_NAMES[i] for i in defaults.study_days],
                                key=wkey("sd"))

    st.write("")
    submitted = st.form_submit_button("Generate my assessment", type="primary",
                                      width="stretch")

if submitted:
    st.session_state["profile"] = StudentInput(
        name=defaults.name if defaults.name.startswith("Sample") else "My profile",
        subject_marks=marks, recent_test=recent, attendance=float(attendance),
        weekly_hours=float(weekly_hours), active_weeks=int(active_weeks),
        focus=int(focus), trend=trend, syllabus_coverage=coverage / 100,
        retry_rate=float(retry), target_mark=float(target),
        plan_hours=float(plan_hours), weeks_to_exam=int(weeks),
        study_days=[DAY_NAMES.index(d) for d in picked] or [0, 1, 2, 3, 4, 6],
    ).to_dict()
    st.session_state.pop("prefill", None)
    st.session_state.pop("progress_log", None)
    st.session_state.pop("hours_log", None)
    st.rerun()

if "profile" not in st.session_state:
    st.write("")
    ui.empty_state("Your assessment appears here",
                   "Fill in the form above and press Generate my assessment. "
                   "Nothing leaves your machine — the whole app runs locally.")
    st.stop()

# ================================================================== assessment
inp = StudentInput.from_dict(st.session_state["profile"])
result = assess(inp, topics, models)
mastery = result["mastery"]

st.divider()
ui.section("Your assessment",
           "Produced by the models described on the Model report page.",
           eyebrow="Step 2 of 4 · Results")

band_kind = {"At risk": "critical", "Borderline": "warning",
             "On track": "good"}[result["risk_band"]]
gap = result["gap_to_target"]
ui.stat_row([
    {"label": "Predicted risk", "value": result["risk_band"], "small": True,
     "chip": f"{result['risk_probability']:.0%} chance of falling short",
     "chip_kind": band_kind, "caption": "behaviour-only classifier",
     "accent": band_kind},
    {"label": "Projected mark", "value": f"{result['projected_mark']:.0f}",
     "caption": f"your current average is {inp.average_mark:.1f}", "accent": "blue"},
    {"label": "Gap to target", "value": f"{gap:+.1f}",
     "chip": "more work needed" if gap > 0 else "on course",
     "chip_kind": "warning" if gap > 0 else "good",
     "caption": f"against a target of {inp.target_mark:.0f}",
     "accent": "orange" if gap > 0 else "good"},
    {"label": "Topic mastery", "value": f"{result['overall_mastery']:.0f}",
     "caption": f"across 30 topics · target {MASTERY_TARGET}", "accent": "aqua"},
    {"label": "Weak topics", "value": f"{result['weak_topics']}",
     "caption": "of 30 below the mastery target", "accent": "magenta"},
])

pct_mark = percentile(inp.average_mark, cohort["average_mark"])
pct_hours = percentile(inp.weekly_hours, cohort["avg_weekly_hours"])
ui.pill_row([
    (result["persona_name"], "info"),
    (f"Marks beat {pct_mark:.0f}% of the reference cohort", "neutral"),
    (f"Study time beats {pct_hours:.0f}%", "neutral"),
    (f"{inp.syllabus_coverage:.0%} of syllabus covered", "neutral"),
])
st.write("")

if result["risk_band"] == "At risk":
    ui.callout("<b>The model flags you as at risk.</b> The study plan prioritises "
               "the topics costing you the most marks — start there, and raise your "
               "weekly hours if you can.", "critical")
elif gap > 0:
    ui.callout(f"<b>You are {gap:.0f} marks short of your target.</b> The plan "
               f"allocates your {inp.plan_hours:g} hours a week to close the widest "
               f"mastery gaps first.", "warning")
else:
    ui.callout("<b>You are tracking at or above your target.</b> The plan keeps the "
               "weaker topics from slipping while you hold the level.", "good")

# ------------------------------------------------------------------ the charts
st.write("")
left, right = st.columns([1, 1], gap="medium")

with left, ui.panel("Mastery by subject",
                    f"Weighted by exam weight within each subject. "
                    f"Target is {MASTERY_TARGET}."):
    def _weighted(g):
        return float((g["mastery"] * g["exam_weight"]).sum() / g["exam_weight"].sum())

    subj = (mastery.groupby("subject").apply(_weighted, include_groups=False)
            .rename("mastery").reset_index())
    subj["mastery"] = subj["mastery"].round(1)
    render(viz.ranked_bars(subj.sort_values("mastery"), "mastery", "subject",
                           value_title="mastery", height=235,
                           color_field="subject", color_map=viz.SUBJECT_COLORS))

with right, ui.panel("You against the reference cohort",
                     "The 200 students the models were trained on."):
    comp = pd.DataFrame({
        "subject": SUBJECTS,
        "Your mark": [inp.subject_marks[s] for s in SUBJECTS],
        "Cohort average": [round(float(tables["students"][s].mean()), 1)
                           for s in SUBJECTS]})
    long = comp.melt("subject", var_name="series", value_name="score")
    render(alt.Chart(long).mark_bar(cornerRadiusEnd=3).encode(
        x=alt.X("subject:N", title=None, axis=alt.Axis(labelAngle=0, labelLimit=90)),
        y=alt.Y("score:Q", title=None),
        xOffset=alt.XOffset("series:N", sort=["Your mark", "Cohort average"]),
        color=alt.Color("series:N", sort=["Your mark", "Cohort average"],
                        scale=alt.Scale(domain=["Your mark", "Cohort average"],
                                        range=[viz.C_BLUE, viz.C_ORANGE]),
                        legend=alt.Legend(title=None)),
        tooltip=["subject:N", "series:N", alt.Tooltip("score:Q", format=".1f")]
    ).properties(height=235))

# Each topic belongs to exactly one subject, so a subject x topic-name grid would
# be 80% empty cells. Numbering topics within their subject fills every cell.
st.write("")
m = mastery.copy()
m["slot"] = "T" + (m.groupby("subject").cumcount() + 1).astype(str)
with ui.panel("Topic mastery map",
              "Six topics per subject, ordered easiest to hardest. "
              "Hover any cell for the topic name."):
    render(viz.heatmap(m, "slot", "subject", "mastery", height=250,
                       extra_tooltip=["topic_name", "difficulty"],
                       x_sort=[f"T{i}" for i in range(1, 7)], y_sort=SUBJECTS))

c1, c2 = st.columns([1, 1], gap="medium")
with c1, ui.panel("Biggest gaps to close", "These drive the study plan."):
    weak = m[m["is_weak"]].sort_values("gap", ascending=False).head(8).copy()
    if weak.empty:
        st.success("No topic is below the mastery target.")
    else:
        weak["topic_label"] = weak["topic_name"].str.slice(0, 26)
        render(viz.ranked_bars(weak, "gap", "topic_label",
                               value_title="points below target", height=265,
                               color_field="subject", color_map=viz.SUBJECT_COLORS))
with c2, ui.panel("Your strongest topics", "Hold these with light revision."):
    strong = m.sort_values("mastery", ascending=False).head(8).copy()
    strong["topic_label"] = strong["topic_name"].str.slice(0, 26)
    render(viz.ranked_bars(strong, "mastery", "topic_label", value_title="mastery",
                           height=265, color_field="subject",
                           color_map=viz.SUBJECT_COLORS))

st.write("")
with st.expander("All 30 topics"):
    table = m[["subject", "topic_name", "difficulty", "mastery", "gap",
               "is_estimated"]].copy()
    table.columns = ["Subject", "Topic", "Difficulty", "Mastery", "Gap to target",
                     "Not yet covered"]
    st.dataframe(table.sort_values(["Subject", "Mastery"]), width="stretch",
                 hide_index=True, height=360)

with st.expander("How your answers became model inputs"):
    feats = result["features"].T.reset_index()
    feats.columns = ["Feature", "Value"]
    feats["Derived from"] = feats["Feature"].map(FEATURE_NOTES).fillna(
        "taken straight from your answer")
    st.dataframe(feats, width="stretch", hide_index=True)
    st.caption("The models were trained on engineered behaviour features. Rather "
               "than ask you to type those, the app derives them from your answers "
               "using the rules above.")

if inp.average_mark < PASS_MARK:
    st.write("")
    ui.callout(f"Your current average of {inp.average_mark:.1f} is below the pass "
               f"mark of {PASS_MARK}.", "critical")

st.divider()
ui.nav_link("pages/1_Study_Plan.py", "Next: build my study plan")
