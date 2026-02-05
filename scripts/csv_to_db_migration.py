import sqlite3
import pandas as pd
import os

DB_PATH = "db/hospital.db"
PATIENTS_CSV = "db/patients.csv"
RESULTS_CSV = "db/results_history.csv"


def create_tables(conn: sqlite3.Connection):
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


def load_patients(conn: sqlite3.Connection):
    df = pd.read_csv(PATIENTS_CSV, dtype=str)

    # normalize admitted column
    df["admitted"] = df["admitted"].astype(int)

    df.to_sql(
        "patients",
        conn,
        if_exists="append",
        index=False,
    )


def load_results(conn: sqlite3.Connection):
    df = pd.read_csv(RESULTS_CSV, dtype=str)

    df.to_sql(
        "results_history",
        conn,
        if_exists="append",
        index=False,
    )


def main():
    if not os.path.isfile(PATIENTS_CSV):
        raise FileNotFoundError(f"{PATIENTS_CSV} not found")

    conn = sqlite3.connect(DB_PATH)

    try:
        create_tables(conn)
        # load_patients(conn)

        if os.path.isfile(RESULTS_CSV):
            load_results(conn)

        conn.commit()
        print("CSV data successfully migrated to SQLite")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
