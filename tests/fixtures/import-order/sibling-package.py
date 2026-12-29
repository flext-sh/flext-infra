from __future__ import annotations

import json

import rich

import alpha_pkg


def run() -> str:
    return json.dumps([rich.__name__, alpha_pkg.__name__])
