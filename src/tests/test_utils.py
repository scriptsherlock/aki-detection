from datetime import date
import pytest
from unittest.mock import patch
from utils import calculate_age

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
