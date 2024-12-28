"""Whether the service of this container answers, for Docker."""

import os
import urllib.request

request = urllib.request.Request(
    "http://127.0.0.1:8000/api/health", headers={"Host": os.environ["BACKEND_SERVICE"]}
)
urllib.request.urlopen(request, timeout=5)
