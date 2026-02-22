from prometheus_client import Counter, Histogram, start_http_server, Gauge
import signal
import sys
import os 
import socket
import time
import threading
import logging
import queue
import pickle
from db_utils import initialise_db
from lgbm_model.predict import InferenceEngine
from listener import receive_mllp_message
from message_parser import MessageParser
from pager import page
from utils import setup_logging, parse_arguments, send_ack

logger = logging.getLogger(__name__)
# Shutdown Handling
shutdown_event=threading.Event()

received_sigterm = Gauge(
    "received_sigterm",
    "Whether or not the system has received SIGTERM (0 = no, 1 = yes)"
)

def handle_shutdown(signum,frame):
    logger.info("SIGTERM received. Initialising graceful shutdown...")
    received_sigterm.set(1)
    shutdown_event.set()
signal.signal(signal.SIGTERM, handle_shutdown)
signal.signal(signal.SIGINT, handle_shutdown)

# Prometheus metrics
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

queue_size_gauge=Gauge("queue_size", "Current queue size")

# In-flight Tracking
in_flight={}
in_flight_lock=threading.Lock()

def page_async(mrn, timestamp):
    def _run():
        try:
            page(mrn,timestamp)
        except Exception as e:
            pager_failures.inc()
            print(f"[Warn] Pager Failer: {e}")
    t=threading.Thread(target=_run,daemon=True)
    t.start()
    return t

# Connection Retry
def connect_with_retry(host, port, max_total_time=60):
    start_time = time.time()
    attempt = 0
    base_delay = 4       # first retry after 4 seconds
    max_delay = 32       # cap delay

    while not shutdown_event.is_set():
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
                raise ConnectionError(
                    "Failed to reconnect...."
                )

            delay = min(base_delay * (2 ** (attempt - 1)), max_delay)

            logger.warning(
                f"Connection attempt {attempt} failed: {e}. "
                f"Retrying in {delay}s..."
            )

            time.sleep(delay)
    #If we reach here all retries failed
    raise RuntimeError(
        f"Failed to connect to {host}:{port} after {attempt} attempts"
    )

# ACK

def send_ack(sock):
    ack_message=(
        "MSH|^~\\&|||||||ACk\r"
        "MSA|AA\r"
    )
    framed_ack=b"\x0b"+ack_message.encode("utf-8")+b"\x1c\x0d"
    sock.sendall(framed_ack)

# State Persistance

def persist_state(message_queue):
    os.makedirs("/state",exist_ok=True)
    remaining_messages=[]
    while not message_queue.empty():
        try:
            remaining_messages.append(message_queue.get_nowait())
        except queue.Empty:
            break
    with open ("/state/queue_backup.pkl", "wb") as f:
        pickle.dump(remaining_messages, f)
    with in_flight_lock:
        with open ("/state/inflight_backup.pkl", "wb") as f:
            pickle.dump(in_flight, f)
    logger.info(
        f"Persisted {len(remaining_messages)} queued " 
        f"and {len(in_flight)} in-flight messages."
    )
def restore_state(message_queue) :
    if os.path.exists("/state/inflight_backup.pkl"):
        with open("/state/inflight_backup.pkl", "rb") as f:
            saved_inflight = pickle.load(f)
        for item in saved_inflight.values():
            message_queue.put(item)
        logger.info(f"Restored {len(saved_inflight)} in-flight messages.")
    else:
        logger.info("No in-flight backup found")
    if os.path.exists("/state/queue_backup.pkl"):
        with open("/state/queue_backup.pkl", "rb") as f :
            saved_queue = pickle.load(f)
        for item in saved_queue: 
            message_queue.put(item)
        logger.info(f"Restored {len (saved_queue)} queued messages. ")
    else:
        logger.info("No prev queue state found")

# Worker Thread

def worker_loop(message_queue):
    parser=MessageParser()
    inference_engine=InferenceEngine()
    while not shutdown_event.is_set() or not message_queue.empty():
        try:
            raw_message,received_time=message_queue.get(timeout=1)
        except queue.Empty:
            continue
        thread_id=threading.get_ident()
        with in_flight_lock:
            in_flight[thread_id]=(raw_message,received_time)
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
            with in_flight_lock:
                in_flight.pop(thread_id,None)
            message_queue.task_done()


def run_client():
    mllp_address = os.getenv("MLLP_ADDRESS", "localhost:7435")
    host, port = mllp_address.split(":")
    port = int(port)
    
    message_queue=queue.Queue(maxsize=5000)
    restore_state(message_queue)
    logger.info(f"Queue size after restore: {message_queue.qsize()}")
    # Start worker thread
    NUM_WORKERS=3
    workers=[]
    for i in range(NUM_WORKERS):
        worker = threading.Thread(target=worker_loop, args=(message_queue, ), daemon=True)
        worker.start()
        workers.append(worker)
    message_counter = 0
    start_time = time.time()
    sock = connect_with_retry(host,port)
    try:
        while not shutdown_event.is_set():
            try:
                raw_bytes = receive_mllp_message(sock)
                messages_received.inc()
                received_time=time.time()
                # ACK immediately
                send_ack(sock)
                message_counter += 1
                raw_message = raw_bytes.decode("utf-8")
                logger.info("Message received")
                
                message_queue.put((raw_message,received_time),timeout=5)
                queue_size_gauge.set(message_queue.qsize())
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
        logger.info("Waiting for workers to finish : ")
        persist_state(message_queue)  
        for w in workers:
            w.join(timeout=5)    
        end_time = time.time()
        logger.info(f"Total messages processed: {message_counter}") 
        logger.info(f"Total run time: {end_time - start_time: .2f}s")

def main():
    received_sigterm.set(0)
    setup_logging()
    args = parse_arguments()

    start_http_server(8000)
    initialise_db(history_path=args.history)
    run_client()  


if __name__ == "__main__":
    main()

