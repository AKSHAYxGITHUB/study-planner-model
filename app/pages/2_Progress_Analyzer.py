"""Log test scores and study hours over time, and see what they change."""
import sys
from pathlib import Path

_ROOT = next(p for p in Path(__file__).resolve().parents if (p / "src").is_dir())
sys.path.insert(0, str(_ROOT))

import altair as alt                                          # noqa: E402
import numpy as np                                            # noqa: E402
import pandas as pd                                           # noqa: E402
import streamlit as st                                        # noqa: E402

from src import ui, viz                                       # noqa: E402
from src.app_state import get_features, get_models, get_tables, render  # noqa: E402
from src.config import MASTERY_TARGET, SUBJECTS, TODAY        # noqa: E402
from src.profile import StudentInput, assess, percentile, what_if  # noqa: E402

ui.setup("Progress", ":material/trending_up:")
ui.nav("progress")

profile = ui.require_profile()
inp = StudentInput.from_dict(profile)
tables, models = get_tables(), get_models()
cohort = get_features()

ui.page_header("Step 4 of 4 · Progress", "Progress analyzer",
               "Log each test as you take it and each week as you study it. The "
               "models re-run on your latest numbers and show exactly what moved.")
ui.stepper(active=3, completed=2)

# ------------------------------------------------------------------- the logs
today = pd.Timestamp(TODAY)
if "progress_log" not in st.session_state:
    st.session_state["progress_log"] = pd.DataFrame({
        "Date": [today.date()] * len(SUBJECTS),
        "Subject": list(SUBJECTS),
        "Score": [float(inp.recent_test[s]) for s in SUBJECTS]})
if "hours_log" not in st.session_state:
    st.session_state["hours_log"] = pd.DataFrame({
        "Week ending": [(today - pd.Timedelta(weeks=i)).date() for i in range(3, -1, -1)],
        "Hours studied": [float(inp.weekly_hours)] * 4})

ui.section("Log your progress",
           "Start from your profile, then add a row every time you sit a test or "
           "finish a week. Everything below updates as you type.", eyebrow="Step 1")

tab_scores, tab_hours = st.tabs(["Test scores", "Weekly study hours"])
with tab_scores:
    scores = st.data_editor(
        st.session_state["progress_log"], num_rows="dynamic", width="stretch",
        key="ed_scores", height=255,
        column_config={
            "Date": st.column_config.DateColumn("Date", format="DD MMM YYYY"),
            "Subject": st.column_config.SelectboxColumn("Subject", options=SUBJECTS,
                                                        required=True),
            "Score": st.column_config.NumberColumn("Score", min_value=0, max_value=100,
                                                   step=1, format="%.0f")})
with tab_hours:
    hours = st.data_editor(
        st.session_state["hours_log"], num_rows="dynamic", width="stretch",
        key="ed_hours", height=255,
        column_config={
            "Week ending": st.column_config.DateColumn("Week ending",
                                                       format="DD MMM YYYY"),
            "Hours studied": st.column_config.NumberColumn(
                "Hours studied", min_value=0.0, max_value=60.0, step=0.5,
                format="%.1f")})

scores = scores.dropna(subset=["Subject", "Score"]).copy()
hours = hours.dropna(subset=["Hours studied"]).copy()
if scores.empty:
    ui.callout("Add at least one test score to see your progress.", "warning")
    st.stop()
scores["Date"] = pd.to_datetime(scores["Date"])
hours["Week ending"] = pd.to_datetime(hours["Week ending"])

# --------------------------------------------- recompute from the latest data
latest = (scores.sort_values("Date").groupby("Subject").tail(1)
          .set_index("Subject")["Score"].to_dict())
updated_recent = {s: float(latest.get(s, inp.recent_test[s])) for s in SUBJECTS}
mean_hours = float(hours["Hours studied"].mean()) if not hours.empty else inp.weekly_hours

baseline = assess(inp, tables["topics"], models)
current_inp = StudentInput.from_dict({**inp.to_dict(), "recent_test": updated_recent,
                                      "weekly_hours": mean_hours})
current = assess(current_inp, tables["topics"], models)

d_mark = current["projected_mark"] - baseline["projected_mark"]
d_mastery = current["overall_mastery"] - baseline["overall_mastery"]
d_risk = current["risk_probability"] - baseline["risk_probability"]
band_kind = {"At risk": "critical", "Borderline": "warning",
             "On track": "good"}[current["risk_band"]]


