import pandas as pd
import joblib
import logging
import sqlite3
from pathlib import Path

from lgbm_model.model import aki_algo_features

logger = logging.getLogger(__name__)


class InferenceEngine:
    def __init__(self):
        base_dir = Path(__file__).resolve().parent.parent
        self.db_path = base_dir / "db" / "hospital.db"

        if not self.db_path.exists():
            raise FileNotFoundError(f"Database not found at {self.db_path}")

        logger.info("Using DB: %s", self.db_path)

        # Persistent SQLite connection (speedup)
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)

        # Load model artifacts once
        self.art = joblib.load("lgbm_model/artifacts.pkl")

        # Configure model
        self.model = self.art["model"]
        self.model.set_params(n_jobs=1)

        self.threshold = self.art["threshold"]

    def _load_labs_for_mrn(self, mrn: str) -> pd.DataFrame:
        """
        Load recent creatinine history for a single MRN from SQLite
        """
        labs = pd.read_sql(
            """
            SELECT date, result
            FROM results_history
            WHERE mrn = ?
            ORDER BY date DESC
            LIMIT 10
            """,
            self.conn,
            params=(mrn,),
        )

        if labs.empty:
            raise ValueError(f"No creatinine history for MRN {mrn}")

        labs["date"] = pd.to_datetime(labs["date"], format="%Y%m%d%H%M%S")
        labs["result"] = labs["result"].astype(float)

        return labs

    def predict(self, patient_data):
        mrn = patient_data["mrn"]
        age = patient_data["age"]
        sex = patient_data["sex"]

        # Load labs
        labs_mrn = self._load_labs_for_mrn(mrn)

        dates = labs_mrn["date"].values
        results = labs_mrn["result"].values

        latest_test_date = pd.to_datetime(dates[0])

        # Build single-row feature dict
        row = {
            "age": age,
            "sex": sex,
        }

        for i in range(len(dates)):
            row[f"creatinine_date_{i}"] = dates[i]
            row[f"creatinine_result_{i}"] = results[i]

        patient_df = pd.DataFrame([row])

        # Match training preprocessing
        patient_df["sex"] = patient_df["sex"].map({"M": 0, "F": 1}).astype(int)

        # Feature engineering
        X_one = aki_algo_features(patient_df)

        # Sanity check
        if X_one.isna().all(axis=1).iloc[0]:
            raise ValueError("All engineered features are NaN")

        # Predict
        proba = self.model.predict_proba(X_one)[0, 1]
        pred = "y" if proba >= self.threshold else "n"

        hl7_timestamp = latest_test_date.strftime("%Y%m%d%H%M%S")
        return pred, proba, mrn, hl7_timestamp
