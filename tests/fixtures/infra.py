"""Pytest fixtures for FLEXT infra tests.

Provides reusable fixtures for creating real project structures using tmp_path.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from collections.abc import Iterator
from contextlib import chdir
from importlib.metadata import version
from pathlib import Path

import pytest

from flext_infra import FlextInfraSettings, config, settings, workspace
from flext_infra.codegen import FlextInfraCodegenConform
from flext_infra.codemod.loop import FlextInfraCodemodLoopPhaseImportNormalization
from flext_infra.deps import FlextInfraPyprojectModernizer
from tests import c, infra, m, p, t, tm, u

_PROJECT_ROOT = tm.not_none(u.Infra.project_root(Path(__file__)))


@pytest.fixture(scope="session")
def semantic_cutover_runtime(tmp_path_factory: pytest.TempPathFactory) -> None:
    """Load the semantic-cutover runtime once per worker, at session setup.

    The first read of the libcst-backed cutover members loads
    ``libcst.codemod`` (~1.3 s cold) and the first rope workspace costs
    ~0.5 s. Session setup belongs to the suite deadline, so no ordinary item
    budget pays that one-time cost (docs/guides/testing.md, execution budgets).
    """
    _ = u.Infra.relocate_declared_exports
    with infra.rope_workspace(tmp_path_factory.mktemp("rope-runtime")):
        pass


@pytest.fixture(scope="session")
def codemod_rule_plan_runtime(tmp_path_factory: pytest.TempPathFactory) -> None:
    """Compose one codemod rule plan per worker, at session setup.

    The first composition probes the target interpreter (~1.4 s cold) and
    parses the governed rule catalog (~0.5 s); both are memoized per process
    and a warm composition costs ~0.1 s. Session setup belongs to the suite
    deadline, so no ordinary item budget pays that one-time cost
    (docs/guides/testing.md, execution budgets).
    """
    root, _package = u.Tests.create_lazy_init_workspace(
        tmp_path_factory.mktemp("rule-plan-runtime")
    )
    tm.ok(u.Infra.codemod_compose_rule_plan(root, {root: None}, catalogs={}))


@pytest.fixture(scope="session")
def import_normalization_runtime(tmp_path_factory: pytest.TempPathFactory) -> None:
    """Normalize one lazy-package checkout per worker, at session setup.

    The first normalization loads the graph engine behind import-cycle
    detection (networkx, ~0.3 s cold), resolves the deferred lazy members and
    builds the deferred models it reads; all are memoized per process and a
    warm normalization costs ~0.6 s. Session setup belongs to the suite
    deadline, so no ordinary item budget pays that one-time cost
    (docs/guides/testing.md, execution budgets).
    """
    root, package = u.Tests.create_lazy_init_workspace(
        tmp_path_factory.mktemp("import-normalization-runtime")
    )
    u.Tests.initialize_git_repo(root)
    _ = FlextInfraCodemodLoopPhaseImportNormalization.apply_files(
        root, (package / "__init__.py",)
    )


@pytest.fixture(scope="session")
def codegen_render_runtime(tmp_path_factory: pytest.TempPathFactory) -> None:
    """Render one Git project's codegen projections per worker, at session setup.

    The first codegen-input load imports the Rope project-kind probe, builds
    the deferred codegen models and proves the Git binary (~1.5 s cold); the
    first VS Code render and template compile add ~0.7 s. All are memoized
    per process and a warm load and render cost ~0.3 s. Session setup belongs
    to the suite deadline, so no ordinary item budget pays that one-time cost
    (docs/guides/testing.md, execution budgets).
    """
    project = u.Tests.mk_project(
        tmp_path_factory.mktemp("codegen-render-runtime"),
        "codegen-render-runtime",
        pyproject='[project]\nname = "codegen-render-runtime"\nversion = "0.1.0"\n',
        with_src=True,
    )
    u.Tests.initialize_git_repo(project)
    inputs = tm.ok(u.Infra.load_codegen_inputs(project))
    tm.ok(
        u.Cli.template_render(
            u.Infra.codegen_templates_root(inputs.spec)
            / "base"
            / f"{c.Infra.MISE_TOML_FILENAME}.j2",
            inputs.spec.toolchain,
        )
    )
    tm.ok(FlextInfraCodegenConform.Generate.render_vscode_settings(project))


@pytest.fixture(scope="session")
def pyproject_conform_runtime(tmp_path_factory: pytest.TempPathFactory) -> None:
    """Conform one Git project's pyproject per worker, at session setup.

    The first ``conform_source`` call loads the codegen inputs, the tooling
    context and the pyproject phase pipeline (~2.3 s cold); all are memoized
    per process and a warm conform costs ~0.25 s. Session setup belongs to the
    suite deadline, so no ordinary item budget pays that one-time cost
    (docs/guides/testing.md, execution budgets).
    """
    project = u.Tests.mk_project(
        tmp_path_factory.mktemp("pyproject-conform-runtime"),
        "pyproject-conform-runtime",
        pyproject='[project]\nname = "pyproject-conform-runtime"\nversion = "0.1.0"\n',
        with_src=True,
    )
    u.Tests.initialize_git_repo(project)
    u.Tests.copy_tracked_mise_seeds(project)
    pyproject = project / c.PYPROJECT_FILENAME
    tm.ok(
        FlextInfraPyprojectModernizer(
            repository_root=project,
            skip_comments=True,
            skip_check=True,
        ).conform_source(
            pyproject.read_text(encoding=c.DEFAULT_ENCODING),
            path=pyproject,
            topology=m.Infra.PyprojectDeclaredTopology(),
            codegen=tm.ok(u.Infra.load_codegen_inputs(project)).spec,
        )
    )


@pytest.fixture
def native_cprofile(tmp_path: Path) -> Path:
    """Create real pstats outside any profiler owned by the pytest worker.

    Returns:
        The independently measured native profile.

    """
    profile = tmp_path / c.Infra.REPORTS_DIR_NAME / "fixture.pstats"
    profile.parent.mkdir(parents=True, exist_ok=True)
    workload = tmp_path / "profile_workload.py"
    workload.write_text("sum(range(3))\n", encoding=c.DEFAULT_ENCODING)
    tm.ok(
        u.Cli.run((
            sys.executable,
            "-m",
            "cProfile",
            "-o",
            str(profile),
            str(workload),
        ), m.Cli.RunRequest(cwd=tmp_path)).map(lambda _: True)
    )
    return profile


@pytest.fixture
def native_consumer(tmp_path: Path) -> p.Tests.NativeConsumer:
    """Run native reference probes against real fixture source trees.

    Returns:
        The resulting ``p.Tests.NativeConsumer``.

    """
    runtime = tm.ok(
        workspace.FlextInfraWorkspaceDetector.resolution_context(_PROJECT_ROOT)
    ).runtime_root
    prelude = (
        "import importlib, pathlib, sys\n"
        "from pathlib import Path\n"
        "from flext_infra import m\n"
        "from flext_infra.workspace import "
        "FlextInfraWorkspaceNativeReference as native\n"
        f"runtime_root = Path({str(runtime)!r})\n"
    )

    def consume(code: str, *arguments: str, cwd: Path | None = None) -> None:
        u.Tests.run_lazy_init_probe(
            prelude + code,
            python_paths=(),
            arguments=arguments,
            cwd=tmp_path if cwd is None else cwd,
        )

    return consume


@pytest.fixture
def lazy_init_directory_workspace(
    governed_project: Path,
    *,
    authored: bool,
) -> tuple[Path, Path]:
    """Prepare the physical repository before its directory-scanning call.

    Returns:
        The authored or generation-eligible repository and source package.

    """
    return (
        (governed_project, governed_project / "src" / "pkg")
        if authored
        else u.Tests.create_lazy_init_workspace(governed_project)
    )


@pytest.fixture
def declaration_workspace(
    tmp_path: Path,
    session_runtime: p.Tests.SessionRuntime,
) -> tuple[Path, Path]:
    """Provide the standard FLEXT workspace fabric for native declarations.

    The rule plan is elected against the target repository's own physical
    runtime, so the fixture provisions that environment with the workspace's
    real local dependencies once for every test that scans it
    (``test_rule_plan_target_environment``).

    Returns:
        The resulting ``tuple[Path, Path]``.

    """
    root, package = u.Tests.create_lazy_init_workspace(tmp_path)
    tm.ok(
        u.Tests.provision_scan_workspace(
            root,
            session_runtime=session_runtime,
        )
    )
    return root, package


@pytest.fixture
def source_preview_workspace(
    tmp_path: Path,
    session_runtime: p.Tests.SessionRuntime,
) -> tuple[Path, Path]:
    """Provide source preview with its own physical runtime and real dependencies.

    Returns:
        The workspace root and its source package.

    """
    root = tmp_path.with_name(f"{tmp_path.name}-source-preview")
    root.mkdir()
    u.Tests.initialize_git_repo(root)
    package = u.Tests.src_package(
        root,
        "sample",
        pyproject=(
            "[project]\nname = 'sample'\nversion = '1.0.0'\n"
            f'dependencies = ["{config.Infra.name}"]\n'
        ),
    )
    tm.ok(
        u.Tests.create_python_environment(
            root,
            dependency_projects=u.Tests.python_dependency_projects(
                root, session_runtime=session_runtime
            ),
            session_runtime=session_runtime,
        ),
    )
    return root, package


def _modernizer_pyproject(name: str) -> str:
    return f'[project]\nname = "{name}"\nversion = "0.1.0"\n'


def _modernizer_workspace_pyproject(*members: str) -> str:
    base = _modernizer_pyproject("workspace")
    if not members:
        return base
    members_text = ", ".join(f'"{member}"' for member in members)
    return f"{base}\n[tool.uv.workspace]\nmembers = [{members_text}]\n"


def _write_modernizer_codegen_config(workspace: Path) -> None:
    """Copy the valid governed SSOT into the isolated modernizer owner.

    Constraint rewriting validates the complete typed codegen contract and
    must never write the installed infrastructure checkout (flext-eles2).
    """
    config_dir = workspace / c.Infra.CODEGEN_CONFIG_DIR
    config_dir.mkdir(parents=True, exist_ok=True)
    (config_dir / c.Infra.CODEGEN_CONFIG_FILENAME).write_bytes(
        (
            _PROJECT_ROOT / c.Infra.CODEGEN_CONFIG_DIR / c.Infra.CODEGEN_CONFIG_FILENAME
        ).read_bytes(),
    )


@pytest.fixture
def deptry_report_payload(fixture_tree: p.Tests.FixtureTree) -> t.JsonPayload:
    """Provide ``deptry_report_payload``.

    Returns:
        The resulting ``t.JsonPayload``.

    """
    parsed = u.Cli.json_loads(
        (fixture_tree("deps") / "deptry_report.json").read_text(encoding="utf-8")
    )
    parsed = tm.not_none(parsed)
    tm.ok(parsed)
    return parsed.value


@pytest.fixture
def runner_ci_context_cleared() -> Iterator[None]:
    """Keep the runner's CI context out of every test body.

    The approval path runs the suite under ``CI=Y``: collection reads it to
    deselect CI-excluded tests, but a test body must behave identically on a
    runner and on a workstation. Inherited ``CI`` silently selected CI-only
    contracts (the CI member identity, the CI resolution guard) in local
    scenarios; a scenario that exercises a CI contract passes the configured
    variable explicitly.

    Yields:
        Control inside the scoped environment.

    """
    # Make also detects the runner independently of the approval token.
    policy = config.Infra.codegen.make.ci
    with u.Tests.env_vars_context(
        vars_to_clear=(policy.variable, policy.remote_variable),
    ):
        yield


@pytest.fixture(scope="session")
def suite_git_config_isolated(
    tmp_path_factory: pytest.TempPathFactory,
) -> Iterator[Path]:
    """Keep the host's global and system Git configuration out of every test.

    Git reads ``~/.gitconfig`` and the system file for every command a test or
    the code under test runs. A host that signs commits (``commit.gpgsign``,
    ``gpg.ssh.program``), rewrites URLs or sets other defaults would otherwise
    change fixture behavior, so the suite reads empty session-owned global and
    system files instead; an explicit ``--system`` read still works. A
    scenario that exercises global configuration still points
    ``GIT_CONFIG_GLOBAL`` at its own fixture file.
    The verb's own process-scoped ``GIT_CONFIG_COUNT`` policy (the uv cache's
    file transport) is not host configuration and stays inherited.

    Yields:
        The session's empty global Git configuration file.

    """
    directory = tmp_path_factory.mktemp("git-config")
    global_config = directory / "global.gitconfig"
    system_config = directory / "system.gitconfig"
    for path in (global_config, system_config):
        path.write_text("", encoding=c.DEFAULT_ENCODING)
    with u.Tests.env_vars_context({
        "GIT_CONFIG_GLOBAL": str(global_config),
        "GIT_CONFIG_SYSTEM": str(system_config),
    }):
        yield global_config


@pytest.fixture(scope="session")
def suite_runtime_root() -> Path:
    """Elect the runtime that owns this suite's checkout, through its owner.

    Fixture checkouts declare it as their runtime root, as a composed member
    declares its workspace's: the probes then run in a real environment
    holding the FLEXT packages, never in the bare runner interpreter.

    Returns:
        The physical runtime root of the suite checkout.

    """
    return tm.ok(u.Infra.runtime_owner_root(_PROJECT_ROOT))


@pytest.fixture(scope="session")
def infra_project_root() -> Path:
    """Return the flext-infra checkout whose real facades the suite exercises.

    Returns:
        The project root holding flext-infra's ``pyproject.toml``.

    """
    return _PROJECT_ROOT


@pytest.fixture
def profiling_enabled() -> Iterator[None]:
    """Opt child processes into profiling through the typed settings owner.

    Profiling is opt-in; the variable is the settings field's own declared
    alias, so a renamed setting cannot leave the scenario silently unprofiled.

    Yields:
        Control while spawned processes inherit the enabled setting.

    """
    alias = type(settings.Infra).model_fields["profile"].validation_alias
    tm.that(alias, is_=str)
    with u.Tests.env_vars_context(
        env_vars={str(alias): c.ParserBooleanToken.TRUE},
    ):
        yield


@pytest.fixture
def profile_cli_project(tmp_path: Path) -> Iterator[Path]:
    """Provide a real CLI project and restore its profiling settings.

    Yields:
        The project root used as the CLI working directory.

    """
    root, _ = u.Tests.create_lazy_init_workspace(tmp_path)
    previous = FlextInfraSettings.fetch_global().Infra
    try:
        with chdir(root):
            yield root
    finally:
        FlextInfraSettings.update_global(
            Infra={
                "profile": previous.profile,
                "profile_output": (
                    None
                    if previous.profile_output is None
                    else str(previous.profile_output)
                ),
            }
        )


@pytest.fixture
def tool_config_document() -> p.Infra.ToolConfigDocument:
    """Provide ``tool_config_document``.

    Returns:
        The resulting ``m.Infra.ToolConfigDocument``.

    """
    return u.Tests.tool_config_document()


@pytest.fixture
def real_toml_project(tmp_path: Path) -> Path:
    """Create a real project with valid pyproject.toml.

    Returns:
        The resulting ``Path``.

    """
    project_root = tmp_path / "test_project"
    project_root.mkdir()
    pyproject_content = """\
