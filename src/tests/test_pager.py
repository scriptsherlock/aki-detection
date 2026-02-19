import unittest
import os
from pager import page
import threading
import http
from http.server import BaseHTTPRequestHandler, HTTPServer

# Running with coverage:
# coverage run -m tests.test_pager
# coverage report -m
# Expected: 100% pager.py, 97% tests/test_pager.py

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

class PagerTest(unittest.TestCase):
    """
    Unit tests for pager
    """
    def setUp(self):
        self.prev_pager_address = os.getenv("PAGER_ADDRESS")
        self.pager_port = 18441
        self.shutdown_poll_interval = 2

        self.pager_server = http.server.ThreadingHTTPServer(("0.0.0.0", self.pager_port), DummyPagerHandler)
        self.server_thread = threading.Thread(target=self.pager_server.serve_forever, daemon=True)
        self.server_thread.start()

        os.environ["PAGER_ADDRESS"] = f"localhost:{self.pager_port}"

        
    def test_refuses_faulty_pager_address(self):
        """
        Tests that pager fails with a faulty localhost port
        """
        os.environ["PAGER_ADDRESS"] = "localhost:1"
        with self.assertRaises(ConnectionError):
            page(1, "abc")

        if self.prev_pager_address is not None:
            os.environ["PAGER_ADDRESS"] = self.prev_pager_address

    def test_works_on_correct_pager_address(self):
        """
        Tests that with the default setUp localhost:port the page function succeeds.
        """
        output = page(1, "abc")
        self.assertTrue(output)

    def tearDown(self):
        if self.pager_server:
            self.pager_server.shutdown()
            self.server_thread.join()

        if self.prev_pager_address is not None:
            os.environ["PAGER_ADDRESS"] = self.prev_pager_address


if  __name__ == "__main__":
    unittest.main()