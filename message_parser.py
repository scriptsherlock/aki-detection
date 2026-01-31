import pandas as pd

from constants import ADMIT_MSG, DISCHARGE_MSG, BLOOD_TEST_MSG, PATIENTS_DB_PATH
from utils import read_csv, write_to_csv

class MessageParser:

    def __init__(self):
        pass 

    def run(self, message: str) -> None:
        parsed_message = self.parse(message)

        if "MSH" not in parsed_message:
            raise ValueError("MSH segment is missing")
        message_type = parsed_message["MSH"][8] # MSH field numbers are shifted by 1

        if message_type == ADMIT_MSG:
            self.admit_patient(parsed_message)
        elif message_type == DISCHARGE_MSG:
            pass 
        elif message_type == BLOOD_TEST_MSG:
            pass
        else:
            raise ValueError("Invalid message type!")
        
    def parse(self, message: str) -> dict:
        segments = message.split('\r')[:-1]
        segments = [s.split('|') for s in segments] 
        parsed_message = {s[0]: s for s in segments}
        return parsed_message

    def admit_patient(self, parsed_message: dict):

        patients_data = read_csv(PATIENTS_DB_PATH)
        new_entry = {
            'mrn': parsed_message['PID'][3],
            'name': parsed_message['PID'][5],
            'dob': parsed_message['PID'][7],
            'sex': parsed_message['PID'][8],
            'admitted': '1'
        }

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
