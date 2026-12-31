"""Configured CSV campaigns through the real public mod command.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import override

from tests import (
    FlextInfra,
    FlextInfraCli,
    FlextInfraCliModProgress,
    FlextInfraTestRunner,
    c,
    infra,
    m,
    p,
    t,
    tm,
    u,
)


@FlextInfraTestRunner.nodes.mark.usefixtures("isolated_gate_admission")
class TestsFlextInfraRenameCampaignMod:
    """Use separate processes and real config files, never patched owner state."""

    @staticmethod
    def _declare(config_dir: Path) -> None:
        config_dir.mkdir(exist_ok=True)
        (config_dir / "renames.csv").write_text(
            "old,new\ncampaign_token,campaign_renamed_token\n",
            encoding="utf-8",
        )
        (config_dir / c.Infra.INFRA_CONFIG_FILENAME).write_text(
            "Infra:\n  refactor_csv_campaigns:\n    campaigns:\n"
            "      - id: csv:campaign\n"
            "        csv: renames.csv\n"
            "        text_globs: ['**/*.md']\n"
            "        python_documentation: true\n",
            encoding="utf-8",
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_repository_owner_declares_the_compat_alias_cutover(
        infra_project_root: Path,
    ) -> None:
        """The shape-based alias rule has one declared semantic owner."""
        owners = tm.ok(u.Infra.load_refactor_csv_campaigns(infra_project_root)).owners
        compat = next(owner for owner in owners if owner.id == "semantic:compat-alias")
        tm.that(compat.phase, eq="compat-alias")

    @staticmethod
    def test_project_owner_overrides_packaged_owner(tmp_path: Path) -> None:
        """A project overlay replaces a universal owner by id."""
        config_dir = tmp_path / "config"
        config_dir.mkdir()
        (config_dir / "infra.yaml").write_text(
            "Infra:\n  refactor_csv_campaigns:\n    owners:\n"
            "      - id: semantic:cutover\n        kind: semantic\n"
            "        max_passes: 7\n",
            encoding="utf-8",
        )
        owners = tm.ok(u.Infra.load_refactor_csv_campaigns(tmp_path)).owners
        cutover = [owner for owner in owners if owner.id == "semantic:cutover"]
        tm.that(len(cutover), eq=1)
        tm.that(cutover[0].max_passes, eq=7)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("selector", "field", "value", "admitted"),
        [
            ("callback:census-inline", "callback", "census-inline", True),
            ("semantic:class-nesting", "phase", "class-nesting", True),
            ("callback:no-code", "callback", "no-code", False),
            ("semantic:no-code", "phase", "no-code", False),
            ("semantic:class-nesting", "phase", "facade-base", False),
            ("semantic:cutover", "callback", "census-inline", False),
            ("callback:census-inline", "phase", "class-nesting", False),
        ],
    )
    def test_owner_names_one_operation_that_the_code_runs(
        tmp_path: Path, selector: str, field: str, value: str, *, admitted: bool
    ) -> None:
        """A selector without an implementation is refused when the config loads."""
        target = tmp_path / c.CONFIG_DIR_NAME / c.Infra.INFRA_CONFIG_FILENAME
        tm.ok(u.Cli.ensure_dir(target.parent))
        target.write_text(
            "Infra:\n  refactor_csv_campaigns:\n    owners:\n"
            f"      - id: {selector}\n        kind: {selector.partition(':')[0]}\n"
            f"        {field}: {value}\n",
            encoding=c.DEFAULT_ENCODING,
        )
        loaded = u.Infra.load_refactor_csv_campaigns(tmp_path)
        tm.that(loaded.success, truth=admitted)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "selector",
        [
            "semantic:cutover",
            *(f"semantic:{phase}" for phase in c.Infra.SemanticCutoverPhase),
            *(f"callback:{callback}" for callback in c.Infra.ModCallback),
        ],
    )
    def test_every_declared_owner_resolves(mod_workspace: Path, selector: str) -> None:
        """Every name of both vocabularies loads and runs its operation."""
        kind, _, name = selector.partition(":")
        # The fixture module carries a deliberate defect that phases refuse.
        (mod_workspace / "sample.py").write_text(
            '"""Module every operation can plan."""\n\n'
            "from __future__ import annotations\n",
            encoding=c.DEFAULT_ENCODING,
        )
        if selector not in {
            owner.id
            for owner in tm.ok(
                u.Infra.load_refactor_csv_campaigns(mod_workspace)
            ).owners
        }:
            field = "phase" if kind == "semantic" else "callback"
            config_dir = mod_workspace / c.CONFIG_DIR_NAME
            tm.ok(u.Cli.ensure_dir(config_dir))
            (config_dir / c.Infra.INFRA_CONFIG_FILENAME).write_text(
                "Infra:\n  refactor_csv_campaigns:\n    owners:\n"
                f"      - id: {selector}\n        kind: {kind}\n"
                f"        {field}: {name}\n",
                encoding=c.DEFAULT_ENCODING,
            )
        request = m.Infra.ModCommand(
            repository_root=mod_workspace, rule_id=selector, dry_run_mode=True
        )
        tm.ok(infra.mod(request, FlextInfraCliModProgress()))

    @FlextInfraTestRunner.nodes.mark.parametrize("dry_run", [False, True])
    @FlextInfraTestRunner.nodes.mark.slow
    def test_selected_csv_inspection_preserves_source(
        self, tmp_path: Path, *, dry_run: bool
    ) -> None:
        """Selected CSV inspection reports pending edits without publishing."""
        mod_workspace, _package = u.Tests.create_lazy_init_workspace(tmp_path)
        self._declare(mod_workspace / c.CONFIG_DIR_NAME)
        guide = mod_workspace / "guide.md"
        guide.write_text("A campaign_token paragraph.\n", encoding=c.DEFAULT_ENCODING)
        original = tm.ok(u.Cli.atomic_read_binary_file_state(guide, required=True))
        request = m.Infra.ModCommand(
            repository_root=mod_workspace,
            rule_id="csv:campaign",
            check=not dry_run,
            dry_run_mode=dry_run,
        )
        tm.fail(
            infra.mod(request, FlextInfraCliModProgress()),
            has="retains 1 occurrence(s)",
        )
        tm.ok(u.Cli.atomic_verify_binary_file_states((original,)))

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("apply", [False, True])
    def test_public_mod_consumes_declared_text_campaign(
        self,
        mod_workspace: Path,
        *,
        apply: bool,
    ) -> None:
        """Test public mod consumes declared text campaign."""
        config_dir = mod_workspace / "config"
        self._declare(config_dir)
        (mod_workspace / "sample.py").write_text(
            '"""Document campaign_token without changing the runtime payload."""\n'
            "\nfrom __future__ import annotations\n"
            "\nclass ModWorkspaceSample:\n"
            '    PAYLOAD: str = "campaign_token"\n\n'
            '__all__ = ["ModWorkspaceSample"]\n',
            encoding="utf-8",
        )
        guide = mod_workspace / "guide.md"
        guide.write_text("A campaign_token paragraph.\n", encoding="utf-8")
        result = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-m",
                    "flext_infra",
                    "refactor",
                    "mod",
                    "--repository-root",
                    str(mod_workspace),
                    "--rule",
                    "csv:campaign",
                    *(() if apply else ("--check",)),
                ),
                m.Cli.RunRequest(check=False),
            ),
        )
        tm.that(u.Cli.process_succeeded(result.outcome), eq=apply, msg=result.stderr)
        if apply:
            tm.that(result.stdout, has="published file(s)")
        tm.that(
            guide.read_text(),
            eq="A campaign_renamed_token paragraph.\n"
            if apply
            else "A campaign_token paragraph.\n",
        )
        consumer = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-c",
                    (
                        "from sample import ModWorkspaceSample; "
                        "print(ModWorkspaceSample.PAYLOAD)"
                    ),
                ),
                m.Cli.RunRequest(cwd=mod_workspace),
            ),
        )
        tm.that(consumer.stdout, eq="campaign_token\n")

    @FlextInfraTestRunner.nodes.mark.slow
    def test_selected_csv_service_propagates_progress_exception(
        self, mod_workspace: Path
    ) -> None:
        """The selected CSV service leaves unexpected output failures intact."""
        self._declare(mod_workspace / c.CONFIG_DIR_NAME)
        guide = mod_workspace / "guide.md"
        original = "A campaign_token paragraph.\n"
        guide.write_text(original, encoding=c.DEFAULT_ENCODING)
        failure = RuntimeError("rename progress output is unavailable")
        reports: list[p.Infra.ApplyRenamesReport] = []

        class UnavailableProgress(FlextInfraCliModProgress):
            """Reject output after the native campaign produces its report."""

            @staticmethod
            @override
            def emit_rename(report: p.Infra.ApplyRenamesReport) -> None:
                reports.append(report)
                raise failure

        request = m.Infra.ModCommand(
            repository_root=mod_workspace,
            rule_id="csv:campaign",
            dry_run_mode=True,
        )
        with FlextInfraTestRunner.nodes.raises(RuntimeError) as caught:
            FlextInfra.mod(infra, request, UnavailableProgress())

        tm.ok(caught.value is failure)
        (report,) = reports
        tm.that(report.preview_diff, has="campaign_renamed_token")
        tm.that(guide.read_text(encoding=c.DEFAULT_ENCODING), eq=original)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_public_mod_renames_only_declared_field_binding(
        mod_workspace: Path,
    ) -> None:
        """A field campaign preserves unrelated members with the same spelling."""
        config_dir = mod_workspace / "config"
        config_dir.mkdir(exist_ok=True)
        (config_dir / "renames.csv").write_text(
            "old,new\nldif,Ldif\n", encoding="utf-8"
        )
        (config_dir / c.Infra.INFRA_CONFIG_FILENAME).write_text(
            "Infra:\n  refactor_csv_campaigns:\n    campaigns:\n"
            "      - id: csv:campaign\n"
            "        csv: renames.csv\n"
            "        rename_definitions: true\n"
            "        bindings: {'': ['sample.ModWorkspaceSample.Settings']}\n",
            encoding="utf-8",
        )
        source = mod_workspace / "sample.py"
        source.write_text(
            "from __future__ import annotations\n\n"
            "class ModWorkspaceSample:\n"
            "    class Settings:\n        ldif: str = 'configured'\n\n"
            "    class Client:\n        ldif: str = 'service'\n\n"
            "    @classmethod\n"
            "    def values(cls) -> tuple[str, str]:\n"
            "        settings = cls.Settings()\n"
            "        client = cls.Client()\n"
            "        return settings.ldif, client.ldif\n\n"
            "__all__ = ['ModWorkspaceSample']\n",
            encoding="utf-8",
        )
        original = source.read_bytes()
        preview = tm.ok(
            infra.apply_renames(
                m.Infra.ApplyRenamesInput(
                    repository_root=mod_workspace,
                    csv=str(config_dir / "renames.csv"),
                    roots=(str(mod_workspace),),
                    bindings={"": ("sample.ModWorkspaceSample.Settings",)},
                    rename_definitions=True,
                )
            )
        )
        tm.that(preview.preview_diff, has=f"--- {source}")
        tm.that(preview.preview_diff, has="settings.Ldif, client.ldif")
        tm.that(preview.preview_diff, lacks="client.Ldif")
        tm.that(source.read_bytes(), eq=original)
        result = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-m",
                    "flext_infra",
                    "refactor",
                    "mod",
                    "--repository-root",
                    str(mod_workspace),
                    "--rule",
                    "csv:campaign",
                ),
                m.Cli.RunRequest(check=False),
            ),
        )
        tm.that(u.Cli.process_succeeded(result.outcome), eq=True, msg=result.stderr)
        updated = source.read_text(encoding="utf-8")
        tm.that(updated, has="Ldif: str")
        tm.that(updated, has="settings.Ldif")
        tm.that(updated, has="client.ldif")
        consumer = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-c",
                    (
                        "from sample import ModWorkspaceSample; "
                        "print(ModWorkspaceSample.values())"
                    ),
                ),
                m.Cli.RunRequest(cwd=mod_workspace),
            ),
        )
        tm.that(consumer.stdout, eq="('configured', 'service')\n")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_repository_campaigns_preserve_prose_and_converge(
        repository_campaign_workspace: Path,
        infra_project_root: Path,
    ) -> None:
        """Repository campaigns preserve prose and converge."""
        mod_workspace = repository_campaign_workspace
        config_dir = infra_project_root / c.CONFIG_DIR_NAME
        campaigns = tm.ok(
            u.Infra.load_refactor_csv_campaigns(infra_project_root)
        ).campaigns
        tm.that(campaigns, empty=False)
        for index, campaign in enumerate(campaigns):
            rows = tm.ok(
                u.Cli.csv_loads(
                    (config_dir / campaign.csv).read_text(encoding="utf-8"),
                ),
            )
            pairs = tuple((row[0], row[1]) for row in rows[1:])
            mentions = "".join(f"- {old}\n" for old, _new in pairs)
            guide = mod_workspace / f"campaign_{index}.md"
            guide.write_text(
                "# Guide\n\nSurrounding prose remains.\n" + mentions,
                encoding="utf-8",
            )
            consumer = mod_workspace / f"consumer_{index}.py"
            consumer.write_text(f'"""{mentions}"""\n', encoding="utf-8")
            params = m.Infra.ApplyRenamesInput(
                csv=str(config_dir / campaign.csv),
                roots=(str(mod_workspace),),
                apply=True,
                text_globs=campaign.text_globs,
                python_documentation=campaign.python_documentation,
                exclude_globs=campaign.exclude_globs,
            )
            tm.ok(infra.apply_renames(params))
            for old, new in pairs:
                tm.that(guide.read_text(), has=f"- {new}\n")
                tm.that(guide.read_text(), lacks=f"- {old}\n")
            tm.that(guide.read_text(), has="Surrounding prose remains.\n")
            first = guide.read_bytes()
            second = tm.ok(infra.apply_renames(params))
            tm.that(second.files_changed, eq=0)
            tm.that(second.occurrences, eq=0)
            tm.that(guide.read_bytes(), eq=first)

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("csv", "roots"),
        [
            ("../outside.csv", ()),
            ("/outside.csv", ()),
            ("renames.csv", ("../outside",)),
            ("renames.csv", ("/outside",)),
            ("renames.csv", (r"C:\\outside",)),
        ],
    )
    def test_public_config_rejects_escaping_campaign_paths(
        self, mod_workspace: Path, csv: str, roots: tuple[str, ...]
    ) -> None:
        """A malformed campaign fails at config validation before source edits."""
        config_dir = mod_workspace / "config"
        self._declare(config_dir)
        (config_dir / c.Infra.INFRA_CONFIG_FILENAME).write_text(
            "Infra:\n  refactor_csv_campaigns:\n    campaigns:\n"
            "      - id: csv:campaign\n"
            f"        csv: {csv!r}\n"
            f"        roots: {list(roots)!r}\n"
            "        text_globs: ['**/*.md']\n",
            encoding="utf-8",
        )
        guide = mod_workspace / "guide.md"
        guide.write_text("A campaign_token paragraph.\n", encoding="utf-8")
        result = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-m",
                    "flext_infra",
                    "refactor",
                    "mod",
                    "--repository-root",
                    str(mod_workspace),
                ),
                m.Cli.RunRequest(check=False),
            ),
        )
        tm.fail(u.Cli.process_succeeded(result.outcome))
        tm.that(
            result.stderr + result.stdout,
            has="CSV campaign path must be relative and non-escaping",
        )
        tm.that(guide.read_text(encoding="utf-8"), eq="A campaign_token paragraph.\n")

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("escape", ["driver", "root"])
    def test_public_mod_rejects_symlink_escape_before_publication(
        self,
        mod_workspace: Path,
        tmp_path: Path,
        escape: str,
    ) -> None:
        """A relative declaration cannot follow a link outside its owner."""
        config_dir = mod_workspace / "config"
        self._declare(config_dir)
        outside = tmp_path / "outside"
        outside.mkdir()
        guide = outside / "guide.md"
        guide.write_text("A campaign_token paragraph.\n", encoding="utf-8")
        if escape == "driver":
            source = outside / "renames.csv"
            source.write_bytes((config_dir / "renames.csv").read_bytes())
            (config_dir / "renames.csv").unlink()
            (config_dir / "renames.csv").symlink_to(source)
            expected = "CSV campaign driver escapes config directory"
        else:
            (mod_workspace / "outside").symlink_to(outside, target_is_directory=True)
            (config_dir / c.Infra.INFRA_CONFIG_FILENAME).write_text(
                "Infra:\n  refactor_csv_campaigns:\n    campaigns:\n"
                "      - id: csv:campaign\n"
                "        csv: renames.csv\n"
                "        roots: [outside]\n"
                "        text_globs: ['**/*.md']\n",
                encoding="utf-8",
            )
            expected = "CSV campaign scan root escapes repository"
        result = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-m",
                    "flext_infra",
                    "refactor",
                    "mod",
                    "--repository-root",
                    str(mod_workspace),
                ),
                m.Cli.RunRequest(check=False),
            ),
        )
        tm.fail(u.Cli.process_succeeded(result.outcome))
        tm.that(result.stdout + result.stderr, has=expected)
        tm.that(guide.read_text(encoding="utf-8"), eq="A campaign_token paragraph.\n")

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("selector", ["csv:unknown"])
    def test_public_selected_rule_rejects_unknown_owners(
        self,
        mod_workspace: Path,
        capsys: t.Tests.CaptureFixture[str],
        selector: str,
    ) -> None:
        """All declared domains participate before any selected owner executes."""
        self._declare(mod_workspace / "config")
        sample = mod_workspace / "sample.py"
        source = "marker = dict()\n"
        tm.ok(u.Cli.atomic_write_text_file(sample, source))
        expected = f"unknown refactor mod rule selector: {selector}"
        tm.fail(
            infra.prepare_mod(
                m.Infra.ModCommand(repository_root=mod_workspace, rule_id=selector),
                FlextInfraCliModProgress(),
            ),
            has=expected,
        )
        code = FlextInfraCli.infra_main([
            "refactor",
            "mod",
            "--repository-root",
            str(mod_workspace),
            "--rule",
            selector,
        ])
        capture = capsys.readouterr()
        tm.that(code, ne=0)
        tm.that(capture.out + capture.err, has=expected)
        tm.that(sample.read_text(encoding=c.DEFAULT_ENCODING), eq=source)

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "changed",
        ["callback-catalogue", "csv-driver", "text-catalogue"],
    )
    def test_selected_mod_refuses_input_changes_while_waiting(
        self, mod_workspace: Path, changed: str
    ) -> None:
        """The admitted operation cannot silently acquire a new declaration."""
        config_dir = mod_workspace / c.CONFIG_DIR_NAME
        self._declare(config_dir)
        guide = mod_workspace / "guide.md"
        original = "A campaign_token paragraph.\n"
        guide.write_text(original, encoding=c.DEFAULT_ENCODING)
        match changed:
            case "callback-catalogue":
                selector = "callback:census-inline"
                target = config_dir / c.Infra.INFRA_CONFIG_FILENAME
                target.write_text(
                    "Infra:\n  refactor_csv_campaigns:\n    owners:\n"
                    "      - id: callback:census-inline\n"
                    "        kind: callback\n        callback: census-inline\n",
                    encoding=c.DEFAULT_ENCODING,
                )
            case "csv-driver":
                selector = "csv:campaign"
                target = config_dir / "renames.csv"
            case _:
                selector = "waiting-text-selection"
                target = mod_workspace / c.Infra.CODEMOD_TEXT_RULES_RELPATH
                tm.ok(u.Cli.ensure_dir(target.parent))
                target.write_text(
                    "rules:\n  - id: waiting-text-selection\n"
                    "    include: ['guide.md']\n"
                    "    find: 'campaign_token'\n    replace: 'renamed'\n",
                    encoding=c.DEFAULT_ENCODING,
                )
        request = m.Infra.ModCommand(repository_root=mod_workspace, rule_id=selector)
        progress = FlextInfraCliModProgress()
        prepared = tm.ok(infra.prepare_mod(request, progress))
        target.write_text(
            target.read_text(encoding=c.DEFAULT_ENCODING) + "\n",
            encoding=c.DEFAULT_ENCODING,
        )
        tm.fail(infra.mod(request, progress, prepared=prepared), has=str(target))
        tm.that(guide.read_text(encoding=c.DEFAULT_ENCODING), eq=original)
