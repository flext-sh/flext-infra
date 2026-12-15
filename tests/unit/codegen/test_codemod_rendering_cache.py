"""The codemod rendering cache serves only a rendering of unchanged inputs.

ADR-028 Decision 16 R1 (amendment 2026-12-12): the rendering key digests the
release, the spec, the tooling configuration, the manifest and every member
source, recomputed at each lookup; a hit reports itself, and a changed input
or an invalid entry renders again and replaces the entry.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import pytest

import flext_infra
from tests import c, config, p, tm, u
from tests.unit.codegen import TestsFlextInfraCodegenCiMatrixSupport

_HIT = "codemod-renderings: cache hit=1 miss=0\n"
_MISS = "codemod-renderings: cache hit=0 miss=1\n"


@flext_infra.FlextInfraTestRunner.nodes.mark.slow
class TestsFlextInfraCodemodRenderingCache(TestsFlextInfraCodegenCiMatrixSupport):
    """Hit on unchanged inputs; render again on a changed source or bad entry."""

    @staticmethod
    def _render(
        root: Path, capsys: pytest.CaptureFixture[str]
    ) -> tuple[p.Infra.CodemodNativeGenerated, str, str]:
        """Render once through a fresh workspace snapshot.

        Returns:
            The rendering, its input digest and the run's stderr.

        """
        capsys.readouterr()
        with u.Infra.codemod_workspace_snapshot(root) as snapshot:
            rendered = u.Infra.codemod_native_generated(
                snapshot, root, config.Infra.codegen.ast_grep, catalogs={}
            )
            digest = next(key for _root, key in snapshot.codemod_renderings)
        return rendered, digest, capsys.readouterr().err

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_unchanged_inputs_are_served_identically(
        self, rendered_project: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """A fresh snapshot over unchanged inputs is a hit with equal output."""
        root = rendered_project.absolute()
        first = self._render(root, capsys)
        second = self._render(root, capsys)
        tm.that(second[2], has=_HIT)
        tm.that(second[0], eq=first[0])

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_changed_source_or_invalid_entry_renders_again(
        self,
        rendered_project: Path,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """An edited member source is a new key; an invalid entry is a miss."""
        root = tmp_path / rendered_project.name
        u.Tests.reflink_copy_tree(rendered_project.absolute(), root)
        before = self._render(root, capsys)
        module = next((root / c.Infra.DEFAULT_SRC_DIR).rglob("*.py"))
        tm.ok(
            u.Cli.atomic_write_text_file(
                module,
                module.read_text(encoding=c.DEFAULT_ENCODING) + "\nEDITED = 1\n",
            )
        )
        edited = self._render(root, capsys)
        tm.that(edited[1], ne=before[1])
        tm.that(edited[2], has=_MISS)
        tm.ok(
            u.Infra.derivation_cache_store(
                c.Infra.DerivationCache.CODEMOD_RENDERING,
                edited[1],
                c.Infra.DERIVATION_CACHE_MODEL_SUFFIX,
                '{"utilities": ',
            )
        )
        repaired = self._render(root, capsys)
        tm.that(repaired[2], has=_MISS)
        tm.that(repaired[0], eq=edited[0])
        tm.that(self._render(root, capsys)[2], has=_HIT)


__all__: list[str] = ["TestsFlextInfraCodemodRenderingCache"]
