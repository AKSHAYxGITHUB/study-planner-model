"""Build the extended study-planner dataset from the 200-student source file.

The source workbook only records outcomes (attendance and five subject marks).
A study planner needs behaviour over time, so this module synthesises three
companion tables around each real student:

    topics.csv          30 topics across the five subjects, with difficulty,
                        estimated hours and exam weight
    study_sessions.csv  12 weeks of per-subject study sessions
    quiz_attempts.csv   repeated topic quizzes, scored 0-100

Everything is driven by one seeded RNG, so the dataset is reproducible.

A note on the source data: attendance and average mark correlate at r = 0.995,
which is a property of how the source file was generated rather than a finding.
To keep the modelling honest, the behavioural tables here are driven by a latent
`engagement` score that is only loosely tied to attendance (rho about 0.8), so a
model trained on behaviour alone has to do real work.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .config import (DATA_GEN, HISTORY_WEEKS, SEED, SOURCE_SHEET, SOURCE_XLSX,
                     SUBJECTS, TODAY)

# ---------------------------------------------------------------- topic catalog
TOPIC_CATALOG = {
    "Mathematics": [
        ("Linear Algebra", 4, 10), ("Calculus I", 3, 9), ("Probability", 4, 8),
        ("Discrete Mathematics", 3, 7), ("Differential Equations", 5, 11),
        ("Numerical Methods", 4, 8),
    ],
    "Physics": [
        ("Classical Mechanics", 4, 10), ("Thermodynamics", 3, 8),
        ("Waves and Optics", 3, 7), ("Electromagnetism", 5, 12),
        ("Modern Physics", 4, 9), ("Semiconductor Physics", 4, 8),
    ],
    "Chemistry": [
        ("Atomic Structure", 2, 6), ("Chemical Bonding", 3, 8),
        ("Thermochemistry", 4, 9), ("Organic Reactions", 5, 12),
        ("Electrochemistry", 4, 9), ("Polymer Chemistry", 3, 7),
    ],
    "Computer Science": [
        ("Programming Fundamentals", 2, 6), ("Data Structures", 4, 11),
        ("Algorithm Design", 5, 12), ("Database Systems", 3, 9),
        ("Operating Systems", 4, 10), ("Computer Networks", 4, 9),
    ],
    "English": [
        ("Grammar and Syntax", 2, 5), ("Reading Comprehension", 2, 5),
        ("Academic Writing", 3, 8), ("Technical Communication", 3, 7),
        ("Presentation Skills", 2, 6), ("Critical Analysis", 4, 8),
    ],
}


def load_students() -> pd.DataFrame:
    """Read the original workbook and normalise its column names."""
    df = pd.read_excel(SOURCE_XLSX, sheet_name=SOURCE_SHEET)
    df = df.rename(columns={
        "Student ID": "student_id", "Student Name": "student_name", "Age": "age",
        "Gender": "gender", "Department": "department",
        "Attendance Rate (%)": "attendance_pct", "Total Marks": "total_marks",
        "Average Mark": "average_mark", "Grade": "grade", "Status": "status",
        "Performance Category": "performance_category"})
    df["is_at_risk"] = (df["status"] == "Fail").astype(int)
    return df


def build_topics() -> pd.DataFrame:
    """Flatten the catalog into a table and give each subject exam weights."""
    rows = []
    for subject, topics in TOPIC_CATALOG.items():
        total_hours = sum(h for _, _, h in topics)
        for i, (name, difficulty, est_hours) in enumerate(topics, start=1):
            rows.append({
                "topic_id": f"{subject[:2].upper()}{i:02d}",
                "subject": subject,
                "topic_name": name,
                "difficulty": difficulty,
                "est_hours": est_hours,
                # weight inside its own subject, so weights sum to 1 per subject
                "exam_weight": round(est_hours / total_hours, 4),
            })
    return pd.DataFrame(rows)


def _engagement(students: pd.DataFrame, rng: np.random.Generator) -> np.ndarray:
    """Latent willingness to study: tied to attendance but deliberately noisy."""
    base = students["attendance_pct"].to_numpy() / 100.0
    noisy = base + rng.normal(0, 0.11, len(students))
    return np.clip(noisy, 0.12, 1.0)


def build_study_sessions(students: pd.DataFrame, engagement: np.ndarray,
                         rng: np.random.Generator) -> pd.DataFrame:
    """One row per student, per week, per subject actually studied."""
    today = pd.Timestamp(TODAY)
    week_starts = [today - pd.Timedelta(weeks=HISTORY_WEEKS - w) for w in range(HISTORY_WEEKS)]
    rows = []
    for idx, (_, stu) in enumerate(students.iterrows()):
        eng = engagement[idx]
        # weekly budget in hours, drifting slightly upward as exams approach
        base_hours = 2.0 + 17.0 * eng
        # less engaged students are also less consistent week to week
        volatility = 0.45 - 0.28 * eng
        subject_marks = np.array([stu[s] for s in SUBJECTS], dtype=float)
        # students spend a little more time on subjects they are weak in,
        # but only if they are engaged enough to notice
        deficit = np.clip(70 - subject_marks, 0, None) + 8
        even = np.ones(len(SUBJECTS))
        pref = eng * deficit / deficit.sum() + (1 - eng) * even / even.sum()
        for w, start in enumerate(week_starts):
            ramp = 1.0 + 0.035 * w
            hours = max(0.0, rng.normal(base_hours * ramp, base_hours * volatility))
            if rng.random() < 0.10 * (1 - eng):      # an occasional skipped week
                hours = 0.0
            if hours <= 0.1:
                continue
            split = rng.dirichlet(pref * 9.0) * hours
            for s_i, subject in enumerate(SUBJECTS):
                mins = int(round(split[s_i] * 60))
                if mins < 15:
                    continue
                day_offset = int(rng.integers(0, 7))
                rows.append({
                    "student_id": stu["student_id"],
                    "week": w + 1,
                    "week_start": (start + pd.Timedelta(days=day_offset)).date(),
                    "subject": subject,
                    "minutes": mins,
                    # self-reported focus, 1-5, better for engaged students
                    "focus_score": int(np.clip(round(rng.normal(2.2 + 2.4 * eng, 0.7)), 1, 5)),
                })
    return pd.DataFrame(rows)


def build_quiz_attempts(students: pd.DataFrame, topics: pd.DataFrame,
                        engagement: np.ndarray, rng: np.random.Generator) -> pd.DataFrame:
    """Repeated topic quizzes; scores improve with engagement and attempts."""
    today = pd.Timestamp(TODAY)
    rows = []
    for idx, (_, stu) in enumerate(students.iterrows()):
        eng = engagement[idx]
        # Some people test better than they finish, and some worse. This offset
        # is constant for a student, so it does NOT average out across topics -
        # without it, mean quiz score would reproduce the final mark exactly and
        # every model would score a meaningless 1.00.
        test_bias = rng.normal(0, 12)
        for _, topic in topics.iterrows():
            # engaged students cover more of the syllabus
            if rng.random() > 0.35 + 0.6 * eng:
                continue
            subject_mark = float(stu[topic["subject"]])
            # harder topics sit below the student's subject average
            difficulty_drag = (topic["difficulty"] - 3) * 4.5
            start_level = (subject_mark - difficulty_drag + test_bias
                           + rng.normal(0, 10))
            n_attempts = int(rng.integers(1, 4)) if eng > 0.5 else int(rng.integers(1, 3))
            for k in range(n_attempts):
                gain = k * (4 + 9 * eng)          # retrying helps engaged students more
                score = np.clip(start_level + gain + rng.normal(0, 7), 0, 100)
                days_ago = int(rng.integers(1, HISTORY_WEEKS * 7)) - k * 5
                rows.append({
                    "student_id": stu["student_id"],
                    "topic_id": topic["topic_id"],
                    "subject": topic["subject"],
                    "attempt_no": k + 1,
                    "attempt_date": (today - pd.Timedelta(days=max(days_ago, 1))).date(),
                    "score": round(float(score), 1),
                })
    df = pd.DataFrame(rows)
    return df.sort_values(["student_id", "topic_id", "attempt_no"]).reset_index(drop=True)


def generate(write: bool = True) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(SEED)
    students = load_students()
    topics = build_topics()
    engagement = _engagement(students, rng)
    students = students.assign(engagement=np.round(engagement, 4))
    sessions = build_study_sessions(students, engagement, rng)
    quizzes = build_quiz_attempts(students, topics, engagement, rng)

    tables = {"students": students, "topics": topics,
              "study_sessions": sessions, "quiz_attempts": quizzes}
    if write:
        DATA_GEN.mkdir(parents=True, exist_ok=True)
        for name, df in tables.items():
            df.to_csv(DATA_GEN / f"{name}.csv", index=False)
    return tables


def load_tables() -> dict[str, pd.DataFrame]:
    """Read the generated tables, building them first if they are missing."""
    needed = ["students", "topics", "study_sessions", "quiz_attempts"]
    if not all((DATA_GEN / f"{n}.csv").exists() for n in needed):
        return generate()
    return {n: pd.read_csv(DATA_GEN / f"{n}.csv") for n in needed}


if __name__ == "__main__":
    t = generate()
    for name, df in t.items():
        print(f"{name:<16} {len(df):>6} rows   {list(df.columns)}")