def move_kind(delta: float, higher_is_better: bool = True) -> str:
    if abs(delta) < 0.05:
        return "neutral"
    good = delta > 0 if higher_is_better else delta < 0
    return "good" if good else "critical"


ui.section("Where you stand now",
           "Re-scored on your latest logged test per subject, against the profile "
           "you first entered.", eyebrow="Step 2")
ui.stat_row([
    {"label": "Predicted risk", "value": current["risk_band"], "small": True,
     "chip": f"{d_risk:+.0%} vs profile", "chip_kind": move_kind(d_risk, False),
     "caption": f"{current['risk_probability']:.0%} chance of falling short",
     "accent": band_kind},
    {"label": "Projected mark", "value": f"{current['projected_mark']:.0f}",
     "chip": f"{d_mark:+.1f}", "chip_kind": move_kind(d_mark),
     "caption": "since your profile", "accent": "blue"},
    {"label": "Topic mastery", "value": f"{current['overall_mastery']:.0f}",
     "chip": f"{d_mastery:+.1f}", "chip_kind": move_kind(d_mastery),
     "caption": "since your profile", "accent": "aqua"},
    {"label": "Gap to target",
     "value": f"{current_inp.target_mark - current['projected_mark']:+.1f}",
     "caption": f"against a target of {current_inp.target_mark:.0f}",
     "accent": "orange"},
    {"label": "Average study", "value": f"{mean_hours:.1f}", "unit": " h",
     "caption": f"across {len(hours)} logged week(s)", "accent": "yellow"},
])
st.write("")

# ----------------------------------------------------------------- the trends
left, right = st.columns([1.35, 1], gap="medium")

with left, ui.panel("Test scores over time",
                    f"Dashed line is the mastery target of {MASTERY_TARGET}. "
                    f"Lines appear once a subject has two or more scores."):
    doms = sorted(scores["Subject"].unique())
    pts = alt.Chart(scores).mark_point(size=90, filled=True, stroke=viz.SURFACE,
                                       strokeWidth=1.5).encode(
        x=alt.X("Date:T", title=None),
        y=alt.Y("Score:Q", title="test score", scale=alt.Scale(domain=[0, 100])),
        color=alt.Color("Subject:N", scale=alt.Scale(
            domain=doms, range=[viz.SUBJECT_COLORS[s] for s in doms]),
            legend=alt.Legend(title=None)),
        tooltip=["Subject:N", alt.Tooltip("Date:T", format="%d %b %Y"),
                 alt.Tooltip("Score:Q", format=".0f")])
    target_rule = alt.Chart(pd.DataFrame({"t": [MASTERY_TARGET]})).mark_rule(
        color=viz.C_ORANGE, strokeDash=[5, 3], size=2).encode(y="t:Q")
    render((pts.mark_line(strokeWidth=2) + pts + target_rule).properties(height=320))

with right, ui.panel("Study hours per week", "From your logged weeks."):
    if len(hours) >= 2:
        render(viz.trend(hours.rename(columns={"Week ending": "week",
                                               "Hours studied": "hours"}),
                         "week", "hours", y_title="hours", x_type="T", height=320))
    else:
        ui.empty_state("Not enough weeks yet",
                       "Log two or more weeks to see an hours trend.", "◷")

# ------------------------------------------------------- movement per subject
ui.section("Movement by subject", "First logged score against the most recent one.",
           eyebrow="Step 3")
first = scores.sort_values("Date").groupby("Subject").head(1).set_index("Subject")["Score"]
last = scores.sort_values("Date").groupby("Subject").tail(1).set_index("Subject")["Score"]
move = pd.DataFrame({"Subject": SUBJECTS,
                     "First": [float(first.get(s, np.nan)) for s in SUBJECTS],
                     "Latest": [float(last.get(s, np.nan)) for s in SUBJECTS]}).dropna()

c1, c2 = st.columns([1.15, 1], gap="medium")
with c1, ui.panel("First vs latest logged score", "Per subject."):
    long = move.melt("Subject", value_vars=["First", "Latest"],
                     var_name="stage", value_name="score")
    render(alt.Chart(long).mark_bar(cornerRadiusEnd=3).encode(
        x=alt.X("Subject:N", title=None, axis=alt.Axis(labelAngle=0, labelLimit=90)),
        y=alt.Y("score:Q", title=None),
        xOffset=alt.XOffset("stage:N", sort=["First", "Latest"]),
        color=alt.Color("stage:N", sort=["First", "Latest"],
                        scale=alt.Scale(domain=["First", "Latest"],
                                        range=[viz.C_ORANGE, viz.C_BLUE]),
                        legend=alt.Legend(title=None)),
        tooltip=["Subject:N", "stage:N", alt.Tooltip("score:Q", format=".0f")]
    ).properties(height=295))

