"""Pyrefly diagnostics for staged model candidates.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from os.path import commonpath
from pathlib import Path

from flext_infra import c, m, p, u
from flext_infra.codegen import FlextInfraStagedPackage
from flext_infra.gates import FlextInfraGatesPyrefly


class FlextInfraModelEnvelopeAdapter:
    """Translate Pyrefly output from staged paths to authored source paths."""

    @staticmethod
    def model_envelope_diagnostics(
        root: Path,
        sources: Mapping[Path, str],
        *,
        runtime_root: Path | None = None,
        storage_root: Path | None = None,
    ) -> Sequence[p.Infra.Issue]:
        """Compose the native checker once on the complete current source stage.

        Returns:
            Original findings mapped back to the supplied source candidate.

        """
        roots = u.Infra.import_project_roots(root)
        if runtime_root is None:
            runtime_root = u.Infra.runtime_owner_root(root).unwrap()
        stage_workspace = Path(commonpath(roots))
        projects = tuple(
            project
            for project in roots
            if project.is_relative_to(root)
            and any(path.is_relative_to(project) for path in sources)
        )
        u.Cli.info(
            f"mod: model-envelope checker root={root} workspace={stage_workspace} "
            f"projects={tuple(project.name for project in projects)}"
        )
        reports = (
            m.Infra.RunCommand(repository_root=runtime_root).reports_dir_path
            / u.generate_id()
        )

        def inspect(view: Path, _paths: Mapping[Path, Path]) -> Sequence[p.Infra.Issue]:
            findings: list[p.Infra.Issue] = []
            for project in projects:
                candidate = view / project.relative_to(stage_workspace)
                report_directory = reports / project.name
                u.Cli.ensure_dir(report_directory).unwrap()
                result = FlextInfraGatesPyrefly(repository_root=root).check(
                    candidate,
                    m.Infra.GateContext(
                        repository_root=candidate,
                        runtime_root=runtime_root,
                        reports_dir=report_directory,
                    ),
                )
                if result.outcome == c.Infra.ToolOutcome.ERROR:
                    message = "\n".join(issue.message for issue in result.issues)
                    raise RuntimeError(message or result.raw_output)
                for issue in result.issues:
                    path = Path(issue.file)
                    path = path if path.is_absolute() else candidate / path
                    logical = (
                        stage_workspace / path.relative_to(view)
                        if path.is_relative_to(view)
                        else path
                    )
                    findings.append(issue.model_copy(update={"file": str(logical)}))
            return tuple(findings)

        return (
            FlextInfraStagedPackage()
            .preview_sources(
                stage_workspace, sources, inspect, storage_root=storage_root
            )
            .unwrap()
        )


__all__: list[str] = ["FlextInfraModelEnvelopeAdapter"]
