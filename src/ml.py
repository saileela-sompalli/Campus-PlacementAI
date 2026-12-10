"""Leakage-aware placement classification and salary regression."""
from __future__ import annotations

import json
import hashlib
import math
import pickle
import shutil
from datetime import datetime, timezone
from uuid import uuid4
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression, LinearRegression
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score, mean_absolute_error,
                             mean_squared_error, precision_score, recall_score, r2_score, roc_auc_score,
                             average_precision_score, precision_recall_curve)
from sklearn.model_selection import GridSearchCV, StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier

TARGET = "placed"
DROP = {"student_id", "student_name", "placed", "company_type", "job_role", "salary_lpa"}
SALARY_DROP = {"student_id", "student_name", "placed", "company_type", "job_role", "salary_lpa"}


def _register_model_version(folder: Path, kind: str, model_name: str) -> dict:
    artifact = folder / f"{kind}_model.pkl"
    digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
    trained_at = datetime.now(timezone.utc).isoformat()
    version = datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + uuid4().hex[:6]
    version_dir = folder / "versions"; version_dir.mkdir(parents=True, exist_ok=True)
    version_path = version_dir / f"{kind}_{version}.pkl"
    shutil.copy2(artifact, version_path)
    manifest_path = folder / "model_versions.json"
    history = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else []
    record = {"version": version, "kind": kind, "model": model_name,
              "artifact": str(version_path.relative_to(folder)), "sha256": digest, "trained_at": trained_at}
    history.append(record)
    manifest_path.write_text(json.dumps(history, indent=2), encoding="utf-8")
    return record


def _attach_version_evaluation(folder: Path, version: dict, metrics: dict):
    manifest=folder/"model_versions.json"
    history=json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else []
    for item in history:
        if item.get("version")==version.get("version"):
            item["evaluation"]=metrics
            version["evaluation"]=metrics
            break
    manifest.write_text(json.dumps(history,indent=2),encoding="utf-8")


def _features(rows, excluded):
    keys = [k for k in rows[0] if k not in excluded]
    cat = [k for k in keys if k in {"branch", "college_tier"} or
           (isinstance(rows[0][k], str) and not _is_number(rows[0][k]))]
    numeric = [k for k in keys if k not in cat]
    return keys, cat, numeric


def _is_number(x):
    try:
        float(x)
        return True
    except (ValueError, TypeError):
        return False


def _matrix(rows, keys):
    return pd.DataFrame([{k: (str(r[k]) if k in {"branch", "college_tier"} or not _is_number(r[k]) else float(r[k]))
                          for k in keys} for r in rows], columns=keys)


def _pipeline(cat, numeric, estimator, scale=False):
    num_steps = [("imputer", SimpleImputer(strategy="median"))]
    if scale:
        num_steps.append(("scale", StandardScaler()))
    prep = ColumnTransformer([
        ("num", Pipeline(num_steps), numeric),
        ("cat", Pipeline([("imputer", SimpleImputer(strategy="most_frequent")),
                           ("onehot", OneHotEncoder(handle_unknown="ignore"))]), cat),
    ])
    return Pipeline([("preprocess", prep), ("model", estimator)])


