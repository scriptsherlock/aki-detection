import pandas as pd
import pytest
from unittest.mock import patch, MagicMock

# from constants import ADMIT_MSG, DISCHARGE_MSG, BLOOD_TEST_MSG, RESULTS_HISTORY_DB_PATH, RESULTS_HISTORY_FIELDS
# from message_parser import MessageParser
# from utils import read_csv, write_to_csv

# admit_msg = "MSH|^~\\&|SIMULATION|SOUTH RIVERSIDE|||202401201630||ADT^A01|||2.5\r"
# admit_msg += "PID|1||478237423||ELIZABETH HOLMES||19840203|F\r"
# admit_msg += "NK1|1|SUNNY BALWANI|PARTNER\r"

# discharge_msg = "MSH|^~\\&|SIMULATION|SOUTH RIVERSIDE|||202401221000||ADT^A03|||2.5\r"
# discharge_msg += "PID|1||478237423\r"

# blood_test_msg = "MSH|^~\\&|SIMULATION|SOUTH RIVERSIDE|||202401201800||ORU^R01|||2.5\r"
# blood_test_msg += "PID|1||478237423\r"
# blood_test_msg += "OBR|1||||||202401202243\r"
# blood_test_msg += "OBX|1|SN|CREATININE||103.4\r"

@pytest.fixture
def message_parser():
    return MessageParser()

@pytest.fixture
def mock_patients_db():
    return pd.DataFrame([
        {'mrn': '123', 'name': 'ALICE', 'dob': '20000101', 'sex': 'F', 'admitted': '1'},
        {'mrn': '124', 'name': 'BOB', 'dob': '19990505', 'sex': 'M', 'admitted': '0'}
    ])

# TODO: fix tests
"""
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

@patch('message_parser.read_csv')
@patch('message_parser.write_to_csv')
def test_admit_new_patient(mock_write, mock_read, message_parser, mock_patients_db):
    input_parsed_msg = {
        'MSH' : ['MSH', '^~\\&', 'SIMULATION', 'SOUTH RIVERSIDE', '', '', '202401201630', '', 'ADT^A01', '', '', '2.5'],
        'PID' : ['PID', '1', '', '125', '', 'NEW NAME', '', '19840203', 'F']
    }
    mock_read.return_value = mock_patients_db

    message_parser.admit_patient(input_parsed_msg)

    mock_read.assert_called_once()
    mock_write.assert_called_once()

    updated_df = mock_write.call_args[0][0]

    assert '125' in updated_df["mrn"].values
    assert len(updated_df) == (len(mock_patients_db) + 1)
    
    new_row = dict(updated_df.loc[updated_df['mrn'] == '125'].iloc[0])
    assert new_row == {'mrn': '125', 'name': 'NEW NAME', 'dob': '19840203', 'sex': 'F', 'admitted': '1'}


@patch('message_parser.read_csv')
@patch('message_parser.write_to_csv')
def test_admit_update_existing_patient(mock_write, mock_read, message_parser, mock_patients_db):
    input_parsed_msg = {
        'MSH' : ['MSH', '^~\\&', 'SIMULATION', 'SOUTH RIVERSIDE', '', '', '202401201630', '', 'ADT^A01', '', '', '2.5'],
        'PID' : ['PID', '1', '', '124', '', 'BOB', '', '19990605', 'M']
    }
    mock_read.return_value = mock_patients_db
    message_parser.admit_patient(input_parsed_msg)

    updated_df = mock_write.call_args[0][0]
    assert '124' in updated_df["mrn"].values
    assert len(updated_df) == len(mock_patients_db)

    updated_row = updated_df.loc[updated_df['mrn'] == '124'].iloc[0]
    assert updated_row['admitted'] == '1'


discharge_msg = "MSH|^~\\&|SIMULATION|SOUTH RIVERSIDE|||202401221000||ADT^A03|||2.5\r"
discharge_msg += "PID|1||478237423\r"

@patch('message_parser.read_csv')
@patch('message_parser.write_to_csv')
def test_patient_discharge(mock_write, mock_read, message_parser, mock_patients_db):
    input_parsed_msg = {
        'MSH' : ['MSH', '^~\\&', 'SIMULATION', 'SOUTH RIVERSIDE', '', '', '202401201630', '', 'ADT^A03', '', '', '2.5'],
        'PID' : ['PID', '1', '', '123']
    }
    mock_read.return_value = mock_patients_db
    message_parser.discharge_patient(input_parsed_msg)

    updated_df = mock_write.call_args[0][0]
    assert len(updated_df) == len(mock_patients_db)

    updated_row = updated_df.loc[updated_df['mrn'] == '123'].iloc[0]
    assert updated_row['admitted'] == '0'

@patch('message_parser.read_csv')
@patch('message_parser.write_to_csv')
def test_nonexistent_patient_discharge(mock_write, mock_read, message_parser, mock_patients_db):
    input_parsed_msg = {
        'MSH' : ['MSH', '^~\\&', 'SIMULATION', 'SOUTH RIVERSIDE', '', '', '202401201630', '', 'ADT^A01', '', '', '2.5'],
        'PID' : ['PID', '1', '', '130', '', 'NEW', '', '19990605', 'M']
    }
    mock_read.return_value = mock_patients_db
    message_parser.discharge_patient(input_parsed_msg)

    updated_df = mock_write.call_args[0][0]
    assert updated_df.equals(mock_patients_db)

@patch('message_parser.calculate_age')
@patch('message_parser.append_csv_row')
@patch('message_parser.read_csv')
def test_blood_test_result(mock_read, mock_append, mock_calculate_age, message_parser, mock_patients_db):
    input_parsed_msg = {
        'MSH' : ['MSH', '^~\\&', 'SIMULATION', 'SOUTH RIVERSIDE', '', '', '202401201800', '', 'ORU^R01', '', '', '2.5'],
        'PID' : ['PID', '1', '', '123'],
        'OBR' : ['OBR', '1', '', '', '', '', '', '202401202243'],
        'OBX' : ['OBX', '1', 'SN', 'CREATININE', '', '105']
    }
    mock_read.return_value = mock_patients_db
    mock_calculate_age.return_value = 26
    return_value = message_parser.blood_test_result(input_parsed_msg)
    mock_append.assert_called_once_with(
            filepath=RESULTS_HISTORY_DB_PATH, 
            row={'mrn': '123', 'date': '202401202243', 'result': '105'}, 
            fieldnames=RESULTS_HISTORY_FIELDS
        )
    assert return_value == {'mrn': '123', 'sex': 'F', 'age': 26}

@patch('message_parser.append_csv_row')
@patch('message_parser.read_csv')
def test_blood_test_result_invalid_patient(mock_read, mock_append, message_parser, mock_patients_db):
    input_parsed_msg = {
        'MSH' : ['MSH', '^~\\&', 'SIMULATION', 'SOUTH RIVERSIDE', '', '', '202401201800', '', 'ORU^R01', '', '', '2.5'],
        'PID' : ['PID', '1', '', '130'],
        'OBR' : ['OBR', '1', '', '', '', '', '', '202401202243'],
        'OBX' : ['OBX', '1', 'SN', 'CREATININE', '', '103.4']
    }
    mock_read.return_value = mock_patients_db

    with pytest.raises(ValueError):
        message_parser.blood_test_result(input_parsed_msg)

    mock_append.assert_called_once_with(
        filepath=RESULTS_HISTORY_DB_PATH, 
        row={'mrn': '130', 'date': '202401202243', 'result': '103.4'}, 
        fieldnames=RESULTS_HISTORY_FIELDS
    )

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
"""