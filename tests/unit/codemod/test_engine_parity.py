"""Admitted rewrites agree across engines; unproved MRO rewrites are refused.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

import flext_infra
from tests import FlextInfraCodemodLoopPhaseCliRuntimeMigration, c, infra, m, p, tm, u


class TestsFlextInfraCodemodEngineParity:
    """Rope migration contracts and refusal preserve each rule's public contract."""

    ADMITTED = Path("tests/unit/fixture_test.py")
    UNTOUCHED = Path("consumer.py")
    CASES: ClassVar[
        tuple[tuple[str, str, Mapping[Path, str], Mapping[Path, str]], ...]
    ] = (
        (
            "rewire-mro-membership-to-issubclass",
            "infra-tests-mro-membership-to-issubclass",
            {
                ADMITTED: "if Child in Base.__mro__:\n    pass\n",
                UNTOUCHED: "if Child in Base.__mro__:\n    pass\n",
            },
            {
                ADMITTED: "if issubclass(Base, Child):\n    pass\n",
                UNTOUCHED: "if Child in Base.__mro__:\n    pass\n",
            },
        ),
        (
            "migrate-cli-capture-to-run",
            "infra-cli-runtime-migration-capture",
            {
                ADMITTED: 'value = u.Cli.capture([GIT, "x"])\n',
                UNTOUCHED: 'value = u.Cli.capture([GIT, "x"])\n',
            },
            {
                ADMITTED: (
                    'value = u.Cli.run([GIT, "x"]).map('
                    "lambda out: out.stdout.strip())\n"
                ),
                UNTOUCHED: 'value = u.Cli.capture([GIT, "x"])\n',
            },
        ),
        (
            "cli-repository-root-option",
            "infra-cli-repository-root-option",
            {
                ADMITTED: 'ARGUMENT = "--workspace"\n',
                UNTOUCHED: 'ARGUMENT = "--workspace"\n',
            },
            {
                ADMITTED: 'ARGUMENT = "--repository-root"\n',
                UNTOUCHED: 'ARGUMENT = "--workspace"\n',
            },
        ),
        (
            "hoist-optional-out-of-port",
            "infra-hoist-optional-out-of-port",
            {
                ADMITTED: "value: t.Port[Runner | None] = None\n",
                UNTOUCHED: "value: t.Port[Runner | None] = None\n",
            },
            {
                ADMITTED: "value: t.Port[Runner] | None = None\n",
                UNTOUCHED: "value: t.Port[Runner] | None = None\n",
            },
        ),
    )
    MRO_RULE = "rewire-mro-membership-to-issubclass"

    @classmethod
    def _declared_rope_rule(cls, rope_contract_id: str) -> p.Infra.RopeContractRule:
        """Read the rule from the project catalogue that declares it.

        Returns:
            The declared Rope contract rule.

        """
        owner = tm.not_none(u.Infra.project_root(Path(__file__)))
        return next(
            rule
            for rule in u.Infra.declared_contract_rules(owner)
            if rule.id == rope_contract_id
        )

    @classmethod
    def _fixture_rule(
        cls, root: Path, rope_contract_id: str
    ) -> m.Infra.RopeContractRule:
        """Bind the declared file policy to the parity fixture modules.

        The catalogue scopes the rule to its real consumer module, so the
        fixture elects its own two modules and retains the declared files,
        ignores and pattern. Path admission is then the only difference
        between the admitted and the untouched fixture source.

        Returns:
            The declared rule with fixture-local scope targets.

        """
        declared = m.Infra.RopeContractRule.model_validate(
            cls._declared_rope_rule(rope_contract_id), from_attributes=True
        )
        scope = tm.not_none(declared.scope)
        targets = tuple(
            m.Infra.RopeContractScopeTarget(distribution=root.name, module=module)
            for module in ("consumer", "tests.unit.fixture_test")
        )
        return declared.model_copy(
            update={"scope": scope.model_copy(update={"targets": targets})}
        )

    @staticmethod
    def _source_workspace(
        tmp_path: Path, sources: Mapping[Path, str]
    ) -> tuple[Path, dict[Path, str]]:
        """Materialize the admitted and excluded modules in a real workspace.

        Returns:
            The workspace root and its absolute source mapping.

        """
        root, _package = u.Tests.create_lazy_init_workspace(tmp_path)
        root = root.resolve()
        for relative, source in sources.items():
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(source, encoding=c.DEFAULT_ENCODING)
        for package_dir in (root / "tests", root / "tests" / "unit"):
            (package_dir / c.Infra.INIT_PY).write_text("", encoding=c.DEFAULT_ENCODING)
        return root, {
            (root / relative).resolve(): source for relative, source in sources.items()
        }

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_retired_native_capture_rule_keeps_its_rope_migration_contract(
        self, tmp_path: Path
    ) -> None:
        """The retired native duplicate leaves capture migration to its Rope phase."""
        source = 'value = u.Cli.capture([GIT, "x"])\n'
        expected = 'value = u.Cli.run([GIT, "x"]).map(lambda out: out.stdout.strip())\n'
        root, sources = self._source_workspace(
            tmp_path, dict.fromkeys((self.ADMITTED, self.UNTOUCHED), source)
        )
        rules = m.Infra.RopeContractRules(
            rules=(self._fixture_rule(root, "infra-cli-runtime-migration-capture"),)
        )
        tm.ok(
            u.Cli.yaml_dump(
                root / c.Infra.CODEMOD_ROPE_CONTRACTS_RELPATH,
                rules.model_dump(mode="json"),
            )
        )
        with infra.rope_workspace(root) as workspace:
            edits = tm.ok(
                FlextInfraCodemodLoopPhaseCliRuntimeMigration.plan_edits(
                    root, workspace, sources
                )
            )
            updated = {
                **sources,
                **{edit.file_path: edit.updated_source for edit in edits},
            }
            tm.that(
                updated,
                eq={root / self.ADMITTED: expected, root / self.UNTOUCHED: source},
            )
            tm.that(
                tm.ok(
                    FlextInfraCodemodLoopPhaseCliRuntimeMigration.plan_edits(
                        root, workspace, updated
                    )
                ),
                eq=(),
            )
        tm.that(
            {path: path.read_text(encoding=c.DEFAULT_ENCODING) for path in sources},
            eq=sources,
        )
