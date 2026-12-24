"""Generation uses one root and one owner for the complete declared composition.

The generation owner receives ``PROJECT_ROOT`` and resolves the invocation scope.
Other writers must not independently escalate to ``REPOSITORY_ROOT`` or duplicate
the generation transaction.

Every contract is asserted on the Makefile the public conform owner renders
for a workspace fixture composing one member.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import re
from collections.abc import MutableMapping
from pathlib import Path

import pytest

import flext_infra
from tests import c, config, t, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow

_MEMBER = "fixture-member"


class TestsFlextInfraGenRespectsInvocationScope:
    """Generation delegates the complete composition through one scope owner."""

    @flext_infra.FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def rendered_makefile(
        tmp_path: Path,
    ) -> str:
        """Render the workspace Makefile through the conform owner.

        Returns:
            The resulting ``str``.

        """
        return u.Tests.scaffold_text(
            tmp_path / "fixture-project",
            c.Infra.MAKEFILE_FILENAME,
            members=(_MEMBER,),
            what=c.Infra.CodegenConformSurface.MAKEFILE,
        )

    @staticmethod
    def _recipe_bodies(text: str) -> MutableMapping[str, list[str]]:
        """Return each rendered ``_builtin_*`` target mapped to its recipe lines.

        Returns:
            Each rendered ``_builtin_*`` target mapped to its recipe lines.

        """
        bodies: MutableMapping[str, list[str]] = {}
        current: str | None = None
        for line in text.splitlines():
            target = re.match(r"^(_builtin_[a-z_]+):", line)
            if target:
                name = target.group(1)
                if name is None:
                    pytest.fail("matched builtin target has no name")
                current = name
                bodies[name] = []
                continue
            if current is None:
                continue
            if line.startswith("\t"):
                bodies[current].append(line.strip())
                continue
            current = None
        return bodies

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_no_recipe_mixes_project_and_repository_roots(
        self,
        rendered_makefile: str,
    ) -> None:
        """One rendered recipe never writes to two different roots.

        Conform owns member discovery; a second writer must not independently
        escalate from ``PROJECT_ROOT`` to ``REPOSITORY_ROOT``.
        """
        bodies = self._recipe_bodies(rendered_makefile)
        project_scoped = {
            target
            for target, lines in bodies.items()
            if any("$(PROJECT_ROOT)" in line for line in lines)
        }
        mixed = {
            target: bodies[target]
            for target in project_scoped
            if any("$(REPOSITORY_ROOT)" in line for line in bodies[target])
        }

        # The gen recipe is PROJECT_ROOT-anchored, so the invariant below is
        # never satisfied vacuously by an unparsed Makefile.
        tm.that(project_scoped, has="_builtin_gen_all")
        tm.that(mixed, eq={})

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "members", [(), (_MEMBER,)]
    )
    def test_gen_has_one_codegen_owner(
        self, tmp_path: Path, members: t.StrTuple
    ) -> None:
        """Both profiles delegate once to generation, never declaration repair."""
        rendered_makefile = u.Tests.scaffold_text(
            tmp_path / "fixture-project",
            c.Infra.MAKEFILE_FILENAME,
            members=members,
            what=c.Infra.CodegenConformSurface.MAKEFILE,
        )
        tm.that(rendered_makefile, lacks="CODEGEN_PROJECT_ARGS")
        body = self._recipe_bodies(rendered_makefile)["_builtin_gen_all"]
        choice = body.index("else \\")
        complete = body[choice + 1 :]
        for branch in (body[:choice], complete):
            calls = tuple(line for line in branch if "codegen generate" in line)
            tm.that(calls, length=1)
            tm.that(calls[0], has='--root "$$root"')
            tm.that(calls[0], has='--scope "$$scope"')
        tm.that(
            tuple(line.removesuffix(" \\") for line in body),
            has='root="$(abspath $(or $(strip $(ROOT)),$(PROJECT_ROOT)))";',
        )
        ci = config.Infra.codegen.make.ci
        tm.that(
            " ".join(complete),
            has=(
                'if [ "$$root" != "$(PROJECT_ROOT)" ] || '
                f'[ "$(strip $({ci.variable}))" = "{ci.value}" ] || '
                '[ -n "$${FLEXT_INFRA_CHECK_CONVERGE:-}" ]; then scope=self; fi;'
            ),
        )
        recipe = "\n".join(body)
        tm.that(recipe, lacks=["codegen conform", "deps modernize", "deps extra-paths"])
