"""Container health check: GET /api/health/ with a Host header Django accepts.

In production ALLOWED_HOSTS only lists the public domain, so a plain request to
127.0.0.1 would be rejected with 400. Use the first allowed host instead.
"""

import os
import sys
import urllib.request

hosts = [h.strip() for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost").split(",") if h.strip()]
host = next((h.lstrip(".") for h in hosts if h != "*"), "localhost")

request = urllib.request.Request("http://127.0.0.1:8000/api/health/", headers={"Host": host})
try:
    with urllib.request.urlopen(request, timeout=4) as response:
        sys.exit(0 if response.status == 200 else 1)
except Exception as exc:  # noqa: BLE001 - any failure means unhealthy
    print(f"unhealthy: {exc}", file=sys.stderr)
    sys.exit(1)
