# SWEMLS Coursework 3: Implementing inference
This projects implements an end-to-end machine learning system for detecting AKI from HL7 messages in a simulated hospital environment. The system listens to MLLP messages, parses patient events, runs interface using a trained LightGBM model, and triggers pager alerts when AKI is predicted.

## System Overview
The system consists of the following components :
- MLLP Listener
    - Connects to the simulator
    - Receives HL7 messages over TCP
    - Sends MLLP ACKs immediately after message receipt
- Message Parser
    - Parses HL7 messages
    - Handles:
        - Patient Admission
        - Patient Discharge
        - Blood test results
    - Maintains patient information using a DB backed storage.
- Inference Engine
    - Uses a pre-trained LightGBM model
    - Predicts whether a patient has AKI or not
- Pager Service
    - Sends HTTP requests to a pager endpoint whenever AKI is detected
- Dockerised Deployment
    - Entire document runs inside a Docker container

## Requirements

- Python : `3.12.3`
- Dependencies:
    - `numpy` 
    - `pandas` 
    - `scikit-learn` 
    - `lightgbm` 
    - `pytest`
    - `python-dotenv`
## Running Locally (with Simulator)
- Start the Simulator
```
python simulator.py --messages=messages.mllp
```
- Run the client
```
export MLLP_ADDRESS=localhost:8440
export PAGER_ADDRESS=localhost:8441
python main.py
```
## Running with Docker
- Build the image
```
docker build -t coursework3 .
```
- Run the Container
```
docker run \
    -e MLLP_ADDRESS=localhost:7435 \
    -e PAGER_ADDRESS=localhost:8441 \
    coursework3

```
## Running Unit Tests
This project includes unit tests to verify the correctness of key components.
-  To run the unit tests:
```
pytest tests
```

## Group members
- Ashmita Panesar (ap1625)
- Pooja Hiremath (ph625)
- Shreya Kumar (sk3925)
- Srihari Thirumaligai (sat25)
