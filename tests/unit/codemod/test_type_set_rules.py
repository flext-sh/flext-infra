"""Generated type-set rules rewire inline isinstance sets to their constants.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from tests import c, m, tm, u


class TestsFlextInfraCodemodTypeSetRules:
    """Each tuple-of-classes constant rewrites its exact inline set natively."""

    @staticmethod
    def _apply(project: Path, catalog: Path, source: Path) -> None:
        """Stage the project's type-set rules natively and apply them twice."""
        tm.ok(
            u.Cli.yaml_dump(
                catalog / "sgconfig.yml",
                {"ruleDirs": ["rules"], "utilDirs": ["utils"]},
            )
        )
        (catalog / "utils").mkdir(parents=True, exist_ok=True)
        with u.Infra.codemod_workspace_snapshot(project) as snapshot:
            documents = u.Infra.codemod_type_set_rules(snapshot, project)
        for identity, document in documents.items():
            tm.ok(u.Cli.yaml_dump(catalog / "rules" / f"{identity}.yml", document))
        for _pass in range(2):
            tm.ok(
                u.Cli.run(
                    [
                        c.Infra.SG,
                        "scan",
                        "-c",
                        str(catalog / "sgconfig.yml"),
                        "--update-all",
                        str(source),
                    ],
                    m.Cli.RunRequest(),
                ).map(lambda output: output.stdout.strip())
            )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_every_spelling_of_a_declared_set_reads_its_constant(
        tmp_path: Path, infra_project_root: Path
    ) -> None:
        """Stdlib, union and tuple spellings become the constant.

        A heavy capability's set belongs to its own lazy entry, outside the
        constants facade (FLEXT ADR-018): the facade elects no such set, so
        its spelling stays as written.
        """
        source = tmp_path / "consumer.py"
        heavy = (
            "b = isinstance(node, (FlextInfraSyntaxTree.nodes.FunctionDef,"
            " FlextInfraSyntaxTree.nodes.ClassDef))"
        )
        source.write_text(
            "import ast\n\n"
            "a = isinstance(node, ast.AsyncFunctionDef | ast.FunctionDef)\n"
            f"{heavy}\n",
            encoding=c.DEFAULT_ENCODING,
        )
        TestsFlextInfraCodemodTypeSetRules._apply(
            infra_project_root, tmp_path / "catalog", source
        )
        rewritten = source.read_text(encoding=c.DEFAULT_ENCODING)
        tm.that(rewritten, has="a = isinstance(node, c.Infra.AST_FUNCTION_TYPES)")
        tm.that(rewritten, has=heavy)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_a_set_no_constant_declares_and_the_constants_family_stay(
        tmp_path: Path, infra_project_root: Path
    ) -> None:
        """A partial or larger set, and any constants module, are left unchanged."""
        partial = (
            "import ast\n\n"
            "a = isinstance(node, ast.FunctionDef | ast.Module)\n"
            "b = isinstance(node, (ast.Lambda, ast.Module, ast.FunctionDef))\n"
        )
        declaring = (
            "import ast\n\nX = isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef)\n"
        )
        consumer = tmp_path / "consumer.py"
        consumer.write_text(partial, encoding=c.DEFAULT_ENCODING)
        constants = tmp_path / "constants.py"
        constants.write_text(declaring, encoding=c.DEFAULT_ENCODING)
        for source in (consumer, constants):
            TestsFlextInfraCodemodTypeSetRules._apply(
                infra_project_root, tmp_path / f"catalog-{source.stem}", source
            )
        tm.that(consumer.read_text(encoding=c.DEFAULT_ENCODING), eq=partial)
        tm.that(constants.read_text(encoding=c.DEFAULT_ENCODING), eq=declaring)
