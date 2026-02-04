FROM ubuntu:noble
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get -yq install python3-pip python3-venv

# Copying files
# COPY simulator.py message_parser.py constants.py /simulator/
# COPY simulator_test.py /simulator/
COPY *.py /simulator/
COPY requirements.txt /simulator/
COPY lgbm_model/ /simulator/lgbm_model
COPY tests/ /simulator/tests/
COPY db/ /simulator/db/

# Create python environment
WORKDIR /simulator
RUN python3 -m venv /simulator
RUN /simulator/bin/pip3 install -r requirements.txt

# Run tests
RUN /simulator/bin/pytest tests/
# RUN /simulator/bin/python3 simulator_test.py

COPY messages.mllp /data/
EXPOSE 8440
EXPOSE 8441
# ENTRYPOINT ["/simulator/bin/python3", "/simulator/simulator.py"]
# CMD ["--messages=/data/messages.mllp"]
ENTRYPOINT ["/simulator/bin/python3", "/simulator/main.py"]
CMD ["--port=7435"]
