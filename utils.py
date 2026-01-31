import os
import pandas as pd 

def read_csv(filepath: str) -> pd.DataFrame:
    if not os.path.isfile(filepath):
        raise FileNotFoundError(f"CSV file {filepath} not found.")
    data = pd.read_csv(filepath)
    return data

def write_to_csv(data: pd.DataFrame, filepath: str) -> None:
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    if os.path.isfile(filepath):
        data.to_csv(filepath, mode='a', header=False, index=False)
    else:
        data.to_csv(filepath, mode='w', header=True, index=False)
