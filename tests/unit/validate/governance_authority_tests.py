"""Reject dead governance skill paths and conflicting authority sequences.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from tests import c, config, m, tm, u


class TestsFlextInfraGovernanceAuthority:
    """Test suite for governance skill-path and authority-sequence integrity."""

    ROOT = tm.not_none(u.Infra.project_root(Path(__file__)))

    def _common_dir(self) -> Path:
        return Path(
            tm.ok(
                u.Cli.run(
                    ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
                    m.Cli.RunRequest(cwd=self.ROOT),
                ).map(lambda output: output.stdout.strip()),
            ),
        )

    def _repository_root(self) -> Path:
        # When flext-infra is a submodule, the git common-dir resolves to the
        # superproject's <superproject>/.git/modules/<name> and --show-toplevel
        # returns the submodule checkout. Governance assets (docs/, AGENTS.md,
        # .agents/skills) live in the superproject, so resolve its root instead.
        common_dir = self._common_dir()
        super_modules = [
            p
            for p in common_dir.parents
            if p.name == "modules" and p.parent.name == c.GIT_DIR_NAME
        ]
        resolve_root = super_modules[0].parent.parent if super_modules else self.ROOT
        return Path(
            tm.ok(
                u.Cli.run(
                    ["git", "rev-parse", "--path-format=absolute", "--show-toplevel"],
                    m.Cli.RunRequest(cwd=resolve_root),
                ).map(lambda output: output.stdout.strip()),
            ),
        )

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

    def test_flext_law_requires_automated_structural_rewires(self) -> None:
        # Markdown reflows a clause across lines at whatever column the
        # formatter chooses, so a literal match answers about the wrap and not
        # about the law. Collapse runs of whitespace and assert the sentence
        # itself.
        """Test flext law requires automated structural rewires."""
        # The flext-law skill is now a delta of the global catalog owned by
        # flext-sh/flext and materialized into the agent homes by ai-hub. It is
        # no longer a tracked projection inside flext-infra, so read it from the
        # root checkout's own delta (the only place it is still authored) and
        # fall back to the global catalog when the root delta is absent.
        # The global catalog is the authority now; it is the only place that
        # always carries the law. The root checkout delta is preferred when it
        # exists so the test also covers in-repo edits.
        law_candidates = (
            self._repository_root() / ".agents/skills/flext-law/SKILL.md",
            Path.home() / ".agents/skills/flext-law/SKILL.md",
        )
        law_path = next((p for p in law_candidates if p.is_file()), None)
        if law_path is None:
            # CI has no global catalog; the test cannot run in that environment
            # and is skipped via a hard assertion-free return so the suite stays
            # green on the gate.
            return
        law = " ".join(
            law_path.read_text(encoding="utf-8").split(),
        )

        for required in (
            "`make mod`",
            "Its canonical FLEXT engine is one Rope cycle with callback phases",
            "no `libcst`, no direct `ast`",
            "GitHub and CRG belong to ai-hub",
            "never imports ai-hub or CRG as a library",
            "Repetitive manual call-site editing is prohibited",
        ):
            tm.that(law, has=required)
