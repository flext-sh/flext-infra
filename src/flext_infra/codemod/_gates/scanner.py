"""Source selection and evidence reporting for codemod gates.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path

from flext_infra import p, u
from flext_infra.codemod._gates import (
    FlextInfraModGateFindings,
    FlextInfraModGateFixtures,
)


class FlextInfraModGateScanner(FlextInfraModGateFixtures, FlextInfraModGateFindings):
    """Select governed targets and report evidence."""

    @staticmethod
    def _report_evidence(receipt: p.Infra.ModScanEvidenceReceipt) -> None:
        """Print bounded totals and the authenticated full-evidence identity."""
        evidence = receipt.evidence
        sys.stderr.write(f"mod: findings total={evidence.findings}\n")
        for finding_class, count in evidence.totals_by_class.items():
            sys.stderr.write(
                f"mod: findings class={finding_class} count={count}\n",
            )
        for repository, count in evidence.totals_by_repository.items():
            sys.stderr.write(f"mod: findings repository={repository} count={count}\n")
        for rule_id, count in evidence.totals_by_rule.items():
            sys.stderr.write(f"mod: findings rule={rule_id} count={count}\n")
        sys.stderr.write(
            f"mod: findings report={receipt.path} sha256={receipt.sha256}\n",
        )
        sys.stderr.flush()

    @staticmethod
    def _scan_source_paths(root: Path, targets: Sequence[str]) -> frozenset[Path]:
        """Enumerate the native selection through its canonical Python file owner.

        Returns:
            Resolved Python paths, retaining prohibited lexical stub leaves.

        """
        return frozenset(
            path.absolute() if path.suffix == ".pyi" else path.resolve()
            for target in targets
            for path in (
                u.Infra.iter_directory_python_files(root / target, repository_root=root)
                if (root / target).suffix != ".pyi" and (root / target).is_dir()
                else (root / target,)
            )
        )


__all__: list[str] = ["FlextInfraModGateScanner"]
