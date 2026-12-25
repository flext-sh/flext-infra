"""Campaign publication across checkouts, and the strings a rename leaves alone.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
import sys
from typing import TYPE_CHECKING

from tests import (
    FlextInfraApplyRenames,
    FlextInfraCodemodSemanticApply,
    FlextInfraTestRunner,
    FlextInfraTransformersSemantic,
    c,
    infra,
    m,
    r,
    tm,
    u,
)

if TYPE_CHECKING:
    from pathlib import Path

    from tests import p

pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraRenameCampaignPublication:
    """A campaign stages every declared root and authenticates every input."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_one_projected_checkout_is_accepted_below_the_publication_root(
        tmp_path: Path,
    ) -> None:
        """The candidate keeps the common root and a checkout without package."""
        root, _package = u.Tests.create_lazy_init_workspace(
            tmp_path, project_name="flext-alpha", package_name="alpha_pkg"
        )
        u.Tests.provision_checkout(root)
        u.Tests.provision_runtime_environment(root)
        notes = tmp_path / "notes"
        notes.mkdir()
        u.Tests.initialize_git_repo(notes)
        guide = notes / "guide.md"
        guide.write_text("before\n", encoding=c.DEFAULT_ENCODING)
        before = tm.ok(u.Cli.atomic_read_binary_file_state(guide, required=True))
        seen: list[str] = []

        def accept(candidate: Path) -> p.Result[bool]:
            staged = candidate / "notes" / "guide.md"
            seen.append(staged.read_text(encoding=c.DEFAULT_ENCODING))
            return r[bool].ok(value=True)

        tm.ok(
            FlextInfraTransformersSemantic.publish_semantic_artifact_plans(
                (
                    m.Infra.CodegenFilePlan(
                        project=notes,
                        path=guide,
                        before=before,
                        desired_content=b"after\n",
                        desired_mode=before.mode,
                        owner="semantic",
                    ),
                ),
                repository_root=tmp_path,
                options=m.Infra.SemanticPublicationOptions(
                    validator=accept, projection_roots=(root,)
                ),
                publish=False,
            )
        )
        tm.that(seen, eq=["after\n"])

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_sibling_checkouts_publish_when_only_one_changes(tmp_path: Path) -> None:
        """The preview stages the common parent even when one checkout changes."""
        workspaces = tuple(
            u.Tests.create_lazy_init_workspace(
                tmp_path, project_name=f"flext-{name}", package_name=f"{name}_pkg"
            )
            for name in ("alpha", "beta")
        )
        for root, _package in workspaces:
            u.Tests.provision_checkout(root)
            u.Tests.provision_runtime_environment(root)
        provider = workspaces[0][1] / "provider.py"
        provider.write_text(
            '"""Provider."""\n'
            "class FlextProvider:\n"
            '    """Public provider declaration."""\n'
            '__all__ = ["FlextProvider"]\n',
            encoding=c.DEFAULT_ENCODING,
        )
        driver = tmp_path / "renames.csv"
        driver.write_text(
            "old,new\nFlextProvider,FlextRenamedProvider\n", encoding=c.DEFAULT_ENCODING
        )
        tm.ok(
            FlextInfraApplyRenames.run(
                m.Infra.ApplyRenamesInput(
                    repository_root=workspaces[0][0],
                    csv=str(driver),
                    roots=tuple(str(root) for root, _package in workspaces),
                    bindings={"": ("alpha_pkg.provider",)},
                    rename_definitions=True,
                    apply=True,
                )
            )
        )
        tm.that(
            provider.read_text(encoding=c.DEFAULT_ENCODING),
            has="class FlextRenamedProvider:",
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_documentation_checkout_publishes_with_a_package(tmp_path: Path) -> None:
        """A changed root without any package joins the staged candidate."""
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path, project_name="flext-alpha", package_name="alpha_pkg"
        )
        u.Tests.provision_checkout(root)
        u.Tests.provision_runtime_environment(root)
        provider = package / "provider.py"
        provider.write_text(
            '"""Provider."""\n'
            "class FlextProvider:\n"
            '    """Public provider declaration."""\n'
            '__all__ = ["FlextProvider"]\n',
            encoding=c.DEFAULT_ENCODING,
        )
        notes = tmp_path / "notes"
        notes.mkdir()
        u.Tests.initialize_git_repo(notes)
        guide = notes / "guide.md"
        guide.write_text("Use FlextProvider.\n", encoding=c.DEFAULT_ENCODING)
        driver = tmp_path / "renames.csv"
        driver.write_text(
            "old,new\nFlextProvider,FlextRenamedProvider\n", encoding=c.DEFAULT_ENCODING
        )
        tm.ok(
            FlextInfraApplyRenames.run(
                m.Infra.ApplyRenamesInput(
                    repository_root=root,
                    csv=str(driver),
                    roots=(str(root), str(notes)),
                    bindings={"": ("alpha_pkg.provider",)},
                    text_globs=("**/*.md",),
                    rename_definitions=True,
                    apply=True,
                )
            )
        )
        tm.that(
            provider.read_text(encoding=c.DEFAULT_ENCODING),
            has="class FlextRenamedProvider:",
        )
        tm.that(
            guide.read_text(encoding=c.DEFAULT_ENCODING),
            eq="Use FlextRenamedProvider.\n",
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_class_rename_refuses_every_dynamic_reference(tmp_path: Path) -> None:
        """A dotted class string the rename cannot follow stops it before effects."""
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path, project_name="flext-alpha", package_name="alpha_pkg"
        )
        u.Tests.provision_checkout(root)
        u.Tests.provision_runtime_environment(root)
        sources = {
            package / "definer.py": 'class LegacyType:\n    """Contract."""\n',
            package / "reader.py": (
                'PATHS = "alpha_pkg.definer.LegacyType", "alpha_pkg:LegacyType.part"\n'
                'NEAR = "alpha_pkg.definer.LegacyTypes"\n'
            ),
        }
        for path, text in sources.items():
            path.write_text(text, encoding=c.DEFAULT_ENCODING)
        driver = tmp_path / "renames.csv"
        driver.write_text(
            "old,new\nLegacyType,ModernType\n", encoding=c.DEFAULT_ENCODING
        )
        with FlextInfraTestRunner.nodes.raises(
            ValueError, match="rename leaves dynamic references"
        ) as refusal:
            FlextInfraApplyRenames.run(
                m.Infra.ApplyRenamesInput(
                    repository_root=root,
                    csv=str(driver),
                    roots=(str(root),),
                    bindings={"": ("alpha_pkg.definer",)},
                    rename_definitions=True,
                    apply=True,
                )
            )
        tm.that(str(refusal.value).count("reader.py:1:"), eq=2)
        tm.that(str(refusal.value).count(".py:"), eq=2)
        for path, text in sources.items():
            tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=text)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_module_rename_refuses_every_dynamic_reference(tmp_path: Path) -> None:
        """A dotted module string the rename cannot follow stops it before effects."""
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path, project_name="flext-provider", package_name="provider_pkg"
        )
        u.Tests.provision_checkout(root)
        u.Tests.provision_runtime_environment(root)
        owner = package / "owner.py"
        owner.write_text('"""Owner."""\n\nVALUE = 1\n', encoding=c.DEFAULT_ENCODING)
        consumers = {
            package / "loader.py": (
                '"""Load provider_pkg.owner lazily."""\n'
                "from importlib import import_module\n"
                'LOADED = import_module("provider_pkg.owner")\n'
                'NEAR = "provider_pkg.owners"\n'
                'ENTRY = "provider_pkg.owner:VALUE"\n'
            ),
            package / "cache.py": (
                '"""Read the loaded module."""\n'
                "import sys\n"
                "from provider_pkg import owner\n"
                "def cached(name: str) -> object:\n"
                '    """Return one attribute of the module."""\n'
                '    return sys.modules[f"provider_pkg.owner.{name}"], owner\n'
            ),
        }
        for path, text in consumers.items():
            path.write_text(text, encoding=c.DEFAULT_ENCODING)
        selections = m.Infra.SemanticRenameSelections(
            decisions=(
                m.Infra.SemanticRenameSelection(
                    qualified_name="provider_pkg.owner",
                    replacement_name="meaningful",
                    reason="Rename the module",
                ),
            )
        )
        with (
            infra.rope_workspace(root) as workspace,
            FlextInfraTestRunner.nodes.raises(
                ValueError, match="rename leaves dynamic references"
            ) as refusal,
        ):
            FlextInfraCodemodSemanticApply.build_rename_plan(
                root, workspace, selections
            )
        error = str(refusal.value)
        for reference in ("loader.py:3:", "loader.py:5:", "cache.py:6:"):
            tm.that(error, has=reference)
        # Prose and the longer name are not references.
        tm.that(error.count(".py:"), eq=3)
        tm.ok(owner.is_file())
        for path, text in consumers.items():
            tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=text)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_class_rename_changes_types_and_exports_only(mod_workspace: Path) -> None:
        """Quoted types and exports follow the class; every other text stays."""
        source = (
            "from __future__ import annotations\n"
            "from typing import Literal, cast\n"
            "import definer\n"
            "class @:\n"
            '    """The LegacyType contract."""\n'
            "    Part = int\n"
            "LIMIT = 1\n"
            '"""Attribute documentation about LegacyType."""\n'
            '__all__ = ["@"]\n'
            '__all__.extend(["@"])\n'
            # Python does not end a line at these two characters.
            'BREAKS = "\x85\u2028"; ROW = {"LegacyType": "LegacyType"}\n'
            'def read(value: "@ | None") -> "@.Part":\n'
            '    return cast("@.Part", value)\n'
            'def dotted(value: "definer.@") -> "Literal[\'LegacyType\']":\n'
            '    return "LegacyType"\n'
            'TABLE: tuple[tuple[str, int], ...] = (("LegacyType", 1),)\n'
            'KEPT = LIMIT == "LegacyType" or ValueError("LegacyType", ["LegacyType"])\n'
            'TEXT = f"LegacyType {@.__name__}"  # LegacyType\n'
        )
        definer = mod_workspace / "definer.py"
        definer.write_text(
            source.replace("@", "LegacyType"), encoding=c.DEFAULT_ENCODING
        )
        driver = mod_workspace / "renames.csv"
        driver.write_text(
            "old,new\nLegacyType,ModernType\n", encoding=c.DEFAULT_ENCODING
        )
        tm.ok(
            FlextInfraApplyRenames.run(
                m.Infra.ApplyRenamesInput(
                    csv=str(driver),
                    roots=(str(mod_workspace),),
                    bindings={"": ("definer",)},
                    rename_definitions=True,
                    apply=True,
                )
            )
        )
        renamed = definer.read_text(encoding=c.DEFAULT_ENCODING)
        expected = source.replace("@", "ModernType")
        # Publication formats the file: compare syntax, then names in comments too.
        tm.that(ast.unparse(ast.parse(renamed)), eq=ast.unparse(ast.parse(expected)))
        tm.that(renamed.count("ModernType"), eq=expected.count("ModernType"))
        tm.ok(u.Cli.run((sys.executable, str(definer))))

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_text_globs_never_change_a_python_source(mod_workspace: Path) -> None:
        """A campaign without bindings edits prose only, whatever its globs match."""
        guide = mod_workspace / "guide.md"
        guide.write_text("Use campaign_token.\n", encoding=c.DEFAULT_ENCODING)
        module = mod_workspace / "reader.py"
        source = '"""Read campaign_token."""\n\ncampaign_token = "campaign_token"\n'
        module.write_text(source, encoding=c.DEFAULT_ENCODING)
        driver = mod_workspace / "renames.csv"
        driver.write_text(
            "old,new\ncampaign_token,campaign_renamed_token\n",
            encoding=c.DEFAULT_ENCODING,
        )
        tm.ok(
            FlextInfraApplyRenames.run(
                m.Infra.ApplyRenamesInput(
                    csv=str(driver),
                    roots=(str(mod_workspace),),
                    text_globs=("**/*.py", "**/*.md"),
                    apply=True,
                )
            )
        )
        tm.that(module.read_text(encoding=c.DEFAULT_ENCODING), eq=source)
        tm.that(
            guide.read_text(encoding=c.DEFAULT_ENCODING),
            eq="Use campaign_renamed_token.\n",
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_catalogue_drift_refuses_candidate_without_overwriting_consumer(
        mod_workspace: Path,
    ) -> None:
        """A catalogue drifting between acceptance and the lock refuses every effect."""
        target = mod_workspace / "guide.md"
        original = "A campaign_token keeps surrounding prose.\n"
        target.write_text(original, encoding=c.DEFAULT_ENCODING)
        (mod_workspace / "renames.csv").write_text(
            "old,new\ncampaign_token,campaign_renamed_token\n",
            encoding=c.DEFAULT_ENCODING,
        )
        catalogue = mod_workspace / "catalogue.yaml"
        catalogue.write_text("rules: []\n", encoding=c.DEFAULT_ENCODING)
        script = (
            "import sys\nfrom pathlib import Path\n"
            "from flext_infra import m, u\n"
            "from flext_infra.codemod import FlextInfraApplyRenames\n"
            "root = Path(sys.argv[1])\nchanged = False\n"
            "drifting = root / 'catalogue.yaml'\n"
            "state = u.Cli.atomic_read_binary_file_state("
            "drifting, required=True).unwrap()\n"
            "lock = u.Infra.mutation_lock_path(root).unwrap()\n"
            "def interfere(event, args):\n"
            "    global changed\n"
            "    if event == 'open' and str(args[0]) == str(lock) and not changed:\n"
            "        changed = True\n"
            "        drifting.write_text('rules: [concurrent]\\n')\n"
            "sys.addaudithook(interfere)\n"
            "result = FlextInfraApplyRenames.run(m.Infra.ApplyRenamesInput(\n"
            "    csv=str(root / 'renames.csv'), roots=(str(root),), apply=True,"
            " text_globs=('**/*.md',)), catalogue_inputs=(state,))\n"
            "assert changed\nassert result.failure\n"
            "msg = result.error\n"
            "assert 'atomic source changed: ' + str(drifting) in msg, msg\n"
        )
        tm.ok(
            u.Cli.run(
                (sys.executable, "-c", script, str(mod_workspace)), m.Cli.RunRequest()
            )
        )
        tm.that(target.read_text(encoding=c.DEFAULT_ENCODING), eq=original)
        tm.that(catalogue.read_text(encoding=c.DEFAULT_ENCODING), has="concurrent")


__all__: list[str] = ["TestsFlextInfraRenameCampaignPublication"]
