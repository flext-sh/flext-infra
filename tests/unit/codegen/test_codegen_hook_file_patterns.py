"""Preserve native file regexes through the generated Git-hook YAML.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import re
from pathlib import Path

import flext_infra
from tests import config, m, tm, u


class TestsFlextInfraCodegenHookFilePatterns:
    """Validate the rendered file filter through the public YAML consumer."""

    hook_template = (
        Path(__file__).resolve().parents[3]
        / "src/flext_infra/templates/project/base/.pre-commit-config.yaml.j2"
    )

    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("patterns", "matching_paths", "non_matching_paths"),
        [
            (
                (r"^owner's/.*\.py$",),
                ("owner's/module.py",),
                ("owners/module.py",),
            ),
            (
                (r"^src\\nested\\.*\.py$",),
                (r"src\nested\module.py",),
                ("src/nested/module.py",),
            ),
            (
                (r"^src/.*\.py$", r"^tests/.*\.py$"),
                ("src/module.py", "tests/test_module.py"),
                ("docs/module.py",),
            ),
            (
                ("^line\nbreak\\.py$",),
                ("line\nbreak.py",),
                ("line break.py",),
            ),
            (
                ("^line\rbreak\\.py$",),
                ("line\rbreak.py",),
                ("line break.py", "line\nbreak.py"),
            ),
            (
                ("^emoji-\U0001f600/.*\\.py$",),
                ("emoji-\U0001f600/module.py",),
                ("emoji-/module.py",),
            ),
            (
                ("^line\u0085break\\.py$",),
                ("line\u0085break.py",),
                ("line break.py", "line\nbreak.py"),
            ),
            (
                ("^line\u2028break\\.py$",),
                ("line\u2028break.py",),
                ("line break.py", "line\nbreak.py"),
            ),
            (
                ("^line\u2029break\\.py$",),
                ("line\u2029break.py",),
                ("line break.py", "line\nbreak.py"),
            ),
        ],
        ids=[
            "apostrophe",
            "backslashes",
            "alternatives",
            "line-feed",
            "carriage-return",
            "astral-unicode",
            "next-line",
            "line-separator",
            "paragraph-separator",
        ],
    )
    def test_file_patterns_survive_yaml_rendering(
        self,
        patterns: tuple[str, ...],
        matching_paths: tuple[str, ...],
        non_matching_paths: tuple[str, ...],
    ) -> None:
        """Loading the generated YAML retains the regex and its file matches."""
        payload = config.Infra.codegen.make.model_dump(
            mode="json", exclude_computed_fields=True
        )
        rows = u.Tests.json_rows(payload, "workflow")
        selected = next(
            row
            for row in rows
            if "pre_commit" in u.Cli.json_as_sequence(row["contexts"])
        )
        selected["pre_commit_files"] = list(patterns)
        payload["workflow"] = [*rows]
        payload["pre_commit"] = True
        make = m.Infra.MakeSpec.model_validate_json(tm.ok(u.Cli.json_dumps(payload)))
        identity = u.Cli.json_pick_str(selected, "identity")
        step = next(step for step in make.workflow if step.identity == identity)
        rendered = tm.ok(
            u.Cli.template_render(
                self.hook_template,
                m.Infra.MakeWorkflowRenderSpec(
                    dist="hook-pattern-consumer",
                    make=make,
                    docs_only_globs=config.Infra.codegen.docs_only_globs,
                ),
            )
        )
        document = tm.ok(u.Cli.yaml_parse(rendered))
        repositories = u.Cli.json_as_sequence(document["repos"])
        hooks = u.Cli.json_as_sequence(
            u.Cli.json_as_mapping(repositories[0])["hooks"],
        )
        hook = next(
            mapping
            for row in hooks
            if (mapping := u.Cli.json_as_mapping(row))["id"]
            == f"flext-pre-commit-{identity}"
        )
        actual = u.Cli.json_pick_str(hook, "files")
        tm.that(actual, eq="|".join(step.pre_commit_files))
        tm.that("always_run" in hook, eq=False)
        for path in matching_paths:
            tm.that(re.search(actual, path) is not None, eq=True)
        for path in non_matching_paths:
            tm.that(re.search(actual, path) is None, eq=True)

    def test_commit_hook_skips_tests_for_the_documentation_globs_ci_skips(self) -> None:
        """The tests row excludes exactly ``docs_only_globs``; no row else does."""
        codegen = config.Infra.codegen
        rendered = tm.ok(
            u.Cli.template_render(
                self.hook_template,
                m.Infra.MakeWorkflowRenderSpec(
                    dist="hook-pattern-consumer",
                    make=codegen.make,
                    docs_only_globs=codegen.docs_only_globs,
                ),
            )
        )
        document = tm.ok(u.Cli.yaml_parse(rendered))
        repositories = u.Cli.json_as_sequence(document["repos"])
        hooks = {
            u.Cli.json_pick_str(hook, "id"): hook
            for row in u.Cli.json_as_sequence(
                u.Cli.json_as_mapping(repositories[0])["hooks"],
            )
            if (hook := u.Cli.json_as_mapping(row))
        }
        tests = hooks.pop("flext-pre-commit-tests-primary")
        tm.that(tests["exclude"], eq={"glob": list(codegen.docs_only_globs)})
        tm.that("always_run" in tests, eq=False)
        tm.that(any("exclude" in hook for hook in hooks.values()), eq=False)
