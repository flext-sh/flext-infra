"""Workspace fleet-gaps: one typed hygiene row per declared repository.

Every case drives the public ``workspace fleet-gaps`` CLI over a real
governed workspace: a superproject with one attached member gitlink, a
external consumer published by the declared host inventory command, and a
recording ``gh`` on PATH instead of GitHub.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
from collections.abc import Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING

from tests import (
    FlextInfraCli,
    FlextInfraTestRunner,
    FlextInfraWorkspaceChecker,
    c,
    m,
    p,
    t,
    tm,
    u,
)

pytestmark = FlextInfraTestRunner.nodes.mark.slow

if TYPE_CHECKING:
    from collections.abc import Generator


class TestsFlextInfraWorkspaceFleetGaps:
    """Behavior contract for the ``workspace fleet-gaps`` verb."""

    MEMBER = "sample-member"

    @staticmethod
    def _member_facts(member: Path) -> None:
        """Seed one member with the facts the report must observe.

        The standards files and the member's own published reports are
        committed first, so the checkout's only uncommitted change is the one
        stray file the porcelain column must name. An unmerged lane branch
        leaves the integration line.
        """
        tm.ok(
            u.Cli.atomic_write_text_file(
                member / c.Infra.AGENTS_DOC_FILENAME,
                "# Member law\n",
            ),
        )
        tm.ok(
            u.Cli.atomic_write_text_file(
                member / c.Infra.SKILLS_STAMP_RELPATH,
                '{"distribution_version": "0.5.0"}\n',
            ),
        )
        tm.ok(
            u.Cli.atomic_write_text_file(
                member / c.Infra.BEADS_RUNTIME_CONFIG_RELPATH,
                "version: 1\n",
            ),
        )
        u.Tests.commit_git_changes(member, "commit published facts")
        integration = u.Tests.checkout_integration(member)
        u.Tests.git_bootstrap(
            member,
            (
                "update-ref",
                f"refs/remotes/{c.Infra.GIT_ORIGIN}/{integration}",
                c.Infra.GIT_HEAD,
            ),
        )
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "switch", "--create", "lane/unmerged"],
                m.Cli.RunRequest(cwd=member),
            ).map(lambda _: True),
        )
        (member / "lane.txt").write_text("lane\n", encoding="utf-8")
        u.Tests.commit_git_changes(member, "unmerged lane work")
        u.Tests.checkout_integration(member)
        (member / "stray.txt").write_text("wip\n", encoding="utf-8")

    @staticmethod
    def _declare_consumer(root: Path, consumer_root: Path) -> None:
        """Publish one external consumer through the host inventory command."""
        inventory = m.Infra.HostWorkspaceInventory(
            entries=(
                m.Infra.HostWorkspaceInventoryEntry(
                    project_id="consumer-x",
                    owner="fixture",
                    path=consumer_root,
                    checkout_id=str(consumer_root),
                    governing_checkout_id=str(consumer_root),
                    project_profile=c.Infra.ProjectKind.INTERNAL_FLEXT,
                    upstream_project_id=None,
                    effective_ref=None,
                ),
            )
        )
        published = root.parent / "host-inventory.json"
        tm.ok(u.Cli.atomic_write_text_file(published, inventory.model_dump_json()))
        policy: t.JsonDict = {
            "Infra": {
                "codegen": {
                    "repository": {
                        "workspace_inventory_command": ["cat", str(published)]
                    }
                }
            }
        }
        tm.ok(u.Cli.yaml_dump(root / "config" / "codegen.local.yaml", policy))

    @staticmethod
    def _recording_gh(bin_dir: Path, script: str) -> Path:
        """Install a ``gh`` shim that records instead of reaching GitHub.

        Returns:
            The resulting ``Path``.

        """
        bin_dir.mkdir(parents=True, exist_ok=True)
        log = bin_dir / f"{c.Infra.GH}.log"
        shim = bin_dir / c.Infra.GH
        shim.write_text(f"#!/bin/sh\n{script.format(log=log)}", encoding="utf-8")
        shim.chmod(0o755)
        return log

    @contextmanager
    def _gh_on_path(
        self,
        tmp_path: Path,
        script: str,
    ) -> Generator[Path]:
        """Run the body with the recording shim first on ``PATH``.

        Yields:
            The shim's invocation log path.

        """
        log = self._recording_gh(tmp_path / "bin", script)
        shim_path = f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}"
        with u.Tests.env_vars_context(env_vars={"PATH": shim_path}):
            yield log

    @staticmethod
    def _fleet_gaps(root: Path, *receipts: Path, fail_on: str = "") -> int:
        """Run the public fleet-gaps CLI once.

        Returns:
            The resulting ``int``.

        """
        return FlextInfraCli.infra_main([
            c.Infra.CLI_GROUP_WORKSPACE,
            c.Infra.FLEET_GAPS_ROUTE_NAME,
            "--repository-root",
            str(root),
            *(
                ("--quality-receipts", ",".join(str(path) for path in receipts))
                if receipts
                else ()
            ),
            *(("--fail-on", fail_on) if fail_on else ()),
        ])

    @staticmethod
    def _receipt_path(root: Path) -> Path:
        """Locate the receipt in the invoking checkout's Git directory.

        Returns:
            The path the verb publishes to, whether or not it exists.

        """
        return (
            tm.ok(u.Infra.refactor_report_evidence_root(root))
            / c.Infra.FLEET_GAPS_REPORT_RELATIVE_PATH
        )

    @classmethod
    def _receipt(cls, root: Path) -> p.Infra.FleetGapsReport:
        """Load the typed receipt the verb publishes.

        Returns:
            The resulting ``m.Infra.FleetGapsReport``.

        """
        return m.Infra.FleetGapsReport.model_validate_json(
            cls._receipt_path(root).read_bytes(),
        )

    @FlextInfraTestRunner.nodes.mark.slow
    def test_report_observes_every_declared_repository(
        self,
        tmp_path: Path,
    ) -> None:
        """One row per member and external consumer, from each repo's facts."""
        root = tmp_path / "workspace"
        member = u.Tests.WorktreeFixture.governed_workspace_with_member(
            root,
            member=self.MEMBER,
        )
        self._member_facts(member)
        self._declare_consumer(root, u.Tests.git_repository(tmp_path, "consumer"))
        with self._gh_on_path(
            tmp_path,
            'printf "%s\\n" "$*" >> "{log}"\nprintf "[]"\n',
        ):
            tm.that(self._fleet_gaps(root), eq=0)

        report = self._receipt(root)
        tm.that(
            report.schema_version,
            eq=c.Infra.FLEET_GAPS_REPORT_SCHEMA_VERSION,
        )
        member_row = next(row for row in report.repos if row.name == self.MEMBER)
        consumer_row = next(row for row in report.repos if row.name == "consumer-x")
        tm.that(tuple(member_row.dirty_paths), eq=("stray.txt",))
        tm.that(member_row.unmerged_branches, eq=1)
        tm.that(member_row.lint_findings, eq=None)
        tm.that(member_row.pyrefly_findings, eq=None)
        tm.ok(member_row.agents_doc_present)
        tm.ok(member_row.skills_stamp_present)
        tm.that(
            member_row.skills_stamp_distribution_version,
            eq="0.5.0",
        )
        tm.ok(member_row.beads_config_present)
        tm.that(member_row.open_pull_requests, eq=())
        tm.that(tuple(consumer_row.dirty_paths), eq=())
        tm.that(consumer_row.unmerged_branches, eq=0)
        tm.that(consumer_row.lint_findings, eq=None)
        tm.that(consumer_row.pyrefly_findings, eq=None)
        tm.fail(consumer_row.agents_doc_present)
        tm.fail(consumer_row.skills_stamp_present)
        tm.fail(consumer_row.beads_config_present)
        gh_log = tmp_path / "bin" / f"{c.Infra.GH}.log"
        tm.that(gh_log.read_text(encoding="utf-8"), has="pr list")

    @FlextInfraTestRunner.nodes.mark.slow
    def test_uninitialized_member_fails_naming_it(
        self,
        tmp_path: Path,
        capfd: t.Tests.CaptureFixture[str],
    ) -> None:
        """An empty submodule folder fails the report, as an absent consumer does."""
        root = tmp_path / "workspace"
        member = u.Tests.WorktreeFixture.governed_workspace_with_member(
            root,
            member=self.MEMBER,
        )
        u.Tests.git_bootstrap(root, ("submodule", "deinit", "--force", self.MEMBER))
        tm.that(tuple(member.iterdir()), eq=())
        with self._gh_on_path(tmp_path, 'printf "[]"\n'):
            tm.that(self._fleet_gaps(root), ne=0)
        captured = capfd.readouterr()
        tm.that(captured.out + captured.err, has=self.MEMBER)
        tm.fail(self._receipt_path(root).exists())

    @FlextInfraTestRunner.nodes.mark.slow
    def test_absent_consumer_checkout_fails_without_a_receipt(
        self,
        tmp_path: Path,
    ) -> None:
        """An inventory naming a missing checkout fails, never an empty row."""
        root = tmp_path / "workspace"
        u.Tests.WorktreeFixture.governed_workspace_with_member(
            root,
            member=self.MEMBER,
        )
        with self._gh_on_path(tmp_path, 'printf "[]"\n'):
            self._declare_consumer(root, tmp_path / "consumer-missing")
            tm.that(self._fleet_gaps(root), ne=0)
            tm.fail(self._receipt_path(root).exists())

            self._declare_consumer(root, u.Tests.git_repository(tmp_path, "consumer"))
            tm.that(self._fleet_gaps(root), eq=0)
            tm.ok(self._receipt_path(root).exists())

    @FlextInfraTestRunner.nodes.mark.slow
    def test_rerun_over_unchanged_tree_republishes_identical_receipt(
        self,
        tmp_path: Path,
    ) -> None:
        """The verb is its own idempotence proof over an unchanged tree."""
        root = tmp_path / "workspace"
        member = u.Tests.WorktreeFixture.governed_workspace_with_member(
            root,
            member=self.MEMBER,
        )
        self._member_facts(member)
        receipt_path = self._receipt_path(root)
        with self._gh_on_path(
            tmp_path,
            'printf "%s\\n" "$*" >> "{log}"\nprintf "[]"\n',
        ):
            tm.that(self._fleet_gaps(root), eq=0)
            first = receipt_path.read_bytes()

            tm.that(self._fleet_gaps(root), eq=0)

        tm.that(receipt_path.read_bytes(), eq=first)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_fail_on_policy_fails_only_selected_observed_classes(
        self,
        tmp_path: Path,
    ) -> None:
        """The policy fails selected classes, keeps its receipt, rejects unknowns."""
        root = tmp_path / "workspace"
        member = u.Tests.WorktreeFixture.governed_workspace_with_member(
            root,
            member=self.MEMBER,
        )
        self._member_facts(member)
        with self._gh_on_path(
            tmp_path,
            'printf "%s\\n" "$*" >> "{log}"\nprintf "[]"\n',
        ):
            tm.that(
                self._fleet_gaps(
                    root,
                    fail_on=c.Infra.FLEET_GAPS_FAIL_ON_UNMERGED_BRANCHES,
                ),
                ne=0,
            )
            tm.that(
                self._fleet_gaps(root, fail_on=c.Infra.FLEET_GAPS_FAIL_ON_OPEN_PRS),
                eq=0,
            )
            tm.that(self._fleet_gaps(root, fail_on="unknown-class"), ne=0)

        member_row = next(
            row for row in self._receipt(root).repos if row.name == self.MEMBER
        )
        tm.that(member_row.unmerged_branches, eq=1)
        tm.that(member_row.open_pull_requests, eq=())

    @FlextInfraTestRunner.nodes.mark.slow
    def test_failing_gh_fails_the_verb_without_a_receipt(
        self,
        tmp_path: Path,
    ) -> None:
        """An unreachable provider is a failure, never an empty PR list."""
        root = tmp_path / "workspace"
        member = u.Tests.WorktreeFixture.governed_workspace_with_member(
            root,
            member=self.MEMBER,
        )
        self._member_facts(member)
        with self._gh_on_path(tmp_path, "exit 1\n"):
            tm.that(self._fleet_gaps(root), ne=0)

        tm.fail(self._receipt_path(root).is_file())

    @FlextInfraTestRunner.nodes.mark.slow
    def test_provider_pull_requests_are_reported_with_their_head(
        self,
        tmp_path: Path,
    ) -> None:
        """The provider's ``headRefName`` lands in the row's ``head``."""
        root = tmp_path / "workspace"
        member = u.Tests.WorktreeFixture.governed_workspace_with_member(
            root,
            member=self.MEMBER,
        )
        self._member_facts(member)
        listing = (
            '[{{"number":7,"headRefName":"lane-x","title":"T",'
            '"url":"https://example.invalid/pull/7"}}]'
        )
        with self._gh_on_path(tmp_path, f"printf '%s' '{listing}'\n"):
            tm.that(self._fleet_gaps(root), eq=0)

        member_row = next(
            row for row in self._receipt(root).repos if row.name == self.MEMBER
        )
        tm.that(
            tuple((pr.number, pr.head) for pr in member_row.open_pull_requests),
            eq=((7, "lane-x"),),
        )

    @staticmethod
    def _quality_receipt(
        member: Path,
        reports: Path,
        gates: Sequence[str],
    ) -> tuple[Path, p.Infra.ProjectResult]:
        """Publish a real checker invocation and return its exact native receipt.

        Returns:
            The published SARIF path and the executed project facts.

        """
        tm.ok(
            u.Cli.atomic_write_text_file(
                member / "src" / "sample.py",
                '"""Sample quality consumer.\n\n'
                "Copyright (c) 2026 FLEXT Team. All rights reserved.\n"
                'SPDX-License-Identifier: MIT\n"""\n',
            )
        )
        results = tm.ok(
            FlextInfraWorkspaceChecker(repository_root=member).run_projects(
                (m.Infra.CheckProjectTarget(name=member.name, path=member),),
                gates,
                u.Tests.gate_context(member, reports, fail_fast=False),
            )
        )
        (project,) = results
        execution = project.gates[gates[0]]
        native = execution.raw_receipt
        native = tm.not_none(native)
        return native.parent.parent / c.Infra.CHECK_REPORT_SARIF_FILENAME, project

    @FlextInfraTestRunner.nodes.mark.slow
    def test_explicit_invocation_counts_only_its_own_executed_gates(
        self,
        tmp_path: Path,
    ) -> None:
        """Exact receipt selection survives another invocation under the same base."""
        root = tmp_path / "workspace"
        member = u.Tests.WorktreeFixture.governed_workspace_with_member(
            root, member=self.MEMBER
        )
        u.Tests.provision_checkout(root)
        pyproject = member / c.PYPROJECT_FILENAME
        tm.ok(
            u.Cli.atomic_write_text_file(
                pyproject,
                pyproject.read_text(encoding=c.DEFAULT_ENCODING) + "\n[tool.pyrefly]\n",
            )
        )
        selected, project = self._quality_receipt(
            member, tmp_path / "quality", (c.Infra.LINT, c.Infra.PYREFLY)
        )
        other, _ = self._quality_receipt(member, tmp_path / "quality", (c.Infra.LINT,))
        tm.that(other, ne=selected)
        with self._gh_on_path(tmp_path, 'printf "[]"\n'):
            tm.that(self._fleet_gaps(root, selected), eq=0)
        row = next(row for row in self._receipt(root).repos if row.name == self.MEMBER)
        tm.that(row.lint_findings, eq=project.gates[c.Infra.LINT].finding_count)
        tm.that(row.pyrefly_findings, eq=project.gates[c.Infra.PYREFLY].finding_count)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_missing_gate_stays_unknown_and_duplicate_receipts_fail(
        self,
        tmp_path: Path,
    ) -> None:
        """A lint invocation cannot invent Pyrefly or aggregate another lint run."""
        root = tmp_path / "workspace"
        member = u.Tests.WorktreeFixture.governed_workspace_with_member(
            root, member=self.MEMBER
        )
        selected, project = self._quality_receipt(
            member, tmp_path / "quality", (c.Infra.LINT,)
        )
        with self._gh_on_path(tmp_path, 'printf "[]"\n'):
            tm.that(self._fleet_gaps(root, selected), eq=0)
            row = next(
                row for row in self._receipt(root).repos if row.name == self.MEMBER
            )
            tm.that(row.lint_findings, eq=project.gates[c.Infra.LINT].finding_count)
            tm.that(row.pyrefly_findings, eq=None)
            before = self._receipt_path(root).read_bytes()
            tm.that(self._fleet_gaps(root, selected, selected), ne=0)
            tm.that(self._receipt_path(root).read_bytes(), eq=before)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_invalid_selected_receipts_never_publish_green_quality(
        self,
        tmp_path: Path,
    ) -> None:
        """Missing, malformed, foreign and missing-native evidence fail causally."""
        root = tmp_path / "workspace"
        member = u.Tests.WorktreeFixture.governed_workspace_with_member(
            root, member=self.MEMBER
        )
        selected, project = self._quality_receipt(
            member, tmp_path / "quality", (c.Infra.LINT,)
        )
        malformed = tmp_path / "malformed.sarif"
        tm.ok(u.Cli.atomic_write_text_file(malformed, "{"))
        foreign = u.Tests.WorktreeFixture.self_named_project(
            tmp_path / "foreign", "foreign"
        )
        unrelated, _ = self._quality_receipt(
            foreign, tmp_path / "foreign-quality", (c.Infra.LINT,)
        )
        with self._gh_on_path(tmp_path, 'printf "[]"\n'):
            for invalid in (tmp_path / "missing.sarif", malformed, unrelated):
                tm.that(self._fleet_gaps(root, invalid), ne=0)
                tm.that(self._receipt_path(root).exists(), eq=False)
            native = project.gates[c.Infra.LINT].raw_receipt
            native = tm.not_none(native)
            native.unlink()
            tm.that(self._fleet_gaps(root, selected), ne=0)
            tm.fail(self._receipt_path(root).exists())

    @FlextInfraTestRunner.nodes.mark.slow
    def test_unexecuted_gates_remain_unknown_in_selected_receipt(
        self,
        tmp_path: Path,
    ) -> None:
        """Real lint findings stop the serial invocation before Pyrefly executes."""
        root = tmp_path / "workspace"
        member = u.Tests.WorktreeFixture.governed_workspace_with_member(
            root, member=self.MEMBER
        )
        tm.ok(
            u.Cli.atomic_write_text_file(
                member / "src" / "sample.py", "import os\nimport os\n"
            )
        )
        reports = tmp_path / "quality"
        results = tm.ok(
            FlextInfraWorkspaceChecker(repository_root=member).run_projects(
                (m.Infra.CheckProjectTarget(name=member.name, path=member),),
                (c.Infra.LINT, c.Infra.PYREFLY),
                u.Tests.gate_context(member, reports, fail_fast=True),
            )
        )
        (project,) = results
        tm.that(tuple(project.gates), eq=(c.Infra.LINT,))
        lint = project.gates[c.Infra.LINT]
        tm.fail(lint.result.passed)
        tm.that(lint.outcome, eq=c.Infra.ToolOutcome.FINDINGS)
        tm.that(lint.issues, empty=False)
        native = lint.raw_receipt
        native = tm.not_none(native)
        selected = native.parent.parent / c.Infra.CHECK_REPORT_SARIF_FILENAME
        with self._gh_on_path(tmp_path, 'printf "[]"\n'):
            tm.that(self._fleet_gaps(root, selected), eq=0)
        row = next(row for row in self._receipt(root).repos if row.name == self.MEMBER)
        tm.that(row.lint_findings, eq=lint.finding_count)
        tm.that(row.pyrefly_findings, eq=None)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_failed_native_verdict_is_not_a_quality_count(
        self,
        tmp_path: Path,
    ) -> None:
        """Corrupting a real receipt's native verdict must fail, not publish zero."""
        root = tmp_path / "workspace"
        member = u.Tests.WorktreeFixture.governed_workspace_with_member(
            root, member=self.MEMBER
        )
        selected, project = self._quality_receipt(
            member, tmp_path / "quality", (c.Infra.LINT,)
        )
        report = m.Infra.SarifReport.model_validate_json(selected.read_bytes())
        summary = report.properties
        summary = tm.not_none(summary)
        execution = project.gates[c.Infra.LINT].model_copy(
            update={"outcome": c.Infra.ToolOutcome.ERROR}
        )
        invalid_project = project.model_copy(
            update={"gates": {c.Infra.LINT: execution}}
        )
        invalid_report = report.model_copy(
            update={
                "properties": summary.model_copy(update={"results": (invalid_project,)})
            }
        )
        tm.ok(
            u.Cli.atomic_write_text_file(
                selected, invalid_report.model_dump_json(round_trip=True)
            )
        )
        with self._gh_on_path(tmp_path, 'printf "[]"\n'):
            tm.that(self._fleet_gaps(root, selected), ne=0)
        tm.fail(self._receipt_path(root).exists())

    @FlextInfraTestRunner.nodes.mark.slow
    def test_file_scoped_receipt_never_claims_full_project_quality(
        self,
        tmp_path: Path,
    ) -> None:
        """A public file-gate receipt stays selected; its fleet count is unknown."""
        root = tmp_path / "workspace"
        member = u.Tests.WorktreeFixture.governed_workspace_with_member(
            root, member=self.MEMBER
        )
        source = Path("src/sample.py")
        tm.ok(u.Cli.atomic_write_text_file(member / source, '"""Sample."""\n'))
        reports = tmp_path / "quality"
        checker = FlextInfraWorkspaceChecker(repository_root=member)
        _ = checker.execute_payload(
            m.Infra.RunCommand(
                repository_root=member,
                gates=(c.Infra.LINT,),
                file=source.as_posix(),
                reports_dir=str(reports),
            )
        )
        (selected,) = reports.glob(f"*/{c.Infra.CHECK_REPORT_SARIF_FILENAME}")
        with self._gh_on_path(tmp_path, 'printf "[]"\n'):
            tm.that(self._fleet_gaps(root, selected), eq=0)
        row = next(row for row in self._receipt(root).repos if row.name == self.MEMBER)
        tm.that(row.lint_findings, eq=None)
        tm.that(row.pyrefly_findings, eq=None)
