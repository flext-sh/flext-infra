"""Physical consumers of assertion binding scopes.

Copyright (c) 2026 Datacosmos. All rights reserved.
SPDX-License-Identifier: MIT
"""

from collections.abc import Callable
from tests import tm

shared = 1


def probe_message() -> int:
    tm.that(shared, none=False, msg="shared := 0")
    return shared


def probe_comment() -> int:
    tm.that(shared, none=False)  # shared := 0
    return shared


def probe_walrus() -> int:
    if (shared := 2) > 0:
        shared = tm.instance(shared, int)
        shared = tm.not_none(shared)
    return shared


def probe_comprehension() -> tuple[int, int]:
    values = [(shared := value) for value in (3,)]
    shared = tm.not_none(shared)
    return shared, values[0]


def probe_lambda(factory: Callable[[], int] = lambda: (shared := 4)) -> tuple[int, ...]:
    value = (lambda: (shared := 5))()
    tm.that(shared, none=False)
    return shared, factory(), value


def probe_nested() -> tuple[int, int]:
    def nested() -> int:
        if (shared := 6) > 0:
            shared = tm.not_none(shared)
        return shared

    tm.that(shared, none=False)
    return shared, nested()


evidence = {
    "message": (probe_message(), shared),
    "comment": (probe_comment(), shared),
    "walrus": (probe_walrus(), shared),
    "comprehension": (*probe_comprehension(), shared),
    "lambda": (*probe_lambda(), shared),
    "nested": (*probe_nested(), shared),
}
