"""Facade provider election of the model-field protocol contract planner.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from pathlib import Path

import flext_infra
from flext_infra import infra
from tests import c, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraModelFieldContractImports:
    """A projected protocol annotation binds ``p`` from a package publishing it."""

    @staticmethod
    def _providers(source: str, name: str) -> tuple[str, ...]:
        """Collect every module the candidate imports ``name`` from.

        Returns:
            The provider modules of ``name`` in declaration order.

        """
        return tuple(
            node.module or ""
            for node in ast.walk(ast.parse(source))
            if isinstance(node, ast.ImportFrom)
            and any(alias.name == name for alias in node.names)
        )

    @classmethod
    def _planned_providers(
        cls, tmp_path: Path, package_parts: tuple[str, ...], imported: str
    ) -> tuple[str, ...]:
        """Plan one nested consumer and return the providers of its ``p``.

        Returns:
            The modules the planned consumer imports ``p`` from.

        """
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        namespace = package.name
        (package / "models.py").write_text(
            "class Models:\n    class Finding:\n        path: str = ''\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (package / "protocols.py").write_text(
            "class Protocols:\n    class Finding:\n        path: str\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (package / c.Infra.INIT_PY).write_text(
            f"from {namespace}.models import Models as m\n"
            f"from {namespace}.protocols import Protocols as p\n",
            encoding=c.DEFAULT_ENCODING,
        )
        nested = package
        for part in package_parts:
            nested /= part
            nested.mkdir()
            (nested / c.Infra.INIT_PY).write_text("", encoding=c.DEFAULT_ENCODING)
        consumer = nested / "base.py"
        source = (
            "from __future__ import annotations\n\n"
            f"from {namespace} import {imported}\n\n\n"
            "def relative(finding: m.Finding) -> m.Finding:\n"
            "    return finding\n"
        )
        consumer.write_text(source, encoding=c.DEFAULT_ENCODING)
        with infra.rope_workspace(root) as workspace:
            edits = tm.ok(
                u.Infra.plan_computed_model_field_contracts(
                    workspace, {consumer: source}, {"m.Finding": "p.Finding"}
                )
            )
        tm.that(tuple(edit.file_path for edit in edits), eq=(consumer,))
        updated = edits[0].updated_source
        tm.that(updated, has="finding: p.Finding")
        return cls._providers(updated, "p")

    @classmethod
    def test_nested_consumer_binds_the_letter_from_its_publishing_ancestor(
        cls, tmp_path: Path
    ) -> None:
        """A package that publishes no ``p`` is never elected as its provider."""
        providers = cls._planned_providers(tmp_path, ("services", "_checks"), "m")
        tm.that(providers, eq=("flext_test_project",))

    @classmethod
    def test_existing_root_binding_stays_the_only_provider(cls, tmp_path: Path) -> None:
        """A consumer already bound to the root facade gains no second provider."""
        providers = cls._planned_providers(tmp_path, ("services", "_checks"), "m, p")
        tm.that(providers, eq=("flext_test_project",))

    @classmethod
    def test_nearest_publishing_package_remains_the_provider(
        cls, tmp_path: Path
    ) -> None:
        """A module directly under the publishing package keeps that provider."""
        providers = cls._planned_providers(tmp_path, (), "m")
        tm.that(providers, eq=("flext_test_project",))
