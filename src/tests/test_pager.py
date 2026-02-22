import unittest
from unittest.mock import patch
import io
import os
from pager import page
import threading
import http
from http.server import BaseHTTPRequestHandler, HTTPServer
from main import page_async
import sys
import time
import urllib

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
        # Get pager address information from environment, to change back to later
        self.prev_pager_address = os.getenv("PAGER_ADDRESS")
        # Set up unused port
        self.pager_port = 18441

        # Create and start dummy pager server, on the aforementioned port
        self.pager_server = http.server.ThreadingHTTPServer(("0.0.0.0", self.pager_port), DummyPagerHandler)
        self.server_thread = threading.Thread(target=self.pager_server.serve_forever, daemon=True)
        self.server_thread.start()

        # Change 
        os.environ["PAGER_ADDRESS"] = f"localhost:{self.pager_port}"

    @patch("urllib.request.urlopen",
       side_effect=urllib.error.URLError("fail")) # Guarantee urlopen failure
    @patch("time.sleep", return_value=None) # Decrease time.sleep length to speed up test
    def test_refuses_faulty_pager_address(self, mock_sleep, mock_urlopen):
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

    @patch("urllib.request.urlopen",
       side_effect=urllib.error.URLError("fail")) # Guarantee urlopen failure
    @patch("time.sleep", return_value=None) # Decrease time.sleep length to speed up test
    @patch("builtins.print")
    def test_pager_retries_paging_multiple_times(self, mock_print, mock_sleep, mock_urlopen):
        """
        Tests that the pager attempts paging multiple times before giving up
        """
        os.environ["PAGER_ADDRESS"] = "localhost:1"

        thread = page_async(1, "abc")
        thread.join() # Join thread to ensure no race conditions occur

        # Assert that mock_urlopen was tried 5 times before failure
        self.assertEqual(mock_urlopen.call_count, 5)

        # Assert that printing the warning to console happened
        mock_print.assert_called_once()

    def tearDown(self):
        if self.pager_server:
            self.pager_server.shutdown()
            self.server_thread.join()
            self.pager_server.server_close()

        if self.prev_pager_address is not None:
            os.environ["PAGER_ADDRESS"] = self.prev_pager_address


if  __name__ == "__main__":
    unittest.main()