[build-system]
requires = ["poetry-core>=1.0.0"]
build-backend = "poetry.core.masonry.api"

[project]
name = "test-project"
version = "0.1.0"
description = "Test project"
authors = [{name = "Test", email = "test@example.com"}]
"""
    (project_root / c.PYPROJECT_FILENAME).write_text(pyproject_content)
    return project_root


@pytest.fixture
def real_makefile_project(tmp_path: Path) -> Path:
    """Create a real project with valid Makefile.

    Returns:
        The resulting ``Path``.

    """
    project_root = tmp_path / "makefile_project"
    project_root.mkdir()
    makefile_content = """\
.PHONY: help setup check test

help:
\t@echo "Available targets"

setup:
\t@echo "Setting up"

check:
\t@echo "Checking"

test:
\t@echo "Testing"
"""
    (project_root / "Makefile").write_text(makefile_content)
    return project_root


@pytest.fixture
def real_python_package(tmp_path: Path) -> Path:
    """Create a real Python package with src layout.

    Returns:
        The resulting ``Path``.

    """
    project_root = tmp_path / "python_package"
    project_root.mkdir()
    src_dir = project_root / "src" / "test_pkg"
    src_dir.mkdir(parents=True)
    (src_dir / "__init__.py").write_text('"""Test package."""\n__version__ = "0.1.0"\n')
    (src_dir / "identity.py").write_text(
        '"""Substantive unique source consumed by real scanner fixtures."""\n\n'
        "def normalize_identity(parts: tuple[str, ...]) -> str:\n"
        '    """Normalize one ordered identity without duplicated code."""\n'
        "    normalized = tuple(part.strip() for part in parts if part.strip())\n"
        "    if not normalized:\n"
        '        raise ValueError("identity requires at least one non-empty part")\n'
        '    return "::".join(normalized).casefold()\n',
        encoding="utf-8",
    )
    (project_root / c.PYPROJECT_FILENAME).write_text(
        '[project]\nname = "test-pkg"\nversion = "0.1.0"\n',
    )
    u.Tests.WorktreeFixture.register_checker_workspace(tmp_path, project_root)
    return project_root


@pytest.fixture
def cached_runner_project(tmp_path: Path) -> Path:
    """Create a real one-test consumer for the public cached pytest runner.

    Returns:
        The resulting ``Path``.

    """
    project_root = tmp_path / "cached_runner_project"
    policy = config.Infra.codegen.make.testmon_cache
    package_root = project_root / c.Infra.DEFAULT_SRC_DIR / "runner_sample"
    tests_root = project_root / policy.target_directory
    package_root.mkdir(parents=True)
    tests_root.mkdir(parents=True)
    # Python source discovery reads a Git checkout, as every real consumer is.
    u.Tests.initialize_git_repo(project_root)
    # A faithful consumer project carries the fleet-standard coverage
    # boundary: the Cython provider mapping of dependency_injector is not
    # parseable source and is omitted by every fleet coverage config.
    tm.ok(
        u.Cli.toml_write_mapping(
            project_root / c.PYPROJECT_FILENAME,
            {
                "project": {"name": "runner-sample", "version": "0.1.0"},
                "tool": {
                    "coverage": {
                        "run": {"omit": ["*/dependency_injector/providers.pyx"]},
                    },
                    "pytest": {
                        "ini_options": {
                            "pythonpath": [c.Infra.DEFAULT_SRC_DIR],
                            "markers": list(
                                config.Infra.tooling.tools.pytest.standard_markers,
                            ),
                        },
                    },
                },
            },
        ),
    )
    (package_root / "__init__.py").write_text(
        "def answer() -> int:\n    return 42\n",
        encoding="utf-8",
    )
    # The runner contract is proven through process evidence (exit codes,
    # manifests, accounting), not through the child's assertion library. The
    # consumer's suite stays on plain asserts: every nested runner lifecycle
    # imports the child suite, and the shared assertion facade drags the full
    # infrastructure model materialization into each of those interpreters.
    (tests_root / "test_runtime.py").write_text(
        "from runner_sample import answer\n\n"
        "def test_runtime() -> None:\n"
        "    assert answer() == 42\n",
        encoding="utf-8",
    )
    u.Tests.git_bootstrap(project_root, ("init", "-b", c.Infra.GIT_MAIN))
    return project_root


@pytest.fixture
def policy_violation_project(
    tmp_path: Path,
    fixture_tree: p.Tests.FixtureTree,
) -> Path:
    """Create a real consumer whose suite violates the slow-timeout policy.

    Returns:
        The resulting ``Path``.

    """
    project_root = tmp_path / "policy_violation_project"
    policy = config.Infra.codegen.make.testmon_cache
    tests_root = project_root / policy.target_directory
    tests_root.mkdir(parents=True)
    # The ini value is an arbitrary non-production budget owned by this probe.
    tm.ok(
        u.Cli.toml_write_mapping(
            project_root / c.PYPROJECT_FILENAME,
            {
                "tool": {
                    "pytest": {
                        "ini_options": {
                            c.Infra.FLEXT_SLOW_TIMEOUT_SECONDS: "30",
                            "markers": list(
                                config.Infra.tooling.tools.pytest.standard_markers,
                            ),
                        },
                    },
                },
            },
        ),
    )
    fixture_tree("pytest-runner-policy-violation", destination=tests_root)
    u.Tests.initialize_git_repo(project_root)
    return project_root


@pytest.fixture
def repository_campaign_workspace(tmp_path: Path) -> Path:
    """Prepare the real Git workspace before repository campaign operations.

    Returns:
        The workspace whose sources the campaign calls change and verify.

    """
    root, _package = u.Tests.create_lazy_init_workspace(tmp_path)
    return root


@pytest.fixture(scope="session")
def mod_workspace_artifact(
    session_runtime: p.Tests.SessionRuntime,
) -> tuple[Path, Path]:
    """Build the worker's native refactor fixture distribution once.

    Returns:
        The source template and its backend-produced wheel.

    """
    project_document = u.read_project_document_cached(_PROJECT_ROOT)
    project = u.build_project_metadata(_PROJECT_ROOT, project_document)
    workspace = session_runtime.directory / "mod_workspace"
    build = config.Infra.codegen.scaffold.build
    build_backend = tm.ok(u.Cli.json_dumps(build.backend))
    build_requirements = tm.ok(u.Cli.json_dumps(list(build.requirements)))
    author_name = tm.ok(u.Cli.json_dumps(project.project.authors[0].name))
    license_id = tm.ok(
        u.Cli.json_dumps(
            u.Cli.json_walk_path(
                u.Infra.pyproject_payload(_PROJECT_ROOT / c.PYPROJECT_FILENAME),
                (c.Infra.PROJECT, c.Infra.LICENSE),
            ),
        ),
    )
    tm.ok(u.Cli.ensure_dir(workspace))
    tm.ok(
        u.Cli.atomic_write_text_file(
            workspace / c.PYPROJECT_FILENAME,
            (
                "[build-system]\n"
                f"build-backend = {build_backend}\n"
                f"requires = {build_requirements}\n"
                "\n"
                "[project]\n"
                f'name = "{workspace.name.replace("_", "-")}"\n'
                f'version = "{project.project.version}"\n'
                f"authors = [{{name = {author_name}}}]\n"
                f"license = {license_id}\n"
                f"{c.Infra.DEPENDENCIES} = []\n"
            ),
        ),
    )
    # A declared distribution owns a package: resolving the package name from
    # `[project].name` alone is impossible for a `flext-` distribution, so a
    # fixture without `src/<pkg>/` is not the project it claims to be. The
    # package follows the fixture's own declared name: naming it after the
    # real project would shadow the installed flext_infra for Rope, and every
    # packaged campaign binding (flext_infra.c / .t) would lose its owner.
    package_dir = workspace / c.Infra.DEFAULT_SRC_DIR / workspace.name
    tm.ok(u.Cli.ensure_dir(package_dir))
    tm.ok(
        u.Cli.atomic_write_text_file(
            package_dir / c.Infra.INIT_PY,
            '"""Public refactor-mod fixture package."""\n\n'
            "from __future__ import annotations\n",
        ),
    )
    tm.ok(
        u.Cli.atomic_write_text_file(
            workspace / "sample.py",
            # The fixture owns every name it uses and carries exactly one
            # defect: the governance rule the tests exercise. Undefined names
            # or an unresolvable import would make the diagnostic gates red for
            # a reason unrelated to the rule, and mod's own contract is that
            # the tree is clean before and after.
            (
                '"""Public refactor-mod fixture module with one governance defect."""\n'
                "\n"
                "from __future__ import annotations\n"
                "\n"
                "from flext_core import t\n"
                "\n"
                "class _FixtureInfra:\n"
                '    """Stand-in infra namespace owning every name'
                ' the fixture uses."""\n'
                "\n"
                "    @staticmethod\n"
                "    def serialization_lock_execute(\n"
                "        paths: tuple[str, ...], timeout: float\n"
                "    ) -> None:\n"
                '        """Accept the governed call shape without any effect."""\n'
                "\n"
                "\n"
                "class _FixtureFacade:\n"
                '    """Stand-in utilities facade exposing the infra namespace."""\n'
                "\n"
                "    Infra = _FixtureInfra\n"
                "\n"
                "\n"
                "u = _FixtureFacade()\n"
                "paths: tuple[str, ...] = ()\n"
                "timeout: float = 1.0\n"
                "\n"
                "u.Infra.serialization_lock_execute(paths, timeout)\n"
            ),
        ),
    )
    wheels = tm.ok(
        u.Tests.python_dependency_wheels(
            session_runtime.storage,
            (workspace,),
        ),
    )
    return workspace, wheels[0]


