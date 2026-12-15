"""Registration does not make a virtual ancestor an MRO member.

Copyright (c) 2026 Datacosmos. All rights reserved.
SPDX-License-Identifier: MIT
"""

from abc import ABC


class Base(ABC):
    """A virtual-subclass registry owner."""


class Derived:
    """A registered class without nominal inheritance."""


Base.register(Derived)
evidence = (Base in Derived.__mro__, ())
