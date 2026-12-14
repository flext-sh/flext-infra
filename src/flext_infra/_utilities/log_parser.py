"""Read the reports tools wrote back: SARIF findings and JUnit documents.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from defusedxml import ElementTree as DefusedET
from flext_cli import u

import flext_infra

if TYPE_CHECKING:
    from pathlib import Path


class FlextInfraUtilitiesLogParser:
    """Read the reports tools wrote back into typed values."""

    @staticmethod
    def check_report_findings(
        repository_root: Path,
        *,
        reports_dir: Path,
    ) -> flext_infra.p.Result[tuple[flext_infra.p.Infra.SarifResult, ...]]:
        """Read the SARIF report ``check run`` wrote into typed findings.

        ``reports_dir`` is the exact invocation directory printed by ``check run``,
        not its shared base. Relative values are anchored at ``repository_root``.
        No implicit latest report is selected from concurrent or historical runs.

        Returns:
            The resulting ``p.Result[tuple[p.Infra.SarifResult, ...]]``.

        """
        report_dir = (
            reports_dir if reports_dir.is_absolute() else repository_root / reports_dir
        )
        sarif_path = report_dir / flext_infra.c.Infra.CHECK_REPORT_SARIF_FILENAME
        if not sarif_path.is_file():
            return flext_infra.r[tuple[flext_infra.p.Infra.SarifResult, ...]].fail(
                f"check report not found: {sarif_path}",
            )
        return u.validate_value(
            flext_infra.m.Infra.SarifReport,
            sarif_path.read_text(encoding=flext_infra.c.DEFAULT_ENCODING),
            from_json=True,
        ).map(lambda report: tuple(res for run in report.runs for res in run.results))

    @staticmethod
    def junit_report_root(junit: Path) -> flext_infra.p.Infra.XmlElementLike | None:
        """Parse one report with the safe XML parser without validating its schema.

        JUnit and coverage consumers interpret the same public XML root contract.
        A malformed document raises the parser's own error unchanged; a parsed
        document without a root keeps the parser's typed absence for the caller.

        Returns:
            The document root, or ``None`` when the document has none.

        """
        return DefusedET.parse(junit).getroot()


__all__: list[str] = ["FlextInfraUtilitiesLogParser"]
