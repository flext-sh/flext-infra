"""Exercise the fleet Mise lock publication of ``make upg`` through native Mise.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import shutil
from collections.abc import Mapping
from pathlib import Path
from typing import Annotated

from flext_infra import config
from tests import c, m, tm, u

pytestmark = c.Tests.MARK.slow


class TestsFlextInfraMiseLockPublish:
    """Identical manifests receive the root lock; others resolve natively."""

    class PublishRenderContext(m.Value):
        """Declared inputs of the publication stage."""

        mise: Annotated[str, m.Field(description="Native Mise executable")]
        checkouts: Annotated[str, m.Field(description="Governed checkouts, root first")]

    ROOT_MANIFEST = '[settings]\nlockfile = true\n[env]\nFLEXT_ROOT = "1"\n'
    DIFFERING_MANIFEST = '[settings]\nlockfile = true\n[env]\nFLEXT_MEMBER = "1"\n'
    UNRESOLVABLE_MANIFEST = (
        '[settings]\nlockfile = true\n[tools]\n"flext-absent-tool" = "1"\n'
    )
    PRIOR_LOCK = "# prior member lock\n"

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
        manifests = {".": self.ROOT_MANIFEST, **members}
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
            tm.ok(
                u.Cli.run(
                    [mise, "trust", str(directory / c.Infra.MISE_TOML_FILENAME)],
                    m.Cli.RunRequest.model_validate({
                        **dict(m.Cli.ProcessOptions(env=self.environment(root)))
                    }),
                ).map(lambda _out: True),
            )
        template_root = u.Infra.codegen_templates_root(config.Infra.codegen)
        shutil.copyfile(
            template_root / "base" / "tool_bootstrap_recipe.j2",
            root / "tool_bootstrap_recipe.j2",
        )
        template = root / "publish.j2"
        template.write_text(
            '{% from "tool_bootstrap_recipe.j2" import mise_lock_changed, '
            "mise_lock_publish %}"
            "PROJECT_ROOT := $(CURDIR)\n"
            'GOVERNED_CHECKOUTS = root="$(PROJECT_ROOT)"; '
            'checkouts="{{ checkouts }}"\n'
            "upg:\n"
            "\t+@set -eu; \\\n"
            "\t{{ mise_lock_changed('\"' ~ mise ~ '\"', '\"$(PROJECT_ROOT)\"', "
            f"none, '{c.Infra.MISE_TOML_FILENAME}', none, none, "
            f"'{c.Infra.MISE_LOCK_FILENAME}') }}}} \\\n"
            "\t{{ mise_lock_publish('\"' ~ mise ~ '\"', '$(PROJECT_ROOT)', "
            f"'{c.Infra.MISE_TOML_FILENAME}', '{c.Infra.MISE_LOCK_FILENAME}') }}}}\n",
            encoding=c.DEFAULT_ENCODING,
        )
        recipe = tm.ok(
            u.Cli.template_render(
                template,
                self.PublishRenderContext(mise=mise, checkouts=" ".join(manifests)),
            ),
        )
        (root / "Makefile").write_text(recipe, encoding=c.DEFAULT_ENCODING)

    def test_identical_member_receives_root_lock_and_differing_resolves(
        self,
        tmp_path: Path,
    ) -> None:
        """One root resolution serves identical members; others lock natively."""
        self._workspace(
            tmp_path,
            {"identical": self.ROOT_MANIFEST, "differing": self.DIFFERING_MANIFEST},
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
        tm.that(upgrade.stdout, has="published the root Mise lock")
        tm.that(upgrade.stdout, has="manifest differs from the root")
        tm.that(differing, has="lockfile_version")
        tm.that(differing, lacks=self.PRIOR_LOCK.strip())
        staged = tmp_path.rglob(f".{c.Infra.MISE_LOCK_FILENAME}.publish.*")
        tm.that(list(staged), empty=True)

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
