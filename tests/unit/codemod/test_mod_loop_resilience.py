"""The mod loop survives external drift and quarantines one failing module.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from tests import (
    FlextInfraApplyRenames,
    FlextInfraCodemodBatchApply,
    FlextInfraTestRunner,
    c,
    config,
    e,
    infra,
    m,
    p,
    r,
    t,
    tm,
    u,
)


class _RecordingProgress:
    """Real ModProgress transport that records emissions for asserts."""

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


class _ExternalWriterPhase:
    """Loop phase whose first plan races a real write by another actor."""

    name = "external-writer"

    def __init__(self, target: Path, content: str) -> None:
        """Bind the source the concurrent actor rewrites once."""
        self.target = target
        self.content = content
        self.calls = 0

    def plan(
        self,
        root: Path,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        *,
        sources: Mapping[Path, str],
    ) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        """Rewrite the target on disk during the first plan only.

        Returns:
            No effects of its own.

        """
        del root, rope_workspace, sources
        self.calls += 1
        if self.calls == 1:
            _ = self.target.write_text(self.content, encoding="utf-8")
        return r[tuple[p.Infra.CodegenFilePlan, ...]].ok(())

    @staticmethod
    def apply(
        root: Path,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
    ) -> p.Result[bool]:
        """Publish nothing standalone.

        Returns:
            ``False``: the phase owns no standalone effect.

        """
        del root, rope_workspace
        return r[bool].ok(value=False)


def _rewrite(path: Path, desired: str) -> p.Infra.CodegenFilePlan:
    """Plan one real rewrite against the module's current physical state.

    Returns:
        The rewrite plan bound to the observed state.

    """
    state = tm.ok(u.Cli.atomic_read_binary_file_state(path, required=True))
    return m.Infra.CodegenFilePlan(
        project=path.parents[2],
        path=path,
        before=state,
        desired_content=desired.encode(c.DEFAULT_ENCODING),
        desired_mode=state.mode,
    )


class _OneModuleFailsPhase:
    """Fails attributed to one module; otherwise plans a change spanning it."""

    name = "one-module-fails"

    def __init__(self, bad: Path, partner: Path) -> None:
        """Bind the failing module and the partner of its cross-module change."""
        self.bad = bad
        self.partner = partner

    def plan(
        self,
        root: Path,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        *,
        sources: Mapping[Path, str],
    ) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        """Fail on the bad module while in scope, else span bad and partner.

        Returns:
            The attributed failure, or one coherent two-module change.

        """
        del root, rope_workspace
        result = r[tuple[p.Infra.CodegenFilePlan, ...]]
        if self.bad in sources:
            failure = e.OperationError(
                f"cannot plan {self.bad.name}",
                context={c.Infra.MOD_FAILURE_MODULE_KEY: str(self.bad)},
            )
            return result.fail(str(failure), exception=failure)
        return result.ok(
            tuple(
                _rewrite(path, path.read_text(encoding="utf-8") + "SHARED = 1\n")
                for path in (self.bad, self.partner)
            )
        )

    @staticmethod
    def apply(
        root: Path,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
    ) -> p.Result[bool]:
        """Publish nothing standalone.

        Returns:
            ``False``: the phase owns no standalone effect.

        """
        del root, rope_workspace
        return r[bool].ok(value=False)


class _ModulesFailPhase:
    """Refuses its modules in one failure, and counts how often it does."""

    name = "modules-fail"

    def __init__(self, *bad: Path) -> None:
        """Bind the modules this phase cannot plan."""
        self.bad = bad
        self.refusals = 0

    def plan(
        self,
        root: Path,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        *,
        sources: Mapping[Path, str],
    ) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        """Refuse every bad module in scope at once.

        Returns:
            The failure mapping each module to its cause, or no change.

        """
        del root, rope_workspace
        result = r[tuple[p.Infra.CodegenFilePlan, ...]]
        causes: dict[str, t.JsonValue] = {
            str(path): f"cannot plan {path.name}"
            for path in self.bad
            if path in sources
        }
        if not causes:
            return result.ok(())
        self.refusals += 1
        failure = e.ValidationError(
            "; ".join(map(str, causes.values())),
            context={c.Infra.MOD_FAILURE_CAUSES_KEY: causes},
        )
        return result.fail(str(failure), exception=failure)

    @staticmethod
    def apply(
        root: Path,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
    ) -> p.Result[bool]:
        """Publish nothing standalone.

        Returns:
            ``False``: the phase owns no standalone effect.

        """
        del root, rope_workspace
        return r[bool].ok(value=False)


class _IndependentFixPhase:
    """Loop phase repairing one module unrelated to the quarantined one."""

    name = "independent-fix"

    def __init__(self, target: Path, desired: str) -> None:
        """Bind the module this phase repairs."""
        self.target = target
        self.desired = desired

    def plan(
        self,
        root: Path,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        *,
        sources: Mapping[Path, str],
    ) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        """Repair the target until it carries the desired source.

        Returns:
            The target's repair plan, or nothing at its fixed point.

        """
        del root, rope_workspace
        result = r[tuple[p.Infra.CodegenFilePlan, ...]]
        if sources.get(self.target) == self.desired:
            return result.ok(())
        return result.ok((_rewrite(self.target, self.desired),))

    @staticmethod
    def apply(
        root: Path,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
    ) -> p.Result[bool]:
        """Publish nothing standalone.

        Returns:
            ``False``: the phase owns no standalone effect.

        """
        del root, rope_workspace
        return r[bool].ok(value=False)


def _fixture(tmp_path: Path) -> tuple[Path, Path, Path, Path]:
    """Build one governed project with three clean modules.

    Returns:
        ``(project, alpha, beta, gamma)`` with resolved module paths.

    """
    names = ("alpha", "beta", "gamma")
    project = u.Tests.create_codegen_project(
        tmp_path=tmp_path,
        name="sample-proj",
        pkg_name="sample_pkg",
        files={
            f"{name}.py": (
                f'"""Module {name}."""\n\nfrom __future__ import annotations\n\n\n'
                f'class SamplePkg{name.title()}:\n    """Module {name}."""\n\n'
                "    @staticmethod\n    def value() -> int:\n"
                '        """Return the value."""\n        return 1\n\n\n'
                f'__all__: list[str] = ["SamplePkg{name.title()}"]\n'
            )
            for name in names
        },
    )
    pkg = project / "src" / "sample_pkg"
    for extra in pkg.iterdir():
        if extra.name not in {c.Infra.INIT_PY, *(f"{name}.py" for name in names)}:
            extra.unlink()
    _ = (project / c.PYPROJECT_FILENAME).write_text(
        "[project]\nname='sample-proj'\n"
        f"version='{config.Infra.initial_project_version}'\n"
        'authors = [{name = "FLEXT Team", email = "team@flext.dev"}]\n'
        'license = "MIT"\ndependencies=[]\n',
        encoding="utf-8",
    )
    u.Tests.copy_tracked_mise_seeds(project)
    declared = project / c.Infra.CODEGEN_CONFIG_DIR / c.Infra.CODEGEN_CONFIG_FILENAME
    declared.parent.mkdir(parents=True, exist_ok=True)
    _ = declared.write_text(
        "Infra:\n  codegen:\n    repository: {}\n",
        encoding="utf-8",
    )
    u.Tests.provision_checkout(project)
    alpha, beta, gamma = ((pkg / f"{name}.py").resolve() for name in names)
    return project, alpha, beta, gamma


def _run(
    project: Path,
    *phases: p.Infra.ModLoopPhase,
    check: bool = False,
) -> tuple[p.Result[t.Cli.ResultValue], _RecordingProgress]:
    """Drive the public batch apply with injected loop phases.

    Returns:
        The real mod verdict and the recorded progress.

    """
    progress = _RecordingProgress()
    with infra.rope_workspace(project) as rope:
        result = FlextInfraCodemodBatchApply(
            workspace_factory=infra.rope_workspace,
            source_preview=infra.source_preview(project),
            repository_root=project,
            apply_changes=not check,
            check_only=check,
            dry_run=False,
            rename_runner=FlextInfraApplyRenames(),
            progress=progress,
            rope=rope,
            rename_inputs=(),
            phase_callbacks=phases,
        ).execute()
    return result, progress


class TestsFlextInfraModLoopResilience:
    """External drift and one module's failure never abort the mod loop."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("focused", [False, True])
    def test_ambiguous_literal_is_warned_and_reported(
        tmp_path: Path, *, focused: bool
    ) -> None:
        """Batch and semantic owner name each kept literal on screen and in a report."""
        project, alpha, _beta, _gamma = _fixture(tmp_path)
        declared = project / c.CONFIG_DIR_NAME / "infra.yaml"
        _ = declared.write_text(
            "Infra:\n  refactor_csv_campaigns:\n    owners:\n"
            "      - id: semantic:cutover\n        kind: semantic\n",
            encoding="utf-8",
        )
        _ = (alpha.parent / c.Infra.CONSTANTS_PY).write_text(
            '"""Constants."""\n\nfrom __future__ import annotations\n\n'
            "from typing import ClassVar\n\n\n"
            'class SamplePkgConstants:\n    """Constants."""\n\n'
            '    TOKEN: ClassVar[str] = "wire-value"\n'
            '    OTHER: ClassVar[str] = "wire-value"\n\n\n'
            "c = SamplePkgConstants\n\n"
            '__all__: list[str] = ["SamplePkgConstants", "c"]\n',
            encoding="utf-8",
        )
        source = alpha.read_text(encoding="utf-8")
        _ = alpha.write_text(
            source.replace("-> int", "-> str").replace(
                "return 1", 'return "wire-value"'
            ),
            encoding="utf-8",
        )

        def inspect() -> tuple[list[str], list[Path]]:
            """Run the route without writing sources, then read what it reported.

            Returns:
                The warnings shown and the modules the report lists.

            """
            progress = _RecordingProgress()
            if focused:
                _ = infra.mod(
                    m.Infra.ModCommand(
                        repository_root=project, rule_id="semantic:cutover", check=True
                    ),
                    progress,
                )
            else:
                _result, progress = _run(project, check=True)
            report = m.Infra.AmbiguousLiteralReport.model_validate_json(
                (project / c.Infra.AMBIGUOUS_LITERALS_REPORT_RELATIVE_PATH).read_text(
                    encoding="utf-8"
                )
            )
            return (
                [line for line in progress.messages if line.startswith("WARNING")],
                [kept.path for kept in report.literals],
            )

        warned, reported = inspect()

        tm.that(warned, length=1)
        tm.that(warned[0], has=[str(alpha), '"wire-value"', "c.TOKEN", "c.OTHER"])
        tm.that(reported, eq=[alpha])
        if focused:
            _ = alpha.write_text(source, encoding="utf-8")
            tm.that(inspect(), eq=([], []))

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_external_drift_discards_iteration_and_adopts_disk(
        tmp_path: Path,
    ) -> None:
        """A source rewritten mid-iteration is re-captured, never an abort."""
        project, alpha, _beta, _gamma = _fixture(tmp_path)
        adopted = alpha.read_text(encoding="utf-8").replace("return 1", "return 2")
        phase = _ExternalWriterPhase(alpha, adopted)

        result, progress = _run(project, phase)

        tm.ok(result)
        tm.that(alpha.read_text(encoding="utf-8"), eq=adopted)
        tm.that(phase.calls, gte=2)
        tm.that(
            [
                message
                for message in progress.messages
                if "observed external change" in message and str(alpha) in message
            ],
            empty=False,
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_module_failure_quarantines_only_that_module(
        tmp_path: Path,
    ) -> None:
        """Unrelated fixes publish; a change spanning the module drops whole."""
        project, alpha, beta, gamma = _fixture(tmp_path)
        before = {path: path.read_bytes() for path in (alpha, beta)}
        desired = gamma.read_text(encoding="utf-8").replace("return 1", "return 3")

        result, progress = _run(
            project,
            _OneModuleFailsPhase(alpha, beta),
            _IndependentFixPhase(gamma, desired),
        )

        tm.ok(result.failure)
        tm.that(result.error, has="quarantined module(s)")
        tm.that(result.error, has=f"{alpha}: ")
        tm.that(result.error, has="cannot plan alpha.py")
        tm.that(
            result.error,
            has=(
                f"phase one-module-fails change over {alpha}, {beta} dropped "
                f"whole because of {alpha}"
            ),
        )
        tm.that(gamma.read_text(encoding="utf-8"), eq=desired)
        for path, content in before.items():
            tm.that(path.read_bytes(), eq=content)
        tm.that(
            [
                message
                for message in progress.messages
                if message.startswith(f"mod: quarantine {alpha}")
            ],
            empty=False,
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_modules_refused_together_are_quarantined_in_one_iteration(
        tmp_path: Path,
    ) -> None:
        """One pass excludes every module it refuses, then publishes the rest.

        Gamma, which is published, uses a class that a refused module declares
        and its package re-exports.
        """
        project, alpha, beta, gamma = _fixture(tmp_path)
        services = gamma.parent / "services"
        services.mkdir()
        (services / c.Infra.INIT_PY).touch()
        alpha = alpha.rename(services / alpha.name)
        _ = (services / "surface.py").write_text(
            '"""Surface."""\n\nfrom __future__ import annotations\n\n'
            "from sample_pkg.services.alpha import SamplePkgAlpha\n\n"
            '__all__: list[str] = ["SamplePkgAlpha"]\n',
            encoding="utf-8",
        )
        _ = gamma.write_text(
            '"""Module gamma."""\n\nfrom __future__ import annotations\n\n'
            "from sample_pkg.services import SamplePkgAlpha\n\n\n"
            'class SamplePkgGamma:\n    """Module gamma."""\n\n'
            "    ALPHA = SamplePkgAlpha\n\n\n"
            '__all__: list[str] = ["SamplePkgGamma"]\n',
            encoding="utf-8",
        )
        # Discovery reads tracked files only, so the new modules are committed.
        u.Tests.initialize_git_repo(project)
        before = {path: path.read_bytes() for path in (alpha, beta)}
        desired = gamma.read_text(encoding="utf-8").replace("Module", "Repaired")
        phase = _ModulesFailPhase(alpha, beta)

        result, _progress = _run(project, phase, _IndependentFixPhase(gamma, desired))

        tm.fail(result, has="2 quarantined module(s)")
        tm.fail(result, lacks="Missing declared public import")
        for path, content in before.items():
            tm.fail(result, has=f"{path}: cannot plan {path.name}")
            tm.that(path.read_bytes(), eq=content)
        tm.that(phase.refusals, eq=1)
        tm.that(gamma.read_text(encoding="utf-8"), eq=desired)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_check_names_the_module_that_voided_its_plan(tmp_path: Path) -> None:
        """A plan voided by one module is a failure, never "nothing pending"."""
        project, alpha, beta, gamma = _fixture(tmp_path)
        before = {path: path.read_bytes() for path in (alpha, beta, gamma)}
        desired = gamma.read_text(encoding="utf-8").replace("return 1", "return 3")

        result, _progress = _run(
            project,
            _OneModuleFailsPhase(alpha, beta),
            _IndependentFixPhase(gamma, desired),
            check=True,
        )

        tm.fail(result, has=f"{alpha} failed its own planning: ")
        tm.fail(result, has="cannot plan alpha.py")
        for path, content in before.items():
            tm.that(path.read_bytes(), eq=content)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_check_names_every_module_refused_together(tmp_path: Path) -> None:
        """An inspection reports all the modules one pass refuses."""
        project, alpha, beta, _gamma = _fixture(tmp_path)

        result, _progress = _run(project, _ModulesFailPhase(alpha, beta), check=True)

        for path in (alpha, beta):
            tm.fail(
                result, has=f"{path} failed its own planning: cannot plan {path.name}"
            )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_check_reports_a_source_changed_while_it_planned(tmp_path: Path) -> None:
        """A plan voided by an external change is a failure naming the source."""
        project, _alpha, _beta, gamma = _fixture(tmp_path)
        original = gamma.read_text(encoding="utf-8")
        adopted = original.replace("return 1", "return 2")

        result, _progress = _run(
            project,
            _ExternalWriterPhase(gamma, adopted),
            _IndependentFixPhase(gamma, original.replace("return 1", "return 3")),
            check=True,
        )

        tm.fail(result, has=str(gamma))
        tm.fail(result, has="changed while")
        tm.that(gamma.read_text(encoding="utf-8"), eq=adopted)
