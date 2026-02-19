import argparse
from datetime import date, datetime
import logging

def setup_logging() -> None:
    """
    Configure the logging settings for the application.
    """
    logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
    )

def parse_arguments() -> argparse.Namespace:
    """
    Parse command-line arguments for the application.

    Returns:
        argparse.Namespace: Parsed command-line arguments with attributes.
            - history (str): Path to the CSV history file (default: "/data/history.csv").
    """
    parser = argparse.ArgumentParser()
    parser.add_argument("--history", default="/data/history.csv")
    args = parser.parse_args()
    return args

def send_ack(sock) -> None:
    """
    Send an HL7 acknowledgment (ACK) message over a socket.
    """
    ack_message=(
        "MSH|^~\\&|||||||ACk\r"
        "MSA|AA\r"
    )
    framed_ack = b"\x0b" + ack_message.encode("utf-8") + b"\x1c\x0d"
    sock.sendall(framed_ack)

def calculate_age(dob: str) -> int:
    """
    Calculate the age in years from a date of birth string.
    """
    if len(dob) != 8 or not dob.isdigit():
        raise ValueError("Invalid date format. Expecting 'yyyymmdd'")
    try:
        birth = date(int(dob[:4]), int(dob[4:6]), int(dob[6:8]))
    except ValueError as e:
        raise ValueError("Invalid date value provided")
        
    today = date.today()
    return today.year - birth.year - (
        (today.month, today.day) < (birth.month, birth.day)
    )

def is_float(value: str) -> bool:
    """
    Checks if a string can be converted to a float.
    """
    try:
        float(value)
        return True
    except (ValueError, TypeError):
        return False


def is_valid_HL7_timestamp(date_str: str) -> bool:
    """
    Checks if a string can be parsed is in a valid HL7 timestamp format
    """
    try:
        format = "%Y%m%d%H%M%S"
        datetime.strptime(date_str, format)
        return True
    except (ValueError, TypeError):
        return False

