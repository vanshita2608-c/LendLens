"""
Trains the credit-risk model on observed repayment outcomes.

Run from the repository root against the 10,000-customer dataset:
    PYTHONPATH=backend:. python -m ml.training.train_models
"""
import json
import os
from typing import Any, Dict

import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from app.db.session import SessionLocal
from ml.training.feature_pipeline import DEFAULT_DPD, OUTCOME_WINDOW_DAYS, CreditFeaturePipeline

MODEL_VERSION = "v2.0.0-rf"
MODEL_PATH = "ml/artifacts/credit_model_v2.joblib"
METRICS_PATH = "ml/artifacts/model_metrics.json"
TRAIN_RATIO = 0.75
MIN_LABELLED_LOANS = 1000  # the small dev database cannot train a usable model


def _bootstrap_auc_ci(y, probs, n: int = 2000) -> list:
    """95% interval for ROC-AUC, so the holdout size is visible in the result."""
    rng = np.random.default_rng(42)
    y = np.asarray(y)
    scores = []
    for _ in range(n):
        idx = rng.integers(0, len(y), len(y))
        if 0 < y[idx].sum() < len(idx):
            scores.append(roc_auc_score(y[idx], probs[idx]))
    return [round(float(v), 4) for v in np.quantile(scores, [0.025, 0.975])]


def _fit_and_evaluate(name: str, classifier, X_train, X_test, y_train, y_test):
    pipeline = Pipeline([("scaler", StandardScaler()), ("classifier", classifier)])

    # Pick the cutoff on out-of-fold training predictions, never on the holdout.
    folds = StratifiedKFold(5, shuffle=True, random_state=42)
    oof = cross_val_predict(pipeline, X_train, y_train, cv=folds, method="predict_proba")[:, 1]
    fpr, tpr, cutoffs = roc_curve(y_train, oof)
    threshold = round(float(cutoffs[np.argmax(tpr - fpr)]), 2)

    pipeline.fit(X_train, y_train)
    probs = pipeline.predict_proba(X_test)[:, 1]
    flagged = (probs >= threshold).astype(int)
    tn, fp, fn, tp = (int(v) for v in confusion_matrix(y_test, flagged, labels=[0, 1]).ravel())
    metrics = {
        "model_name": name,
        "threshold": threshold,
        "roc_auc": round(float(roc_auc_score(y_test, probs)), 4),
        "roc_auc_ci_95": _bootstrap_auc_ci(y_test, probs),
        "cv_roc_auc": round(float(roc_auc_score(y_train, oof)), 4),
        "precision": round(float(precision_score(y_test, flagged, zero_division=0)), 4),
        "recall": round(float(recall_score(y_test, flagged)), 4),
        "false_positive_rate": round(fp / (fp + tn), 4),
        "f1_score": round(float(f1_score(y_test, flagged)), 4),
        "brier_score": round(float(brier_score_loss(y_test, probs)), 4),
        "confusion_matrix": {
            "true_negatives": tn, "false_positives": fp,
            "false_negatives": fn, "true_positives": tp,
        },
    }
    return pipeline, metrics, oof


def train_and_evaluate_models(save_artifacts: bool = True) -> Dict[str, Any]:
    db = SessionLocal()
    try:
        df = CreditFeaturePipeline.extract_dataset_from_db(db)
    finally:
        db.close()

    labelled = int(df["target_default"].notna().sum())
    if labelled < MIN_LABELLED_LOANS:
        raise SystemExit(
            f"Only {labelled} loans have an observed outcome; need {MIN_LABELLED_LOANS}. "
            "Seed the full dataset first: python -m data.generation.seed_data --count 10000"
        )
    X_train, X_test, y_train, y_test = CreditFeaturePipeline.temporal_train_test_split(df, TRAIN_RATIO)
    print(f"{len(X_train)} training loans, {len(X_test)} holdout loans.")

    _, lr_metrics, _ = _fit_and_evaluate(
        "Logistic Regression (Baseline)", LogisticRegression(max_iter=1000),
        X_train, X_test, y_train, y_test)
    # No class weighting: it would inflate every predicted probability of default.
    rf_pipeline, rf_metrics, rf_oof = _fit_and_evaluate(
        "Random Forest (Champion)",
        RandomForestClassifier(n_estimators=300, max_depth=4, min_samples_leaf=20, random_state=42),
        X_train, X_test, y_train, y_test)

    importances = sorted(
        ({"feature": col, "importance": round(float(imp), 4)} for col, imp in
         zip(CreditFeaturePipeline.FEATURE_COLUMNS, rf_pipeline.named_steps["classifier"].feature_importances_)),
        key=lambda x: x["importance"], reverse=True)

    results = {
        "version": MODEL_VERSION,
        "training_sample_size": len(X_train),
        "test_sample_size": len(X_test),
        "holdout_default_rate": round(float(y_test.mean()), 4),
        # First disbursal date in the holdout. Loans before it were seen in training.
        "holdout_start": df.loc[X_test.index, "disbursal_date"].min().isoformat(),
        "split_methodology": "Temporal Out-of-Time (75/25 by disbursal date)",
        "target_variable": f"{DEFAULT_DPD}+ days past due within {OUTCOME_WINDOW_DAYS} days of disbursal",
        "label_source": "Observed repayments on disbursed loans only",
        "baseline_model": lr_metrics,
        "champion_model": rf_metrics,
        "feature_importances": importances,
        "decision_threshold_tradeoff": {
            "recommended_operational_threshold": rf_metrics["threshold"],
            # Borrowers scoring below the safest quarter of training loans.
            "low_risk_cutoff": round(float(np.quantile(rf_oof, 0.25)), 2),
            "tradeoff_summary": (
                "The cutoff best separates defaulters from good payers on cross-validated training data. "
                "Lowering it catches more defaulters but flags more borrowers who would have repaid."
            ),
        },
    }

    if save_artifacts:
        os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
        joblib.dump(rf_pipeline, MODEL_PATH)
        with open(METRICS_PATH, "w") as f:
            json.dump(results, f, indent=2)
            f.write("\n")
        print(f"Saved {MODEL_PATH} and {METRICS_PATH}")
    return results


if __name__ == "__main__":
    print(json.dumps(train_and_evaluate_models(), indent=2))
