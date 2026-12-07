"""Physical consumers of conditional assertion messages.

Copyright (c) 2026 Datacosmos. All rights reserved.
SPDX-License-Identifier: MIT
"""

evaluations: list[str] = []


def detail() -> str:
    evaluations.append("detail")
    return "recorded detail"


def check_formatted(condition: bool) -> None:
    assert condition, f"failure: {detail()}"


def check_uppercase(condition: bool) -> None:
    assert condition, F"failure: {detail()}"


def check_literal(condition: bool) -> None:
    assert condition, "literal message"


evidence: dict[str, tuple[int, int, str]] = {}
for name, probe in (
    ("f-string", check_formatted),
    ("F-string", check_uppercase),
    ("literal", check_literal),
):
    evaluations.clear()
    probe(True)
    success_evaluations = len(evaluations)
    try:
        probe(False)
    except AssertionError as error:
        evidence[name] = (success_evaluations, len(evaluations), str(error))
    else:
        raise RuntimeError("A false assertion did not fail")
