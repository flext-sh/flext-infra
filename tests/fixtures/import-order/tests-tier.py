from __future__ import annotations

import json

import vendor2
import vendor10

from demo_pkg import DemoApi
from examples import ExamplesDemo
from tests import TestsDemo


def run() -> str:
    return json.dumps([
        vendor2.__name__,
        vendor10.__name__,
        DemoApi.__name__,
        ExamplesDemo.__name__,
        TestsDemo.__name__,
    ])
