"""Render the complete infrastructure help through the native dispatcher.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from flext_cli.help_projection import FlextCliHelpProjection

import flext_infra


def main() -> None:
    """Publish or verify every registered help page.

    Raises:
        RuntimeError: If the native dispatcher rejects a declared command.

    """
    paths: list[tuple[str, ...]] = [()]
    for group in flext_infra.c.Infra.CLI_GROUP_DESCRIPTIONS:
        paths.append((group,))
        if group != flext_infra.c.Infra.CLI_GROUP_RUN:
            paths.extend(
                (group, route.name)
                for route in flext_infra.FlextInfraCli.route_table_for(group)
            )
    pages: dict[str, str] = {}
    for path in paths:
        args = [*path, "--help"]
        with redirect_stdout(StringIO()) as output:
            status = flext_infra.FlextInfraCli().main(args)
        if status:
            msg = f"Native help failed for {args} with exit {status}"
            raise RuntimeError(msg)
        pages[" ".join(args)] = output.getvalue()
        if path in {(), (flext_infra.c.Infra.CLI_GROUP_RUN,)}:
            for flag in flext_infra.FlextInfraCli.help_flags:
                pages[" ".join((*path, flag))] = output.getvalue()
    FlextCliHelpProjection.publish(
        Path(__file__).resolve().parents[1] / "src" / "flext_infra" / "cli-help.json",
        pages,
        apply="--apply" in sys.argv[1:],
    )


if __name__ == "__main__":
    main()
