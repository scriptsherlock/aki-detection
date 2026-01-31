import pandas as pd

from constants import MSG_TYPE, PATIENTS_DB_PATH
from utils import read_csv, write_to_csv

class MessageParser:

    def __init__(self):
        pass 

    def run(self, message: str) -> None:
        parsed_message = self.parse(message)

        if "MSH" not in parsed_message:
            raise ValueError("MSH segment is missing")
        message_type = parsed_message["MSH"][9]

        if message_type == MSG_TYPE.ADMIT:
            self.admit_patient(parsed_msg)
        elif message_type == MSG_TYPE.DISCHARGE:
            pass 
        elif message_type == MSG_TYPE.BLOOD_TEST:
            pass
        else:
            raise ValueError("Invalid message type!")
        
    def parse(self, message: str) -> dict:
        segments = message.split('\r')[:-1]
        segments = [s.split('|') for s in segments] 
        parsed_message = {s[0]: s for s in segments}
        return parsed_message

    def admit_patient(self, parsed_message: dict):
        # Read the whole csv
        patients_data = read_csv(PATIENTS_DB_PATH)

        # Create new entry
        new_entry = {
            'mrn': parsed_message['PID'][3],
            'name': parsed_message['PID'][5],
            'dob': parsed_message['PID'][7],
            'sex': parsed_message['PID'][8],
            'admitted': '1'
        }

        # If patient exists update entry, else create a new one
        if new_entry['mrn'] in patients_data['mrn'].values:
            for column in new_entry.keys():
                patients_data.loc[patients_data['mrn'] == new_entry['mrn'], column] = new_entry[column]
        else:
            patients_data = pd.concat([patients_data, pd.DataFrame([new_entry])], ignore_index=True)

        write_to_csv(patients_data, PATIENTS_DB_PATH)

    def discharge_patient(self, parsed_msg: dict):
        pass 

    def blood_test_result(self, parsed_msg: dict):
        pass
