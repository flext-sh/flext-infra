"""A mod selection is validated before the route queues (ADR-032 fail early).

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import flext_infra
from flext_infra import FlextInfraSettings, infra
from flext_infra.codemod import FlextInfraModTextGateEngine
from flext_infra.services import FlextInfraCliModProgress, FlextInfraRefactorRoutes
from tests import FlextInfraConfig, c, m, p, r, t, tm, u

if TYPE_CHECKING:
    from collections.abc import Generator
    from pathlib import Path


@flext_infra.FlextInfraTestRunner.nodes.mark.usefixtures("codemod_rule_plan_runtime")
class TestsFlextInfraModSelectionPreflight:
    """Unknown authored rule IDs fail at once; catalog IDs are accepted."""

    @staticmethod
    def _project(tmp_path: Path) -> Path:
        return u.Tests.mk_project(
            tmp_path,
            "preflight",
            pyproject='[project]\nname = "preflight"\nversion = "0.1.0"\n',
            with_src=True,
        )

    @staticmethod
    def test_an_empty_ast_grep_election_is_legal_for_a_rope_project(
        tmp_path: Path,
    ) -> None:
        """A project with only rope contracts plans no ast-grep rule."""
        root = tmp_path / "rope-only"
        (root / "src" / "rope_only").mkdir(parents=True)
        (root / "pyproject.toml").write_text(
            '[project]\nname = "rope-only"\nversion = "0.1.0"\n',
            encoding="utf-8",
        )

        planned = tm.ok(
            u.Infra.codemod_compose_rule_plan(root, {root: None}, catalogs={})
        )

        tm.that(planned.rules, eq=())

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_unknown_rule_id_fails_before_any_run(cls, tmp_path: Path) -> None:
        """A rule ID no governed catalog declares is refused by name."""
        root = cls._project(tmp_path)

        result = infra.mod_selection(
            m.Infra.ModCommand(repository_root=root, rule_ids=("no-such-rule-id",))
        )

        tm.fail(result, has="unknown codemod rule IDs: no-such-rule-id")

    @flext_infra.FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def authored_selection(tmp_path: Path) -> tuple[Path, str]:
        """Prepare a real repository and an authored rule ID from its catalog.

        Returns:
            The checkout and the selected catalog rule ID.

        """
        root = TestsFlextInfraModSelectionPreflight._project(tmp_path)
        with u.Infra.codemod_workspace_snapshot(root) as snapshot:
            authored = tm.ok(u.Infra.codemod_rule_plan(snapshot))
        return root, authored.rules[0].id

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_authored_rule_id_is_accepted(
        authored_selection: tuple[Path, str],
    ) -> None:
        """A rule ID from the repository's authored catalog passes the preflight."""
        root, rule_id = authored_selection
        result = infra.mod_selection(
            m.Infra.ModCommand(repository_root=root, rule_ids=(rule_id,))
        )

        tm.ok(result)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_stale_health_ledger_never_refuses_a_write_mod(
        authored_selection: tuple[Path, str],
        monkeypatch: t.Tests.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        """Mod precedes the check, so a failed or stale check never refuses it."""
        root, rule_id = authored_selection
        converge = FlextInfraConfig.fetch_global().Infra.codegen.make.ci
        for exempt in (
            converge.variable,
            converge.remote_variable,
            c.Infra.GATE_REPEAT_HOOK_STAGE_ENV,
            converge.converge_variable,
        ):
            monkeypatch.delenv(exempt, raising=False)
        monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
        (root / c.Infra.MAKEFILE_FILENAME).write_text(
            f"check:\n\t{converge.converge_variable}=1 $(SELF_MAKE) gen\n",
            encoding="utf-8",
        )
        u.Infra.gate_health_record(root, "check", success=False)

        def stop(*_args: object, **_kwargs: object) -> None:
            raise StopIteration

        monkeypatch.setattr(u.Infra, "gate_repeat_refuse", stop)
        with flext_infra.FlextInfraTestRunner.nodes.raises(StopIteration):
            FlextInfraRefactorRoutes.execute_mod(
                m.Infra.ModCommand(repository_root=root, rule_ids=(rule_id,))
            )

    @flext_infra.FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def generated_rule_checkout(tmp_path: Path) -> Generator[tuple[Path, str]]:
        """Elect the checkout runtime and prove the generated ID has no authored match.

        Yields:
            The checkout and generated rule ID whose selection remains unplanned.

        """
        root = TestsFlextInfraModSelectionPreflight._project(tmp_path)
        u.Tests.provision_runtime_environment(root)
        u.Tests.declare_rules(
            root,
            {
                "independent-rule": (
                    "id: independent-rule\nlanguage: Python\nseverity: warning\n"
                    "rule:\n  pattern: marker = dict()\nfix: marker = {}\n"
                ),
            },
        )
        prior = FlextInfraSettings.fetch_global().Infra.runtime_root
        FlextInfraSettings.update_global(Infra={"RUNTIME_ROOT": str(root)})
        try:
            generated = f"renderer{c.Infra.CODEMOD_GENERATED_ID_SEPARATOR}fixture"
            authored = u.Infra.codemod_compose_rule_plan(
                root, {root: None}, rule_ids=(generated,), catalogs={}
            )
            tm.fail(authored)
            tm.that(authored.error_code, eq=c.ErrorCode.NOT_FOUND)
            yield root, generated
        finally:
            FlextInfraSettings.update_global(
                Infra={"RUNTIME_ROOT": None if prior is None else str(prior)}
            )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_generated_id_is_deferred_when_authored_catalogue_has_no_match(
        generated_rule_checkout: tuple[Path, str],
    ) -> None:
        """Singular selection leaves generation to its established native plan."""
        root, generated = generated_rule_checkout
        environment = tm.ok(u.Infra.codemod_target_environment(root))
        tm.that(environment.prefix, eq=root / c.Infra.ENVIRONMENT_DIRECTORY)
        _, _, (operation,) = tm.ok(
            infra.prepare_mod(
                m.Infra.ModCommand(repository_root=root, rule_id=generated),
                FlextInfraCliModProgress(),
                require_valid_selection=True,
            )
        )
        tm.ok(operation[2])

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_public_dry_run_executes_valid_prepared_projects_and_aggregates_failures(
        tmp_path: Path,
    ) -> None:
        """A failed selection cannot hide the remaining inspection results."""
        inspected: list[Path] = []
        valid = tmp_path / "valid"

        def inspect() -> p.Result[t.Cli.ResultValue]:
            inspected.append(valid)
            return r[t.Cli.ResultValue].fail("valid project has pending changes")

        rejected = r[t.Infra.ModOperation].fail("unknown selection in broken")
        request = m.Infra.ModCommand(repository_root=tmp_path, dry_run_mode=True)
        prepared: t.Infra.ModPreparation[p.Infra.ModCommand] = (
            request,
            tmp_path,
            (
                ("broken", tmp_path / "broken", rejected),
                ("valid", valid, r[t.Infra.ModOperation].ok(inspect)),
            ),
        )
        progress = FlextInfraCliModProgress()
        result = infra.mod(request, progress, prepared=prepared)
        tm.fail(
            result,
            has=(
                "mod failed in 2 repositories: broken: unknown selection in broken; "
                "valid: valid project has pending changes"
            ),
        )
        tm.that(inspected, eq=[valid])

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_prepared_text_write_requires_the_same_request(cls, tmp_path: Path) -> None:
        """A prepared write cannot run with another mode, root or project selection."""
        root = cls._project(tmp_path)
        u.Tests.provision_runtime_environment(root)
        catalog = root / c.Infra.CODEMOD_TEXT_RULES_RELPATH
        catalog.parent.mkdir(parents=True, exist_ok=True)
        catalog.write_text(
            "rules:\n  - id: change-marker\n    include: ['guide.md']\n"
            "    find: 'old-marker'\n    replace: 'new-marker'\n",
            encoding=c.DEFAULT_ENCODING,
        )
        guide = root / "guide.md"
        original = "old-marker\n"
        guide.write_text(original, encoding=c.DEFAULT_ENCODING)
        request = m.Infra.ModCommand(repository_root=root, rule_id="change-marker")
        progress = FlextInfraCliModProgress()
        prepared = tm.ok(infra.prepare_mod(request, progress))

        for mismatch in (
            m.Infra.ModCommand(
                repository_root=root, rule_id=request.rule_id, check=True
            ),
            m.Infra.ModCommand(
                repository_root=root, rule_id=request.rule_id, dry_run_mode=True
            ),
            m.Infra.ModCommand(repository_root=tmp_path, rule_id=request.rule_id),
            m.Infra.ModCommand(
                repository_root=root, rule_id=request.rule_id, projects=("other",)
            ),
        ):
            tm.fail(
                infra.mod(mismatch, progress, prepared=prepared),
                has="prepared mod request does not match the execution request",
            )
            tm.that(guide.read_text(encoding=c.DEFAULT_ENCODING), eq=original)

        tm.ok(infra.mod(request, progress, prepared=prepared))
        tm.that(guide.read_text(encoding=c.DEFAULT_ENCODING), eq="new-marker\n")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_bound_text_catalogue_never_plans_a_member(
        modernizer_workspace_with_projects: Path,
    ) -> None:
        """The singular text owner edits exactly its already elected project."""
        root = modernizer_workspace_with_projects
        member = root / "selected"
        tm.that(member in u.Infra.governed_project_roots(root), eq=True)
        selector = "change-marker"
        for project in u.Infra.governed_project_roots(root):
            catalog = project / c.Infra.CODEMOD_TEXT_RULES_RELPATH
            catalog.parent.mkdir(parents=True, exist_ok=True)
            catalog.write_text(
                "rules:\n  - id: change-marker\n    include: ['guide.md']\n"
                "    find: 'old-marker'\n    replace: 'new-marker'\n",
                encoding=c.DEFAULT_ENCODING,
            )
            (project / "guide.md").write_text(
                "old-marker\n", encoding=c.DEFAULT_ENCODING
            )
        catalog_inputs: list[p.Cli.AtomicFileState] = []
        engine = FlextInfraModTextGateEngine
        tm.ok(engine.load_rules(root, catalogue_inputs=catalog_inputs))
        _report, plans = tm.ok(
            engine.plan(
                root, rule_ids=(selector,), catalogue_inputs=tuple(catalog_inputs)
            )
        )
        tm.that([plan.path for plan in plans], eq=[root / "guide.md"])


__all__: list[str] = ["TestsFlextInfraModSelectionPreflight"]
