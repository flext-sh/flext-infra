"""Member propagation: this workspace's flext-infra reaches each member as one lane.

Every case drives the public ``workspace propagate`` CLI (what ``make
propagate`` runs) over a real workspace: a superproject declaring two member
repositories in ``.gitmodules``, each pushing to its own local bare origin,
with a recording ``gh`` on PATH instead of GitHub.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
import shutil
from collections.abc import Mapping, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING

from tests import (
    FlextInfraCli,
    FlextInfraCodegenConform,
    FlextInfraTestRunner,
    c,
    infra,
    m,
    p,
    tm,
    u,
)

if TYPE_CHECKING:
    from collections.abc import Generator


pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraWorkspaceMemberPropagation:
    """Behavior contract for ``make propagate``."""

    CHANGED = "fixture-alpha"
    SETTLED = "fixture-beta"
    MEMBERS = (CHANGED, SETTLED)

    def _template(
        self,
        tmp_path: Path,
        settled: Sequence[str],
        session_runtime: p.Tests.SessionRuntime,
    ) -> Path:
        """Return the declared workspace with ``settled`` members conformed.

        Declaring members and settling some is this class's arrange phase, not
        its behavior under test; it is built under the test's own ``tmp_path``
        and every test clones the result.

        Returns:
            The declared workspace with ``settled`` conformed.

        """
        parent = tmp_path / "template"
        parent.mkdir()
        root = u.Tests.WorktreeFixture.governed_workspace(parent, "workspace")
        for name in self.MEMBERS:
            u.Tests.WorktreeFixture.initialize_governed_project(
                root / name,
                name,
                beads=u.Tests.BeadsIdentity(
                    workspace="fixture-workspace",
                    database="fixture_workspace",
                    issue_prefix="fixture-workspace",
                ),
            )
            u.Tests.checkout_integration(root / name)
        u.Tests.WorktreeFixture.write_gitmodules(root, self.MEMBERS)
        for name in self.MEMBERS:
            head = u.Tests.git_capture(
                root / name,
                "rev-parse",
                c.Infra.GIT_HEAD,
            )
            u.Tests.git_run(
                root,
                "update-index",
                "--add",
                "--cacheinfo",
                f"160000,{head.strip()},{name}",
            )
        u.Tests.commit_git_changes(root, "declare members")
        # The workspace environment proves every member's generated imports.
        tm.ok(
            u.Tests.create_python_environment(
                root,
                dependency_projects=u.Tests.python_dependency_projects(
                    root, session_runtime=session_runtime
                ),
                session_runtime=session_runtime,
            )
        )
        for name in settled:
            tm.ok(
                FlextInfraCodegenConform.execute_request(
                    m.Infra.CodegenConformRequest(
                        root=root / name,
                        scope=c.Infra.CodegenConformScope.ALL,
                        mode=c.Infra.CodegenConformMode.APPLY,
                    ),
                    execution_context=infra,
                ),
            )
            u.Tests.commit_git_changes(root / name, "settle projections")
        return root

    @contextmanager
    def _workspace(
        self,
        tmp_path: Path,
        *,
        settled: Sequence[str],
        hermetic: Mapping[str, str],
        session_runtime: p.Tests.SessionRuntime,
        external: Sequence[tuple[str, Path]] = (),
    ) -> Generator[tuple[Path, Path]]:
        """Yield a clone of the workspace whose ``settled`` members are propagated.

        ``external`` carries the declared identity and bare origin of each
        repository published outside the workspace, routed like the members.

        Yields:
            Each ``tuple[Path, Path]``.

        """
        # Dependency reads use the run's local mirrors without resolving locks.
        # Each checkout renders its own Mise declaration, trusted by path through
        # Mise's native setting instead of the host's trust records.
        trusted = os.pathsep.join(
            filter(
                None,
                (u.Infra.env_value("MISE_TRUSTED_CONFIG_PATHS"), str(tmp_path)),
            )
        )
        with u.Tests.env_vars_context(
            env_vars={**hermetic, "MISE_TRUSTED_CONFIG_PATHS": trusted}
        ):
            root = tmp_path / "workspace"
            shutil.copytree(
                self._template(tmp_path, settled, session_runtime), root, symlinks=True
            )
            origins = dict((
                *external,
                *(
                    self._publish_to_local_origin(
                        root / name,
                        tmp_path / "remotes" / name,
                    )
                    for name in self.MEMBERS
                ),
            ))
            gh_log = u.Tests.cli_shim(tmp_path / "bin", c.Infra.GH)
            shim_path = f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}"
            with u.Tests.env_vars_context(
                env_vars={
                    **u.Tests.route_declared_origins(hermetic, origins),
                    "PATH": shim_path,
                },
            ):
                yield root, gh_log

    @staticmethod
    def _publish_to_local_origin(member: Path, remote_root: Path) -> tuple[str, Path]:
        """Push to a local bare origin while fetching from the declared identity.

        Returns:
            The declared identity and the bare origin that serves it.

        """
        bare = u.Tests.configure_local_origin(member, remote_root)
        declared = u.Tests.WorktreeFixture.governed_repository_url(member.name)
        u.Tests.git_run(member, "remote", "set-url", c.Infra.GIT_ORIGIN, declared)
        u.Tests.git_run(
            member,
            "remote",
            "set-url",
            "--add",
            "--push",
            c.Infra.GIT_ORIGIN,
            str(bare),
        )
        return declared, bare

    @staticmethod
    def _propagate(root: Path) -> int:
        """Run the public propagation CLI once.

        Returns:
            The resulting ``int``.

        """
        return FlextInfraCli.infra_main([
            c.Infra.CLI_GROUP_WORKSPACE,
            "propagate",
            "--repository-root",
            str(root),
        ])

    @staticmethod
    def _lane_commits(member: Path) -> str:
        """Count the lane's commits beyond the member's integration branch.

        Returns:
            The resulting ``str``.

        """
        base = u.Tests.integration_branch(member)
        return u.Tests.git_capture(
            member,
            "rev-list",
            "--count",
            f"{base}..{c.Infra.PROPAGATION_BRANCH}",
        ).strip()

    @staticmethod
    def _published(tmp_path: Path, name: str) -> str:
        """Return the lane tip the member's bare origin carries, or empty.

        Returns:
            The lane tip the member's bare origin carries, or empty.

        """
        return u.Tests.git_capture(
            tmp_path / "remotes" / name / "origin.git",
            "for-each-ref",
            "--format=%(objectname)",
            f"refs/heads/{c.Infra.PROPAGATION_BRANCH}",
        ).strip()

    @staticmethod
    def _on_clean_base(member: Path, base: str = "") -> bool:
        """Return whether the checkout rests clean on ``base`` or the fleet line.

        Returns:
            Whether the checkout rests clean on that branch.

        """
        current = u.Tests.git_capture(member, "branch", "--show-current").strip()
        status = u.Tests.git_capture(member, "status", "--porcelain").strip()
        return current == (base or u.Tests.integration_branch(member)) and not status

    @FlextInfraTestRunner.nodes.mark.slow
    def test_changed_member_gets_one_lane_and_settled_member_nothing(
        self,
        tmp_path: Path,
        hermetic_git_environment: Mapping[str, str],
        session_runtime: p.Tests.SessionRuntime,
    ) -> None:
        """Only the member whose projections change is proposed, exactly once."""
        with self._workspace(
            tmp_path,
            settled=(self.SETTLED,),
            hermetic=hermetic_git_environment,
            session_runtime=session_runtime,
        ) as (root, gh_log):
            tm.that(self._propagate(root), eq=0)

            changed, settled = root / self.CHANGED, root / self.SETTLED
            tm.that(self._lane_commits(changed), eq=c.ParserBooleanToken.ONE)
            subject = u.Tests.git_capture(
                changed,
                "log",
                "-1",
                "--format=%s",
                c.Infra.PROPAGATION_BRANCH,
            ).strip()
            tm.that(subject, eq=c.Infra.PROPAGATION_COMMIT_SUBJECT)
            tm.that(self._published(tmp_path, self.CHANGED), ne="")
            tm.ok(self._on_clean_base(changed))
            tm.that(
                u.Tests.git_ref_exists(
                    settled,
                    f"refs/heads/{c.Infra.PROPAGATION_BRANCH}",
                ),
                eq=False,
            )
            tm.that(self._published(tmp_path, self.SETTLED), eq="")
            tm.ok(self._on_clean_base(settled))
            help_output = tm.ok(
                u.Cli.run(
                    [c.Infra.MAKE, "help"], m.Cli.RunRequest(check=False, cwd=settled)
                ),
            )
            tm.ok(u.Cli.process_succeeded(help_output.outcome))
            tm.that(help_output.stdout, lacks="propagate")
            recorded = gh_log.read_text(encoding="utf-8")
            opened = "api --method POST repos/{owner}/{repo}/pulls"
            tm.that(recorded.count(opened), eq=1)
            tm.that(
                recorded,
                has=(
                    f"{opened} -f base={u.Tests.integration_branch(changed)} "
                    f"-f head={c.Infra.PROPAGATION_BRANCH}"
                ),
            )

    @FlextInfraTestRunner.nodes.mark.slow
    def test_rerun_commits_nothing_new(
        self,
        tmp_path: Path,
        hermetic_git_environment: Mapping[str, str],
        session_runtime: p.Tests.SessionRuntime,
    ) -> None:
        """A second run continues the open lane and changes no published tip."""
        with self._workspace(
            tmp_path,
            settled=(self.SETTLED,),
            hermetic=hermetic_git_environment,
            session_runtime=session_runtime,
        ) as (root, _):
            tm.that(self._propagate(root), eq=0)
            first = self._published(tmp_path, self.CHANGED)

            tm.that(self._propagate(root), eq=0)

            tm.that(
                self._lane_commits(root / self.CHANGED), eq=c.ParserBooleanToken.ONE
            )
            tm.that(self._published(tmp_path, self.CHANGED), eq=first)
            tm.that(self._published(tmp_path, self.SETTLED), eq="")
            tm.ok(self._on_clean_base(root / self.CHANGED))

    @FlextInfraTestRunner.nodes.mark.slow
    def test_failing_member_stops_the_run(
        self,
        tmp_path: Path,
        hermetic_git_environment: Mapping[str, str],
        session_runtime: p.Tests.SessionRuntime,
    ) -> None:
        """The first member failure ends the run before any later member."""
        with self._workspace(
            tmp_path,
            settled=(),
            hermetic=hermetic_git_environment,
            session_runtime=session_runtime,
        ) as (root, gh_log):
            (root / self.CHANGED / "stray.txt").write_text("wip\n", encoding="utf-8")

            tm.that(self._propagate(root), ne=0)

            for name in self.MEMBERS:
                tm.that(
                    u.Tests.git_ref_exists(
                        root / name,
                        f"refs/heads/{c.Infra.PROPAGATION_BRANCH}",
                    ),
                    eq=False,
                )
                tm.that(self._published(tmp_path, name), eq="")
            tm.fail(gh_log.exists())

    @FlextInfraTestRunner.nodes.mark.slow
    def test_external_consumer_lane_runs_its_own_verbs(
        self,
        tmp_path: Path,
        hermetic_git_environment: Mapping[str, str],
        session_runtime: p.Tests.SessionRuntime,
    ) -> None:
        """A declared external consumer advances its lane through its make verbs."""
        consumer_root = tmp_path / "consumer"
        consumer_root.mkdir()
        (consumer_root / "Makefile").write_text(
            "check:\n\tprintf '%s\\n' \"$@\" >> ran.txt\n",
            encoding="utf-8",
        )
        # The fixture Git owner seeds the origin a published consumer carries.
        u.Tests.initialize_git_repo(consumer_root)
        consumer = self._publish_to_local_origin(
            consumer_root,
            tmp_path / "remotes" / "consumer",
        )
        with self._workspace(
            tmp_path,
            settled=(self.SETTLED,),
            hermetic=hermetic_git_environment,
            session_runtime=session_runtime,
            external=(consumer,),
        ) as (root, gh_log):
            u.Tests.declare_host_inventory(root, {consumer_root: "main"})

            tm.that(self._propagate(root), eq=0)

            lane = self._published(tmp_path, "consumer")
            tm.that(lane, ne="")
            tm.ok(self._on_clean_base(consumer_root, "main"))
            verbs_ran = u.Tests.git_capture(
                consumer_root,
                "show",
                f"{c.Infra.PROPAGATION_BRANCH}:ran.txt",
            )
            tm.that(verbs_ran.splitlines(), eq=[c.Infra.VERB_CHECK])
            recorded = gh_log.read_text(encoding="utf-8")
            opened = "api --method POST repos/{owner}/{repo}/pulls"
            tm.that(recorded.count(opened), eq=2)
            tm.that(recorded, has=f"{opened} -f base=main -f head=")
