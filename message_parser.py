import logging
import pandas as pd

from constants import (ADMIT_MSG, DISCHARGE_MSG, BLOOD_TEST_MSG, PATIENTS_DB_PATH, 
    RESULTS_HISTORY_FIELDS, RESULTS_HISTORY_DB_PATH)
from utils import read_csv, write_to_csv, append_csv_row, calculate_age

logger = logging.getLogger(__name__)
class MessageParser:

    def __init__(self):
        pass 

    def run(self, message: str) -> None:
        parsed_message = self.parse(message)

        if "MSH" not in parsed_message:
            raise ValueError("MSH segment is missing")
        message_type = parsed_message["MSH"][8] # MSH field numbers are shifted by 1

        is_test_result = False 
        patient = None

        if message_type == ADMIT_MSG:
            self.admit_patient(parsed_message)
        elif message_type == DISCHARGE_MSG:
            self.discharge_patient(parsed_message) 
        elif message_type == BLOOD_TEST_MSG:
            is_test_result = True
            patient = self.blood_test_result(parsed_message)
        else:
            raise ValueError("Invalid message type!")

        return is_test_result, patient
        
    def parse(self, message: str) -> dict:
        segments = message.split('\r')[:-1]
        segments = [s.split('|') for s in segments] 
        parsed_message = {s[0]: s for s in segments}
        return parsed_message

    def admit_patient(self, parsed_message: dict) -> None:

        patients_data = read_csv(PATIENTS_DB_PATH)
        new_entry = {
            'mrn': parsed_message['PID'][3],
            'name': parsed_message['PID'][5],
            'dob': parsed_message['PID'][7],
            'sex': parsed_message['PID'][8],
            'admitted': '1'
        }

        # Update info of existing patient
        if new_entry['mrn'] in patients_data['mrn'].values:
            for column in new_entry.keys():
                patients_data.loc[patients_data['mrn'] == new_entry['mrn'], column] = new_entry[column]
        # Add new patient entry
        else:
            patients_data = pd.concat([patients_data, pd.DataFrame([new_entry])], ignore_index=True)

        write_to_csv(patients_data, PATIENTS_DB_PATH)
        logger.info(f'Admitted patient {new_entry["mrn"]}')

    def discharge_patient(self, parsed_message: dict) -> None:
        patients_data = read_csv(PATIENTS_DB_PATH)
        mrn = parsed_message['PID'][3]
        if mrn not in patients_data['mrn'].values:
            logger.error(f'Patient with mrn {mrn} does not exist in our records!')
        else:
            patients_data.loc[patients_data['mrn'] == mrn, 'admitted'] = '0'
        write_to_csv(patients_data, PATIENTS_DB_PATH) 
        logger.info(f'Discharged patient {mrn}')

    def blood_test_result(self, parsed_message: dict) -> tuple[str, str, str]:

        # Add new entry to results db
        mrn = parsed_message['PID'][3]
        new_entry = {
            'mrn': mrn,
            'date': parsed_message['OBR'][7],
            'result': parsed_message['OBX'][5]
        }
        append_csv_row(filepath=RESULTS_HISTORY_DB_PATH, row=new_entry, fieldnames=RESULTS_HISTORY_FIELDS)
        
        # Fetch patients info
        patients_data = read_csv(PATIENTS_DB_PATH)
        if mrn not in patients_data['mrn'].values:
            raise ValueError(f"Patient with mrn {mrn} not present in hospital database. Cannot make aki prediction.")
        patient = patients_data.loc[patients_data['mrn'] == mrn].iloc[0]
        sex = patient['sex']
        age = calculate_age(patient['dob'])
        logger.info(f'Predicting aki for patient {mrn}')
        return {'mrn': mrn, 'sex': sex, 'age': age}

