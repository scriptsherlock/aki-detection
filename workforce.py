import socket
import argparse
from listener import receive_mllp_message
from message_parser import MessageParser
def send_ack(sock):
    ack_message=(
        "MSH|^~\\&|||||||ACk\r"
        "MSA|AA\r"
    )
    framed_ack=b"\x0b"+ack_message.encode("utf-8")+b"\x1c\x0d"
    sock.sendall(framed_ack)
def run_client(port: int):
    sock=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
    sock.connect(("localhost",port))
    print(f"[INFO] Connected to simulator on port {port}")
    parser=MessageParser()
    while True:
        try:
            raw_bytes=receive_mllp_message(sock)
            raw_message=raw_bytes.decode("utf-8")
            print("[INFO] msg received")
            parser.run(raw_message)
            send_ack(sock)
        except ConnectionError:
            print("[INFO] Simulator closed connection")
            break
if __name__ =="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--port",type=int,required=True)
    args=parser.parse_args()
    run_client(args.port)



