import pandas as pd
import pytest
from unittest.mock import patch, MagicMock

from message_parser import MessageParser
from lgbm_model.predict import InferenceEngine
import numpy as np
import pandas as pd
import sqlite3
import unittest
from unittest.mock import MagicMock

class TestParserInference(unittest.TestCase):

    def setUp(self):
        # Create engine
        self.engine = InferenceEngine()
        # Set up mock database for engine
        self.engine._load_labs_for_mrn = MagicMock(return_value=pd.DataFrame({
            "mrn": ["478237423", "478237423"],
            "date": pd.to_datetime([
                "202401202243", "202401212243"]
                , format="%Y%m%d%H%M%S"),
            "result": [160, 10000],
        }))

        # Set up Parser and mock patients DB
        self.message_parser = MessageParser()

    @patch("message_parser.calculate_age")
    @patch("message_parser.get_patient")
    @patch("message_parser.insert_result")
    def test_inference_works_with_parser_outputs(self, mock_insert_result, mock_get_patient, mock_calculate_age):
        """
        Test that inference works correctly with a real model after receiving proper parser outputs for a blood
        test message
        """
        # Mock out functions that touch the hospital DB, which doesn't exist
        mock_get_patient.return_value = {
            "mrn": "123",
            "dob": "19980101",
            "sex": "F",
        }
        mock_calculate_age.return_value = 26

        blood_test_msg = "MSH|^~\\&|SIMULATION|SOUTH RIVERSIDE|||202401201800||ORU^R01|||2.5\r"
        blood_test_msg += "PID|1||478237423\r"
        blood_test_msg += "OBR|1||||||202401202243\r"
        blood_test_msg += "OBX|1|SN|CREATININE||10000\r"

        expected_output = {
            'MSH' : ['MSH', '^~\\&', 'SIMULATION', 'SOUTH RIVERSIDE', '', '', '202401201800', '', 'ORU^R01', '', '', '2.5'],
            'PID' : ['PID', '1', '', '478237423'],
            'OBR' : ['OBR', '1', '', '', '', '', '', '202401202243'],
            'OBX' : ['OBX', '1', 'SN', 'CREATININE', '', '10000']
        }

        output = self.message_parser.parse(blood_test_msg)
        # Basic verification that parser output is correct
        self.assertEqual(output, expected_output)

        mrn_sex_age_dict = self.message_parser.blood_test_result(output)

        # Basic verification that mock insert is correct
        mock_insert_result.assert_called_once_with(
            mrn="478237423",
            date="202401202243",
            result="10000",
        )

        pred, proba, mrn, ts = self.engine.predict(mrn_sex_age_dict)

        # Assert that the above information gives a pred of yes for aki
        # Guaranteed to be a yes, due to a change from 160 to 10000. If the output isn't a yes, 
        # then the model itself has severe problems
        self.assertEqual(pred, 'y')