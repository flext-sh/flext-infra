"""One ast-grep rule and its Rope contract must produce identical fix bytes.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import ClassVar

import pytest

import flext_infra
from tests import c, config, infra, m, p, tm, u


class TestsFlextInfraCodemodEngineParity:
    """The elected ast-grep rule and its declared Rope contract agree natively."""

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

    @classmethod
    def _rope_outputs(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        root: Path,
        sources: Mapping[Path, str],
        rope_contract_id: str,
    ) -> Mapping[Path, bytes]:
        """Plan the declared Rope contract over every fixture source.

        Returns:
            Every source's planned bytes, changed or not.

        """
        edits = tm.ok(
            u.Infra.plan_contract_rules(
                workspace, sources, (cls._fixture_rule(root, rope_contract_id),)
            )
        )
        updated = dict(sources)
        updated.update({edit.file_path: edit.updated_source for edit in edits})
        return {
            path: source.encode(c.DEFAULT_ENCODING) for path, source in updated.items()
        }

    @classmethod
    def _native_outputs(
        cls, root: Path, sources: Mapping[Path, str], ast_grep_rule_id: str
    ) -> Mapping[Path, bytes]:
        """Apply the packaged ast-grep rule to every fixture source.

        Returns:
            Every source's bytes after the native cascade, changed or not.

        """
        catalog = config.ssot_config_dir().parent / c.Infra.CODEMOD_CONFIG_RELPATH
        rule = next(
            rule
            for rule in tm.ok(u.Infra.codemod_catalog_rules(config.Infra.name, catalog))
            if rule.id == ast_grep_rule_id
        )
        originals: dict[Path, bytes] = {}
        for path, source in sources.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            content = source.encode(c.DEFAULT_ENCODING)
            path.write_bytes(content)
            originals[path] = content
        plan = m.Infra.CodemodRulePlan.model_validate({
            "provider_order": (config.Infra.name,),
            "rules": (rule,),
            "rulesets": (
                m.Infra.CodemodRuleset(
                    provider=config.Infra.name,
                    config=catalog,
                    rule_ids=(rule.id,),
                    fixable_rule_ids=(rule.id,),
                ),
            ),
            "project_rule_ids": {root.absolute(): (rule.id,)},
        })
        changed = u.Infra.native_cascade(root, plan, originals)
        return {path: changed.get(path, content) for path, content in originals.items()}

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @pytest.mark.parametrize(
        ("ast_grep_rule_id", "rope_contract_id", "sources", "expected"),
        tuple(CASES),
        ids=tuple(case[0] for case in CASES),
    )
    def test_declared_rule_rewrites_identically_in_both_engines(
        self,
        tmp_path: Path,
        ast_grep_rule_id: str,
        rope_contract_id: str,
        sources: Mapping[Path, str],
        expected: Mapping[Path, str],
    ) -> None:
        """Both engines emit exactly the expected bytes for every path."""
        root, _package = u.Tests.create_lazy_init_workspace(tmp_path)
        root = root.resolve()
        for relative, source in sources.items():
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(source, encoding=c.DEFAULT_ENCODING)
        for package_dir in (root / "tests", root / "tests" / "unit"):
            (package_dir / c.Infra.INIT_PY).write_text("", encoding=c.DEFAULT_ENCODING)
        absolute_sources = {
            (root / relative).resolve(): source for relative, source in sources.items()
        }
        native_root = (tmp_path / "native").resolve()
        native = self._native_outputs(
            native_root,
            {native_root / relative: source for relative, source in sources.items()},
            ast_grep_rule_id,
        )
        with infra.rope_workspace(root) as workspace:
            rope = self._rope_outputs(
                workspace, root, absolute_sources, rope_contract_id
            )
        tm.that(
            {
                path.relative_to(native_root): content
                for path, content in native.items()
            },
            eq={path.relative_to(root): content for path, content in rope.items()},
        )
        outputs = {path.relative_to(root): content for path, content in rope.items()}
        tm.that(
            outputs,
            eq={
                path: source.encode(c.DEFAULT_ENCODING)
                for path, source in expected.items()
            },
        )
