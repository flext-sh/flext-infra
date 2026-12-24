"""Every test body runs inside the suite's declared runtime context.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from importlib.metadata import version
from os import stat_result
from pathlib import Path

from flext_cli import FlextCliSettings

import flext_infra
from flext_infra import config
from tests import FlextInfraBindingService, c, m, p, tm, u


class TestsFlextInfraSuiteRuntimeContract:
    """A body that requests no suite fixture still observes their effects."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_unrequested_suite_fixtures_reach_the_body(tmp_path: Path) -> None:
        """Cache home is pytest-owned, CI is cleared, publication is SCRATCH."""
        make = config.Infra.codegen.make
        cache_home = u.Infra.env_value(c.Infra.CacheHomeEnvironment.DATA_HOME.value)
        tm.that(
            Path(cache_home).is_relative_to(tmp_path.parent),
            eq=True,
        )
        tm.that(u.Infra.env_value(make.ci.variable), eq="")
        tm.that(FlextCliSettings.fetch_global().cli_publish_durable, eq=False)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_git_reads_no_host_global_or_system_configuration(
        tmp_path: Path,
    ) -> None:
        """Git sees only the session's empty global file, never the host's."""
        global_config = Path(u.Infra.env_value("GIT_CONFIG_GLOBAL"))
        tm.that(global_config.is_relative_to(tmp_path.parent), eq=True)
        tm.that(global_config.read_text(encoding=c.DEFAULT_ENCODING), eq="")
        system_config = Path(u.Infra.env_value("GIT_CONFIG_SYSTEM"))
        tm.that(system_config.parent, eq=global_config.parent)
        listed = tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "config", "--list", "--show-scope"],
                m.Cli.RunRequest(check=False, cwd=tmp_path),
            ),
        )
        scopes = {line.split("\t", 1)[0] for line in listed.stdout.splitlines()}
        tm.that(scopes & {"global", "system"}, empty=True)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_member_lane_sources_never_come_from_its_primary_workspace(
        tmp_path: Path,
    ) -> None:
        """A linked member lane owns its sources; the attached member inherits."""
        rig = u.Tests.git_repository(tmp_path, "rig")
        (rig / c.PYPROJECT_FILENAME).write_text(
            '[project]\nname = "rig"\nversion = "0.1.0"\n',
            encoding=c.DEFAULT_ENCODING,
        )
        source = u.Tests.git_repository(tmp_path, "member-source")
        u.Tests.git_add_submodule(rig, source, "member")
        lane = u.Tests.git_linked_lane(tmp_path, rig / "member", "member-lane")

        tm.that(u.Tests.workspace_source_root(lane), eq=lane.resolve())
        tm.that(u.Tests.workspace_source_root(rig / "member"), eq=rig.resolve())

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_checkout_sources_stay_inside_its_runtime_owner() -> None:
        """Fixture dependency sources never leave the checkout's own workspace."""
        checkout = tm.not_none(u.Infra.project_root(Path(__file__))).resolve()
        owner = u.Tests.workspace_source_root(checkout)
        sources = u.Tests.workspace_source_projects()

        tm.that(checkout.is_relative_to(owner), eq=True)
        tm.that(checkout in sources.values(), eq=True)
        tm.that(
            all(source.is_relative_to(owner) for source in sources.values()),
            eq=True,
        )

    @staticmethod
    def _provisioned_dependency(
        parent: Path,
        session_runtime: p.Tests.SessionRuntime,
        requirements: tuple[str, ...] = (),
    ) -> Path:
        """Install real dependencies and locate the environment's Pydantic source.

        The suite installs one closure per distinct selection and binds it into
        each environment, so another requirement forces another installation.

        Returns:
            The Pydantic initializer the provisioned environment imports.

        """
        root, _ = u.Tests.create_lazy_init_workspace(parent)
        tm.ok(
            u.Tests.create_python_environment(
                root,
                dependency_projects=u.Tests.python_dependency_projects(
                    root, session_runtime=session_runtime
                ),
                session_runtime=session_runtime,
                requirements=requirements,
            )
        )
        observed = tm.ok(
            FlextInfraBindingService.consumer_package_environment(
                consumer_root=root,
                python=u.Infra.runtime_python(root),
                packages=(),
            )
        )
        installed = u.installed_distributions(
            name="pydantic",
            path=tuple(str(path) for path in observed.import_paths),
        )
        tm.that(len(installed), eq=1)
        distribution = installed[0]
        source = next(
            file
            for file in tm.not_none(distribution.files)
            if file.as_posix() == "pydantic/__init__.py"
        )
        path = Path(str(distribution.locate_file(source)))
        tm.that(path.is_relative_to(session_runtime.directory), eq=True)
        return path

    @flext_infra.FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def native_dependency_installations(
        tmp_path: Path, session_runtime: p.Tests.SessionRuntime
    ) -> tuple[Path, stat_result, Path]:
        """Provision two physical environments through the same native suite cache.

        Returns:
            The first source and its prior state, followed by the second source.

        """
        first = TestsFlextInfraSuiteRuntimeContract._provisioned_dependency(
            tmp_path / "first", session_runtime
        )
        before = first.stat()
        second = TestsFlextInfraSuiteRuntimeContract._provisioned_dependency(
            tmp_path / "second",
            session_runtime,
            (f"pydantic=={version('pydantic')}",),
        )
        return first, before, second

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_fixture_installation_preserves_existing_dependency_identity(
        native_dependency_installations: tuple[Path, stat_result, Path],
        tmp_path: Path,
    ) -> None:
        """A second installation never replaces or rewrites the first one's file.

        The ``clone`` link mode isolates inodes only where the filesystem has
        reflinks; elsewhere uv hardlinks both files to its cache, which changes
        the link count and ctime alone (docs/guides/execution-context.md).
        """
        first, before, second = native_dependency_installations
        after = first.stat()
        other = second.stat()

        tm.that(first, ne=second)
        tm.that(
            (after.st_dev, after.st_ino, after.st_mtime_ns, after.st_size),
            eq=(before.st_dev, before.st_ino, before.st_mtime_ns, before.st_size),
        )
        reflinked = u.Cli.run(
            ("cp", "--reflink=always", str(first), str(tmp_path / "reflink-probe")),
            m.Cli.RunRequest(cwd=tmp_path),
        )
        if reflinked.failure:
            flext_infra.FlextInfraTestRunner.nodes.skip(
                "NOT EXECUTED: the temporary filesystem has no reflinks"
            )
        tm.that(
            (after.st_nlink, after.st_ctime_ns),
            eq=(before.st_nlink, before.st_ctime_ns),
        )
        tm.that((after.st_dev, after.st_ino), ne=(other.st_dev, other.st_ino))
        tm.that(after.st_nlink, eq=1)
        tm.that(other.st_nlink, eq=1)