@pytest.fixture
def mod_workspace(
    installed_dependency_path: Path,
    mod_workspace_artifact: tuple[Path, Path],
    session_runtime: p.Tests.SessionRuntime,
) -> Path:
    """Provide case-local sources and a genuinely installed fixture distribution.

    The rule plan is elected against the target repository's own physical
    runtime, so the workspace receives that environment through the fixture
    provisioning owner, like ``declaration_workspace``.

    Returns:
        The source workspace beside the installed package root.

    """
    template, wheel = mod_workspace_artifact
    workspace = installed_dependency_path.parent / template.name
    u.Tests.reflink_copy_tree(template, workspace)
    tm.ok(
        u.Cli.run((
            u.Tests.managed_uv(),
            "pip",
            "install",
            "--no-config",
            "--link-mode",
            config.Infra.codegen.toolchain.uv_link_mode,
            "--python",
            sys.executable,
            "--no-deps",
            "--target",
            str(installed_dependency_path),
            str(wheel),
        ), m.Cli.RunRequest(cwd=workspace)).map(lambda _: True),
    )
    u.Tests.initialize_git_repo(workspace)
    tm.ok(
        u.Tests.provision_scan_workspace(
            workspace,
            session_runtime=session_runtime,
        )
    )
    tm.ok(
        u.Cli.run((
            u.Tests.managed_uv(),
            "pip",
            "install",
            "--offline",
            "--no-deps",
            "--link-mode",
            config.Infra.codegen.toolchain.uv_link_mode,
            "--python",
            str(u.Infra.runtime_environment_dir(workspace)),
            f"{c.Infra.PYREFLY}=={version(c.Infra.PYREFLY)}",
        ), m.Cli.RunRequest(cwd=workspace)).map(lambda _: True)
    )
    return workspace


