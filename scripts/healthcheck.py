"""Application health check used by container runtimes."""

from __future__ import annotations

import os
import sys
import urllib.request


def main() -> int:
    host = os.getenv("HEALTHCHECK_HOST", "127.0.0.1")
    port = os.getenv("PORT", "5000")
    url = f"http://{host}:{port}/health"

    try:
        with urllib.request.urlopen(url, timeout=5) as response:
            return 0 if 200 <= response.status < 300 else 1
    except Exception:
        return 1


if __name__ == "__main__":
    sys.exit(main())
