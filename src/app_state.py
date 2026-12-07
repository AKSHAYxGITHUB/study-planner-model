"""Cached accessors that the Streamlit pages share.

Everything expensive happens once per session: the dataset is generated if it is
missing, the models are trained once and cached to artifacts/models.joblib, and
per-student predictions are computed in a single pass.
"""
from __future__ import annotations

import json

import joblib
import pandas as pd
import streamlit as st

from . import models as M
from .config import ARTIFACTS, SUBJECTS
from .data_gen import load_tables
from .features import build_features, feature_matrix
from .mastery import subject_mastery, topic_mastery
from .viz import style

MODEL_FILE = ARTIFACTS / "models.joblib"
METRICS_FILE = ARTIFACTS / "metrics.json"


@st.cache_data(show_spinner="Loading the student dataset...")
def get_tables() -> dict[str, pd.DataFrame]:
    return load_tables()


@st.cache_data(show_spinner=False)
def get_features() -> pd.DataFrame:
    return build_features(get_tables())


@st.cache_data(show_spinner="Scoring topic mastery...")
def get_mastery() -> pd.DataFrame:
    t = get_tables()
    return topic_mastery(t["students"], t["topics"], t["quiz_attempts"])


@st.cache_data(show_spinner=False)
def get_subject_mastery() -> pd.DataFrame:
    return subject_mastery(get_mastery())


@st.cache_resource(show_spinner="Training the models...")
def get_models() -> dict:
    """Load trained models, or train and persist them on first run."""
    df = get_features()
    if MODEL_FILE.exists() and METRICS_FILE.exists():
        try:
            bundle = joblib.load(MODEL_FILE)
            bundle["metrics"] = json.loads(METRICS_FILE.read_text(encoding="utf-8"))
            return bundle
        except Exception:        # a stale artifact just means retrain
            pass
    bundle = M.train_all(df)
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, MODEL_FILE)
    return bundle


@st.cache_data(show_spinner=False)
def get_predictions() -> pd.DataFrame:
    """Risk probability, projected mark and persona for every student."""
    df = get_features()
    bundle = get_models()
    risk_model = bundle["risk"]["behaviour"][0]
    score_model = bundle["score"][0]
    personas = bundle["personas"]

    x_b, _ = feature_matrix(df, include_attendance=False)
    proba = risk_model.predict_proba(x_b)[:, 1]
    projected = score_model.predict(x_b)
    labels = personas["kmeans"].predict(personas["scaler"].transform(x_b))

    bands = [M.risk_band(p) for p in proba]
    out = pd.DataFrame({
        "student_id": df.index,
        "risk_probability": proba.round(4),
        "risk_band": [b[0] for b in bands],
        "risk_icon": [b[1] for b in bands],
        "projected_mark": projected.round(1),
        "persona": labels,
        "persona_name": [personas["names"][int(c)] for c in labels],
    }).set_index("student_id")
    return df.join(out)


def student_options() -> list[str]:
    df = get_predictions()
    return [f"{sid} - {df.loc[sid, 'student_name']}" for sid in df.index]


def parse_student(option: str) -> str:
    return option.split(" - ")[0]


@st.cache_data(show_spinner=False)
def weekly_study(student_id: str) -> pd.DataFrame:
    s = get_tables()["study_sessions"]
    g = s[s["student_id"] == student_id]
    out = (g.groupby("week", as_index=False)["minutes"].sum()
           .assign(hours=lambda d: (d["minutes"] / 60).round(2)))
    return out


@st.cache_data(show_spinner=False)
def weekly_study_by_subject(student_id: str) -> pd.DataFrame:
    s = get_tables()["study_sessions"]
    g = s[s["student_id"] == student_id]
    out = (g.groupby(["week", "subject"], as_index=False)["minutes"].sum()
           .assign(hours=lambda d: (d["minutes"] / 60).round(2)))
    full = pd.MultiIndex.from_product(
        [sorted(out["week"].unique()), SUBJECTS], names=["week", "subject"])
    return (out.set_index(["week", "subject"]).reindex(full, fill_value=0)
            .reset_index()[["week", "subject", "hours"]])


@st.cache_data(show_spinner=False)
def quiz_history(student_id: str) -> pd.DataFrame:
    q = get_tables()["quiz_attempts"]
    g = q[q["student_id"] == student_id].copy()
    g["attempt_date"] = pd.to_datetime(g["attempt_date"])
    return g.sort_values("attempt_date")


def render(chart) -> None:
    """Draw an Altair chart with our own styling.

    theme=None matters: Streamlit otherwise repaints Altair charts with its own
    palette, which would undo the validated colour assignment in viz.py.
    """
    st.altair_chart(style(chart), theme=None, width="stretch")


def kpi_row(items: list[tuple[str, str, str]]) -> None:
    """Render a row of stat tiles. Each item is (label, value, caption)."""
    cols = st.columns(len(items))
    for c, (label, value, caption) in zip(cols, items):
        with c:
            st.markdown(
                f"<div style='border:1px solid rgba(11,11,11,.10);border-radius:10px;"
                f"padding:14px 16px;background:#fff'>"
                f"<div style='font-size:12px;color:#898781;font-weight:600;"
                f"letter-spacing:.03em;text-transform:uppercase'>{label}</div>"
                f"<div style='font-size:28px;font-weight:700;color:#0b0b0b;"
                f"line-height:1.25'>{value}</div>"
                f"<div style='font-size:12px;color:#52514e'>{caption}</div></div>",
                unsafe_allow_html=True)
