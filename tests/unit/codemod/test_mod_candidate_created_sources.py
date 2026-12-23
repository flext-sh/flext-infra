"""A phase reads a module an earlier stage of the same candidate created.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra import config, infra
from flext_infra.codemod import FlextInfraApplyRenames, FlextInfraCodemodBatchApply
from flext_infra.codemod.loop import FlextInfraCodemodLoopPhaseDuplicateApply
from tests import c, p, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow

_GENERATED_ROOT = (
    "# AUTO-GENERATED FILE — Regenerate with: make check\n"
    '"""Sample Pkg package.\n'
    "\n"
    "Copyright (c) 2026 FLEXT Team. All rights reserved.\n"
    "SPDX-License-Identifier: MIT\n"
    '"""\n'
    "\n"
    "from __future__ import annotations\n"
    "\n"
    "from typing import TYPE_CHECKING\n"
    "\n"
    "from flext_core.lazy import install_lazy_exports\n"
    "from sample_pkg.service import SamplePkgService\n"
    "\n"
    "if TYPE_CHECKING:\n"
    "    pass\n"
    "\n"
    "\n"
    "_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = "
    '{"SamplePkgService": ".service"}\n'
    '__all__ = ("SamplePkgService",)\n'
    "\n"
    "install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)\n"
)
_SERVICE = (
    "from __future__ import annotations\n"
    "\n"
    "\n"
    "class SamplePkgService:\n"
    "    @staticmethod\n"
    "    def service_limit() -> int:\n"
    "        return 2\n"
    "\n"
    "\n"
    '__all__: list[str] = ["SamplePkgService"]\n'
)
_CONTRACT = (
    "from __future__ import annotations\n"
    "\n"
    "\n"
    "class SamplePkgContract:\n"
    "    @staticmethod\n"
    "    def nested_limit() -> int:\n"
    "        return 3\n"
    "\n"
    "\n"
    '__all__: list[str] = ["SamplePkgContract"]\n'
)


class _RecordingProgress:
    """Real ModProgress transport that records emissions for asserts."""

    def __init__(self) -> None:
        """Initialize an empty emission log."""
        self.messages: list[str] = []

    def emit(self, message: str) -> None:
        """Record one progress line."""
        self.messages.append(message)

    def emit_pending(self, path: Path) -> None:
        """Record one pending semantic publication."""
        self.messages.append(f"{c.Infra.CODEMOD_PENDING_PUBLICATION_PREFIX}{path}")

    def emit_rename(self, report: p.Infra.ApplyRenamesReport) -> None:
        """Record one rename campaign summary."""
        self.messages.append(f"rename occurrences={report.occurrences}")


def _candidate_package_fixture(tmp_path: Path) -> tuple[Path, Path]:
    """Build a repository whose subpackage lacks the initializer lazy-init plans.

    Returns:
        ``(project, subpackage)``: the repository root and the subpackage the
        candidate's lazy-init stage gives a new ``__init__.py``.

    """
    manifest = (
        "[project]\nname='sample'\n"
        f"version='{config.Infra.initial_project_version}'\n"
        "license='MIT'\nauthors=[{name='FLEXT Team'}]\n"
    )
    workspace, project, package = u.Tests.namespace_workspace(
        tmp_path, package_name="sample_pkg", pyproject=manifest
    )
    _ = u.Tests.src_package(
        workspace,
        "workspace_root",
        pyproject=manifest.replace("'sample'", "'workspace-root'"),
    )
    u.Tests.copy_tracked_mise_seeds(project)
    _ = (package / "__init__.py").write_text(_GENERATED_ROOT, encoding="utf-8")
    _ = (package / "service.py").write_text(_SERVICE, encoding="utf-8")
    subpackage = package / "inner"
    subpackage.mkdir()
    _ = (subpackage / "contract.py").write_text(_CONTRACT, encoding="utf-8")
    u.Tests.provision_checkout(workspace)
    return project, subpackage


class TestsFlextInfraCodemodCandidateCreatedSources:
    """Behavior contract for phases over candidate-created modules."""

    @staticmethod
    def test_duplicate_phase_governs_initializer_the_candidate_created(
        tmp_path: Path,
    ) -> None:
        """The duplicate cure plans over a module that exists only in the candidate.

        Lazy-init plans ``inner/__init__.py`` into the candidate graph; the
        duplicate phase must govern it from the candidate view, so check mode
        reports that pending publication instead of reading the absent file
        from disk.
        """
        project, subpackage = _candidate_package_fixture(tmp_path)
        created = subpackage / "__init__.py"
        progress = _RecordingProgress()
        with infra.rope_workspace(project) as rope:
            result = FlextInfraCodemodBatchApply(
                workspace_factory=infra.rope_workspace,
                source_preview=infra.source_preview(project),
                repository_root=project,
                apply_changes=False,
                check_only=True,
                dry_run=False,
                rename_runner=FlextInfraApplyRenames(),
                progress=progress,
                rope=rope,
                rename_inputs=(),
                phase_callbacks=(FlextInfraCodemodLoopPhaseDuplicateApply(),),
            ).execute()

        tm.that(result.failure, eq=True)
        tm.that(result.error or "", has="1 pending semantic publication(s)")
        tm.that(progress.messages, has="mod: plan phase duplicate-apply")
        tm.that(
            progress.messages,
            has=f"mod: pending semantic publication {created.resolve()}",
        )
        tm.that(created.exists(), eq=False)
