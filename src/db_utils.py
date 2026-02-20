import csv
import logging
import os
import random
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime
from functools import wraps
from typing import Optional, Dict, Any

from constants import DB_PATH, HISTORY_LOADED_FLAG

logger = logging.getLogger(__name__)

@contextmanager
def get_conn() -> sqlite3.Connection:
    """
    Context manager for SQLite connection with WAL mode
    and concurrency-friendly configuration.
    """
    conn = sqlite3.connect(
        DB_PATH,
        timeout=5,              
        check_same_thread=False
    )

    conn.row_factory = sqlite3.Row

    try:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA busy_timeout = 5000;")
        yield conn
        conn.commit()
    finally:
        conn.close()

def is_lock_error(e: sqlite3.OperationalError) -> bool:
    msg = str(e).lower()
    return "database is locked" in msg or "database is busy" in msg

def with_db_retry(max_retries: int = 5, base_delay: float = 0.5):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None

            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)

                except sqlite3.OperationalError as e:
                    last_exception = e
                    if "database is locked" not in str(e).lower():
                        break

                    sleep_time = base_delay * (2 ** attempt)
                    logger.warning(
                        f"Database locked. Retrying {func.__name__} "
                        f"(attempt {attempt+1}/{max_retries})"
                    )
                    time.sleep(sleep_time)

            # If we reach here, all retries failed
            logger.error(
                f"Max retries exceeded for {func.__name__}"
            )
            raise last_exception

        return wrapper
    return decorator

def create_tables() -> None:
    """
    Create database tables if they do not exist.
    """
    with get_conn() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS patients (
            mrn TEXT PRIMARY KEY,
            name TEXT,
            dob TEXT,
            sex TEXT,
            admitted INTEGER
        );

        CREATE TABLE IF NOT EXISTS results_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            mrn TEXT,
            date TEXT,
            result TEXT,
            FOREIGN KEY (mrn) REFERENCES patients (mrn)
        );
        """)

def load_history_from_csv(history_path: str) -> None:
    """
    Load historical creatinine results from a CSV into the database.

    This function inserts all patient results into the `results_history`
    table and creates a flag file to indicate the CSV has been loaded.

    Parameters
    ----------
    history_path : str
        Path to the historical CSV file.

    Raises
    ------
    FileNotFoundError
        If the CSV file does not exist at the specified path.
    """
    if not os.path.exists(history_path):
        logger.error(f"No file found at {history_path}")
        raise FileNotFoundError(f"The history file was not found at {history_path}")

    with get_conn() as conn:
        with open(history_path, newline="") as f:
            reader = csv.DictReader(f)

            for row in reader:
                mrn = row["mrn"]
                for key in row:
                    if key.startswith("creatinine_date_"):
                        index = key.split("_")[-1]
                        date = row.get(f"creatinine_date_{index}")
                        result = row.get(f"creatinine_result_{index}")

                        if date and result:
                            date = datetime.strptime(date, "%Y-%m-%d %H:%M:%S")
                            formatted_date = date.strftime("%Y%m%d%H%M%S")

                            conn.execute(
                                """
                                INSERT INTO results_history (mrn, date, result)
                                VALUES (?, ?, ?)
                                """,
                                (mrn, formatted_date, result),
                            )

    os.makedirs(os.path.dirname(HISTORY_LOADED_FLAG), exist_ok=True)
    with open(HISTORY_LOADED_FLAG, "w") as f:
        f.write("successfully loaded!")


def initialise_db(history_path: str) -> None:
    """
    Initialize the database and optionally load historical CSV data.

    Creates tables if they do not exist and loads CSV data only if
    the HISTORY_LOADED_FLAG does not exist.

    Parameters
    ----------
    history_path : str
        Path to the historical CSV file.
    """
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    create_tables()

    if not os.path.exists(HISTORY_LOADED_FLAG):
        logger.info(f'Loading data from {history_path} to db.')
        load_history_from_csv(history_path)
        logger.info('Successfully loaded data.')
    else:
        logger.info('Historical data already loaded. Skipping data load.')
    logger.info('DB initialization complete.')

def get_patient(mrn: str) -> Optional[sqlite3.Row]:
    """
    Retrieve a patient record by MRN.

    Parameters
    ----------
    mrn : str
        Medical record number of the patient.

    Returns
    -------
    Optional[sqlite3.Row]
        The patient record as a sqlite3.Row if found, else None.
    """
    with get_conn() as conn:
        return conn.execute(
            "SELECT * FROM patients WHERE mrn = ?",
            (mrn,)
        ).fetchone()


@with_db_retry()
def upsert_patient(data: Dict[str, Any]) -> None:
    """
    Insert a new patient record or update an existing one.
    """
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO patients (mrn, name, dob, sex, admitted)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(mrn) DO UPDATE SET
                name=excluded.name,
                dob=excluded.dob,
                sex=excluded.sex,
                admitted=excluded.admitted
            """,
            (
                data["mrn"],
                data["name"],
                data["dob"],
                data["sex"],
                data["admitted"],
            ),
        )


@with_db_retry()
def discharge_patient(mrn: str) -> None:
    """
    Discharge a patient by setting 'admitted' to 0.

    Parameters
    ----------
    mrn : str
        Medical record number of the patient.
    """
    with get_conn() as conn:
        conn.execute(
            "UPDATE patients SET admitted = 0 WHERE mrn = ?",
            (mrn,),
        )


@with_db_retry()
def insert_result(mrn: str, date: str, result: str) -> None:
    """
    Insert a creatinine test result for a patient.

    Parameters
    ----------
    mrn : str
        Medical record number of the patient.
    date : str
        Test date in '%Y%m%d%H%M%S' format.
    result : str
        Test result value.
    """
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO results_history (mrn, date, result)
            VALUES (?, ?, ?)
            """,
            (mrn, date, result),
        )