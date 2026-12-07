"""Estimate how well each student knows each topic.

A topic's mastery is a recency-weighted average of that student's quiz attempts
on it: the most recent attempt counts most, with the weight halving every
`MASTERY_HALFLIFE` attempts going back. Topics the student has never attempted
fall back to a prior drawn from their mark in that subject, discounted for the
topic's difficulty, and are flagged `is_estimated` so the app can say so rather
than presenting a guess as a measurement.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .config import MASTERY_HALFLIFE, MASTERY_TARGET


def topic_mastery(students: pd.DataFrame, topics: pd.DataFrame,
                  quizzes: pd.DataFrame) -> pd.DataFrame:
    """Return one row per (student, topic) with a 0-100 mastery estimate."""
    q = quizzes.copy()
    q["attempt_date"] = pd.to_datetime(q["attempt_date"])
    q = q.sort_values(["student_id", "topic_id", "attempt_date"])

    observed = {}
    for (sid, tid), g in q.groupby(["student_id", "topic_id"]):
        scores = g["score"].to_numpy(dtype=float)
        # weight 1 for the newest attempt, halving backwards
        age = np.arange(len(scores) - 1, -1, -1, dtype=float)
        w = 0.5 ** (age / MASTERY_HALFLIFE)
        observed[(sid, tid)] = {
            "mastery": float((scores * w).sum() / w.sum()),
            "attempts": len(scores),
            "last_score": float(scores[-1]),
            "last_attempt": g["attempt_date"].max().date(),
        }

    marks = students.set_index("student_id")
    rows = []
    for sid in marks.index:
        for _, t in topics.iterrows():
            key = (sid, t["topic_id"])
            if key in observed:
                o = observed[key]
                rows.append({
                    "student_id": sid, "topic_id": t["topic_id"],
                    "subject": t["subject"], "topic_name": t["topic_name"],
                    "difficulty": t["difficulty"], "est_hours": t["est_hours"],
                    "exam_weight": t["exam_weight"],
                    "mastery": round(o["mastery"], 1), "attempts": o["attempts"],
                    "last_score": o["last_score"], "last_attempt": o["last_attempt"],
                    "is_estimated": False,
                })
            else:
                prior = float(marks.loc[sid, t["subject"]]) - (t["difficulty"] - 3) * 4.5
                rows.append({
                    "student_id": sid, "topic_id": t["topic_id"],
                    "subject": t["subject"], "topic_name": t["topic_name"],
                    "difficulty": t["difficulty"], "est_hours": t["est_hours"],
                    "exam_weight": t["exam_weight"],
                    "mastery": round(float(np.clip(prior, 0, 100)), 1), "attempts": 0,
                    "last_score": np.nan, "last_attempt": pd.NaT,
                    "is_estimated": True,
                })
    out = pd.DataFrame(rows)
    out["is_weak"] = out["mastery"] < MASTERY_TARGET
    out["gap"] = (MASTERY_TARGET - out["mastery"]).clip(lower=0).round(1)
    return out


def subject_mastery(mastery: pd.DataFrame) -> pd.DataFrame:
    """Roll topic mastery up to subject level, weighted by exam weight."""
    def agg(g):
        w = g["exam_weight"].to_numpy(dtype=float)
        m = g["mastery"].to_numpy(dtype=float)
        return pd.Series({
            "mastery": round(float((m * w).sum() / w.sum()), 1),
            "weak_topics": int(g["is_weak"].sum()),
            "topics": len(g),
            "measured_topics": int((~g["is_estimated"]).sum()),
        })
    return (mastery.groupby(["student_id", "subject"], as_index=False)
            .apply(agg, include_groups=False).reset_index(drop=True))


def mastery_summary(mastery: pd.DataFrame, student_id: str) -> dict:
    g = mastery[mastery["student_id"] == student_id]
    weak = g[g["is_weak"]].sort_values("gap", ascending=False)
    return {
        "overall": round(float((g["mastery"] * g["exam_weight"]).sum()
                               / g["exam_weight"].sum()), 1),
        "weak_count": int(len(weak)),
        "measured": int((~g["is_estimated"]).sum()),
        "total": int(len(g)),
        "weakest": weak.head(5)[["subject", "topic_name", "mastery", "gap"]],
        "target": MASTERY_TARGET,
    }
