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
            u.Cli.run_checked(
                [c.Infra.MISE, "trust", str(config)],
                options=m.Cli.ProcessOptions(env=dict(os.environ)),
            )
        )

        session_entries = [
            entry
            for entry in (state / "trusted-configs").iterdir()
            if entry.is_symlink() and entry.readlink().is_relative_to(tmp_path)
        ]
        tm.that(len(session_entries), eq=1)
        tm.that(state.is_relative_to(user_store.parent), eq=False)
        leaked = [
            entry
            for entry in (user_store.iterdir() if user_store.is_dir() else ())
            if entry.is_symlink() and entry.readlink().is_relative_to(tmp_path)
        ]
        tm.that(leaked, eq=[])
