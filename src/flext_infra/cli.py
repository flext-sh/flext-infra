"""CLI entrypoint for the canonical flext-infra command surface.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from collections.abc import Sequence

from flext_infra import c
from flext_infra.services import FlextInfraCliDispatchService


class FlextInfraCli(FlextInfraCliDispatchService):
    """Single CLI entry surface for every flext-infra command group."""

    @staticmethod
    def docs_main(args: Sequence[str] | None = None) -> int:
        """Run the docs group directly (``flext-docs`` == ``flext-infra docs``).

        Returns:
            The resulting ``int``.

        """
        cli_args = list(args) if args is not None else sys.argv[1:]
        return FlextInfraCli().main([c.Infra.CLI_GROUP_DOCS, *cli_args])

    @staticmethod
    def infra_main(args: Sequence[str] | None = None) -> int:
        """Run the canonical flext-infra CLI without profiling admission.

<<<<<<< 9664f19dbed5cc8c069d6e8c84a666c39db249cd
        The console script starts at ``FlextInfraMain``, which loads this
        command directly unless the settings request a profile.
=======
        The console script starts at ``FlextInfraMain``, which loads the
        profiler instead when the run asks for a capture.
>>>>>>> ed2c0eb8a0fcf25a2eea441679f353db989c8743

        Returns:
            The resulting ``int``.

        """
        return FlextInfraCli().main(args)


__all__: list[str] = ["FlextInfraCli"]
