"""Real consumer source with one branch left unvisited by its caller.

Copyright (c) 2026 Marlon Costa, Datacosmos. All rights reserved.
SPDX-License-Identifier: MIT
"""


def answer(*, enabled: bool = True) -> int:
    """Return the enabled response or the disabled response.

    Returns:
        The response selected by the declared input.

    """
    if enabled:
        return 42
    return 0
