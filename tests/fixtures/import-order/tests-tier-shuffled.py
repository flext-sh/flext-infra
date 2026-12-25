from __future__ import annotations

from examples import ExamplesDemo
import vendor10
from tests import TestsDemo
import json
from demo_pkg import DemoApi
import vendor2


def run() -> str:
    return json.dumps([
        vendor2.__name__,
        vendor10.__name__,
        DemoApi.__name__,
        ExamplesDemo.__name__,
        TestsDemo.__name__,
    ])
