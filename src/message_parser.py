import logging
import pandas as pd

from .constants import ADMIT_MSG, DISCHARGE_MSG, BLOOD_TEST_MSG
from .db_utils import get_patient, upsert_patient, discharge_patient, insert_result
from .utils import calculate_age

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
        data = {
            "mrn": parsed_message["PID"][3],
            "name": parsed_message["PID"][5],
            "dob": parsed_message["PID"][7],
            "sex": parsed_message["PID"][8],
            "admitted": 1,
        }
        upsert_patient(data)
        logger.info(f'Admitted patient {data["mrn"]}')

    def discharge_patient(self, parsed_message: dict) -> None:
        mrn = parsed_message["PID"][3]
        patient = get_patient(mrn)

        if not patient:
            logger.error("Patient with mrn %s does not exist", mrn)
            return

        discharge_patient(mrn)
        logger.info(f'Discharged patient {mrn}')

    def blood_test_result(self, parsed_message: dict) -> tuple[str, str, str]:
        mrn = parsed_message['PID'][3]
        insert_result(
            mrn=mrn,
            date=parsed_message["OBR"][7],
            result=parsed_message["OBX"][5],
        )
        # Fetch patients info
        patient = get_patient(mrn)
        if not patient:
            raise ValueError(f"Patient with mrn {mrn} not found")

        age = calculate_age(patient["dob"])
        logger.info(f'Predicting aki for patient {mrn}')
        return {
            "mrn": mrn,
            "sex": patient["sex"],
            "age": age,
        }

