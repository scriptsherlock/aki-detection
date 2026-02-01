import os
import pandas as pd 

def read_csv(filepath: str) -> pd.DataFrame:
    if not os.path.isfile(filepath):
        raise FileNotFoundError(f"CSV file {filepath} not found.")
    data = pd.read_csv(filepath, dtype=str)
    return data

def write_to_csv(data: pd.DataFrame, filepath: str) -> None:
    dirpath = os.path.dirname(filepath)
    if dirpath:
        os.makedirs(dirpath, exist_ok=True)
    data.to_csv(filepath, mode='w', header=True, index=False)
