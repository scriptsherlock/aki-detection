import pandas as pd
import pytest
from unittest.mock import patch, MagicMock

from constants import ADMIT_MSG, DISCHARGE_MSG, BLOOD_TEST_MSG
from message_parser import MessageParser

admit_msg = "MSH|^~\\&|SIMULATION|SOUTH RIVERSIDE|||202401201630||ADT^A01|||2.5\r"
admit_msg += "PID|1||478237423||ELIZABETH HOLMES||19840203|F\r"
admit_msg += "NK1|1|SUNNY BALWANI|PARTNER\r"

discharge_msg = "MSH|^~\\&|SIMULATION|SOUTH RIVERSIDE|||202401221000||ADT^A03|||2.5\r"
discharge_msg += "PID|1||478237423\r"

blood_test_msg = "MSH|^~\\&|SIMULATION|SOUTH RIVERSIDE|||202401201800||ORU^R01|||2.5\r"
blood_test_msg += "PID|1||478237423\r"
blood_test_msg += "OBR|1||||||202401202243\r"
blood_test_msg += "OBX|1|SN|CREATININE||103.4\r"

@pytest.fixture
def message_parser():
    return MessageParser()

@pytest.fixture
def mock_patients_db():
    return pd.DataFrame([
        {'mrn': '123', 'name': 'ALICE', 'dob': '20000101', 'sex': 'F', 'admitted': '1'},
        {'mrn': '124', 'name': 'BOB', 'dob': '19990505', 'sex': 'M', 'admitted': '0'}
    ])

def test_parser_logic(message_parser):
    expected_output = {
        'MSH' : ['MSH', '^~\\&', 'SIMULATION', 'SOUTH RIVERSIDE', '', '', '202401201630', '', 'ADT^A01', '', '', '2.5'],
        'PID' : ['PID', '1', '', '478237423', '', 'ELIZABETH HOLMES', '', '19840203', 'F'],
        'NK1' : ['NK1', '1', 'SUNNY BALWANI', 'PARTNER']
    }
    output = message_parser.parse(admit_msg)
    assert output == expected_output

    expected_output = {
        'MSH' : ['MSH', '^~\\&', 'SIMULATION', 'SOUTH RIVERSIDE', '', '', '202401201800', '', 'ORU^R01', '', '', '2.5'],
        'PID' : ['PID', '1', '', '478237423'],
        'OBR' : ['OBR', '1', '', '', '', '', '', '202401202243'],
        'OBX' : ['OBX', '1', 'SN', 'CREATININE', '', '103.4']
    }
    output = message_parser.parse(blood_test_msg)
    assert output == expected_output


@pytest.mark.parametrize(
    "msg_type,expected_method",
    [
        (ADMIT_MSG, "admit_patient"),
        (DISCHARGE_MSG, "discharge_patient"),
        (BLOOD_TEST_MSG, "blood_test_result"),
    ]
)
def test_run_calls_correct_method(message_parser, msg_type, expected_method):
    message_parser.parse = MagicMock(return_value={"MSH": [None]*8 + [msg_type]})

    with patch.object(message_parser, expected_method) as mock_method:
        is_test_result, _ = message_parser.run("dummy message")
        mock_method.assert_called_once_with(message_parser.parse.return_value)
        if msg_type == BLOOD_TEST_MSG:
            assert is_test_result == True
        else:
            assert is_test_result == False

def test_run_missing_msh(message_parser):
    message_parser.parse = MagicMock(return_value={})  # no MSH
    with pytest.raises(ValueError):
        message_parser.run("dummy message")

def test_run_invalid_message_type(message_parser):
    message_parser.parse = MagicMock(return_value={"MSH": [None]*8 + ["INVALID"]})
    with pytest.raises(ValueError):
        message_parser.run("dummy message")

@patch("message_parser.upsert_patient")
def test_admit_patient_calls_upsert(mock_upsert, message_parser):
    parsed_msg = {
        "MSH": ["MSH", "", "", "", "", "", "", "", ADMIT_MSG],
        "PID": ["PID", "1", "", "125", "", "NEW NAME", "", "19840203", "F"],
    }

    message_parser.admit_patient(parsed_msg)

    mock_upsert.assert_called_once_with({
        "mrn": "125",
        "name": "NEW NAME",
        "dob": "19840203",
        "sex": "F",
        "admitted": 1,
    })

