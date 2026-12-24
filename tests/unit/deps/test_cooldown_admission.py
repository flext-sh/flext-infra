"""Upg-owned requirement bounds written from the resolved lock.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import flext_infra
from flext_infra.deps import FlextInfraCooldownAdmission
from tests import c, m, tm, u

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraDepsCooldownAdmission:
    """Only the bounds ``[tool.flext.upg]`` names follow the lock."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_record_bounds_follows_the_lock_once(tmp_path: Path) -> None:
        """Owned floor and pin take the locked version; authored lines stay."""
        u.Tests.initialize_git_repo(tmp_path)
        pyproject = tmp_path / c.PYPROJECT_FILENAME
        pyproject.write_text(
            '[project]\nname = "probe"\nversion = "0"\n'
            'dependencies = ["pikepdf>=10.18.0", "lxml>=6"]\n'
            '[dependency-groups]\ndev = ["types-reportlab==5.1.0.20261104"]\n'
            '[tool.flext.upg]\nfloors = ["pikepdf"]\npins = ["types-reportlab"]\n',
            encoding="utf-8",
        )
        registry = 'source = { registry = "https://pypi.org/simple" }\n'
        (tmp_path / c.Infra.UV_LOCK_FILENAME).write_text(
            "version = 1\n"
            '[[package]]\nname = "probe"\nversion = "0"\n'
            'source = { virtual = "." }\n'
            f'[[package]]\nname = "pikepdf"\nversion = "10.17.0"\n{registry}'
            f'[[package]]\nname = "lxml"\nversion = "6.1.3"\n{registry}'
            '[[package]]\nname = "types-reportlab"\nversion = "5.1.0.20261017"\n'
            f"{registry}",
            encoding="utf-8",
        )
        request = m.Infra.WorkspaceRequest(repository_root=tmp_path)
        tm.ok(FlextInfraCooldownAdmission.record_bounds(request))
        written = pyproject.read_text(encoding="utf-8")
        tm.that(written, has='"pikepdf>=10.17.0"')
        tm.that(written, has='"lxml>=6"')
        tm.that(written, has='"types-reportlab==5.1.0.20261017"')
        tm.ok(FlextInfraCooldownAdmission.record_bounds(request))
        tm.that(pyproject.read_text(encoding="utf-8"), eq=written)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_upg_binds_stale_override_pins_to_the_declared_fork(
        tmp_path: Path,
    ) -> None:
        """A stale fork pin moves to the codegen-declared reference before locking.

        Consumers carried rope at fcfb49b1 (agents) and 553940f9 (algar) while
        the generator declares another commit; the generation phase could not
        project it because it ran on the stale fork.
        """
        u.Tests.initialize_git_repo(tmp_path)
        toolchain = u.Infra.load_codegen_inputs(tmp_path).unwrap().spec.toolchain
        declared = next(
            line
            for line in toolchain.uv_override_dependencies
            if isinstance(line, str) and line.startswith("rope")
        )
        reference = declared.partition(" @ ")[2]
        fork = "git+https://github.com/marlon-costa-dc/rope.git"
        pyproject = tmp_path / c.PYPROJECT_FILENAME
        for stale in ("fcfb49b1506c81e28635576017a9733a4b884b8d", "553940f9"):
            pyproject.write_text(
                '[project]\nname = "probe"\nversion = "0"\n'
                f'dependencies = ["rope[doc] @ {fork}@{stale}", "lxml>=6"]\n'
                "[project.optional-dependencies]\n"
                f"lsp = [\"rope @ {fork}@{stale} ; python_version >= '3.13'\"]\n"
                "[dependency-groups]\n"
                'dev = ["rope>=1.0", { include-group = "lint" }]\nlint = ["ruff"]\n'
                '[tool.uv]\nconstraint-dependencies = ["rope>=1.0"]\n'
                f'override-dependencies = ["rope @ {fork}@{stale}", '
                '{ package = { name = "lxml" }, dependencies = ["cython<4"] }]\n',
                encoding="utf-8",
            )
            request = m.Infra.WorkspaceRequest(repository_root=tmp_path)
            tm.ok(FlextInfraCooldownAdmission.bind_declared_overrides(request))
            written = pyproject.read_text(encoding="utf-8")
            tm.that(written, lacks=stale)
            tm.that(written, has=f'"rope[doc] @ {reference}"')
            tm.that(written, has=f"rope @ {reference} ; python_version >= ")
            tm.that(written.count(f'"{declared}"'), eq=2)
            tm.that(written, has='include-group = "lint"')
            tm.that(written, has='name = "lxml"')
            tm.that(written, has='constraint-dependencies = ["rope>=1.0"]')
            tm.that(written, has='"lxml>=6"')
            tm.that(written, has='"ruff"')
            tm.ok(FlextInfraCooldownAdmission.bind_declared_overrides(request))
            tm.that(pyproject.read_text(encoding="utf-8"), eq=written)
