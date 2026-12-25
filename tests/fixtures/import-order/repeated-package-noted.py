from __future__ import annotations

from datetime import datetime
# the reviewed zone
from datetime import UTC


def run() -> str:
    return str(datetime.now(UTC))