@patch("message_parser.discharge_patient")
@patch("message_parser.get_patient")
def test_discharge_existing_patient(mock_get_patient, mock_discharge, message_parser):
    mock_get_patient.return_value = {
        "mrn": "123",
        "name": "Alice",
        "dob": "19900101",
        "sex": "F",
        "admitted": 1,
    }

    parsed_msg = {
        "MSH": ["MSH", "", "", "", "", "", "", "", DISCHARGE_MSG],
        "PID": ["PID", "1", "", "123"],
    }

    message_parser.discharge_patient(parsed_msg)

    mock_get_patient.assert_called_once_with("123")
    mock_discharge.assert_called_once_with("123")

@patch("message_parser.discharge_patient")
@patch("message_parser.get_patient")
def test_discharge_nonexistent_patient(mock_get_patient, mock_discharge, message_parser):
    mock_get_patient.return_value = None

    parsed_msg = {
        "MSH": ["MSH", "", "", "", "", "", "", "", DISCHARGE_MSG],
        "PID": ["PID", "1", "", "999"],
    }

    with pytest.raises(ValueError):
        message_parser.discharge_patient(parsed_msg)

    mock_get_patient.assert_called_once_with("999")
    mock_discharge.assert_not_called()


@patch("message_parser.calculate_age")
@patch("message_parser.get_patient")
@patch("message_parser.insert_result")
def test_blood_test_result_valid_patient(mock_insert_result, mock_get_patient, mock_calculate_age, message_parser):
    mock_get_patient.return_value = {
        "mrn": "123",
        "dob": "19980101",
        "sex": "F",
    }
    mock_calculate_age.return_value = 26

    parsed_msg = {
        "MSH": ["MSH", "", "", "", "", "", "", "", BLOOD_TEST_MSG],
        "PID": ["PID", "1", "", "123"],
        "OBR": ["OBR", "", "", "", "", "", "", "202401202243"],
        "OBX": ["OBX", "", "", "", "", "105"],
    }

    result = message_parser.blood_test_result(parsed_msg)

    mock_insert_result.assert_called_once_with(
        mrn="123",
        date="202401202243",
        result="105",
    )

    assert result == {
        "mrn": "123",
        "sex": "F",
        "age": 26,
    }

@patch("message_parser.get_patient")
@patch("message_parser.insert_result")
def test_blood_test_result_invalid_patient(mock_insert_result, mock_get_patient, message_parser):
    mock_get_patient.return_value = None

    parsed_msg = {
        "MSH": ["MSH", "", "", "", "", "", "", "", BLOOD_TEST_MSG],
        "PID": ["PID", "1", "", "999"],
        "OBR": ["OBR", "", "", "", "", "", "", "202401202243"],
        "OBX": ["OBX", "", "", "", "", "103.4"],
    }

    with pytest.raises(ValueError):
        message_parser.blood_test_result(parsed_msg)

    mock_insert_result.assert_called_once_with(
        mrn="999",
        date="202401202243",
        result="103.4",
    )

@patch("message_parser.get_patient")
@patch("message_parser.insert_result")
def test_blood_test_result_invalid_data_received(mock_insert_result, mock_get_patient, message_parser):
    mock_get_patient.return_value = None

    parsed_msg = {
        "MSH": ["MSH", "", "", "", "", "", "", "", BLOOD_TEST_MSG],
        "PID": ["PID", "1", "", "123"],
        "OBR": ["OBR", "", "", "", "", "", "", "202401202243"],
        "OBX": ["OBX", "", "", "", "", "not a float"],
    }

    with pytest.raises(ValueError):
        message_parser.blood_test_result(parsed_msg)

    parsed_msg["OBX"][5] = 2
    parsed_msg["OBR"][7] = "20240112"
    with pytest.raises(ValueError):
        message_parser.blood_test_result(parsed_msg)
