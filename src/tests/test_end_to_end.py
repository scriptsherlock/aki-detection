import unittest
from unittest.mock import patch, MagicMock
from listener import(
    receive_mllp_message,
    MLLP_START_BLOCK,
    MLLP_END_BLOCK,
    MLLP_CARRIAGE_RETURN,
)
from message_parser import MessageParser
from lgbm_model.predict import InferenceEngine
import numpy as np
import pandas as pd
import os
from pager import page
import threading
import http
from main import page_async

class FakeSocket:
    """
    Fake socket to simulate how a real TCP socket behaves.
    """
    def __init__(self,chunks):
        # List of byte chunks to return on recv()
        self.chunks=chunks
    def recv(self,bufsize):
        """
        Simulate socket.recv() behaviour.
        Returns:
            bytes: Next chunk of data or empty bytes if no data remains.
        """
        if self.chunks:
            return self.chunks.pop(0)
        return b""

class DummyPagerHandler(http.server.BaseHTTPRequestHandler):
    """
    Dummy PagerHandler to mimic a PagerServer for tests
    """
    def do_POST(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok\n")

    def log_message(*args):
        pass # Prevent default logging
    
class TestEndToEnd(unittest.TestCase):
    def setUp(self):
        # Set up Message Parser
        self.message_parser = MessageParser()

        # Create engine
        self.engine = InferenceEngine()
        # Set up mock database for engine
        self.engine._load_labs_for_mrn = MagicMock(return_value=pd.DataFrame({
            "mrn": ["478237423", "478237423"],
            "date": pd.to_datetime([
                "202401202243", "202401212243"]
                , format="%Y%m%d%H%M%S"),
            "result": [100, 206.20740750205626],
        }))

        # Get pager address information from environment, to change back to later
        self.prev_pager_address = os.getenv("PAGER_ADDRESS")
        # Set up unused port
        self.pager_port = 18445

        # Create and start dummy pager server, on the aforementioned port
        self.pager_server = http.server.ThreadingHTTPServer(("0.0.0.0", self.pager_port), DummyPagerHandler)
        self.server_thread = threading.Thread(target=self.pager_server.serve_forever, daemon=True)
        self.server_thread.start()
        
        # Set new environment pager address using the dummy server
        os.environ["PAGER_ADDRESS"] = f"localhost:{self.pager_port}"

    @patch("message_parser.calculate_age")
    @patch("message_parser.get_patient")
    @patch("message_parser.insert_result")
    def test_system_end_to_end(self, mock_insert_result, mock_get_patient, mock_calculate_age):
        """
        Perform end-to-end test of system, with as few dummies/placeholders/patches as possible.
        """
        # Mock out functions that touch the hospital DB, which doesn't exist
        mock_get_patient.return_value = {
            "mrn": "123",
            "dob": "19980101",
            "sex": "F",
        }
        mock_calculate_age.return_value = 26

        # Create raw blood_test_message bytes
        blood_test_msg_1 = b"\x0bMSH|^~\\&|SIMULATION|SOUTH RIVERSIDE|||20250331214900||ORU^R01|||2.5\x0d"
        blood_test_msg_2 = b"PID|1||135443656\x0d"
        blood_test_msg_3 = b"OBR|1||||||20250331214900\x0d"
        blood_test_msg_4 = b"OBX|1|SN|CREATININE||206.20740750205626\x0d\x1c\x0d"

        # Create fake socket
        sock=FakeSocket([
            blood_test_msg_1,
            blood_test_msg_2,
            blood_test_msg_3,
            blood_test_msg_4
        ])
        result=receive_mllp_message(sock)
        raw_message = result.decode("utf-8")

        expected_output = {
            'MSH' : ['MSH', '^~\\&', 'SIMULATION', 'SOUTH RIVERSIDE', '', '', '20250331214900', '', 'ORU^R01', '', '', '2.5'],
            'PID' : ['PID', '1', '', '135443656'],
            'OBR' : ['OBR', '1', '', '', '', '', '', '20250331214900'],
            'OBX' : ['OBX', '1', 'SN', 'CREATININE', '', '206.20740750205626']
        }

        parsing_output = self.message_parser.parse(raw_message)

        is_test_result,patient_data = self.message_parser.run(raw_message)
        
        # Verify that the parser sees the message as a test
        self.assertTrue(is_test_result)

        # Verfy that insert result gets called once
        mock_insert_result.assert_called_once_with(
            mrn="135443656",
            date="20250331214900",
            result="206.20740750205626",
        )

        pred, proba, mrn, ts = self.engine.predict(patient_data)

        # Check to make sure that the prediction is yes for aki
        self.assertEqual(pred, 'y')

        # Test paging with inference outputs
        output = page(mrn,ts)
        self.assertTrue(output)

    def tearDown(self):
        if self.pager_server:
            self.pager_server.shutdown()
            self.server_thread.join()
            self.pager_server.server_close()

        if self.prev_pager_address is not None:
            os.environ["PAGER_ADDRESS"] = self.prev_pager_address