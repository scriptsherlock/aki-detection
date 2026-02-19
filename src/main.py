from prometheus_client import Counter, Histogram, start_http_server
import signal
import sys
import os 
import socket
import time
import threading
import logging
import queue

from db_utils import initialise_db
from lgbm_model.predict import InferenceEngine
from listener import receive_mllp_message
from message_parser import MessageParser
from pager import page
from utils import setup_logging, parse_arguments, send_ack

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
# ----------------------------
# Connection Retry
# ----------------------------
def connect_with_retry(host, port, max_total_time=60):
    start_time = time.time()
    attempt = 0
    base_delay = 4       # first retry after 4 seconds
    max_delay = 32       # cap delay

    while True:
        attempt += 1
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(30)
            sock.connect((host, port))
            logger.info(f"Connected to simulator on {host}:{port}")
            return sock

        except Exception as e:
            elapsed = time.time() - start_time

            if elapsed >= max_total_time:
                logger.critical(
                    f"Unable to connect after {elapsed:.1f}s. Giving up."
                )
                raise ConnectionError(
                    "Failed to reconnect within 60 seconds."
                )

            delay = min(base_delay * (2 ** (attempt - 1)), max_delay)

            logger.warning(
                f"Connection attempt {attempt} failed: {e}. "
                f"Retrying in {delay}s..."
            )

            time.sleep(delay)
    #If we reach here all retries failed
    raise ConnectionError(
        f"Failed to connect to {host}:{port} after {retries} attempts"
    )
# ----------------------------
# ACK
# ----------------------------
def send_ack(sock):
    ack_message=(
        "MSH|^~\\&|||||||ACk\r"
        "MSA|AA\r"
    )
    framed_ack=b"\x0b"+ack_message.encode("utf-8")+b"\x1c\x0d"
    sock.sendall(framed_ack)
# ----------------------------
# Worker Thread
# ----------------------------
def worker_loop(message_queue):
    parser=MessageParser()
    inference_engine=InferenceEngine()
    while True:
        raw_message,received_time=message_queue.get()
        try:
            is_test_result,patient_data=parser.run(raw_message)
            if is_test_result:
                blood_results_received.inc()
                inf_start=time.time()
                pred,proba,mrn,latest_test_date=inference_engine.predict(patient_data)
                inf_end=time.time()
                logger.info(f"[TIMING] Inference: {inf_end - inf_start:.4f}s")
                if pred=='y':
                    aki_positive_predictions.inc()
                    page_async(mrn,latest_test_date)
                    logger.info(f"Paging patient {mrn} for positive AKI")
                    end_time=time.time()
                    latency=end_time-received_time
                    logger.info(f"[LATENCY] End to end: {latency:.3f}s")
        except Exception:
            logger.exception("Error processing message")
        finally:
            message_queue.task_done()


def run_client():
    mllp_address = os.getenv("MLLP_ADDRESS", "localhost:7435")
    host, port = mllp_address.split(":")
    port = int(port)
    
    message_queue=queue.Queue(maxsize=5000)
    # Start worker thread
    NUM_WORKERS=4
    for i in range(NUM_WORKERS):

        worker = threading.Thread(target=worker_loop, args=(message_queue, ), daemon=True)
        worker.start()
    message_counter = 0
    start_time = time.time()
    sock = connect_with_retry(host,port)
    try:
        while True:
            try:
                raw_bytes = receive_mllp_message(sock)
                messages_received.inc()
                received_time=time.time()
                # ACK immediately
                send_ack(sock)
                message_counter += 1
                raw_message = raw_bytes.decode("utf-8")
                logger.info("Message received")
                
                message_queue.put((raw_message,received_time))
                logger.info(f"Queue size: {message_queue.qsize()},"
                            f"Active workers: {threading.active_count()}")
                if message_counter % 500 == 0:
                    logger.info(f"Messages processed: {message_counter}")
            except socket.timeout:
                logger.debug("Idle timeout - no messages received")
                continue

            except (ConnectionResetError, BrokenPipeError, ConnectionError, OSError) as e:
                logger.warning(f"Connection lost: {e}. Reconnecting...")
                sock.close()
                sock = connect_with_retry(host, port)
            except Exception:
                logger.exception("Unexpected error in listener loop")
    except KeyboardInterrupt:
        logger.info("Shutting down gracefully")
    finally:          
        end_time = time.time()
        logger.info(f"Total messages processed: {message_counter}") 
        logger.info(f"Total run time: {end_time - start_time: .2f}s")

def main():
    setup_logging()
    args = parse_arguments()

    start_http_server(8000)
    initialise_db(history_path=args.history)
    run_client()  


if __name__ == "__main__":
    main()

