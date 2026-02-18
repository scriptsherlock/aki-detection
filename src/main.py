from prometheus_client import Counter, Histogram, start_http_server
import signal
import sys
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
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
logger = logging.getLogger(__name__)

# ---- Prometheus metrics ----
messages_received = Counter(
    "messages_received_total",
    "Total number of HL7 messages received"
)
blood_results_received = Counter(
    "blood_results_received_total",
    "Total number of blood test results received"
)

aki_positive_predictions = Counter(
    "aki_positive_predictions_total",
    "Total number of positive AKI predictions"
)

pager_failures = Counter(
    "pager_failures_total",
    "Total number of pager request failures"
)

def page_async(mrn, timestamp):
    def _run():
        try:
            page(mrn,timestamp)
        except Exception as e:
            pager_failures.inc()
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

    message_counter = 0
    alerts_counter = 0

    start_time = time.time()

    while True:
        try:
            raw_bytes=receive_mllp_message(sock)
            messages_received.inc()
            send_ack(sock)
            message_counter += 1
            raw_message=raw_bytes.decode("utf-8")
            is_test_result, patient_data = message_parser.run(raw_message)
            if is_test_result:
                blood_results_received.inc()
                pred, proba, mrn, latest_test_date = inference_engine.predict(patient_data)
                if pred == 'y':
                    aki_positive_predictions.inc()
                    alerts_counter += 1
                    page_async(mrn, latest_test_date)
                    logger.info(f'Paging patient {mrn} for positive AKI.')

            if message_counter % 500 == 0:
                logger.info(f'Message processed: {message_counter}, Alerts: {alerts_counter}')
                alerts_counter = 0
        except ConnectionError:
            logger.error("[INFO] Simulator closed connection")
            break
        except ValueError:
            logger.exception(f"Value occured.")
            continue

    end_time = time.time()
    logger.info(f'Messages processed: {message_counter}, Alerts: {alerts_counter}')
    logger.info(f'Total run time: {end_time - start_time}seconds')
    

if __name__ == "__main__":
    start_http_server(8000)
    run_client()

