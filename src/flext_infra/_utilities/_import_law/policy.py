"""Import policy facade over publication, namespace and upstream facts.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from flext_infra._utilities._import_law._policy import (
    FlextInfraUtilitiesImportLawPolicyPublication,
    FlextInfraUtilitiesImportLawPolicyUpstream,
)


class FlextInfraUtilitiesImportLawPolicy(
    FlextInfraUtilitiesImportLawPolicyPublication,
    FlextInfraUtilitiesImportLawPolicyUpstream,
):
    """Compose publication, namespace and upstream policy through MRO."""


__all__: list[str] = ["FlextInfraUtilitiesImportLawPolicy"]
