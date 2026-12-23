"""The protocol projection cache serves only an unchanged input set.

ADR-028 Decision 16 R1 (amendment 2026-12-12): a persisted projection is
served only when every recorded source-view question answers alike and its key
(release, resolved configuration, Ruff normalizer) is unchanged; anything else
recomputes and replaces the entry. A hit reports itself and replays warnings.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from flext_infra import FlextInfraTestRunner
from tests import c, tm, u

pytestmark = FlextInfraTestRunner.nodes.mark.slow

_HIT = "protocol-projection: cache hit=1 miss=0\n"
_MISS = "protocol-projection: cache hit=0 miss=1\n"


class TestsProtocolProjectionCache:
    """Hit on unchanged inputs; recompute on source, config or entry change."""

    @staticmethod
    def _workspace(tmp_path: Path) -> tuple[Path, Path]:
        """Build one package declaring one model.

        Returns:
            The repository root and the package directory.

        """
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        name = package.name
        sources = {
            "_models/__init__.py": "",
            "_models/ingest.py": (
                "from flext_core import m\n"
                "class ModelsIngest:\n"
                "    class Packet(m.ContractModel):\n"
                "        visible: str\n"
                "__all__ = ['ModelsIngest']\n"
            ),
            "models.py": (
                f"from {name}._models.ingest import ModelsIngest\n"
                "class Models(ModelsIngest): pass\n"
                "m = Models\n__all__ = ['Models', 'm']\n"
            ),
            "_protocols/__init__.py": "",
            "protocols.py": "class Protocols: pass\np = Protocols\n"
            "__all__ = ['Protocols', 'p']\n",
        }
        for relative, source in sources.items():
            path = package / relative
            tm.ok(u.Cli.ensure_dir(path.parent))
            tm.ok(u.Cli.atomic_write_text_file(path, source))
        return root, package

    @staticmethod
    def _project(
        root: Path, capfd: FlextInfraTestRunner.nodes.CaptureFixture[str]
    ) -> tuple[Mapping[Path, str], frozenset[Path], str]:
        """Project once through a fresh native source project.

        Returns:
            The projected sources, the retired modules and the run's output.

        """
        capfd.readouterr()
        with u.Infra.facade_source_project(root) as binding:
            sources, retired = tm.ok(
                u.Infra.protocol_model_projection_from_source(root, binding[0])
            )
        captured = capfd.readouterr()
        return dict(sources), retired, captured.out + captured.err

    @FlextInfraTestRunner.nodes.mark.slow
    def test_unchanged_inputs_are_served_identically(
        self, tmp_path: Path, capfd: FlextInfraTestRunner.nodes.CaptureFixture[str]
    ) -> None:
        """A second projection over unchanged inputs is a hit with equal output."""
        root, _package = self._workspace(tmp_path)
        first = self._project(root, capfd)
        second = self._project(root, capfd)
        tm.that(first[2], has=_MISS)
        tm.that(second[2], has=_HIT)
        tm.that(second[:2], eq=first[:2])
        tm.that("".join(first[0].values()), has="class Packet(")

    @FlextInfraTestRunner.nodes.mark.slow
    def test_changed_source_recomputes(
        self, tmp_path: Path, capfd: FlextInfraTestRunner.nodes.CaptureFixture[str]
    ) -> None:
        """An edited model is a miss whose projection carries the edit."""
        root, package = self._workspace(tmp_path)
        self._project(root, capfd)
        tm.ok(
            u.Cli.atomic_write_text_file(
                package / "_models" / "ingest.py",
                "from flext_core import m\n"
                "class ModelsIngest:\n"
                "    class Packet(m.ContractModel):\n"
                "        visible: str\n"
                "        hidden_total: int\n"
                "__all__ = ['ModelsIngest']\n",
            )
        )
        changed = self._project(root, capfd)
        tm.that(changed[2], has=_MISS)
        tm.that("".join(changed[0].values()), has="hidden_total")

    @FlextInfraTestRunner.nodes.mark.slow
    def test_changed_tool_configuration_recomputes(
        self, tmp_path: Path, capfd: FlextInfraTestRunner.nodes.CaptureFixture[str]
    ) -> None:
        """A Ruff configuration-only change is a new key, never a stale hit."""
        root, _package = self._workspace(tmp_path)
        self._project(root, capfd)
        tm.ok(
            u.Cli.atomic_write_text_file(
                root / "ruff.toml",
                f'extend = "{c.PYPROJECT_FILENAME}"\nline-length = 101\n',
            )
        )
        tm.that(self._project(root, capfd)[2], has=_MISS)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_corrupt_entry_recomputes_and_is_replaced(
        self, tmp_path: Path, capfd: FlextInfraTestRunner.nodes.CaptureFixture[str]
    ) -> None:
        """An invalid stored entry is a miss; the replacement then serves."""
        root, _package = self._workspace(tmp_path)
        first = self._project(root, capfd)
        key = tm.ok(u.Infra.protocol_projection_cache_key(root, None))
        tm.ok(
            u.Infra.derivation_cache_store(
                c.Infra.DerivationCache.PROTOCOL_PROJECTION,
                key,
                c.Infra.DERIVATION_CACHE_MODEL_SUFFIX,
                '{"inputs": [',
            )
        )
        recomputed = self._project(root, capfd)
        tm.that(recomputed[2], has=_MISS)
        tm.that(recomputed[:2], eq=first[:2])
        tm.that(self._project(root, capfd)[2], has=_HIT)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_hit_replays_recorded_warnings(
        self, tmp_path: Path, capfd: FlextInfraTestRunner.nodes.CaptureFixture[str]
    ) -> None:
        """A warning emitted while projecting is emitted again on the hit."""
        root, package = self._workspace(tmp_path)
        # A dotted stem names a module path the package tree does not hold.
        stray = package / "_models" / "stray.part.py"
        tm.ok(u.Cli.atomic_write_text_file(stray, "VALUE = 1\n"))
        warning = "protocol inventory skips a non-importable model module"
        first = self._project(root, capfd)
        second = self._project(root, capfd)
        tm.that(first[2], has=warning)
        tm.that(second[2], has=_HIT)
        tm.that(second[2], has=warning)


__all__: list[str] = ["TestsProtocolProjectionCache"]