with c2, ui.panel("Your percentile in the reference cohort",
                  "Share of the 200 training students you are above."):
    pct = pd.DataFrame({
        "metric": ["Average mark", "Study hours", "Latest test average"],
        "percentile": [
            percentile(current_inp.average_mark, cohort["average_mark"]),
            percentile(mean_hours, cohort["avg_weekly_hours"]),
            percentile(float(np.mean(list(updated_recent.values()))),
                       cohort["quiz_latest_mean"])]})
    render(viz.ranked_bars(pct, "percentile", "metric", value_title="percentile",
                           height=295))

# ------------------------------------------------------------- what-if sweep
ui.section("What if you studied more?",
           "The regressor re-run across a sweep of weekly hours, everything else "
           "held exactly as you logged it.", eyebrow="Step 4")
sweep = what_if(current_inp, tables["topics"], models, np.arange(2, 31, 2.0))
marker = pd.DataFrame({"h": [mean_hours], "m": [current["projected_mark"]]})
with ui.panel("Projected mark against weekly study hours"):
    curve = alt.Chart(sweep).mark_line(strokeWidth=2.5, color=viz.C_BLUE).encode(
        x=alt.X("weekly_hours:Q", title="study hours per week"),
        y=alt.Y("projected_mark:Q", title="projected final mark",
                scale=alt.Scale(zero=False)),
        tooltip=[alt.Tooltip("weekly_hours:Q", title="hours", format=".0f"),
                 alt.Tooltip("projected_mark:Q", title="projected", format=".1f")])
    you = alt.Chart(marker).mark_point(size=180, filled=True, color=viz.C_ORANGE,
                                       stroke=viz.SURFACE, strokeWidth=2.5).encode(
        x="h:Q", y="m:Q",
        tooltip=[alt.Tooltip("h:Q", title="your hours", format=".1f"),
                 alt.Tooltip("m:Q", title="your projection", format=".1f")])
    you_label = alt.Chart(marker).mark_text(dy=-18, fontSize=11.5,
                                            color=viz.C_ORANGE,
                                            fontWeight="bold").encode(
        x="h:Q", y="m:Q", text=alt.value("you are here"))
    tgt = alt.Chart(pd.DataFrame({"t": [current_inp.target_mark]})).mark_rule(
        color=viz.MUTED, strokeDash=[4, 3]).encode(y="t:Q")
    render((curve + tgt + you + you_label).properties(height=330))

need = sweep[sweep["projected_mark"] >= current_inp.target_mark]
if need.empty:
    ui.callout(f"Even at 30 hours a week the model does not project you reaching "
               f"{current_inp.target_mark:.0f}. Hours alone will not close this gap "
               f"— consistency, syllabus coverage and topic choice matter too, and "
               f"the projection carries about ±7 marks of error.", "warning")
else:
    h = float(need.iloc[0]["weekly_hours"])
    if h <= mean_hours:
        ui.callout(f"At your current <b>{mean_hours:.1f} hours a week</b> the model "
                   f"already projects you at or above your target of "
                   f"{current_inp.target_mark:.0f}.", "good")
    else:
        ui.callout(f"The model reaches your target of {current_inp.target_mark:.0f} "
                   f"at around <b>{h:.0f} hours a week</b> — about "
                   f"{h - mean_hours:.1f} more than you are logging now. Treat it as "
                   f"a direction, not a guarantee: the projection carries about "
                   f"±7 marks of error.", "warning")

st.write("")
with st.expander("Export your log"):
    c1, c2 = st.columns(2)
    with c1:
        st.download_button("Download test scores (CSV)",
                           scores.to_csv(index=False).encode("utf-8"),
                           file_name="my_test_scores.csv", mime="text/csv",
                           width="stretch")
    with c2:
        st.download_button("Download study hours (CSV)",
                           hours.to_csv(index=False).encode("utf-8"),
                           file_name="my_study_hours.csv", mime="text/csv",
                           width="stretch")
