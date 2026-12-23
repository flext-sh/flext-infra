"""Retire legacy root ast-grep projections without removing authored catalogs.

Copyright (c) 2026 Datacosmos. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra import config
from flext_infra.codegen import FlextInfraCodegenConform
from tests import c, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraSgconfigRetirement:
    """Publish bounded retirement while retaining live rule sources."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("content", "expected_retirement"),
        [
            *(
                flext_infra.FlextInfraTestRunner.nodes.param(
                    f"{evidence}\nruleDirs: [ast-grep-rules]\n",
                    True,
                    id=f"declared-variant-{index}",
                )
                for index, evidence in enumerate(
                    next(
                        retired.evidence
                        for retired in config.Infra.codegen.retired_projections
                        if not isinstance(retired, str)
                        and retired.path == c.Infra.CODEMOD_CONFIG_FILENAME
                    )
                )
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "# Authored local catalog.\nruleDirs: [ast-grep-rules]\n",
                False,
                id="authored",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "# @flext-managed: continuous\nruleDirs: [ast-grep-rules]\n",
                False,
                id="incomplete-owner-proof",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                "# @flext-managed: continuous\n"
                "# @flext-regenerate: make gen\n"
                "# @flext-ssot: another/config/codegen.yaml\n"
                "# @flext-maintenance: edit the SSOT and regenerate; "
                "never edit its projections\n"
                "ruleDirs: [ast-grep-rules]\n",
                False,
                id="foreign-owner-proof",
            ),
        ],
    )
    def test_only_legacy_root_projection_retires_once(
        infra_git_repo: Path,
        content: str,
        *,
        expected_retirement: bool,
    ) -> None:
        """Retire complete owner proofs once and preserve every other exact byte."""
        root = infra_git_repo
        u.Tests.standalone_workspace(root, config.Infra.name)
        projection = root / c.Infra.CODEMOD_CONFIG_FILENAME
        original = content.encode(c.DEFAULT_ENCODING)
        projection.write_bytes(original)
        provider = (
            root
            / c.Infra.CODEMOD_RULES_RELPATH
            / "ast-grep"
            / c.Infra.CODEMOD_CONFIG_FILENAME
        )
        rule = b"id: authored\nlanguage: Python\nrule:\n  pattern: print($VALUE)\n"
        preserved = {
            provider: original,
            root / "ast-grep-rules" / "authored.yml": rule,
            provider.parent / "ast-grep-rules" / "authored.yml": rule,
        }
        for path, expected in preserved.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(expected)

        plans = tm.ok(
            FlextInfraCodegenConform.Generate.retired_projection_plans(
                root, c.Infra.MakeProfile.STANDALONE
            )
        )
        tm.that(
            {plan.path for plan in plans},
            eq={projection} if expected_retirement else set[Path](),
        )
        tm.ok(u.Infra.publish_codegen_plans(root, plans))
        tm.that(projection.exists(), eq=not expected_retirement)
        if not expected_retirement:
            tm.that(projection.read_bytes(), eq=original)
        for path, expected in preserved.items():
            tm.that(path.read_bytes(), eq=expected)
        tm.that(
            tm.ok(
                FlextInfraCodegenConform.Generate.retired_projection_plans(
                    root, c.Infra.MakeProfile.STANDALONE
                )
            ),
            eq=(),
        )
