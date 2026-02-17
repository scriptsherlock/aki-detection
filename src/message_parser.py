import logging
import pandas as pd
from typing import Dict, Tuple, Optional, Any

from constants import ADMIT_MSG, DISCHARGE_MSG, BLOOD_TEST_MSG
from db_utils import get_patient, upsert_patient, discharge_patient, insert_result
from utils import calculate_age, is_float, is_valid_HL7_timestamp

logger = logging.getLogger(__name__)
class MessageParser:

    def __init__(self):
        pass 

    def run(self, message: str) -> Tuple[bool, Optional[Dict[str, Any]]]:
        """
        Parse and process an incoming HL7 message.

        Depending on the message type, this method will:
        - Admit a patient
        - Discharge a patient
        - Process a blood test result

        Parameters
        ----------
        message : str
            Raw HL7 message string.

        Returns
        -------
        Tuple[bool, Optional[Dict[str, Any]]]
            - is_test_result: True if the message is a blood test result.
            - patient: Patient info dict for blood test messages, otherwise None.

        Raises
        ------
        ValueError
            If the MSH segment is missing or the message type is invalid.
        """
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
        
    def parse(self, message: str) -> Dict[str, list[str]]:
        """
        Parse a raw HL7 message into a dictionary of segments.

        Parameters
        ----------
        message : str
            Raw HL7 message string.

        Returns
        -------
        Dict[str, list[str]]
            Dictionary mapping segment names (e.g. 'MSH', 'PID')
            to their pipe-delimited fields.
        """
        segments = message.split('\r')[:-1]
        segments = [s.split('|') for s in segments] 
        parsed_message = {s[0]: s for s in segments}
        return parsed_message

    def admit_patient(self, parsed_message: Dict[str, list[str]]) -> None:
        """
        Admit a patient by inserting or updating their record.

        Parameters
        ----------
        parsed_message : Dict[str, list[str]]
            Parsed HL7 message containing PID information.
        """
        data = {
            "mrn": parsed_message["PID"][3],
            "name": parsed_message["PID"][5],
            "dob": parsed_message["PID"][7],
            "sex": parsed_message["PID"][8],
            "admitted": 1,
        }
        upsert_patient(data)
        logger.info(f'Admitted patient {data["mrn"]}')

    def discharge_patient(self, parsed_message: Dict[str, list[str]]) -> None:
        """
        Discharge a patient if they exist in the database.

        Parameters
        ----------
        parsed_message : Dict[str, list[str]]
            Parsed HL7 message containing PID information.
        """
        mrn = parsed_message["PID"][3]
        patient = get_patient(mrn)

        if not patient:
            raise ValueError(f"Patient with mrn {mrn} not found.")

        discharge_patient(mrn)
        logger.info(f'Discharged patient {mrn}')

    def blood_test_result(self, parsed_message: Dict[str, list[str]]) -> Dict[str, Any]:
        """
        Store a blood test result and return patient metadata
        needed for AKI prediction.

        Parameters
        ----------
        parsed_message : Dict[str, list[str]]
            Parsed HL7 message containing PID, OBR, and OBX segments.

        Returns
        -------
        Dict[str, Any]
            Dictionary containing:
            - mrn : str
            - sex : str
            - age : int

        Raises
        ------
        ValueError
            If the patient does not exist in the database.
        """
        mrn = parsed_message['PID'][3]
        date = parsed_message["OBR"][7]
        result = parsed_message["OBX"][5]

        if not is_float(result):
            raise ValueError(f"Received blood test result of invalid datatype, it must be float. Incorrect value: {result}")
        if not is_valid_HL7_timestamp(date):
            raise ValueError(f"Received blood test timestamp of invalid date format, it must be yyyymmddhhmmss. Incorrect value: {date}")

        insert_result(
            mrn=mrn,
            date=date,
            result=result,
        )
        
        patient = get_patient(mrn)
        if not patient:
            raise ValueError(f"Patient with mrn {mrn} not found.")

        age = calculate_age(patient["dob"])
        logger.info(f'Predicting aki for patient {mrn}')
        return {
            "mrn": mrn,
            "sex": patient["sex"],
            "age": age,
        }

