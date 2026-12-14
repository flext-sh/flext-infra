"""Physical consumers of membership order, failures and local bindings.

Copyright (c) 2026 Datacosmos. All rights reserved.
SPDX-License-Identifier: MIT
"""

events: list[str] = []
contained = False
failure = ""


class Verdict:
    def __bool__(self) -> bool:
        events.append("truth")
        if failure == "truth":
            raise LookupError("truth")
        return contained


class Container:
    def __contains__(self, value: int) -> Verdict:
        events.append(f"contains:{value}")
        if failure == "contains":
            raise LookupError("contains")
        return Verdict()


def left() -> int:
    events.append("left")
    if failure == "left":
        raise LookupError("left")
    return 7


def right() -> Container:
    events.append("right")
    if failure == "right":
        raise LookupError("right")
    return Container()


def message() -> str:
    events.append("message")
    if failure == "message":
        raise LookupError("message")
    return "membership failure"


def check_in() -> None:
    bound = -1
    try:
        assert (bound := left()) in right(), message()
    finally:
        events.append(f"binding:{bound}")


def check_not_in() -> None:
    bound = -1
    try:
        assert (bound := left()) not in right(), message()
    finally:
        events.append(f"binding:{bound}")


evidence: dict[str, tuple[tuple[str, ...], tuple[str, str]]] = {}
for operator, check in (("in", check_in), ("not in", check_not_in)):
    for contained in (True, False):
        for failure in ("", "left", "right", "contains", "truth", "message"):
            events.clear()
            try:
                check()
            except (AssertionError, LookupError) as error:
                outcome = (type(error).__name__, str(error))
            else:
                outcome = ("passed", "")
            evidence[f"{operator}/{contained}/{failure or 'none'}"] = (
                tuple(events),
                outcome,
            )
