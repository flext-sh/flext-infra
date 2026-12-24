"""Public singleton Literal enum reuse retains Pydantic wire contracts.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from pathlib import Path

import flext_infra
from tests import c, infra, m, p, t, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraLiteralEnums:
    """Prove enum identities and wire behavior through the public phase."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("imports", "qualifier"),
        [
            ("from typing import Literal", "Literal"),
            ("from typing import Literal as Choice", "Choice"),
            ("import typing as types", "types.Literal"),
        ],
    )
    def test_singleton_enum_fields_preserve_discriminator_json(
        constants_workspace: tuple[Path, Path],
        constant_candidate: t.Tests.SourceCandidate,
        infra_subprocess: p.Cli.CommandRunner,
        imports: str,
        qualifier: str,
    ) -> None:
        """Aliases retain their Literal shape and real models serialize strings."""
        root, package = constants_workspace
        owner = package / c.Infra.CONSTANTS_PY
        initializer = package / c.Infra.INIT_PY
        consumer = package / "consumer.py"
        sources = {
            owner: (
                "from enum import StrEnum\n"
                "class Values:\n"
                "    class Kind(StrEnum):\n"
                "        ALPHA = 'alpha'\n"
                "        BETA = 'beta'\n"
                "c = Values\n"
                "__all__ = ['c']\n"
            ),
            initializer: "from .constants import c\n__all__ = ['c']\n",
            consumer: (
                f"{imports}\n"
                "from typing import Annotated\n"
                "from pydantic import BaseModel, Field\n"
                "class Alpha(BaseModel):\n"
                f"    kind: {qualifier}['alpha']\n"
                "class Beta(BaseModel):\n"
                f"    kind: {qualifier}['beta'] = 'beta'\n"
                "class Envelope(BaseModel):\n"
                "    payload: Annotated[Alpha | Beta, Field(discriminator='kind')]\n"
                "class Defaults:\n"
                f"    value: {qualifier}['alpha'] = {qualifier}['alpha']\n"
                "    metadata: Annotated[str, 'alpha'] = 'alpha'\n"
                "def value() -> str:\n"
                "    return 'alpha'\n"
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
                        "import json\n"
                        "from typing import get_args\n"
                        "from pydantic import ValidationError\n"
                        "from flext_tests import tm\n"
                        f"from {package.name} import c\n"
                        f"from {package.name}.consumer import "
                        "Alpha, Beta, Envelope, Defaults, value\n"
                        "for model, member in "
                        "((Alpha, c.Kind.ALPHA), (Beta, c.Kind.BETA)):\n"
                        "    parsed = model.model_validate({'kind': member.value})\n"
                        "    assert parsed.kind is member\n"
                        "    assert json.loads(parsed.model_dump_json()) == "
                        "{'kind': member.value}\n"
                        "    envelope = Envelope.model_validate("
                        "{'payload': {'kind': member.value}})\n"
                        "    assert envelope.payload.kind is member\n"
                        "    assert json.loads(envelope.model_dump_json()) == "
                        "{'payload': {'kind': member.value}}\n"
                        "assert get_args(Defaults.__annotations__['value'])[0] "
                        "is c.Kind.ALPHA\n"
                        "assert type(get_args(Defaults.value)[0]) is str\n"
                        "assert Defaults.metadata == c.Kind.ALPHA.value\n"
                        "assert type(value()) is str\n"
                        "try:\n"
                        "    Alpha.model_validate({'kind': 'invalid-kind'})\n"
                        "except ValidationError:\n"
                        "    pass\n"
                        "else:\n"
                        "    tm.reject('invalid discriminator accepted')\n"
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
    def test_literal_homonym_does_not_acquire_enum_semantics(
        constants_workspace: tuple[Path, Path],
        constant_candidate: t.Tests.SourceCandidate,
    ) -> None:
        """A user-owned Literal class retains its actual subscription behavior."""
        _root, package = constants_workspace
        owner = package / c.Infra.CONSTANTS_PY
        consumer = package / "consumer.py"
        sources = {
            owner: (
                "from enum import StrEnum\n"
                "class Values:\n"
                "    class Kind(StrEnum):\n"
                "        ALPHA = 'alpha'\n"
                "c = Values\n"
            ),
            consumer: (
                "class Literal:\n"
                "    @classmethod\n"
                "    def __class_getitem__(cls, value):\n"
                "        return str\n"
                "class Consumer:\n"
                "    kind: Literal['alpha']\n"
            ),
        }
        constant_candidate(sources, ())

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_field_named_after_its_enum_elects_the_member(
        constants_workspace: tuple[Path, Path],
    ) -> None:
        """Of two enums with one value, only the field's own name elects one."""
        root, package = constants_workspace
        consumer = package / "consumer.py"
        header = f"from typing import Literal\nfrom {package.name} import c\n"
        fields = (
            "class Consumer:\n    kind: Literal[{0}]\n    label: Literal['alpha']\n"
        )
        sources = {
            package / c.Infra.CONSTANTS_PY: (
                "from enum import StrEnum\n"
                "class Values:\n"
                "    class Kind(StrEnum):\n"
                "        ALPHA = 'alpha'\n"
                "    class Other(StrEnum):\n"
                "        ALPHA = 'alpha'\n"
                "c = Values\n"
                "__all__ = ['c']\n"
            ),
            package / c.Infra.INIT_PY: "from .constants import c\n__all__ = ['c']\n",
            consumer: header + fields.format("'alpha'"),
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
        tm.that(
            {edit.file_path: edit.updated_source for edit in edits}[consumer],
            eq=header + fields.format("c.Kind.ALPHA"),
        )
        tm.that([(item.path, item.line) for item in kept], eq=[(consumer, 5)])
        tm.that(set(kept[0].candidates), eq={"c.Kind.ALPHA", "c.Other.ALPHA"})

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_shadowed_enum_facade_fails_before_publication(
        constants_workspace: tuple[Path, Path],
    ) -> None:
        """A singleton annotation never binds a shadowed facade."""
        root, package = constants_workspace
        consumer = package / "consumer.py"
        sources = {
            package / c.Infra.CONSTANTS_PY: (
                "from enum import StrEnum\n"
                "class Values:\n"
                "    class Kind(StrEnum):\n"
                "        ALPHA = 'alpha'\n"
                "c = Values\n"
            ),
            consumer: (
                "from typing import Literal\n"
                "class Consumer:\n"
                "    c = str\n"
                "    kind: Literal['alpha']\n"
            ),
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
