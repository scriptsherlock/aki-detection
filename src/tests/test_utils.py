from datetime import date
import pytest
import socket
from unittest.mock import patch, MagicMock

from utils import (
    calculate_age,
    is_float,
    is_valid_HL7_timestamp,
    parse_arguments,
    send_ack
)

def test_calculate_age():
    with patch("utils.date") as mock_date:
        mock_date.today.return_value = date(2026, 5, 1)
        mock_date.side_effect = lambda *args, **kwargs: date(*args, **kwargs)  # so date(...) still works

        assert calculate_age("20000201") == 26
        assert calculate_age("20001201") == 25


def test_calculate_age_invalid_input():
    with pytest.raises(ValueError):
        calculate_age('19993101')

    with pytest.raises(ValueError):
        calculate_age('199911')

    with pytest.raises(ValueError):
        calculate_age('jan31')

@pytest.mark.parametrize(
    "value,expected",
    [
        ("123", True),
        ("12.34", True),
        ("-56.7", True),
        ("abc", False),
        ("", False),
        (None, False),
    ]
)
def test_is_float(value, expected):
    assert is_float(value) == expected

@pytest.mark.parametrize(
    "timestamp,expected",
    [
        ("20260217123045", True),  
        ("20260217", False),       
        ("2026-02-17 12:30:45", False),
        ("abcdef", False),
        ("", False),
        (None, False),
    ]
)
def test_is_valid_HL7_timestamp(timestamp, expected):
    assert is_valid_HL7_timestamp(timestamp) == expected

def test_parse_arguments(monkeypatch):
    monkeypatch.setattr(
        "sys.argv",
        ["program_name", "--history", "/custom/path.csv"]
    )
    args = parse_arguments()
    assert args.history == "/custom/path.csv"

def test_parse_arguments_default_behaviour(monkeypatch):
    monkeypatch.setattr(
        "sys.argv",
        ["program_name"]
    )
    args = parse_arguments()
    assert args.history == "/data/history.csv"

def test_send_ack():
    mock_socket = MagicMock(spec=socket.socket)
    send_ack(mock_socket)

    mock_socket.sendall.assert_called_once()
    sent_data = mock_socket.sendall.call_args[0][0]

    # Should start with 0x0b and end with 0x1c 0x0d
    assert sent_data.startswith(b"\x0b")
    assert sent_data.endswith(b"\x1c\x0d")

    # Should contain 'MSH' and 'MSA'
    assert b"MSH" in sent_data
    assert b"MSA" in sent_data
