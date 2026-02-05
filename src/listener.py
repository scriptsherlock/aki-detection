# listener.py

MLLP_START_BLOCK= b"\x0b"       #0x0b
MLLP_END_BLOCK= b"\x1c"         #0x1c
MLLP_CARRIAGE_RETURN= b"\x0d"   #0x0d

def receive_mllp_message(sock) -> bytes:
    """
    Message Listener
    Input:
        MLLP-framed HL7 messages received over TCP
    Output:
        Raw HL7 messages bytes with:
        - start block,
        - end block
        - carriage return
        removed."""
    # Buffer to accumulate incoming TCP data
    buffer = b""

    # Read until end of block is seen
    while MLLP_END_BLOCK not in buffer:
        chunk=sock.recv(1024)
        # If recv returns empty bytes, the connection was closed prematurely
        if not chunk:
            raise ConnectionError(
            "Socket closed before full message received"
            )
        # Append received bytes to buffer
        buffer+=chunk
    # Find framing explicitly
    start= buffer.find(MLLP_START_BLOCK)
    end=buffer.find(MLLP_END_BLOCK)
    
    if start != 0:
        raise ValueError("Missing start block (0x0b)")
    if end == -1:
        raise ValueError("Missing end block (0x1c)")
    
    if buffer[end+1:end+2]!=MLLP_CARRIAGE_RETURN:
         raise ValueError("Missing Carriage return (0x0d)")
    # Remove framing and returning raw HL7 messages
    return buffer[start+1:end]
    