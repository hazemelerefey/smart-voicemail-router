"""Fit per-head Temperature Scaling on the validation split (clean_training_val.csv) only."""

from __future__ import annotations

import csv
import json
import math
import os
import pathlib
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))

os.environ.setdefault("SVR_MARBERT_BACKEND", "onnx")

import numpy as np  # noqa: E402
from svr_platform.services.classification import (  # noqa: E402
    CLASSIFICATION_FIELDS,
    MAX_SEQ_LEN,
    MARBERTv2ClassifierService,
)
from svr_platform.taxonomy import TRAINED_CLASSES_BY_FIELD  # noqa: E402


def softmax_matrix(logits: np.ndarray, temp: float) -> np.ndarray:
    scaled = logits / max(float(temp), 1e-4)
    shifted = scaled - np.max(scaled, axis=-1, keepdims=True)
    exps = np.exp(shifted)
    return exps / np.sum(exps, axis=-1, keepdims=True)


def nll_score(logits: np.ndarray, y_idx: np.ndarray, temp: float) -> float:
    probs = softmax_matrix(logits, temp)
    p_true = np.clip(probs[np.arange(len(y_idx)), y_idx], 1e-12, 1.0)
    return float(-np.mean(np.log(p_true)))


def ece_score(probs: np.ndarray, y_idx: np.ndarray, n_bins: int = 10) -> float:
    confs = np.max(probs, axis=-1)
    preds = np.argmax(probs, axis=-1)
    accs = (preds == y_idx).astype(np.float64)
    ece = 0.0
    n = len(y_idx)
    for b in range(n_bins):
        lo = b / n_bins
        hi = (b + 1) / n_bins
        mask = (confs > lo) & (confs <= hi) if b > 0 else (confs >= lo) & (confs <= hi)
        cnt = int(np.sum(mask))
        if cnt == 0:
            continue
        ece += (cnt / n) * abs(float(np.mean(accs[mask])) - float(np.mean(confs[mask])))
    return float(ece)


def fit_best_temp(logits: np.ndarray, y_idx: np.ndarray) -> float:
    # Coarse-to-fine 1D search over [0.25, 2.50] (purely monotonic scaling, never changes argmax)
    best_t = 1.0
    best_nll = nll_score(logits, y_idx, 1.0)
    for t in np.linspace(0.25, 2.50, 91):
        val = nll_score(logits, y_idx, float(t))
        if val < best_nll:
            best_nll = val
            best_t = float(t)
    lo = max(0.20, best_t - 0.05)
    hi = min(2.60, best_t + 0.05)
    for t in np.linspace(lo, hi, 101):
        val = nll_score(logits, y_idx, float(t))
        if val < best_nll:
            best_nll = val
            best_t = float(t)
    return round(best_t, 4)


def main() -> None:
    val_csv = REPO_ROOT.parent / "svr-data" / "final" / "clean_training_val.csv"
    if not val_csv.is_file():
        raise FileNotFoundError(f"Validation CSV not found: {val_csv}")

    rows = list(csv.DictReader(val_csv.open(encoding="utf-8")))
    svc = MARBERTv2ClassifierService(
        models_dir=REPO_ROOT / "models" / "marbertv2-single-task",
        repo_root=REPO_ROOT,
        seed=99,
        max_resident_onnx_heads=2,
    )
    ckpt_dirs = svc._ensure_tokenizer_and_metadata()
    assert svc._tokenizer is not None

    texts = [r["text_norm"] for r in rows]
    results = {}
    temperatures = {}

    for field_name in CLASSIFICATION_FIELDS:
        classes = TRAINED_CLASSES_BY_FIELD[field_name]
        cls_to_idx = {c: i for i, c in enumerate(classes)}
        valid_indices = [i for i, r in enumerate(rows) if r.get(field_name) in cls_to_idx]
        y_idx = np.array([cls_to_idx[rows[i][field_name]] for i in valid_indices], dtype=np.int64)

        sess, id2label = svc._get_or_load_onnx_session(ckpt_dirs, field_name)
        input_names = {inp.name for inp in sess.get_inputs()}
        # Map ONNX output order to TRAINED_CLASSES_BY_FIELD order
        if id2label and set(str(v) for v in id2label.values()) == set(classes):
            col_order = [next(idx for idx, lbl in id2label.items() if str(lbl) == c) for c in classes]
        else:
            col_order = list(range(len(classes)))

        logits_list = []
        for idx in valid_indices:
            enc_np = svc._tokenizer(
                texts[idx],
                truncation=True,
                max_length=MAX_SEQ_LEN,
                padding=True,
                return_tensors="np",
            )
            feed = {
                k: (np.asarray(v, dtype=np.int64) if hasattr(v, "dtype") and np.issubdtype(v.dtype, np.integer) else v)
                for k, v in enc_np.items()
                if k in input_names
            }
            raw_logits = sess.run(["logits"], feed)[0][0]
            ordered = [float(raw_logits[c_i]) for c_i in col_order]
            logits_list.append(ordered)

        logits_arr = np.array(logits_list, dtype=np.float64)
        best_t = fit_best_temp(logits_arr, y_idx)
        probs_before = softmax_matrix(logits_arr, 1.0)
        probs_after = softmax_matrix(logits_arr, best_t)
        temperatures[field_name] = best_t
        results[field_name] = {
            "n_val": len(valid_indices),
            "temperature": best_t,
            "nll_before": round(nll_score(logits_arr, y_idx, 1.0), 4),
            "nll_after": round(nll_score(logits_arr, y_idx, best_t), 4),
            "ece_before": round(ece_score(probs_before, y_idx), 4),
            "ece_after": round(ece_score(probs_after, y_idx), 4),
        }

    payload = {
        "schema_version": 1,
        "method": "Guo et al. (2017) Temperature Scaling on clean_training_val.csv only (never test)",
        "model_version": svc._loaded_model_version,
        "seed": 99,
        "temperatures": temperatures,
        "validation_metrics": results,
    }
    out_path = REPO_ROOT / "models" / "temperature_calibration_seed99.json"
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
