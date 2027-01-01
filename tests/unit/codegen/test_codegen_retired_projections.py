"""Retired Python projections follow native repository source boundaries.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from tests import FlextInfraCodegenConform, FlextInfraTestRunner, c, config, m, t, tm, u

pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraCodegenRetiredProjections:
    """Exercise configured retirement through real plans and publication."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_retirement_evidence_preserves_literal_bytes() -> None:
        """Normalize the collection without changing any evidence payload."""
        evidence = ("  generated marker\nowner line\n", "unmarked legacy payload")
        retired = u.Cli.config_decode(
            {"path": "retired.txt", "evidence": list(evidence)},
            m.Infra.RetiredProjectionSpec,
        )

        tm.that(retired.evidence, eq=evidence)
        tm.that(
            m.Infra.RetiredProjectionSpec.model_validate_json(
                retired.model_dump_json()
            ),
            eq=retired,
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "evidence",
        [
            FlextInfraTestRunner.nodes.param([], id="empty-collection"),
            FlextInfraTestRunner.nodes.param([""], id="empty-variant"),
            FlextInfraTestRunner.nodes.param(
                ["ownership-proof", ""], id="empty-additional-variant"
            ),
            FlextInfraTestRunner.nodes.param(
                "ownership-proof", id="scalar-is-not-a-collection"
            ),
        ],
    )
    def test_retirement_evidence_rejects_empty_variants(
        evidence: list[str] | str,
    ) -> None:
        """Every declared alternative must carry a nonempty ownership proof."""
        with FlextInfraTestRunner.nodes.raises(m.ValidationError, match="evidence"):
            m.Infra.RetiredProjectionSpec.model_validate({
                "path": "retired.txt",
                "evidence": evidence,
            })

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("content", "expected_retirement"),
        [
            *(
                FlextInfraTestRunner.nodes.param(
                    f"{evidence}\n" + ("2026.9.16\n" if "\n" in evidence else ""),
                    True,
                    id=f"declared-variant-{index}",
                )
                for retired in config.Infra.codegen.retired_projections
                if not isinstance(retired, str) and retired.path == "mise.version"
                for index, evidence in enumerate(retired.evidence)
            ),
            FlextInfraTestRunner.nodes.param(
                "# Authored release selection.\n0.0.0\n",
                False,
                id="authored-without-evidence",
            ),
            FlextInfraTestRunner.nodes.param(
                "# @flext-generated: upg\n0.0.0\n",
                False,
                id="incomplete-owner-proof",
            ),
            FlextInfraTestRunner.nodes.param(
                "# @flext-generated: upg\n"
                "# @flext-owner: another/project/tool_bootstrap_recipe.j2\n"
                "0.0.0\n",
                False,
                id="foreign-owner-proof",
            ),
        ],
    )
    def test_mise_pin_retirement_uses_complete_declared_evidence(
        infra_git_repo: Path,
        content: str,
        *,
        expected_retirement: bool,
    ) -> None:
        """Publish each declared variant once and retain unrelated exact bytes."""
        root = infra_git_repo
        u.Tests.standalone_workspace(root, config.Infra.name)
        pin = root / "mise.version"
        original = content.encode(c.DEFAULT_ENCODING)
        pin.write_bytes(original)
        if expected_retirement:
            tm.that(
                sum(
                    evidence in content
                    for retired in config.Infra.codegen.retired_projections
                    if not isinstance(retired, str) and retired.path == pin.name
                    for evidence in retired.evidence
                ),
                eq=1,
            )

        plans = tm.ok(
            FlextInfraCodegenConform.Generate.retired_projection_plans(
                root, c.Infra.MakeProfile.STANDALONE
            )
        )
        tm.that(
            {plan.path for plan in plans},
            eq={pin} if expected_retirement else set[Path](),
        )
        tm.ok(u.Infra.publish_codegen_plans(root, plans))
        tm.that(pin.exists(), eq=not expected_retirement)
        if not expected_retirement:
            tm.that(pin.read_bytes(), eq=original)
        tm.that(
            tm.ok(
                FlextInfraCodegenConform.Generate.retired_projection_plans(
                    root, c.Infra.MakeProfile.STANDALONE
                )
            ),
            eq=(),
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("name", "content", "expected_retirement"),
        [
            FlextInfraTestRunner.nodes.param(
                ".codex/hooks.json",
                '{"command": "python3 ~/demo/.codex/aihub-hooks/start.py"}\n',
                True,
                id="codex-generated",
            ),
            FlextInfraTestRunner.nodes.param(
                ".codex/hooks.json",
                '{"command": "./scripts/authored.sh"}\n',
                False,
                id="codex-authored",
            ),
            *(
                FlextInfraTestRunner.nodes.param(
                    ".codex/hooks.json", evidence, True, id="codex-beads-wiring"
                )
                for retired in config.Infra.codegen.retired_projections
                if not isinstance(retired, str) and retired.path == ".codex/hooks.json"
                for evidence in retired.evidence
                if "\n" in evidence
            ),
            FlextInfraTestRunner.nodes.param(
                ".codex/hooks.json",
                '{"a": "bd codex-hook SessionStart", "b": "./authored.sh"}\n',
                False,
                id="codex-beads-beside-authored",
            ),
            FlextInfraTestRunner.nodes.param(
                ".codex/.hooks.json.agents-governance.json",
                '{"owner": "agents-governance"}\n',
                True,
                id="codex-manifest",
            ),
            FlextInfraTestRunner.nodes.param(
                ".opencode/plugins/aihub-governance.ts",
                'const CAPSULE = "AIHUB-GOVERNANCE-CAPSULE v1";\n',
                True,
                id="opencode-plugin",
            ),
            FlextInfraTestRunner.nodes.param(
                ".opencode/plugins/.aihub-governance.ts.agents-governance.json",
                '{"owner": "agents-governance"}\n',
                True,
                id="opencode-manifest",
            ),
        ],
    )
    def test_agent_hook_wiring_retires_only_with_its_generator_evidence(
        infra_git_repo: Path,
        name: str,
        content: str,
        *,
        expected_retirement: bool,
    ) -> None:
        """Remove machine hook wiring from a project; keep an authored file."""
        root = infra_git_repo
        u.Tests.standalone_workspace(root, config.Infra.name)
        wiring = root / name
        wiring.parent.mkdir(parents=True, exist_ok=True)
        wiring.write_text(content, encoding=c.DEFAULT_ENCODING)

        plans = tm.ok(
            FlextInfraCodegenConform.Generate.retired_projection_plans(
                root, c.Infra.MakeProfile.STANDALONE
            )
        )
        tm.that(
            {plan.path for plan in plans},
            eq={wiring} if expected_retirement else set[Path](),
        )
        tm.ok(u.Infra.publish_codegen_plans(root, plans))
        tm.that(wiring.exists(), eq=not expected_retirement)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("relative_root", [False, True])
    def test_python_retirement_preserves_authored_and_foreign_sources(
        infra_git_repo: Path,
        monkeypatch: t.Tests.MonkeyPatch,
        *,
        relative_root: bool,
    ) -> None:
        """Retire generated copies in arbitrary tiers once, within their owner."""
        root = infra_git_repo
        u.Tests.standalone_workspace(root, config.Infra.name)
        monkeypatch.chdir(root.parent)
        selected_root = Path(root.name) if relative_root else root
        pattern = next(
            entry
            for entry in config.Infra.codegen.retired_projections
            if isinstance(entry, str)
            and entry.startswith("**/")
            and entry.endswith(".py")
        )
        relative = Path(pattern.removeprefix("**/"))
        generated = tuple(
            root / tier / relative for tier in ("src/owner", "custom/tier")
        )
        authored = root / "examples/owner" / relative
        foreign = root / "nested-repository" / relative
        for path in (*generated, authored, foreign):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(
                f"# {c.Infra.TEMPLATE_GENERATED_MARKERS[0]}\n"
                if path != authored
                else '"""An authored capability contract."""\n',
                encoding=c.DEFAULT_ENCODING,
            )
        (root / "nested-repository" / c.PYPROJECT_FILENAME).write_text(
            "[project]\nname = 'foreign'\nversion = '1.0'\n",
            encoding=c.DEFAULT_ENCODING,
        )

        plans = tm.ok(
            FlextInfraCodegenConform.Generate.retired_projection_plans(
                selected_root, c.Infra.MakeProfile.STANDALONE
            )
        )
        tm.that({plan.path for plan in plans}, eq=set(generated))
        tm.ok(u.Infra.publish_codegen_plans(root, plans))
        for path in generated:
            tm.that(path.exists(), eq=False)
        tm.that(authored.is_file(), eq=True)
        tm.that(foreign.is_file(), eq=True)
        tm.that(
            tm.ok(
                FlextInfraCodegenConform.Generate.retired_projection_plans(
                    selected_root, c.Infra.MakeProfile.STANDALONE
                )
            ),
            eq=(),
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("first_line", "expected_retirement"),
        [
            FlextInfraTestRunner.nodes.param(
                "# Generated by `flext-infra codegen conform` for demo.",
                True,
                id="generated-header",
            ),
            FlextInfraTestRunner.nodes.param(
                "# Authored update policy.", False, id="authored"
            ),
            *(
                FlextInfraTestRunner.nodes.param(
                    f"# Authored update policy.\nnote: {marker}",
                    False,
                    id=f"authored-body-cites-{number}",
                )
                for number, marker in enumerate(c.Infra.TEMPLATE_GENERATED_MARKERS)
            ),
        ],
    )
    def test_dependabot_projection_retires_only_with_generated_header(
        infra_git_repo: Path,
        first_line: str,
        *,
        expected_retirement: bool,
    ) -> None:
        """Retire the generated Dependabot file; keep an authored one."""
        root = infra_git_repo
        u.Tests.standalone_workspace(root, config.Infra.name)
        projection = root / ".github" / "dependabot.yml"
        projection.parent.mkdir(parents=True, exist_ok=True)
        projection.write_text(
            f"{first_line}\nversion: 2\n", encoding=c.DEFAULT_ENCODING
        )

        plans = tm.ok(
            FlextInfraCodegenConform.Generate.retired_projection_plans(
                root, c.Infra.MakeProfile.STANDALONE
            )
        )
        tm.that(
            {plan.path for plan in plans},
            eq={projection} if expected_retirement else set[Path](),
        )
