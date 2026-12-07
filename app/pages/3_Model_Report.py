"""How the models were built, what they score, and where they fall down."""
import sys
from pathlib import Path

_ROOT = next(p for p in Path(__file__).resolve().parents if (p / "src").is_dir())
sys.path.insert(0, str(_ROOT))

import pandas as pd                                           # noqa: E402
import streamlit as st                                        # noqa: E402

from src import ui, viz                                       # noqa: E402
from src.app_state import get_models, get_predictions, render  # noqa: E402
from src.features import BEHAVIOUR_FEATURES                   # noqa: E402

ui.setup("Model report", ":material/analytics:")
ui.nav("model")

bundle = get_models()
metrics = bundle["metrics"]
pred = get_predictions()

ui.page_header("Reference", "Model report",
               "Everything here comes from scikit-learn with the seed fixed at 42, "
               "so re-running scripts/train.py reproduces every number on this page.")

ui.callout(
    "<b>A caveat worth stating first.</b> In the training dataset, attendance and "
    "final average mark correlate at <b>r = 0.995</b> — attendance alone almost "
    "perfectly determines the outcome. That is an artefact of how the source file "
    "was generated, not a fact about students. Both classifiers are reported below: "
    "one on study behaviour only, one with attendance added. The app runs on the "
    "<b>behaviour-only</b> model, because it is the one that has to do real work.",
    "warning")

beh = metrics["risk"]["behaviour"]
att = metrics["risk"]["with_attendance"]

# ------------------------------------------------------- classifier comparison
ui.section("Risk classifier", "Gradient boosting. Recall matters most here: missing "
           "a struggling student is worse than a false alarm.", eyebrow="Model 1")

ui.stat_row([
    {"label": "CV accuracy", "value": f"{beh['cv_accuracy']:.3f}",
     "caption": "behaviour-only model", "accent": "blue"},
    {"label": "Recall", "value": f"{beh['cv_recall']:.2f}",
     "caption": "share of at-risk students caught", "accent": "orange"},
    {"label": "Precision", "value": f"{beh['cv_precision']:.2f}",
     "caption": "share of flags that were right", "accent": "yellow"},
    {"label": "ROC-AUC", "value": f"{beh['cv_roc_auc']:.3f}",
     "caption": "ranking quality, 0.5 is a coin flip", "accent": "aqua"},
    {"label": "With attendance", "value": f"{att['cv_roc_auc']:.3f}",
     "chip": "leakage", "chip_kind": "critical",
     "caption": "same model, attendance added", "accent": "critical"},
])
st.write("")

with ui.panel("Side by side",
              "Five-fold stratified cross-validation over all 200 students, plus a "
              "held-out 25% split for the test figures."):
    rows = [{"Model": r["name"], "Features": len(r["features"]),
             "CV accuracy": r["cv_accuracy"], "CV precision": r["cv_precision"],
             "CV recall": r["cv_recall"], "CV F1": r["cv_f1"],
             "CV ROC-AUC": r["cv_roc_auc"], "Test ROC-AUC": r["test_roc_auc"]}
            for r in metrics["risk"].values()]
    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

c1, c2 = st.columns(2, gap="medium")
for col, rep in [(c1, beh), (c2, att)]:
    with col, ui.panel(f"Confusion matrix — {rep['name']}", "Held-out 25% split."):
        cm = rep["confusion"]
        cm_df = pd.DataFrame([{"Actual": a, "Predicted": p, "n": cm[i][j]}
                              for i, a in enumerate(["Passed", "Failed"])
                              for j, p in enumerate(["Passed", "Failed"])])
        render(viz.heatmap(cm_df, "Predicted", "Actual", "n", height=195,
                           domain=(0, max(max(r) for r in cm))))

st.write("")
c1, c2 = st.columns(2, gap="medium")
with c1, ui.panel("What the behaviour-only model uses",
                  "Permutation importance on the held-out split, 20 shuffles per "
                  "feature. Features that never move the score are left out."):
    imp = (pd.DataFrame(list(beh["importance"].items()),
                        columns=["feature", "importance"])
           .query("importance > 0").head(10))
    if imp.empty:
        st.write("No feature moved the score when permuted.")
    else:
        render(viz.ranked_bars(imp, "importance", "feature",
                               value_title="drop in ROC-AUC", fmt=".3f", height=300))

with c2, ui.panel("What it uses when attendance is available",
                  "Attendance swamps everything else — the leakage described above, "
                  "shown rather than hidden."):
    imp_a = (pd.DataFrame(list(att["importance"].items()),
                          columns=["feature", "importance"])
             .query("importance > 0").head(10))
    render(viz.ranked_bars(imp_a, "importance", "feature",
                           value_title="drop in ROC-AUC", fmt=".3f", height=300,
                           color=viz.C_ORANGE))

