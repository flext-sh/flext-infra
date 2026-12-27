"""Checkout-root validation of the semantic apply facade.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from flext_infra import p, r


class FlextInfraCodemodSemanticApplyRoots:
    """Validate the checkout roots a semantic cutover reads."""

    @staticmethod
    def validate_consumer_roots(roots: tuple[Path, ...]) -> p.Result[bool]:
        """Require existing absolute checkouts before resolving production reads.

        Returns:
            Success when every root is an existing absolute checkout.

        """
        if any(not root.is_absolute() or not root.is_dir() for root in roots):
            return r[bool].fail(
                "consumer roots must be existing absolute checkout roots"
            )
        return r[bool].ok(value=True)


__all__: tuple[str, ...] = ("FlextInfraCodemodSemanticApplyRoots",)
