"""Check and apply of ``refactor mod`` agree on rule selection and naming.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from tests import FlextInfraCli, FlextInfraTestRunner, c, t, tm, u


class TestsFlextInfraModCheckApplyParity:
    """Drive the public ``refactor mod`` route in inspection and apply modes."""

    _RULE_ID = "parity-demo"

    @classmethod
    def _declare_catalog(cls, root: Path) -> None:
        """Declare one project contract the selection can name."""
        u.Tests.declare_repr_contract(root, cls._RULE_ID)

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

    @FlextInfraTestRunner.nodes.mark.slow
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

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("options", [("--check",), ()])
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

    @FlextInfraTestRunner.nodes.mark.slow
    def test_a_selected_owner_names_each_file_it_would_change(
        self, tmp_path: Path, capsys: t.Tests.CaptureFixture[str]
    ) -> None:
        """The refusal of a selected owner lists its files, not only their count."""
        root, source = self._split_module_workspace(tmp_path)
        family = source.parent / "_utilities"
        sources = {
            family / c.Infra.INIT_PY: '"""Utility family."""\n',
            family / "_sheet" / c.Infra.INIT_PY: '"""Sheet parts."""\n',
            family / "_sheet" / "writer.py": (
                '"""Writer part."""\n\n\n'
                "class ExampleUtilitiesSheetWriter:\n"
                '    """Write sheets."""\n\n'
                "    @staticmethod\n"
                "    def sheet_write(name: str) -> str:\n"
                '        """Write one sheet."""\n'
                "        return name\n"
            ),
        }
        for path, text in sources.items():
            tm.ok(u.Cli.ensure_dir(path.parent))
            tm.ok(u.Cli.atomic_write_text_file(path, text))
        exit_code, console = self._run(
            root, capsys, "--check", "--rule-ids", "callback:facade-components"
        )
        tm.that(exit_code, ne=0, msg=console)
        tm.that(console, has=["file change(s):", str(family / "sheet.py")])
        tm.that((family / "sheet.py").exists(), eq=False)

    @FlextInfraTestRunner.nodes.mark.slow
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
