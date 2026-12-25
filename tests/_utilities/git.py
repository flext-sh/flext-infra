"""Repository-construction Git fixture test utilities for flext-infra.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import atexit
import shlex
import shutil
import tempfile
import venv
from collections.abc import Mapping, Sequence
from functools import cache, partial
from pathlib import Path
from typing import ClassVar

from flext_infra import u
from tests import c, config, m, t, tm
from tests._utilities import TestsFlextInfraUtilitiesProjectFixture


class TestsFlextInfraUtilitiesGit:
    """Real Git repository construction and inspection fixture helpers."""

    # A fixture repository pays no durability or housekeeping.
    _FIXTURE_CONFIG: ClassVar[Mapping[str, str]] = {
        "core.fsync": "none",
        "gc.auto": "0",
        "maintenance.auto": "false",
        "user.email": "tests@flext.local",
        "user.name": "Flext Tests",
    }

    @staticmethod
    def integration_branch(repo_root: Path) -> str:
        """Resolve the integration branch the fixture publishes, as production does.

        Returns:
            The resulting ``str``.

        """
        return tm.ok(
            u.Infra.repository_baseline_branch(
                repo_root,
                declared_branch=config.Infra.codegen.branch_policy.integration_branch,
            ),
        )

    @staticmethod
    def checkout_integration(repo_root: Path) -> str:
        """Move the fixture onto its integration branch and return its name.

        Returns:
            The resulting ``str``.

        """
        branch = TestsFlextInfraUtilitiesGit.integration_branch(repo_root)
        already_on_branch = (
            TestsFlextInfraUtilitiesGit.git_capture(
                repo_root,
                "branch",
                "--show-current",
            ).strip()
            == branch
        )
        if already_on_branch:
            return branch
        # Why: the fixture may carry the branch locally already (the release
        # workspace renames the checkout to the provider baseline); an absent
        # branch is a legitimate answer of the ref owner, never a failed probe.
        local_exists = TestsFlextInfraUtilitiesGit.git_ref_exists(
            repo_root,
            f"refs/heads/{branch}",
        )
        arguments = (
            ("switch", branch) if local_exists else ("switch", "--create", branch)
        )
        tm.ok(u.Cli.run([c.Infra.GIT, *arguments], m.Cli.RunRequest(cwd=repo_root)))
        return branch

    @staticmethod
    def merge_pull_request(repo_root: Path, subject: str) -> None:
        """Land one pull request as GitHub does: a merge titled ``subject``."""
        branch = f"pr/{abs(hash(subject))}"
        current = tm.ok(
            u.Infra.git_current_branch(m.Infra.GitRepoRequest(repo_root=repo_root)),
        ).text
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "switch", "--create", branch],
                m.Cli.RunRequest(cwd=repo_root),
            ),
        )
        change = repo_root / "CHANGES.md"
        with change.open("a", encoding="utf-8") as handle:
            handle.write(f"{subject}\n")
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "add", "CHANGES.md"],
                m.Cli.RunRequest(cwd=repo_root),
            ),
        )
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "commit", "-m", f"work: {subject}"],
                m.Cli.RunRequest(cwd=repo_root),
            ),
        )
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "switch", current],
                m.Cli.RunRequest(cwd=repo_root),
            ),
        )
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "merge", "--no-ff", "-m", subject, branch],
                m.Cli.RunRequest(cwd=repo_root),
            ),
        )

    @staticmethod
    def commit_git_changes(repo_root: Path, message: str) -> None:
        """Commit the current real fixture changes with deterministic identity.

        A provisioned fixture checkout carries the generated commit hook. This
        helper only builds history in throwaway repositories, so it does not
        run that hook; a test about the hook calls ``u.Infra.git_commit``.
        """
        TestsFlextInfraUtilitiesGit.configure_git_identity(repo_root)
        TestsFlextInfraUtilitiesGit.git_bootstrap(repo_root, ("add", "-A"))
        tm.ok(
            u.Infra.git_commit(
                m.Infra.GitCommitRequest(
                    repo_root=repo_root, message=message, no_verify=True
                ),
            ),
        )

    @staticmethod
    def git_ref_exists(repo_root: Path, ref_name: str) -> bool:
        """Return whether a real Git fixture contains the exact ref.

        Returns:
            Whether a real Git fixture contains the exact ref.

        """
        report = tm.ok(
            u.Infra.git_ref_exists(
                m.Infra.GitRefRequest(repo_root=repo_root, reference=ref_name),
            ),
        )
        exists: bool = t.Infra.BOOL_ADAPTER.validate_python(report.value)
        return exists

    @staticmethod
    def configure_local_origin(repo_root: Path, remote_root: Path) -> Path:
        """Attach and seed a local bare origin for push behavior tests.

        ``initialize_git_repo`` already seeds a placeholder origin, so the
        remote is re-pointed rather than added: a second ``remote add``
        fails with "remote origin already exists".

        Returns:
            The resulting ``Path``.

        """
        bootstrap = TestsFlextInfraUtilitiesGit.git_bootstrap
        bare_remote = remote_root / "origin.git"
        bare_remote.mkdir(parents=True, exist_ok=True)
        bootstrap(bare_remote, ("init", "--bare"))
        bootstrap(
            repo_root,
            ("remote", "set-url", c.Infra.GIT_ORIGIN, str(bare_remote)),
        )
        # The checkout carries the provider-declared integration branch, so the
        # bare origin publishes that same line as its default target.
        branch = TestsFlextInfraUtilitiesGit.integration_branch(repo_root)
        bootstrap(
            repo_root,
            ("push", "-u", c.Infra.GIT_ORIGIN, f"HEAD:refs/heads/{branch}"),
        )
        bootstrap(
            bare_remote,
            ("symbolic-ref", c.Infra.GIT_HEAD, f"refs/heads/{branch}"),
        )
        return bare_remote

    @staticmethod
    def configure_git_identity(repository_root: Path) -> None:
        """Set deterministic repository-local identity for real Git fixtures."""
        bootstrap = TestsFlextInfraUtilitiesGit.git_bootstrap
        bootstrap(
            repository_root,
            ("config", "--local", "user.email", "tests@flext.local"),
        )
        bootstrap(repository_root, ("config", "--local", "user.name", "Flext Tests"))

    @staticmethod
    @cache
    def isolated_git_keys() -> Sequence[str]:
        """Return the repository-local Git variables a fixture must not inherit.

        Git exports GIT_DIR, GIT_WORK_TREE and GIT_INDEX_FILE while running
        hooks. A fixture that inherits them silently operates on the calling
        repository instead of its own tmp_path, so repository construction
        must never inherit them. The set is whatever the installed Git
        declares, never a hardcoded list. The installed Git is fixed for the
        session, so the declaration is read once instead of once per command.

        Returns:
            The repository-local Git variables a fixture must not inherit.

        """
        declared = u.Cli.run(
            [c.Infra.GIT, "rev-parse", "--local-env-vars"], m.Cli.RunRequest()
        ).map(lambda output: output.stdout.strip())
        tm.ok(declared)
        return tuple(declared.value.split())

    @staticmethod
    def git_bootstrap(
        repo_root: Path,
        command: Sequence[str],
        *,
        overrides: Mapping[str, str] | None = None,
    ) -> None:
        """Run one repository-construction command isolated from the caller.

        Only repository creation belongs here: once a worktree exists, every
        behavioral operation is expressed through the typed ``u.Infra.git_*``
        facade, which binds the repository explicitly.

        Isolation is expressed through the typed process options because
        ``env`` only adds or replaces keys; ``remove_env_keys`` removes them.
        ``overrides`` carries topology the fixture itself requires, such as
        permitting the file transport for a local bare origin.
        """
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, *command],
                m.Cli.RunRequest(
                    cwd=repo_root,
                    env=overrides,
                    remove_env_keys=TestsFlextInfraUtilitiesGit.isolated_git_keys(),
                ),
            ).map(lambda _: True),
        )

    @staticmethod
    def initialize_unborn_git_repo(
        repo_root: Path,
        *,
        origin_url: str,
        branch: str,
    ) -> None:
        """Prepare a fresh Git target without staging, commits or fabricated refs."""
        tm.that(
            (repo_root / c.Infra.GIT_DIR).exists()
            or (repo_root / c.Infra.GIT_DIR).is_symlink(),
            eq=False,
        )
        bootstrap = TestsFlextInfraUtilitiesGit.git_bootstrap
        bootstrap(repo_root, ("init", "-b", branch))
        TestsFlextInfraUtilitiesGit.configure_git_identity(repo_root)
        bootstrap(repo_root, ("remote", "add", c.Infra.GIT_ORIGIN, origin_url))
        identity = tm.ok(u.Infra.exact_worktree_root(repo_root))
        tm.that(identity.head_oid is None, eq=True)

    @staticmethod
    @cache
    def _git_skeleton() -> Path:
        """Build one initialized Git skeleton reused by every fixture repository.

        Returns:
            The resulting ``Path``.

        """
        root = Path(tempfile.mkdtemp(prefix="flext-git-skeleton-"))
        atexit.register(partial(shutil.rmtree, root, ignore_errors=True))
        bootstrap = TestsFlextInfraUtilitiesGit.git_bootstrap
        bootstrap(root, ("init", "-b", c.Infra.GIT_MAIN))
        with (root / c.Infra.GIT_DIR / "config").open("a", encoding="utf-8") as native:
            _ = native.write(TestsFlextInfraUtilitiesGit._fixture_config_text())
        return root

    @staticmethod
    @cache
    def _fixture_config_text() -> str:
        """Render the throwaway settings as one block of Git's own file.

        Returns:
            One section per setting, in the format Git writes.

        """
        return "".join(
            f"[{section}]\n\t{name} = {value}\n"
            for key, value in TestsFlextInfraUtilitiesGit._FIXTURE_CONFIG.items()
            for section, name in [key.split(".")]
        )

    @staticmethod
    def initialize_git_repo(repo_root: Path, origin_url: str | None = None) -> None:
        """Initialize and commit a deterministic Git fixture.

        The initial commit allows an empty tree so fixtures that seed
        hooks or config before any file still get a resolvable HEAD.
        A fake remote baseline ref is created so workspace discovery
        matches a real clone. The baseline branch is read from the same
        provider config production reads. ``origin_url`` defaults to the
        repository itself; fixtures that must be recognised as
        provider-governed pass their declared provider URL instead.

        ``initialize_git_repo`` is idempotent: a fixture that already
        initialized the same repository must not fail on a second call.
        The declared origin is rewritten in place when it already exists,
        so callers may pass a different provider URL without a duplicate
        remote error. This is the single owner of fixture Git identity;
        callers must not add ``origin`` themselves.
        """
        baseline_branch = TestsFlextInfraUtilitiesProjectFixture.provider_branch()
        bootstrap = TestsFlextInfraUtilitiesGit.git_bootstrap
        git_dir = repo_root / c.Infra.GIT_DIR
        if not git_dir.exists() and not git_dir.is_symlink():
            repo_root.mkdir(parents=True, exist_ok=True)
            shutil.copytree(
                TestsFlextInfraUtilitiesGit._git_skeleton() / c.Infra.GIT_DIR,
                git_dir,
                symlinks=True,
            )
        elif (
            not (native := git_dir / "config").is_file()
            or TestsFlextInfraUtilitiesGit._fixture_config_text()
            not in native.read_text(encoding="utf-8")
        ):
            # A checkout made elsewhere gets the same settings from Git itself;
            # its .git may be an empty directory, so init makes it a real repo.
            bootstrap(repo_root, ("init", "-b", c.Infra.GIT_MAIN))
            for key, value in TestsFlextInfraUtilitiesGit._FIXTURE_CONFIG.items():
                bootstrap(repo_root, ("config", key, value))
        declared_origin = origin_url or str(repo_root)
        existing_origin = TestsFlextInfraUtilitiesGit._read_origin_url(
            repo_root,
            c.Infra.GIT_ORIGIN,
        )
        if existing_origin and existing_origin != declared_origin:
            bootstrap(
                repo_root,
                ("remote", "set-url", c.Infra.GIT_ORIGIN, declared_origin),
            )
        elif not existing_origin:
            bootstrap(repo_root, ("remote", "add", c.Infra.GIT_ORIGIN, declared_origin))
        # Every call commits the current tree: content a fixture writes after an
        # earlier initialization is tracked, as the gates read tracked files only.
        bootstrap(repo_root, ("add", "-A"))
        bootstrap(repo_root, ("commit", "--allow-empty", "-m", "init"))
        bootstrap(
            repo_root,
            (
                "update-ref",
                f"refs/remotes/{c.Infra.GIT_ORIGIN}/{baseline_branch}",
                c.Infra.GIT_HEAD,
            ),
        )

    @staticmethod
    def git_repository(parent: Path, name: str = "repository") -> Path:
        """Create and initialize one Git fixture repository under ``parent``.

        Returns:
            The resulting ``Path``.

        """
        root = parent / name
        root.mkdir(parents=True)
        TestsFlextInfraUtilitiesGit.initialize_git_repo(root)
        return root

    @staticmethod
    def assert_hook_reaches_make(parent: Path, entry: str, verb: str) -> None:
        """Run one generated hook entry inside a repository with real Git and Make.

        Git exports its repository variables to hooks. The Make verb must receive
        the checkout that invoked the hook, which workspace setup exempts from its
        dirty-member refusal, and none of those variables.
        """
        repository = TestsFlextInfraUtilitiesGit.git_repository(parent, verb)
        (repository / c.Infra.MAKEFILE_FILENAME).write_text(
            f"{verb}:\n\t@printf '%s|%s' \"$$FLEXT_INVOKING_CHECKOUT\""
            ' "$${GIT_DIR-cleared}"\n',
            encoding="utf-8",
        )
        process = tm.ok(
            u.Cli.run(
                shlex.split(entry),
                m.Cli.RunRequest(
                    cwd=repository,
                    env={"GIT_DIR": str(repository / ".git")},
                    remove_env_keys=c.Tests.MAKE_ISOLATION_ENV_KEYS,
                ),
            ),
        )
        tm.that(process.stdout.strip(), eq=f"{repository.resolve()}|cleared")

    @staticmethod
    def git_linked_lane(parent: Path, repository: Path, branch: str) -> Path:
        """Create ``branch`` and check it out as a linked worktree under ``parent``.

        Returns:
            The resulting ``Path``.

        """
        lane = parent / branch
        _ = TestsFlextInfraUtilitiesGit.git_run(repository, "branch", branch)
        _ = TestsFlextInfraUtilitiesGit.git_run(
            repository,
            "worktree",
            "add",
            str(lane),
            branch,
        )
        return lane

    @staticmethod
    def provision_runtime_environment(runtime_root: Path) -> Path:
        """Create a declared runtime root's environment as real fixture state.

        A stdlib venv built from the base interpreter with nothing installed,
        at the path the production owner resolves for that declared root: an
        environment independent of the runner's. Like ``python -m venv`` and
        ``uv venv``, it carries its own Git ignore marker, so the fixture
        checkout's Git inventory never lists the environment's files.
        Returns its interpreter.

        Returns:
            The resulting ``Path``.

        """
        venv.EnvBuilder(with_pip=False, symlinks=True, scm_ignore_files={"git"}).create(
            u.Infra.runtime_environment_dir(runtime_root, runtime_root=runtime_root),
        )
        return u.Infra.runtime_python(runtime_root)

    @staticmethod
    def git_add_submodule(repository: Path, source: Path, name: str) -> None:
        """Add and commit ``source`` as a file-protocol submodule named ``name``."""
        _ = TestsFlextInfraUtilitiesGit.git_run(
            repository,
            "-c",
            "protocol.file.allow=always",
            "submodule",
            "add",
            str(source),
            name,
        )
        _ = TestsFlextInfraUtilitiesGit.git_run(repository, "commit", "-am", name)

    @staticmethod
    def git_update_submodules(lane: Path) -> None:
        """Initialize every declared submodule inside the lane checkout."""
        _ = TestsFlextInfraUtilitiesGit.git_run(
            lane,
            "-c",
            "protocol.file.allow=always",
            "submodule",
            c.MergeStrategy.UPDATE,
            "--init",
            "--recursive",
        )

    @staticmethod
    def _read_origin_url(repo_root: Path, remote: str) -> str:
        """Return the configured URL for ``remote`` or "" when it is absent.

        ``git remote get-url`` exits 2 when the remote does not exist, which
        the fail-closed ``git_capture`` turns into a hard failure. Reading the
        origin URL is a probe, not an assertion: a freshly initialized fixture
        has no remote yet, so the probe must tolerate the negative case and
        let the caller choose ``remote add`` instead of ``remote set-url``.

        Returns:
            The configured URL for ``remote`` or "" when it is absent.

        """
        result = tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "remote", "get-url", remote],
                m.Cli.RunRequest(
                    check=False,
                    cwd=repo_root,
                    remove_env_keys=TestsFlextInfraUtilitiesGit.isolated_git_keys(),
                ),
            ),
        )
        if not u.Cli.process_succeeded(result.outcome):
            return ""
        return result.stdout.strip()

    @staticmethod
    def git_run(repo_root: Path, *args: str) -> bool:
        """Run one Git command inside the fixture repository, failing closed.

        Returns:
            The resulting ``bool``.

        """
        return tm.ok(
            u.Cli.run(["git", *args], m.Cli.RunRequest(cwd=repo_root)).map(
                lambda _: True
            )
        )

    @staticmethod
    def git_capture(repo_root: Path, *args: str) -> str:
        """Capture one Git command's stdout inside the fixture repository.

        Returns:
            The resulting ``str``.

        """
        return tm.ok(
            u.Cli.run(["git", *args], m.Cli.RunRequest(cwd=repo_root)).map(
                lambda output: output.stdout.strip()
            )
        )


__all__: list[str] = ["TestsFlextInfraUtilitiesGit"]
