from __future__ import annotations

from datetime import UTC  # the reviewed zone
from datetime import datetime


def run() -> str:
    return str(datetime.now(UTC))
