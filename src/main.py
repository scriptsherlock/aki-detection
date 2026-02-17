import logging
import os 
import socket
import time
import threading

from db_utils import initialise_db
from lgbm_model.predict import InferenceEngine
from listener import receive_mllp_message
from message_parser import MessageParser
from pager import page
from utils import setup_logging, parse_arguments, send_ack

logger = logging.getLogger(__name__)

def page_async(mrn, timestamp):
    def _run():
        try:
            page(mrn,timestamp)
        except Exception as e:
            print(f"[Warn] Pager Failer: {e}")
    t=threading.Thread(target=_run,daemon=True)
    t.start()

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
            send_ack(sock)
            message_counter += 1
            raw_message=raw_bytes.decode("utf-8")
            is_test_result, patient_data = message_parser.run(raw_message)
            if is_test_result:
                pred, proba, mrn, latest_test_date = inference_engine.predict(patient_data)
                if pred == 'y':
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

def main():
    setup_logging()
    args = parse_arguments()

    initialise_db(history_path=args.history)
    run_client()

if __name__ == "__main__":
    main()
    

