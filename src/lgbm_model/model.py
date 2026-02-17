import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedKFold
from sklearn.metrics import fbeta_score
import lightgbm as lgb
import joblib

def find_best_threshold(y_true, proba):
    """
    Find the probability threshold in [0, 1] that maximizes the F3 score.
    LightGBM outputs class probabilities via `predict_proba`. This function
    selects a decision threshold to convert probabilities into binary predictions.

    Args:
        y_true: Ground-truth binary labels (0/1).
        proba:  Predicted probabilities for the positive class.

    Returns:
        best_thr: Threshold that maximizes F3.
        best_f3:  Corresponding best F3 score.
    """
    best_thr = 0.0
    best_f3 = -1.0

    for thr in np.arange(0.0, 1.01, 0.01):
        pred = (proba >= thr).astype(int)
        f3 = fbeta_score(y_true, pred, beta=3, zero_division=0)
        if f3 > best_f3:
            best_f3 = f3
            best_thr = float(thr)

    return best_thr, best_f3


def aki_algo_features(dataset):
    """
    Create creatinine-history features inspired by the NHS England AKI algorithm
    for detecting Acute Kidney Injury (AKI), which are passed to the LGBM classifier.
    
    Args:
        dataset: Input dataframe containing:
            - age, sex
            - creatinine_date_* and creatinine_result_* columns

    Returns:
        algo_features: pd.DataFrame of numeric model features.

    """
    date_cols = [c for c in dataset.columns if c.startswith("creatinine_date_")]
    result_cols  = [c for c in dataset.columns if c.startswith("creatinine_result_")]

    # Parse dates
    dates = dataset[date_cols].apply(pd.to_datetime, errors="coerce")
    results  = dataset[result_cols].copy()

    # Index creatinine: latest date + corresponding value
    C1_date = dates.max(axis=1)
    C1_date_col = dates.idxmax(axis=1)
    C1_date_col = C1_date_col.where(C1_date.notna(), other=pd.NA)

    # Map date column -> result column and fetch C1
    C1_result_col = C1_date_col.astype("string").str.replace(
        "creatinine_date_", "creatinine_result_", regex=False
    )
    col_index = pd.Index(dataset.columns)
    C1 = dataset.to_numpy()[np.arange(len(dataset)), col_index.get_indexer(C1_result_col.fillna(""))]
    C1 = pd.Series(C1, index=dataset.index).where(C1_date.notna(), other=np.nan)

    # Days before index (C1) for every result
    time_from_C1 = (C1_date.values[:, None] - dates.values)  # numpy timedelta64
    days_from_C1 = pd.DataFrame(time_from_C1 / np.timedelta64(1, "D"), columns=date_cols, index=dataset.index)

    # Results time windows (relative to C1_date)
    in_0_2    = (days_from_C1 >= 0) & (days_from_C1 <= 2)
    in_0_7    = (days_from_C1 >= 0) & (days_from_C1 <= 7)
    in_8_365  = (days_from_C1 >= 8) & (days_from_C1 <= 365)
    in_0_365  = (days_from_C1 >= 0) & (days_from_C1 <= 365)

    # Compute window stats (operate on vals, masked by windows)
    v = results.copy()
    v.columns = date_cols

    # Counts
    n_0_2   = in_0_2.sum(axis=1)
    n_0_7   = in_0_7.sum(axis=1)
    n_8_365 = in_8_365.sum(axis=1)
    n_0_365 = in_0_365.sum(axis=1)

    # Reference values
    min_0_2   = v.where(in_0_2).min(axis=1)
    min_0_7   = v.where(in_0_7).min(axis=1)       # RV1 (min 0-7)
    med_8_365 = v.where(in_8_365).median(axis=1)  # RV2 (median 8-365)

    # Ratios and delta D48
    r1 = C1 / min_0_7
    r2 = C1 / med_8_365
    r_max = pd.concat([r1, r2], axis=1).max(axis=1)

    d48 = C1 - min_0_2

    min_0_365 = v.where(in_0_365).min(axis=1)
    max_0_365 = v.where(in_0_365).max(axis=1)
    mean_0_365 = v.where(in_0_365).mean(axis=1)
    std_0_365 = v.where(in_0_365).std(axis=1)

    # Flags
    algo_features = pd.DataFrame({
        "age": dataset["age"],
        "sex": dataset["sex"].astype("float"),

        # creatinine flags
        "C1": C1,
        "n_0_2": n_0_2,
        "n_0_7": n_0_7,
        "n_8_365": n_8_365,
        "n_0_365": n_0_365,

        # Duration window flags
        "min_0_2": min_0_2,
        "min_0_7": min_0_7,
        "med_8_365": med_8_365,

        # Reference value flags.
        "r1": r1,
        "r2": r2,
        "r_max": r_max,
        "d48": d48,

        # General stats flags for readings
        "min_0_365": min_0_365,
        "max_0_365": max_0_365,
        "mean_0_365": mean_0_365,
        "std_0_365": std_0_365,

        # AKI category flags
        "r_aki1": ((r_max >= 1.5) & (r_max < 2.0)).astype(float),
        "r_aki2": ((r_max >= 2.0) & (r_max < 3.0)).astype(float),
        "r_aki3": (r_max >= 3.0).astype(float),
        "d48_gt_26": (d48 > 26).astype(float),  # creatinine + 26 µmol/L threshold

        # window availability flags
        "has_0_7": (n_0_7 > 0).astype(float),
        "has_8_365": (n_8_365 > 0).astype(float),
    }, index=dataset.index)

    algo_features = algo_features.apply(pd.to_numeric, errors="coerce")
    return algo_features

