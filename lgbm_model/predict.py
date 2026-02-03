import pandas as pd
import joblib
from model import aki_algo_features
from pathlib import Path
import time

# =========================
# MOCK demographics lookup
# Replace this with DB query later
# =========================
def get_demographics(mrn):
    demo = {
        100001: (67, "m"),
        100002: (54, "f"),
    }
    if mrn not in demo:
        raise ValueError(f"No demographics for MRN {mrn}")
    return demo[mrn]

art = joblib.load("artifacts.pkl")

# =========================
# PREDICTION FUNCTION
# =========================
def predict_for_mrn(mrn, art, labs_csv_path="creatinine.csv"):
    # Load model artifacts ONCE per call (fine for now)
    # art = joblib.load(artifacts_path)
    t0 = time.time()
    model = art["model"]
    model.set_params(n_jobs=1)
    
    thr = art["threshold"]

    # Load labs history
    labs = pd.read_csv(labs_csv_path, parse_dates=["test_date"])
    t1 = time.time()

    labs["test_date"] = pd.to_datetime(labs["test_date"], format="%Y%m%d%H%M%S")
    labs_mrn = labs[labs["mrn"] == mrn]
    t2 = time.time()

    if labs_mrn.empty:
        raise ValueError(f"No creatinine history for MRN {mrn}")

    # Get demographics
    age, sex = get_demographics(mrn)
    t3 = time.time()

    # Build 1-row patient dataframe
    row = {
        "age": age,
        "sex": sex,
    }

    labs_mrn = labs_mrn.sort_values("test_date", ascending=False)
    # Latest (trigger) test for this MRN
    latest_test_date = labs_mrn.iloc[0]["test_date"]
    t4 = time.time()
    # latest_test_value = labs_mrn.iloc[0]["test_result"]


    for i, (_, r) in enumerate(labs_mrn.iterrows(), start=1):
        row[f"creatinine_date_{i}"] = r["test_date"]
        row[f"creatinine_result_{i}"] = r["test_result"]

    patient_df = pd.DataFrame([row])

    # Match training preprocessing
    patient_df["sex"] = patient_df["sex"].map({"m": 0, "f": 1}).astype(int)
    t5 = time.time()

    # Feature engineering
    X_one = aki_algo_features(patient_df)
    t6 = time.time()

    # Sanity check
    if X_one.isna().all(axis=1).iloc[0]:
        raise ValueError("All engineered features are NaN")

    # Predict
    proba = model.predict_proba(X_one)[0, 1]
    t7 = time.time()
    pred = "y" if proba >= thr else "n"
    print(f"CSV read:        {(t1-t0)*1000:.1f} ms")
    print(f"Filter+sort:     {(t2-t1)*1000:.1f} ms")
    print(f"Latest extract:  {(t3-t2)*1000:.1f} ms")
    print(f"Demographics:    {(t4-t3)*1000:.1f} ms")
    print(f"Build row:       {(t5-t4)*1000:.1f} ms")
    print(f"Feature eng:     {(t6-t5)*1000:.1f} ms")
    print(f"Predict:         {(t7-t6)*1000:.1f} ms")
    print(f"TOTAL:           {(t7-t0)*1000:.1f} ms")

    return pred, proba, latest_test_date


# =========================
# MAIN (test harness)
# =========================
if __name__ == "__main__":
    mrn = 100002
    import time

    t0 = time.time()
    pred, prob, date = predict_for_mrn(mrn, art)
    t1 = time.time()

    print(f"Inference time: {(t1 - t0)*1000:.2f} ms")
    hl7_ts = date.strftime("%Y%m%d%H%M%S")


    print(f"MRN: {mrn}")
    print(f"AKI prediction: {pred}")
    print(f"Probability: {prob:.4f}")
    print(f"Latest test: {hl7_ts}")



