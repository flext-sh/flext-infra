"""Public mod-loop callbacks share their owning Rope workspace session.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT.
"""

from __future__ import annotations

from pathlib import Path

from tests import (
    FlextInfraAccessorMigrationOrchestrator,
    FlextInfraApplyRenames,
    FlextInfraCli,
    FlextInfraCodemodBatchApply,
    FlextInfraCodemodLoopPhaseAccessorRename,
    FlextInfraTestRunner,
    c,
    config,
    infra,
    m,
    p,
    tm,
    u,
)

pytestmark = FlextInfraTestRunner.nodes.mark.slow

_FIRST_RENAME = FlextInfraAccessorMigrationOrchestrator.automated_rules()[0]
_SOURCE_NAME = _FIRST_RENAME.source_name
_REPLACEMENT_NAME = _FIRST_RENAME.replacement_name


class _RecordingProgress:
    """Minimal real ModProgress transport that records emissions for asserts."""

    def __init__(self) -> None:
        """Initialize an empty emission log."""
        self.messages: list[str] = []

    def emit(self, message: str) -> None:
        """Record one progress line."""
        self.messages.append(message)

    def emit_pending(self, path: Path) -> None:
        """Record one pending semantic publication."""
        self.messages.append(f"{c.Infra.CODEMOD_PENDING_PUBLICATION_PREFIX}{path}")

    def emit_rename(self, report: p.Infra.ApplyRenamesReport) -> None:
        """Record one rename campaign summary."""
        self.messages.append(f"rename occurrences={report.occurrences}")


def _phase_fixture(tmp_path: Path) -> tuple[Path, Path, Path, Path, Path]:
    """Build one workspace owning a protocol violation and a rename target.

    Returns ``(workspace, project, service_file, legacy_file, foreign_file)``;
    the phases are driven with ``project`` as the repository root, exactly as
    the mod loop runs inside one repository.

    Returns:
        The resulting ``tuple[Path, Path, Path, Path, Path]``.

    """
    workspace, project, pkg = u.Tests.namespace_workspace(
        tmp_path,
        package_name="flext_core",
        pyproject=(
            "[project]\nname='flext-core'\n"
            f"version='{config.Infra.initial_project_version}'\n"
            "license='MIT'\nauthors=[{name='FLEXT Team'}]\n"
        ),
    )
    _ = u.Tests.src_package(
        workspace,
        "workspace_root",
        pyproject=(
            "[project]\nname='workspace-root'\n"
            f"version='{config.Infra.initial_project_version}'\n"
        ),
    )
    u.Tests.copy_tracked_mise_seeds(project)
    service_file = pkg / "service.py"
    _ = service_file.write_text(
        "from __future__ import annotations\n"
        "from typing import Protocol\n\n"
        "class ServiceContract(Protocol):\n"
        '    """Service contract under relocation."""\n'
        "\n"
        "    def run(self) -> str:\n"
        '        """Run the contract."""\n'
        "        ...\n",
        encoding="utf-8",
    )
    legacy_file = pkg / "legacy.py"
    _ = legacy_file.write_text(
        "from __future__ import annotations\n"
        "\n"
        f"def {_SOURCE_NAME}(flag: bool) -> bool:\n"
        "    return flag\n"
        "\n"
        "\n"
        f"value = {_SOURCE_NAME}(True)\n",
        encoding="utf-8",
    )
    foreign_pkg = project / "src" / "other_pkg"
    foreign_pkg.mkdir(parents=True, exist_ok=True)
    _ = (foreign_pkg / "__init__.py").write_text("", encoding="utf-8")
    foreign_file = foreign_pkg / "legacy.py"
    _ = foreign_file.write_text(
        "from __future__ import annotations\n"
        "\n"
        f"def {_SOURCE_NAME}(flag: bool) -> bool:\n"
        "    return flag\n",
        encoding="utf-8",
    )
    u.Tests.provision_checkout(workspace)
    return workspace, project, service_file, legacy_file, foreign_file


