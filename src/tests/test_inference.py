from lgbm_model.predict import InferenceEngine
import numpy as np
import pandas as pd
import sqlite3
import unittest
from unittest.mock import MagicMock

class TestInferenceEngine(unittest.TestCase):

    def setUp(self):
        # Create engine
        self.engine = InferenceEngine.__new__(InferenceEngine)

        # Fake model
        fake_model = MagicMock()
        fake_model.predict_proba.return_value = np.array([[0.2, 0.8]])
        self.engine.art = {
            "model": fake_model,
            "threshold": 0.5,
        }

        self.engine.model = fake_model
        self.engine.threshold = 0.5

        # Stub DB
        self.engine._load_labs_for_mrn = MagicMock(return_value=pd.DataFrame({
            "mrn": ["123"],
            "date": [pd.to_datetime("20240102103000", format="%Y%m%d%H%M%S")],
            "result": [110.0],
        }))

        # Stub feature engineering
        import lgbm_model.predict
        lgbm_model.predict.aki_algo_features = MagicMock(
            return_value=pd.DataFrame([[1.0]])
        )

    def test_predict_valid_outputs(self):
        """
        Check whether the outputs of the predict function are valid
        """
        result = self.engine.predict({
            "mrn": "123",
            "age": 40,
            "sex": "F",
        })

        self.assertEqual(len(result), 4)

        pred, proba, mrn, ts = result

        self.assertIn(pred, ("y", "n"))
        self.assertIsInstance(proba, float)
        self.assertTrue(0.0 <= proba <= 1.0)
        self.assertEqual(mrn, "123")
        self.assertIsInstance(ts, str)
        self.assertEqual(len(ts), 14)

    def test_load_labs_for_mrn_valid_data(self):
        """
        Checks whether the formatted db is a correctly types dataframe
        """
        # Fake DB return
        fake_df = pd.DataFrame({
            "mrn": ["123", "123"],
            "date": ["20240102103000", "20240101120000"],
            "result": ["110.0", "98.5"],
        })
        
        # Patch sqlite + pandas
        fake_conn = MagicMock()

        with unittest.mock.patch.object(sqlite3, "connect", return_value=fake_conn), \
             unittest.mock.patch.object(pd, "read_sql", return_value=fake_df):

            self.engine.db_path = "fake/path.db"

            labs = InferenceEngine._load_labs_for_mrn(self.engine, "123")

            # Returned value checks
            self.assertIsInstance(labs, pd.DataFrame)
            self.assertFalse(labs.empty)

            # Type conversion checks
            self.assertTrue(pd.api.types.is_datetime64_any_dtype(labs["date"]))
            self.assertTrue(pd.api.types.is_float_dtype(labs["result"]))

            fake_conn.close.assert_called_once()

    def test_load_labs_for_empty_mrn_data(self):
        """
        Handles the case where a patient has empty labs data
        """
        # Empty DB result
        empty_df = pd.DataFrame(columns=["mrn", "date", "result"])

        fake_conn = MagicMock()

        with unittest.mock.patch.object(sqlite3, "connect", return_value=fake_conn), \
             unittest.mock.patch.object(pd, "read_sql", return_value=empty_df):

            self.engine.db_path = "fake/path.db"

            with self.assertRaises(ValueError):
                InferenceEngine._load_labs_for_mrn(self.engine, "missing_mrn")

            fake_conn.close.assert_called_once()