@pytest.fixture
def real_workspace(tmp_path: Path) -> Path:
    """Create a real multi-project workspace.

    Returns:
        The resulting ``Path``.

    """
    repository_root = tmp_path / "workspace"
    repository_root.mkdir()
    (repository_root / "Makefile").write_text(
        ".PHONY: help\nhelp:\n\t@echo 'Workspace'\n",
    )
    (repository_root / c.PYPROJECT_FILENAME).write_text(
        '[project]\nname = "workspace"\nversion = "0.1.0"\n',
    )
    for i in range(1, 4):
        project_dir = repository_root / f"project_{i}"
        project_dir.mkdir()
        (project_dir / c.PYPROJECT_FILENAME).write_text(
            f'[project]\nname = "project-{i}"\nversion = "0.1.0"\n',
        )
        src_dir = project_dir / "src" / f"project_{i}"
        src_dir.mkdir(parents=True)
        (src_dir / "__init__.py").write_text(f'"""Project {i}."""\n')
    return repository_root


@pytest.fixture
def modernizer_workspace(tmp_path: Path) -> Path:
    """Provide ``modernizer_workspace``.

    Returns:
        The resulting ``Path``.

    """
    workspace = tmp_path / "workspace"
    workspace.mkdir(parents=True, exist_ok=True)
    # The governed tree above the workspace carries the committed Mise
    # declaration and lock that activate its locked tools.
    u.Tests.copy_tracked_mise_seeds(tmp_path)
    (workspace / c.PYPROJECT_FILENAME).write_text(
        _modernizer_workspace_pyproject(),
        encoding="utf-8",
    )
    u.Tests.write_beads_project(
        workspace,
        workspace="workspace",
        database="workspace",
        issue_prefix="workspace",
    )
    _write_modernizer_codegen_config(workspace)
    u.Tests.initialize_git_repo(workspace)
    return workspace