def train_placement(rows: list[dict], model_dir: str | Path, cross_validate=True, tune=False) -> dict:
    if len(rows) < 20 or len({int(float(r[TARGET])) for r in rows}) < 2:
        raise ValueError("Training requires at least 20 records and both placement classes.")
    keys, cat, numeric = _features(rows, DROP)
    X = _matrix(rows, keys)
    y = np.array([int(float(r[TARGET])) for r in rows])
    x_train, x_test, y_train, y_test = train_test_split(X, y, test_size=.2, random_state=42, stratify=y)
    models = {
        "Logistic Regression": _pipeline(cat, numeric, LogisticRegression(max_iter=1000, class_weight="balanced"), True),
        "Decision Tree": _pipeline(cat, numeric, DecisionTreeClassifier(max_depth=8, min_samples_leaf=10,
                                                                           class_weight="balanced", random_state=42)),
        "Random Forest": _pipeline(cat, numeric, RandomForestClassifier(n_estimators=180, min_samples_leaf=3,
                                        class_weight="balanced_subsample", random_state=42, n_jobs=-1)),
    }
    reports, fitted = {}, {}; tuning={}
    folds = StratifiedKFold(n_splits=3, shuffle=True, random_state=42)
    for name, model in models.items():
        cv=None
        if cross_validate:
            cv=cross_val_score(model,X,y,cv=folds,scoring="f1",n_jobs=1)
        if tune and name=="Random Forest":
            search=GridSearchCV(model,{"model__n_estimators":[100,180],"model__max_depth":[None,14]},
                                scoring="f1",cv=folds,n_jobs=1,refit=True)
            search.fit(x_train,y_train);model=search.best_estimator_
            tuning={"best_parameters":search.best_params_,"best_cv_f1":float(search.best_score_),"candidates":len(search.cv_results_["params"])}
        else:model.fit(x_train, y_train)
        pred = model.predict(x_test)
        prob = model.predict_proba(x_test)[:, 1]
        pr_precision, pr_recall, pr_thresholds = precision_recall_curve(y_test, prob)
        curve_indices = np.linspace(0, len(pr_precision)-1, min(100, len(pr_precision)), dtype=int)
        threshold_indices = curve_indices[curve_indices < len(pr_thresholds)]
        report = {"accuracy": float(accuracy_score(y_test, pred)),
                  "precision": float(precision_score(y_test, pred, zero_division=0)),
                  "recall": float(recall_score(y_test, pred, zero_division=0)),
                  "f1": float(f1_score(y_test, pred, zero_division=0)),
                  "roc_auc": float(roc_auc_score(y_test, prob)),
                  "average_precision": float(average_precision_score(y_test, prob)),
                  "precision_recall_curve": {"precision": pr_precision[curve_indices].tolist(),
                                             "recall": pr_recall[curve_indices].tolist(),
                                             "thresholds": pr_thresholds[threshold_indices].tolist()},
                  "confusion_matrix": confusion_matrix(y_test, pred).tolist()}
        if cv is not None:
            report["cv_f1_mean"], report["cv_f1_std"] = float(cv.mean()), float(cv.std())
            report["cv_scope"]="Full-dataset resampling at default hyperparameters; tuning, when enabled, is limited to the training partition."
        reports[name] = report
        fitted[name] = model
    chosen = max(reports, key=lambda name: (reports[name]["f1"], reports[name]["roc_auc"]))
    folder = Path(model_dir); folder.mkdir(parents=True, exist_ok=True)
    with (folder / "placement_model.pkl").open("wb") as f:
        pickle.dump({"model": fitted[chosen], "name": chosen, "features": keys}, f)
    model_version = _register_model_version(folder, "placement", chosen)
    result = {"chosen_model": chosen, "features": keys, "excluded_features": sorted(DROP),
              "test_size": len(y_test), "train_size": len(y_train), "models": reports,
              "model_version": model_version,
              "selection_rule": "Highest held-out F1, then ROC-AUC; accuracy is reported but not the sole criterion."}
    result["feature_importance"]=explain_placement({"model":fitted[chosen],"features":keys})
    result["hyperparameter_tuning"]=tuning or {"enabled":False}
    _attach_version_evaluation(folder,model_version,reports[chosen])
    (folder / "placement_evaluation.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def predict_placement(student: dict, model_dir: str | Path) -> dict:
    path = Path(model_dir) / "placement_model.pkl"
    if not path.exists():
        raise FileNotFoundError("Train the placement model before making predictions.")
    with path.open("rb") as f:
        bundle = pickle.load(f)
    missing = [col for col in bundle["features"] if col not in student]
    if missing:
        raise ValueError("Missing required model feature(s): " + ", ".join(missing))
    x = _matrix([student], bundle["features"])
    probability = float(bundle["model"].predict_proba(x)[0, 1])
    result = {"prediction": int(probability >= .5), "probability": probability,
              "model": bundle["name"], "disclaimer": "Uncalibrated model predict_proba score; not a guaranteed placement outcome."}
    result["top_feature_signals"] = explain_placement(bundle)
    return result


def explain_placement(bundle, top_k=6):
    """Return top global model signals; this explains model structure, not causality."""
    pipeline=bundle["model"]
    estimator=pipeline.named_steps["model"]
    names=pipeline.named_steps["preprocess"].get_feature_names_out()
    if hasattr(estimator,"feature_importances_"):
        importance=estimator.feature_importances_
    elif hasattr(estimator,"coef_"):
        importance=np.abs(estimator.coef_[0])
    else:
        return []
    order=np.argsort(importance)[::-1][:top_k]
    return [{"feature":str(names[i]),"importance":float(importance[i])} for i in order]


def train_salary(rows: list[dict], model_dir: str | Path, tune=False) -> dict:
    eligible = [r for r in rows if int(float(r["placed"])) == 1 and float(r["salary_lpa"]) > 0]
    if len(eligible) < 20:
        raise ValueError("Salary regression requires at least 20 placed records with positive target values.")
    keys, cat, numeric = _features(eligible, SALARY_DROP)
    X = _matrix(eligible, keys)
    y = np.array([float(r["salary_lpa"]) for r in eligible])
    x_train, x_test, y_train, y_test = train_test_split(X, y, test_size=.2, random_state=42)
    candidates = {
        "Linear Regression": _pipeline(cat, numeric, LinearRegression()),
        "Random Forest Regressor": _pipeline(cat, numeric, RandomForestRegressor(n_estimators=180,
                                                    min_samples_leaf=3, random_state=42, n_jobs=-1)),
    }
    results, fitted = {}, {};tuning={}
    for name, model in candidates.items():
        if tune and name=="Random Forest Regressor":
            search=GridSearchCV(model,{"model__n_estimators":[100,180],"model__max_depth":[None,14]},
                                scoring="neg_mean_absolute_error",cv=3,n_jobs=1,refit=True)
            search.fit(x_train,y_train);model=search.best_estimator_
            tuning={"best_parameters":search.best_params_,"best_cv_neg_mae":float(search.best_score_),"candidates":len(search.cv_results_["params"])}
        else:model.fit(x_train, y_train)
        pred = model.predict(x_test)
        results[name] = {"mae": float(mean_absolute_error(y_test, pred)),
                         "rmse": float(math.sqrt(mean_squared_error(y_test, pred))),
                         "r2": float(r2_score(y_test, pred))}
        fitted[name] = model
    chosen = min(results, key=lambda name: results[name]["mae"])
    folder = Path(model_dir); folder.mkdir(parents=True, exist_ok=True)
    with (folder / "salary_model.pkl").open("wb") as f:
        pickle.dump({"model": fitted[chosen], "name": chosen, "features": keys}, f)
    model_version = _register_model_version(folder, "salary", chosen)
    result = {"chosen_model": chosen, "features": keys, "excluded_features": sorted(SALARY_DROP),
              "placed_training_records": len(eligible), "test_size": len(y_test), "models": results,
              "model_version": model_version,
              "target_scale": "Original salary_lpa field; real-world units are unverified.",
              "selection_rule": "Lowest held-out MAE."}
    result["hyperparameter_tuning"]=tuning or {"enabled":False}
    _attach_version_evaluation(folder,model_version,results[chosen])
    (folder / "salary_evaluation.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def estimate_salary(student: dict, model_dir: str | Path) -> dict:
    path = Path(model_dir) / "salary_model.pkl"
    if not path.exists():
        raise FileNotFoundError("Train the salary model before estimating.")
    with path.open("rb") as f:
        bundle = pickle.load(f)
    missing = [col for col in bundle["features"] if col not in student]
    if missing:
        raise ValueError("Missing required model feature(s): " + ", ".join(missing))
    prediction = float(bundle["model"].predict(_matrix([student], bundle["features"]))[0])
    return {"estimate_salary_lpa_field": prediction, "model": bundle["name"],
            "disclaimer": "The dataset target's real-world units are not verified."}
