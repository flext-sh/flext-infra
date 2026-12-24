"""Candidate bootstrap campaigns through the public Infra facade.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
import sys
from collections.abc import Sequence
from pathlib import Path

import pytest

import flext_infra
from flext_infra import config, infra
from flext_infra.codegen import FlextInfraCodegenConform
from flext_infra.workspace import FlextInfraWorkspaceDetector
from tests import c, m, p, tm, u
from tests.unit.codegen.conform_support import TestsFlextInfraConformSupport


def _write_candidate_targets(
    root: Path,
    targets: Sequence[p.Infra.CandidateBootstrapTargetSpec],
) -> Path:
    """Declare recovery targets through the repository's current config owner.

    Args:
        root: Workspace root whose conformed config file is rewritten.
        targets: Candidate bootstrap target specs to declare.

    Returns:
        Path of the rewritten codegen config file declaring the targets.

    """
    inputs = tm.ok(u.Infra.load_codegen_inputs(root))
    declaration = (inputs.spec.repository or m.Infra.RepositoryDeltaSpec()).model_copy(
        update={"candidate_bootstrap_targets": tuple(targets)},
    )
    path = root / c.CONFIG_DIR_NAME / c.Infra.CODEGEN_CONFIG_FILENAME
    tm.ok(u.Cli.ensure_dir(path.parent))
    tm.ok(
        u.Cli.yaml_dump(
            path,
            {
                "Infra": {
                    "codegen": {
                        "repository": declaration.model_dump(
                            mode="json",
                            exclude_none=True,
                            exclude_defaults=True,
                        ),
                    },
                },
            },
        ),
    )
    return path


def _declared_candidate_campaign(
    tmp_path: Path,
    surface: c.Infra.CodegenConformSurface,
) -> tuple[Path, Path]:
    """Render a source workspace declaring one candidate recovery target.

    Returns:
        The source workspace and the candidate it declares.

    """
    source, _ = u.Tests.render_make_environment(
        tmp_path / "source",
        c.Infra.MakeProfile.STANDALONE,
    )
    candidate, _ = u.Tests.render_make_environment(
        tmp_path / "candidate",
        c.Infra.MakeProfile.STANDALONE,
    )
    _write_candidate_targets(
        source,
        (
            m.Infra.CandidateBootstrapTargetSpec(
                path=Path(os.path.relpath(candidate, source)),
                what=surface,
            ),
        ),
    )
    return source, candidate


@pytest.fixture
def pyproject_candidate_campaign(tmp_path: Path) -> tuple[Path, Path]:
    """Render the provider and target for the pyproject recovery scenarios.

    Returns:
        The provider checkout and its declared target.

    """
    return _declared_candidate_campaign(
        tmp_path, c.Infra.CodegenConformSurface.PYPROJECT
    )


@pytest.fixture
def docs_candidate_campaign(tmp_path: Path) -> tuple[Path, Path]:
    """Render the provider and target for docs configuration recovery.

    Returns:
        The provider checkout and its declared target.

    """
    return _declared_candidate_campaign(
        tmp_path, c.Infra.CodegenConformSurface.DOCS_CONFIG
    )


@pytest.fixture
def candidate_campaign(tmp_path: Path) -> tuple[Path, Path, Path]:
    """Render the source and both target checkouts before exercising recovery.

    Returns:
        The declared source checkout followed by its two targets.

    """
    source, _ = u.Tests.render_make_environment(
        tmp_path / "source",
        c.Infra.MakeProfile.STANDALONE,
    )
    first, _ = u.Tests.render_make_environment(
        tmp_path / "first",
        c.Infra.MakeProfile.STANDALONE,
    )
    second, _ = u.Tests.render_make_environment(
        tmp_path / "second",
        c.Infra.MakeProfile.STANDALONE,
    )
    for root in (first, second):
        _write_candidate_targets(root, ())
    _write_candidate_targets(
        source,
        tuple(
            m.Infra.CandidateBootstrapTargetSpec(
                path=Path(os.path.relpath(root, source)),
                what=c.Infra.CodegenConformSurface.MAKEFILE,
            )
            for root in (first, second)
        ),
    )
    return source, first, second


class TestsFlextInfraCodegenCandidateBootstrap:
    """A declared campaign publishes all recovery projections or none."""

    @staticmethod
    def _attach_independent_member(root: Path) -> Path:
        """Attach one governed member that shares no state with the failed one.

        Returns:
            The independent member root.

        """
        independent = root / "independent-member"
        beads = u.Tests.beads_project(root.name)
        u.Tests.WorktreeFixture.initialize_governed_project(
            independent,
            independent.name,
            beads=u.Tests.BeadsIdentity(
                workspace=beads.workspace,
                database=beads.database,
                issue_prefix=beads.issue_prefix,
            ),
        )
        u.Tests.WorktreeFixture.attach_submodule(
            root,
            independent,
            distribution=independent.name,
            relative_path=independent.relative_to(root).as_posix(),
        )
        return independent

    @staticmethod
    def _break_repository(failed: Path, failure: str) -> None:
        """Corrupt exactly the input one parametrized failure names."""
        if failure == "root-source":
            projection = failed / c.PYPROJECT_FILENAME
            projection.write_text(
                projection.read_text(encoding=c.DEFAULT_ENCODING) + "\n[project]\n",
                encoding=c.DEFAULT_ENCODING,
            )
        else:
            package = failed / "src" / u.Infra.project_package_name(failed)
            (package / c.Infra.INIT_PY).unlink()

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "failure", ["root-source", "member-package"]
    )
    def test_repository_failure_stops_planning_with_its_cause(
        tmp_path: Path,
        failure: str,
    ) -> None:
        """The first repository planning failure propagates before any effect."""
        root = tmp_path / "workspace"
        member = u.Tests.WorktreeFixture.governed_workspace_with_member(
            root,
            workspace=f"{c.Infra.PKG_PREFIX_HYPHEN}plan-workspace",
            member=f"{c.Infra.PKG_PREFIX_HYPHEN}plan-member",
        )
        TestsFlextInfraCodegenCandidateBootstrap._attach_independent_member(root)
        workspace = tm.ok(FlextInfraWorkspaceDetector.load_workspace_spec(root))
        workspace = workspace.model_copy(
            update={
                "project": u.Tests.project_spec(workspace.repository.distribution),
                "integration": u.Tests.integration(),
            },
        )
        request = u.Tests.conform_request(
            root,
            what=c.Infra.CodegenConformSurface.PYPROJECT,
            scope=c.Infra.CodegenConformScope.ALL,
            mode=c.Infra.CodegenConformMode.CHECK,
        )
        tm.ok(
            FlextInfraCodegenConform.Generate(
                repository_root=root,
                state=m.Infra.CodegenConformState(
                    repository_root=root,
                    initial_workspace=workspace,
                ),
            ).plan(request),
        )
        failed = root if failure.startswith("root-") else member
        TestsFlextInfraCodegenCandidateBootstrap._break_repository(failed, failure)
        before = TestsFlextInfraConformSupport.project_tree(root)

        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError,
            match=(
                "cannot resolve package name" if failure == "member-package" else None
            ),
        ) as raised:
            FlextInfraCodegenConform.Generate(
                repository_root=root,
                state=m.Infra.CodegenConformState(
                    repository_root=root,
                    initial_workspace=workspace,
                ),
            ).plan(request)
        if failure == "root-source":
            tm.that(type(raised.value).__name__, eq="TOMLDecodeError")
        tm.that(
            TestsFlextInfraConformSupport.project_tree(root),
            eq=before,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_public_bootstrap_rewrites_own_pyproject_and_repeats(
        tmp_path: Path,
    ) -> None:
        """A self target retains declarations while its own projection advances."""
        root, _ = u.Tests.render_make_environment(
            tmp_path / "self",
            c.Infra.MakeProfile.STANDALONE,
        )
        declaration = _write_candidate_targets(
            root,
            (
                m.Infra.CandidateBootstrapTargetSpec(
                    path=Path(),
                    what=c.Infra.CodegenConformSurface.PYPROJECT,
                ),
            ),
        )
        declared = tm.ok(
            u.Cli.atomic_read_binary_file_state(declaration, required=True),
        )
        pyproject = root / c.PYPROJECT_FILENAME
        regeneration_source = tm.ok(
            u.Infra.pyproject_regeneration_source(
                pyproject.read_text(encoding=c.DEFAULT_ENCODING),
            ),
        )
        tm.ok(u.Cli.atomic_write_text_file(pyproject, regeneration_source))
        before = tm.ok(
            u.Cli.atomic_read_binary_file_state(pyproject, required=True),
        )
        command = m.Infra.CandidateBootstrapCommand(repository_root=root)
        tm.ok(
            u.Tests.conform_plan_result(
                root,
                u.Tests.conform_request(
                    root,
                    what=c.Infra.CodegenConformSurface.PYPROJECT,
                    scope=c.Infra.CodegenConformScope.SELF,
                    mode=c.Infra.CodegenConformMode.CHECK,
                ),
            ),
        )

        tm.ok(infra.bootstrap_candidate(command))
        projected = tm.ok(
            u.Cli.atomic_read_binary_file_state(
                pyproject,
                required=True,
            ),
        )
        tm.that(projected.content, ne=before.content)
        tm.that(
            u.Tests.toml_strings_at(
                tm.not_none(projected.content).decode(c.DEFAULT_ENCODING),
                "tool",
                "ruff",
                "lint",
                "extend-select",
            ),
            eq=tuple(
                u.Infra.native_tool_setting(
                    config.Infra.tooling, "ruff.lint", "extend-select", list[str]
                )
            ),
        )
        tm.ok(infra.bootstrap_candidate(command))

        tm.that(
            tm.ok(u.Cli.atomic_read_binary_file_state(declaration, required=True)),
            eq=declared,
        )
        tm.that(
            tm.ok(
                u.Cli.atomic_read_binary_file_state(
                    projected.path,
                    required=True,
                ),
            ),
            eq=projected,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_current_repository_is_a_valid_relative_bootstrap_target() -> None:
        """Self recovery remains relative while invalid path inputs fail."""
        surface = c.Infra.CodegenConformSurface.MAKEFILE.value
        target = u.Cli.config_decode(
            {"path": ".", "what": surface}, m.Infra.CandidateBootstrapTargetSpec
        )
        tm.that(target.path, eq=Path())
        for invalid, reason in (
            ("", "must not be empty"),
            (" ", "must not be empty"),
            (str(Path.cwd()), "must be relative"),
        ):
            with flext_infra.FlextInfraTestRunner.nodes.raises(
                m.ValidationError, match=reason
            ):
                u.Cli.config_decode(
                    {"path": invalid, "what": surface},
                    m.Infra.CandidateBootstrapTargetSpec,
                )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_empty_campaign_fails_loud(tmp_path: Path) -> None:
        """An empty typed list cannot produce a green no-op bootstrap.

        The refusal happens before any target is planned, so a governed
        checkout without a rendered Make environment is the whole fixture.
        """
        project_root = tmp_path / "fixture-project"
        u.Tests.WorktreeFixture.initialize_governed_project(
            project_root,
            "fixture-project",
            beads=u.Tests.BeadsIdentity(
                workspace="fixture-project",
                database="fixture_project",
                issue_prefix="fixture",
            ),
        )
        _write_candidate_targets(project_root, ())

        result = infra.bootstrap_candidate(
            m.Infra.CandidateBootstrapCommand(repository_root=project_root),
        )

        tm.ok(result.failure)
        tm.that(result.error, has="candidate bootstrap targets are not declared")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_duplicate_target_worktree_is_rejected_without_publication(
        pyproject_candidate_campaign: tuple[Path, Path],
    ) -> None:
        """One worktree cannot receive two competing recovery surfaces."""
        source, candidate = pyproject_candidate_campaign
        relative = Path(os.path.relpath(candidate, source))
        _write_candidate_targets(
            source,
            tuple(
                m.Infra.CandidateBootstrapTargetSpec(path=relative, what=surface)
                for surface in (
                    c.Infra.CodegenConformSurface.PYPROJECT,
                    c.Infra.CodegenConformSurface.MAKEFILE,
                )
            ),
        )
        before = TestsFlextInfraConformSupport.project_tree(candidate)

        result = infra.bootstrap_candidate(
            m.Infra.CandidateBootstrapCommand(repository_root=source),
        )

        tm.ok(result.failure)
        tm.that(result.error, has="duplicate worktrees")
        tm.that(TestsFlextInfraConformSupport.project_tree(candidate), eq=before)

    @staticmethod
    def _seed_initializer_package(package: Path, exported: str) -> None:
        """Seed a stale generated initializer beside authored and stable siblings."""
        (package / "domain.py").write_text(
            f"class {exported}:\n    pass\n__all__ = ['{exported}']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (package / c.Infra.INIT_PY).write_text(
            f"{c.Infra.AUTOGEN_HEADER}\n# Stale generated initializer\n",
            encoding=c.DEFAULT_ENCODING,
        )
        foreign = package / "authored"
        foreign.mkdir()
        (foreign / c.Infra.INIT_PY).write_text(
            "OWNED = True\n",
            encoding=c.DEFAULT_ENCODING,
        )
        stable = package / "stable"
        stable.mkdir()
        (stable / c.Infra.INIT_PY).write_text(
            f"{c.Infra.AUTOGEN_HEADER}\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (stable / "domain.py").write_text(
            "class StableCase: pass\n__all__ = ['StableCase']\n",
            encoding=c.DEFAULT_ENCODING,
        )

    @staticmethod
    def _imported_name(checkout: Path, package_name: str, exported: str) -> str:
        """Import the package in a clean interpreter and name its exported symbol.

        Returns:
            The ``__name__`` of the symbol exported through the generated initializer.

        """
        observed = tm.ok(
            u.Cli.run(
                [
                    sys.executable,
                    "-c",
                    (
                        "import importlib, sys; "
                        "print(getattr(importlib.import_module(sys.argv[1]), "
                        "sys.argv[2]).__name__)"
                    ),
                    package_name,
                    exported,
                ],
                m.Cli.RunRequest(
                    cwd=checkout, env={"PYTHONPATH": str(checkout / "src")}
                ),
            ).map(lambda output: output.stdout.strip()),
        )
        return observed.strip()

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_initializer_surface_recovers_without_touching_module_source(
        self,
        candidate_campaign: tuple[Path, Path, Path],
    ) -> None:
        """Dynamic destinations retain source and unchanged native publications."""
        source, first, _ = candidate_campaign
        package = first / "src" / u.Infra.project_package_name(first)
        tm.ok(package.is_dir())
        exported = "BootstrapCase"
        self._seed_initializer_package(package, exported)
        module = package / "domain.py"
        initializer = package / c.Infra.INIT_PY
        authored = package / "authored" / c.Infra.INIT_PY
        stable_initializer = package / "stable" / c.Infra.INIT_PY
        authored_before = tm.ok(
            u.Cli.atomic_read_binary_file_state(authored, required=True),
        )
        _write_candidate_targets(
            source,
            (
                m.Infra.CandidateBootstrapTargetSpec(
                    path=Path(os.path.relpath(first, source)),
                    what=c.Infra.CodegenConformSurface.LAZY_INIT,
                ),
            ),
        )
        before = tm.ok(u.Cli.atomic_read_binary_file_state(module, required=True))
        command = m.Infra.CandidateBootstrapCommand(repository_root=source)

        tm.ok(infra.bootstrap_candidate(command))
        generated = tm.ok(
            u.Cli.atomic_read_binary_file_state(initializer, required=True),
        )
        stale = f"{c.Infra.AUTOGEN_HEADER}\n# Stale generated initializer\n"
        tm.that(generated.content, ne=stale.encode(c.DEFAULT_ENCODING))
        stable_before = tm.ok(
            u.Cli.atomic_read_binary_file_state(stable_initializer, required=True),
        )
        initializer.write_text(stale, encoding=c.DEFAULT_ENCODING)
        tm.ok(infra.bootstrap_candidate(command))
        tm.that(
            tm.ok(
                u.Cli.atomic_read_binary_file_state(stable_initializer, required=True)
            ),
            eq=stable_before,
        )
        generated = tm.ok(
            u.Cli.atomic_read_binary_file_state(initializer, required=True),
        )
        tm.that(self._imported_name(first, package.name, exported), eq=exported)
        tm.that(
            tm.ok(u.Cli.atomic_read_binary_file_state(authored, required=True)),
            eq=authored_before,
        )
        tm.that(
            tm.ok(u.Cli.atomic_read_binary_file_state(module, required=True)),
            eq=before,
        )
        tm.ok(infra.bootstrap_candidate(command))
        tm.that(
            tm.ok(u.Cli.atomic_read_binary_file_state(initializer, required=True)),
            eq=generated,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_complete_generation_is_refused_before_publication(
        candidate_campaign: tuple[Path, Path, Path],
    ) -> None:
        """Bootstrap cannot broaden a recovery target into full generation."""
        source, first, _ = candidate_campaign
        declaration = source / c.CONFIG_DIR_NAME / c.Infra.CODEGEN_CONFIG_FILENAME
        declaration.write_text(
            declaration.read_text(encoding="utf-8").replace(
                "what: makefile",
                "what: all",
            ),
            encoding="utf-8",
        )
        makefile = first / c.Infra.MAKEFILE_FILENAME
        before = tm.ok(u.Cli.atomic_read_binary_file_state(makefile, required=True))

        result = infra.bootstrap_candidate(
            m.Infra.CandidateBootstrapCommand(repository_root=source),
        )

        tm.ok(result.failure)
        tm.that(result.error, has="requires one declared surface")
        tm.that(
            tm.ok(u.Cli.atomic_read_binary_file_state(makefile, required=True)),
            eq=before,
        )

    # Real conform transactions over a fixture repository (several full plans
    # per case): integration-scale, so it runs in the slow phase under its
    # per-item bound (rules/workflow/gate-budget.md), never a raised limit.
    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_invalid_second_target_preserves_first_and_allows_retry(
        candidate_campaign: tuple[Path, Path, Path],
    ) -> None:
        """Planning must finish for every target before any bytes are published."""
        source, first, second = candidate_campaign
        first_makefile = first / c.Infra.MAKEFILE_FILENAME
        first_makefile.write_text("stale candidate Makefile\n", encoding="utf-8")
        before = tm.ok(
            u.Cli.atomic_read_binary_file_state(first_makefile, required=True),
        )
        second_declaration = (
            second / c.CONFIG_DIR_NAME / c.Infra.CODEGEN_CONFIG_FILENAME
        )
        original = second_declaration.read_text(encoding="utf-8")
        second_declaration.write_text("invalid: [\n", encoding="utf-8")

        with flext_infra.FlextInfraTestRunner.nodes.raises(u.Yaml.YAMLError):
            infra.bootstrap_candidate(
                m.Infra.CandidateBootstrapCommand(repository_root=source),
            )
        tm.that(
            tm.ok(u.Cli.atomic_read_binary_file_state(first_makefile, required=True)),
            eq=before,
        )
        second_declaration.write_text(original, encoding="utf-8")
        tm.ok(
            infra.bootstrap_candidate(
                m.Infra.CandidateBootstrapCommand(repository_root=source),
            ),
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_two_targets_reach_one_repeatable_fixed_point(
        candidate_campaign: tuple[Path, Path, Path],
    ) -> None:
        """A successful campaign publishes both and repeats without drift."""
        source, first, second = candidate_campaign
        for root in (first, second):
            (root / c.Infra.MAKEFILE_FILENAME).write_text(
                "stale candidate Makefile\n",
                encoding="utf-8",
            )
        command = m.Infra.CandidateBootstrapCommand(repository_root=source)

        tm.ok(infra.bootstrap_candidate(command))
        committed = tuple(
            tm.ok(
                u.Cli.atomic_read_binary_file_state(
                    root / c.Infra.MAKEFILE_FILENAME,
                    required=True,
                ),
            )
            for root in (first, second)
        )
        tm.ok(infra.bootstrap_candidate(command))
        repeated = tuple(
            tm.ok(
                u.Cli.atomic_read_binary_file_state(
                    root / c.Infra.MAKEFILE_FILENAME,
                    required=True,
                ),
            )
            for root in (first, second)
        )
        tm.that(repeated, eq=committed)
        tm.that(
            all(state.content != b"stale candidate Makefile\n" for state in committed),
            eq=True,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_makefile_bootstrap_does_not_parse_corrupt_tooling(
        candidate_campaign: tuple[Path, Path, Path],
    ) -> None:
        """Declared topology repairs Make even when a tooling projection is corrupt."""
        source, first, _ = candidate_campaign
        pyproject = first / c.PYPROJECT_FILENAME
        content = pyproject.read_text(encoding="utf-8")
        pyproject.write_text(
            content + '\n[tool.pyrefly]\nproject-includes = ["src"]\n',
            encoding="utf-8",
        )
        before = tm.ok(u.Cli.atomic_read_binary_file_state(pyproject, required=True))
        makefile = first / c.Infra.MAKEFILE_FILENAME
        makefile.write_text("ifdef broken\n", encoding="utf-8")

        tm.ok(
            infra.bootstrap_candidate(
                m.Infra.CandidateBootstrapCommand(repository_root=source),
            ),
        )

        tm.that(makefile.read_text(encoding="utf-8"), lacks="ifdef broken")
        tm.that(
            tm.ok(u.Cli.atomic_read_binary_file_state(pyproject, required=True)),
            eq=before,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_check_only_reports_drift_without_publication(
        candidate_campaign: tuple[Path, Path, Path],
    ) -> None:
        """A check does not enter the recoverable writer or change a target."""
        source, first, _ = candidate_campaign
        first_makefile = first / c.Infra.MAKEFILE_FILENAME
        first_makefile.write_text("stale candidate Makefile\n", encoding="utf-8")
        before = tm.ok(
            u.Cli.atomic_read_binary_file_state(first_makefile, required=True),
        )

        result = infra.bootstrap_candidate(
            m.Infra.CandidateBootstrapCommand(repository_root=source, check_only=True),
        )

        tm.ok(result.failure)
        tm.that(
            tm.ok(u.Cli.atomic_read_binary_file_state(first_makefile, required=True)),
            eq=before,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_docs_config_conflict_recovers_from_declared_template(
        docs_candidate_campaign: tuple[Path, Path],
    ) -> None:
        """A conflicted docs projection is repaired before generation parses."""
        source, candidate = docs_candidate_campaign
        projection = candidate / c.Infra.DIR_DOCS / c.Infra.DOCS_CONFIG_FILENAME
        tm.ok(u.Cli.ensure_dir(projection.parent))
        tm.ok(u.Cli.atomic_write_text_file(projection, "<<<<<<< HEAD\n"))
        command = m.Infra.CandidateBootstrapCommand(repository_root=source)

        tm.ok(infra.bootstrap_candidate(command))
        first = tm.ok(u.Cli.atomic_read_binary_file_state(projection, required=True))
        tm.ok(u.Cli.json_loads(first.content or b""))
        tm.ok(infra.bootstrap_candidate(command))
        tm.that(
            tm.ok(u.Cli.atomic_read_binary_file_state(projection, required=True)),
            eq=first,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "conflict_section", ["tool", "dependency-groups"]
    )
    def test_pyproject_bootstrap_uses_declared_candidate_surface(
        pyproject_candidate_campaign: tuple[Path, Path],
        conflict_section: str,
    ) -> None:
        """A healthy provider restores a candidate before its own Make can import."""
        source, candidate = pyproject_candidate_campaign
        tm.fail(u.Infra.workspace_manifest_path(source).exists())
        projection = candidate / c.PYPROJECT_FILENAME
        # The candidate first reaches its canonical projection, which composes
        # the declared development requirements; recovery must restore that.
        command = m.Infra.CandidateBootstrapCommand(repository_root=source)
        tm.ok(infra.bootstrap_candidate(command))
        original = projection.read_text(encoding="utf-8")
        original_groups = u.Tests.toml_table_at(original, "dependency-groups")
        environment = u.Infra.runtime_environment_dir(candidate)
        tm.fail(environment.exists())
        original = tm.ok(u.Infra.pyproject_regeneration_source(original))
        corrupt = (
            original
            + "\n[tool."
            + tm.ok(u.Infra.pyproject_managed_file()).managed_tool_tables[0]
            + "]\n<<<<<<< HEAD\n=======\n>>>>>>> incoming\n"
            if conflict_section == "tool"
            else original.replace(
                "[dependency-groups]\n",
                "[dependency-groups]\n<<<<<<< HEAD\n=======\n>>>>>>> incoming\n",
                1,
            )
        )
        tm.ok(
            u.Cli.atomic_write_text_file(
                projection,
                corrupt,
            ),
        )
        before = TestsFlextInfraConformSupport.project_tree(candidate)
        inputs = tm.ok(u.Infra.load_codegen_inputs(candidate))
        destinations = tm.not_none(
            FlextInfraCodegenConform.Generate.surface_contract(
                c.Infra.CodegenConformSurface.PYPROJECT,
                codegen=inputs.spec,
            ).destinations,
        )

        tm.ok(infra.bootstrap_candidate(command))
        first = tm.ok(u.Cli.atomic_read_binary_file_state(projection, required=True))
        tm.that(
            u.Cli.toml_mapping_from_text((first.content or b"").decode("utf-8"))
            is not None,
            eq=True,
        )
        restored = (first.content or b"").decode("utf-8")
        tm.that(restored, lacks="<<<<<<< HEAD")
        tm.that(
            u.Tests.toml_table_at(restored, "dependency-groups"),
            eq=original_groups,
        )
        after = TestsFlextInfraConformSupport.project_tree(candidate)
        tm.that(
            tuple(item for item in after if item[0] not in destinations),
            eq=tuple(item for item in before if item[0] not in destinations),
            msg=TestsFlextInfraConformSupport.project_tree_diff(
                tuple(item for item in before if item[0] not in destinations),
                tuple(item for item in after if item[0] not in destinations),
            ),
        )
        tm.fail(environment.exists())
        tm.ok(infra.bootstrap_candidate(command))
        tm.that(
            tm.ok(u.Cli.atomic_read_binary_file_state(projection, required=True)),
            eq=first,
        )
        tm.that(TestsFlextInfraConformSupport.project_tree(candidate), eq=after)
