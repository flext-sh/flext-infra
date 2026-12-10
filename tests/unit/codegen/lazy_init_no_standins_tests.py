"""The lazy-init generator emits only a name-to-module map and installs it last.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from tests import c, tm, u

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = c.Tests.MARK.slow


class TestsFlextInfraLazyInitNoStandins:
    """No stand-in, deferred member, eager binding or removed name is emitted."""

    REMOVED_TEXT = (
        "deferred_members",
        "deferred_instances",
        "defer_lazy_instances",
        "defer_lazy_bases",
        "merge_lazy_imports",
        "build_lazy_import_map",
        "FlextLazyMember",
        "FlextLazyInstance",
        "if not TYPE_CHECKING",
    )

    @staticmethod
    def test_generated_initializer_is_a_pure_map_installed_last(
        tmp_path: Path,
    ) -> None:
        """A facade root publishes name to module and ends with the installer."""
        repository_root, package_root = u.Tests.demo_lazy_init_workspace(tmp_path)
        u.Tests.write_lazy_init_namespace_module(
            package_root / "models.py",
            class_name="FlextModelsDemo",
            alias="m",
            docstring="Models.",
        )

        tm.that(u.Tests.run_lazy_init(repository_root), eq=0)
        content = u.Tests.generated_init(package_root)

        tm.that(content, has='"m": ".models"')
        literal = content.index("_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {")
        names = content.index("__all__ = tuple(_LAZY_IMPORTS)")
        installer = content.index("install_lazy_exports(\n")
        tm.that(literal < names < installer, eq=True)
        for removed in TestsFlextInfraLazyInitNoStandins.REMOVED_TEXT:
            tm.fail(removed in content, msg=removed)
        tail = content.rstrip().splitlines()[-1]
        tm.that(tail, eq=")")
        tm.that(content.rstrip().rpartition("install_lazy_exports(")[0], ne="")
        tm.that(
            content.rstrip().rpartition("install_lazy_exports(")[2],
            has="public_exports=__all__,",
        )

    @staticmethod
    def test_generator_refuses_a_removed_lazy_name() -> None:
        """Emitted text or a keyword naming a removed name raises, never ships."""
        refuse = u.Infra.lazy_init_refuse_removed
        for name in TestsFlextInfraLazyInitNoStandins.REMOVED_TEXT[:-1]:
            with u.Tests.raises(ValueError, match=name):
                refuse(f'_LAZY_IMPORTS = {{"{name}": ".owner"}}\n')
            with u.Tests.raises(ValueError, match=name):
                refuse(f"install_lazy_exports(__name__, globals(), {{}}, {name}=1)\n")
        refuse('_LAZY_IMPORTS = {"Public": ".owner"}\n')


__all__: list[str] = ["TestsFlextInfraLazyInitNoStandins"]
