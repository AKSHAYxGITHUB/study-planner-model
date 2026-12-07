"""Turn a student's typed-in marks into everything the app needs.

The models were trained on behaviour features, but a student filling in a form
cannot type sixteen engineered features. So this module takes a short, answerable
questionnaire and derives the feature vector from it, with every assumption
written down in `FEATURE_NOTES` and shown in the app rather than buried here.

The mastery table it produces has the same columns as `mastery.topic_mastery`,
so the planner and the charts work on a typed-in profile unchanged.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict

import numpy as np
import pandas as pd

from .config import HISTORY_WEEKS, MASTERY_TARGET, SUBJECTS

TREND_FACTOR = {"Increasing": 0.35, "Steady": 0.0, "Decreasing": -0.35}
UNCOVERED_PENALTY = 12.0      # topics never studied sit below the subject average
SELF_ID = "YOU"

FEATURE_NOTES = {
    "avg_weekly_hours": "taken straight from your answer",
    "total_hours": "weekly hours × the weeks you studied",
    "study_consistency": "weeks studied ÷ 12, nudged by your focus rating",
    "active_weeks": "taken straight from your answer",
    "recent_4w_hours": "4 × weekly hours, adjusted for your recent trend",
    "hours_trend": "+0.35 if increasing, 0 if steady, −0.35 if decreasing",
    "focus_mean": "your focus rating, 1–5",
    "subject_balance": "how evenly your marks sit across subjects",
    "quiz_mean": "average of your recent test scores",
    "quiz_latest_mean": "average of your recent test scores",
    "quiz_best_mean": "recent test average plus 3, since a best score beats a mean",
    "quiz_trend": "half your study trend, applied to scores",
    "topics_attempted": "syllabus coverage × 30 topics",
    "topics_mastered": "topics your estimated mastery puts at or above the target",
    "weak_topic_count": "30 − topics mastered",
    "retry_rate": "taken straight from your answer",
}


@dataclass
class StudentInput:
    """Everything the intake form collects."""
    name: str = "My profile"
    subject_marks: dict = field(default_factory=lambda: {s: 65.0 for s in SUBJECTS})
    recent_test: dict = field(default_factory=lambda: {s: 65.0 for s in SUBJECTS})
    attendance: float = 80.0
    weekly_hours: float = 10.0
    active_weeks: int = 9
    focus: int = 3
    trend: str = "Steady"
    syllabus_coverage: float = 0.6
    retry_rate: float = 1.4
    target_mark: float = 75.0
    plan_hours: float = 10.0
    weeks_to_exam: int = 4
    study_days: list = field(default_factory=lambda: [0, 1, 2, 3, 4, 6])

    def to_dict(self) -> dict:
        return asdict(self)

    @staticmethod
    def from_dict(d: dict) -> "StudentInput":
        return StudentInput(**d)

    @property
    def average_mark(self) -> float:
        return float(np.mean(list(self.subject_marks.values())))


def estimate_mastery(inp: StudentInput, topics: pd.DataFrame) -> pd.DataFrame:
    """Estimate mastery of all 30 topics from the marks the student typed.

    Within each subject, the easier topics are assumed covered first. Covered
    topics are anchored on the recent test score; uncovered ones take an extra
    penalty and are flagged, so the app can say which numbers are inferred.
    """
    rows = []
    for subject in SUBJECTS:
        subject_topics = (topics[topics["subject"] == subject]
                          .sort_values(["difficulty", "topic_id"]))
        n_covered = int(round(inp.syllabus_coverage * len(subject_topics)))
        mark = float(inp.subject_marks.get(subject, 60.0))
        recent = float(inp.recent_test.get(subject, mark))
        # a recent test is the better evidence, the term mark is the anchor
        anchor = 0.6 * recent + 0.4 * mark
        for i, (_, t) in enumerate(subject_topics.iterrows()):
            covered = i < n_covered
            level = anchor - (t["difficulty"] - 3) * 4.5
            if not covered:
                level -= UNCOVERED_PENALTY
            rows.append({
                "student_id": SELF_ID, "topic_id": t["topic_id"], "subject": subject,
                "topic_name": t["topic_name"], "difficulty": int(t["difficulty"]),
                "est_hours": float(t["est_hours"]), "exam_weight": float(t["exam_weight"]),
                "mastery": round(float(np.clip(level, 0, 100)), 1),
                "attempts": 1 if covered else 0,
                "last_score": round(recent, 1) if covered else np.nan,
                "last_attempt": pd.NaT,
                "is_estimated": not covered,
                "covered": covered,
            })
    out = pd.DataFrame(rows)
    out["is_weak"] = out["mastery"] < MASTERY_TARGET
    out["gap"] = (MASTERY_TARGET - out["mastery"]).clip(lower=0).round(1)
    return out


def derive_features(inp: StudentInput, mastery: pd.DataFrame) -> pd.DataFrame:
    """Build the 16-feature vector the trained models expect."""
    marks = np.array(list(inp.subject_marks.values()), dtype=float)
    recent = np.array(list(inp.recent_test.values()), dtype=float)
    trend = TREND_FACTOR.get(inp.trend, 0.0)
    mastered = int((mastery["mastery"] >= MASTERY_TARGET).sum())
    consistency = np.clip(inp.active_weeks / HISTORY_WEEKS * (0.8 + 0.08 * inp.focus),
                          0.0, 1.0)
    balance = float(np.clip(1 - min(marks.std() / 50.0, 0.6), 0, 1))

    row = {
        "avg_weekly_hours": inp.weekly_hours,
        "total_hours": inp.weekly_hours * inp.active_weeks,
        "study_consistency": round(float(consistency), 3),
        "active_weeks": inp.active_weeks,
        "recent_4w_hours": round(inp.weekly_hours * 4 * (1 + trend * 0.5), 1),
        "hours_trend": trend,
        "focus_mean": float(inp.focus),
        "subject_balance": round(balance, 3),
        "quiz_mean": round(float(recent.mean()), 2),
        "quiz_latest_mean": round(float(recent.mean()), 2),
        "quiz_best_mean": round(float(min(recent.mean() + 3, 100)), 2),
        "quiz_trend": round(trend * 0.5, 3),
        "topics_attempted": int(round(inp.syllabus_coverage * len(mastery))),
        "topics_mastered": mastered,
        "weak_topic_count": int(len(mastery) - mastered),
        "retry_rate": float(inp.retry_rate),
        "attendance_pct": float(inp.attendance),
    }
    return pd.DataFrame([row], index=[SELF_ID])


def assess(inp: StudentInput, topics: pd.DataFrame, models: dict) -> dict:
    """Run the trained models over a typed-in profile."""
    from .features import BEHAVIOUR_FEATURES
    from .models import risk_band

    mastery = estimate_mastery(inp, topics)
    feats = derive_features(inp, mastery)
    x = feats[BEHAVIOUR_FEATURES].astype(float)

    risk_model = models["risk"]["behaviour"][0]
    score_model = models["score"][0]
    personas = models["personas"]

    proba = float(risk_model.predict_proba(x)[0, 1])
    projected = float(score_model.predict(x)[0])
    cluster = int(personas["kmeans"].predict(personas["scaler"].transform(x))[0])
    band, icon = risk_band(proba)
    names = {str(k): v for k, v in personas["names"].items()}

    overall = float((mastery["mastery"] * mastery["exam_weight"]).sum()
                    / mastery["exam_weight"].sum())
    return {
        "mastery": mastery,
        "features": feats,
        "risk_probability": round(proba, 4),
        "risk_band": band,
        "risk_icon": icon,
        "projected_mark": round(projected, 1),
        "persona": cluster,
        "persona_name": names.get(str(cluster), f"Persona {cluster}"),
        "overall_mastery": round(overall, 1),
        "weak_topics": int(mastery["is_weak"].sum()),
        "gap_to_target": round(inp.target_mark - projected, 1),
    }


def percentile(value: float, series: pd.Series) -> float:
    """Where a value sits in the 200-student reference cohort, 0-100."""
    s = series.dropna().to_numpy(dtype=float)
    if len(s) == 0:
        return 0.0
    return round(float((s < value).mean() * 100), 1)


def what_if(inp: StudentInput, topics: pd.DataFrame, models: dict,
            hours_range: np.ndarray) -> pd.DataFrame:
    """Projected mark across a sweep of weekly study hours, all else held fixed."""
    from .features import BEHAVIOUR_FEATURES
    rows = []
    for h in hours_range:
        trial = StudentInput.from_dict({**inp.to_dict(), "weekly_hours": float(h)})
        mastery = estimate_mastery(trial, topics)
        feats = derive_features(trial, mastery)[BEHAVIOUR_FEATURES].astype(float)
        rows.append({"weekly_hours": float(h),
                     "projected_mark": round(float(models["score"][0].predict(feats)[0]), 2),
                     "risk": round(float(models["risk"]["behaviour"][0]
                                         .predict_proba(feats)[0, 1]), 4)})
    return pd.DataFrame(rows)
