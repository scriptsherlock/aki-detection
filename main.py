import os 
import socket
import argparse
import time
import threading
import logging

from listener import receive_mllp_message
from message_parser import MessageParser
from lgbm_model.predict import InferenceEngine
from pager import page

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)

def page_async(mrn, timestamp):
    def _run():
        try:
            page(mrn,timestamp)
        except Exception as e:
            print(f"[Warn] Pager Failer: {e}")
    t=threading.Thread(target=_run,daemon=True)
    t.start()

def send_ack(sock):
    ack_message=(
        "MSH|^~\\&|||||||ACk\r"
        "MSA|AA\r"
    )
    framed_ack=b"\x0b"+ack_message.encode("utf-8")+b"\x1c\x0d"
    sock.sendall(framed_ack)

def run_client():
    mllp_address = os.getenv("MLLP_ADDRESS", "localhost:7435")
    host, port = mllp_address.split(":")
    port = int(port)
    sock=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
    sock.connect((host,port))
    logger.info(f"Connected to simulator on {mllp_address}")
    
    message_parser = MessageParser()
    inference_engine = InferenceEngine()

    run_time = time.time()

    while True:
        try:
            start_time = time.time()
            raw_bytes=receive_mllp_message(sock)
            send_ack(sock)
            raw_message=raw_bytes.decode("utf-8")
            is_test_result, patient_data = message_parser.run(raw_message)
            if is_test_result:
                infer_start=time.perf_counter()
                pred, proba, mrn, latest_test_date = inference_engine.predict(patient_data)
                infer_end=time.perf_counter()
                logger.info(f"[TIMING] Inference:{(infer_end-infer_start):.4f}s\n")
                if pred == 'y':
                    # TODO: PAGE HERE
                    page_async(mrn, latest_test_date)
                    logger.info(f'Paging patient {mrn} for positive AKI.')

                end_time = time.time()
                logger.info(f'Time taken for inference: {end_time - start_time} seconds')
        except ConnectionError:
            logger.error("[INFO] Simulator closed connection")
            break
        except ValueError:
            logger.exception(f"Value occured.")
            continue

    logger.info(f'Total run time: {time.time() - run_time()}seconds')
    

if __name__ == "__main__":
    run_client()

