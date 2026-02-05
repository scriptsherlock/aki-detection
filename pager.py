import urllib.request
import urllib.error
import os
import http
import sys
from dotenv import load_dotenv
import logging
load_dotenv()

logger = logging.getLogger(__name__)

def page(mrn: int, timestamp: str) -> bool:
    # Pager Address of format localhost:1234
    # Contains localhost and port number
    pager_address = os.getenv("localhost:8441")

    data = f"{mrn},{timestamp}"
    data = data.encode("ascii")

    try:
        response = urllib.request.urlopen(
            url=f"http://{pager_address}/page",
            data=data
        )
        return response.status == http.HTTPStatus.OK
    except urllib.error.URLError as e:
        logger.error(f"Failed to page {data}: {e.reason}")
        return False