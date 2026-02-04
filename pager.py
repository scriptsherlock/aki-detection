import urllib.request
import urllib.error
import os
import http
import sys
from dotenv import load_dotenv
load_dotenv()

def page(mrn: int, timestamp: str) -> bool:
    # Pager Address of format localhost:1234
    # Contains localhost and port number
    pager_address = os.getenv("PAGER_ADDRESS")

    data = f"{mrn},{timestamp}"
    data = data.encode("ascii")

    try:
        response = urllib.request.urlopen(
            url=f"http://{pager_address}/page",
            data=data
        )
        return response.status == http.HTTPStatus.OK
    except urllib.error.URLError as e:
        print(f"Failed to page {data}: {e.reason}", file=sys.stderr)
        return False