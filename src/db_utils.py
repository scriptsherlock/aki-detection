import sqlite3
from contextlib import contextmanager

from constants import DB_PATH

@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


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
    print(DB_PATH)
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO results_history (mrn, date, result)
            VALUES (?, ?, ?)
            """,
            (mrn, date, result),
        )
