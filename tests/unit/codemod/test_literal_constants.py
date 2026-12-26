"""Public literal constant reuse preserves runtime values and lexical scope.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from pathlib import Path

from tests import FlextInfraTestRunner, c, infra, m, p, t, tm, u


class TestsFlextInfraConstantsLiteral:
    """Exercise the constants phase through its public planning boundary."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("literal_source", "return_source"),
        [
            ("'wire-value'", '"wire-value"'),
            ("'wire\\u002dvalue'", '"wire-value"'),
            ('"""wire-value"""', '"wire-value"'),
            ("'''wire-value'''", '"wire-value"'),
            ("r'wire-value'", 'r"wire-value"'),
            ("u'wire-value'", 'u"wire-value"'),
            ("'wire-value'", '("wire-value")'),
            ("'wire-value'", '"wire-" "value"'),
        ],
    )
    def test_literal_return_reuses_owner_and_reaches_fixed_point(
        constants_workspace: tuple[Path, Path],
        constant_candidate: t.Tests.SourceCandidate,
        infra_subprocess: p.Cli.CommandRunner,
        literal_source: str,
        return_source: str,
    ) -> None:
        """Equivalent quote forms reuse c while computed strings keep behavior."""
        root, package = constants_workspace
        owner = package / c.Infra.CONSTANTS_PY
        initializer = package / c.Infra.INIT_PY
        consumer = package / "consumer.py"
        sources = {
            owner: (
                "from typing import ClassVar\n"
                "class Values:\n"
                f"    TOKEN: ClassVar[str] = {literal_source}\n"
                "    COMPUTED: ClassVar[str] = 'wire-value'.upper()\n"
                "c = Values\n"
                "__all__ = ['c']\n"
            ),
            initializer: "from .constants import c\n__all__ = ['c']\n",
            consumer: (
                "from typing import Annotated, Literal\n"
                '"""wire-value"""\n'
                "def value() -> str:\n"
                '    """wire-value"""\n'
                f"    return {return_source}  # Preserve the wire contract.\n"
                f"def accented(text: str = 'é') -> str: return {return_source}\n"
                "def computed(suffix: str = 'value') -> str:\n"
                "    return 'wire-' + suffix\n"
                "def computed_owner() -> str:\n"
                "    return 'WIRE-VALUE'\n"
                "def metadata(value: Annotated[str, 'wire-value'] = 'wire-value') "
                "-> Literal['wire-value']:\n"
                "    return value\n"
            ),
        }
        constant_candidate(sources, (consumer,))
        tm.ok(
            infra_subprocess.run(
                (
                    sys.executable,
                    "-W",
                    "error",
                    "-c",
                    (
                        f"from {package.name} import c; "
                        f"from {package.name}.consumer import "
                        "value, accented, computed, computed_owner, metadata; "
                        "assert value() == c.TOKEN; "
                        "assert computed() == c.TOKEN; "
                        "assert computed_owner() == c.COMPUTED; "
                        "assert metadata() == c.TOKEN; "
                        "assert value.__doc__ == c.TOKEN; "
                        "c.TOKEN = 'updated-wire'; "
                        "c.COMPUTED = 'updated-computed'; "
                        "assert value() == accented() == c.TOKEN; "
                        "assert computed() == 'wire-value'; "
                        "assert computed_owner() == 'WIRE-VALUE'; "
                        "assert metadata() == 'wire-value'"
                    ),
                ),
                m.Cli.RunRequest(
                    cwd=root,
                    env={"PYTHONPATH": str(package.parent)},
                ),
            ).map(lambda output: output.stdout.strip()),
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("body", "elected"),
        [
            ("def value():\n    return {0}\n", None),
            ("def is_not_token():\n    return {0}\n", None),
            ("def token():\n    return {0}\n", "c.TOKEN"),
            (
                "def token(x):\n    if x:\n        return c.OTHER\n    return {0}\n",
                None,
            ),
            (
                (
                    "def token(x):\n"
                    "    if x:\n"
                    "        return c.OTHER\n"
                    "    if x is None:\n"
                    "        return c.STR\n"
                    "    return {0}\n"
                ),
                None,
            ),
            ("class Consumer:\n    def __str__(self):\n        return {0}\n", None),
            (
                "def value(x):\n    if x:\n        return c.OTHER\n    return {0}\n",
                "c.OTHER",
            ),
            (
                (
                    "def value(x):\n"
                    "    def inner():\n"
                    "        return c.OTHER\n"
                    "    return {0}\n"
                ),
                None,
            ),
        ],
        ids=[
            "no-proof",
            "partial-name",
            "name",
            "contradiction",
            "two-returns",
            "special-method",
            "sibling-return",
            "nested-return",
        ],
    )
    def test_literal_equal_to_several_constants_needs_a_proof(
        constants_workspace: tuple[Path, Path],
        body: str,
        elected: str | None,
    ) -> None:
        """Only the surrounding code elects a constant; otherwise it is reported."""
        root, package = constants_workspace
        consumer = package / "consumer.py"
        header = f"from {package.name} import c\n"
        sources = {
            package / c.Infra.CONSTANTS_PY: (
                "from typing import ClassVar\n"
                "class Values:\n"
                "    TOKEN: ClassVar[str] = 'wire-value'\n"
                "    OTHER: ClassVar[str] = 'wire-value'\n"
                "    STR: ClassVar[str] = 'wire-value'\n"
                "c = Values\n"
                "__all__ = ['c']\n"
            ),
            package / c.Infra.INIT_PY: "from .constants import c\n__all__ = ['c']\n",
            consumer: header + body.format("'wire-value'"),
        }
        for path, content in sources.items():
            tm.ok(u.Cli.atomic_write_text_file(path, content))
        kept: list[p.Infra.AmbiguousLiteral] = []
        with infra.rope_workspace(root) as workspace:
            workspace.ambiguous_literal_recorder = kept.extend
            edits = tm.ok(
                u.Infra.plan_semantic_cutover(
                    c.Infra.SemanticCutoverPhase.CONSTANT_CONSUMERS,
                    rope_workspace=workspace,
                    sources=sources,
                )
            )
        rewritten = {
            edit.file_path: edit.updated_source
            for edit in edits
            if edit.updated_source != sources[edit.file_path]
        }
        if elected is not None:
            tm.that(rewritten, eq={consumer: header + body.format(elected)})
            tm.that(kept, eq=[])
            return
        tm.that(rewritten, eq={})
        tm.that(
            [(item.path, item.line, item.literal) for item in kept],
            eq=[(consumer, sources[consumer].count("\n"), "'wire-value'")],
        )
        tm.that(set(kept[0].candidates), eq={"c.TOKEN", "c.OTHER", "c.STR"})

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_returned_constant_never_elects_a_predicate(
        constants_workspace: tuple[Path, Path],
    ) -> None:
        """What a function returns says nothing about the set it tests."""
        root, package = constants_workspace
        consumer = package / "consumer.py"
        sources = {
            package / c.Infra.CONSTANTS_PY: (
                "from typing import ClassVar\n"
                "class Values:\n"
                "    STATES: ClassVar[frozenset[str]] = frozenset({'on'})\n"
                "    MODES: ClassVar[frozenset[str]] = frozenset({'on'})\n"
                "    FLAGS: ClassVar[frozenset[str]] = frozenset({'a', 'b', 'c'})\n"
                "c = Values\n"
                "__all__ = ['c']\n"
            ),
            package / c.Infra.INIT_PY: "from .constants import c\n__all__ = ['c']\n",
            consumer: (
                f"from {package.name} import c\n"
                "def pick(x):\n"
                "    if x in frozenset({'on'}):\n"
                "        return c.MODES\n"
                "    return None\n"
                "def states(x):\n"
                "    return x in frozenset({'on'})\n"
                "def flags(x):\n"
                "    return x not in{'a', 'b', 'c'}and x in{'a', 'b', 'c'}\n"
                "def partial(x):\n"
                "    return x in {'a', 'b'}\n"
                "def shadow(x, frozenset):\n"
                "    return x in frozenset({'a', 'b', 'c'})\n"
                "def nested(x):\n"
                "    return x in sorted({'a', 'b', 'c'})\n"
                "def computed(x, suffix):\n"
                "    return x in {'a', 'b', 'c' + suffix}\n"
            ),
        }
        for path, content in sources.items():
            tm.ok(u.Cli.atomic_write_text_file(path, content))
        kept: list[p.Infra.AmbiguousLiteral] = []
        with infra.rope_workspace(root) as workspace:
            workspace.ambiguous_literal_recorder = kept.extend
            edits = tm.ok(
                u.Infra.plan_semantic_cutover(
                    c.Infra.SemanticCutoverPhase.CONSTANT_CONSUMERS,
                    rope_workspace=workspace,
                    sources=sources,
                )
            )
        updated = {edit.file_path: edit.updated_source for edit in edits}[consumer]
        tm.that(updated, has="    if x in frozenset({'on'}):\n")
        tm.that(updated, has="    return x in c.STATES\n")
        tm.that(updated, has="    return x not in c.FLAGS and x in c.FLAGS\n")
        tm.that(updated, has="    return x in {'a', 'b'}\n")
        tm.that(updated, has="    return x in frozenset({'a', 'b', 'c'})\n")
        tm.that(updated, has="    return x in sorted({'a', 'b', 'c'})\n")
        tm.that(updated, has="    return x in {'a', 'b', 'c' + suffix}\n")
        tm.that([(item.path, item.line) for item in kept], eq=[(consumer, 3)])

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_shadowed_facade_fails_before_publication(
        constants_workspace: tuple[Path, Path],
    ) -> None:
        """A lexical collision with the constants facade fails closed."""
        root, package = constants_workspace
        consumer = package / "consumer.py"
        sources = {
            package / c.Infra.CONSTANTS_PY: (
                "from typing import ClassVar\n"
                "class Values:\n"
                "    TOKEN: ClassVar[str] = 'wire-value'\n"
                "c = Values\n"
            ),
            consumer: "def value(c):\n    return 'wire-value'\n",
        }
        for path, content in sources.items():
            tm.ok(u.Cli.atomic_write_text_file(path, content))
        before = {path: path.read_bytes() for path in sources}
        with infra.rope_workspace(root) as workspace:
            planned = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.CONSTANT_CONSUMERS,
                rope_workspace=workspace,
                sources=sources,
            )
        tm.fail(planned, has=f"literal constant facade c is shadowed in {consumer}")
        tm.that(
            tm.not_none(planned.error_data)[c.Infra.MOD_FAILURE_MODULE_KEY],
            eq=str(consumer),
        )
        tm.that({path: path.read_bytes() for path in sources}, eq=before)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_every_refused_module_is_reported_in_one_pass(
        constants_workspace: tuple[Path, Path],
    ) -> None:
        """A refused module hides neither other refusals nor kept literals."""
        root, package = constants_workspace
        consumers = (package / "first.py", package / "second.py")
        ambiguous = package / "third.py"
        sources = {
            package / c.Infra.CONSTANTS_PY: (
                "from typing import ClassVar\n"
                "class Values:\n"
                "    TOKEN: ClassVar[str] = 'wire-value'\n"
                "    ONE: ClassVar[str] = 'shared'\n"
                "    TWO: ClassVar[str] = 'shared'\n"
                "c = Values\n"
            ),
            **dict.fromkeys(consumers, "def value(c):\n    return 'wire-value'\n"),
            ambiguous: "def value():\n    return 'shared'\n",
        }
        for path, content in sources.items():
            tm.ok(u.Cli.atomic_write_text_file(path, content))
        kept: list[p.Infra.AmbiguousLiteral] = []
        with infra.rope_workspace(root) as workspace:
            workspace.ambiguous_literal_recorder = kept.extend
            planned = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.CONSTANT_CONSUMERS,
                rope_workspace=workspace,
                sources=sources,
            )
        tm.fail(planned, has="literal constant facade c is shadowed")
        causes = tm.not_none(planned.error_data)[c.Infra.MOD_FAILURE_CAUSES_KEY]
        tm.that(causes, has=[str(path) for path in consumers])
        tm.that([item.path for item in kept], eq=[ambiguous])
