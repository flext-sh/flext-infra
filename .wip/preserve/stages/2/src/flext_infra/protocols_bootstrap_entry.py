"""Script entrypoint: normalize protocol source, then invoke the public CLI.

Run it before the public CLI when legacy protocol source prevents package import::

    python -P src/flext_infra/protocols_bootstrap_entry.py ROOT -- codegen generate

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from importlib.metadata import EntryPoint
from pathlib import Path

from flext_infra import c, settings
from flext_infra._utilities import FlextInfraUtilitiesProtocolPublication
from flext_infra.protocols_bootstrap import (
    declared_protocol_package,
    normalize_model_alias_tree,
)


def main(argv: Sequence[str] | None = None) -> int:
    """Normalize protocol source, then optionally invoke the public CLI.

    Returns:
        The public CLI's exit status, or zero when only normalization was requested.

    Raises:
        ValueError: The repository-root argument is absent.

    """
    arguments = tuple(sys.argv[1:] if argv is None else argv)
    if not arguments:
        msg = "protocol bootstrap requires a repository root"
        raise ValueError(msg)
    root = Path(arguments[0]).resolve()
    publication = FlextInfraUtilitiesProtocolPublication
    initialized = publication.publish_protocol_family_inits(root)
    model_changed = normalize_model_alias_tree(root)
    changed = publication.normalize_protocol_tree(root)
    if (
        declared_protocol_package(
            root, (root / "pyproject.toml").read_text(encoding="utf-8")
        )
        == "flext_infra"
    ):
        publication.publish_protocol_facades(root)
    sys.stdout.write(f"normalized model alias fields: {len(model_changed)}\n")
    sys.stdout.write(f"normalized protocol modules: {len(changed)}\n")
    sys.stdout.write(f"published protocol family initializers: {len(initialized)}\n")
    if len(arguments) == 1:
        return 0
    command = arguments[2:] if arguments[1] == "--" else arguments[1:]
    sys.path.insert(0, str(root / "src"))
    start = c.Infra.CLI_START_COMMANDS[settings.Infra.profile]
    return int(EntryPoint(**start).load()(command))


if __name__ == "__main__":
    if not sys.flags.safe_path:
        msg = "protocol source bootstrap requires Python -P safe path"
        raise SystemExit(msg)
    raise SystemExit(main())
