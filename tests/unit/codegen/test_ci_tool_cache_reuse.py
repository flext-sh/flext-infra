"""Verify ci.yml reuses the declared tool caches and saves them on failure.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import MutableMapping

from flext_infra import config
from tests import c, t, tm, u


class TestsFlextInfraCiToolCacheReuse:
    """A cold tool cache must not be recomputed on every run."""

    @staticmethod
    def test_ci_reuses_and_saves_the_declared_tool_caches() -> None:
        """Test ci reuses and saves the declared tool caches."""
        spec = u.Tests.Ci.workflow_spec(
            dist="mcb",
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch="0.12.0-dev",
            ci_trigger_branches=u.Tests.Ci.ci_trigger_branches("0.12.0-dev"),
        )
        steps = u.Tests.Ci.ci_job_steps(u.Tests.render_ci_workflow(spec))
        named: MutableMapping[str, t.JsonMapping] = {}
        for step in steps:
            name = step.get("name")
            if isinstance(name, str):
                named[name] = step
        cache = config.Infra.codegen.github_actions["cache"]
        restore = named["Restore tool caches"]
        save = named["Save tool caches"]
        tm.that(restore.get("uses"), eq=f"{cache.repository}/restore@{cache.version}")
        tm.that(save.get("uses"), eq=f"{cache.repository}/save@{cache.version}")
        # A failing gate must still warm the next run.
        tm.ok("always()" in str(save.get("if")))
        restore_with = u.Cli.JSON_MAPPING_ADAPTER.validate_python(restore["with"])
        save_with = u.Cli.JSON_MAPPING_ADAPTER.validate_python(save["with"])
        restore_paths = str(restore_with["path"]).split()
        for directory in config.Infra.codegen.make.clean.cache_dirs:
            tm.ok(directory in restore_paths)
        # Save publishes exactly the key the restore step computed.
        tm.that(
            save_with["key"],
            eq="${{ steps.tool-cache.outputs.cache-primary-key }}",
        )
        # One path list for both steps; Mise shims never travel through the
        # cache (a restored shim names an earlier run's Mise binary, which Mise
        # refuses as unmanaged and warns once per tool).
        tm.that(str(save_with["path"]).split(), eq=restore_paths)
        tm.ok("!~/.local/share/mise/shims" in restore_paths)
