"""Check and apply of ``refactor mod`` agree on rule selection and naming.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra import FlextInfraCli
from tests import c, m, t, tm, u


class TestsFlextInfraModCheckApplyParity:
    """Drive the public ``refactor mod`` route in inspection and apply modes."""

    _RULE_ID = "parity-demo"

    @classmethod
    def _declare_catalog(cls, root: Path) -> None:
        """Declare one project contract the selection can name."""
        rule = m.Infra.RopeContractRule(
            id=cls._RULE_ID,
            phase=c.Infra.SemanticCutoverPhase.CONTRACT_NORMALIZATION,
            pattern="${call}(${value})",
            goal="ascii(${value})",
            arguments={"call": "name=__builtins__.repr", "value": "scalar"},
        )
        tm.ok(
            u.Cli.yaml_dump(
                root / c.Infra.CODEMOD_ROPE_CONTRACTS_RELPATH,
                m.Infra.RopeContractRules(rules=(rule,)).model_dump(mode="json"),
            )
        )

    @staticmethod
    def _run(
        root: Path,
        capsys: t.Tests.CaptureFixture[str],
        *options: str,
    ) -> tuple[int, str]:
        """Invoke the public application route and capture its console.

        Returns:
            The exit code and the combined console text.

        """
        exit_code = FlextInfraCli.infra_main([
            "refactor",
            "mod",
            "--repository-root",
            str(root),
            *options,
        ])
        capture = capsys.readouterr()
        return exit_code, capture.out + capture.err

    @staticmethod
    def _split_module_workspace(tmp_path: Path) -> tuple[Path, Path]:
        """Provision a project owning one mechanically split numbered module.

        Returns:
            The repository root and the split module the naming campaign elects.

        """
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        u.Tests.provision_checkout(root)
        u.Tests.provision_runtime_environment(root)
        u.Tests.copy_tracked_mise_seeds(root)
        owner = "ExampleModelsProjectMetadata"
        source = package / f"{owner.lower()}_part_01.py"
        tm.ok(
            u.Cli.atomic_write_text_file(source, f"class {owner}Contract:\n    pass\n")
        )
        return root, source

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_check_plans_and_lists_the_module_naming_campaign(
        self,
        tmp_path: Path,
        capsys: t.Tests.CaptureFixture[str],
    ) -> None:
        """Inspection reports each planned module rename and publishes nothing."""
        root, source = self._split_module_workspace(tmp_path)
        self._declare_catalog(root)
        original = source.read_bytes()
        exit_code, console = self._run(root, capsys, "--check")
        tm.that(exit_code, ne=0, msg=console)
        tm.that(console, has="mod: rename module")
        tm.that(console, has=source.name)
        tm.that(console, has="1 pending module rename(s)")
        tm.that(source.read_bytes(), eq=original)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "options", [("--check",), ()]
    )
    def test_rule_selection_does_not_plan_module_naming(
        self,
        tmp_path: Path,
        capsys: t.Tests.CaptureFixture[str],
        options: tuple[str, ...],
    ) -> None:
        """One selected rule runs alone: the unselected naming campaign stays out."""
        root, source = self._split_module_workspace(tmp_path)
        self._declare_catalog(root)
        original = source.read_bytes()
        exit_code, console = self._run(
            root, capsys, *options, "--rule-ids", self._RULE_ID
        )
        tm.that(exit_code, eq=0, msg=console)
        tm.that(console, lacks="mod: rename module", msg=console)
        tm.that(console, lacks="pending module rename(s)")
        tm.that(source.read_bytes(), eq=original)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_check_reports_a_pending_contract_rewrite_that_apply_publishes(
        self,
        mod_workspace: Path,
        capsys: t.Tests.CaptureFixture[str],
    ) -> None:
        """Inspection fails on a pending contract rewrite; apply publishes it."""
        self._declare_catalog(mod_workspace)
        sample = mod_workspace / "sample.py"
        tm.ok(u.Cli.atomic_write_text_file(sample, "VALUE = repr(1)\n"))
        exit_code, console = self._run(mod_workspace, capsys, "--check")
        tm.that(exit_code, ne=0, msg=console)
        tm.that(console, has=f"mod: pending semantic publication {sample}")
        tm.that(sample.read_text(encoding=c.DEFAULT_ENCODING), eq="VALUE = repr(1)\n")
        exit_code, console = self._run(mod_workspace, capsys)
        tm.that(exit_code, eq=0, msg=console)
        published = sample.read_text(encoding=c.DEFAULT_ENCODING)
        tm.that(published, has="ascii(1)")
        tm.that(published, lacks="repr(1)")
