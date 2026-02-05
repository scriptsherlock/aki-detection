from datetime import date

def calculate_age(dob: str) -> int:
    if len(dob) != 8 or not dob.isdigit():
        raise ValueError("Invalid date format. Expecting 'yyyymmdd'")
    try:
        birth = date(int(dob[:4]), int(dob[4:6]), int(dob[6:8]))
    except ValueError as e:
        raise ValueError("Invalid date value provided")
        
    today = date.today()
    return today.year - birth.year - (
        (today.month, today.day) < (birth.month, birth.day)
    )

