"""Tooling and executable-environment fixture test utilities for flext-infra.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import hashlib
import os
import shutil
import sys
import sysconfig
import time
from collections.abc import Mapping, Sequence
from functools import cache
from pathlib import Path
from tempfile import TemporaryDirectory, mkdtemp

from flext_infra import u
from tests import (
    FlextInfraPytestRunner,
    FlextInfraWorkspaceDetector,
    c,
    config,
    m,
    p,
    r,
    t,
    tm,
)
from tests._utilities import (
    TestsFlextInfraUtilitiesGit,
    TestsFlextInfraUtilitiesHermeticGit,
)


class TestsFlextInfraUtilitiesToolingFixture:
    """Executable, Make, and toolchain-environment fixture helpers."""

    class PytestRunner:
        """Own the public runner fixtures shared by runtime validation tests."""

        @staticmethod
        def runner_for(
            cached_runner_project: Path,
            *,
            ci_context: bool = False,
            profile_collection: bool = False,
            slow_phase: bool = False,
            target_selection: tuple[str, ...] = (),
        ) -> FlextInfraPytestRunner:
            """Bind a runner to its config-owned persistent cache and reports.

            Returns:
                The runner bound to the fixture's own cache and reports.

            """
            cache = config.Infra.codegen.make.testmon_cache
            testmon_db = cached_runner_project / cache.database_filename
            tooling = u.Infra.load_tooling_inputs(cached_runner_project).unwrap()
            policy = tooling.document.tools.pytest
            return FlextInfraPytestRunner.model_validate({
                "repository_root": cached_runner_project,
                "tooling": tooling.document,
                "ci_context": ci_context,
                "collection_command_prefix": (
                    (sys.executable, "-c", c.Infra.PYTEST_PROFILE_LAUNCHER)
                    if profile_collection
                    else ()
                ),
                "started_at_monotonic": time.monotonic(),
                "target": cache.target_directory,
                "target_selection": target_selection,
                "reports": cache.reports_directory,
                "testmon_db": testmon_db,
                "config_receipts": (
                    cached_runner_project / cache.config_receipts_directory
                ),
                "slow_phase": slow_phase,
                "run_timeout_seconds": policy.run_timeout_seconds,
                "termination_grace_seconds": policy.termination_grace_seconds,
            })

        @classmethod
        def declare_worker_ceiling(cls, project_root: Path, workers: int) -> None:
            """Declare the project's worker ceiling in its own tooling overlay.

            The overlay is the single way any project changes the fleet
            ``parallel-workers`` default.
            """
            overlay = project_root / "config" / "tooling.yaml"
            overlay.parent.mkdir(parents=True, exist_ok=True)
            tm.ok(
                u.Cli.atomic_write_text_file(
                    overlay,
                    "Infra:\n  tooling:\n    tools:\n      pytest:\n"
                    f"        parallel-workers: {workers}\n",
                )
            )
            policy = cls.runner_for(project_root).pytest_policy()
            tm.that(policy.parallel_workers, eq=workers)

        @staticmethod
        def profile_parent(
            runner: p.Tests.PytestProfileContext,
            output: Path,
            *,
            target_selection: tuple[str, ...] = (),
        ) -> int:
            """Exercise the incremental profiling entry with Make-owned inputs.

            The public profile operation requires the fixture's incremental
            database; it does not represent a FULL run or synthesize a cache.

            Returns:
                The native profiling entry's successful return code.

            Raises:
                RuntimeError: If the profiling entry fails.

            """
            tm.not_none(runner.testmon_db)
            output.parent.mkdir(parents=True, exist_ok=True)
            policy = config.Infra.tooling.tools.pytest
            log = output.with_suffix(".log")
            outcome = tm.ok(
                u.Cli.run(
                    (
                        sys.executable,
                        "-m",
                        "flext_infra._pytest.entry",
                        "profile",
                        str(output),
                    ),
                    m.Cli.RunRequest(
                        check=False,
                        output=c.Cli.ProcessOutputMode.FILE,
                        output_file=log,
                        cwd=runner.repository_root,
                        env=u.Cli.process_env(
                            overrides={
                                c.Infra.PYTEST_ENV_REPOSITORY_ROOT: str(
                                    runner.repository_root
                                ),
                                c.Infra.PYTEST_ENV_TARGET: str(runner.target),
                                c.Infra.PYTEST_ENV_TARGET_SELECTION: " ".join(
                                    target_selection or runner.target_selection
                                ),
                                c.Infra.PYTEST_ENV_REPORTS: str(runner.reports),
                            },
                        ),
                        deadline=m.Cli.ProcessDeadline(
                            expires_at_monotonic=(
                                runner.started_at_monotonic + policy.run_timeout_seconds
                            ),
                            termination_grace_seconds=policy.termination_grace_seconds,
                        ),
                    ),
                ).map(lambda process: process.outcome),
            )
            if not u.Cli.process_succeeded(outcome):
                raise RuntimeError(log.read_text(encoding=c.DEFAULT_ENCODING))
            return outcome.raw_return_code

        @staticmethod
        def profile_collection(
            output: Path,
            arguments: t.StrTuple,
        ) -> p.Cli.CommandOutput:
            """Use the real child launcher from the configured profiling runner.

            Returns:
                The native launcher command output.

            """
            return tm.ok(
                u.Cli.run(
                    (
                        sys.executable,
                        "-c",
                        c.Infra.PYTEST_PROFILE_LAUNCHER,
                        str(output),
                        *arguments,
                    ),
                    m.Cli.RunRequest(
                        check=False,
                        cwd=output.parent,
                        timeout=config.Infra.tooling.tools.pytest.run_timeout_seconds,
                        env={c.Infra.PYTEST_PROFILE_CHILD_ROOT_ENV: str(output.parent)},
                    ),
                ),
            )

        @staticmethod
        def summary(reports_root: Path) -> str:
            """Read the latest native report summary through the files facade.

            Returns:
                The contents of the latest published summary.

            """
            latest_name = tm.ok(
                u.Cli.files_read_text(reports_root / "latest.txt"),
            ).strip()
            return tm.ok(
                u.Cli.files_read_text(reports_root / latest_name / "summary.txt"),
            )

    @staticmethod
    def managed_uv() -> str:
        """Resolve the checkout's Mise-managed UV executable, never a PATH shim.

        A fixture runs UV with its working directory inside disposable scratch,
        outside every Mise manifest. A shim resolved there has no declared
        version (CI installs tools only for this checkout), so the executable
        is resolved once through the toolchain owner against this checkout.

        Returns:
            The absolute UV executable the committed toolchain pins.

        """
        checkout = tm.not_none(u.Infra.project_root(Path(__file__)))
        return str(tm.ok(u.Infra.managed_mise_binary(c.Infra.UV, checkout)))

    @staticmethod
    def workspace_source_root(checkout: Path) -> Path:
        """Elect the workspace whose member sources a checkout's fixtures install.

        The checkout's own runtime owner names that workspace: an attached
        member resolves its superproject, while a standalone checkout or a
        linked worktree owns itself. A linked worktree never borrows its
        primary checkout's superproject, whose members sit at that rig's own
        revisions and configuration rather than the code under test.

        Returns:
            The physical runtime owner of ``checkout``.

        """
        return tm.ok(u.Infra.runtime_owner_root(checkout)).resolve()

    @classmethod
    @cache
    def workspace_source_projects(cls) -> Mapping[str, Path]:
        """Map each workspace distribution to its source owner once per session.

        The workspace topology is read-only for the whole session, so every
        fixture resolves its dependency closure from this one native load
        instead of reloading the workspace for each case.

        Returns:
            Each declared distribution and the checkout that owns its source.

        """
        checkout = tm.not_none(u.Infra.project_root(Path(__file__))).resolve()
        source_root = cls.workspace_source_root(checkout)
        specification = tm.ok(
            FlextInfraWorkspaceDetector.load_workspace_spec(source_root),
        )
        return {
            repository.distribution: (source_root / repository.path).resolve()
            for repository in (specification.repository, *specification.subprojects)
        }

    @classmethod
    def python_dependency_projects(
        cls,
        root: Path,
        *,
        session_runtime: p.Tests.SessionRuntime,
    ) -> tuple[Path, ...]:
        """Resolve fixture dependencies to their workspace or locked Git sources.

        Declared workspace members keep their actual source trees. Independent
        checkouts materialize the owning lock's Git dependencies from objects
        provisioned by setup. Registry dependencies remain owned by the wheel
        installer's native resolver; a missing internal source remains a failure.
        Source-election ``ValueError`` is propagated from the shared Git owner.

        Returns:
            The declared projects and their real runtime dependency closure.

        """
        projects = cls.workspace_source_projects()
        metadata = tm.ok(u.Infra.read_project_metadata_result(root))
        selected: t.MutableMappingKV[str, Path] = {}
        pending = list(metadata.project.dependencies)
        while pending:
            requirement = pending.pop()
            name = u.Infra.dep_name(requirement)
            if name is None:
                continue
            if name in projects:
                project = projects[name]
            elif name.startswith("flext-"):
                project = TestsFlextInfraUtilitiesHermeticGit.locked_dependency_project(
                    tm.not_none(u.Infra.project_root(Path(__file__))),
                    session_runtime.storage,
                    requirement,
                )
            else:
                continue
            if name in selected:
                continue
            selected[name] = project
            dependency = tm.ok(u.Infra.read_project_metadata_result(project))
            pending.extend(
                value
                for value in dependency.project.dependencies
                if (dependency_name := u.Infra.dep_name(value)) is not None
                and (
                    dependency_name in projects or dependency_name.startswith("flext-")
                )
            )
        return tuple(selected.values())

    @staticmethod
    def python_dependency_source_digest(project: Path) -> str:
        """Return the content key of the sources one dependency wheel is built from.

        The key covers the build declaration and every file below ``src``, so an
        edited dependency source selects a new wheel and an unchanged one reuses
        the published build.

        Returns:
            The SHA-256 hex digest of the project's build inputs.

        """
        digest = hashlib.sha256(sys.version.encode(c.DEFAULT_ENCODING))
        sources = sorted(
            path
            for path in (project / c.Infra.DEFAULT_SRC_DIR).rglob("*")
            if path.is_file() and c.Infra.DUNDER_PYCACHE not in path.parts
        )
        for path in (project / c.PYPROJECT_FILENAME, *sources):
            digest.update(path.relative_to(project).as_posix().encode())
            digest.update(b"\0")
            digest.update(hashlib.sha256(path.read_bytes()).digest())
        return digest.hexdigest()

    @staticmethod
    @cache
    def python_dependency_wheels(
        storage: Path,
        dependency_projects: tuple[Path, ...],
    ) -> p.Result[tuple[Path, ...]]:
        """Build each dependency wheel once per source content, for every worker.

        Wheels live in the persistent storage every xdist worker and run share,
        keyed by the content of each dependency's sources. A build is staged
        beside its destination and published by one atomic rename, so no worker
        ever reads a partial wheel and a later worker reuses the first build.
        Another key is never removed: concurrent checkouts with different
        sources share the storage and install their own keys.

        Returns:
            Real wheels, or the original build failure without retrying it.

        """
        fixture = TestsFlextInfraUtilitiesToolingFixture
        binary = fixture.managed_uv()
        wheels: list[Path] = []
        for project in dependency_projects:
            metadata = tm.ok(u.Infra.read_project_metadata_result(project))
            owner = storage / "dependency-wheels" / metadata.project.name
            destination = owner / fixture.python_dependency_source_digest(project)
            owner.mkdir(parents=True, exist_ok=True)
            with u.Cli.file_changes_lock(owner.with_suffix(".lock")):
                if not destination.is_dir():
                    # Only interrupted stagings are retired. Every other content
                    # key belongs to a live checkout or run sharing this
                    # storage, which may be installing it right now.
                    for stale in owner.glob(".staging-*"):
                        shutil.rmtree(stale)
                    staging = Path(mkdtemp(dir=owner, prefix=".staging-"))
                    built = u.Cli.run(
                        (
                            binary,
                            "build",
                            "--wheel",
                            "--link-mode",
                            config.Infra.codegen.toolchain.uv_link_mode,
                            "--python",
                            sys.executable,
                            "--out-dir",
                            str(staging),
                            str(project),
                        ),
                        m.Cli.RunRequest(cwd=project),
                    ).map(lambda _: True)
                    if built.failure:
                        shutil.rmtree(staging)
                        return r[tuple[Path, ...]].from_failure(built)
                    staging.rename(destination)
            artifacts = tuple(destination.glob("*.whl"))
            if len(artifacts) != 1:
                return r[tuple[Path, ...]].fail(
                    f"Dependency build must publish one wheel: {destination}",
                )
            wheels.extend(artifacts)
        return r[tuple[Path, ...]].ok(tuple(wheels))

    @staticmethod
    def create_python_environment(
        root: Path,
        *,
        dependency_projects: Sequence[Path] = (),
        session_runtime: p.Tests.SessionRuntime | None = None,
        requirements: tuple[str, ...] = (),
    ) -> p.Result[bool]:
        """Provision a physical fixture venv with session-built real dependencies.

        ``requirements`` are further registry pins installed with the
        dependency closure, such as the gate tools a scanned fixture runs.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        binary = u.Infra.managed_mise_binary(c.Infra.UV, Path.cwd())
        if binary.failure:
            return r[bool].from_failure(binary)
        environment = u.Infra.runtime_environment_dir(root)
        environment.parent.mkdir(parents=True, exist_ok=True)
        TestsFlextInfraUtilitiesToolingFixture.managed_uv()
        # Provisioning owns the whole environment: a case that re-provisions
        # its workspace replaces the previous interpreter (uv refuses to reuse
        # an existing venv without ``--clear``).
        created = u.Cli.run(
            [
                str(binary.value),
                "venv",
                "--clear",
                "--python",
                sys.executable,
                str(environment),
            ],
            m.Cli.RunRequest(cwd=root),
        ).map(lambda _: True)
        if created.failure:
            return created
        if dependency_projects:
            # The installed wheels bring their own dependency closure; binding
            # the generator runtime as well would give a distribution two
            # installations, which the codemod rule plan refuses.
            return TestsFlextInfraUtilitiesToolingFixture._install_dependency_wheels(
                binary.value,
                environment,
                dependency_projects,
                session_runtime,
                requirements,
            )
        # Without fixture wheels, Rope resolves pydantic and the other runtime
        # libraries through the generator runtime (uv ignores
        # --system-site-packages when the parent is itself a uv venv). The
        # runtime is bound as a site directory so its own .pth files (editable
        # installs such as flext-infra's) run and its packages are importable.
        fixture_site = next(environment.glob("lib/python*/site-packages"), None)
        if fixture_site is None:
            return created
        purelib = Path(sysconfig.get_paths()["purelib"])
        return u.Cli.files_write_text(
            fixture_site / "flext-fixture-runtime.pth",
            f"import site; site.addsitedir({str(purelib)!r})\n",
        )

    @staticmethod
    def _install_dependency_wheels(
        uv: Path,
        environment: Path,
        dependency_projects: Sequence[Path],
        session_runtime: p.Tests.SessionRuntime | None,
        requirements: tuple[str, ...],
    ) -> p.Result[bool]:
        """Bind session-built real dependency wheels into the fixture venv.

        Returns:
            The binding result.

        """
        if session_runtime is None:
            return r[bool].fail("Fixture dependency builds require a session runtime")
        wheels = TestsFlextInfraUtilitiesToolingFixture.python_dependency_wheels(
            session_runtime.storage,
            tuple(dependency_projects),
        )
        if wheels.failure:
            return r[bool].from_failure(wheels)
        closure = TestsFlextInfraUtilitiesToolingFixture._session_dependency_closure(
            uv,
            session_runtime.directory,
            tuple(
                (
                    tm.ok(u.Infra.read_project_metadata_result(project)).project.name,
                    wheel.resolve(),
                )
                for project, wheel in zip(
                    dependency_projects, wheels.value, strict=True
                )
            ),
            requirements,
        )
        if closure.failure:
            return r[bool].from_failure(closure)
        return TestsFlextInfraUtilitiesToolingFixture._bind_dependency_closure(
            environment,
            closure.value,
        )

    @staticmethod
    @cache
    def _session_dependency_closure(
        uv: Path,
        directory: Path,
        wheels: tuple[tuple[str, Path], ...],
        requirements: tuple[str, ...],
    ) -> p.Result[Path]:
        """Install one dependency closure once per session worker.

        The session allocation owns one physical environment for the exact
        wheels and requirements. Installation uses the configured uv link mode.
        Each fixture environment binds that closure as a site directory it
        never writes, avoiding repeated installation of the same dependencies.

        Returns:
            The closure environment, or the original installation failure.

        """
        digest = hashlib.sha256()
        for name, wheel in wheels:
            digest.update(f"{name}\0{wheel}\0".encode())
        for requirement in requirements:
            digest.update(f"{requirement}\0".encode())
        closure = directory / "dependency-closures" / digest.hexdigest()
        closure.parent.mkdir(parents=True, exist_ok=True)
        created = u.Cli.run(
            (str(uv), "venv", "--python", sys.executable, str(closure)),
            m.Cli.RunRequest(cwd=directory),
        )
        if created.failure:
            return r[Path].from_failure(created)
        overrides = closure / "fixture-wheel-overrides.txt"
        bound = u.Cli.files_write_text(
            overrides,
            "".join(f"{name} @ {wheel.as_uri()}\n" for name, wheel in wheels),
        )
        if bound.failure:
            return r[Path].from_failure(bound)
        return u.Cli.run(
            (
                str(uv),
                "pip",
                "install",
                "--python",
                str(closure),
                "--override",
                str(overrides),
                "--link-mode",
                config.Infra.codegen.toolchain.uv_link_mode,
                *(str(wheel) for _, wheel in wheels),
                *requirements,
            ),
            m.Cli.RunRequest(cwd=directory),
        ).map(lambda _: closure)

    @staticmethod
    def _bind_dependency_closure(environment: Path, closure: Path) -> p.Result[bool]:
        """Bind a session closure into one fixture's own physical environment.

        The fixture environment stays a separate physical venv: its own
        ``site-packages`` and ``bin`` receive every case-local change, so a
        test that installs into or recreates its environment never reaches
        another test. The closure contributes its packages through a site
        directory (its ``.pth`` files run) and its executables through links
        for names the fixture environment does not define itself.

        Returns:
            The binding result.

        """
        binding = TestsFlextInfraUtilitiesToolingFixture._closure_binding(
            environment, closure
        )
        if binding is None:
            return r[bool].fail(
                f"fixture environment has no site-packages: {environment}"
            )
        provisioned = Path(sys.executable).parent.name
        fixture_bin = environment / provisioned
        for executable in sorted((closure / provisioned).iterdir()):
            destination = fixture_bin / executable.name
            if not destination.exists() and not destination.is_symlink():
                destination.symlink_to(executable)
        return u.Cli.files_write_text(*binding)

    @staticmethod
    def _closure_binding(environment: Path, closure: Path) -> tuple[Path, str] | None:
        """Return the site file that binds ``closure`` and its exact text.

        Returns:
            The path and content, or absence when either has no site-packages.

        """
        fixture_site = next(environment.glob("lib/python*/site-packages"), None)
        closure_site = next(closure.glob("lib/python*/site-packages"), None)
        if fixture_site is None or closure_site is None:
            return None
        return (
            fixture_site / "flext-fixture-dependencies.pth",
            f"import site; site.addsitedir({str(closure_site)!r})\n",
        )

    @staticmethod
    def _linked_by_bound_closure(environment: Path, destination: Path) -> bool:
        """Return whether ``destination`` is the link its bound closure received.

        Returns:
            True only for the same executable of the closure this environment
            binds; another session's or another digest's closure is foreign.

        """
        directory = destination.readlink().parent
        binding = TestsFlextInfraUtilitiesToolingFixture._closure_binding(
            environment, directory.parent
        )
        return (
            binding is not None
            and binding[0].is_file()
            and binding[0].read_text(encoding=c.DEFAULT_ENCODING) == binding[1]
            and destination.readlink()
            == directory.parent / destination.parent.name / destination.name
        )

    @classmethod
    def provision_python_project_environment(cls, root: Path) -> p.Result[bool]:
        """Provision a fixture interpreter and its real editable project.

        Returns:
            The installation result or the original environment failure.

        """
        created = cls.create_python_environment(root)
        if created.failure:
            return r[bool].from_failure(created)
        binary = u.Infra.managed_mise_binary(c.Infra.UV, Path.cwd())
        if binary.failure:
            return r[bool].from_failure(binary)
        return u.Cli.run(
            (
                str(binary.value),
                "pip",
                "install",
                "--no-deps",
                "--link-mode",
                config.Infra.codegen.toolchain.uv_link_mode,
                "--python",
                str(u.Infra.runtime_environment_dir(root)),
                "--editable",
                str(root),
            ),
            m.Cli.RunRequest(cwd=root),
        ).map(lambda _: True)

    @classmethod
    def provision_scan_workspace(
        cls,
        root: Path,
        *,
        session_runtime: p.Tests.SessionRuntime,
        requirements: tuple[str, ...] = (),
    ) -> p.Result[bool]:
        """Provision a fixture workspace with the provider its rule plan elects.

        The rule plan reads the target repository's own physical runtime and
        discovers providers only among the distributions installed there
        (``test_rule_plan_target_environment``). A scannable fixture therefore
        carries the tool's own distribution together with the workspace's
        declared local dependency closure, never the invoking interpreter's
        environment. The closure is installed once per session worker and
        bound into the fixture's own environment.

        Returns:
            The installation result or the original environment failure.

        """
        checkout = tm.not_none(u.Infra.project_root(Path(__file__)))
        dependency_projects = tuple(
            dict.fromkeys((
                checkout,
                *cls.python_dependency_projects(
                    checkout, session_runtime=session_runtime
                ),
                *cls.python_dependency_projects(root, session_runtime=session_runtime),
            ))
        )
        return cls.create_python_environment(
            root,
            dependency_projects=dependency_projects,
            session_runtime=session_runtime,
            requirements=requirements,
        )

    @staticmethod
    def provision_checkout(root: Path) -> None:
        """Make a fixture root a checkout whose environment owns the edit tools.

        Protected edits resolve every ``c.Infra.LINT_TOOLS`` executable plus
        python and pytest fail-closed from the checkout's runtime environment
        (``u.Infra.runtime_environment_dir``), which requires a Git checkout.
        The fixture becomes one through the single fixture Git owner and
        receives a genuine physical Python environment from the existing fixture
        environment owner. Gate executables remain linked to the provisioned
        suite binaries; Python itself belongs to the fixture environment.

        Raises:
            FileExistsError: If fixture tool conflicts with provisioned executable; or
                if fixture tool path is already occupied.
            FileNotFoundError: If setup did not provision.
            ValueError: If the fixture environment redirects to another checkout.

        """
        # Provisioning a runtime never rewrites a checkout's declared identity:
        # an existing checkout keeps its origin, only a bare root becomes one.
        if not (root / c.Infra.GIT_DIR).exists():
            TestsFlextInfraUtilitiesGit.initialize_git_repo(root)
        environment = u.Infra.runtime_environment_dir(root)
        if environment.is_symlink():
            msg = f"Fixture environment must be physical: {environment}"
            raise ValueError(msg)
        if not (environment / "pyvenv.cfg").is_file():
            TestsFlextInfraUtilitiesToolingFixture.create_python_environment(
                root,
            ).unwrap()
        provisioned = Path(sys.executable).parent
        bin_dir = environment / provisioned.name
        bin_dir.mkdir(parents=True, exist_ok=True)
        tools = {command[0] for _, command in c.Infra.LINT_TOOLS}
        for name in sorted((tools | {c.Infra.PYTEST}) - {c.Infra.PYTHON}):
            source = provisioned / name
            if not source.is_file():
                msg = f"setup did not provision {name}: {source}"
                raise FileNotFoundError(msg)
            destination = bin_dir / name
            if destination.is_symlink():
                if destination.resolve(strict=True) == source.resolve(
                    strict=True
                ) or TestsFlextInfraUtilitiesToolingFixture._linked_by_bound_closure(
                    environment, destination
                ):
                    continue
                msg = (
                    f"fixture tool conflicts with provisioned executable: {destination}"
                )
                raise FileExistsError(msg)
            if destination.is_file() and os.access(destination, os.X_OK):
                continue
            if destination.exists():
                msg = f"fixture tool path is already occupied: {destination}"
                raise FileExistsError(msg)
            destination.symlink_to(source)

    @staticmethod
    def reflink_copy_tree(source: Path, destination: Path) -> None:
        """Copy a fixture tree sharing its extents where the filesystem can.

        ``shutil.copytree`` writes every byte again; coreutils ``cp`` with
        ``--reflink=auto`` clones extents on copy-on-write filesystems and
        falls back to a byte copy elsewhere, so a fixture never duplicates the
        environments and Git objects it copies.
        """
        destination.parent.mkdir(parents=True, exist_ok=True)
        tm.ok(
            u.Cli.run(
                ("cp", "-a", "--reflink=auto", str(source), str(destination)),
                m.Cli.RunRequest(cwd=source.parent),
            ).map(lambda _: True)
        )

    @staticmethod
    def write_beyond_path_max(root: Path, file_name: str, content: bytes) -> Path:
        """Write one file in a directory no path-based call can list.

        The directory lies beyond ``PATH_MAX``, so listing it by path fails
        with ``ENAMETOOLONG`` for every user, root included; permission bits
        would not stop root. The tree is built with ``dir_fd``-relative calls
        and stays inside ``root``.

        Returns:
            The lexical path of the unlistable directory.

        """
        segment = "d" * 200
        depth = os.pathconf(root, "PC_PATH_MAX") // (len(segment) + 1) + 1
        descriptor = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
        try:
            for _ in range(depth):
                os.mkdir(segment, dir_fd=descriptor)
                child = os.open(
                    segment, os.O_RDONLY | os.O_DIRECTORY, dir_fd=descriptor
                )
                os.close(descriptor)
                descriptor = child
            written = os.open(
                file_name,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                0o644,
                dir_fd=descriptor,
            )
            try:
                os.write(written, content)
            finally:
                os.close(written)
        finally:
            os.close(descriptor)
        return root.joinpath(*(segment,) * depth)

    @staticmethod
    def copy_tracked_mise_seeds(root: Path, *, source_root: Path | None = None) -> None:
        """Copy and trust Mise inputs from this checkout or a native upgrade seed.

        A governed repository carries the declaration and the dependency lock
        together. Native dependency graphs referenced by the lock must travel
        with it so frozen setup never resolves replacements. Conform renders
        declarations; only ``make upg`` resolves new versions. The fixture
        reuses the shared Mise executable; it never copies it.
        """
        source_root = (
            tm.not_none(u.Infra.project_root(Path(__file__)))
            if source_root is None
            else source_root
        )
        for relative in (
            c.Infra.MISE_TOML_FILENAME,
            c.Infra.MISE_LOCK_FILENAME,
        ):
            source = source_root / relative
            destination = root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            _ = shutil.copy2(source, destination)
        reader = tm.ok(
            u.Infra.managed_mise_self(tm.not_none(u.Infra.project_root(Path(__file__))))
        )
        tm.ok(
            u.Cli.run(
                (str(reader), "trust", str(root / c.Infra.MISE_TOML_FILENAME)),
                m.Cli.RunRequest(cwd=root),
            ).map(lambda _: True)
        )

    @staticmethod
    def write_executable(path: Path, body: str) -> None:
        """Write one executable fixture with deterministic permissions."""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding=c.DEFAULT_ENCODING)
        path.chmod(0o755)

    @staticmethod
    def system_path_without_mise(
        root: Path, *, search_path: Sequence[str] | None = None
    ) -> Path:
        """Expose the caller's native tools with Mise deliberately absent.

        Returns:
            The directory of native executable links.

        """
        destination = root / "system-bin"
        destination.mkdir()
        directories = (
            os.defpath.split(os.pathsep) if search_path is None else search_path
        )
        for directory in dict.fromkeys(directories):
            bin_directory = Path(directory)
            if not bin_directory.is_dir():
                continue
            for source in bin_directory.iterdir():
                target = destination / source.name
                if (
                    source.stem != c.Infra.MISE
                    and not target.exists()
                    and source.is_file()
                    and os.access(source, os.X_OK)
                ):
                    target.symlink_to(source.resolve())
        tm.that(shutil.which(c.Infra.MISE, path=str(destination)), eq=None)
        return destination

    @staticmethod
    def cold_mise_environment(receipts: Path) -> Mapping[str, str]:
        """Give the cold checkout its own Mise installs, state and cache.

        Returns:
            The native storage variables shared by setup and later probes.

        """
        storage = receipts / c.Tests.COLD_MISE_STORAGE
        return {
            c.Infra.MISE_BOOTSTRAP_STORAGE_ROOT_VARIABLE: str(storage / "data"),
            "MISE_STATE_DIR": str(storage / "state"),
            "MISE_CACHE_DIR": str(storage / "cache"),
        }

    @staticmethod
    def isolated_mise_environment(root: Path) -> Mapping[str, str]:
        """Confine native Mise configuration, installs, state and caches.

        Returns:
            The environment that keeps every native Mise path under ``root``.

        """
        return {
            "HOME": str(root / "home"),
            "XDG_CONFIG_HOME": str(root / "xdg-config"),
            "XDG_DATA_HOME": str(root / "data"),
            "XDG_STATE_HOME": str(root / "state"),
            "XDG_CACHE_HOME": str(root / "cache"),
            "MISE_CONFIG_DIR": str(root / "xdg-config/mise"),
            "MISE_DATA_DIR": str(root / "data/mise"),
            "MISE_STATE_DIR": str(root / "state/mise"),
            "MISE_CACHE_DIR": str(root / "cache/mise"),
            "MISE_TMP_DIR": str(root / "tmp/mise"),
            "MISE_INSTALLS_DIR": str(root / "data/mise/installs"),
            "MISE_DOWNLOADS_DIR": str(root / "data/mise/downloads"),
            "MISE_PLUGINS_DIR": str(root / "data/mise/plugins"),
            "MISE_SHIMS_DIR": str(root / "data/mise/shims"),
        }

    @staticmethod
    def run_isolated_make(
        args: Sequence[str],
        *,
        cwd: Path,
        env: Mapping[str, str] | None = None,
        private_env: Mapping[str, t.SecretStr] | None = None,
        capture: bool = True,
    ) -> p.Result[p.Cli.CommandOutput]:
        """Run Make without undeclared state inherited from outer pytest.

        An isolated CLI configuration and session bus keep the operator's
        stored credentials out of test subprocesses. Tests can explicitly
        provide private values at the child-process boundary. The C locale keeps
        native diagnostics independent of the operator's language.

        Returns:
            The resulting ``p.Result[p.Cli.CommandOutput]``.

        """
        with TemporaryDirectory(prefix="flext-gh-") as gh_config:
            return u.Cli.run(
                [c.Infra.MAKE, *args],
                m.Cli.RunRequest(
                    cwd=cwd,
                    env={
                        "LC_ALL": "C",
                        "GH_CONFIG_DIR": gh_config,
                        "DBUS_SESSION_BUS_ADDRESS": "disabled:",
                        # Make translates its messages to the host language.
                        "LC_ALL": "C",
                        **(env or {}),
                        **{
                            key: value.get_secret_value()
                            for key, value in (private_env or {}).items()
                        },
                    },
                    remove_env_keys=tuple(
                        key
                        for key in c.Tests.MAKE_ISOLATION_ENV_KEYS
                        if (env is None or key not in env)
                        and (private_env is None or key not in private_env)
                    ),
                    check=False,
                    output=(
                        c.Cli.ProcessOutputMode.TEXT
                        if capture
                        else c.Cli.ProcessOutputMode.INHERIT
                    ),
                ),
            )

    @staticmethod
    def is_docker_available() -> bool:
        """Return whether Docker is available to integration tests.

        Returns:
            Whether Docker is available to integration tests.

        """
        return shutil.which("docker") is not None

    @staticmethod
    def cli_shim(bin_dir: Path, name: str) -> Path:
        """Provide an executable that records arguments without reaching a service.

        ``gh`` and ``uv publish`` talk to GitHub and to a package index; a
        unit test proves the protocol's command contract against a recorded
        invocation, never against the real remote.

        Returns:
            The resulting ``Path``.

        """
        bin_dir.mkdir(parents=True, exist_ok=True)
        log = bin_dir / f"{name}.log"
        shim = bin_dir / name
        # Like a REST-only host the shim refuses every subcommand GitHub
        # resolves through GraphQL. A read of the pull requests answers the
        # open numbers a test writes to ``<name>.open``, and every call fails
        # with the cause a test writes to ``<name>.refused``; one written to
        # ``<name>.readonly`` fails only the writes.
        shim.write_text(
            "#!/bin/sh\n"
            f'printf "%s\\n" "$*" >> "{log}"\n'
            f'open="{bin_dir / name}.open"\n'
            f'refused="{bin_dir / name}.refused"\n'
            f'readonly="{bin_dir / name}.readonly"\n'
            'if [ -f "$refused" ]; then cat "$refused" >&2; exit 1; fi\n'
            'case "$*" in\n'
            '"api graphql"*) echo "HTTP 403: no GraphQL" >&2; exit 1 ;;\n'
            '"api --method "*) '
            '[ ! -f "$readonly" ] || { cat "$readonly" >&2; exit 1; } ;;\n'
            '"api "*"/pulls?"*) [ ! -f "$open" ] || cat "$open" ;;\n'
            '"api "*) ;;\n'
            '*) echo "HTTP 403: no GraphQL" >&2; exit 1 ;;\n'
            "esac\n",
            encoding="utf-8",
        )
        shim.chmod(0o755)
        return log


__all__: list[str] = ["TestsFlextInfraUtilitiesToolingFixture"]
