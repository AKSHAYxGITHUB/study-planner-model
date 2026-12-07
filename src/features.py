"""Turn the raw behaviour tables into one feature row per student.

Features are deliberately split into two blocks:

    BEHAVIOUR_FEATURES  what the student actually did - study time, consistency,
                        quiz scores and their trend
    attendance_pct      kept separate, because in this dataset attendance alone
                        correlates with the outcome at r = 0.995 and would mask
                        everything else

`models.py` trains one model on each block so the two can be compared honestly.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .config import HISTORY_WEEKS, MASTERY_TARGET, SUBJECTS

BEHAVIOUR_FEATURES = [
    "avg_weekly_hours", "total_hours", "study_consistency", "active_weeks",
    "recent_4w_hours", "hours_trend", "focus_mean", "subject_balance",
    "quiz_mean", "quiz_latest_mean", "quiz_best_mean", "quiz_trend",
    "topics_attempted", "topics_mastered", "weak_topic_count", "retry_rate",
]
ALL_FEATURES = BEHAVIOUR_FEATURES + ["attendance_pct"]


def _slope(y: np.ndarray) -> float:
    """Least-squares slope of y against its own index; 0 if under two points."""
    if len(y) < 2:
        return 0.0
    x = np.arange(len(y), dtype=float)
    return float(np.polyfit(x, y, 1)[0])


def _entropy_balance(shares: np.ndarray) -> float:
    """1.0 when study time is spread evenly over subjects, 0.0 when it is not."""
    shares = shares[shares > 0]
    if len(shares) < 2:
        return 0.0
    p = shares / shares.sum()
    return float(-(p * np.log(p)).sum() / np.log(len(SUBJECTS)))


def study_features(sessions: pd.DataFrame) -> pd.DataFrame:
    """Per-student aggregates of the weekly study sessions."""
    weekly = (sessions.groupby(["student_id", "week"])["minutes"].sum()
              .unstack(fill_value=0)
              .reindex(columns=range(1, HISTORY_WEEKS + 1), fill_value=0) / 60.0)
    rows = []
    by_subject = (sessions.groupby(["student_id", "subject"])["minutes"].sum()
                  .unstack(fill_value=0).reindex(columns=SUBJECTS, fill_value=0))
    focus = sessions.groupby("student_id")["focus_score"].mean()
    for sid, hours in weekly.iterrows():
        h = hours.to_numpy(dtype=float)
        mean_h = h.mean()
        rows.append({
            "student_id": sid,
            "avg_weekly_hours": round(mean_h, 2),
            "total_hours": round(h.sum(), 1),
            # consistency: 1 - coefficient of variation, floored at 0
            "study_consistency": round(max(0.0, 1 - (h.std() / mean_h)) if mean_h else 0.0, 3),
            "active_weeks": int((h > 0.25).sum()),
            "recent_4w_hours": round(h[-4:].sum(), 1),
            "hours_trend": round(_slope(h), 3),
            "focus_mean": round(float(focus.get(sid, 0.0)), 2),
            "subject_balance": round(_entropy_balance(by_subject.loc[sid].to_numpy(float)), 3),
        })
    return pd.DataFrame(rows).set_index("student_id")


def quiz_features(quizzes: pd.DataFrame) -> pd.DataFrame:
    """Per-student aggregates of topic quiz attempts."""
    q = quizzes.copy()
    q["attempt_date"] = pd.to_datetime(q["attempt_date"])
    rows = []
    for sid, g in q.groupby("student_id"):
        latest = g.sort_values("attempt_date").groupby("topic_id").tail(1)
        best = g.groupby("topic_id")["score"].max()
        chrono = g.sort_values("attempt_date")["score"].to_numpy(dtype=float)
        rows.append({
            "student_id": sid,
            "quiz_mean": round(float(g["score"].mean()), 2),
            "quiz_latest_mean": round(float(latest["score"].mean()), 2),
            "quiz_best_mean": round(float(best.mean()), 2),
            "quiz_trend": round(_slope(chrono), 3),
            "topics_attempted": int(g["topic_id"].nunique()),
            "topics_mastered": int((best >= MASTERY_TARGET).sum()),
            "weak_topic_count": int((best < MASTERY_TARGET).sum()),
            "retry_rate": round(float(len(g) / g["topic_id"].nunique()), 3),
        })
    return pd.DataFrame(rows).set_index("student_id")


def build_features(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """One row per student: features, plus the two modelling targets."""
    students = tables["students"].set_index("student_id")
    feats = (study_features(tables["study_sessions"])
             .join(quiz_features(tables["quiz_attempts"]), how="outer"))
    feats = feats.reindex(students.index).fillna(0.0)
    out = feats.join(students[["attendance_pct", "average_mark", "status",
                               "is_at_risk", "performance_category", "student_name",
                               "department", "gender"]])
    return out


def feature_matrix(df: pd.DataFrame, include_attendance: bool) -> tuple[pd.DataFrame, list[str]]:
    cols = ALL_FEATURES if include_attendance else BEHAVIOUR_FEATURES
    return df[cols].astype(float), cols
