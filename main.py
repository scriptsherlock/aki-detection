import socket
import argparse
import time

from listener import receive_mllp_message
from message_parser import MessageParser
from lgbm_model.predict import InferenceEngine
from pager import page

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
    
    message_parser = MessageParser()
    inference_engine = InferenceEngine()

    while True:
        try:
            start_time = time.time()
            raw_bytes=receive_mllp_message(sock)
            raw_message=raw_bytes.decode("utf-8")
            print("[INFO] msg received")
            send_ack(sock)
            is_test_result, patient_data = message_parser.run(raw_message)
            if is_test_result:
                pred, proba, mrn, latest_test_date = inference_engine.predict(patient_data)
                if pred == 'y':
                    # TODO: PAGE HERE
                    page(mrn, latest_test_date)
                    print(f'{mrn},{latest_test_date}')
                end_time = time.time()
                # print(f'Time taken for inference: {end_time - start_time} seconds')
        except ConnectionError:
            print("[INFO] Simulator closed connection")
            break
    

if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--port",type=int,required=True)
    args=parser.parse_args()
    run_client(args.port)

