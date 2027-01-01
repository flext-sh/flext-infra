"""Fixed-point validation for joint semantic constants census cascades.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from pathlib import Path

from tests import (
    FlextInfraCli,
    FlextInfraCodemodSemanticApply,
    FlextInfraTestRunner,
    c,
    infra,
    t,
    tm,
    u,
)


class TestsFlextInfraCodemodBatchApplyValidation:
    """Publish the joint factory and constants candidate atomically."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.usefixtures("isolated_gate_admission")
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("entry", "broken"),
        [("census", True), ("pipeline", False), ("noop", False)],
    )
    def test_census_publishes_joint_factory_and_constants_candidate(
        tmp_path: Path,
        entry: str,
        *,
        broken: bool,
        capsys: t.Tests.CaptureFixture[str],
    ) -> None:
        """Migrate legacy scenario inputs before exercising the public consumer."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        u.Tests.provision_checkout(root)
        notice = u.Infra.copyright_notice(root)
        family = u.Infra.facade_family_declared_by(c.Infra.CONSTANTS_PY)
        owner = f"{u.derive_class_stem(root.name)}{family.suffix}"
        reader = f"{u.derive_class_stem(root.name)}Consumer"
        parts = package / "_constants"
        tm.ok(u.Cli.ensure_dir(parts))
        consumer = package / "consumer.py"
        sources = {
            parts / c.Infra.INIT_PY: (
                f'"""Candidate constant family.\n\n{notice}\n"""\n\n'
                "from __future__ import annotations\n"
            ),
            parts / "base.py": (
                f'"""Candidate constant declaration.\n\n{notice}\n"""\n\n'
                "from __future__ import annotations\n\n"
                "from typing import ClassVar\n\n\n"
                f"class {owner}Base:\n"
                '    """Own the fixture protocol value."""\n\n'
                '    JOINT_VALUE: ClassVar[str] = "joint-candidate"\n\n\n'
                f'__all__ = ["{owner}Base"]\n'
            ),
            package / c.Infra.CONSTANTS_PY: (
                f'"""Candidate constants.\n\n{notice}\n"""\n\n'
                "from __future__ import annotations\n\n"
                f"from ._constants.base import {owner}Base\n\n\n"
                f"class {owner}({owner}Base):\n"
                '    """Inherit the public constant contract."""\n\n\n'
                f"c = {owner}\n"
                f'__all__ = ["{owner}", "c"]\n'
            ),
            consumer: (
                (
                    f'"""Real joint cutover consumer.\n\n{notice}\n"""\n\n'
                    "from __future__ import annotations\n\n"
                    "from flext_core import u\n"
                    f"from {package.name} import c\n\n"
                    f"from {package.name}._constants.base import "
                    f"{owner}Base as upstream_c\n\n\n"
                    f"class {reader}:\n"
                    '    """Read the joint constant."""\n\n'
                    "    value = u.scalar_mapping_adapter().validate_python("
                    "{'name': 'value'})\n"
                    "    constant = c.JOINT_VALUE\n"
                    "    local = c.JOINT_VALUE\n\n\n"
                    f'__all__ = ["{reader}"]\n'
                )
                + ("broken: str = 1\n" if broken else "")
            ),
        }
        for path, source in tuple(sources.items()):
            sources[path] = tm.ok(
                u.Infra.normalize_source(
                    root,
                    path,
                    source,
                ),
            )
            tm.ok(u.Cli.atomic_write_text_file(path, sources[path]))
        tm.that(u.Tests.run_lazy_init(root), eq=0)
        for path in sources:
            sources[path] = path.read_text(encoding=c.DEFAULT_ENCODING)
        capsys.readouterr()
        command = (
            sys.executable,
            "-I",
            "-c",
            (
                "import sys; sys.path.insert(0, sys.argv[1]); "
                f"from {package.name}.consumer import {reader} as reader; "
                "assert reader.value == {'name': 'value'}; "
                "assert reader.constant == reader.local"
            ),
            str(package.parent),
        )
        if entry == "pipeline":
            tm.that(
                FlextInfraCli.infra_main([
                    "refactor",
                    "mod",
                    "--repository-root",
                    str(root),
                ]),
                eq=0,
            )
            # The whole pipeline reports its own fixed point, not gate verdicts,
            # so the tree it leaves is read by the same gates the census runs.
            tm.that(
                FlextInfraCli.infra_main([
                    "check",
                    "run",
                    "--repository-root",
                    str(root),
                    "--gates",
                    f"{c.Infra.LINT},{c.Infra.PYREFLY},{c.Infra.FRESH_IMPORT}",
                    "--projects",
                    ".",
                    "--reports-dir",
                    str(tmp_path / "reports"),
                ]),
                eq=0,
            )
        else:
            with infra.rope_workspace(root) as rope:
                result = FlextInfraCodemodSemanticApply.census_constants(
                    root,
                    rope,
                    apply=True,
                    workspace_factory=infra.rope_workspace,
                )
            if broken:
                tm.fail(result, has="quality")
            else:
                tm.ok(result)
        console = capsys.readouterr().out
        # A refused gate stops the later ones.
        verdicts = (
            (("OK", c.Infra.LINT), ("FAIL", c.Infra.PYREFLY))
            if broken
            else (
                ("OK", c.Infra.LINT),
                ("OK", c.Infra.PYREFLY),
                ("OK", c.Infra.FRESH_IMPORT),
            )
        )
        for verdict, gate in verdicts:
            tm.that(console, has=f"[{verdict}] {gate}")
        if broken:
            tm.that(console, has="bad-assignment")
            for path, source in sources.items():
                tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=source)
        else:
            tm.ok(u.Cli.run(command))
        if entry == "noop":
            published = consumer.read_text(encoding=c.DEFAULT_ENCODING)
            with infra.rope_workspace(root) as rope:
                tm.ok(
                    FlextInfraCodemodSemanticApply.census_constants(
                        root,
                        rope,
                        apply=True,
                        workspace_factory=infra.rope_workspace,
                    ),
                )
            tm.that(consumer.read_text(encoding=c.DEFAULT_ENCODING), eq=published)
            invalid = published + "broken: str = 1\n"
            tm.ok(u.Cli.atomic_write_text_file(consumer, invalid))
            with infra.rope_workspace(root) as rope:
                tm.fail(
                    FlextInfraCodemodSemanticApply.census_constants(
                        root,
                        rope,
                        apply=True,
                        workspace_factory=infra.rope_workspace,
                    ),
                    has="quality",
                )
            tm.that(consumer.read_text(encoding=c.DEFAULT_ENCODING), eq=invalid)
            tm.that(capsys.readouterr().out, has=f"[FAIL] {c.Infra.PYREFLY}")
