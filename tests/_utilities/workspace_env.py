"""Workspace profile and environment test utilities for flext-infra.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
import tempfile
from collections.abc import MutableMapping
from pathlib import Path

from flext_infra import config, u
from flext_infra.workspace import FlextInfraWorkspaceDetector
from tests import c, m, p, t, tm


class TestsFlextInfraUtilitiesWorkspaceEnv:
    """Workspace profile, ignore, and process-environment helpers."""

    @staticmethod
    def trust_mise_declaration(root: Path) -> None:
        """Trust the Mise declaration a fixture repository carries at ``root``.

        A scaffold renders its own declaration; Mise refuses to parse it for
        any tool resolved through it until it is trusted, as in a real clone.
        """
        reader = tm.ok(
            u.Infra.managed_mise_self(tm.not_none(u.Infra.project_root(Path(__file__))))
        )
        tm.ok(
            u.Cli.run(
                (str(reader), "trust", str(root / c.Infra.MISE_TOML_FILENAME)),
                m.Cli.RunRequest(cwd=root),
            ).map(lambda _: True)
        )

    @staticmethod
    def restore_env(name: str, original: str | None) -> None:
        """Restore one environment variable to its original value or remove it."""
        if original:
            os.environ[name] = original
        else:
            os.environ.pop(name, None)

    @staticmethod
    def mise_trusted_configs(repository: Path, home: Path) -> t.StrTuple:
        """Return the Mise configs a checkout's native runtime election reads.

        The repository's own config plus every ancestor config up to and
        including the first ancestor holding a ``pyproject.toml`` (the scope
        rule of the native resolution). HOME, its ancestors and ``/`` are never
        trusted.

        Returns:
            The config paths to trust, nearest first.

        """
        chain: list[Path] = [repository]
        for parent in repository.parents:
            chain.append(parent)
            if (parent / c.PYPROJECT_FILENAME).is_file():
                break
        return tuple(
            str(directory / c.Infra.MISE_TOML_FILENAME)
            for directory in chain
            if directory != home
            and directory not in home.parents
            and (directory / c.Infra.MISE_TOML_FILENAME).is_file()
        )

    @staticmethod
    def repository_profile(root: Path) -> c.Infra.MakeProfile:
        """Return the Make profile derived from the repository itself.

        Returns:
            The Make profile derived from the repository itself.

        """
        mode = tm.ok(FlextInfraWorkspaceDetector().detect(root))
        by_mode: MutableMapping[c.Infra.MakeProfile, c.Infra.MakeProfile] = {
            c.Infra.MakeProfile.WORKSPACE: c.Infra.MakeProfile.WORKSPACE,
            c.Infra.MakeProfile.STANDALONE: c.Infra.MakeProfile.STANDALONE,
        }
        return by_mode[mode]

    @staticmethod
    def ignore_patterns_for_profile(profile: c.Infra.MakeProfile) -> t.StrTuple:
        """Return every SSOT ignore pattern whose section targets *profile*.

        Taking the profile rather than a root lets a test state both sides of a
        profile-split rule from the SSOT alone. Deriving it from a path makes
        the same assertion depend on where the checkout happens to sit, which
        differs between the workspace and a standalone CI clone.

        Returns:
            Every SSOT ignore pattern whose section targets *profile*.

        """
        gitignore_sections: tuple[p.Infra.ScaffoldGitignoreSectionSpec, ...] = (
            config.Infra.codegen.gitignore_sections
        )
        return tuple(
            pattern
            for section in gitignore_sections
            if not section.profiles or profile in section.profiles
            for pattern in section.patterns
        )

    @staticmethod
    def ignore_patterns_for(root: Path) -> t.StrTuple:
        """Return the ignore patterns that apply to *root*'s declared profile.

        Returns:
            Every SSOT pattern whose section targets that profile.

        """
        return TestsFlextInfraUtilitiesWorkspaceEnv.ignore_patterns_for_profile(
            TestsFlextInfraUtilitiesWorkspaceEnv.repository_profile(root),
        )

    @staticmethod
    def is_tracked_under(rendered: str, relative_path: str) -> bool:
        """Return whether git tracks *relative_path* under *rendered*.

        Ignore semantics are subtle (ordering, negation, directory
        prefixes), so the question is delegated to git itself against a
        throwaway repository, never reimplemented here.

        Returns:
            ``True`` when git would track the path.

        """
        with tempfile.TemporaryDirectory() as raw_root:
            probe_root = Path(raw_root)
            tm.ok(
                u.Cli.run(
                    ["git", "init", "-q", str(probe_root)], m.Cli.RunRequest()
                ).map(lambda _: True)
            )
            (probe_root / c.Infra.GITIGNORE).write_text(rendered, encoding="utf-8")
            target = probe_root / relative_path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("", encoding="utf-8")
            # `git check-ignore` exits 0 when the path IS ignored, so a
            # failed run is the success case for a tracked artifact.
            probe: p.Cli.CommandOutput = tm.ok(
                u.Cli.run(
                    ["git", "check-ignore", "-q", relative_path],
                    m.Cli.RunRequest(check=False, cwd=probe_root),
                ),
            )
        code = probe.outcome.raw_return_code
        tm.that(code in {0, 1}, truth=True)
        return code == 1


__all__: list[str] = ["TestsFlextInfraUtilitiesWorkspaceEnv"]
