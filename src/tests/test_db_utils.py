import csv
import sqlite3
import pytest
from pathlib import Path
from unittest.mock import patch

from db_utils import (
    create_tables,
    load_history_from_csv,
    initialise_db,
    get_patient,
    upsert_patient,
    discharge_patient,
    insert_result,
)

@pytest.fixture
def temp_db(tmp_path, monkeypatch):
    db_path = tmp_path / "test.db"

    conn = sqlite3.connect(db_path)
    conn.executescript("""
        CREATE TABLE patients (
            mrn TEXT PRIMARY KEY,
            name TEXT,
            dob TEXT,
            sex TEXT,
            admitted INTEGER
        );

        CREATE TABLE results_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            mrn TEXT,
            date TEXT,
            result TEXT
        );
    """)
    conn.commit()
    conn.close()

    # Override DB_PATH used in db_utils
    monkeypatch.setattr("db_utils.DB_PATH", str(db_path))
    return db_path

def test_create_tables_creates_tables(tmp_path, monkeypatch):
    db_path = tmp_path / "new.db"
    monkeypatch.setattr("db_utils.DB_PATH", str(db_path))

    create_tables()

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = [row[0] for row in cursor.fetchall()]
    conn.close()

    assert "patients" in tables
    assert "results_history" in tables

def test_load_history_from_csv(tmp_path, monkeypatch):
    db_path = tmp_path / "test.db"
    flag_file = tmp_path / "history_loaded.flag"
    monkeypatch.setattr("db_utils.DB_PATH", str(db_path))
    monkeypatch.setattr("db_utils.HISTORY_LOADED_FLAG", str(flag_file))

    create_tables()

    csv_path = tmp_path / "history.csv"
    with open(csv_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "mrn",
            "creatinine_date_0", "creatinine_result_0",
            "creatinine_date_1", "creatinine_result_1"
        ])
        writer.writeheader()
        writer.writerow({
            "mrn": "123",
            "creatinine_date_0": "2024-01-01 12:00:00",
            "creatinine_result_0": "4.5",
            "creatinine_date_1": "",
            "creatinine_result_1": "",
        })
        writer.writerow({
            "mrn": "456",
            "creatinine_date_0": "2024-01-02 12:00:00",
            "creatinine_result_0": "4.5",
            "creatinine_date_1": "2024-01-03 12:00:00",
            "creatinine_result_1": "5",
        })

    load_history_from_csv(str(csv_path))

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    rows_mrn_123 = conn.execute("SELECT * FROM results_history WHERE mrn=?", ("123",)).fetchall()
    rows_mrn_456 = conn.execute("SELECT * FROM results_history WHERE mrn=?", ("456",)).fetchall()
    conn.close()

    assert len(rows_mrn_123) == 1
    assert rows_mrn_123[0]["mrn"] == "123"
    assert rows_mrn_123[0]["date"] == "20240101120000"
    assert rows_mrn_123[0]["result"] == "4.5"

    assert len(rows_mrn_456) == 2

    assert flag_file.exists()

def test_initialise_db_loads():
    with patch("db_utils.create_tables") as mock_create_tables, \
         patch("db_utils.load_history_from_csv") as mock_load_csv, \
         patch("db_utils.os.makedirs") as mock_makedirs, \
         patch("db_utils.os.path.exists", return_value=False):

        initialise_db("fake_history.csv")

        mock_create_tables.assert_called_once()
        mock_load_csv.assert_called_once_with("fake_history.csv")

def test_initialise_db_skips_when_flag_exists():
    with patch("db_utils.create_tables") as mock_create_tables, \
         patch("db_utils.load_history_from_csv") as mock_load_csv, \
         patch("db_utils.os.makedirs") as mock_makedirs, \
         patch("db_utils.os.path.exists", return_value=True):

        from db_utils import initialise_db
        initialise_db("fake_history.csv")

        mock_create_tables.assert_called_once()
        mock_load_csv.assert_not_called()


def test_upsert_and_get_patient(temp_db):
    data = {
        "mrn": "123",
        "name": "Alice",
        "dob": "1990-01-01",
        "sex": "F",
        "admitted": 1,
    }

    upsert_patient(data)
    patient = get_patient("123")

    assert patient is not None
    assert patient["mrn"] == "123"
    assert patient["name"] == "Alice"
    assert patient["dob"] == "1990-01-01"
    assert patient["sex"] == "F"
    assert patient["admitted"] == 1


def test_upsert_updates_existing_patient(temp_db):
    upsert_patient({
        "mrn": "123",
        "name": "Alice",
        "dob": "1990-01-01",
        "sex": "F",
        "admitted": 1,
    })

    upsert_patient({
        "mrn": "123",
        "name": "Alice Smith",
        "dob": "1990-01-01",
        "sex": "F",
        "admitted": 0,
    })

    patient = get_patient("123")

    assert patient["name"] == "Alice Smith"
    assert patient["admitted"] == 0


def test_get_patient_returns_none_when_missing(temp_db):
    patient = get_patient("999")
    assert patient is None


def test_discharge_patient(temp_db):
    upsert_patient({
        "mrn": "123",
        "name": "Alice",
        "dob": "1990-01-01",
        "sex": "F",
        "admitted": 1,
    })

    discharge_patient("123")
    patient = get_patient("123")

    assert patient["admitted"] == 0


def test_insert_result(temp_db):
    insert_result("123", "2024-01-01", "4.5")

    conn = sqlite3.connect(temp_db)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT * FROM results_history WHERE mrn = ?",
        ("123",)
    ).fetchall()
    conn.close()

    assert len(rows) == 1
    assert rows[0]["mrn"] == "123"
    assert rows[0]["date"] == "2024-01-01"
    assert rows[0]["result"] == "4.5"
