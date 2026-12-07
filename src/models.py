"""Train and evaluate the scikit-learn models behind the analyzer.

Three models, all classical and fully offline:

    risk        binary classifier - will this student fail?  Trained twice, once
                on behaviour only and once with attendance added, so the report
                can show what attendance is doing to the numbers.
    score       regressor - projected final average mark, used for the gap to a
                student's target grade.
    personas    KMeans over behaviour features, k chosen by silhouette score,
                to describe the kinds of learner in the cohort.

Everything is scored with stratified cross-validation plus a held-out test split,
and the metrics land in artifacts/metrics.json for the Model Report page.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.ensemble import GradientBoostingClassifier, GradientBoostingRegressor
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score,
                             mean_absolute_error, precision_score, r2_score,
                             recall_score, roc_auc_score, silhouette_score)
from sklearn.model_selection import StratifiedKFold, cross_val_predict, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from .config import ARTIFACTS, SEED
from .features import BEHAVIOUR_FEATURES, feature_matrix

PERSONA_K_RANGE = range(3, 7)


@dataclass
class ClassifierReport:
    name: str
    features: list[str]
    cv_accuracy: float
    cv_precision: float
    cv_recall: float
    cv_f1: float
    cv_roc_auc: float
    test_accuracy: float
    test_roc_auc: float
    confusion: list[list[int]]
    importance: dict[str, float] = field(default_factory=dict)


def _fit_classifier(X: pd.DataFrame, y: np.ndarray, name: str,
                    cols: list[str]) -> tuple[Pipeline, ClassifierReport]:
    model = Pipeline([
        ("scale", StandardScaler()),
        ("clf", GradientBoostingClassifier(random_state=SEED, n_estimators=180,
                                           max_depth=3, learning_rate=0.06)),
    ])
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
    pred = cross_val_predict(model, X, y, cv=cv)
    proba = cross_val_predict(model, X, y, cv=cv, method="predict_proba")[:, 1]

    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.25,
                                              stratify=y, random_state=SEED)
    model.fit(X_tr, y_tr)
    te_pred = model.predict(X_te)
    te_proba = model.predict_proba(X_te)[:, 1]

    imp = permutation_importance(model, X_te, y_te, n_repeats=20,
                                 random_state=SEED, scoring="roc_auc")
    importance = {c: round(float(v), 4)
                  for c, v in sorted(zip(cols, imp.importances_mean),
                                     key=lambda t: -t[1])}

    report = ClassifierReport(
        name=name, features=cols,
        cv_accuracy=round(float(accuracy_score(y, pred)), 4),
        cv_precision=round(float(precision_score(y, pred, zero_division=0)), 4),
        cv_recall=round(float(recall_score(y, pred, zero_division=0)), 4),
        cv_f1=round(float(f1_score(y, pred, zero_division=0)), 4),
        cv_roc_auc=round(float(roc_auc_score(y, proba)), 4),
        test_accuracy=round(float(accuracy_score(y_te, te_pred)), 4),
        test_roc_auc=round(float(roc_auc_score(y_te, te_proba)), 4),
        confusion=confusion_matrix(y_te, te_pred).tolist(),
        importance=importance)

    model.fit(X, y)          # refit on everything for use in the app
    return model, report


def train_risk_models(df: pd.DataFrame):
    y = df["is_at_risk"].to_numpy(dtype=int)
    X_b, cols_b = feature_matrix(df, include_attendance=False)
    X_a, cols_a = feature_matrix(df, include_attendance=True)
    m_b, r_b = _fit_classifier(X_b, y, "Behaviour only", cols_b)
    m_a, r_a = _fit_classifier(X_a, y, "Behaviour + attendance", cols_a)
    return {"behaviour": (m_b, r_b), "with_attendance": (m_a, r_a)}


def train_score_model(df: pd.DataFrame):
    """Regress the final average mark on behaviour alone."""
    X, cols = feature_matrix(df, include_attendance=False)
    y = df["average_mark"].to_numpy(dtype=float)
    model = Pipeline([
        ("scale", StandardScaler()),
        ("reg", GradientBoostingRegressor(random_state=SEED, n_estimators=250,
                                          max_depth=3, learning_rate=0.06)),
    ])
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.25, random_state=SEED)
    model.fit(X_tr, y_tr)
    pred = model.predict(X_te)
    report = {
        "features": cols,
        "test_r2": round(float(r2_score(y_te, pred)), 4),
        "test_mae": round(float(mean_absolute_error(y_te, pred)), 3),
        "test_rmse": round(float(np.sqrt(((y_te - pred) ** 2).mean())), 3),
        "target_mean": round(float(y.mean()), 2),
    }
    model.fit(X, y)
    return model, report


def train_personas(df: pd.DataFrame):
    """KMeans over behaviour features; k picked by silhouette score."""
    X, cols = feature_matrix(df, include_attendance=False)
    scaler = StandardScaler().fit(X)
    Xs = scaler.transform(X)
    scores = {}
    best_k, best_score, best_model = None, -1.0, None
    for k in PERSONA_K_RANGE:
        km = KMeans(n_clusters=k, random_state=SEED, n_init=20).fit(Xs)
        sil = float(silhouette_score(Xs, km.labels_))
        scores[k] = round(sil, 4)
        if sil > best_score:
            best_k, best_score, best_model = k, sil, km
    labels = best_model.predict(Xs)
    profile = (df.assign(persona=labels)
               .groupby("persona")[BEHAVIOUR_FEATURES + ["average_mark", "is_at_risk"]]
               .mean().round(2))
    names = _name_personas(profile)
    return ({"scaler": scaler, "kmeans": best_model, "names": names},
            {"k": best_k, "silhouette": round(best_score, 4), "by_k": scores,
             "profile": profile.to_dict(orient="index"), "names": names},
            labels)


LADDER = ["Consistent high achievers", "Strong but inconsistent", "Steady improvers",
          "Middle of the pack", "Light-touch studiers", "Disengaged, needs intervention"]


def _name_personas(profile: pd.DataFrame) -> dict[int, str]:
    """Label each cluster by where it ranks on recent quiz performance.

    Ranking gives one name per cluster by construction, so labels can never
    collide the way free-form rules can.
    """
    order = profile["quiz_latest_mean"].sort_values(ascending=False).index.tolist()
    k = len(order)
    # spread the ladder evenly so the top and bottom names are always used
    picks = [LADDER[round(i * (len(LADDER) - 1) / max(k - 1, 1))] for i in range(k)]
    return {int(cluster): picks[i] for i, cluster in enumerate(order)}


def risk_band(probability: float) -> tuple[str, str]:
    """Map a failure probability onto a label plus the icon that must accompany
    it, so the status colour is never carrying the meaning on its own."""
    if probability >= 0.50:
        return "At risk", "▲"
    if probability >= 0.25:
        return "Borderline", "●"
    return "On track", "✔"


def train_all(df: pd.DataFrame) -> dict:
    risk = train_risk_models(df)
    score_model, score_report = train_score_model(df)
    persona_bundle, persona_report, labels = train_personas(df)
    metrics = {
        "risk": {k: asdict(v[1]) for k, v in risk.items()},
        "score": score_report,
        "personas": persona_report,
        "n_students": int(len(df)),
        "n_at_risk": int(df["is_at_risk"].sum()),
    }
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    (ARTIFACTS / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return {"risk": risk, "score": (score_model, score_report),
            "personas": persona_bundle, "persona_labels": labels, "metrics": metrics}
