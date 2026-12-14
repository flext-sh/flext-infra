"""Real docs CLI builds retain safe receipts and their original failure.

Copyright (c) 2026 Datacosmos. All rights reserved.
Author: Marlon Costa <marlon.costa@datacosmos.com.br>.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path
from traceback import extract_tb

import flext_infra
from tests import FlextInfraCli, c, m, p, t, tm, u


class TestsFlextInfraDocsBuildReceipts:
    """Exercise native build effects through the public CLI and template renderer."""

    @staticmethod
    def _build(repository: Path, *, trace: bool = False) -> int:
        return FlextInfraCli.infra_main([
            "docs",
            *(("--trace",) if trace else ()),
            "build",
            "--repository-root",
            str(repository),
            "--projects",
            ".",
        ])

    @staticmethod
    def _assert_failure_receipts(repository: Path, exit_code: int) -> set[Path]:
        """Check bounded evidence produced by a real failed build.

        Returns:
            The paths of the JSON and Markdown receipts.

        """
        reports = repository / c.Infra.DEFAULT_DOCS_OUTPUT_DIR
        summary_path = reports / c.Infra.DOCS_BUILD_SUMMARY_FILENAME
        markdown_path = reports / c.Infra.DOCS_BUILD_REPORT_FILENAME
        summary_text = summary_path.read_text(encoding="utf-8")
        markdown = markdown_path.read_text(encoding="utf-8")
        adapter = u.Cli.JSON_MAPPING_ADAPTER
        payload = adapter.validate_json(summary_text)
        tm.that(set(payload), eq={c.Infra.RK_SUMMARY, "process"})
        report = m.Infra.DocsPhaseReport.model_validate(payload[c.Infra.RK_SUMMARY])
        tm.that(report.phase, eq="build")
        tm.that(report.scope, eq=".")
        tm.that(report.result, eq=c.Infra.ResultStatus.FAIL)
        tm.that(report.reason, eq="strict build failed (mkdocs.yml)")
        tm.that(report.site_dir, eq=(reports / c.Infra.DIR_SITE).as_posix())
        tm.that(report.passed, eq=False)
        tm.that(report.strict, eq=True)
        process_payload = adapter.validate_python(payload["process"])
        tm.that(
            set(process_payload),
            eq={"raw_return_code", "timed_out", "forwarded_signal"},
        )
        process = m.Cli.ProcessOutcome.model_validate(process_payload)
        tm.that(process.raw_return_code, eq=exit_code)
        tm.that(process.timed_out, eq=False)
        tm.that(process.forwarded_signal, eq=None)
        for receipt in (summary_text, markdown):
            for diagnostic in ("missing.md", "stdout", "stderr", "argv", "Traceback"):
                tm.that(receipt, lacks=diagnostic)
        return {summary_path, markdown_path}

    @staticmethod
    def _assert_failure_upload(repository: Path, expected_reports: set[Path]) -> None:
        """Match native workflow globs against the receipts actually produced."""
        adapter = u.Cli.JSON_MAPPING_ADAPTER
        template = (
            Path(__file__).resolve().parents[3]
            / "src/flext_infra/templates/project/base/.github/workflows/docs.yml.j2"
        )
        spec = u.CodegenTestSupport.Ci.workflow_spec(
            dist="fixture-docs-receipts",
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch="develop",
            ci_trigger_branches=("develop", "main"),
            overrides=u.CodegenTestSupport.Ci.WorkflowRenderOverrides(
                docs_site_publish=False,
            ),
        )
        rendered = tm.ok(u.Cli.template_render(template, spec))
        document = adapter.validate_python(tm.ok(u.Cli.yaml_parse(rendered)))
        jobs = adapter.validate_python(document["jobs"])
        job = adapter.validate_python(jobs["docs-quality"])
        steps = [
            adapter.validate_python(step)
            for step in u.Cli.JSON_LIST_ADAPTER.validate_python(job["steps"])
        ]
        build = next(step for step in steps if step.get("run") == "make build")
        upload = next(
            step
            for step in steps
            if step.get("name") == "Upload docs reports on failure"
        )
        tm.that(build.get("continue-on-error"), eq=None)
        tm.that(steps.index(build), lt=steps.index(upload))
        tm.that(upload["if"], eq="failure()")
        inputs = adapter.validate_python(upload["with"])
        tm.that(inputs["include-hidden-files"], eq=True)
        tm.that(inputs["if-no-files-found"], eq="error")
        _ = (repository / c.Infra.DEFAULT_DOCS_OUTPUT_DIR / "tool.raw.log").write_text(
            "raw-diagnostic-sentinel\n",
            encoding="utf-8",
        )
        tm.that(
            {
                path
                for pattern in str(inputs["path"]).splitlines()
                for path in repository.glob(pattern)
                if path.is_file()
            },
            eq=expected_reports,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_strict_failure_publishes_receipts_collected_by_generated_workflow(
        tmp_path: Path,
        capsys: t.Tests.CaptureFixture[str],
    ) -> None:
        """A real warning fails the CLI and leaves collectable, bounded evidence."""
        repository = u.Tests.create_curated_docs_repository(tmp_path)
        settings = repository / "mkdocs.yml"
        _ = settings.write_text(
            settings.read_text(encoding="utf-8").replace("index.md", "missing.md"),
            encoding="utf-8",
        )
        before = u.Tests.curated_docs_source_bytes(repository)

        exit_code = TestsFlextInfraDocsBuildReceipts._build(repository)

        tm.that(exit_code, eq=1)
        captured = capsys.readouterr()
        tm.that(captured.err, has="missing.md")
        tm.that(captured.err, has=f"-m {c.Infra.DOCS_ENGINE_MODULE} build --strict")
        expected_reports = TestsFlextInfraDocsBuildReceipts._assert_failure_receipts(
            repository,
            exit_code,
        )
        tm.that(u.Tests.curated_docs_source_bytes(repository), eq=before)
        TestsFlextInfraDocsBuildReceipts._assert_failure_upload(
            repository,
            expected_reports,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_successful_build_keeps_the_existing_report_shape(tmp_path: Path) -> None:
        """A native successful build still publishes summary-only JSON and a site."""
        repository = u.Tests.create_curated_docs_repository(tmp_path)
        before = u.Tests.curated_docs_source_bytes(repository)

        tm.that(TestsFlextInfraDocsBuildReceipts._build(repository), eq=0)

        reports = repository / c.Infra.DEFAULT_DOCS_OUTPUT_DIR
        payload = u.Cli.JSON_MAPPING_ADAPTER.validate_json(
            (reports / c.Infra.DOCS_BUILD_SUMMARY_FILENAME).read_text(
                encoding="utf-8",
            ),
        )
        tm.that(set(payload), eq={c.Infra.RK_SUMMARY})
        report = m.Infra.DocsPhaseReport.model_validate(payload[c.Infra.RK_SUMMARY])
        tm.that(report.result, eq=c.Infra.ResultStatus.OK)
        tm.that(report.passed, eq=True)
        tm.that(report.strict, eq=True)
        tm.that(
            (Path(report.site_dir) / "index.html").read_text(encoding="utf-8"),
            has="Authored content.",
        )
        tm.that(
            (reports / c.Infra.DOCS_BUILD_REPORT_FILENAME).read_text(
                encoding="utf-8",
            ),
            has="build succeeded (mkdocs.yml)",
        )
        tm.that(u.Tests.curated_docs_source_bytes(repository), eq=before)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("trace", [False, True])
    @flext_infra.FlextInfraTestRunner.nodes.mark.usefixtures("restore_logging")
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_receipt_collision_preserves_the_native_failure_and_publication_note(
        tmp_path: Path,
        capsys: t.Tests.CaptureFixture[str],
        *,
        trace: bool,
    ) -> None:
        """A physical target collision cannot replace the first strict build error."""
        repository = u.Tests.create_curated_docs_repository(tmp_path)
        settings = repository / "mkdocs.yml"
        _ = settings.write_text(
            settings.read_text(encoding="utf-8").replace("index.md", "missing.md"),
            encoding="utf-8",
        )
        collision = (
            repository
            / c.Infra.DEFAULT_DOCS_OUTPUT_DIR
            / c.Infra.DOCS_BUILD_SUMMARY_FILENAME
        )
        collision.mkdir(parents=True)
        marker = collision / "preserved.txt"
        _ = marker.write_bytes(b"existing physical directory\n")
        before = u.Tests.curated_docs_source_bytes(repository)

        records: list[p.LoggingRecord] = []
        u.configure_structlog(
            settings=m.StructlogOptions(
                async_logging=False,
                observers=(records.append,),
            ),
        )

        tm.that(TestsFlextInfraDocsBuildReceipts._build(repository, trace=trace), eq=1)

        captured = capsys.readouterr()
        tm.that(captured.err, has="missing.md")
        tm.that(captured.err, has=f"-m {c.Infra.DOCS_ENGINE_MODULE} build --strict")
        terminal = [
            record for record in records if record.level == c.LogLevel.CRITICAL.lower()
        ]
        tm.that(len(terminal), eq=1, msg=captured.err)
        primary = tm.not_none(terminal[0].exception)
        tm.that(primary, is_=RuntimeError)
        tm.that(str(primary), has="Cannot unwrap failed result")
        tm.that(terminal[0].message, eq=str(primary))
        tm.that(
            "\n".join(primary.__notes__), has="docs build receipt publication failed"
        )

        failure_note = m.ConfigMap.model_validate_json(primary.__notes__[0])
        tm.that(
            failure_note["error_code"],
            eq=c.Cli.ERROR_CODE_PROCESS_EXIT,
        )
        tm.that(
            failure_note["error_data"],
            eq={"exit_code": 1, "timed_out": False, "forwarded_signal": None},
        )
        tm.that(
            str(primary),
            eq=c.ERR_RESULT_CANNOT_UNWRAP.format(error=failure_note["error"]),
        )

        if trace:
            stacks = [
                u.Cli.JSON_MAPPING_ADAPTER.validate_python(value, strict=True)
                for value in u.Cli.JSON_LIST_ADAPTER.validate_python(
                    terminal[0].context["stack_trace"], strict=True
                )
            ]
            tm.that(len(stacks), eq=1)
            tm.that(stacks[0]["exc_type"], eq="RuntimeError")
            tm.that(stacks[0]["exc_value"], eq=str(primary))
            tm.that(stacks[0]["exc_notes"], eq=primary.__notes__)
            tm.that(stacks[0]["is_cause"], eq=False)
            frames = [
                u.Cli.JSON_MAPPING_ADAPTER.validate_python(value, strict=True)
                for value in u.Cli.JSON_LIST_ADAPTER.validate_python(
                    stacks[0]["frames"], strict=True
                )
            ]
            tm.that(bool(frames), eq=True)
            origin = extract_tb(tm.not_none(primary.__traceback__))[-1]
            tm.that(frames[-1].get("filename"), eq=origin.filename)
            tm.that(frames[-1].get("lineno"), eq=origin.lineno)
            tm.that(frames[-1].get("name"), eq=origin.name)
        else:
            tm.that(terminal[0].context, lacks="stack_trace")
            tm.that(
                captured.err,
                has="RuntimeError: Cannot unwrap failed result",
                lacks=["Traceback (most recent call last)", '  File "', "stack_trace"],
            )
        tm.that(captured.err, has="docs build receipt publication failed")
        tm.that(collision.is_dir(), eq=True)
        tm.that(marker.read_bytes(), eq=b"existing physical directory\n")
        tm.that(u.Tests.curated_docs_source_bytes(repository), eq=before)
