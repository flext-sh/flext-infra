"""Lint fix recipes repair the findings Ruff reports without a fix.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Final

import flext_infra
from flext_infra import config
from tests import c, m, tm, u

LINE_LIMIT: Final[int] = u.Infra.native_tool_setting(
    config.Infra.tooling, "ruff", "line-length", int
)


class TestsFlextInfraLintRecipes:
    """Each recipe derives its repair from the source the finding points at."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "code",
        [
            code
            for code, recipe in (
                config.Infra.tooling.tools.ruff.lint.fix_recipes.items()
            )
            if recipe
            in {
                c.Infra.LintFixRecipe.NORMALIZE_IMPORTS,
                c.Infra.LintFixRecipe.WRAP_LONG_LINE,
            }
        ],
    )
    def test_gate_owned_recipe_requires_its_runtime_owner(
        code: str,
    ) -> None:
        """Reject a whole-module recipe instead of silently returning its input."""
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match=code
        ) as failure:
            TestsFlextInfraLintRecipes._apply(
                "import os\n",
                (code, 1, "A gate-owned repair is required"),
            )
        tm.that(str(failure.value), has=code)

    @staticmethod
    def _apply(
        source: str,
        *issues: tuple[str, int, str],
        path: Path = Path("sample.py"),
    ) -> str:
        recipes = config.Infra.tooling.tools.ruff.lint.fix_recipes
        findings = tuple(
            m.Infra.Issue(
                file=str(path),
                line=line,
                column=1,
                code=code,
                message=message,
            )
            for code, line, message in issues
        )
        hooks = u.Infra.overridden_findings(
            source,
            findings,
            path=path,
            recipes=recipes,
            overridden=u.Infra.overridden_methods((source,)),
        )
        return u.Infra.apply_lint_recipes(
            source,
            tuple(finding for finding in findings if finding not in hooks),
            path=path,
            recipes=recipes,
        )

    def test_returns_section_takes_the_summary_object(self) -> None:
        """Test returns section takes the summary object."""
        source = (
            "def name_of(path: str) -> str:\n"
            '    """Return the module name for a file."""\n'
            "    return path\n"
        )

        repaired = self._apply(
            source,
            ("docstring-missing-returns", 2, "`return` is not documented"),
        )

        tm.that(
            repaired,
            eq=(
                "def name_of(path: str) -> str:\n"
                '    """Return the module name for a file.\n'
                "\n"
                "    Returns:\n"
                "        The module name for a file.\n"
                '    """\n'
                "    return path\n"
            ),
        )

    def test_raises_section_states_the_message_condition(self) -> None:
        """Test raises section states the message condition."""
        source = (
            "def load(path: str) -> str:\n"
            '    """Load one source."""\n'
            "    if not path:\n"
            '        msg = f"source path is empty: {path}"\n'
            "        raise ValueError(msg)\n"
            "    return path\n"
        )

        repaired = self._apply(
            source,
            ("docstring-missing-returns", 2, "`return` is not documented"),
            (
                "docstring-missing-exception",
                5,
                "Raised exception `ValueError` missing from docstring",
            ),
        )

        tm.that(
            repaired,
            eq=(
                "def load(path: str) -> str:\n"
                '    """Load one source.\n'
                "\n"
                "    Returns:\n"
                "        The resulting ``str``.\n"
                "\n"
                "    Raises:\n"
                "        ValueError: If source path is empty.\n"
                '    """\n'
                "    if not path:\n"
                '        msg = f"source path is empty: {path}"\n'
                "        raise ValueError(msg)\n"
                "    return path\n"
            ),
        )

    def test_extraneous_raises_leaves_only_its_own_entry(self) -> None:
        """An exception the body no longer raises loses only its Raises entry."""
        source = (
            "def load(path: str) -> str:\n"
            '    """Load one source.\n'
            "\n"
            "    Raises:\n"
            "        AssertionError: If ``not path``.\n"
            "        ValueError: If source path is empty.\n"
            '    """\n'
            "    if not path:\n"
            '        raise ValueError("source path is empty")\n'
            "    return path\n"
        )

        repaired = self._apply(
            source,
            (
                "docstring-extraneous-exception",
                2,
                "Raised exception is not explicitly raised: `AssertionError`",
            ),
        )

        tm.that(
            repaired,
            eq=source.replace("        AssertionError: If ``not path``.\n", ""),
        )

    def test_extraneous_raises_drops_the_emptied_section(self) -> None:
        """The last removed entry takes its header and separator with it."""
        source = (
            "def check(value: int) -> None:\n"
            '    """Check one value.\n'
            "\n"
            "    Raises:\n"
            "        AssertionError: If ``not (value > 0)``; or if the value\n"
            "            is unbounded.\n"
            "\n"
            '    """\n'
            "    tm.that(value > 0, truth=True)\n"
        )

        repaired = self._apply(
            source,
            (
                "docstring-extraneous-exception",
                2,
                "Raised exception is not explicitly raised: `AssertionError`",
            ),
        )

        tm.that(
            repaired,
            eq=(
                "def check(value: int) -> None:\n"
                '    """Check one value."""\n'
                "    tm.that(value > 0, truth=True)\n"
            ),
        )

    def test_extraneous_raises_keeps_the_following_section(self) -> None:
        """An emptied section before another keeps one separator between them."""
        source = (
            "def name_of(path: str) -> str:\n"
            '    """Return the module name for a file.\n'
            "\n"
            "    Raises:\n"
            "        AssertionError: If ``not path``.\n"
            "\n"
            "    Returns:\n"
            "        The module name for a file.\n"
            '    """\n'
            "    return path\n"
        )

        repaired = self._apply(
            source,
            (
                "docstring-extraneous-exception",
                2,
                "Raised exception is not explicitly raised: `AssertionError`",
            ),
        )

        tm.that(
            repaired,
            eq=(
                "def name_of(path: str) -> str:\n"
                '    """Return the module name for a file.\n'
                "\n"
                "    Returns:\n"
                "        The module name for a file.\n"
                '    """\n'
                "    return path\n"
            ),
        )

    def test_raises_condition_with_quotes_keeps_the_literal_intact(self) -> None:
        """A derived condition holding triple quotes stays inside the docstring."""
        source = (
            "def literal(body: str) -> str:\n"
            '    """Return the literal."""\n'
            '    if not body.startswith(\'"""\'):\n'
            '        msg = f"{body} is not a literal"\n'
            "        raise ValueError(msg)\n"
            "    return body\n"
        )

        repaired = self._apply(
            source,
            ("docstring-missing-returns", 2, "`return` is not documented"),
            (
                "docstring-missing-exception",
                5,
                "Raised exception `ValueError` missing from docstring",
            ),
        )

        function = tm.instance(ast.parse(repaired).body[0], ast.FunctionDef)
        tm.that(
            ast.get_docstring(function) or "",
            has='ValueError: If ``not body.startswith(\'"""\')``.',
        )

    def test_raises_condition_drops_the_opener_its_placeholder_left(self) -> None:
        """A message prefix cut at a placeholder keeps no dangling bracket."""
        source = (
            "def select(code: int) -> int:\n"
            '    """Select one outcome."""\n'
            "    if code:\n"
            '        msg = f"selection failed ({code}): rejected"\n'
            "        raise RuntimeError(msg)\n"
            "    return code\n"
        )

        repaired = self._apply(
            source,
            ("docstring-missing-returns", 2, "`return` is not documented"),
            (
                "docstring-missing-exception",
                5,
                "Raised exception `RuntimeError` missing from docstring",
            ),
        )

        function = tm.instance(ast.parse(repaired).body[0], ast.FunctionDef)
        docstring = ast.get_docstring(function) or ""
        tm.that(docstring, has="RuntimeError: If selection failed.")
        tm.that(docstring, lacks="failed (")

    def test_summary_docstring_derives_from_the_name(self) -> None:
        """Test summary docstring derives from the name."""
        source = (
            "class TestsSample:\n"
            "    def test_reads_the_lock(self) -> None:\n"
            "        assert self\n"
        )

        repaired = self._apply(
            source,
            ("undocumented-public-class", 1, "Missing docstring in public class"),
            ("undocumented-public-method", 2, "Missing docstring in public method"),
        )

        tm.that(
            repaired,
            eq=(
                "class TestsSample:\n"
                '    """Tests for ``Sample``."""\n'
                "    def test_reads_the_lock(self) -> None:\n"
                '        """Test reads the lock."""\n'
                "        assert self\n"
            ),
        )

        long_source = (
            "class TestsSample:\n"
            "    def test_fonte_incompleta_perde_para_a_completa_e_cruzamento_sem_"
            "regra_interrompe(\n"
            "        self,\n"
            "    ) -> None:\n"
            "        assert self\n"
        )
        long_repaired = self._apply(
            long_source,
            (
                "undocumented-public-method",
                2,
                "Missing docstring in public method",
            ),
        )
        tm.that(
            max(len(line) for line in long_repaired.splitlines()) <= LINE_LIMIT,
            truth=True,
        )
        tm.that(long_repaired, has='"""Test fonte incompleta')

    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("source", "findings", "expected"),
        [
            flext_infra.FlextInfraTestRunner.nodes.param(
                "class Sample:\n"
                '    """Define the sample."""\n'
                "\n"
                "    def __call__(self) -> int: ...\n",
                (
                    (
                        "undocumented-public-method",
                        4,
                        "Missing docstring in public method",
                    ),
                ),
                "class Sample:\n"
                '    """Define the sample."""\n'
                "\n"
                "    def __call__(self) -> int:\n"
                '        """Provide ``__call__``."""\n'
                "        ...\n",
                id="inline-protocol-suite",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "class Sample:\n"
                "    def __call__[T](\n"
                "        self,\n"
                "        operation: Callable[[], T],\n"
                "    ) -> T: ...\n",
                (
                    (
                        "undocumented-public-method",
                        2,
                        "Missing docstring in public method",
                    ),
                ),
                "class Sample:\n"
                "    def __call__[T](\n"
                "        self,\n"
                "        operation: Callable[[], T],\n"
                "    ) -> T:\n"
                '        """Provide ``__call__``."""\n'
                "        ...\n",
                id="wrapped-generic-signature",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "class Sample:\n    def __call__(self) -> int: ...\n",
                (
                    (
                        "undocumented-public-class",
                        1,
                        "Missing docstring in public class",
                    ),
                    (
                        "undocumented-public-method",
                        2,
                        "Missing docstring in public method",
                    ),
                ),
                "class Sample:\n"
                '    """Define ``Sample``."""\n'
                "    def __call__(self) -> int:\n"
                '        """Provide ``__call__``."""\n'
                "        ...\n",
                id="class-and-inline-suite",
            ),
        ],
    )
    def test_summary_docstring_expands_declaration_suites(
        self,
        source: str,
        findings: tuple[tuple[str, int, str], ...],
        expected: str,
    ) -> None:
        """Summaries preserve inline suites, generic signatures and class structure."""
        repaired = self._apply(source, *findings)
        tm.that(repaired, eq=expected)
        ast.parse(repaired)

    def test_copyright_notice_follows_the_module_summary(
        self,
        tmp_path: Path,
    ) -> None:
        """The notice is signed by the author the owning manifest declares."""
        self._write_manifest(
            tmp_path,
            license_id=u.Tests.project_spec("sample").license,
        )
        module = tmp_path / "sample.py"

        repaired = self._apply(
            '"""Sample module."""\n\nVALUE = 1\n',
            ("missing-copyright-notice", 1, "Missing copyright notice"),
            path=module,
        )

        notice = u.Infra.copyright_notice(tmp_path, module=module)
        sibling = u.Infra.copyright_notice(tmp_path, module=tmp_path / "other.py")
        tm.that(notice, has="Sample Author")
        tm.that(notice, has="\nsample\nSPDX-License-Identifier:")
        tm.that(sibling, has="\nother\nSPDX-License-Identifier:")
        tm.that(repaired, eq=f'"""Sample module.\n\n{notice}\n"""\n\nVALUE = 1\n')

    @staticmethod
    def _write_manifest(
        root: Path,
        *,
        license_id: str | None,
        author: str = "Sample Author",
    ) -> None:
        """Write a PEP 621 manifest declaring one author and, optionally, a license."""
        u.Tests.git_bootstrap(root, ("init", "-b", c.Infra.GIT_MAIN))
        license_line = "" if license_id is None else f'license = "{license_id}"\n'
        (root / c.PYPROJECT_FILENAME).write_text(
            '[project]\nname = "sample"\nversion = "1.0.0"\n'
            f"{license_line}"
            f'authors = [{{ name = "{author}" }}]\n',
            encoding="utf-8",
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "license_id",
        config.Infra.codegen.scaffold.project.supported_licenses,
    )
    def test_copyright_notice_signs_with_the_declared_project(
        tmp_path: Path,
        license_id: str,
    ) -> None:
        """The repository's codegen project declaration owns holder, license, year.

        The manifest names another author and a license outside the supported
        set: neither reaches the notice once the repository declares its project.
        """
        TestsFlextInfraLintRecipes._write_manifest(
            tmp_path,
            license_id="LicenseRef-Manifest-Only",
            author="Manifest Author",
        )
        declared = u.Tests.project_spec("sample").model_copy(
            update={
                "license": license_id,
                "author_name": "Declared Holder",
                "year": config.Infra.codegen.scaffold.project.copyright_year + 1,
            },
        )
        directory = tmp_path / c.CONFIG_DIR_NAME
        directory.mkdir()
        tm.ok(
            u.Cli.yaml_dump(
                directory / c.Infra.CODEGEN_CONFIG_FILENAME,
                {
                    "Infra": {
                        "codegen": {
                            "repository": {
                                "project": declared.model_dump(
                                    mode="json",
                                    exclude_none=True,
                                ),
                            },
                        },
                    },
                },
            ),
        )

        notice = u.Infra.copyright_notice(tmp_path)

        tm.that(
            notice,
            eq=(
                f"Copyright (c) {declared.year} {declared.author_name}. "
                "All rights reserved.\n"
                f"SPDX-License-Identifier: {declared.license}"
            ),
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "license_id",
        config.Infra.codegen.scaffold.project.supported_licenses,
    )
    def test_copyright_notice_of_an_undeclared_project_reads_its_manifest(
        tmp_path: Path,
        license_id: str,
    ) -> None:
        """Without a codegen project the PEP 621 author and license sign it."""
        TestsFlextInfraLintRecipes._write_manifest(tmp_path, license_id=license_id)

        notice = u.Infra.copyright_notice(tmp_path)

        tm.that(
            notice,
            eq=(
                f"Copyright (c) {config.Infra.codegen.scaffold.project.copyright_year}"
                " Sample Author. All rights reserved.\n"
                f"SPDX-License-Identifier: {license_id}"
            ),
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("license_id", "cause"),
        [
            ("LicenseRef-Unsupported", "unsupported scaffold license"),
            (None, "declares no SPDX project.license"),
        ],
    )
    def test_copyright_notice_rejects_an_undeclared_or_unsupported_license(
        tmp_path: Path,
        license_id: str | None,
        cause: str,
    ) -> None:
        """No supported license is picked for a project that declares none."""
        TestsFlextInfraLintRecipes._write_manifest(tmp_path, license_id=license_id)

        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match=cause
        ) as failure:
            u.Infra.copyright_notice(tmp_path)

        tm.that(str(failure.value), has=cause)

    def test_a_module_without_a_copyright_finding_needs_no_author(
        self,
        tmp_path: Path,
    ) -> None:
        """Other recipes repair a project whose manifest declares no author."""
        (tmp_path / c.PYPROJECT_FILENAME).write_text(
            '[project]\nname = "sample"\nversion = "1.0.0"\n',
            encoding="utf-8",
        )
        source = (
            "def name_of(path: str) -> str:\n"
            '    """Return the module name for a file."""\n'
            "    return path\n"
        )

        repaired = self._apply(
            source,
            ("docstring-missing-returns", 2, "`return` is not documented"),
            path=tmp_path / "sample.py",
        )

        tm.that(repaired, has="    Returns:\n")

    @staticmethod
    def _unused_receiver(source: str, *names: str) -> str:
        """Apply the static-method recipe to each named method as Ruff reports it.

        Returns:
            The repaired source.

        """
        tree = ast.parse(source)
        lines = {
            node.name: node.lineno
            for node in ast.walk(tree)
            if isinstance(node, c.Infra.AST_FUNCTION_TYPES)
        }
        return TestsFlextInfraLintRecipes._apply(
            source,
            *(
                (
                    "no-self-use",
                    lines[name],
                    (
                        f"Method `{name}` could be a function, class method, "
                        "or static method"
                    ),
                )
                for name in names
            ),
        )

    @staticmethod
    def test_static_method_keeps_every_body_byte() -> None:
        """Only the receiver and the decorator list change; the body is verbatim."""
        source = (
            "class TestsSample:\n"
            '    @pytest.mark.parametrize("value", [1, 2])\n'
            "    def test_value(self, value: int) -> None:\n"
            "        # a comment stays\n"
            "\n"
            '        text = "  spaced  "\n'
            "        assert value, text\n"
            "\n"
            "    def keyword(self, *, flag: bool) -> bool:\n"
            "        return flag\n"
            "\n"
            "    class Inner:\n"
            "        async def coro(self, /, value: int) -> int:\n"
            "            return value\n"
        )

        repaired = TestsFlextInfraLintRecipes._unused_receiver(
            source,
            "test_value",
            "keyword",
            "coro",
        )

        tm.that(
            repaired,
            eq=(
                "class TestsSample:\n"
                "    @staticmethod\n"
                '    @pytest.mark.parametrize("value", [1, 2])\n'
                "    def test_value(value: int) -> None:\n"
                "        # a comment stays\n"
                "\n"
                '        text = "  spaced  "\n'
                "        assert value, text\n"
                "\n"
                "    @staticmethod\n"
                "    def keyword(*, flag: bool) -> bool:\n"
                "        return flag\n"
                "\n"
                "    class Inner:\n"
                "        @staticmethod\n"
                "        async def coro(value: int) -> int:\n"
                "            return value\n"
            ),
        )

    @staticmethod
    def test_static_method_collapses_a_sole_receiver() -> None:
        """A receiver that was the only parameter leaves empty parentheses."""
        source = (
            "class TestsSample:\n"
            "    def test_sole(\n"
            "        self,\n"
            "    ) -> None:\n"
            "        assert True\n"
        )

        repaired = TestsFlextInfraLintRecipes._unused_receiver(source, "test_sole")

        tm.that(
            repaired,
            eq=(
                "class TestsSample:\n"
                "    @staticmethod\n"
                "    def test_sole() -> None:\n"
                "        assert True\n"
            ),
        )

    @staticmethod
    def test_static_method_refuses_a_comment_beside_the_receiver() -> None:
        """A comment the removal would drop stops the recipe with nothing written."""
        source = (
            "class TestsSample:\n"
            "    def test_note(\n"
            "        self,  # the receiver\n"
            "        value: int,\n"
            "    ) -> None:\n"
            "        assert value\n"
        )

        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="comment or continuation"
        ):
            TestsFlextInfraLintRecipes._unused_receiver(source, "test_note")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("source", "line", "method"),
        [
            flext_infra.FlextInfraTestRunner.nodes.param(
                "class Base:\n"
                "    def hook(self) -> int:\n"
                "        return 1\n"
                "\n"
                "\n"
                "class Child(Base):\n"
                "    def hook(self) -> int:\n"
                "        return id(self)\n",
                2,
                "hook",
                id="overridden-base-hook",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "class Base:\n"
                "    def hook(self) -> int:\n"
                "        return id(self)\n"
                "\n"
                "\n"
                "class Child(Base):\n"
                "    def hook(self) -> int:\n"
                "        return 1\n",
                7,
                "hook",
                id="parent-method-override",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "class Sample(Base):\n"
                "    def run(self) -> int:\n"
                "        return super().run() + 1\n",
                2,
                "run",
                id="implicit-super-receiver",
            ),
        ],
    )
    def test_static_method_retains_receiver_contracts(
        source: str,
        line: int,
        method: str,
    ) -> None:
        """Overrides and implicit ``super()`` retain their existing instance binding."""
        repaired = TestsFlextInfraLintRecipes._apply(
            source,
            ("no-self-use", line, f"Method `{method}` could be a function"),
        )

        tm.that(repaired, eq=source)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "service_base", sorted(c.Infra.SERVICE_BASE_ROOTS)
    )
    def test_static_method_recipe_retains_service_operation_findings(
        service_base: str,
    ) -> None:
        """Service operations retain their instance contract and blocking finding."""
        source = (
            f"class Service({service_base}[int]):\n"
            "    def send(self, request: str) -> int:\n"
            "        return len(request)\n"
            "\n"
            "class Helper:\n"
            "    def size(self, value: str) -> int:\n"
            "        return len(value)\n"
        )
        path = Path("operations.py")
        findings = tuple(
            m.Infra.Issue(
                file=str(path),
                line=line,
                column=1,
                code="no-self-use",
                message=(
                    f"Method `{name}` could be a function, class method, "
                    "or static method"
                ),
            )
            for line, name in ((2, "send"), (6, "size"))
        )
        retained = u.Infra.service_operation_findings(
            source,
            findings,
            path=path,
            recipes=config.Infra.tooling.tools.ruff.lint.fix_recipes,
        )
        tm.that(retained, eq=(findings[0],))
