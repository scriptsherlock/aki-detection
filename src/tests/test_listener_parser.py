import unittest
from unittest.mock import patch
from listener import(
    receive_mllp_message,
    MLLP_START_BLOCK,
    MLLP_END_BLOCK,
    MLLP_CARRIAGE_RETURN,
)
from message_parser import MessageParser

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
    
def build_mllp(payload: bytes) -> bytes:
    """
    Helper function to wrap HL7 payload in MLLP framing.
    """
    return(
        MLLP_START_BLOCK +
        payload +
        MLLP_END_BLOCK +
        MLLP_CARRIAGE_RETURN
    )

class TestListenerParser(unittest.TestCase):
    """
    Integrated Message Listener and Parser test. Uses fake socket as the server is not a component we build.
    """
    def setUp(self):
        self.message_parser = MessageParser()

    @patch("message_parser.calculate_age")
    @patch("message_parser.get_patient")
    @patch("message_parser.insert_result")
    def test_listener_and_parser_integrate(self, mock_insert_result, mock_get_patient, mock_calculate_age):
        """
        Test that using a fake socket, it's possible to take a real MLLP message, have the message listener
        listen to it, and then without modification, directly pass it on to the message parser.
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
        blood_test_msg_4 = b"OBX|1|SN|CREATININE||126.20740750205626\x0d\x1c\x0d"

        # Create fake socket
        sock=FakeSocket([
            blood_test_msg_1,
            blood_test_msg_2,
            blood_test_msg_3,
            blood_test_msg_4
        ])
        result=receive_mllp_message(sock)
        raw_message = result.decode("utf-8")
        # Verify that raw_message ends with a carriage return
        self.assertTrue(raw_message.endswith("\r"))

        is_test_result,patient_data = self.message_parser.run(raw_message)
        
        # Verify that the parser sees the message as a test
        self.assertTrue(is_test_result)

        # Verfy that insert result gets called once
        mock_insert_result.assert_called_once_with(
            mrn="135443656",
            date="20250331214900",
            result="126.20740750205626",
        )