@pytest.fixture
def modernizer_workspace_with_projects(modernizer_workspace: Path) -> Path:
    """Provide ``modernizer_workspace_with_projects``.

    Returns:
        The resulting ``Path``.

    """
    (modernizer_workspace / c.PYPROJECT_FILENAME).write_text(
        _modernizer_workspace_pyproject("selected", "ignored"),
        encoding="utf-8",
    )
    selected = u.Tests.mk_project(
        modernizer_workspace,
        "selected",
        pyproject=_modernizer_pyproject("selected"),
    )
    ignored = u.Tests.mk_project(
        modernizer_workspace,
        "ignored",
        pyproject=_modernizer_pyproject("ignored"),
    )
    for project in (selected, ignored):
        u.Tests.write_beads_project(
            project,
            workspace="workspace",
            database=project.name,
            issue_prefix=project.name,
        )
    (modernizer_workspace / ".gitmodules").write_text(
        '[submodule "selected"]\n\tpath = selected\n'
        "\turl = https://github.com/flext-sh/selected.git\n"
        '[submodule "ignored"]\n\tpath = ignored\n'
        "\turl = https://github.com/flext-sh/ignored.git\n",
        encoding="utf-8",
    )
    # FLEXT: public modernizer commands fail loud outside a real Git workspace.
    u.Tests.initialize_git_repo(modernizer_workspace)
    return modernizer_workspace


