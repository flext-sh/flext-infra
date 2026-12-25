"""Extracted facade class for dependency.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from flext_infra import p


class _FlextInfraUtilitiesDependencyDeptry:
    """Calls to ``FlextInfraUtilitiesDependencyDeptry``."""

    @staticmethod
    def capture_deptry_scan(
        project_path: Path,
        venv_bin: Path,
        *,
        config_path: Path,
        json_output_path: Path,
    ) -> p.Result[p.Infra.DeptryScan]:
        """Capture one native deptry report against unchanged production trees.

        Callers elect the interpreter, configuration and fresh report destination;
        the wheel target the configuration declares elects the scanned roots.

        Returns:
            Complete native findings and the states authenticating their inputs.

        """
        from flext_infra._utilities._dependency import (
            FlextInfraUtilitiesDependencyDeptry as Part,
        )

        return Part.capture_deptry_scan(
            project_path,
            venv_bin,
            config_path=config_path,
            json_output_path=json_output_path,
        )

    @staticmethod
    def verified_deptry_sources(
        sources: Sequence[p.Cli.AtomicPhysicalTreeManifest],
        *,
        moment: str,
    ) -> p.Result[bool]:
        """Re-inventory every production root against its captured manifest.

        Returns:
            Whether every root survived unchanged, or the first changed root.

        """
        from flext_infra._utilities._dependency import (
            FlextInfraUtilitiesDependencyDeptry as Part,
        )

        return Part.verified_deptry_sources(sources, moment=moment)


class FlextInfraUtilitiesDependency(_FlextInfraUtilitiesDependencyDeptry):
    """Facade for dependency."""


__all__: list[str] = ["FlextInfraUtilitiesDependency"]
