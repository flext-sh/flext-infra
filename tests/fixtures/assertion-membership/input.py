"""Physical consumers of Python membership assertions.

Copyright (c) 2026 Datacosmos. All rights reserved.
SPDX-License-Identifier: MIT
"""

from typing import Never

evaluations: list[str] = []
message_object: list[str] = ["opaque"]


def observe[T](name: str, value: T) -> T:
    evaluations.append(name)
    return value


def fail(name: str) -> Never:
    evaluations.append(name)
    raise LookupError(name)


class Membership:
    def __contains__(self, item: int) -> bool:
        evaluations.append("contains")
        return item == 1


def contains_effects() -> None:
    assert observe("left", 1) in observe("right", [1])


def excludes_effects() -> None:
    assert observe("left", 1) not in observe("right", [2])


def left_raises() -> None:
    assert fail("left") in observe("right", [1])


def right_raises() -> None:
    assert observe("left", 1) in fail("right")


def both_raise() -> None:
    assert fail("left") in fail("right")


def none_absent() -> None:
    assert None in []


def none_present_excluded() -> None:
    assert None not in [None]


def list_operand() -> None:
    needle = [1]
    assert needle in [[1]]


def empty_list_operand() -> None:
    needle: list[int] = []
    assert needle in []


def tuple_operand() -> None:
    needle = (1,)
    assert needle in [(1,)]


def literal_list_operand() -> None:
    assert [1] in [[1]]


def literal_list_excluded() -> None:
    assert [1] not in [[1]]


def literal_tuple_excluded() -> None:
    assert (1,) not in [(1,)]


def integer_mapping_key() -> None:
    assert 1 in {1: "value"}


def integer_byte() -> None:
    assert 1 in b"\x01"


def custom_membership() -> None:
    assert observe("left", 1) in Membership()


def lazy_success_message() -> None:
    assert observe("left", 1) in observe("right", [1]), observe("message", "failure")


def lazy_failure_message() -> None:
    assert observe("left", 1) in observe("right", []), observe("message", "failure")


def empty_message() -> None:
    assert observe("left", 1) in observe("right", []), ""


def object_message() -> None:
    assert observe("left", 1) in observe("right", []), observe(
        "message", message_object
    )


def short_circuit() -> None:
    assert observe("false", False) and fail("right")


def chained_comparison() -> None:
    assert observe("first", 0) > observe("middle", 1) in fail("right")


evidence: dict[str, tuple[str, tuple[str, ...], str, bool]] = {}
for name, probe in (
    ("contains-effects", contains_effects),
    ("excludes-effects", excludes_effects),
    ("left-raises", left_raises),
    ("right-raises", right_raises),
    ("both-raise", both_raise),
    ("none-absent", none_absent),
    ("none-present-excluded", none_present_excluded),
    ("list-operand", list_operand),
    ("empty-list-operand", empty_list_operand),
    ("tuple-operand", tuple_operand),
    ("literal-list-operand", literal_list_operand),
    ("literal-list-excluded", literal_list_excluded),
    ("literal-tuple-excluded", literal_tuple_excluded),
    ("integer-mapping-key", integer_mapping_key),
    ("integer-byte", integer_byte),
    ("custom-membership", custom_membership),
    ("lazy-success-message", lazy_success_message),
    ("lazy-failure-message", lazy_failure_message),
    ("empty-message", empty_message),
    ("object-message", object_message),
    ("short-circuit", short_circuit),
    ("chained-comparison", chained_comparison),
):
    evaluations.clear()
    try:
        probe()
    except (AssertionError, LookupError) as error:
        evidence[name] = (
            type(error).__name__,
            tuple(evaluations),
            repr(error.args),
            bool(error.args and error.args[0] is message_object),
        )
    else:
        evidence[name] = ("ok", tuple(evaluations), "()", False)
