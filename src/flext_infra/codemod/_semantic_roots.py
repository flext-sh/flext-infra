"""Consumer-root admission for the semantic cutover.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path
from warnings import warn

from flext_infra import p, u


class FlextInfraCodemodSemanticRoots:
    """Admit the explicit consumer checkouts a semantic run reads."""

    @staticmethod
    def validate_consumer_roots(roots: tuple[Path, ...]) -> p.Result[bool]:
        """Delegate checkout validation to the Rope utility.

        Returns:
            The original validation result.

        """
        warn(
            "Use u.Infra.validate_consumer_roots instead by 2027-01-02.",
            DeprecationWarning,
            stacklevel=2,
        )
        return u.Infra.validate_consumer_roots(roots)


__all__: list[str] = ["FlextInfraCodemodSemanticRoots"]