def lgbm_clf_cv(X, y, n_splits=10, seed=42):
    """
    Initialises and trains the LightGBM classifier. Performs 10-fold Stratified K-fold evaluation to find the best model.
    For each fold:
      - fit a model on the training split
      - compute validation probabilities
      - choose a fold-specific threshold maximizing F3

    After CV:
      - compute an out-of-fold (OOF) probability for every sample
      - select a single global threshold that maximizes OOF F3
      - train a final model on the full dataset

    Args:
        X: Feature matrix (pd.DataFrame).
        y: Binary labels (pd.Series of 0/1).
        n_splits: Number of CV folds.
        seed: Random seed.

    Returns:
        final_model: LightGBM model trained on all data.
        global_thr: Threshold maximizing OOF F3.
        global_f3:  Best OOF F3 score.

    Returns:
        final_model : evaluated across 10 folds
        global_thr, global_f3 : best threashhold and F3 computed for making predictions
    """
    skf = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    oof_prob = np.zeros(len(y), dtype=float)
    fold_best_thr = []
    fold_best_f3 = []
    params = dict(
        n_estimators=800,
        learning_rate=0.03,
        num_leaves=64,
        subsample=0.8,
        colsample_bytree=0.8,
        min_child_samples=20,
        reg_lambda=1.0,
        random_state=seed,
    )
    for fold, (training, validate) in enumerate(skf.split(X, y), 1):
        X_training, y_training = X.iloc[training], y.iloc[training]
        X_validate, y_validate = X.iloc[validate], y.iloc[validate]

        model = lgb.LGBMClassifier(**params, is_unbalance=True, verbosity=-1)
        model.fit(X_training, y_training)

        prob_validate = model.predict_proba(X_validate)[:, 1]
        oof_prob[validate] = prob_validate

        thr, f3 = find_best_threshold(y_validate.values, prob_validate)
        fold_best_thr.append(thr)
        fold_best_f3.append(f3)

        print(f"[fold {fold}] best_thr={thr:.2f} best_F3={f3:.5f}")

    global_thr, global_f3 = find_best_threshold(y.values, oof_prob)

    print(f"\nOOF best_thr={global_thr:.2f} OOF_F3={global_f3:.5f}")
    print(f"Avg fold F3={np.mean(fold_best_f3):.5f} ± {np.std(fold_best_f3):.5f}")
    print(f"Avg fold thr={np.mean(fold_best_thr):.2f}")

    # Train final model on all data
    final_model = lgb.LGBMClassifier(**params, is_unbalance=True)
    final_model.fit(X, y)

    return final_model, global_thr, global_f3

def main():
    """
    Load training/test CSVs, build features, train model with CV threshold selection,
    and write predictions to /data/aki.csv.

    Additionally, performs a model regression test by comparing the calculated F3 value 
    against an F3 threshhold of 0.95
    """

    train = pd.read_csv("/data/training.csv")
    test  = pd.read_csv("/data/test.csv")

    # Check if required columns exist (age, sex, creatinine_*)
    required_cols = ["age", "sex", "aki"]
    for col in required_cols:
        if col not in train.columns:
            raise ValueError(f"Missing column: {col}")

    if not any(c.startswith("creatinine_date_") for c in train.columns):
        raise ValueError("No creatinine_date_* columns found")

    if not any(c.startswith("creatinine_result_") for c in train.columns):
        raise ValueError("No creatinine_result_* columns found")

    # Label/AKI (y/n)
    y = train["aki"].map({"n": 0, "y": 1}).astype(int)

    # Convert categoricals to numeric
    train["sex"] = train["sex"].map({"m": 0, "f": 1}).astype(int)
    test["sex"] = test["sex"].map({"m": 0, "f": 1}).astype(int)

    # Features to train
    X_train = aki_algo_features(train)
    X_test  = aki_algo_features(test)

    MIN_EXPECTED_OOF_F3 = 0.95

    model, thr, oof_f3 = lgbm_clf_cv(X_train, y, n_splits=10, seed=42)

    joblib.dump({"model": model, "threshold": thr, "oof_f3": oof_f3}, "/data/artifacts.pkl")

    if oof_f3 < MIN_EXPECTED_OOF_F3:
        raise SystemExit(
            f"FAIL: F3={oof_f3:.5f} below expected {MIN_EXPECTED_OOF_F3:.2f}. "
        )
    print(f"PASS: F3={oof_f3:.5f} >= {MIN_EXPECTED_OOF_F3:.2f}")

    # Predict test
    test_prob = model.predict_proba(X_test)[:, 1]
    test_pred = (test_prob >= thr).astype(int)

    # Save outputs
    test_pred = np.where(test_pred == 1, "y", "n")
    
    out = pd.DataFrame({"aki": test_pred})
    out.to_csv("/data/aki.csv", index=False)
    print("\nSaved: /data/aki.csv")

if __name__ == "__main__":
    main()
