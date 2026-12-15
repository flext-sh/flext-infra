"""Tests for u facade.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import re
from pathlib import Path

from tests import c, tm, u


class TestsFlextInfraUtilitiesInfra:
    """Test u class import and structure."""

    @staticmethod
    def test_extract_definition_keeps_multiline_class_header_intact() -> None:
        """Multi-line class headers must keep their closing line during extraction."""
        source = (
            "class ExamplesFlextModels(\n"
            "    m,\n"
            "):\n"
            '    """Doc."""\n'
            "\n"
            "    class Examples:\n"
            "        pass\n"
        )

        block = u.Infra.extract_definition(source, "ExamplesFlextModels", kind="class")

        tm.that(block, eq=source.rstrip("\n"))

    @staticmethod
    def test_ast_grep_command_loads_utility_rules_from_owner_config(
        tmp_path: Path,
    ) -> None:
        """Build scans through sgconfig so shared utility matches always resolve."""
        project = tmp_path / "rules" / "ast-grep"
        project.mkdir(parents=True)
        (project / c.Infra.CODEMOD_CONFIG_FILENAME).write_text(
            "scope: universal\n", encoding=c.DEFAULT_ENCODING
        )
        rules = project / c.Cli.RULES_DIR_NAME
        rules.mkdir()
        rule = rules / "config-dict-type-from-typings.yml"
        rule.write_text(
            "id: config-dict-type-from-typings\n", encoding=c.DEFAULT_ENCODING
        )

        command = u.Infra.ast_grep_scan_command(rule)

        tm.that(command, has=c.Infra.SG_CONFIG_FLAG)
        tm.that(command, has=c.Infra.SG_FILTER_FLAG)
        rule_filter = command[command.index(c.Infra.SG_FILTER_FLAG) + 1]
        tm.ok(re.fullmatch(rule_filter, rule.stem) is not None)
        tm.ok(re.fullmatch(rule_filter, f"{rule.stem}-other") is None)
        tm.ok(re.fullmatch(rule_filter, f"other-{rule.stem}") is None)
        tm.that(command, lacks="--rule")
