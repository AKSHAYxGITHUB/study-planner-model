"""Turn a mastery profile into a personalised, dated study plan.

The allocation is a transparent priority model rather than a black box, so a
student can be told exactly why a topic got the time it did:

    priority = exam_weight x mastery_gap x difficulty_factor x subject_weight

Available hours are split across topics in proportion to that priority, capped
so no single topic can swallow the whole plan, then laid out into study sessions
on real dates between today and the exam.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from .config import EXAM_DATE, MASTERY_TARGET, TODAY

SESSION_MIN = 45          # shortest useful block, minutes
SESSION_MAX = 90          # longest block before a break
MIN_TAIL = 20             # shortest top-up block at the end of a day
DEFAULT_STUDY_DAYS = [0, 1, 2, 3, 4, 6]      # Mon-Fri and Sunday
# Diminishing returns: each hour of focused study closes this share of the
# remaining gap to the target. Calibrated so ~8h on a topic at 40 reaches ~70.
GAIN_PER_HOUR = 0.14


def priority_table(mastery: pd.DataFrame, student_id: str,
                   subject_weights: dict[str, float] | None = None,
                   target_mastery: int = MASTERY_TARGET) -> pd.DataFrame:
    """Score every topic for how much it deserves study time."""
    g = mastery[mastery["student_id"] == student_id].copy()
    g["target"] = target_mastery
    g["gap"] = (target_mastery - g["mastery"]).clip(lower=0)
    g["difficulty_factor"] = 0.8 + 0.1 * g["difficulty"]
    sw = subject_weights or {}
    g["subject_weight"] = g["subject"].map(lambda s: sw.get(s, 1.0))
    g["priority"] = (g["exam_weight"] * (g["gap"] / 100.0)
                     * g["difficulty_factor"] * g["subject_weight"])
    return g.sort_values("priority", ascending=False).reset_index(drop=True)


def _reason(row: pd.Series) -> str:
    bits = []
    if row["mastery"] < 50:
        bits.append(f"mastery only {row['mastery']:.0f}")
    elif row["gap"] > 0:
        bits.append(f"{row['gap']:.0f} points below target")
    if row["difficulty"] >= 4:
        bits.append("high-difficulty topic")
    if row["exam_weight"] >= 0.19:
        bits.append("heavily weighted in the exam")
    if row["is_estimated"]:
        bits.append("never attempted - estimated from subject mark")
    elif row["attempts"] >= 3:
        bits.append(f"{int(row['attempts'])} attempts already")
    return "; ".join(bits).capitalize() if bits else "Light revision to hold the level"


def allocate_hours(priorities: pd.DataFrame, weekly_hours: float, weeks: int,
                   max_share: float = 0.22) -> pd.DataFrame:
    """Split the available hours over topics in proportion to priority."""
    plan = priorities[priorities["priority"] > 0].copy()
    total_hours = weekly_hours * weeks
    if plan.empty or total_hours <= 0:
        return plan.assign(allocated_hours=[], sessions=[], reason=[])

    share = plan["priority"] / plan["priority"].sum()
    share = share.clip(upper=max_share)
    share = share / share.sum()
    hours = (share * total_hours).round(2)

    # drop slivers that would not fill one session, then redistribute
    min_hours = SESSION_MIN / 60.0
    keep = hours >= min_hours
    if keep.any():
        plan, hours = plan[keep], hours[keep]
        hours = (hours / hours.sum() * total_hours).round(2)
    plan["allocated_hours"] = hours.to_numpy()
    plan["sessions"] = np.ceil(plan["allocated_hours"] * 60 / SESSION_MAX).astype(int)
    plan["projected_mastery"] = (
        plan["mastery"] + (plan["target"] - plan["mastery"])
        * (1 - np.exp(-GAIN_PER_HOUR * plan["allocated_hours"]))).round(1)
    plan["reason"] = plan.apply(_reason, axis=1)
    return plan.reset_index(drop=True)


def build_schedule(plan: pd.DataFrame, weekly_hours: float, weeks: int,
                   study_days: list[int] | None = None,
                   start: str = TODAY) -> pd.DataFrame:
    """Lay the allocated hours out onto dated study sessions."""
    if plan.empty:
        return pd.DataFrame(columns=["date", "weekday", "subject", "topic_name",
                                     "minutes", "block"])
    days = study_days or DEFAULT_STUDY_DAYS
    start_date = pd.Timestamp(start) + pd.Timedelta(days=1)
    dates = [d for d in pd.date_range(start_date, periods=weeks * 7)
             if d.weekday() in days]
    if not dates:
        return pd.DataFrame(columns=["date", "weekday", "subject", "topic_name",
                                     "minutes", "block"])
    daily_cap = (weekly_hours * 60) / max(len(days), 1)

    # work queue of minutes still owed per topic, highest priority first
    queue = [[r["topic_id"], r["subject"], r["topic_name"],
              int(round(r["allocated_hours"] * 60))] for _, r in plan.iterrows()]

    rows, qi = [], 0
    for d in dates:
        used = 0.0
        while qi < len(queue) and used < daily_cap:
            topic_id, subject, topic_name, remaining = queue[qi]
            room = daily_cap - used
            block = min(SESSION_MAX, remaining, room)
            if block < SESSION_MIN:
                # a short block is fine as a top-up at the end of a day, but
                # anything under MIN_TAIL is not worth sitting down for
                if remaining > room and room < MIN_TAIL:
                    break
                block = min(remaining, room)
            block = int(round(block))
            rows.append({"date": d.date(), "weekday": d.strftime("%a"),
                         "subject": subject, "topic_id": topic_id,
                         "topic_name": topic_name, "minutes": block,
                         "hours": round(block / 60, 2)})
            queue[qi][3] -= block
            used += block
            if queue[qi][3] <= 0:
                qi += 1
        if qi >= len(queue):
            break
    return pd.DataFrame(rows)


def plan_summary(plan: pd.DataFrame, schedule: pd.DataFrame,
                 weekly_hours: float, weeks: int) -> dict:
    if plan.empty:
        return {"topics": 0, "hours": 0.0, "sessions": 0, "lift": 0.0,
                "scheduled_hours": 0.0, "unscheduled_hours": 0.0}
    scheduled = float(schedule["hours"].sum()) if not schedule.empty else 0.0
    lift = float((plan["projected_mastery"] - plan["mastery"]).mean())
    return {
        "topics": int(len(plan)),
        "hours": round(float(plan["allocated_hours"].sum()), 1),
        "sessions": int(len(schedule)),
        "lift": round(lift, 1),
        "scheduled_hours": round(scheduled, 1),
        "unscheduled_hours": round(max(0.0, plan["allocated_hours"].sum() - scheduled), 1),
        "weekly_hours": weekly_hours,
        "weeks": weeks,
    }


def weeks_until_exam(today: str = TODAY, exam: str = EXAM_DATE) -> int:
    delta = (pd.Timestamp(exam) - pd.Timestamp(today)).days
    return max(1, math.ceil(delta / 7))


def make_plan(mastery: pd.DataFrame, student_id: str, weekly_hours: float,
              weeks: int | None = None, target_mastery: int = MASTERY_TARGET,
              subject_weights: dict[str, float] | None = None,
              study_days: list[int] | None = None):
    """Convenience wrapper: priorities -> allocation -> dated schedule."""
    weeks = weeks or weeks_until_exam()
    pri = priority_table(mastery, student_id, subject_weights, target_mastery)
    plan = allocate_hours(pri, weekly_hours, weeks)
    schedule = build_schedule(plan, weekly_hours, weeks, study_days)
    return plan, schedule, plan_summary(plan, schedule, weekly_hours, weeks)
