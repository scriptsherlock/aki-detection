from message_parser import MessageParser
from lgbm_model.predict import InferenceEngine

# TODO: REMOVE AFTER LISTENER IS ADDED
admit_msg = "MSH|^~\\&|SIMULATION|SOUTH RIVERSIDE|||202401201630||ADT^A01|||2.5\r"
admit_msg += "PID|1||189386394||ELIZABETH HOLMES||19840203|F\r"
admit_msg += "NK1|1|SUNNY BALWANI|PARTNER\r"

blood_test_msg = "MSH|^~\\&|SIMULATION|SOUTH RIVERSIDE|||202401201800||ORU^R01|||2.5\r"
blood_test_msg += "PID|1||189386394\r"
blood_test_msg += "OBR|1||||||20240120224300\r"
blood_test_msg += "OBX|1|SN|CREATININE||103.4\r"

def main():
    raw_message = blood_test_msg
    # TODO: initialize listener object
    message_parser = MessageParser()
    inference_engine = InferenceEngine()
    # TODO: initialize pager object

    is_test_result, patient_data = message_parser.run(raw_message)
    if is_test_result:
        pred, proba, mrn, latest_test_date = inference_engine.predict(patient_data)
        print(f'Prediction: {pred}, {proba}, {mrn}, {latest_test_date}')
        if pred == 'y':
            # PAGE HERE
            pass

if __name__ == "__main__":
    main()

