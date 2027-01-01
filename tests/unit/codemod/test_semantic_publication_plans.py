"""Real public semantic file-plan publication, identity and rejection contracts.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from functools import partial
from pathlib import Path

from tests import (
    FlextInfraCliModProgress,
    FlextInfraCodemodSemanticApply,
    FlextInfraTestRunner,
    FlextInfraTransformersSemantic,
    c,
    infra,
    m,
    p,
    r,
    t,
    tm,
    u,
)

pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraSemanticPublicationPlans:
    """Admit complete semantic file plans and refuse stale or foreign identity."""

    @staticmethod
    def _plans(
        root: Path,
        names: t.StrTuple = ("first.py", "second.py"),
    ) -> tuple[p.Infra.SemanticFilePlan, ...]:
        plans: list[p.Infra.SemanticFilePlan] = []
        for name in names:
            path = root / name
            u.Cli.atomic_write_text_file(path, 'value = "before"\n').unwrap()
            before = u.Cli.atomic_read_binary_file_state(path, required=True).unwrap()
            plans.append(
                m.Infra.SemanticFilePlan.model_validate({
                    "project": (root),
                    "path": (path),
                    "before": (before),
                    "desired_content": (b'value = "after"\n'),
                    "desired_mode": (before.mode),
                    "changes": (("publication contract",)),
                }),
            )
        return tuple(plans)

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("linked", [False, True])
    def test_changed_middle_identity_rejects_before_other_publications(
        self,
        mod_workspace: Path,
        *,
        linked: bool,
    ) -> None:
        """A changed middle-plan identity rejects the batch before any publication.

        The identity change is either a replaced file or a link.

        """
        u.Tests.run_native_callable(
            self._scenario_middle_identity,
            mod_workspace,
            linked=linked,
        )

    @staticmethod
    def _scenario_middle_identity(mod_workspace: Path, *, linked: bool) -> None:
        """Complete admission rejects stale identity before any file is changed."""
        first, second, third = TestsFlextInfraSemanticPublicationPlans._plans(
            mod_workspace,
            ("first.py", "second.py", "third.py"),
        )
        if linked:
            actual = second.path.with_suffix(".actual")
            second.path.rename(actual)
            second.path.symlink_to(actual)
        else:
            u.Cli.atomic_write_text_file(second.path, 'value = "concurrent"\n').unwrap()
        observed = second.path.read_bytes()
        tm.fail(
            FlextInfraTransformersSemantic.publish_semantic_file_plans(
                (first, second, third),
                repository_root=mod_workspace,
            ),
        )
        tm.that(first.path.read_bytes(), eq=first.before.content)
        tm.that(third.path.read_bytes(), eq=third.before.content)
        tm.that(second.path.read_bytes(), eq=observed)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_semantic_publication_changes_authored_initializer(
        self,
        mod_workspace: Path,
    ) -> None:
        """An explicit semantic plan changes an authored initializer."""
        u.Tests.run_native_callable(self._scenario_authored_initializer, mod_workspace)

    @staticmethod
    def _scenario_authored_initializer(mod_workspace: Path) -> None:
        """An explicit semantic plan owns its authored initializer transformation."""
        package = mod_workspace / c.Infra.DEFAULT_SRC_DIR / mod_workspace.name
        initializer = package / c.Infra.INIT_PY
        source = 'VALUE = "before"\n__all__ = ("VALUE",)\n'
        initializer.write_text(source, encoding="utf-8")
        before = tm.ok(
            u.Cli.atomic_read_binary_file_state(initializer, required=True),
        )
        plan = m.Infra.SemanticFilePlan.model_validate({
            "project": (mod_workspace),
            "path": (initializer),
            "before": (before),
            "desired_content": (source.replace('"before"', '"after"').encode()),
            "desired_mode": (before.mode),
        })
        published = tm.ok(
            FlextInfraTransformersSemantic.publish_semantic_file_plans(
                (plan,),
                repository_root=mod_workspace,
            ),
        )
        tm.that(published, eq=(initializer,))
        consumer = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-c",
                    f"from {mod_workspace.name} import VALUE; assert VALUE == 'after'",
                ),
                m.Cli.RunRequest(
                    cwd=mod_workspace,
                    env={
                        c.Infra.ORCHESTRATOR_ENV_PYTHONPATH: str(package.parent),
                    },
                ),
            ),
        )
        tm.ok(u.Cli.process_succeeded(consumer.outcome))

    @FlextInfraTestRunner.nodes.mark.slow
    def test_generated_later_plan_rejects_authored_earlier_plan(
        self,
        mod_workspace: Path,
    ) -> None:
        """A generated later plan rejects an authored earlier plan."""
        u.Tests.run_native_callable(self._scenario_generated_plan, mod_workspace)

    @staticmethod
    def _scenario_generated_plan(mod_workspace: Path) -> None:
        """Test generated later plan rejects authored earlier plan."""
        first, second = TestsFlextInfraSemanticPublicationPlans._plans(mod_workspace)
        u.Cli.atomic_write_text_file(
            second.path,
            f'{c.Infra.AUTOGEN_HEADER}\nvalue = "before"\n',
        ).unwrap()
        generated = second.model_copy(
            update={
                "before": u.Cli.atomic_read_binary_file_state(
                    second.path,
                    required=True,
                ).unwrap(),
            },
        )
        tm.fail(
            FlextInfraTransformersSemantic.publish_semantic_file_plans(
                (first, generated),
                repository_root=mod_workspace,
            ),
            has="canonical generator repair",
        )
        tm.that(first.path.read_bytes(), eq=first.before.content)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_none_content_preserves_the_file(self, mod_workspace: Path) -> None:
        """A plan with no desired content or mode preserves the file."""
        u.Tests.run_native_callable(self._scenario_none_content, mod_workspace)

    @staticmethod
    def _scenario_none_content(mod_workspace: Path) -> None:
        """Test none content preserves the file."""
        first, _ = TestsFlextInfraSemanticPublicationPlans._plans(mod_workspace)
        noop = first.model_copy(update={"desired_content": None, "desired_mode": None})
        tm.that(
            tm.ok(
                FlextInfraTransformersSemantic.publish_semantic_file_plans(
                    (noop,),
                    repository_root=mod_workspace,
                ),
            ),
            eq=(),
        )
        tm.that(first.path.read_bytes(), eq=first.before.content)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_real_formatter_rejects_later_source_before_any_publication(
        self,
        mod_workspace: Path,
    ) -> None:
        """A later source rejected by the real formatter stops the whole batch.

        No file is published.

        """
        u.Tests.run_native_callable(self._scenario_formatter_rejection, mod_workspace)

    @staticmethod
    def _scenario_formatter_rejection(mod_workspace: Path) -> None:
        """Test real formatter rejects later source before any publication."""
        plans = TestsFlextInfraSemanticPublicationPlans._plans(mod_workspace)
        edits = tuple(
            m.Infra.SemanticMigrationEdit(
                file_path=plan.path,
                original_source=plan.path.read_text(),
                updated_source='value="after"\n' if index == 0 else "value = (\n",
                changes=("formatter preflight",),
            )
            for index, plan in enumerate(plans)
        )
        with FlextInfraTestRunner.nodes.raises(SyntaxError):
            FlextInfraCodemodSemanticApply.publish_planned_edits(mod_workspace, edits)
        for plan in plans:
            tm.that(plan.path.read_bytes(), eq=plan.before.content)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_real_semantic_caller_commits_normalized_source_idempotently(
        self,
        mod_workspace: Path,
    ) -> None:
        """The real semantic caller commits normalized source idempotently.

        A repeat changes nothing further.

        """
        u.Tests.run_native_callable(self._scenario_normalized_caller, mod_workspace)

    @staticmethod
    def _scenario_normalized_caller(mod_workspace: Path) -> None:
        """Test real semantic caller commits normalized source idempotently."""
        first, _ = TestsFlextInfraSemanticPublicationPlans._plans(mod_workspace)
        edit = m.Infra.SemanticMigrationEdit(
            file_path=first.path,
            original_source=first.path.read_text(),
            updated_source='value="after"\n',
            changes=("semantic normalization",),
        )
        tm.ok(
            FlextInfraCodemodSemanticApply.publish_planned_edits(
                mod_workspace,
                (edit,),
            )
        )
        published = first.path.read_text()
        tm.that(published, has="after")
        tm.that(published, lacks="before")
        repeated = edit.model_copy(
            update={"original_source": published, "updated_source": published},
        )
        tm.ok(
            FlextInfraCodemodSemanticApply.publish_planned_edits(
                mod_workspace,
                (repeated,),
            )
        )
        tm.that(first.path.read_text(), eq=published)

    @staticmethod
    def _creation(mod_workspace: Path) -> p.Infra.SemanticMigrationEdit:
        """Declare one new module beside the fixture plans (absent before).

        Returns:
            The creation edit whose original source is ``None``.

        """
        first, _ = TestsFlextInfraSemanticPublicationPlans._plans(mod_workspace)
        return m.Infra.SemanticMigrationEdit(
            file_path=first.path.with_name("created_family.py"),
            original_source=None,
            updated_source='value = "created"\n',
            changes=("semantic creation",),
        )

    @FlextInfraTestRunner.nodes.mark.slow
    def test_creation_publishes_an_absent_destination(
        self,
        mod_workspace: Path,
    ) -> None:
        """A ``None`` original creates the module when its destination is absent."""
        edit = self._creation(mod_workspace)
        tm.ok(
            FlextInfraCodemodSemanticApply.publish_planned_edits(mod_workspace, (edit,))
        )
        tm.that(edit.file_path.read_text(), has='value = "created"')

    @FlextInfraTestRunner.nodes.mark.slow
    def test_creation_refuses_an_existing_destination(
        self,
        mod_workspace: Path,
    ) -> None:
        """A destination that already exists at publish fails and stays intact."""
        edit = self._creation(mod_workspace)
        edit.file_path.write_text('value = "foreign"\n', encoding=c.DEFAULT_ENCODING)
        tm.fail(
            FlextInfraCodemodSemanticApply.publish_planned_edits(
                mod_workspace, (edit,)
            ),
            has=str(edit.file_path),
        )
        tm.that(edit.file_path.read_text(), eq='value = "foreign"\n')

    @FlextInfraTestRunner.nodes.mark.slow
    def test_creation_refuses_a_destination_created_concurrently(
        self,
        mod_workspace: Path,
    ) -> None:
        """A destination created after the absent snapshot never gets overwritten."""
        edit = self._creation(mod_workspace)
        tm.fail(
            FlextInfraCodemodSemanticApply.publish_planned_edits(
                mod_workspace,
                (edit,),
                validator=partial(self._concurrent_creator, edit.file_path),
            ),
            has=edit.file_path.name,
        )
        tm.that(edit.file_path.read_text(), eq='value = "concurrent"\n')

    @staticmethod
    def test_batch_without_edits_honours_its_validator(tmp_path: Path) -> None:
        """A verdict over an unchanged tree binds exactly like one over an edit."""
        publish = partial(
            FlextInfraCodemodSemanticApply.publish_planned_edits, tmp_path, ()
        )

        tm.fail(
            publish(validator=lambda _root: r[bool].ok(value=False)),
            has="acceptance rejected",
        )
        tm.fail(publish(validator=lambda _root: r[bool].fail("broken")), has="broken")
        tm.that(
            tm.ok(publish(validator=lambda _root: r[bool].ok(value=True))), eq=False
        )

    @staticmethod
    def test_selected_rule_without_edits_still_imports_the_package(
        mod_workspace: Path,
    ) -> None:
        """A rule with nothing to rewrite refuses a package that cannot be imported."""
        request = m.Infra.ModCommand(
            repository_root=mod_workspace, rule_id="result-failure-rebind"
        )
        tm.ok(infra.mod(request, FlextInfraCliModProgress()))
        package = next((mod_workspace / c.Infra.DEFAULT_SRC_DIR).iterdir())
        initializer = package / c.Infra.INIT_PY
        source = (
            initializer.read_text(encoding=c.DEFAULT_ENCODING)
            + "\nimport absent_dependency\n"
        )
        initializer.write_text(source, encoding=c.DEFAULT_ENCODING)

        tm.fail(infra.mod(request, FlextInfraCliModProgress()), has="absent_dependency")
        tm.that(initializer.read_text(encoding=c.DEFAULT_ENCODING), eq=source)

    @staticmethod
    def _concurrent_creator(destination: Path, _candidate_root: Path) -> p.Result[bool]:
        """Create the live destination while the candidate is being accepted.

        Returns:
            Acceptance of the candidate, after the concurrent creation.

        """
        destination.write_text('value = "concurrent"\n', encoding=c.DEFAULT_ENCODING)
        return r[bool].ok(value=True)
