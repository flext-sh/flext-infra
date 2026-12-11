"""The test session keeps Mise trust out of the user's store.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
from pathlib import Path

from tests import c, m, tm, u


class TestsFlextInfraSuiteMiseStateIsolation:
    """A trust write inside a test never reaches the user's Mise store."""

    @staticmethod
    @c.Tests.MARK.slow
    def test_trust_written_by_a_test_stays_in_session_state(tmp_path: Path) -> None:
        """A trust write lands in the session state, never in the user's store.

        Premise (flext-0eo4p): tests trusted throwaway checkouts in the user's
        store, leaving tens of thousands of dangling entries.
        """
        config = tmp_path / c.Infra.MISE_TOML_FILENAME
        config.write_text("[tools]\n", encoding=c.DEFAULT_ENCODING)
        state = Path(os.environ["MISE_STATE_DIR"])
        user_store = (
            Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
            / "mise"
            / "trusted-configs"
        )

        tm.ok(
            u.Cli.run(
                [c.Infra.MISE, "trust", str(config)],
                m.Cli.RunRequest.model_validate({
                    **dict(m.Cli.ProcessOptions(env=dict(os.environ)))
                }),
            ).map(lambda _out: True)
        )

        session_entries = [
            entry
            for entry in (state / "trusted-configs").iterdir()
            if entry.is_symlink() and entry.readlink().is_relative_to(tmp_path)
        ]
        tm.that(len(session_entries), eq=1)
        tm.that(state.is_relative_to(user_store.parent), eq=False)
        # Mise names a trust entry after the trusted path, so a leak can only
        # land under the session entry's own name; reading that name keeps the
        # check independent of how many entries the user's store holds.
        leaked = [
            user_store / entry.name
            for entry in session_entries
            if (user_store / entry.name).is_symlink()
        ]
        tm.that(leaked, eq=[])

    @staticmethod
    def test_session_trust_admits_the_checkout_runtime_election() -> None:
        """The isolated session still elects this checkout's native runtime.

        Premise (flext-0eo4p): session state hid the user's trust in the
        enclosing workspace manifest that a nested checkout's election reads.
        """
        repository = Path(__file__).resolve().parents[2]

        tm.ok(u.Infra.runtime_owner_root(repository))

    @staticmethod
    def test_trust_stops_at_the_enclosing_project(tmp_path: Path) -> None:
        """Ancestor configs beyond the enclosing project are never trusted.

        Premise (flext-0eo4p): trusting every ancestor up to ``/`` admitted
        configs the native election never reads.
        """
        outer = tmp_path / "outer"
        owner = outer / "owner"
        nested = owner / "nested"
        nested.mkdir(parents=True)
        for directory in (outer, owner, nested):
            (directory / c.Infra.MISE_TOML_FILENAME).write_text(
                "[tools]\n", encoding=c.DEFAULT_ENCODING
            )
        (owner / c.PYPROJECT_FILENAME).write_text(
            "[project]\n", encoding=c.DEFAULT_ENCODING
        )

        trusted = u.Tests.mise_trusted_configs(nested, tmp_path / "home")

        tm.that(
            trusted,
            eq=(
                str(nested / c.Infra.MISE_TOML_FILENAME),
                str(owner / c.Infra.MISE_TOML_FILENAME),
            ),
        )

    @staticmethod
    def test_trust_never_admits_home_or_its_ancestors(tmp_path: Path) -> None:
        """HOME and its ancestors are excluded even below no project manifest."""
        home = tmp_path / "home"
        repository = home / "repo"
        repository.mkdir(parents=True)
        for directory in (tmp_path, home, repository):
            (directory / c.Infra.MISE_TOML_FILENAME).write_text(
                "[tools]\n", encoding=c.DEFAULT_ENCODING
            )

        trusted = u.Tests.mise_trusted_configs(repository, home)

        tm.that(trusted, eq=(str(repository / c.Infra.MISE_TOML_FILENAME),))
