import pandas as pd
import joblib
from lgbm_model.model import aki_algo_features
# from utils import read_csvc
from pathlib import Path
import time
import logging
import sqlite3

logger = logging.getLogger(__name__)
class InferenceEngine:

    def __init__(self):
        base_dir = Path(__file__).resolve().parent.parent
        # self.labs_csv_path = base_dir / "db" / "results_history.csv"
        self.db_path = base_dir / "db" / "hospital.db"
        logger.info("Using DB: %s", self.db_path)
        if not self.db_path.exists():
            raise FileNotFoundError(f"Database not found at {self.db_path}")

        # logger.info("Base dir:", base_dir)
        # logger.info("Labs CSV path:", self.labs_csv_path)
        # logger.info("Exists:", self.labs_csv_path.exists())

        self.art = joblib.load("lgbm_model/artifacts.pkl")

    def _load_labs_for_mrn(self, mrn: str) -> pd.DataFrame:
        """
        Load creatinine history for a single MRN from SQLite
        """
        conn = sqlite3.connect(self.db_path)

        try:
            labs = pd.read_sql(
                """
                SELECT mrn, date, result
                FROM results_history
                WHERE mrn = ?
                ORDER BY date DESC
                """,
                conn,
                params=(mrn,),
            )
        finally:
            conn.close()

        if labs.empty:
            raise ValueError(f"No creatinine history for MRN {mrn}")

        labs["date"] = pd.to_datetime(labs["date"], format="%Y%m%d%H%M%S")
        labs["result"] = labs["result"].astype(float)

        return labs

    def predict(self, patient_data):
        
        mrn = patient_data['mrn']
        age = patient_data['age']
        sex = patient_data['sex']

        model = self.art["model"]
        # model.set_params(n_jobs=1)
        thr = self.art["threshold"]
        oof_f3 = self.art["oof_f3"]

        # Load labs history
        # labs = read_csv(self.labs_csv_path)

        # labs["date"] = pd.to_datetime(labs["date"], format="%Y%m%d%H%M%S")
        # labs_mrn = labs[labs["mrn"] == mrn]
        # labs_mrn.loc[:, "result"] = labs_mrn["result"].astype(float)

        # if labs_mrn.empty:
        #     raise ValueError(f"No creatinine history for MRN {mrn}")

        # Load labs from DB
        labs_mrn = self._load_labs_for_mrn(mrn)
        
        # Build 1-row patient dataframe
        row = {
            "age": age,
            "sex": sex,
        }

        labs_mrn = labs_mrn.sort_values("date", ascending=False)
        # Latest (trigger) test for this MRN
        latest_test_date = labs_mrn.iloc[0]["date"]

        for i, (_, r) in enumerate(labs_mrn.iterrows()):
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




