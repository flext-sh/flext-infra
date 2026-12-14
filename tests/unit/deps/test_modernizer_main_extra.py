"""Edge-case tests for public modernizer flows.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from io import StringIO
from traceback import extract_tb
from typing import TYPE_CHECKING

import flext_infra
from flext_infra import FlextInfraCli, config
from flext_infra.deps import FlextInfraPyprojectModernizer
from tests import c, m, p, t, tm, u

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraDepsModernizerMainExtra:
    """Validate edge cases through the public modernizer API."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("content", "expected"),
        [
            flext_infra.FlextInfraTestRunner.nodes.param(
                None, 2, id="missing-root-pyproject"
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "", 2, id="empty-root-pyproject"
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "[invalid toml {", 2, id="invalid-root-pyproject"
            ),
        ],
    )
    def test_run_handles_root_edge_cases(
        tmp_path: Path,
        content: str | None,
        expected: int,
    ) -> None:
        """Fail loud for missing, empty, or invalid root project contracts."""
        workspace = tmp_path / "workspace"
        workspace.mkdir(parents=True, exist_ok=True)
        if content is not None:
            (workspace / c.PYPROJECT_FILENAME).write_text(content, encoding="utf-8")
        modernizer = FlextInfraPyprojectModernizer(repository_root=workspace)
        tm.that(modernizer.run(), eq=expected)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_audit_returns_zero_after_workspace_is_canonical(
        modernizer_workspace: Path,
    ) -> None:
        """Reach a fixed point after one canonical apply."""
        apply_exit = FlextInfraPyprojectModernizer(
            repository_root=modernizer_workspace,
            apply_changes=True,
            skip_comments=True,
            skip_check=True,
        ).run()
        audit_exit = FlextInfraPyprojectModernizer(
            repository_root=modernizer_workspace,
            audit=True,
            skip_comments=True,
        ).run()
        tm.that(apply_exit, eq=0)
        tm.that(audit_exit, eq=0)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.usefixtures("restore_logging")
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_run_fails_when_selected_project_has_invalid_toml(
        modernizer_workspace_with_projects: Path,
    ) -> None:
        """Invalid TOML in a declared member escapes before any write or FATAL."""
        records: list[p.LoggingRecord] = []
        u.configure_structlog(
            settings=m.StructlogOptions(
                async_logging=False, observers=(records.append,)
            ),
        )
        selected_pyproject = (
            modernizer_workspace_with_projects / "selected" / c.PYPROJECT_FILENAME
        )
        selected_pyproject.write_text("[invalid", encoding="utf-8")
        expected = u.Infra.recover_live_pyproject_text("[invalid")
        tm.fail(expected)
        original = tm.not_none(expected.exception)
        traceback = tm.not_none(original.__traceback__)
        root_pyproject = modernizer_workspace_with_projects / c.PYPROJECT_FILENAME
        root_before = root_pyproject.read_bytes()
        modernizer = FlextInfraPyprojectModernizer(
            repository_root=modernizer_workspace_with_projects,
            apply_changes=True,
            skip_comments=True,
            skip_check=False,
        )

        # The canonical docs-scope reader owns the typed invalid-TOML error and
        # names the file; the run lets it leave instead of logging an exit code.
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError,
            match="docs pyproject TOML is invalid",
        ) as raised:
            modernizer.run()
        tm.that(str(raised.value), has=str(selected_pyproject))
        tm.ok(raised.value.__cause__ is original)
        tm.ok(original.__traceback__ is traceback)
        details = m.ConfigMap.model_validate_json(raised.value.__notes__[-1])
        tm.that(details.get("error"), eq=str(raised.value))
        tm.that(details.get("error_code"), eq=c.ErrorCode.VALIDATION_ERROR)
        tm.that(details.get("error_data"), eq=tm.not_none(expected.error_data))

        result = modernizer.execute()

        tm.fail(result, has=f"docs pyproject TOML is invalid: {selected_pyproject}")
        tm.that(result.error_code, eq=c.ErrorCode.VALIDATION_ERROR)
        tm.that(result.error_data, eq=tm.not_none(expected.error_data))
        contextual = tm.not_none(result.exception)
        tm.that(contextual, is_=ValueError)
        tm.ok(contextual.__cause__ is original)
        tm.ok(original.__traceback__ is traceback)
        tm.that(root_pyproject.read_bytes(), eq=root_before)
        tm.that(selected_pyproject.read_text(encoding="utf-8"), eq="[invalid")
        tm.that(
            [
                record
                for record in records
                if record.level == c.LogLevel.CRITICAL.lower()
            ],
            eq=[],
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "trace", [False, True], ids=("normal", "trace")
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.usefixtures("restore_logging")
    def test_cli_rejects_invalid_selected_project_without_aborting(
        modernizer_workspace_with_projects: Path,
        capsys: t.Tests.CaptureFixture[str],
        *,
        trace: bool,
    ) -> None:
        """Report one terminal failure and preserve the authored documents."""
        root = modernizer_workspace_with_projects
        selected = root / "selected" / c.PYPROJECT_FILENAME
        source = "[invalid"
        selected.write_text(source, encoding=c.DEFAULT_ENCODING)
        originals = {
            path: path.read_bytes()
            for path in (
                root / c.PYPROJECT_FILENAME,
                selected,
                root / "ignored" / c.PYPROJECT_FILENAME,
            )
        }
        expected = u.Infra.recover_live_pyproject_text(source)
        tm.fail(expected)
        original_traceback = tm.not_none(tm.not_none(expected.exception).__traceback__)
        expected_command = FlextInfraPyprojectModernizer(repository_root=root).execute()
        tm.fail(expected_command)
        stream = StringIO()
        records: list[p.LoggingRecord] = []
        tm.that(
            FlextInfraCli(
                structlog_options=m.StructlogOptions(
                    async_logging=False,
                    handlers=(
                        u.create_logging_handler(stream=stream),
                        u.create_logging_handler(
                            stream=sys.stderr, console_renderer=True
                        ),
                    ),
                    observers=(records.append,),
                ),
            ).main([
                c.Infra.CLI_GROUP_DEPS,
                *(("--trace",) if trace else ()),
                "modernize",
                "--repository-root",
                str(root),
                "--projects",
                "selected",
            ]),
            eq=1,
        )

        diagnostic = capsys.readouterr()
        tm.that(diagnostic.out, eq="")
        tm.that(diagnostic.err, has=f"docs pyproject TOML is invalid: {selected}")
        tm.that(diagnostic.err, has=str(tm.not_none(expected.exception)))
        tm.that(diagnostic.err, has=c.ErrorCode.VALIDATION_ERROR)
        if trace:
            tm.that(diagnostic.err, has="stack_trace")
        else:
            tm.that(
                diagnostic.err,
                lacks=["Traceback (most recent call last)", "stack_trace"],
            )
        entries = [
            m.ConfigMap.model_validate_json(line)
            for line in stream.getvalue().splitlines()
        ]
        events = [
            entry for entry in entries if entry.get("event") == expected_command.error
        ]
        tm.that(len(events), eq=1)
        tm.that(events[0].get("level"), eq=c.LogLevel.CRITICAL.lower())
        tm.that(events[0].get("error_code"), eq=c.ErrorCode.VALIDATION_ERROR)
        tm.that(events[0].get("error_data"), eq=tm.not_none(expected.error_data))
        tm.that("stack_trace" in events[0], eq=trace)
        if trace:
            for index, (stack, error) in enumerate(
                zip(
                    u.Cli.json_as_mapping_list(events[0].get("stack_trace")),
                    (
                        tm.not_none(expected_command.exception),
                        tm.not_none(expected.exception),
                    ),
                    strict=True,
                )
            ):
                tm.that(stack.get("exc_type"), eq=type(error).__name__)
                tm.that(stack.get("exc_value"), eq=str(error))
                tm.that(stack.get("is_cause"), eq=index > 0)
                frames = u.Cli.json_as_mapping_list(stack.get("frames"))
                tm.that(bool(frames), eq=True)
                origin = extract_tb(tm.not_none(error.__traceback__))[-1]
                tm.that(frames[-1].get("filename"), eq=origin.filename)
                tm.that(frames[-1].get("lineno"), eq=origin.lineno)
                tm.that(frames[-1].get("name"), eq=origin.name)
        tm.that(
            [
                entry
                for entry in entries
                if entry.get("level") == c.LogLevel.CRITICAL.lower()
            ],
            len=1,
        )
        terminal = [
            record for record in records if record.level == c.LogLevel.CRITICAL.lower()
        ]
        tm.that(terminal, len=1)
        tm.that(terminal[0].exception, is_=ValueError)
        tm.ok(tm.not_none(terminal[0].exception).__cause__ is expected.exception)
        tm.ok(tm.not_none(expected.exception).__traceback__ is original_traceback)
        tm.that("stack_trace" in terminal[0].context, eq=trace)
        for path, before in originals.items():
            tm.that(path.read_bytes(), eq=before)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_run_scopes_default_audit_to_root_without_external_siblings(
        tmp_path: Path,
        capsys: t.Tests.CaptureFixture[str],
    ) -> None:
        """Keep default modernization inside the declared workspace boundary."""
        workspace = u.Tests.mk_project(
            tmp_path,
            "flext",
            pyproject=(
                "[project]\n"
                "name='flext'\n"
                "version='0.1.0'\n"
                "requires-python='>=3.13,<3.14'\n"
                "dependencies=[]\n"
            ),
        )
        u.Tests.write_project_beads_config(workspace, "flext")
        # The governed tree above the workspace carries the committed Mise
        # declaration and lock that activate its locked tools.
        u.Tests.copy_tracked_mise_seeds(tmp_path)
        external = tmp_path / "external-data"
        (external / "src" / "external_data").mkdir(parents=True)
        external_pyproject = external / c.PYPROJECT_FILENAME
        external_pyproject.write_text(
            "[project]\nname='external-data'\ndependencies=['flext-core']\n",
            encoding="utf-8",
        )

        modernizer = FlextInfraPyprojectModernizer(
            repository_root=workspace,
            audit=True,
            skip_comments=True,
        )

        tm.that(modernizer.run(), eq=1)
        output = capsys.readouterr().out
        tm.that(output, has="pyproject.toml:")
        tm.that(output, lacks=str(external_pyproject.resolve()))
        tm.that(output, lacks="not in the subpath")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_conform_source_preserves_taplo_process_error(tmp_path: Path) -> None:
        """Return the exact formatter process failure from the public conform path."""
        # A governed tree carries the Mise declaration with its lock; the
        # formatter resolves through the declared toolchain.
        u.Tests.copy_tracked_mise_seeds(tmp_path)
        invalid_glob = "/x/["
        (tmp_path / c.Infra.TAPLO_CONFIG_FILENAME).write_text(
            f'include = ["{invalid_glob}"]\n',
            encoding="utf-8",
        )
        source = '[project]\nname = "sample"\nversion = "0.1.0"\n'
        path = tmp_path / c.PYPROJECT_FILENAME
        modernizer = FlextInfraPyprojectModernizer(repository_root=tmp_path)
        topology = m.Infra.PyprojectDeclaredTopology()
        u.Tests.initialize_git_repo(tmp_path)
        codegen = tm.ok(u.Infra.load_codegen_inputs(tmp_path)).spec
        canonical_source = tm.ok(
            modernizer.conform_source(
                source,
                path=path,
                format_source=False,
                topology=topology,
                codegen=codegen,
            ),
        )
        baseline = u.Infra.format_toml_source(
            canonical_source,
            path=path,
            toolchain_root=tmp_path,
            taplo_version=config.Infra.codegen.toolchain.tool_versions["taplo"],
            process_timeout_seconds=(
                config.Infra.tooling.tools.tomlsort.process_timeout_seconds
            ),
        )

        result = modernizer.conform_source(
            canonical_source,
            path=path,
            topology=topology,
            codegen=codegen,
        )

        error = tm.fail(result)
        tm.that(error, eq=tm.fail(baseline))
        tm.that(error, has="taplo format failed (1):")
        tm.that(
            error,
            lacks=["couldn't exec process", "pyproject tooling render failed"],
        )
