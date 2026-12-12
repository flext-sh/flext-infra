"""Physical consumers of assertion binding scopes.

Copyright (c) 2026 Datacosmos. All rights reserved.
SPDX-License-Identifier: MIT
"""

from collections.abc import Callable

shared = 1


def probe_message() -> int:
    assert shared is not None, "shared := 0"
    return shared


def probe_comment() -> int:
    assert shared is not None  # shared := 0
    return shared


def probe_walrus() -> int:
    if (shared := 2) > 0:
        assert isinstance(shared, int)
        assert shared is not None
    return shared


def probe_comprehension() -> tuple[int, int]:
    values = [(shared := value) for value in (3,)]
    assert shared is not None
    return shared, values[0]


def probe_lambda(factory: Callable[[], int] = lambda: (shared := 4)) -> tuple[int, ...]:
    value = (lambda: (shared := 5))()
    assert shared is not None
    return shared, factory(), value


def probe_nested() -> tuple[int, int]:
    def nested() -> int:
        if (shared := 6) > 0:
            assert shared is not None
        return shared

    assert shared is not None
    return shared, nested()


evidence = {
    "message": (probe_message(), shared),
    "comment": (probe_comment(), shared),
    "walrus": (probe_walrus(), shared),
    "comprehension": (*probe_comprehension(), shared),
    "lambda": (*probe_lambda(), shared),
    "nested": (*probe_nested(), shared),
}
