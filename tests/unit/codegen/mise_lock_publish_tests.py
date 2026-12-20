"""Exercise the fleet Mise lock publication of ``make upg`` through native Mise.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import shutil
from collections.abc import Mapping
from pathlib import Path
from typing import Annotated

import flext_infra
from flext_infra import config
from tests import c, m, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraMiseLockPublish:
    """Only a published lock may serve another identical manifest."""

    class PublishRenderContext(m.Value):
        """Declared inputs of the publication stage."""

        mise: Annotated[str, m.Field(description="Native Mise executable")]

    ROOT_MANIFEST = '[settings]\nlockfile = true\n[env]\nFLEXT_ROOT = "1"\n'
    DIFFERING_MANIFEST = '[settings]\nlockfile = true\n[env]\nFLEXT_MEMBER = "1"\n'
    UNRESOLVABLE_MANIFEST = (
        '[settings]\nlockfile = true\n[tools]\n"flext-absent-tool" = "1"\n'
    )
    # A real prior-format lock: native Mise migrates it on `lock --upgrade`,
    # while a comment-only file declares nothing and is left as it is.
    PRIOR_LOCK = "lockfile_version = 3\n"

    @staticmethod
    def environment(root: Path) -> Mapping[str, str]:
        """Confine native Mise state to the test checkout.

        Returns:
            The isolated Mise environment.

        """
        return {
            "HOME": str(root / "home"),
            "MISE_CONFIG_DIR": str(root / "home/mise-config"),
            "MISE_DATA_DIR": str(root / "home/mise-data"),
            "MISE_STATE_DIR": str(root / "home/mise-state"),
            "MISE_CACHE_DIR": str(root / "home/mise-cache"),
        }

    def _workspace(self, root: Path, members: Mapping[str, str]) -> None:
        """Render the publication stage over a root and its member checkouts."""
        (root / "home").mkdir(parents=True)
        mise = tm.not_none(shutil.which("mise"))
        # A manifest without tools does not create a lock. Exercise native
        # format migration with a real prior root lock before publication.
        (root / c.Infra.MISE_LOCK_FILENAME).write_text(
            "lockfile_version = 3\n", encoding=c.DEFAULT_ENCODING
        )
        manifests = {".": self.ROOT_MANIFEST, **members}
        declarations: list[str] = []
        for checkout, manifest in manifests.items():
            directory = root / checkout
            directory.mkdir(parents=True, exist_ok=True)
            (directory / c.Infra.MISE_TOML_FILENAME).write_text(
                manifest, encoding=c.DEFAULT_ENCODING
            )
            if checkout != ".":
                (directory / c.Infra.MISE_LOCK_FILENAME).write_text(
                    self.PRIOR_LOCK, encoding=c.DEFAULT_ENCODING
                )
                u.Tests.initialize_git_repo(directory)
                declarations.append(f'[submodule "{checkout}"]\n\tpath = {checkout}\n')
                # Only this checkout's manifest is trusted beforehand, as the
                # upgrade's reader does; a member's is the recipe's to trust.
                continue
            tm.ok(
                u.Cli.run(
                    [mise, "trust", str(directory / c.Infra.MISE_TOML_FILENAME)],
                    m.Cli.RunRequest(env=self.environment(root)),
                ).map(lambda _: True),
            )
        if declarations:
            (root / c.Infra.GITMODULES).write_text(
                "".join(declarations), encoding=c.DEFAULT_ENCODING
            )
        template_root = u.Infra.codegen_templates_root(config.Infra.codegen)
        for fragment in ("tool_bootstrap_recipe.j2", "submodule_setup_recipe.j2"):
            shutil.copyfile(template_root / "base" / fragment, root / fragment)
        template = root / "publish.j2"
        template.write_text(
            '{% from "tool_bootstrap_recipe.j2" import mise_lock_defines, '
            "mise_lock_changed, mise_lock_publish %}"
            '{% from "submodule_setup_recipe.j2" import governed_checkouts %}'
            "PROJECT_ROOT := $(CURDIR)\n"
            f"{{{{ mise_lock_defines('{c.Infra.MISE_LOCK_FILENAME}') }}}}\n"
            '{{ governed_checkouts("$(PROJECT_ROOT)") }}\n'
            "upg:\n"
            "\t+@set -eu; \\\n"
            "\t{{ mise_lock_changed('\"' ~ mise ~ '\"', '\"$(PROJECT_ROOT)\"') }} \\\n"
            "\t{{ mise_lock_publish('\"' ~ mise ~ '\"', '$(PROJECT_ROOT)', "
            f"'{c.Infra.MISE_TOML_FILENAME}', '{c.Infra.MISE_LOCK_FILENAME}') }}}}\n",
            encoding=c.DEFAULT_ENCODING,
        )
        recipe = tm.ok(
            u.Cli.template_render(
                template,
                self.PublishRenderContext(mise=mise),
            ),
        )
        (root / "Makefile").write_text(recipe, encoding=c.DEFAULT_ENCODING)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_identical_member_receives_root_lock_and_differing_resolves(
        self,
        tmp_path: Path,
    ) -> None:
        """One root resolution serves identical members; others lock natively."""
        self._workspace(
            tmp_path,
            {
                "identical": self.ROOT_MANIFEST,
                "differing": self.DIFFERING_MANIFEST,
                "duplicate": self.DIFFERING_MANIFEST,
            },
        )
        upgrade = tm.ok(
            u.Tests.run_isolated_make(
                ["upg"], cwd=tmp_path, env=self.environment(tmp_path)
            )
        )
        tm.that(
            u.Cli.process_succeeded(upgrade.outcome),
            eq=True,
            msg=upgrade.stdout + upgrade.stderr,
        )
        root_lock = (tmp_path / c.Infra.MISE_LOCK_FILENAME).read_bytes()
        identical = (tmp_path / "identical" / c.Infra.MISE_LOCK_FILENAME).read_bytes()
        differing = (tmp_path / "differing" / c.Infra.MISE_LOCK_FILENAME).read_text(
            encoding=c.DEFAULT_ENCODING
        )
        tm.that(identical, eq=root_lock)
        tm.that(upgrade.stdout, has="published Mise lock from . ")
        tm.that(upgrade.stdout.count("resolving distinct Mise manifest"), eq=1)
        duplicate = tmp_path / "duplicate" / c.Infra.MISE_LOCK_FILENAME
        tm.that(duplicate.read_text(encoding=c.DEFAULT_ENCODING), eq=differing)
        tm.that(differing, has="lockfile_version")
        tm.that(differing, lacks=self.PRIOR_LOCK.strip())
        staged = tmp_path.rglob(f".{c.Infra.MISE_LOCK_FILENAME}.publish.*")
        tm.that(list(staged), empty=True)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_tool_free_members_without_prior_locks(self, tmp_path: Path) -> None:
        """Native Mise can succeed without producing a lock for an empty tool set."""
        members = dict.fromkeys(("first", "second"), self.DIFFERING_MANIFEST)
        self._workspace(tmp_path, members)
        for member in members:
            (tmp_path / member / c.Infra.MISE_LOCK_FILENAME).unlink()
        upgrade = tm.ok(
            u.Tests.run_isolated_make(
                ["upg"], cwd=tmp_path, env=self.environment(tmp_path)
            )
        )
        tm.that(
            u.Cli.process_succeeded(upgrade.outcome),
            eq=True,
            msg=upgrade.stdout + upgrade.stderr,
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_publication_honors_git_boolean_without_touching_excluded_lock(
        self, tmp_path: Path
    ) -> None:
        """Only governed members receive a lock from the root."""
        self._workspace(
            tmp_path,
            {"excluded": self.ROOT_MANIFEST, "included": self.ROOT_MANIFEST},
        )
        u.Tests.git_bootstrap(
            tmp_path,
            (
                "config",
                "-f",
                c.Infra.GITMODULES,
                "submodule.excluded.flext-managed",
                "off",
            ),
        )

        upgrade = tm.ok(
            u.Tests.run_isolated_make(
                ["upg"], cwd=tmp_path, env=self.environment(tmp_path)
            )
        )

        tm.that(
            u.Cli.process_succeeded(upgrade.outcome),
            eq=True,
            msg=upgrade.stdout + upgrade.stderr,
        )
        lock = c.Infra.MISE_LOCK_FILENAME
        tm.that(upgrade.stdout, has="published Mise lock from . ")
        tm.that(
            (tmp_path / "included" / lock).read_bytes(),
            eq=(tmp_path / lock).read_bytes(),
        )
        tm.that(
            (tmp_path / "excluded" / lock).read_text(encoding=c.DEFAULT_ENCODING),
            eq=self.PRIOR_LOCK,
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_failed_member_resolution_preserves_its_prior_lock(
        self,
        tmp_path: Path,
    ) -> None:
        """A member Mise cannot resolve fails upg and keeps its committed lock."""
        self._workspace(tmp_path, {"unresolvable": self.UNRESOLVABLE_MANIFEST})
        upgrade = tm.ok(
            u.Tests.run_isolated_make(
                ["upg"], cwd=tmp_path, env=self.environment(tmp_path)
            )
        )
        tm.fail(u.Cli.process_succeeded(upgrade.outcome))
        tm.that(
            (tmp_path / "unresolvable" / c.Infra.MISE_LOCK_FILENAME).read_text(
                encoding=c.DEFAULT_ENCODING
            ),
            eq=self.PRIOR_LOCK,
        )
