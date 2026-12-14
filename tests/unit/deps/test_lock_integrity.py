"""Committed generated TOML lock integrity verification tests.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, override

import flext_infra
from flext_infra import m, p
from flext_infra.deps import FlextInfraLockIntegrityVerifier
from flext_infra.workspace import FlextInfraWorkspaceDetector
from tests import c, t, tm, u

if TYPE_CHECKING:
    from collections.abc import Sequence


@flext_infra.FlextInfraTestRunner.nodes.mark.usefixtures("repository")
class TestsFlextInfraDepsLockIntegrity:
    """Validate committed generated lock verification through its public model."""

    @flext_infra.FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def repository(
        tmp_path: Path,
    ) -> None:
        """Every lock scenario starts from an initialized Git repository."""
        u.Tests.initialize_git_repo(tmp_path)

    @flext_infra.FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def governed_mise_workspace(tmp_path: Path) -> tuple[Path, Path]:
        """Publish the existing native seeds in a real root and attached member.

        Returns:
            The governed root and its independently committed member.

        """
        member = u.Tests.WorktreeFixture.governed_workspace_with_member(tmp_path)
        u.Tests.commit_git_changes(tmp_path, "fixture: publish governed Mise inputs")
        return tmp_path, member

    @flext_infra.FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def failed_mise_writer() -> tuple[
        p.Cli.CommandRunner,
        list[
            tuple[
                t.StrTuple,
                t.Cli.TextPath | None,
                int | None,
                p.Cli.ProcessOptions | None,
            ]
        ],
        p.Result[p.Cli.CommandOutput],
        Path,
    ]:
        """Retain a real native failure at the existing injected runner boundary.

        Returns:
            The rejecting writer, recorded invocations, native failure and reader.

        """
        source = tm.not_none(u.Infra.project_root(Path(__file__)))
        reader = tm.ok(u.Infra.managed_mise_self(source))
        native_failure = u.Cli.run(
            (str(reader), "lock", "--invalid-repair-option"),
            m.Cli.RunRequest(cwd=source, timeout=c.Infra.TIMEOUT_SHORT),
        )
        tm.fail(native_failure)
        calls: list[
            tuple[
                t.StrTuple,
                t.Cli.TextPath | None,
                int | None,
                p.Cli.ProcessOptions | None,
            ]
        ] = []

        class NativeFailureRunner(u.Cli):
            @classmethod
            @override
            def run(
                cls,
                cmd: Sequence[str],
                request: p.Cli.RunRequest | None = None,
            ) -> p.Result[p.Cli.CommandOutput]:
                calls.append((
                    tuple(cmd),
                    request.cwd if request is not None else None,
                    request.timeout if request is not None else None,
                    (
                        m.Cli.ProcessOptions.model_validate(
                            request, from_attributes=True
                        )
                        if request is not None
                        else None
                    ),
                ))
                return native_failure

        return NativeFailureRunner(), calls, native_failure, reader

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_repair_preserves_the_first_native_failure(
        governed_mise_workspace: tuple[Path, Path],
        failed_mise_writer: tuple[
            p.Cli.CommandRunner,
            list[
                tuple[
                    t.StrTuple,
                    t.Cli.TextPath | None,
                    int | None,
                    p.Cli.ProcessOptions | None,
                ]
            ],
            p.Result[p.Cli.CommandOutput],
            Path,
        ],
    ) -> None:
        """The native cause and exit metadata survive without a later invocation."""
        root, member = governed_mise_workspace
        runner, calls, failure, reader = failed_mise_writer
        locks = tuple(path / c.Infra.MISE_LOCK_FILENAME for path in (root, member))
        before = {path: path.read_bytes() for path in locks}
        result = FlextInfraLockIntegrityVerifier.repair_mise_platforms(
            m.Infra.WorkspaceRequest(repository_root=root), runner
        )
        tm.that(tm.fail(result), eq=tm.fail(failure))
        tm.that(result.error_data, eq=failure.error_data)
        tm.that(
            calls,
            eq=[
                (
                    (str(reader), "-C", str(root), "lock", "--upgrade"),
                    root,
                    c.Infra.TIMEOUT_LONG,
                    m.Cli.RunRequest.model_validate({
                        **dict(u.Infra.managed_mise_process_options(root)),
                        "cwd": root,
                        "timeout": c.Infra.TIMEOUT_LONG,
                        "output": c.Cli.ProcessOutputMode.INHERIT,
                    }),
                )
            ],
        )
        tm.that({path: path.read_bytes() for path in locks}, eq=before)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_repair_admits_every_root_before_invoking_the_writer(
        governed_mise_workspace: tuple[Path, Path],
        failed_mise_writer: tuple[
            p.Cli.CommandRunner,
            list[
                tuple[
                    t.StrTuple,
                    t.Cli.TextPath | None,
                    int | None,
                    p.Cli.ProcessOptions | None,
                ]
            ],
            p.Result[p.Cli.CommandOutput],
            Path,
        ],
    ) -> None:
        """A later member's missing input prevents writes to the valid root."""
        root, member = governed_mise_workspace
        runner, calls, _failure, _reader = failed_mise_writer
        missing = member / c.Infra.MISE_LOCK_FILENAME
        missing.unlink()
        paths = (
            root / c.Infra.MISE_LOCK_FILENAME,
            root / c.Infra.MISE_TOML_FILENAME,
            member / c.Infra.MISE_TOML_FILENAME,
        )
        before = {path: path.read_bytes() for path in paths}
        result = FlextInfraLockIntegrityVerifier.repair_mise_platforms(
            m.Infra.WorkspaceRequest(repository_root=root), runner
        )
        tm.fail(result, has=str(missing))
        tm.that(calls, empty=True)
        tm.that({path: path.read_bytes() for path in paths}, eq=before)
        tm.that(missing.exists(), eq=False)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_repair_uses_the_runtime_mise_scope_for_reader_and_writer(
        governed_mise_workspace: tuple[Path, Path],
        failed_mise_writer: tuple[
            p.Cli.CommandRunner,
            list[
                tuple[
                    t.StrTuple,
                    t.Cli.TextPath | None,
                    int | None,
                    p.Cli.ProcessOptions | None,
                ]
            ],
            p.Result[p.Cli.CommandOutput],
            Path,
        ],
        monkeypatch: t.Tests.MonkeyPatch,
    ) -> None:
        """Inherited selectors cannot admit one config and hand another to Mise."""
        root, member = governed_mise_workspace
        runner, calls, failure, reader = failed_mise_writer
        foreign = root.parent / f"{root.name}-foreign.toml"
        foreign.write_text("[invalid TOML\n", encoding=c.DEFAULT_ENCODING)
        runtime_config = root / ".mise" / "config.toml"
        runtime_config.parent.mkdir(exist_ok=True)
        runtime_config.write_text("[settings]\n", encoding=c.DEFAULT_ENCODING)
        member_config = member / ".mise" / "config.toml"
        member_config.parent.mkdir(exist_ok=True)
        member_config.write_bytes(foreign.read_bytes())
        inherited = {
            "MISE_OVERRIDE_CONFIG_FILENAMES": str(foreign),
            "MISE_CONFIG_DIR": str(foreign.parent),
            "MISE_GLOBAL_CONFIG_FILE": str(foreign),
            "MISE_SYSTEM_CONFIG_DIR": str(foreign.parent),
            "MISE_SYSTEM_CONFIG_FILE": str(foreign),
            "MISE_CEILING_PATHS": str(root),
            "MISE_ENV": "unselected",
            "MISE_ENV_FILE": str(foreign),
            "MISE_NO_CONFIG": "1",
            "MISE_IGNORED_CONFIG_PATHS": str(root),
            "MISE_DEFAULT_CONFIG_FILENAME": str(foreign),
            "MISE_DEFAULT_TOOL_VERSIONS_FILENAME": str(foreign),
            "MISE_OVERRIDE_TOOL_VERSIONS_FILENAMES": str(foreign),
            "MISE_AUTO_ENV": "1",
            "MISE_ENV_CONF_D": "1",
        }
        paths = (
            foreign,
            runtime_config,
            member_config,
            root / c.Infra.MISE_TOML_FILENAME,
            root / c.Infra.MISE_LOCK_FILENAME,
            member / c.Infra.MISE_TOML_FILENAME,
            member / c.Infra.MISE_LOCK_FILENAME,
        )
        before = {path: path.read_bytes() for path in paths}
        for key, value in inherited.items():
            monkeypatch.setenv(key, value)
        result = FlextInfraLockIntegrityVerifier.repair_mise_platforms(
            m.Infra.WorkspaceRequest(repository_root=member), runner
        )
        tm.that(tm.fail(result), eq=tm.fail(failure))
        tm.that(result.error_data, eq=failure.error_data)
        tm.that(len(calls), eq=1)
        observed = tm.ok(
            u.Cli.run(
                (str(reader), "-C", str(member), "config", "ls", "--json"),
                m.Cli.RunRequest.model_validate(
                    tm.not_none(calls[0][3]), from_attributes=True
                ).model_copy(
                    update={
                        "cwd": member,
                        "timeout": c.Infra.TIMEOUT_SHORT,
                        "check": False,
                        "output": c.Cli.ProcessOutputMode.TEXT,
                    }
                ),
            ),
        )
        tm.that(
            u.Cli.process_succeeded(observed.outcome),
            eq=True,
            msg=observed.stdout + observed.stderr,
        )
        selected = tuple(
            entry["path"]
            for entry in u.type_adapter(list[t.JsonMapping]).validate_json(
                observed.stdout,
            )
        )
        tm.that(selected, has=str(member / c.Infra.MISE_TOML_FILENAME))
        tm.that(selected, has=str(runtime_config))
        tm.that(selected, lacks=str(member_config))
        tm.that(selected, lacks=str(foreign))
        tm.that({path: path.read_bytes() for path in paths}, eq=before)

    @staticmethod
    def _write_uv_lock(root: Path, content: str) -> None:
        context = tm.ok(FlextInfraWorkspaceDetector.resolution_context(root))
        tm.ok(u.Cli.ensure_dir(context.lock_path.parent))
        tm.ok(u.Cli.atomic_write_text_file(context.lock_path, content))

    @staticmethod
    def _verifier(repository_root: Path) -> FlextInfraLockIntegrityVerifier:
        """Build the public verifier command for one repository root.

        Returns:
            The resulting ``FlextInfraLockIntegrityVerifier``.

        """
        return FlextInfraLockIntegrityVerifier(repository_root=repository_root)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_healthy_locks_verify_green(self, tmp_path: Path) -> None:
        """Parseable locks without repeated sections verify successfully."""
        (tmp_path / c.Infra.MISE_LOCK_FILENAME).write_text(
            '[tools."github:kucherenko/jscpd"]\nversion = "5.3.3"\n',
            encoding="utf-8",
        )
        self._write_uv_lock(
            tmp_path,
            'version = 1\n[[package]]\nname = "filelock"\nversion = "4.0.6"\n',
        )
        result = self._verifier(tmp_path).execute()
        tm.ok(result)
        tm.ok(result.value)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_duplicated_sections_fail_with_the_native_parser_cause(
        self, tmp_path: Path
    ) -> None:
        """A merge-concatenated lock fails naming the file and duplicate key."""
        (tmp_path / c.Infra.MISE_LOCK_FILENAME).write_text(
            '[tools."github:kucherenko/jscpd".options]\n'
            'asset_pattern = "jscpd-linux-x64-gnu.tar.gz"\n'
            "\n"
            '[tools."github:kucherenko/jscpd".options]\n'
            'asset_pattern = "jscpd-darwin-x64.tar.gz"\n',
            encoding="utf-8",
        )
        self._write_uv_lock(
            tmp_path,
            "version = 1\n",
        )
        error = tm.fail(self._verifier(tmp_path).execute())
        tm.that(error, has=c.Infra.MISE_LOCK_FILENAME)
        tm.that(
            error,
            has="Cannot declare ('tools', 'github:kucherenko/jscpd', 'options') twice",
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_unparseable_lock_fails_with_parser_cause(self, tmp_path: Path) -> None:
        """A lock that is not TOML fails with the strict parser cause."""
        (tmp_path / c.Infra.MISE_LOCK_FILENAME).write_text(
            "not toml at all\n",
            encoding="utf-8",
        )
        self._write_uv_lock(
            tmp_path,
            "version = 1\n",
        )
        error = tm.fail(self._verifier(tmp_path).execute())
        tm.that(error, has=c.Infra.MISE_LOCK_FILENAME)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_missing_locks_fail_loud(self, tmp_path: Path) -> None:
        """A repository root without any committed generated lock fails loud."""
        error = tm.fail(self._verifier(tmp_path).execute())
        tm.that(error, has="missing committed generated lock")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_root_lock_does_not_replace_the_selected_view(self, tmp_path: Path) -> None:
        """A parent's locks cannot replace the selected checkout's missing lock."""
        for filename in (c.Infra.MISE_LOCK_FILENAME, c.Infra.UV_LOCK_FILENAME):
            (tmp_path / filename).write_text("version = 1\n", encoding="utf-8")

        selected = u.Tests.git_repository(tmp_path, "selected")
        (selected / c.Infra.MISE_LOCK_FILENAME).write_text(
            "version = 1\n",
            encoding="utf-8",
        )
        context = tm.ok(FlextInfraWorkspaceDetector.resolution_context(selected))
        tm.that(context.runtime_root, eq=selected.resolve())
        tm.that(context.lock_path, eq=selected / c.Infra.UV_LOCK_FILENAME)
        tm.that(context.lock_path.is_file(), eq=False)

        tm.fail(
            self._verifier(selected).execute(),
            has=f"{c.Infra.UV_LOCK_FILENAME}: missing committed generated lock",
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_verify_pin_convergence_passes_on_single_repo(self, tmp_path: Path) -> None:
        """A single repository with valid Git pins in uv.lock passes convergence."""
        sha_a = "a" * 40
        repo = "https://github.com/flext-sh/flext-core.git?rev=0.12.0-dev"
        self._write_uv_lock(
            tmp_path,
            f'[[package]]\nname = "flext-core"\nsource = '
            f'{{ git = "{repo}#{sha_a}" }}\n',
        )
        tm.ok(
            FlextInfraLockIntegrityVerifier.verify_pin_convergence(
                m.Infra.WorkspaceRequest(repository_root=tmp_path),
            ),
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_verify_pin_convergence_fails_on_divergent_shas(tmp_path: Path) -> None:
        """Divergent Git SHAs across two governed uv.lock files fail loudly."""
        sha_a = "a" * 40
        sha_b = "b" * 40
        repo = "https://github.com/flext-sh/flext-core.git?rev=0.12.0-dev"
        member_a = tmp_path / "pkg-a"
        member_b = tmp_path / "pkg-b"
        for member in (member_a, member_b):
            member.mkdir()
            u.Tests.initialize_git_repo(member)
            (member / c.Infra.MAKEFILE_FILENAME).write_text("all:\n", encoding="utf-8")
            (member / c.Infra.PYPROJECT_FILENAME).write_text(
                f'[project]\nname = "{member.name}"\nversion = "0.1.0"\n',
                encoding="utf-8",
            )
        (tmp_path / ".gitmodules").write_text(
            '[submodule "pkg-a"]\n\tpath = pkg-a\n\turl = https://example.com/pkg-a.git\n'
            '[submodule "pkg-b"]\n\tpath = pkg-b\n\turl = https://example.com/pkg-b.git\n',
            encoding="utf-8",
        )
        (member_a / c.Infra.UV_LOCK_FILENAME).write_text(
            f'[[package]]\nname = "flext-core"\nsource = '
            f'{{ git = "{repo}#{sha_a}" }}\n',
            encoding="utf-8",
        )
        (member_b / c.Infra.UV_LOCK_FILENAME).write_text(
            f'[[package]]\nname = "flext-core"\nsource = '
            f'{{ git = "{repo}#{sha_b}" }}\n',
            encoding="utf-8",
        )
        tm.fail(
            FlextInfraLockIntegrityVerifier.verify_pin_convergence(
                m.Infra.WorkspaceRequest(repository_root=tmp_path),
            ),
            has="git pin divergence",
        )
