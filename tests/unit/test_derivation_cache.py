"""The derivation cache owner authenticates releases and never serves bad entries.

ADR-028 Decision 16 R1 (amendment 2026-12-12): every admitted cache keys on
the installed release identity, publishes atomically and treats an unreadable
entry as a miss.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from flext_infra import FlextInfraTestRunner
from tests import c, tm, u

# Real derivation-cache work dominates this module; measured 2.028 s at
# load5 55 against the 2 s ordinary budget (flext-0eqr6).
pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraDerivationCache:
    """Release identity, atomic publication and miss on unreadable entries."""

    @staticmethod
    def _distribution(site: Path, record: str, direct_url: str = "") -> None:
        """Install one minimal distribution's metadata into ``site``."""
        info = site / "demo_dist-1.0.dist-info"
        tm.ok(u.Cli.ensure_dir(info))
        files = {
            "METADATA": "Metadata-Version: 2.1\nName: demo-dist\nVersion: 1.0\n",
            "RECORD": record,
        }
        if direct_url:
            files[c.Infra.DISTRIBUTION_DIRECT_URL_FILE] = direct_url
        for name, text in files.items():
            tm.ok(u.Cli.atomic_write_text_file(info / name, text))

    def test_installed_files_change_the_release_identity(self, tmp_path: Path) -> None:
        """Another installed file hash is another release."""
        self._distribution(tmp_path, "demo/__init__.py,sha256=AAAA,1\n")
        before = u.Infra.derivation_release_identity("demo-dist", path=[str(tmp_path)])
        tm.that(
            u.Infra.derivation_release_identity("demo-dist", path=[str(tmp_path)]),
            eq=before,
        )
        self._distribution(tmp_path, "demo/__init__.py,sha256=BBBB,1\n")
        tm.that(
            u.Infra.derivation_release_identity("demo-dist", path=[str(tmp_path)]),
            ne=before,
        )

    def test_editable_sources_change_the_release_identity(self, tmp_path: Path) -> None:
        """An editable release is its source tree, not its unchanged record."""
        site = tmp_path / "site"
        sources = tmp_path / "src"
        module = sources / "demo" / "__init__.py"
        tm.ok(u.Cli.ensure_dir(module.parent))
        tm.ok(u.Cli.atomic_write_text_file(module, "VALUE = 1\n"))
        tm.ok(u.Cli.ensure_dir(site))
        tm.ok(u.Cli.atomic_write_text_file(site / "_demo.pth", f"{sources}\n"))
        self._distribution(
            site,
            "_demo.pth,sha256=AAAA,1\n",
            '{"url": "file:///demo", "dir_info": {"editable": true}}',
        )
        before = u.Infra.derivation_release_identity("demo-dist", path=[str(site)])
        tm.ok(u.Cli.atomic_write_text_file(module, "VALUE = 2\n"))
        tm.that(
            u.Infra.derivation_release_identity("demo-dist", path=[str(site)]),
            ne=before,
        )

    def test_editable_release_without_sources_fails(self, tmp_path: Path) -> None:
        """An editable install naming no source directory is not identified."""
        self._distribution(
            tmp_path,
            "",
            '{"url": "file:///demo", "dir_info": {"editable": true}}',
        )
        with FlextInfraTestRunner.nodes.raises(
            ValueError, match="names no source directory"
        ):
            u.Infra.derivation_release_identity("demo-dist", path=[str(tmp_path)])

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_key_authenticates_tool_and_configuration_bytes(tmp_path: Path) -> None:
        """Other tool bytes or configuration bytes are another key."""
        documents = tmp_path / "stage"
        tool = tmp_path / "scanner"
        tm.ok(u.Cli.ensure_dir(documents))
        tm.ok(u.Cli.atomic_write_text_file(documents / "config.yml", "a: 1\n"))
        tm.ok(u.Cli.atomic_write_text_file(tool, "release-a"))
        key = u.Infra.derivation_cache_key((tool,), documents)
        tm.that(u.Infra.derivation_cache_key((tool,), documents), eq=key)
        tm.ok(u.Cli.atomic_write_text_file(tool, "release-b"))
        retooled = u.Infra.derivation_cache_key((tool,), documents)
        tm.that(retooled, ne=key)
        tm.ok(u.Cli.atomic_write_text_file(documents / "config.yml", "a: 2\n"))
        tm.that(u.Infra.derivation_cache_key((tool,), documents), ne=retooled)

    @staticmethod
    def test_store_then_unreadable_entry_is_a_miss() -> None:
        """A stored entry is served; an undecodable one is a miss."""
        cache = c.Infra.DerivationCache.PROTOCOL_PROJECTION
        suffix = c.Infra.DERIVATION_CACHE_RECORDS_SUFFIX
        key = "derivation-cache-owner-probe"
        stored = tm.ok(u.Infra.derivation_cache_store(cache, key, suffix, "{}\n"))
        tm.that(u.Infra.derivation_cache_lookup(cache, key, suffix), eq="{}\n")
        # An undecodable fixture entry needs no durable atomic publication.
        stored.write_bytes(b"\xff\xfe\xfa")
        tm.that(u.Infra.derivation_cache_lookup(cache, key, suffix), eq=None)


__all__: list[str] = ["TestsFlextInfraDerivationCache"]
