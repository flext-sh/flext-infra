"""Refused CLI profile destinations preserve existing artifacts.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from contextlib import chdir
from typing import TYPE_CHECKING

from flext_infra import FlextInfraCli, FlextInfraSettings
from tests import tm, u

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraProfileDestinationAdmission:
    """Admit CLI profile paths before replacing or publishing capture files."""

    @staticmethod
    def test_refused_destination_preserves_existing_artifacts(tmp_path: Path) -> None:
        """A destination outside reports fails without changing prior evidence."""
        root, _ = u.Tests.create_lazy_init_workspace(tmp_path)
        output = root / "profile.pstats"
        artifacts = {
            output: b"existing shared profile\n",
            root / "profile.previous-preserved.pstats": b"existing previous profile\n",
            root / "profile-preserved.pstats": b"existing immutable profile\n",
            root / "profile-preserved.pstats.txt": b"existing text report\n",
        }
        for path, content in artifacts.items():
            path.write_bytes(content)
        entries = frozenset(root.iterdir())
        previous = FlextInfraSettings.fetch_global().Infra
        FlextInfraSettings.update_global(
            Infra={"profile": True, "profile_output": str(output)}
        )
        try:
            with (
                chdir(root),
                u.Tests.raises(ValueError, match="cProfile path must stay under"),
            ):
                u.Tests.cli_in_process(FlextInfraCli.infra_main, ["--help"])
        finally:
            FlextInfraSettings.update_global(
                Infra={
                    "profile": previous.profile,
                    "profile_output": (
                        None
                        if previous.profile_output is None
                        else str(previous.profile_output)
                    ),
                }
            )
        for path, content in artifacts.items():
            tm.that(path.read_bytes(), eq=content)
        tm.that(frozenset(root.iterdir()), eq=entries)
