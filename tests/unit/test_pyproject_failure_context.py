"""Public pyproject failure context at metadata and publication boundaries.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra.codemod import FlextInfraModTextGateEngine
from tests import c, m, p, tm, u


class TestsFlextInfraPyprojectFailureContext:
    """Retain native causes and domain refusals without publishing rejected bytes."""

    @staticmethod
    def test_pyproject_readers_retain_native_parse_context(tmp_path: Path) -> None:
        """Each reader adds its own public context to the same native parse failure."""
        pyproject = tmp_path / c.PYPROJECT_FILENAME
        source = "[invalid"
        pyproject.write_text(source, encoding=c.DEFAULT_ENCODING)
        before = pyproject.read_bytes()
        expected = u.Infra.recover_live_pyproject_text(source)
        tm.fail(expected)
        original = tm.not_none(expected.exception)
        traceback = tm.not_none(original.__traceback__)

        for result, context in (
            (
                u.Infra.declared_dependency_payload(pyproject),
                f"pyproject is not valid TOML: {pyproject}",
            ),
            (
                u.Infra.read_project_metadata_state(tmp_path),
                (
                    f"cannot read project metadata from {tmp_path}: "
                    f"{c.PYPROJECT_FILENAME} is not valid TOML"
                ),
            ),
        ):
            tm.fail(result, has=context)
            tm.that(result.error, has=tm.not_none(expected.error))
            tm.that(result.error_code, eq=c.ErrorCode.VALIDATION_ERROR)
            tm.that(result.error_data, eq=tm.not_none(expected.error_data))
            tm.ok(result.exception is original)
            tm.ok(original.__traceback__ is traceback)
        tm.that(pyproject.read_bytes(), eq=before)

    @staticmethod
    def test_pyproject_readers_preserve_unowned_conflict_failure(
        tmp_path: Path,
    ) -> None:
        """Ownership refusals keep their domain message and docs exception class."""
        pyproject = tmp_path / c.PYPROJECT_FILENAME
        spec = tm.ok(u.Infra.pyproject_managed_file())
        section = u.Cli.toml_dot_path(*c.Infra.CONFORM_NAMESPACE_TABLE[:-1])
        tm.that(
            u.Infra.toml_section_is_owned(section, spec.conflict_sections),
            eq=False,
        )
        source = (
            f"[{section}]\n"
            "<<<<<<< HEAD\n"
            'authored = "current"\n'
            "=======\n"
            'authored = "incoming"\n'
            ">>>>>>> incoming\n"
        )
        pyproject.write_text(source, encoding=c.DEFAULT_ENCODING)
        before = pyproject.read_bytes()
        expected = u.Infra.recover_live_pyproject_text(source)
        tm.fail(expected, has="outside owner-declared TOML sections")

        for result in (
            u.Infra.declared_dependency_payload(pyproject),
            u.Infra.read_project_metadata_state(tmp_path),
        ):
            tm.fail(result, has="outside owner-declared TOML sections")
            tm.that(result.error, eq=tm.not_none(expected.error))
            tm.that(result.error, lacks="invalid TOML")
            tm.that(result.error_code, none=True)
            tm.that(result.error_data, none=True)
            tm.that(result.exception, none=True)
        with flext_infra.FlextInfraTestRunner.nodes.raises(ValueError) as raised:
            u.Infra.project_state(tmp_path)
        tm.that(str(raised.value), eq=tm.not_none(expected.error))
        tm.that(raised.value.__cause__, none=True)
        details = m.ConfigMap.model_validate_json(raised.value.__notes__[-1])
        tm.that(details.get("error"), eq=tm.not_none(expected.error))
        tm.that(details.get("error_code"), none=True)
        tm.that(details.get("error_data"), none=True)
        tm.that(pyproject.read_bytes(), eq=before)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "invalid_toml",
        [False, True],
        ids=("ownership", "syntax"),
    )
    def test_text_identity_preserves_failure_context(
        tmp_path: Path,
        *,
        invalid_toml: bool,
    ) -> None:
        """Bound catalogue scans retain identity failures before any publication."""
        pyproject = tmp_path / c.PYPROJECT_FILENAME
        if invalid_toml:
            source = "[invalid"
        else:
            spec = tm.ok(u.Infra.pyproject_managed_file())
            section = u.Cli.toml_dot_path(*c.Infra.CONFORM_NAMESPACE_TABLE[:-1])
            tm.that(
                u.Infra.toml_section_is_owned(section, spec.conflict_sections),
                eq=False,
            )
            source = (
                f"[{section}]\n"
                "<<<<<<< HEAD\n"
                'authored = "current"\n'
                "=======\n"
                'authored = "incoming"\n'
                ">>>>>>> incoming\n"
            )
        pyproject.write_text(source, encoding=c.DEFAULT_ENCODING)
        catalogue = tmp_path / c.Infra.CODEMOD_TEXT_RULES_RELPATH
        catalogue.parent.mkdir(parents=True, exist_ok=True)
        catalogue.write_text(
            "rules:\n"
            "  - id: pyproject-failure-context-probe\n"
            "    find: 'before'\n"
            "    replace: 'after'\n",
            encoding=c.DEFAULT_ENCODING,
        )
        target = tmp_path / "src" / "probe.py"
        target.parent.mkdir()
        target.write_text('value = "before"\n', encoding=c.DEFAULT_ENCODING)
        originals = {path: path.read_bytes() for path in (pyproject, catalogue, target)}
        captured: list[p.Cli.AtomicFileState] = []
        tm.ok(
            FlextInfraModTextGateEngine.load_rules(
                tmp_path,
                catalogue_inputs=captured,
            ),
        )
        tm.that(captured, empty=False)
        expected = u.Infra.recover_live_pyproject_text(source)
        tm.fail(expected)
        original = expected.exception
        traceback = original.__traceback__ if original is not None else None

        result = FlextInfraModTextGateEngine.scan(
            tmp_path,
            fix=True,
            catalogue_inputs=tuple(captured),
        )

        if invalid_toml:
            tm.fail(result, has="text rule project identity is invalid TOML")
            tm.that(result.error, has=str(pyproject))
            tm.that(result.error, has=tm.not_none(expected.error))
            tm.that(result.error_code, eq=c.ErrorCode.VALIDATION_ERROR)
            tm.that(result.error_data, eq=tm.not_none(expected.error_data))
            tm.ok(result.exception is tm.not_none(original))
            tm.ok(tm.not_none(original).__traceback__ is tm.not_none(traceback))
        else:
            tm.fail(result, has="outside owner-declared TOML sections")
            tm.that(result.error, eq=tm.not_none(expected.error))
            tm.that(result.error, lacks="invalid TOML")
            tm.that(result.error_code, none=True)
            tm.that(result.error_data, none=True)
            tm.that(result.exception, none=True)
        for path, content in originals.items():
            tm.that(path.read_bytes(), eq=content)

    @staticmethod
    def test_workspace_order_retains_projected_manifest_parse_context(
        tmp_path: Path,
    ) -> None:
        """A planned manifest failure retains workspace context and native details."""
        repository = u.Tests.repository_ref("fixture-consumer", path=Path())
        path = tmp_path / c.PYPROJECT_FILENAME
        before = tm.ok(u.Cli.atomic_read_binary_file_state(path))
        source = "[project"
        plan = m.Infra.CodegenFilePlan(
            project=tmp_path,
            path=path,
            before=before,
            desired_content=source.encode(c.DEFAULT_ENCODING),
            desired_mode=0o644,
        )
        expected = u.Cli.toml_read_document(
            Path(c.PYPROJECT_FILENAME),
            source=source,
        )
        tm.fail(expected)
        original = tm.not_none(expected.exception)

        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="invalid workspace manifest"
        ) as raised:
            u.Infra.workspace_dependency_order(
                tmp_path,
                (repository,),
                planned_manifests=(plan,),
            )

        tm.that(str(raised.value), has=str(path))
        cause = tm.not_none(raised.value.__cause__)
        tm.ok(type(cause) is type(original))
        tm.that(str(cause), eq=str(original))
        tm.that(
            tm.not_none(cause.__traceback__).tb_frame.f_code.co_name,
            eq="toml_read_document",
        )
        details = m.ConfigMap.model_validate_json(raised.value.__notes__[-1])
        tm.that(details.get("error"), eq=str(raised.value))
        tm.that(details.get("error_code"), eq=c.ErrorCode.VALIDATION_ERROR)
        tm.that(details.get("error_data"), eq=tm.not_none(expected.error_data))
        tm.ok(not path.exists())
