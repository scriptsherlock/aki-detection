from enum import Enum 

class MSG_TYPE(Enum):
    ADMIT = "ADT^A01"
    DISCHARGE =  "ADT^A03"
    BLOOD_TEST = "ORU^R01"

PATIENTS_DB_PATH = 'db/patients.csv'