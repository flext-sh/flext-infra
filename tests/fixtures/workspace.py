"""Workspace and Rope fixtures for FLEXT infra tests.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from flext_infra import FlextInfraTestRunner

import shutil
import sys
import sysconfig
from collections.abc import Iterator, Mapping
from functools import partial
from pathlib import Path

from flext_infra import config, infra
from flext_infra.services import FlextInfraModHandlers
from tests import c, m, p, t, tm, u


@FlextInfraTestRunner.nodes.fixture
def attached_workspace_member(tmp_path: Path) -> tuple[Path, Path]:
    """Prepare a real governed parent and its attached member before the test call.

    Returns:
        The parent root and member with their declared repository identities.

    """
    root = tmp_path / "parent"
    member = u.Tests.WorktreeFixture.copied_member(
        root,
        "fixture-parent",
        workspace="fixture-workspace",
        database="fixture-database",
        issue_prefix="fixture-prefix",
    )
    u.Tests.WorktreeFixture.attach_submodule(
        root,
        member,
        distribution="fixture-member",
        relative_path=member.relative_to(root).as_posix(),
    )
    u.Tests.WorktreeFixture.write_beads_project(
        member,
        workspace="fixture-workspace",
        database="fixture-database",
        issue_prefix="fixture-prefix",
    )
    return root, member


@FlextInfraTestRunner.nodes.fixture
def rope_sibling_scopes(
    tmp_path: Path,
) -> tuple[tuple[Path, Path], tuple[Path, Path]]:
    """Declare sibling consumers sharing one structural Rope root.

    Returns:
        The governed root and source package for each independent consumer.

    """
    return (
        u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="rope-producer",
            package_name="rope_producer",
        ),
        u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="rope-consumer",
            package_name="rope_consumer",
        ),
    )


@FlextInfraTestRunner.nodes.fixture(scope="module")
def rope_contract_consumer(
    tmp_path_factory: FlextInfraTestRunner.nodes.TempPathFactory,
    session_runtime: p.Tests.SessionRuntime,
    request: FlextInfraTestRunner.nodes.FixtureRequest,
) -> Iterator[tuple[p.Infra.RopeWorkspaceDsl, Path]]:
    """Compose the inherited workspace factory with a real public Rope session.

    Yields:
        The live workspace and its isolated consumer source path.

    """
    tmp_path = tmp_path_factory.mktemp("rope-contract")
    target_param = getattr(request, "param", None)
    if target_param is None:
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        path = package / "consumer.py"
    else:
        target = m.Infra.RopeContractScopeTarget.model_validate(target_param)
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name=target.distribution,
            package_name=target.module.partition(".")[0],
        )
        path = root / "src" / Path(*target.module.split(".")).with_suffix(".py")
        path.parent.mkdir(parents=True, exist_ok=True)
    tm.ok(
        u.Tests.create_python_environment(
            root,
            dependency_projects=u.Tests.python_dependency_projects(
                root, session_runtime=session_runtime
            ),
            session_runtime=session_runtime,
        )
    )
    with infra.rope_workspace(root) as workspace:
        # The fixture runtime carries no checker: the envelope gate runs on the
        # generator's own runtime, injected through the workspace's checker port.
        workspace.model_envelope_checker = partial(
            FlextInfraModHandlers.model_envelope_diagnostics,
            workspace.repository_root,
            runtime_root=Path(sys.prefix).parent,
        )
        yield workspace, path


@FlextInfraTestRunner.nodes.fixture
def rope_workspace(tmp_path: Path) -> Iterator[p.Infra.RopeWorkspaceDsl]:
    """Provide one real Rope workspace through the public composition root.

    Yields:
        Each ``p.Infra.RopeWorkspaceDsl``.

    """
    with infra.rope_workspace(tmp_path) as workspace:
        yield workspace


@FlextInfraTestRunner.nodes.fixture
def constants_workspace(tmp_path: Path) -> tuple[Path, Path]:
    """Use the shared real project factory for constants phase consumers.

    Returns:
        The governed workspace root and its package directory.

    """
    return u.Tests.create_lazy_init_workspace(tmp_path)


@FlextInfraTestRunner.nodes.fixture
def constant_candidate(
    constants_workspace: tuple[Path, Path],
) -> t.Tests.SourceCandidate:
    """Publish a public constants plan only after its complete fixed-point check.

    Returns:
        A factory that checks and publishes the complete source candidate.

    """
    root, _package = constants_workspace

    def candidate(
        sources: Mapping[Path, str], expected_paths: tuple[Path, ...]
    ) -> Mapping[Path, str]:
        """Validate the phase through its public entry point.

        Returns:
            The published sources after a proven fixed point.

        """
        for path, source in sources.items():
            tm.ok(u.Cli.atomic_write_text_file(path, source))
        with infra.rope_workspace(root) as workspace:
            phase = c.Infra.SemanticCutoverPhase.CONSTANT_CONSUMERS
            edits = tm.ok(
                u.Infra.plan_semantic_cutover(
                    phase, rope_workspace=workspace, sources=sources
                )
            )
            tm.that(tuple(edit.file_path for edit in edits), eq=expected_paths)
            proposed = {
                **sources,
                **{edit.file_path: edit.updated_source for edit in edits},
            }
            tm.that(
                tm.ok(
                    u.Infra.plan_semantic_cutover(
                        phase, rope_workspace=workspace, sources=proposed
                    )
                ),
                empty=True,
            )
        for edit in edits:
            tm.ok(u.Cli.atomic_write_text_file(edit.file_path, edit.updated_source))
        return proposed

    return candidate


@FlextInfraTestRunner.nodes.fixture
def infra_test_workspace(tmp_path: Path) -> Path:
    """Create a minimal typed project workspace for public service tests.

    Returns:
        The resulting ``Path``.

    """
    workspace = tmp_path / "workspace"
    src_pkg = workspace / "src" / "infra_pkg"
    src_pkg.mkdir(parents=True, exist_ok=True)
    (workspace / c.PYPROJECT_FILENAME).write_text(
        "[project]\nname='infra-pkg'\nversion='0.0.0'\n",
        encoding="utf-8",
    )
    (workspace / "Makefile").write_text("help:\n\t@pwd\n", encoding="utf-8")
    (src_pkg / "__init__.py").write_text("", encoding="utf-8")
    return workspace


@FlextInfraTestRunner.nodes.fixture(params=[True])
def provisioning_gitlink_lane(
    tmp_path: Path, request: FlextInfraTestRunner.nodes.FixtureRequest
) -> tuple[Path, Path, str]:
    """Prepare the local source and committed gitlink before the test call.

    Returns:
        The lane, local source, and recorded member object ID.

    """
    lane = tmp_path / "lane"
    lane.mkdir()
    (lane / c.PYPROJECT_FILENAME).write_text(
        '[project]\nname = "fixture"\nversion = "0.1.0"\n',
        encoding="utf-8",
    )
    (lane / "Makefile").write_text(
        f"RUNTIME_VENV := $(CURDIR)/{c.Infra.ENVIRONMENT_DIRECTORY}\n"
        ".PHONY: setup\n"
        "setup:\n"
        "\t@mkdir -p $(RUNTIME_VENV)/bin\n"
        "\t@printf '#!/bin/sh\\n' > $(RUNTIME_VENV)/bin/python\n"
        "\t@chmod +x $(RUNTIME_VENV)/bin/python\n",
        encoding="utf-8",
    )
    (lane / ".ignore").write_text(
        f"{c.Infra.ENVIRONMENT_DIRECTORY}/\n",
        encoding="utf-8",
    )
    u.Tests.initialize_git_repo(lane)
    source = tmp_path / "member-source"
    source.mkdir()
    (source / "content.txt").write_text("member\n", encoding="utf-8")
    u.Tests.initialize_git_repo(source)
    u.Tests.git_run(
        lane,
        "-c",
        "protocol.file.allow=always",
        "submodule",
        "add",
        "-q",
        "-b",
        "main",
        str(source),
        "member",
    )
    u.Tests.git_run(
        lane,
        "config",
        "-f",
        c.Infra.GITMODULES,
        "submodule.member.flext-managed",
        str(request.param).lower(),
    )
    u.Tests.git_run(lane, "add", c.Infra.GITMODULES, "member")
    u.Tests.git_run(lane, "commit", "-q", "-m", "declare member")
    recorded = u.Tests.git_capture(lane, "rev-parse", "HEAD:member").strip()
    return lane, source, recorded


@FlextInfraTestRunner.nodes.fixture
def advanced_provisioning_gitlink_lane(
    provisioning_gitlink_lane: tuple[Path, Path, str],
) -> tuple[Path, str]:
    """Advance the checkout beyond its recorded gitlink before the test call.

    Returns:
        The lane and the advanced member object ID.

    """
    lane, source, _recorded = provisioning_gitlink_lane
    (source / "advanced.txt").write_text("advanced\n", encoding="utf-8")
    u.Tests.git_run(source, "add", "advanced.txt")
    u.Tests.git_run(source, "commit", "-q", "-m", "advance")
    u.Tests.git_run(lane / "member", "fetch", "-q", "origin")
    u.Tests.git_run(lane / "member", "checkout", "-q", "origin/main")
    advanced = u.Tests.git_capture(lane / "member", "rev-parse", "HEAD").strip()
    return lane, advanced


@FlextInfraTestRunner.nodes.fixture
def git_lane_repository(tmp_path: Path) -> tuple[Path, Path, str]:
    """Publish a real member whose superproject declares its integration line.

    The member keeps its own ``.git`` directory inside the superproject, so
    its index, refs and reflogs stay observable as member bytes.

    Returns:
        Member checkout, local bare remote, and the declared integration branch.

    """
    superproject = u.Tests.git_repository(tmp_path, "superproject")
    repository = u.Tests.git_repository(superproject, "member")
    branch = u.Tests.integration_branch(repository)
    remote = u.Tests.configure_local_origin(repository, tmp_path / "remote")
    u.Tests.git_run(
        superproject,
        "-c",
        "protocol.file.allow=always",
        "submodule",
        "add",
        "-b",
        branch,
        str(remote),
        repository.name,
    )
    u.Tests.git_run(superproject, "commit", "-m", "test: declare member line")
    return repository, remote, branch


@FlextInfraTestRunner.nodes.fixture
def git_submodule_lane(tmp_path: Path) -> tuple[Path, Path]:
    """Construct a real submodule and linked lane before the timed test call.

    Returns:
        The primary repository and initialized linked lane.

    """
    repository = u.Tests.git_repository(tmp_path)
    source = u.Tests.git_repository(tmp_path, "member-source")
    u.Tests.git_add_submodule(repository, source, "member")
    lane = u.Tests.git_linked_lane(tmp_path, repository, "fixture-lane")
    u.Tests.git_update_submodules(lane)
    return repository, lane


@FlextInfraTestRunner.nodes.fixture
def git_nested_submodule_lane(tmp_path: Path, ignored: bool) -> tuple[Path, Path]:
    """Construct the nested lane with its declared ignored-file policy.

    Returns:
        The primary repository and initialized nested-submodule lane.

    """
    repository = u.Tests.git_repository(tmp_path)
    nested_source = u.Tests.git_repository(tmp_path, "nested-source")
    member_source = u.Tests.git_repository(tmp_path, "member-source")
    if ignored:
        (nested_source / ".gitignore").write_text("dirty.txt\n", encoding="utf-8")
        u.Tests.git_run(nested_source, "add", ".gitignore")
        u.Tests.git_run(nested_source, "commit", "-m", "Ignore fixture notes")
    u.Tests.git_add_submodule(member_source, nested_source, "nested")
    u.Tests.git_add_submodule(repository, member_source, "member")
    lane = u.Tests.git_linked_lane(tmp_path, repository, "dirty-lane")
    u.Tests.git_update_submodules(lane)
    return repository, lane


@FlextInfraTestRunner.nodes.fixture
def infra_git_repo(
    infra_test_workspace: Path, session_runtime: p.Tests.SessionRuntime
) -> Path:
    """Provide a provider-governed clone whose upstream is a local bare repo.

    Conformance reads this repository twice and both reads must agree. Detection
    only accepts a remote whose host and organization match the provider, while
    integration-branch discovery reads the already materialized tracking ref.
    Declaring the real upstream URL satisfies detection but grades the fixture
    against the live repository; declaring a local path fails detection outright.
    The fixture therefore declares the provider URL and rewrites it to a local
    bare origin through Git's own ``url.<base>.insteadOf`` mechanism. Fixture
    setup materializes the tracking ref once; conformance itself stays offline.

    Returns:
        The resulting ``Path``.

    """
    repo = infra_test_workspace / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    # The governed tree above the clone carries the committed Mise
    # declaration and lock that activate its locked tools.
    u.Tests.copy_tracked_mise_seeds(infra_test_workspace.parent)
    # A real clone carries both its tool declaration and its committed lock.
    u.Tests.copy_tracked_mise_seeds(repo)
    baseline_file = repo / ".infra-baseline"
    baseline_file.write_text("baseline\n", encoding="utf-8")
    u.Tests.write_project_beads_config(repo, config.Infra.name)
    upstream = u.Tests.repository_ref(config.Infra.name).url
    origin = infra_test_workspace / "origin.git"
    origin.mkdir(parents=True, exist_ok=True)
    u.Tests.git_bootstrap(origin, ("init", "--bare"))
    u.Tests.initialize_git_repo(repo, origin_url=upstream)
    u.Tests.git_bootstrap(
        repo,
        ("config", "--local", f"url.{origin}.insteadOf", upstream),
    )
    u.Tests.git_bootstrap(
        repo,
        (
            "push",
            "-q",
            c.Infra.GIT_ORIGIN,
            f"HEAD:refs/heads/{u.Tests.provider_branch()}",
        ),
    )
    u.Tests.git_bootstrap(
        repo,
        (
            "fetch",
            "-q",
            c.Infra.GIT_ORIGIN,
            (
                f"+refs/heads/{u.Tests.provider_branch()}:refs/remotes/origin/"
                f"{u.Tests.provider_branch()}"
            ),
        ),
    )
    tm.ok(
        u.Tests.create_python_environment(
            repo,
            dependency_projects=u.Tests.python_dependency_projects(
                tm.not_none(u.Infra.project_root(Path(__file__))),
                session_runtime=session_runtime,
            ),
            session_runtime=session_runtime,
        )
    )
    return repo


@FlextInfraTestRunner.nodes.fixture
def rope_project(tmp_path: Path) -> Iterator[p.Infra.RopeProject]:
    """Shared minimal rope project for refactor unit tests.

    Yields:
        Each ``p.Infra.RopeProject``.

    """
    project = u.Infra.init_rope_project(tmp_path)
    yield project
    project.close()


@FlextInfraTestRunner.nodes.fixture(scope="module")
def core_project(
    tmp_path_factory: FlextInfraTestRunner.nodes.TempPathFactory,
    request: FlextInfraTestRunner.nodes.FixtureRequest,
) -> Path:
    """Copy one declared package (``flext_core`` unless parametrized) into a project.

    The package comes from the sibling member sources in a workspace checkout or
    from this repository's own runtime in a standalone checkout; either way the
    census reads an isolated project holding only that package.

    Returns:
        The committed project root.

    """
    workspace = Path(__file__).resolve().parents[3]
    search_paths = (
        *(
            str(path / c.Infra.DEFAULT_SRC_DIR)
            for path in sorted(workspace.iterdir())
            if (path / c.Infra.DEFAULT_SRC_DIR).is_dir()
        ),
        sysconfig.get_paths()["purelib"],
    )
    package_dir = tm.not_none(
        u.Infra.declared_package_dir(
            getattr(request, "param", "flext_core"), search_paths=search_paths
        )
    )
    root = tmp_path_factory.mktemp("facade-census")
    shutil.copytree(
        package_dir,
        root / c.Infra.DEFAULT_SRC_DIR / package_dir.name,
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    u.Tests.initialize_git_repo(root)
    return root