def _apply_accessor(project: Path, *, callback: bool) -> p.Result[bool]:
    """Exercise the same candidate through the public verb or loop callback.

    Returns:
        The real public candidate verdict without substituting its validators.

    """
    if not callback:

        def automated(report: p.Infra.AccessorMigrationReport) -> bool:
            return bool(report.automated_change_count)

        return infra.accessor_migrate(
            m.Infra.AccessorMigrationInput(repository_root=project, apply=True)
        ).map(automated)
    with infra.rope_workspace(project) as rope:
        return FlextInfraCodemodLoopPhaseAccessorRename(rope.rope_project).apply(
            project, rope
        )


class TestsFlextInfraCodemodLoopPhases:
    """Behavior contract for test_mod_loop_phases."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_accessor_phase_renames_only_origin_owned_occurrences(
        tmp_path: Path,
    ) -> None:
        """The accessor callback keeps foreign homonyms untouched in the loop."""
        _workspace, project, _service, legacy_file, foreign_file = _phase_fixture(
            tmp_path,
        )
        with infra.rope_workspace(project) as rope:
            phase = FlextInfraCodemodLoopPhaseAccessorRename(rope.rope_project)

            changed = phase.apply(project, rope)

        tm.fail(changed.failure)
        tm.ok(changed.value)
        legacy_source = legacy_file.read_text(encoding="utf-8")
        tm.that(legacy_source, has=f"def {_REPLACEMENT_NAME}(")
        tm.that(legacy_source, lacks=f"def {_SOURCE_NAME}(")
        foreign_source = foreign_file.read_text(encoding="utf-8")
        tm.that(foreign_source, has=f"def {_SOURCE_NAME}(")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("callback", [False, True])
    def test_accessor_candidate_closes_declaration_and_consumer(
        tmp_path: Path,
        *,
        callback: bool,
    ) -> None:
        """Both public paths rename a coupled import and declaration together."""
        _workspace, project, _service, legacy, foreign = _phase_fixture(tmp_path)
        consumer = legacy.parent / "consumer.py"
        _ = consumer.write_text(
            f"from flext_core.legacy import {_SOURCE_NAME}\n\n"
            f"value = {_SOURCE_NAME}(True)\n",
            encoding="utf-8",
        )
        foreign_before = foreign.read_bytes()

        result = _apply_accessor(project, callback=callback)

        tm.fail(result.failure)
        tm.ok(result.value)
        tm.that(legacy.read_text(encoding="utf-8"), has=f"def {_REPLACEMENT_NAME}(")
        tm.that(consumer.read_text(encoding="utf-8"), lacks=_SOURCE_NAME)
        tm.that(consumer.read_text(encoding="utf-8"), has=_REPLACEMENT_NAME)
        tm.that(foreign.read_bytes(), eq=foreign_before)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("callback", [False, True])
    def test_accessor_rejection_precedes_both_shared_mutations(
        tmp_path: Path,
        *,
        callback: bool,
    ) -> None:
        """A rename collision rejects the complete candidate, not its second file."""
        _workspace, project, _service, legacy, _foreign = _phase_fixture(tmp_path)
        with legacy.open("a", encoding="utf-8") as stream:
            _ = stream.write(
                f"\n\ndef {_REPLACEMENT_NAME}(flag: bool) -> bool:\n"
                "    return not flag\n"
            )
        consumer = legacy.parent / "consumer.py"
        _ = consumer.write_text(
            f"from flext_core.legacy import {_SOURCE_NAME}\n\n"
            f"value = {_SOURCE_NAME}(True)\n",
            encoding="utf-8",
        )
        before = {path: path.read_bytes() for path in (legacy, consumer)}

        result = _apply_accessor(project, callback=callback)

        collision = f"{_SOURCE_NAME} -> {_REPLACEMENT_NAME}"
        tm.fail(result, has=f"{legacy}:3: {collision}\n{legacy}:7: {collision}")
        for path, content in before.items():
            tm.that(path.read_bytes(), eq=content)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("body", "refused_line"),
        [
            ("def {new}():\n    pass\n", 1),
            ("def use({new}):\n    return {old}({new})\n", 5),
            ("def use({new}): return {old}({new})\n", 4),
            ("values = [{old}({new}) for {new} in (True,)]\n", 4),
            ("for x in [{old}({new}) for {new} in (True,)]:\n    pass\n", 4),
            ("check = lambda {new}: {old}({new})\n", 4),
            ("class Own:\n    {new} = 1\n    def {old}(self):\n        pass\n", 6),
            (
                (
                    "class Own:\n"
                    "    {new} = 1\n"
                    "    def {old}[T](self, value: T) -> T:\n"
                    "        return value\n"
                ),
                6,
            ),
            (
                (
                    "import builtins as {new}\n\n"
                    "def use():\n"
                    "    from flext_core import legacy\n"
                    "    return legacy, {new}\n"
                ),
                1,
            ),
            (
                (
                    "def {new}():\n"
                    "    pass\n\n\n"
                    "def use():\n"
                    "    from flext_core.legacy import {old}\n"
                    "    return {old}({new}())\n"
                ),
                9,
            ),
            (
                (
                    "def {new}(item):\n"
                    "    return item\n\n\n"
                    "def use(items):\n"
                    "    from flext_core.legacy import {old}\n"
                    "    return {old}(True), [{new}(item) for item in items]\n"
                ),
                9,
            ),
            (
                (
                    "def {new}(item):\n"
                    "    return item\n\n\n"
                    "def use():\n"
                    "    from flext_core.legacy import {old}\n"
                    "    return {old}(True), lambda item: {new}(item)\n"
                ),
                9,
            ),
            ("def other({new}):\n    return {new}\n\nvalue = {old}(True)\n", None),
            ("def use(\n    {new},\n    check={old},\n):\n    return {new}\n", None),
            ("@{old}\ndef use({new}):\n    return {new}\n", None),
            (
                (
                    "def use():\n"
                    "    from flext_core.legacy import {old} as {new}\n"
                    "    return {new}(True)\n"
                ),
                None,
            ),
            (
                (
                    "def use({new}):\n"
                    "    from flext_core import legacy\n"
                    "    return legacy.{old}({new})\n"
                ),
                None,
            ),
            (
                (
                    "class Own:\n"
                    "    {new} = 1\n"
                    "    def use(self):\n"
                    "        return {old}(True)\n"
                ),
                None,
            ),
        ],
        ids=[
            "redefined",
            "parameter",
            "one-line-function",
            "comprehension",
            "comprehension-in-loop",
            "lambda",
            "method",
            "generic-method",
            "module-import",
            "captured-read",
            "captured-comprehension-read",
            "captured-lambda-read",
            "unrelated-scope",
            "default",
            "decorator",
            "aliased-import",
            "attribute",
            "class-body-name",
        ],
    )
    def test_accessor_rename_refuses_only_a_name_its_scope_already_binds(
        tmp_path: Path,
        body: str,
        refused_line: int | None,
    ) -> None:
        """The scopes a renamed name crosses decide the collision."""
        _workspace, project, _service, legacy, _foreign = _phase_fixture(tmp_path)
        consumer = legacy.parent / "consumer.py"
        source = ("from flext_core.legacy import {old}\n\n\n" + body).format(
            old=_SOURCE_NAME, new=_REPLACEMENT_NAME
        )
        _ = consumer.write_text(source, encoding="utf-8")
        before = legacy.read_bytes()

        result = _apply_accessor(project, callback=True)

        if refused_line is not None:
            tm.fail(result, has=f"{consumer}:{refused_line}: {_SOURCE_NAME} -> ")
            tm.that(legacy.read_bytes(), eq=before)
            tm.that(consumer.read_text(encoding="utf-8"), eq=source)
            return
        tm.ok(result)
        tm.that(consumer.read_text(encoding="utf-8"), lacks=_SOURCE_NAME)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_method_rename_ignores_an_unrelated_module_function(
        tmp_path: Path,
    ) -> None:
        """A method meets only the names of its own class."""
        _workspace, project, _service, legacy, _foreign = _phase_fixture(tmp_path)
        owner = legacy.parent / "owner.py"
        _ = owner.write_text(
            f"def {_REPLACEMENT_NAME}():\n    pass\n\n\n"
            f"class Own:\n    def {_SOURCE_NAME}(self):\n        pass\n",
            encoding="utf-8",
        )

        tm.ok(_apply_accessor(project, callback=True))

        tm.that(owner.read_text(encoding="utf-8"), lacks=_SOURCE_NAME)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("route", ["api", "loop", "cli"])
    def test_protected_accessor_publication_returns_failure(
        tmp_path: Path,
        route: str,
    ) -> None:
        """Generated-owner refusal is a real failure, never an advisory success."""
        _workspace, project, _service, legacy, _foreign = _phase_fixture(tmp_path)
        source = legacy.read_text(encoding="utf-8")
        _ = legacy.write_text(
            c.Infra.AUTOGEN_HEADER + "\n" + source,
            encoding="utf-8",
        )
        consumer = legacy.parent / "consumer.py"
        _ = consumer.write_text(
            f"from flext_core.legacy import {_SOURCE_NAME}\n\n"
            f"value = {_SOURCE_NAME}(True)\n",
            encoding="utf-8",
        )
        before = {path: path.read_bytes() for path in (legacy, consumer)}

        if route == "cli":
            output = u.Tests.cli_in_process(
                FlextInfraCli.infra_main,
                [
                    "refactor",
                    "accessor-migrate",
                    "--repository-root",
                    str(project),
                    "--apply",
                ],
            )
            tm.that(output.outcome.raw_return_code, eq=c.Cli.EXIT_CODE_FAILURE)
            refusal = output.stdout + output.stderr
        else:
            result = _apply_accessor(project, callback=route == "loop")
            tm.ok(result.failure)
            refusal = result.error or ""

        tm.that(refusal, has="generated findings require canonical generator repair")
        for path, content in before.items():
            tm.that(path.read_bytes(), eq=content)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_batch_loop_runs_callback_phases_to_the_fixed_point(
        tmp_path: Path,
    ) -> None:
        """One shared native session converges with the accessor callback wired."""
        _workspace, project, _service, legacy_file, foreign_file = _phase_fixture(
            tmp_path,
        )
        # The loop moves a loose function to utilities, so each owner is a class.
        accessor = (
            "from __future__ import annotations\n\n\n"
            "class Legacy:\n"
            "    @staticmethod\n"
            f"    def {_SOURCE_NAME}(flag: bool) -> bool:\n"
            "        return flag\n"
        )
        for owner in (legacy_file, foreign_file):
            owner.write_text(accessor, encoding="utf-8")
        progress = _RecordingProgress()
        with infra.rope_workspace(project) as rope:
            result = FlextInfraCodemodBatchApply(
                workspace_factory=infra.rope_workspace,
                source_preview=infra.source_preview(project),
                repository_root=project,
                apply_changes=True,
                check_only=False,
                dry_run=False,
                rename_runner=FlextInfraApplyRenames(),
                progress=progress,
                rope=rope,
                rename_inputs=(),
                phase_callbacks=(
                    FlextInfraCodemodLoopPhaseAccessorRename(rope.rope_project),
                ),
            ).execute()

        tm.fail(result.failure)
        legacy_source = legacy_file.read_text(encoding="utf-8")
        tm.that(legacy_source, has=f"def {_REPLACEMENT_NAME}(")
        tm.that(
            foreign_file.read_text(encoding="utf-8"),
            has=f"def {_SOURCE_NAME}(",
        )
        tm.that(
            progress.messages,
            has="mod: plan phase accessor-rename",
        )
