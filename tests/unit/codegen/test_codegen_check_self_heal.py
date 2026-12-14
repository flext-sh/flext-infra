"""A stale projected Makefile heals through its own `make check`.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from tests import c, tm, u

# The candidate checkout is set up from its committed locks before any item
# starts. Make test-full owns the native installer and conform boundary.
pytestmark = [c.Tests.MARK.slow, c.Tests.MARK.remote]

# The pre-ADR-037 recipe line: skipped under CHECK_PHASE=primary, so the stale
# Makefile itself can never regenerate anything.
_STALE_CHECK_LINE = (
    "\t@$(if $(filter Y,$(CI)),,$(if $(filter primary,$(CHECK_PHASE)),,"
    "$(SELF_MAKE) _builtin_gen_all && $(SELF_MAKE) _builtin_fix_all && "
    "$(SELF_MAKE) _builtin_fmt_all && ))\n"
)


class TestsFlextInfraCodegenCheckSelfHeal:
    """Exercise the workspace check owner through the generated dispatcher."""

    @staticmethod
    def test_primary_check_regenerates_a_stale_makefile(
        provisioned_infra_checkout: tuple[str, Path],
    ) -> None:
        """`make check` (primary) restores the canonical Makefile projection."""
        _, root = provisioned_infra_checkout
        makefile = root / c.Infra.MAKEFILE_FILENAME
        canonical = makefile.read_text(encoding="utf-8")
        lines = canonical.splitlines(keepends=True)
        converge = next(
            index
            for index, line in enumerate(lines)
            if line.strip().endswith("_builtin_converge_all)")
        )
        lines[converge] = _STALE_CHECK_LINE
        makefile.write_text("".join(lines), encoding="utf-8")

        process = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "check"],
                cwd=root,
                env={"CHECK_PHASE": "primary"},
            ),
        )

        tm.that(
            makefile.read_text(encoding="utf-8"),
            eq=canonical,
            msg=process.stdout + process.stderr,
        )
