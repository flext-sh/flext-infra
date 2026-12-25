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
    m,
    t,
    tm,
    u,
)


class TestsFlextInfraCodemodBatchApplyValidation:
    """Publish the joint factory and constants candidate atomically."""

    @staticmethod
    def _adapter_sources(
        package: Path, stem: str, notice: str
    ) -> t.MappingKV[Path, str]:
        """Declare the project's own adapter factory and its public letters.

        Returns:
            The type facade, the published owner and the utility facade.

        """
        adapters = package / "_utilities"
        tm.ok(u.Cli.ensure_dir(adapters))
        return {
            package / c.Infra.TYPINGS_PY: (
                f'"""Candidate types.\n\n{notice}\n"""\n\n'
                "from __future__ import annotations\n\n"
                "from flext_core import t as core_t\n\n\n"
                f"class {stem}Types(core_t):\n"
                '    """Inherit the public type contract."""\n\n\n'
                f"t = {stem}Types\n"
                f'__all__ = ["{stem}Types", "t"]\n'
            ),
            adapters / c.Infra.INIT_PY: (
                f'"""Candidate utility family.\n\n{notice}\n"""\n\n'
                "from __future__ import annotations\n\n"
                f"from {package.name}._utilities.adapters import (\n"
                f"    {stem}UtilitiesAdapters,\n)\n\n"
                f'__all__ = ["{stem}UtilitiesAdapters"]\n'
            ),
            adapters / "adapters.py": (
                f'"""Candidate adapter owner.\n\n{notice}\n"""\n\n'
                "from __future__ import annotations\n\n"
                "from collections.abc import Mapping\n\n"
                "from flext_core import t, u\n\n\n"
                f"class {stem}UtilitiesAdapters:\n"
                '    """Own the relocated adapter factory."""\n\n'
                "    @staticmethod\n"
                "    def scalar_mapping_adapter() -> "
                "t.TypeAdapter[Mapping[str, t.Scalar]]:\n"
                '        """Return the scalar mapping adapter."""\n'
                "        return u.scalar_mapping_adapter()\n\n\n"
                f'__all__ = ["{stem}UtilitiesAdapters"]\n'
            ),
            package / c.Infra.UTILITIES_PY: (
                f'"""Candidate utilities.\n\n{notice}\n"""\n\n'
                "from __future__ import annotations\n\n"
                f"from {package.name}._utilities import {stem}UtilitiesAdapters\n\n\n"
                f"class {stem}Utilities({stem}UtilitiesAdapters):\n"
                '    """Compose the public utility contract."""\n\n\n'
                f"u = {stem}Utilities\n"
                f'__all__ = ["{stem}Utilities", "u"]\n'
            ),
        }

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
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
        stem = u.derive_class_stem(root.name)
        owner = (
            f"{stem}{u.Infra.facade_family_declared_by(c.Infra.CONSTANTS_PY).suffix}"
        )
        parts = package / "_constants"
        tm.ok(u.Cli.ensure_dir(parts))
        consumer = package / "consumer.py"
        sources = {
            **TestsFlextInfraCodemodBatchApplyValidation._adapter_sources(
                package, stem, notice
            ),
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
            package / c.Infra.INIT_PY: (
                f'"""Candidate public facade.\n\n{notice}\n"""\n\n'
                "from __future__ import annotations\n\n"
                "from .constants import c\n"
                "from .typings import t\n"
                "from .utilities import u\n\n"
                '__all__ = ["c", "t", "u"]\n'
            ),
            consumer: (
                (
                    f'"""Real joint cutover consumer.\n\n{notice}\n"""\n\n'
                    "from __future__ import annotations\n\n"
                    f"from {package.name} import c, t\n\n"
                    f"from {package.name}._constants.base import "
                    f"{owner}Base as upstream_c\n"
                    "value = t.scalar_mapping_adapter().validate_python("
                    "{'name': 'value'})\n"
                    "constant = c.JOINT_VALUE\n"
                    "local = c.JOINT_VALUE\n"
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
        command = (
            sys.executable,
            "-I",
            "-c",
            (
                "import sys; sys.path.insert(0, sys.argv[1]); "
                f"from {package.name}.consumer import value, constant, local; "
                "assert value == {'name': 'value'}; "
                "assert constant == local"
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
        for gate in (c.Infra.LINT, c.Infra.PYREFLY, c.Infra.FRESH_IMPORT):
            verdict = "FAIL" if broken and gate == c.Infra.PYREFLY else "OK"
            tm.that(console, has=f"[{verdict}] {gate}")
        if broken:
            tm.that(console, has="bad-assignment")
            for path, source in sources.items():
                tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=source)
        else:
            output = tm.ok(u.Cli.run(command, m.Cli.RunRequest(check=False)))
            tm.that(u.Cli.process_succeeded(output.outcome), eq=True, msg=output.stderr)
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
