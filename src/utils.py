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
    parser = argparse.ArgumentParser()
    parser.add_argument("--history", default="/data/history.csv")
    args = parser.parse_args()
    return args

def send_ack(sock):
    ack_message=(
        "MSH|^~\\&|||||||ACk\r"
        "MSA|AA\r"
    )
    framed_ack=b"\x0b"+ack_message.encode("utf-8")+b"\x1c\x0d"
    sock.sendall(framed_ack)

def calculate_age(dob: str) -> int:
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
    Check if a string can be converted to a float.
    """
    try:
        float(value)
        return True
    except (ValueError, TypeError):
        return False


def is_valid_HL7_timestamp(date_str: str) -> bool:
    """
    Check if a string can be parsed is in a valid HL7 timestamp format
    """
    try:
        format = "%Y%m%d%H%M%S"
        datetime.strptime(date_str, format)
        return True
    except (ValueError, TypeError):
        return False

