import os
import pandas as pd
import pytest

from utils import read_csv, write_to_csv

def test_read_csv_no_file():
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