@pytest.fixture
def real_docs_project(tmp_path: Path) -> Path:
    """Create a real project with documentation.

    Returns:
        The resulting ``Path``.

    """
    project_root = tmp_path / "docs_project"
    project_root.mkdir()
    docs_dir = project_root / "docs"
    docs_dir.mkdir()
    (docs_dir / "README.md").write_text("# Documentation\n")
    (docs_dir / "index.md").write_text("# Index\n")
    (project_root / "README.md").write_text("# Project\n")
    (project_root / c.PYPROJECT_FILENAME).write_text(
        '[project]\nname = "docs-project"\nversion = "0.1.0"\n',
    )
    return project_root


@pytest.fixture
def semantic_rope_workspace(tmp_path: Path) -> tuple[t.Infra.RopeProject, Path]:
    """Create a real rope workspace with semantic-analysis fixtures.

    Returns:
        The resulting ``tuple[t.Infra.RopeProject, Path]``.

    """
    repository_root = tmp_path / "rope_workspace"
    package_root = repository_root / "src" / "rope_demo"
    package_root.mkdir(parents=True, exist_ok=True)
    (package_root / "__init__.py").write_text("", encoding="utf-8")
    (package_root / "models.py").write_text(
        "from pathlib import Path\n\n"
        "class Animal:\n"
        "    pass\n\n"
        "class Dog(Animal):\n"
        "    home = Path('kennel')\n\n"
        "    @staticmethod\n"
        "    def fetch() -> str:\n"
        "        return 'ball'\n\n"
        "    @classmethod\n"
        "    def breed(cls) -> str:\n"
        "        return cls.__name__\n\n"
        "    def _wag(self) -> str:\n"
        "        return 'wag'\n",
        encoding="utf-8",
    )
    (package_root / "services.py").write_text(
        "from rope_demo.models import Dog\n\n"
        "class Kennel:\n"
        "    def adopt(self) -> Dog:\n"
        "        return Dog()\n",
        encoding="utf-8",
    )

    rope_project = u.Infra.init_rope_project(repository_root)
    return rope_project, repository_root


@pytest.fixture
def models_resource(
    semantic_rope_workspace: tuple[t.Infra.RopeProject, Path],
) -> t.Infra.RopeFile:
    """Return the Rope resource for the semantic models fixture module.

    Returns:
        The Rope resource for the semantic models fixture module.

    """
    rope_project, repository_root = semantic_rope_workspace
    resource = u.Infra.resolve_resource_from_path(
        rope_project,
        repository_root / "src" / "rope_demo" / "models.py",
    )
    return tm.not_none(resource)


@pytest.fixture
def services_resource(
    semantic_rope_workspace: tuple[t.Infra.RopeProject, Path],
) -> t.Infra.RopeFile:
    """Return the Rope resource for the semantic services fixture module.

    Returns:
        The Rope resource for the semantic services fixture module.

    """
    rope_project, repository_root = semantic_rope_workspace
    resource = u.Infra.resolve_resource_from_path(
        rope_project,
        repository_root / "src" / "rope_demo" / "services.py",
    )
    return tm.not_none(resource)
