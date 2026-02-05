import unittest
from src.listener import(
    receive_mllp_message,
    MLLP_START_BLOCK,
    MLLP_END_BLOCK,
    MLLP_CARRIAGE_RETURN,
)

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
class MessageListenerTest(unittest.TestCase):
    """
    Unit test for message listener
    """
    def test_framing_is_removed (self) :
        """
        Test that the listener removes:
        - start block (0x0b)
        - end block (0x1c)
        - carraige return (0x0d)
        """
        hl7=b"MSH|TEST|MESSAGE"
        sock=FakeSocket([build_mllp(hl7)])

        result= receive_mllp_message(sock)
        self.assertEqual(result, hl7)
    def test_tcp_fragmentation_is_handled(self):
        """
        Verify that the listener should correctly handle messages
        arriving in multiple TCP packets.
        """
        hl7 =b"MSH|TEST|MESSAGE"
        mllp=build_mllp(hl7)
        sock=FakeSocket([
            mllp[:3],
            mllp[3:8],
            mllp[8:]
        ])
        result=receive_mllp_message(sock)
        self.assertEqual(result, hl7)
    def test_incomplete_message_raises_error(self):
        """
        The listener should raise an error is the socket closes before
        the full message is received
        """
        sock = FakeSocket([MLLP_START_BLOCK + b"MSH|TEST"])
        with self.assertRaises(ConnectionError):
            receive_mllp_message(sock)
        
if __name__ == "__main__":
    # Allows the test file to be run directly
    unittest.main()