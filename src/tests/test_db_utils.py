import sqlite3
import pytest
from pathlib import Path

from db_utils import (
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
