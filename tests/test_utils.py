import csv
from datetime import date
import os
import pandas as pd
import pytest
from tempfile import NamedTemporaryFile
from unittest.mock import patch


from src.utils import read_csv, write_to_csv, append_csv_row, calculate_age

def test_read_csv_file_not_found():
    filepath = "random.csv"
    with pytest.raises(FileNotFoundError):
        read_csv(filepath) 

def test_read_csv_normal():
    filepath = "./tests/mock_data/test_data.csv"
    df = read_csv(filepath)
    assert len(df) == 1
    assert all(dtype == "object" for dtype in df.dtypes)

def test_write_to_csv():
    filepath = "tests_patients.csv"

    df = pd.DataFrame([
        {"mrn": "123", "name": "ALICE"},
        {"mrn": "124", "name": "BOB"},
    ])

    write_to_csv(df, filepath)
    assert os.path.exists(filepath)
    os.remove(filepath)

def test_append_csv_row():
    # Create a temporary CSV file
    with NamedTemporaryFile(mode='w+', delete=False, newline='', encoding='utf-8') as tmp:
        tmp_file = tmp.name
        fieldnames = ['name', 'age']
        writer = csv.DictWriter(tmp, fieldnames=fieldnames)
        writer.writeheader() 

    row = {'name': 'Alice', 'age': '30'}
    append_csv_row(tmp_file, row, fieldnames)

    # Read the file and check the row was appended
    with open(tmp_file, mode='r', newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        assert len(rows) == 1
        assert rows[0] == row

    os.remove(tmp_file)


def test_append_csv_row_file_not_found():
    filepath = "random.csv"
    row = {'name': 'Bob', 'age': '25'}
    fieldnames = ['name', 'age']

    with pytest.raises(FileNotFoundError):
        append_csv_row(filepath, row, fieldnames)

def test_calculate_age():
    with patch("src.utils.date") as mock_date:
        mock_date.today.return_value = date(2026, 5, 1)
        mock_date.side_effect = lambda *args, **kwargs: date(*args, **kwargs)  # so date(...) still works

        assert calculate_age("20000201") == 26
        assert calculate_age("20001201") == 25


def test_calculate_age_invalid_input():
    with pytest.raises(ValueError):
        calculate_age('19993101')

    with pytest.raises(ValueError):
        calculate_age('199911')

    with pytest.raises(ValueError):
        calculate_age('jan31')
