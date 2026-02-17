from contextlib import contextmanager
import csv
from datetime import datetime
import logging
import os
import sqlite3

from constants import DB_PATH, HISTORY_LOADED_FLAG

logger = logging.getLogger(__name__)

@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()

def create_tables():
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

def load_history_from_csv(history_path: str):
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

    # Create a simple flag file to indicate CSV was loaded
    os.makedirs(os.path.dirname(HISTORY_LOADED_FLAG), exist_ok=True)
    with open(HISTORY_LOADED_FLAG, "w") as f:
        f.write("successfully loaded!")


def initialise_db(history_path: str):
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    create_tables()

    if not os.path.exists(HISTORY_LOADED_FLAG):
        logger.info(f'Loading data from {history_path} to db.')
        load_history_from_csv(history_path)
        logger.info(f'Successfully loaded data.')
    else:
        logger.info(f'Historical data already loaded. Skipping data load.')
    logger.info(f'DB initialization complete.')

def get_patient(mrn: str):
    with get_conn() as conn:
        return conn.execute(
            "SELECT * FROM patients WHERE mrn = ?",
            (mrn,)
        ).fetchone()


def upsert_patient(data: dict):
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


def discharge_patient(mrn: str):
    with get_conn() as conn:
        conn.execute(
            "UPDATE patients SET admitted = 0 WHERE mrn = ?",
            (mrn,),
        )

def insert_result(mrn: str, date: str, result: str):
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO results_history (mrn, date, result)
            VALUES (?, ?, ?)
            """,
            (mrn, date, result),
        )
