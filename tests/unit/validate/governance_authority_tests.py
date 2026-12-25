"""Keep the Markdown projection equal to its declared policy.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from flext_infra import config
from tests import c, tm, u


class TestsFlextInfraGovernanceAuthority:
    """Test suite for the governed Markdown projection."""

    ROOT = tm.not_none(u.Infra.project_root(Path(__file__)))

    def test_markdown_does_not_suppress_strict_rules(self) -> None:
        """The native projection keeps the declared strict rules active."""
        markdown_config = u.Tests.toml_payload(
            (self.ROOT / c.Infra.MARKDOWN_CONFIG_FILENAME).read_text(encoding="utf-8"),
        )
        disabled = u.Tests.toml_strings(
            u.Tests.toml_mapping(markdown_config["global"])["disable"]
        )
        for rule in ("MD012", "MD050", "MD064", "MD075"):
            tm.that(rule in disabled, eq=False)
        line_length = u.Tests.toml_mapping(markdown_config["MD013"])["line_length"]
        tm.that(line_length, eq=u.Infra.docs_markdown_line_length(config.Infra.tooling))

    def test_markdown_projection_follows_the_typed_policy(self) -> None:
        """The single rumdl projection preserves every declared rule."""
        policy = u.Infra.load_tooling_inputs(self.ROOT).unwrap().document.tools.markdown
        rules = u.Infra.configuration_pairs(policy.rules)
        native = u.Tests.toml_payload(
            (self.ROOT / c.Infra.MARKDOWN_CONFIG_FILENAME).read_text(encoding="utf-8")
        )
        global_options = u.Tests.toml_mapping(native["global"])
        disabled = u.Tests.toml_strings(global_options["disable"])
        codegen = u.Infra.load_codegen_inputs(self.ROOT).unwrap().spec
        tm.that(
            global_options["exclude"],
            eq=sorted(dict.fromkeys(codegen.markdown_exclude_globs)),
        )
        tm.that(global_options.get("extend-enable"), eq=["MD060"])
        tm.that(global_options["flavor"], eq=policy.flavor)
        md013 = u.Tests.toml_mapping(native["MD013"])
        tm.that({"strict", "stern"} & set(md013), eq=set())
        for name, value in rules.items():
            if isinstance(value, bool):
                tm.that(name in disabled, eq=not value)
            else:
                tm.that(native[name], eq=u.Tests.toml_mapping(value))
        for name, options in policy.native_settings:
            for key, value in u.Tests.toml_mapping(options).items():
                tm.that(u.Tests.toml_mapping(native[name])[key], eq=value)
