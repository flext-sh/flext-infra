"""Project-selection service base for flext-infra command services.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Annotated

from flext_infra import m, p, s, t
from flext_infra._base import FlextInfraBaseProjects


class FlextInfraProjectSelectionServiceBase[
    TDomainResult: t.JsonPayload | p.BaseModel,
](
    s[TDomainResult],
    FlextInfraBaseProjects,
):
    """Shared service foundation for commands that target workspace projects.

    A result is a payload or a model named by its protocol.
    """

    selected_projects: Annotated[
        Sequence[str] | None,
        m.BeforeValidator(lambda value: (value,) if isinstance(value, str) else value),
        m.Field(
            default=None,
            alias="projects",
            description="Projects to process",
        ),
    ] = None


__all__: list[str] = ["FlextInfraProjectSelectionServiceBase"]
