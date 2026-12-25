"""Class nesting keeps the lazy process-wide singleton of a runtime module.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from tests import FlextInfraTestRunner, c, infra, p, tm, u

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraClassNestingLazySingleton:
    """An annotated singleton resolved by the module hook is module surface."""

    @staticmethod
    def _source(name: str, annotation: str, members: str) -> str:
        """Compose one runtime module around its owner class.

        Returns:
            The module source.

        """
        exports = ["Probe", *([name] if annotation else [])]
        return (
            '"""Probe module."""\n\n'
            "from __future__ import annotations\n\n"
            "from flext_core import m\n\n\n"
            "class Probe(m.ArbitraryTypesModel):\n"
            '    """Probe owner."""\n\n'
            '    name: str = "probe"\n\n\n'
            f"{annotation}{members}"
            f"__all__: list[str] = {exports!r}\n"
        )

    @staticmethod
    def _hook(name: str, action: str = "return Probe.fetch_global()") -> str:
        """Compose the module hook that resolves one name.

        Returns:
            The hook source.

        """
        return (
            "def __getattr__(name: str) -> Probe:\n"
            '    """Resolve the singleton on first read."""\n'
            f'    if name == "{name}":\n'
            f"        {action}\n"
            "    raise AttributeError(name)\n\n\n"
        )

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "stem", ["_config", "_settings", "api"]
    )
    def test_each_runtime_module_keeps_its_resolved_singleton(
        self, tmp_path: Path, stem: str
    ) -> None:
        """The annotation and its hook stay exactly as they are written."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        name = (
            u.Infra.package_alias(package_name=package.name)
            if stem == "api"
            else stem.removeprefix("_")
        )
        source = self._source(name, f"{name}: Probe\n\n\n", self._hook(name))
        planned = self._plan(root, package / f"{stem}.py", source)
        tm.that(tuple(tm.ok(planned)), eq=())

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("stem", "annotation", "members"),
        [
            FlextInfraTestRunner.nodes.param(*case, id=label)
            for label, case in {
                "foreign-type": ("_settings", "str", _hook("settings")),
                "foreign-type-without-hook": ("_settings", "str", ""),
                "missing-name-dropped": (
                    "_settings",
                    "Probe",
                    _hook("settings").replace("AttributeError(name)", "AttributeError"),
                ),
                "hook-alone": ("_settings", "", _hook("settings")),
                "other-name": ("_settings", "Probe", _hook("other")),
                "other-work": (
                    "_settings",
                    "Probe",
                    _hook("settings", "return Probe()"),
                ),
                "never-resolved": ("_settings", "Probe", ""),
                "extra-helper": (
                    "_settings",
                    "Probe",
                    _hook("settings") + "def helper() -> int:\n    return 1\n\n\n",
                ),
                "ordinary-module": ("probe", "Probe", _hook("settings")),
            }.items()
        ],
    )
    def test_any_other_module_member_is_still_refused(
        self, tmp_path: Path, stem: str, annotation: str, members: str
    ) -> None:
        """Only the exact singleton form is module surface."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        source = self._source(
            "settings",
            f"settings: {annotation}\n\n\n" if annotation else "",
            members,
        )
        planned = self._plan(root, package / f"{stem}.py", source)
        tm.that(tm.fail(planned), has="requires canonical declaration relocation")

    @staticmethod
    def _plan(
        root: Path, module: Path, source: str
    ) -> p.ResultView[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Plan class nesting for one module.

        Returns:
            The planned edits, or the refusal.

        """
        path = module.resolve()
        tm.ok(u.Cli.atomic_write_text_file(path, source))
        with infra.rope_workspace(root) as rope:
            return u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.CLASS_NESTING,
                rope_workspace=rope,
                sources={path: source},
            )


__all__: list[str] = ["TestsFlextInfraClassNestingLazySingleton"]
