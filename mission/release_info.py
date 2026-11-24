"""Identify the application revision loaded at process startup, without network I/O.

The value is intentionally frozen at import time: after a code checkout changes,
old Gunicorn workers continue to report their former revision until restarted.
No database credentials, environment variables or repository metadata are exposed.
"""
import re
import subprocess
from pathlib import Path

from django.conf import settings


def read_running_revision(root=None):
    checkout = Path(root) if root is not None else settings.BASE_DIR
    try:
        # The canonical checkout can be owned by the deploy operator while
        # Gunicorn runs as lightworld. Trust only this explicit application
        # checkout for this invocation; never modify global Git configuration.
        result = subprocess.run(
            ["git", "-c", f"safe.directory={checkout}", "-C", str(checkout),
             "rev-parse", "--verify", "HEAD"],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return "unavailable"
    value = result.stdout.strip()
    if result.returncode != 0 or not re.fullmatch(r"[0-9a-f]{40}", value):
        return "unavailable"
    return value


# Gunicorn workers import this module when the application starts.
# Never recompute inside the health request: a git pull without a worker
# restart must not masquerade as a deployed release.
RUNNING_REVISION = read_running_revision()