# ------------------------------------------------------------------- regressor
ui.section("Score regressor", "Projects the final average mark from behaviour.",
           eyebrow="Model 2")
sc = metrics["score"]
ui.stat_row([
    {"label": "R² (test)", "value": f"{sc['test_r2']:.3f}",
     "caption": "share of variance explained", "accent": "blue"},
    {"label": "MAE", "value": f"{sc['test_mae']:.2f}",
     "caption": "mean absolute error, in marks", "accent": "orange"},
    {"label": "RMSE", "value": f"{sc['test_rmse']:.2f}",
     "caption": "penalises large misses", "accent": "yellow"},
    {"label": "Cohort mean", "value": f"{sc['target_mean']:.1f}",
     "caption": "the naive baseline to beat", "accent": "aqua"},
])
st.write("")
ui.callout("An MAE of about <b>7 marks</b> is the honest precision of every "
           "projection the app shows. Treat a projected mark as a band, not a number.")
st.write("")

with ui.panel("Projected mark against recorded mark",
              "A perfect model would put every point on a 45° line. The scatter "
              "around it is the error the MAE measures."):
    comp = pred.reset_index()[["student_name", "average_mark", "projected_mark",
                               "risk_band"]]
    render(viz.scatter(comp, "average_mark", "projected_mark", series="risk_band",
                       x_title="recorded average mark", y_title="projected mark",
                       tooltip=["student_name", "average_mark", "projected_mark"],
                       color_map=viz.STATUS_COLORS, height=330))

# -------------------------------------------------------------------- personas
p = metrics["personas"]
ui.section("Learner personas",
           f"KMeans over the behaviour features. k = {p['k']}, chosen by silhouette "
           f"score ({p['silhouette']:.3f}) across k = 3 to 6.", eyebrow="Model 3")

c1, c2 = st.columns([1, 1.6], gap="medium")
with c1, ui.panel("Silhouette score by k",
                  "Around 0.26 means the clusters are real but overlapping — "
                  "useful as descriptive personas, not hard categories."):
    sil = pd.DataFrame({"k": [str(k) for k in p["by_k"]],
                        "silhouette": list(p["by_k"].values())})
    render(viz.columns(sil, "k", "silhouette", fmt=".3f", height=255))

with c2, ui.panel("Cluster profiles", "Mean of each feature within the cluster."):
    profile = pd.DataFrame(p["profile"]).T
    names = {str(k): v for k, v in p["names"].items()}
    profile.index = [names.get(str(i), f"Persona {i}") for i in profile.index]
    cols = ["avg_weekly_hours", "study_consistency", "quiz_latest_mean",
            "topics_mastered", "average_mark", "is_at_risk"]
    st.dataframe(profile[cols].rename(columns={
        "avg_weekly_hours": "Weekly hours", "study_consistency": "Consistency",
        "quiz_latest_mean": "Latest quiz mean", "topics_mastered": "Topics mastered",
        "average_mark": "Mean final mark", "is_at_risk": "Share failing"}),
        width="stretch", height=255)

# -------------------------------------------------------------------- appendix
ui.section("Method and limitations", eyebrow="Appendix")
c1, c2 = st.columns(2, gap="medium")
with c1:
    with st.expander("Features, targets and training method"):
        st.markdown(f"""
**Targets**
- `is_at_risk` — 1 when the recorded status is Fail
  ({metrics['n_at_risk']} of {metrics['n_students']} students, roughly 1:4 imbalance).
- `average_mark` — the final average, for the regressor.

**Behaviour features ({len(BEHAVIOUR_FEATURES)})**

{", ".join(f"`{f}`" for f in BEHAVIOUR_FEATURES)}

**Method**
- Gradient boosting for the classifier and the regressor, standard-scaled inside a
  pipeline so no scaling leaks across folds.
- Stratified 5-fold cross-validation; a 25% held-out split for the confusion matrix
  and permutation importance.
- KMeans over scaled behaviour features, k selected by silhouette score.
- Seed fixed at 42 throughout.
""")
with c2:
    with st.expander("Known limitations", expanded=True):
        st.markdown("""
1. **Attendance leaks the answer** in the training data (r = 0.995), so the app
   deliberately runs on the behaviour-only model.
2. **The behaviour tables are synthetic**, generated around the real marks. The
   models partly recover a relationship designed into the generator.
3. **200 students is a small sample.** The confusion matrix rests on a 50-student
   test split, where one student moves a cell by two percentage points.
4. **Your typed profile is mapped onto engineered features** by documented rules,
   not measured.
5. **Mastery for topics you have not covered is inferred** from the subject mark
   and flagged as estimated wherever it is shown.
""")
