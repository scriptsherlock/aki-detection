FROM ubuntu:noble
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get -yq install python3-pip python3-venv

# Copying files
COPY src/*.py /src/
COPY requirements.txt /src/
COPY src/lgbm_model/ /src/lgbm_model
COPY src/tests/ /src/tests/
COPY src/db/ /src/db/

# Create python environment
WORKDIR /src
RUN python3 -m venv /venv
RUN /venv/bin/pip3 install -r requirements.txt

# Run tests
RUN /venv/bin/pytest tests/

EXPOSE 8440
EXPOSE 8441

ENTRYPOINT ["/venv/bin/python3", "/venv/main.py"]
