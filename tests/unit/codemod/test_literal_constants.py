"""Public literal constant reuse preserves runtime values and lexical scope.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from pathlib import Path

import flext_infra
from tests import c, infra, m, p, t, tm, u


class TestsFlextInfraConstantsLiteral:
    """Exercise the constants phase through its public planning boundary."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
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
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "case", ["shadowed", "ambiguous"]
    )
    def test_unproven_literal_owner_fails_before_publication(
        constants_workspace: tuple[Path, Path],
        case: str,
    ) -> None:
        """Lexical facade collisions and competing string owners fail closed."""
        root, package = constants_workspace
        owner = package / c.Infra.CONSTANTS_PY
        consumer = package / "consumer.py"
        extra = (
            "    OTHER: ClassVar[str] = 'wire-value'\n" if case == "ambiguous" else ""
        )
        source = (
            "def value(c):\n    return 'wire-value'\n"
            if case == "shadowed"
            else "def value():\n    return 'wire-value'\n"
        )
        sources = {
            owner: (
                "from typing import ClassVar\n"
                "class Values:\n"
                "    TOKEN: ClassVar[str] = 'wire-value'\n"
                f"{extra}"
                "c = Values\n"
            ),
            consumer: source,
        }
        message = (
            "literal constant facade c is shadowed"
            if case == "shadowed"
            else "literal return has ambiguous public constant owners"
        )
        for path, content in sources.items():
            tm.ok(u.Cli.atomic_write_text_file(path, content))
        before = {path: path.read_bytes() for path in sources}
        with infra.rope_workspace(root) as workspace:
            planned = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.CONSTANT_CONSUMERS,
                rope_workspace=workspace,
                sources=sources,
            )
        tm.fail(planned, has=f"{message} in {consumer}")
        tm.that(
            tm.not_none(planned.error_data)[c.Infra.MOD_FAILURE_MODULE_KEY],
            eq=str(consumer),
        )
        if case == "ambiguous":
            tm.that(planned.error, has="c.TOKEN")
            tm.that(planned.error, has="c.OTHER")
        tm.that({path: path.read_bytes() for path in sources}, eq=before)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_every_refused_module_is_reported_in_one_pass(
        constants_workspace: tuple[Path, Path],
    ) -> None:
        """One module without a proven owner never hides the refusal of another."""
        root, package = constants_workspace
        consumers = (package / "first.py", package / "second.py")
        sources = {
            package / c.Infra.CONSTANTS_PY: (
                "from typing import ClassVar\n"
                "class Values:\n"
                "    TOKEN: ClassVar[str] = 'wire-value'\n"
                "    OTHER: ClassVar[str] = 'wire-value'\n"
                "c = Values\n"
            ),
            **dict.fromkeys(consumers, "def value():\n    return 'wire-value'\n"),
        }
        for path, content in sources.items():
            tm.ok(u.Cli.atomic_write_text_file(path, content))
        with infra.rope_workspace(root) as workspace:
            planned = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.CONSTANT_CONSUMERS,
                rope_workspace=workspace,
                sources=sources,
            )
        tm.fail(planned, has="ambiguous public constant owners")
        causes = tm.not_none(planned.error_data)[c.Infra.MOD_FAILURE_CAUSES_KEY]
        tm.that(causes, has=[str(path) for path in consumers])
