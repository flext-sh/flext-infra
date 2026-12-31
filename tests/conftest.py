"""Test configuration for flext-infra.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import importlib
import os
import shutil
import sys
import tempfile
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

from flext_cli import FlextCliSettings

from tests import FlextInfraCliModProgress, FlextInfraTestRunner, c, config, m, p, tm, u

# The installed flext-tests pytest11 plugin owns the shared fixture set; these
# remaining project plugins own the infra-specific fixtures during migration.
# Pytest fixture registration belongs here; reusable construction uses u.Tests.
pytest_plugins = [
    "pytester",
    "tests.fixtures.workspace",
    "tests.fixtures.infra",
    "tests.fixtures.provisioning",
]

_TRACKED_CODEGEN_CONFIG_PATH = (
    Path(__file__).resolve().parent.parent
    / c.Infra.CODEGEN_CONFIG_DIR
    / c.Infra.CODEGEN_CONFIG_FILENAME
)
_TRACKED_CODEGEN_CONFIG_BYTES = FlextInfraTestRunner.nodes.StashKey[bytes]()
_MISE_STATE = FlextInfraTestRunner.nodes.StashKey[Path]()
_SCRATCH_PUBLICATION_VARIABLE = (
    f"{FlextCliSettings.model_config.get('env_prefix')}CLI_PUBLISH_DURABLE"
)


@FlextInfraTestRunner.nodes.fixture(scope="session")
def suite_cache_home(
    tmp_path_factory: FlextInfraTestRunner.nodes.TempPathFactory,
) -> Iterator[Path]:
    """Scope the gates' persistent caches to pytest-owned session storage.

    Gates resolve their native persistent caches below ``XDG_CACHE_HOME``; a
    unit test writes only inside session-owned storage, so each worker's cache
    home is a directory of pytest's own basetemp, kept under pytest's native
    retention. The native UV source cache selected
    before that isolation is preserved, so hermetic Git fixtures can read the
    provisioned objects.

    Yields:
        The session's cache home.

    """
    uv_cache = (
        u.Cli
        .run([c.Infra.UV, "cache", "dir"], m.Cli.RunRequest())
        .map(lambda output: output.stdout.strip())
        .unwrap()
        .strip()
    )
    cache_home = tmp_path_factory.mktemp("xdg-cache")
    with u.Tests.env_vars_context({
        "UV_CACHE_DIR": uv_cache,
        c.Infra.CacheHomeEnvironment.DATA_HOME.value: str(cache_home),
    }):
        yield cache_home


@FlextInfraTestRunner.nodes.fixture(scope="session")
def suite_lazy_exports_resolved() -> None:
    """Resolve the facades' lazy members once per worker, before any test call.

    Lazy members load their modules on first access, and an item deadline
    measures the test call only (``item-deadline-call-only``); session setup
    belongs to the suite deadline. Without this, the first test of each worker
    pays the cold import chain of the facade namespaces it touches. Only the
    five facade families and the namespaces nested in them are resolved, as
    the canonical resolver derives them from the classes; deferred models stay
    deferred, and the completeness gate owns forcing their builds.
    """
    for package in (sys.modules["flext_infra"], sys.modules[__package__ or ""]):
        for letter in ("c", "t", "p", "m", "u"):
            getattr(package, letter)


@FlextInfraTestRunner.nodes.fixture
def isolated_gate_admission(
    tmp_path: Path, monkeypatch: FlextInfraTestRunner.nodes.MonkeyPatch
) -> None:
    """Point the per-host admission queue at the test's own state root.

    Heavy routes queue through ``$XDG_STATE_HOME/flext/gate-admission``. A test
    that runs a real heavy route requests this fixture so it never waits on
    other sessions' holders of the host queue, nor on the host's CPU or disk
    pressure: the fixture publishes a current normal snapshot, which admits one
    run while the test's own queue is idle.
    """
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "gate-state"))
    snapshot = tmp_path / "host-pressure.json"
    snapshot.write_text(
        m.Infra.HostPressureSnapshot(
            level=c.Infra.HostPressureLevel.NORMAL,
            observed_at=datetime.now(UTC),
            valid_seconds=3600,
        ).model_dump_json(),
        encoding=c.DEFAULT_ENCODING,
    )
    monkeypatch.setenv(c.Infra.GATE_ADMISSION_PRESSURE_FILE_ENV, str(snapshot))


@FlextInfraTestRunner.nodes.fixture
def codegen_admission_cohort(
    infra_git_repo: Path,
) -> tuple[tuple[p.Infra.CodegenFilePlan, ...], p.Cli.AtomicFileState]:
    """Provide real effects with an unchanged shared-observation carrier.

    Returns:
        The complete cohort and original shared input observation.

    """
    root = infra_git_repo
    u.Tests.standalone_workspace(root, config.Infra.name)
    shared = root / "observed.txt"
    shared.write_text("observed\n", encoding=c.DEFAULT_ENCODING)
    captured = tm.ok(u.Cli.atomic_read_binary_file_state(shared, required=True))
    files: list[p.Infra.CodegenFilePlan] = []
    for name, desired in (("unchanged.txt", b"before\n"), ("changed.txt", b"after\n")):
        path = root / name
        path.write_bytes(b"before\n")
        before = tm.ok(u.Cli.atomic_read_binary_file_state(path, required=True))
        files.append(
            m.Infra.CodegenFilePlan(
                project=root,
                path=path,
                before=before,
                desired_content=desired,
                desired_mode=before.mode,
                inputs=(captured,) if not files else (),
            )
        )
    return tuple(files), captured


@FlextInfraTestRunner.nodes.fixture
def real_git_repo(tmp_path: Path) -> Path:
    """Create a real repository through the shared Git construction owner.

    Returns:
        The initialized repository with its initial commit.

    """
    repo_root = tmp_path / "git_repo"
    repo_root.mkdir()
    (repo_root / "README.md").write_text(
        "# Test Repository\n", encoding=c.DEFAULT_ENCODING
    )
    u.Tests.initialize_git_repo(repo_root)
    return repo_root


def pytest_sessionstart(session: FlextInfraTestRunner.nodes.Session) -> None:
    """Snapshot the tracked codegen config and declare SCRATCH publication.

    The session snapshot of the tracked codegen config lets
    ``pytest_sessionfinish`` prove no test writes the real file
    (flext-eles2). Unit trees are throwaway: file-change publication is
    declared SCRATCH through the typed CLI setting's environment source,
    which every per-test settings reset reloads.

    Raises:
        RuntimeError: If the environment does not select SCRATCH publication.

    """
    os.environ[_SCRATCH_PUBLICATION_VARIABLE] = c.ParserBooleanToken.FALSE
    # Tests trust throwaway checkouts; in the user's Mise store those entries
    # outlived their directories by the tens of thousands (flext-0eo4p). Every
    # trust write stays in session-owned state; the repository's own config and
    # the ancestor configs up to the first enclosing ``pyproject.toml`` (the
    # native election scope; never HOME, its ancestors or ``/``) are trusted by
    # setting, never by a trust write.
    mise_state = Path(tempfile.mkdtemp(prefix="flext-infra-mise-state-"))
    session.stash[_MISE_STATE] = mise_state
    os.environ["MISE_STATE_DIR"] = str(mise_state)
    repository = Path(__file__).resolve().parent.parent
    os.environ["MISE_TRUSTED_CONFIG_PATHS"] = os.pathsep.join(
        filter(
            None,
            (
                os.environ.get("MISE_TRUSTED_CONFIG_PATHS"),
                *u.Tests.mise_trusted_configs(repository, Path.home()),
            ),
        )
    )
    FlextCliSettings.reset_for_testing()
    if FlextCliSettings.fetch_global().cli_publish_durable:
        msg = f"{_SCRATCH_PUBLICATION_VARIABLE} did not select SCRATCH"
        raise RuntimeError(msg)
    session.stash[_TRACKED_CODEGEN_CONFIG_BYTES] = (
        _TRACKED_CODEGEN_CONFIG_PATH.read_bytes()
    )


def pytest_sessionfinish(session: FlextInfraTestRunner.nodes.Session) -> None:
    """Fail loud on a tracked config write."""
    shutil.rmtree(session.stash[_MISE_STATE])
    if (
        _TRACKED_CODEGEN_CONFIG_PATH.read_bytes()
        != session.stash[_TRACKED_CODEGEN_CONFIG_BYTES]
    ):
        FlextInfraTestRunner.nodes.exit(
            "test suite modified the tracked repository file "
            f"{_TRACKED_CODEGEN_CONFIG_PATH}; dependency-floor and codegen "
            "writers must target an isolated workspace, never the real "
            "checkout (flext-eles2)",
            returncode=FlextInfraTestRunner.nodes.ExitCode.TESTS_FAILED,
        )


def pytest_collection_modifyitems(items: list[FlextInfraTestRunner.nodes.Item]) -> None:
    """Resolve native-engine and provisioning applicability before fixtures execute.

    Raises:
        ValueError: If requires_engine arguments must be canonical engine names.

    """
    # A usefixtures marker added here is too late for the computed fixture
    # closure; pytest resolves the closure list itself at setup.
    suite_fixtures = (
        "suite_cache_home",
        "suite_git_config_isolated",
        "suite_lazy_exports_resolved",
        "runner_ci_context_cleared",
    )
    for item in items:
        if isinstance(item, FlextInfraTestRunner.nodes.Function):
            item.fixturenames[:0] = [
                name for name in suite_fixtures if name not in item.fixturenames
            ]
    make = config.Infra.codegen.make
    policy = make.ci
    if u.Infra.env_value(policy.variable).strip() != policy.value:
        return
    excluded_fixtures = frozenset(
        config.Infra.tooling.tools.pytest.ci_excluded_fixtures,
    )
    excluded_engines = frozenset(make.check_gates_default) - frozenset(
        make.check_gates_ci,
    )
    selected: list[FlextInfraTestRunner.nodes.Item] = []
    deselected: list[FlextInfraTestRunner.nodes.Item] = []
    for item in items:
        engines = tuple(
            engine
            for marker in item.iter_markers("requires_engine")
            for engine in marker.args
        )
        if any(not isinstance(engine, str) for engine in engines):
            msg = "requires_engine arguments must be canonical engine names"
            raise ValueError(msg)
        fixtures = (
            tuple(item.fixturenames)
            if isinstance(item, FlextInfraTestRunner.nodes.Function)
            else ()
        )
        target = (
            deselected
            if excluded_engines.intersection(engines)
            or excluded_fixtures.intersection(fixtures)
            else selected
        )
        target.append(item)
    if deselected:
        deselected[0].config.hook.pytest_deselected(items=deselected)
    items[:] = selected


@FlextInfraTestRunner.nodes.fixture
def mod_progress() -> p.Infra.ModProgress:
    """Provide the real CLI progress adapter to public mod consumers.

    Returns:
        The progress port used by the normal CLI route.

    """
    return FlextInfraCliModProgress()


@FlextInfraTestRunner.nodes.fixture
def installed_dependency_path(tmp_path: Path) -> Iterator[Path]:
    """Expose real non-src package files through the selected import environment.

    Yields:
        Each ``Path``.

    """
    location = tmp_path / "installed"
    location.mkdir()
    sys.path.insert(0, str(location))
    importlib.invalidate_caches()
    try:
        yield location
    finally:
        sys.path.remove(str(location))
        importlib.invalidate_caches()


@FlextInfraTestRunner.nodes.fixture
def infra_subprocess() -> p.Cli.CommandRunner:
    """Provide the public CLI utility facade for subprocess tests.

    Returns:
        The public command runner implemented by ``u.Cli``.

    """
    return u.Cli()


@FlextInfraTestRunner.nodes.fixture
def infra_toml() -> p.Cli.CommandRunner:
    """Provide the public CLI utility facade for TOML tests.

    Returns:
        The public command runner implemented by ``u.Cli``.

    """
    return u.Cli()


@FlextInfraTestRunner.nodes.fixture
def infra_git() -> u.Infra:
    """Provide the public infrastructure utility facade for Git tests.

    Returns:
        The resulting ``u.Infra``.

    """
    return u.Infra()


@FlextInfraTestRunner.nodes.fixture
def infra_io() -> u.Infra:
    """Provide the public infrastructure utility facade for I/O tests.

    Returns:
        The resulting ``u.Infra``.

    """
    return u.Infra()


@FlextInfraTestRunner.nodes.fixture
def infra_path() -> u.Infra:
    """Provide the public infrastructure utility facade for path tests.

    Returns:
        The resulting ``u.Infra``.

    """
    return u.Infra()


@FlextInfraTestRunner.nodes.fixture
def infra_patterns() -> u.Infra:
    """Provide the public infrastructure utility facade for pattern tests.

    Returns:
        The resulting ``u.Infra``.

    """
    return u.Infra()


@FlextInfraTestRunner.nodes.fixture
def infra_selection() -> u.Infra:
    """Provide the public infrastructure utility facade for selection tests.

    Returns:
        The resulting ``u.Infra``.

    """
    return u.Infra()


@FlextInfraTestRunner.nodes.fixture
def infra_safe_command_output(
    infra_subprocess: p.Cli.CommandRunner,
    infra_test_workspace: Path,
) -> str:
    """Capture successful public command output inside the test workspace.

    Returns:
        The resulting ``str``.

    """
    echo_result = infra_subprocess.run(
        ["echo", "infra-ok"],
        m.Cli.RunRequest(cwd=infra_test_workspace),
    )
    tm.ok(echo_result)
    pwd_result = infra_subprocess.run(
        ["pwd"],
        m.Cli.RunRequest(cwd=infra_test_workspace),
    )
    tm.ok(pwd_result)
    return f"{echo_result.value.stdout.strip()}|{pwd_result.value.stdout.strip()}"


def pytest_configure(config: FlextInfraTestRunner.nodes.Config) -> None:
    """Pay process-wide cold imports once, before any item's 2 s budget.

    The operator's per-item limit (2026-11-15) covers setup and call, so the
    shared lazy import of the public facades would otherwise be charged to
    whichever test happens to touch each chain first, in every xdist worker.
    Touching the declared namespaces here loads their parts through the same
    lazy runtime the tests use; each part still loads only on first access and
    the warm-up discovers nothing beyond the public facade members.
    """
    del config
    for facade, names in (
        (c, ("Infra",)),
        (m, ("Infra",)),
        (p, ("Infra",)),
        (u, ("Cli", "Infra", "Tests")),
    ):
        for name in names:
            _ = getattr(facade, name)
