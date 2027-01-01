"""Test formatting module.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

from tests import FlextInfraRefactorCensus, FlextInfraTestRunner, c, config, m, p, tm, u

pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraUtilitiesformatting:
    @staticmethod
    def test_literal_width_repair_preserves_unrelated_authored_bytes(
        tmp_path: Path,
    ) -> None:
        """A repaired literal retains its value without full-file formatting."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        path = package / "literal.py"
        width = u.Infra.native_tool_setting(
            config.Infra.tooling, "ruff", "line-length", int
        )
        piece = "word " * (width // 10)
        needle = piece * 3
        untouched = "untouched =  {'ação':[ 1,2 ]}\n\n\n"
        original = (
            untouched + "def accepts(text: str) -> bool:\n"
            "    return (\n" + f"        {piece!r}\n" * 3 + "        in text\n    )\n"
        )
        candidate = (
            untouched + "def accepts(text: str) -> bool:\n"
            f"    return text.find({needle!r}) >= 0\n"
        )
        tm.ok(u.Cli.atomic_write_text_file(path, original))
        normalized = tm.ok(
            u.Infra.normalize_source(root, path, candidate, before_source=original)
        )
        tm.that(normalized, has=untouched)
        tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=original)
        executed = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-c",
                    normalized
                    + f"\nassert accepts({needle!r})\nassert not accepts('')\n",
                ),
                m.Cli.RunRequest(check=False),
            )
        )
        tm.that(u.Cli.process_succeeded(executed.outcome), eq=True, msg=executed.stderr)

    @staticmethod
    def test_contracting_logical_range_never_formats_a_later_untouched_statement(
        tmp_path: Path,
    ) -> None:
        """Two edits in one collapsing header cannot retarget the later range."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        path = package / "contracting.py"
        prefix = "prefix =  [1,2]\n\n\n"
        untouched = "\n\nsuffix =  [3,4]\n"
        original = (
            prefix + "def target(\n"
            "    value: int = (\n"
            "        (\n"
            "            (\n"
            "                0\n"
            "            )\n"
            "        )\n"
            "    ),\n"
            "    other: int = (\n"
            "        0\n"
            "    ),\n"
            ") -> int:\n"
            "    return value + other\n" + untouched
        )
        candidate = original.replace("                0\n", "                1\n")
        candidate = candidate.replace("        0\n", "        2\n")
        candidate = candidate.replace("    ),\n) -> int:", "    )\n) -> int:")
        tm.ok(u.Cli.atomic_write_text_file(path, original))
        before = tm.ok(u.Cli.atomic_read_binary_file_state(path))
        tm.ok(
            u.Infra.publish_codegen_plans(
                root,
                (
                    m.Infra.CodegenFilePlan(
                        project=root,
                        path=path,
                        before=before,
                        desired_content=candidate.encode(c.DEFAULT_ENCODING),
                        desired_mode=before.mode,
                    ),
                ),
            )
        )
        published = path.read_text(encoding=c.DEFAULT_ENCODING)
        tm.that(published, has=prefix)
        tm.that(published, has=untouched)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize("multiline", [False, True])
    def test_publication_formats_disjoint_edits_and_retains_authored_debt(
        tmp_path: Path,
        *,
        multiline: bool,
    ) -> None:
        """Native statement ranges leave unrelated UTF-8 source bytes intact."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        width = u.Infra.native_tool_setting(
            config.Infra.tooling, "ruff", "line-length", int
        )
        path = package / "ranges.py"
        untouched = (
            "prefix =  [1,2]\n\n\n",
            "middle =  {'ação':[ 3,4 ]}\n\n\n",
            "suffix =  [5,6]\n",
        )
        original = (
            untouched[0]
            + "def first(ação: int) -> int:\n    return ação\n\n\n"
            + untouched[1]
            + "def second(value: int) -> int:\n    return value\n\n\n"
            + untouched[2]
        )
        parameters = ", ".join(f"extra_{index}: int = 0" for index in range(width // 8))
        candidate = original
        for name, argument in (("first", "ação"), ("second", "value")):
            original_header = f"def {name}({argument}: int) -> int:\n"
            rewritten_header = (
                f"def {name}(\n    {argument}: int, {parameters}\n) -> int:\n"
                if multiline
                else f"def {name}({argument}: int, {parameters}) -> int:\n"
            )
            candidate = candidate.replace(original_header, rewritten_header)
        tm.ok(u.Cli.atomic_write_text_file(path, original))
        before = tm.ok(u.Cli.atomic_read_binary_file_state(path))
        plan = m.Infra.CodegenFilePlan(
            project=root,
            path=path,
            before=before,
            desired_content=candidate.encode(c.DEFAULT_ENCODING),
            desired_mode=before.mode,
        )
        tm.ok(u.Infra.publish_codegen_plans(root, (plan,)))
        published = path.read_bytes()
        for piece in untouched:
            tm.that(piece.encode(c.DEFAULT_ENCODING) in published, eq=True)
        source = published.decode(c.DEFAULT_ENCODING)
        tm.that(
            tm.ok(u.Infra.normalize_source(root, path, source, before_source=source)),
            eq=source,
        )
        executed = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-c",
                    (
                        "import runpy, sys; namespace = runpy.run_path(sys.argv[1]); "
                        "assert namespace['first'](7) == 7; "
                        "assert namespace['second'](9) == 9"
                    ),
                    str(path),
                ),
                m.Cli.RunRequest(check=False),
            )
        )
        tm.that(u.Cli.process_succeeded(executed.outcome), eq=True, msg=executed.stderr)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "optional", ["", " | None", " | None = None"]
    )
    @FlextInfraTestRunner.nodes.mark.parametrize("edited", [True, False])
    def test_annotation_too_long_for_its_line_moves_to_its_own(
        tmp_path: Path, optional: str, *, edited: bool
    ) -> None:
        """A parameter with a long annotation publishes, in an edit or a new file."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        path = package / "annotated.py"
        width = u.Infra.native_tool_setting(
            config.Infra.tooling, "ruff", "line-length", int
        )
        owner = "Owner" + "x" * (width - 20)
        untouched = "untouched =  [1,2]\n" if edited else "untouched = [1, 2]\n"
        original = (
            f"class {owner}:\n    class Member:\n        pass\n\n\n"
            f"Short = {owner}.Member\n\n\n"
            "def accepts(\n    first: int,\n    value: Short,\n) -> None:\n"
            "    pass\n\n\n"
            f"{untouched}"
        )
        candidate = original.replace("value: Short", f"value: {owner}.Member{optional}")
        tm.that(len(f"    value: {owner}.Member,"), gt=width)
        normalized = tm.ok(
            u.Infra.normalize_source(
                root, path, candidate, before_source=original if edited else None
            )
        )
        tm.that(max(map(len, normalized.splitlines())), lte=width)
        tm.that(normalized, has=untouched)
        tm.that(ast.dump(ast.parse(normalized)), eq=ast.dump(ast.parse(candidate)))
        tm.that(
            tm.ok(
                u.Infra.normalize_source(
                    root, path, normalized, before_source=normalized
                )
            ),
            eq=normalized,
        )

    @staticmethod
    def test_long_dotted_mapping_value_moves_to_its_own_line() -> None:
        """A long dotted mapping entry wraps its value like a named annotation."""
        width = u.Infra.native_tool_setting(
            config.Infra.tooling, "ruff", "line-length", int
        )
        owner = "Owner." + "x" * (width - 20)
        text = f"payload = {{\n    pkg.Command: {owner}\n}}\n"
        rows = [
            number
            for number, line in enumerate(text.splitlines(), 1)
            if width < len(line)
        ]
        repaired = u.Infra.wrap_long_lines(text, rows, limit=width)
        tm.that(repaired, has=f"    pkg.Command: (\n        {owner}\n    )\n")
        tm.that(ast.dump(ast.parse(repaired)), eq=ast.dump(ast.parse(text)))

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "source",
        [
            "value: {name}[\n    int, str\n]\n",
            "if first:\n    pass\nelse: return {name}\n",
            "try: import {name}\nfinally:\n    pass\n",
            'text = f"""{{\nvalue: {name}\n}}"""\n',
            "part = rows[\n    value: {name}, second,\n]\n",
        ],
        ids=["open-bracket", "else", "try", "f-string", "slice"],
    )
    def test_long_line_that_is_no_annotation_is_left_alone(source: str) -> None:
        """Only a whole annotation gains parentheses; anything else keeps its text."""
        width = u.Infra.native_tool_setting(
            config.Infra.tooling, "ruff", "line-length", int
        )
        text = source.format(name=f"Owner{'x' * width}.Member")
        rows = [
            number
            for number, line in enumerate(text.splitlines(), 1)
            if width < len(line)
        ]
        tm.that(u.Infra.wrap_long_lines(text, rows, limit=width), eq=text)

    @staticmethod
    def test_unbreakable_native_reference_keeps_width_failure_and_live_bytes(
        tmp_path: Path,
    ) -> None:
        """Range formatting cannot rename a reference to satisfy its width."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        qualified = "asyncio.base_subprocess.BaseSubprocessTransport"
        pyproject = root / c.PYPROJECT_FILENAME
        tm.ok(
            u.Cli.atomic_write_text_file(
                pyproject,
                re.sub(
                    r"(?m)^line-length = \d+$",
                    f"line-length = {len(qualified) - 1}",
                    pyproject.read_text(encoding=c.DEFAULT_ENCODING),
                    count=1,
                ),
            )
        )
        path = package / "unbreakable.py"
        original = (
            tm.ok(
                u.Infra.normalize_source(
                    root,
                    path,
                    "from asyncio.base_subprocess import BaseSubprocessTransport\n"
                    "def inspect(value: BaseSubprocessTransport) -> object:\n"
                    "    return value\n",
                )
            )
            + "untouched =  [1,2]\n"
        )
        candidate = (
            "import asyncio.base_subprocess\n\n\n"
            f"def inspect(value: {qualified}) -> object:\n"
            "    return value\n"
            "untouched =  [1,2]\n"
        )
        tm.ok(u.Cli.atomic_write_text_file(path, original))
        before = tm.ok(u.Cli.atomic_read_binary_file_state(path))
        plan = m.Infra.CodegenFilePlan(
            project=root,
            path=path,
            before=before,
            desired_content=candidate.encode(c.DEFAULT_ENCODING),
            desired_mode=before.mode,
        )
        tm.fail(u.Infra.publish_codegen_plans(root, (plan,)), has="E501")
        tm.that(path.read_bytes(), eq=before.content)

    @staticmethod
    def test_missing_native_width_never_invents_a_formatting_policy(
        tool_config_document: p.Infra.ToolConfigDocument,
    ) -> None:
        """Missing owned configuration fails instead of fabricating a width."""
        document = tool_config_document.model_copy(
            update={"settings": {**tool_config_document.settings, "ruff": ()}}
        )
        with FlextInfraTestRunner.nodes.raises(KeyError, match="line-length"):
            u.Infra.native_tool_setting(document, "ruff", "line-length", int)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize("rewrite", [False, True])
    def test_generated_initializer_keeps_upstream_imports_in_one_pass(
        tmp_path: Path, *, rewrite: bool
    ) -> None:
        """One normalization of a generated initializer reaches its fixed point.

        The initializer's ``TYPE_CHECKING`` imports mirror its literal
        ``_LAZY_IMPORTS`` and its literal ``__all__`` names every one of them,
        so the unused-import repair keeps an upstream letter import and a
        second pass changes no byte, for a new initializer and for a rewrite
        of one that bound nothing.
        """
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        path = package / c.Infra.INIT_PY
        candidate = (
            f"{c.Infra.AUTOGEN_HEADER}\n"
            '"""Package."""\n\n'
            "from __future__ import annotations\n\n"
            "from typing import TYPE_CHECKING\n\n"
            "if TYPE_CHECKING:\n"
            "    from flext_core import r\n\n"
            '_LAZY_IMPORTS: dict[str, str] = {"r": "flext_core"}\n'
            '__all__ = ("r",)\n'
        )
        normalized = tm.ok(
            u.Infra.normalize_source(
                root,
                path,
                candidate,
                before_source="" if rewrite else None,
            )
        )
        tm.that(normalized, has="    from flext_core import r\n")
        tm.that(
            tm.ok(
                u.Infra.normalize_source(
                    root, path, normalized, before_source=normalized
                )
            ),
            eq=normalized,
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize("width_factor", [1, 2])
    def test_staged_formatting_uses_destination_policy_without_publication(
        tmp_path: Path,
        width_factor: int,
    ) -> None:
        """Format and execute candidate bytes without replacing their live receipt."""
        width = (
            u.Infra.native_tool_setting(
                config.Infra.tooling, "ruff", "line-length", int
            )
            * width_factor
        )
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        pyproject = root / c.PYPROJECT_FILENAME
        tm.ok(
            u.Cli.atomic_write_text_file(
                pyproject,
                re.sub(
                    r"(?m)^line-length = \d+$",
                    f"line-length = {width}",
                    pyproject.read_text(encoding=c.DEFAULT_ENCODING),
                    count=1,
                ),
            )
        )
        path = package / "candidate.py"
        original = "values = []\n"
        tm.ok(u.Cli.atomic_write_text_file(path, original))
        values = tuple(range(width))
        candidate = "import sys\n\nvalues = [" + ", ".join(map(str, values)) + "]\n"
        preserved = tm.ok(u.Infra.normalize_source(root, path, candidate))
        tm.fail("import sys" in preserved)
        tm.ok(all(len(line) <= width for line in preserved.splitlines()))
        tm.that(
            tm.ok(u.Infra.normalize_source(root, path, preserved)),
            eq=preserved,
        )
        # Premise: a rewrite of authored bytes carrying format debt repairs
        # only what it introduced; the debt stays for the formatting
        # phase of ``make check``.
        values_line = "values = [" + ", ".join(map(str, values)) + "]"
        normalized = tm.ok(
            u.Infra.normalize_source(
                root,
                path,
                candidate,
                before_source=candidate + "print(sys.version)\n",
            )
        )
        tm.fail("import sys" in normalized)
        tm.that(normalized, has=values_line)
        tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=original)
        output = tm.ok(
            u.Cli.run(
                (sys.executable, "-c", preserved + "print(sum(values))\n"),
                m.Cli.RunRequest(check=False),
            )
        )
        tm.that(output.stdout.strip(), eq=str(sum(values)))
        with FlextInfraTestRunner.nodes.raises(SyntaxError):
            u.Infra.normalize_source(root, path, "values = [\n")
        tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=original)

    @staticmethod
    def test_incompatible_line_width_rejects_candidate_without_publication(
        tmp_path: Path,
    ) -> None:
        """Unrepairable destination policy fails without changing live source."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        pyproject = root / c.PYPROJECT_FILENAME
        tm.ok(
            u.Cli.atomic_write_text_file(
                pyproject,
                re.sub(
                    r"(?m)^line-length = \d+$",
                    "line-length = 1",
                    pyproject.read_text(encoding=c.DEFAULT_ENCODING),
                    count=1,
                ),
            )
        )
        path = package / "candidate.py"
        original = "values = []\n"
        tm.ok(u.Cli.atomic_write_text_file(path, original))

        rejected = u.Infra.normalize_source(root, path, "values = [1, 2]\n")

        tm.fail(rejected, has="E501")
        tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=original)

    @staticmethod
    def test_publication_never_rewrites_authored_module_with_findings(
        fixture_tree: p.Tests.FixtureTree,
        tmp_path: Path,
    ) -> None:
        """An authored module with lint and format findings is published as is.

        Premise (measured on a consumer generation run): a source rewrite that
        only reorders imports reached publication, where the normalization
        repaired its own ``I001`` and then reformatted the whole authored
        module. Publication repairs only what a rewrite introduced; authored
        format debt and lint findings belong to the fix and formatting phases
        of ``make check``.
        A generated projection is still formatted in full. Both sources are
        scenario data under ``tests/fixtures/authored-publication``.
        """
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        scenarios = fixture_tree(
            "authored-publication", destination=tmp_path / "scenarios"
        )
        authored = (scenarios / "authored.py").read_text(encoding=c.DEFAULT_ENCODING)
        churn = (scenarios / "import-churn.py").read_bytes()
        path = package / "authored.py"
        tm.ok(u.Cli.atomic_write_text_file(path, authored))
        before = tm.ok(u.Cli.atomic_read_binary_file_state(path))
        plan = m.Infra.CodegenFilePlan(
            project=root,
            path=path,
            before=before,
            desired_content=churn,
            desired_mode=before.mode,
        )
        changes = tm.ok(u.Infra.normalized_codegen_changes((plan,)))
        tm.that(changes[0].desired_content, eq=before.content)
        tm.ok(u.Infra.publish_codegen_plans(root, (plan,)))
        tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=authored)
        generated = f"{c.Infra.AUTOGEN_HEADER}\nvalues = [\n    1\n]\n"
        tm.that(
            tm.ok(
                u.Infra.normalize_source(
                    root,
                    package / "generated.py",
                    generated + "extra = [\n    2\n]\n",
                    before_source=generated,
                )
            ),
            has="values = [1]\nextra = [2]\n",
        )

    @staticmethod
    def test_touched_formatting_repairs_imports_and_reaches_fixed_point(
        tmp_path: Path,
    ) -> None:
        """Repair published sources through the destination's lint and format policy."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        path = package / "published.py"
        missing = package / "removed.py"
        tm.ok(u.Cli.atomic_write_text_file(path, "import sys\n\nvalues=[1,2]\n"))
        FlextInfraRefactorCensus.normalize_touched_files((path, path, missing), root)
        normalized = path.read_text(encoding=c.DEFAULT_ENCODING)
        tm.fail("import sys" in normalized)
        FlextInfraRefactorCensus.normalize_touched_files((path, missing), root)
        tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=normalized)
        tm.fail(missing.exists())
        output = tm.ok(
            u.Cli.run(
                (sys.executable, "-c", normalized + "print(sum(values))\n"),
                m.Cli.RunRequest(check=False),
            )
        )
        tm.that(output.stdout.strip(), eq="3")

    @staticmethod
    def test_generate_module_skeleton_is_static_on_public_instance() -> None:
        # flext-i6nq.10: Guard the public instance binding lost during consolidation.
        source = tm.ok(
            u.Infra().generate_module_skeleton(
                context=m.Infra.ModuleSkeletonRenderContext(
                    class_name="FlextModelsDemo",
                    base_class="FlextModels",
                    base_module="flext_core",
                    docstring="Models for demo.",
                ),
            )
        )

        compile(source, "models.py", "exec")
        tm.that(source, has="class FlextModelsDemo(\n    FlextModels,\n):")
        tm.that(source, has="from flext_core import FlextModels")

    @staticmethod
    def test_generate_module_skeleton_renders_uncomposed_domain() -> None:
        # g95/g96: seed() renders domain skeletons with no base class; the JSON
        # context dump delivers lists, so the template must never build tuples.
        rendered = u.Infra.generate_module_skeleton(
            context=m.Infra.ModuleSkeletonRenderContext(
                class_name="FlextUtilitiesDemoDomain",
                base_class=None,
                base_module=None,
                docstring="Native domain namespace.",
            ),
        )

        source = tm.ok(rendered)
        compile(source, "domain.py", "exec")
        tm.that(source, has="class FlextUtilitiesDemoDomain:")
        tm.that(source, has="Native domain namespace.")
