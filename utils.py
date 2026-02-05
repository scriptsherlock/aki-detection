import csv
from datetime import date
import os
import pandas as pd 
import threading
csv_lock=threading.Lock()
def read_csv(filepath: str) -> pd.DataFrame:
    if not os.path.isfile(filepath):
        raise FileNotFoundError(f"CSV file {filepath} not found.")
    data = pd.read_csv(filepath, dtype=str)
    return data

def write_to_csv(data: pd.DataFrame, filepath: str) -> None:
    dirpath = os.path.dirname(filepath)
    if dirpath:
        os.makedirs(dirpath, exist_ok=True)
    with csv_lock: 
        data.to_csv(filepath, mode='w', header=True, index=False)

def append_csv_row(filepath: str, row: dict, fieldnames: list[str]) -> None:
    if not os.path.isfile(filepath):
        raise FileNotFoundError(f"CSV file {filepath} not found.")
    with csv_lock:
        with open(filepath, mode='a', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writerow(row)

def calculate_age(dob: str) -> int:
    if len(dob) != 8 or not dob.isdigit():
        raise ValueError("Invalid date format. Expecting 'yyyymmdd'")
    try:
        birth = date(int(dob[:4]), int(dob[4:6]), int(dob[6:8]))
    except ValueError as e:
        raise ValueError("Invalid date value in dob") from e
        
    today = date.today()
    return today.year - birth.year - (
        (today.month, today.day) < (birth.month, birth.day)
    )

