"""Exercise setup batches through original validators.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import flext_infra
from tests import c, m, p, tm, u

if TYPE_CHECKING:
    from collections.abc import Sequence


pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraSetupOperationBatch:
    """Repository scopes retain independent failures and successful real effects."""

    @staticmethod
    def _workspace(root: Path) -> tuple[Path, Path, Path]:
        """Compose two independent consumer repositories using the Git owner.

        Returns:
            The workspace root and its two declared member roots.

        """
        first = u.Tests.WorktreeFixture.governed_workspace_with_member(root)
        second = u.Tests.WorktreeFixture.self_named_project(
            root / "second-consumer",
            "second-consumer",
        )
        u.Tests.WorktreeFixture.write_gitmodules(
            root,
            (first.relative_to(root).as_posix(), second.relative_to(root).as_posix()),
        )
        return root, first, second

    @staticmethod
    def _report(root: Path, operation: str) -> p.Infra.WorkspaceOperationReport:
        """Read the operation's published typed receipt.

        Returns:
            The operation's published typed receipt.

        """
        return m.Infra.WorkspaceOperationReport.model_validate_json(
            (
                root
                / c.Infra.WORKSPACE_OPERATION_REPORT_DIRECTORY
                / f"{operation}.json"
            ).read_bytes(),
        )

    @staticmethod
    def _validate(
        root: Path,
        scope: c.Infra.CodegenConformScope,
    ) -> p.Result[Sequence[Path]]:
        """Invoke the public batch owner with the native TOML reader and parser.

        Returns:
            The original batch result after publishing its typed receipts.

        """
        return u.Infra.repository_operation_batch(
            root,
            scope,
            "toml-validation",
            lambda repository: (
                u.Cli
                .files_read_text(repository / c.Infra.CONFIG_SPEC[0])
                .flat_map(u.Cli.toml_mapping_from_text_result)
                .map(lambda _payload: (repository / c.Infra.CONFIG_SPEC[0],))
            ),
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_all_validation_reaches_both_members_after_a_native_middle_failure(
        self,
        tmp_path: Path,
    ) -> None:
        """Invalid TOML stays red while later declared roots are still validated."""
        root, first, second = self._workspace(tmp_path / "workspace")
        invalid = first / c.Infra.CONFIG_SPEC[0]
        invalid.write_text("[tools\n", encoding=c.DEFAULT_ENCODING)

        tm.fail(self._validate(root, c.Infra.CodegenConformScope.ALL))

        report = self._report(root, "toml-validation")
        tm.that(report.scope, eq=(root, first, second))
        tm.that(tuple(row.root for row in report.receipts), eq=report.scope)
        tm.ok(all(row.executed for row in report.receipts))
        tm.that(
            tuple(row.outcome for row in report.receipts),
            eq=(
                c.Infra.ToolOutcome.CLEAN,
                c.Infra.ToolOutcome.ERROR,
                c.Infra.ToolOutcome.CLEAN,
            ),
        )
        tm.that(report.receipts[1].issues[0].file, eq=str(first))
        tm.that(
            report.receipts[2].files,
            eq=(second / c.Infra.CONFIG_SPEC[0],),
        )
        tm.that(invalid.read_text(encoding=c.DEFAULT_ENCODING), eq="[tools\n")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_self_validation_does_not_attempt_other_declared_roots(
        self,
        tmp_path: Path,
    ) -> None:
        """The standalone/member scope never expands into sibling operations."""
        root, first, _ = self._workspace(tmp_path / "workspace")
        (first / c.Infra.CONFIG_SPEC[0]).write_text(
            "[tools\n",
            encoding=c.DEFAULT_ENCODING,
        )

        tm.ok(self._validate(root, c.Infra.CodegenConformScope.SELF))

        report = self._report(root, "toml-validation")
        tm.that(report.scope, eq=(root,))
        tm.that(report.receipts[0].outcome, eq=c.Infra.ToolOutcome.CLEAN)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_scaffold_validation_needs_no_git_checkout(
        self,
        tmp_path: Path,
    ) -> None:
        """A new declaration can be validated before scaffold Git initialization."""
        root = tmp_path / "scaffold"
        root.mkdir()
        _ = u.Tests.WorktreeFixture.write_python_project(root, root.name)
        u.Tests.copy_tracked_mise_seeds(root)
        tm.fail((root / c.GIT_DIR_NAME).exists())

        tm.ok(self._validate(root, c.Infra.CodegenConformScope.SELF))

        report = self._report(root, "toml-validation")
        tm.that(report.scope, eq=(root,))
        tm.that(
            report.receipts[0].files,
            eq=(root / c.Infra.CONFIG_SPEC[0],),
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_git_unmanaged_member_is_reported_without_validation_or_success(
        self,
        tmp_path: Path,
    ) -> None:
        """An explicit Git policy remains visible instead of being silently omitted."""
        root, first, second = self._workspace(tmp_path / "workspace")
        u.Tests.git_run(
            root,
            "config",
            "--file",
            c.Infra.GITMODULES,
            f"submodule.{first.name}.{c.Infra.GITMODULE_MANAGED_KEY}",
            c.ParserBooleanToken.FALSE,
        )
        (first / c.Infra.CONFIG_SPEC[0]).write_text(
            "[tools\n",
            encoding=c.DEFAULT_ENCODING,
        )

        tm.ok(self._validate(root, c.Infra.CodegenConformScope.ALL))

        report = self._report(root, "toml-validation")
        tm.that(report.scope, eq=(root, first, second))
        inactive = report.receipts[1]
        tm.fail(inactive.executed)
        tm.that(inactive.outcome, eq=None)
        tm.ok(bool(inactive.applicability))

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_required_missing_member_is_an_unexecuted_native_error(
        self,
        tmp_path: Path,
    ) -> None:
        """Git-declared missing checkouts remain in the failed report inventory."""
        root, first, second = self._workspace(tmp_path / "workspace")
        missing = root / "absent-consumer"
        u.Tests.WorktreeFixture.write_gitmodules(
            root,
            (first.name, second.name, missing.name),
        )

        tm.fail(self._validate(root, c.Infra.CodegenConformScope.ALL))

        report = self._report(root, "toml-validation")
        tm.that(report.scope, eq=(root, first, second, missing))
        unavailable = report.receipts[-1]
        tm.that(unavailable.root, eq=missing)
        tm.fail(unavailable.executed)
        tm.that(unavailable.outcome, eq=c.Infra.ToolOutcome.ERROR)
        tm.that(unavailable.issues[0].file, eq=str(missing))
        tm.fail(missing.exists())
