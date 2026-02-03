import pandas as pd
import joblib
# from constants import *
from lgbm_model.model import aki_algo_features
from utils import read_csv
from pathlib import Path
import time

class InferenceEngine:

    def __init__(self):
        base_dir = Path(__file__).resolve().parent.parent
        self.labs_csv_path = base_dir / "db" / "results_history.csv"
        print("Base dir:", base_dir)
        print("Labs CSV path:", self.labs_csv_path)
        print("Exists:", self.labs_csv_path.exists())

        self.art = joblib.load("lgbm_model/artifacts.pkl")

    def predict(self, patient_data):
        
        mrn = patient_data['mrn']
        age = patient_data['age']
        sex = patient_data['sex']
        print(mrn, age, sex)

        model = self.art["model"]
        # model.set_params(n_jobs=1)
        thr = self.art["threshold"]
        oof_f3 = self.art["oof_f3"]
        print(thr, oof_f3)

        # Load labs history
        labs = read_csv(self.labs_csv_path)

        labs["date"] = pd.to_datetime(labs["date"], format="%Y%m%d%H%M%S")
        labs_mrn = labs[labs["mrn"] == mrn]
        labs_mrn.loc[:, "result"] = labs_mrn["result"].astype(float)

        if labs_mrn.empty:
            raise ValueError(f"No creatinine history for MRN {mrn}")
        
        # Build 1-row patient dataframe
        row = {
            "age": age,
            "sex": sex,
        }

        labs_mrn = labs_mrn.sort_values("date", ascending=False)
        # Latest (trigger) test for this MRN
        latest_test_date = labs_mrn.iloc[0]["date"]
        # latest_test_value = labs_mrn.iloc[0]["test_result"]

        MAX_HISTORY = 10
        # for i, (_, r) in enumerate(labs_mrn.iterrows(), start=1):
        for i, (_, r) in enumerate(labs_mrn.head(MAX_HISTORY).iterrows(), start=1):
            row[f"creatinine_date_{i}"] = r["date"]
            row[f"creatinine_result_{i}"] = r["result"]
        patient_df = pd.DataFrame([row])

        # Match training preprocessing
        patient_df["sex"] = patient_df["sex"].map({"M": 0, "F": 1}).astype(int)

        # Feature engineering
        X_one = aki_algo_features(patient_df)

        # Sanity check
        if X_one.isna().all(axis=1).iloc[0]:
            raise ValueError("All engineered features are NaN")

        # Predict
        proba = model.predict_proba(X_one)[0, 1]
        pred = "y" if proba >= thr else "n"
        hl7_timestamp = latest_test_date.strftime("%Y%m%d%H%M%S")
        return pred, proba, mrn, hl7_timestamp

# # =========================
# # MAIN (test harness)
# # =========================
# if __name__ == "__main__":

#     engine = InferenceEngine()
#     t0 = time.time()

#     pred, proba, mrn, latest_test_date = engine.predict(mrn=129102877,age=32,sex="M")
#     t1 = time.time()
    
#     print(f"Inference time: {(t1 - t0)*1000:.2f} ms")
#     hl7_ts = latest_test_date.strftime("%Y%m%d%H%M%S")

#     print(f"MRN: {mrn}")
#     print(f"AKI prediction: {pred}")
#     print(f"Probability: {proba:.4f}")
#     print(f"Latest test: {hl7_ts}")



