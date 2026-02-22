from lgbm_model.predict import InferenceEngine
import numpy as np
import pandas as pd
import sqlite3
import unittest
from unittest.mock import MagicMock
import os
from pager import page
import threading
import http
from main import page_async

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


class TestInferencePager(unittest.TestCase):

    def setUp(self):
        # Create engine
        self.engine = InferenceEngine()
        # Set up mock database for engine
        self.engine._load_labs_for_mrn = MagicMock(return_value=pd.DataFrame({
            "mrn": ["478237423"] * 25,
            "date": pd.to_datetime([
                "202401202243"] * 25
                , format="%Y%m%d%H%M%S"),
            "result": [103.4] * 25,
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

    def test_pager_can_page_with_inference_results(self):
        """
        Test that paging works with proper results outputs from the inference engine
        """
        result = self.engine.predict({
            "mrn": "123",
            "age": 40,
            "sex": "F",
        })

        self.assertEqual(len(result), 4)
        pred, proba, mrn, ts = result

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