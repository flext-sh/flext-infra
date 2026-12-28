"""Prove which commits reach the file-filtered rows of the generated Git hook.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
import shlex
import shutil
from pathlib import Path

from tests import FlextInfraTestRunner, c, config, m, t, tm, u

_TEMPLATES = (
    Path(__file__).resolve().parents[3]
    / "src"
    / "flext_infra"
    / "templates"
    / "project"
    / "base"
)


class TestsFlextInfraGitHookMergeSelection:
    """Run the generated hook script and its real runner on real merges."""

    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("changed", "runs"),
        [("module.py", True), ("docs/guide.md", False)],
    )
    @staticmethod
    def test_clean_merge_selects_what_it_brings(
        tmp_path: Path, changed: str, *, runs: bool
    ) -> None:
        """A clean merge runs the row for code and skips it for documentation."""
        root = u.Tests.git_repository(tmp_path)
        marker = tmp_path / "row-ran"
        tm.ok(
            u.Cli.yaml_dump(
                root / c.Infra.PRE_COMMIT_CONFIG_FILENAME,
                {
                    "repos": [
                        {
                            "repo": "local",
                            "hooks": [
                                {
                                    "id": "filtered",
                                    "name": "filtered",
                                    "entry": f"touch {shlex.quote(str(marker))}",
                                    "language": "system",
                                    "pass_filenames": False,
                                    "exclude": {"glob": ["docs/**"]},
                                }
                            ],
                        }
                    ]
                },
            )
        )
        u.Tests.git_run(root, "add", "--all")
        u.Tests.git_run(root, "commit", "-m", "base")
        u.Tests.git_run(root, "switch", "-c", "side")
        target = root / changed
        target.parent.mkdir(exist_ok=True)
        target.write_text("side\n", encoding=c.DEFAULT_ENCODING)
        u.Tests.git_run(root, "add", "--all")
        u.Tests.git_run(root, "commit", "-m", "side")
        u.Tests.git_run(root, "switch", "-")
        u.Tests.git_run(root, "commit", "--allow-empty", "-m", "ours")
        u.Tests.git_run(root, "merge", "--no-ff", "--no-commit", "side")
        hook = Path(__file__).resolve().parents[3] / c.Infra.GIT_HOOK_VALIDATOR_RELPATH
        runner = shutil.which(c.Infra.SETUP_PREK_TOOL)
        assert runner is not None

        tm.ok(
            u.Cli.run(
                (str(hook), c.Infra.SETUP_PRE_COMMIT_STAGE),
                m.Cli.RunRequest(cwd=root, env={"PREK": runner}),
            )
        )

        tm.that(marker.exists(), eq=runs)


class TestsFlextInfraGitHookRowSelection:
    """Run the rendered hook, its real runner and its real entries."""

    @FlextInfraTestRunner.nodes.fixture(autouse=True)
    @staticmethod
    def _no_inherited_git(monkeypatch: t.Tests.MonkeyPatch) -> None:
        """No Git variable of a calling hook reaches the fixture repository."""
        for name in tuple(os.environ):
            if name.startswith("GIT_"):
                monkeypatch.delenv(name)

    @staticmethod
    def _rendered_repository(parent: Path) -> Path:
        """Commit both rendered hook files and a Makefile that records its verbs.

        Returns:
            The repository, proven to live under ``parent``.

        """
        root = u.Tests.git_repository(parent)
        tm.that(
            u.Tests.git_capture(root, "rev-parse", "--absolute-git-dir"),
            eq=str(parent.resolve() / root.name / c.Infra.GIT_DIR),
        )
        codegen = config.Infra.codegen
        make = codegen.make.model_copy(update={"pre_commit": True})
        verbs = " ".join(
            step.verb for step in make.workflow if "pre_commit" in step.contexts
        )
        files = {
            c.Infra.PRE_COMMIT_CONFIG_FILENAME: tm.ok(
                u.Cli.template_render(
                    _TEMPLATES / f"{c.Infra.PRE_COMMIT_CONFIG_FILENAME}.j2",
                    m.Infra.MakeWorkflowRenderSpec(
                        dist="flext-demo",
                        make=make,
                        docs_only_globs=codegen.docs_only_globs,
                    ),
                )
            ),
            c.Infra.GIT_HOOK_VALIDATOR_RELPATH: tm.ok(
                u.Cli.template_render(
                    _TEMPLATES / f"{c.Infra.GIT_HOOK_VALIDATOR_RELPATH}.j2",
                    m.Infra.GitHookRenderSpec(
                        make=make,
                        preservation_ref_namespaces=(
                            codegen.branch_policy.preservation_ref_namespaces
                        ),
                    ),
                )
            ),
            c.Infra.MAKEFILE_FILENAME: (
                f'.PHONY: {verbs}\n{verbs}:\n\t@touch "$(CURDIR)/../ran-$@"\n'
            ),
            "custom.mk": "# project targets\n",
            "module.py": "VALUE = 1\n",
            "ours.py": "OURS = 1\n",
            "docs/guide.md": "# Guide\n",
        }
        for relative, content in files.items():
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding=c.DEFAULT_ENCODING)
        u.Tests.git_run(root, "add", "--all")
        u.Tests.git_run(root, "commit", "-m", "base")
        return root

    @staticmethod
    def _edit(root: Path, relative: str, content: str) -> None:
        """Stage new content for one tracked file."""
        (root / relative).write_text(content, encoding=c.DEFAULT_ENCODING)
        u.Tests.git_run(root, "add", relative)

    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("change", "edited", "ours", "selected"),
        [
            (("rm", "module.py"), None, None, {"tests"}),
            (("rm", "module.py"), "docs/guide.md", None, {"tests"}),
            (("rm", "docs/guide.md"), None, None, set()),
            ((), "docs/guide.md", None, set()),
            (("mv", "module.py", "docs/module.md"), None, None, {"tests"}),
            (("rm", "custom.mk"), None, None, {"setup", "tests"}),
            (("rm", "module.py"), None, "ours.py", {"tests"}),
            (("mv", "module.py", "docs/module.md"), None, "ours.py", {"tests"}),
            ((), "module.py", "module.py", {"tests"}),
            ((), "docs/guide.md", "ours.py", set()),
        ],
        ids=[
            "commit-removes-code",
            "commit-removes-code-and-edits-docs",
            "commit-removes-docs",
            "commit-edits-docs",
            "commit-moves-code-into-docs",
            "commit-removes-setup-input",
            "merge-removes-code",
            "merge-moves-code-into-docs",
            "merge-resolves-code-conflict",
            "merge-edits-docs",
        ],
    )
    def test_rows_follow_every_path_a_change_touches(
        self,
        tmp_path: Path,
        change: tuple[str, ...],
        edited: str | None,
        ours: str | None,
        selected: set[str],
    ) -> None:
        """Removed and moved paths select rows; a merge counts only what it brings.

        ``ours`` names the file the receiving branch edits; without it the
        change is an ordinary commit.
        """
        root = self._rendered_repository(tmp_path)
        if ours is not None:
            u.Tests.git_run(root, "switch", "-c", "side")
        if change:
            u.Tests.git_run(root, *change)
        if edited is not None:
            self._edit(root, edited, "theirs\n")
        if ours is not None:
            u.Tests.git_run(root, "commit", "-m", "side")
            u.Tests.git_run(root, "switch", "-")
            self._edit(root, ours, "ours\n")
            u.Tests.git_run(root, "commit", "-m", "ours")
            merged = tm.ok(
                u.Cli.run(
                    (c.Infra.GIT, "merge", "--no-ff", "--no-commit", "side"),
                    m.Cli.RunRequest(cwd=root, check=False),
                )
            )
            conflicted = ours == edited
            tm.that(u.Cli.process_succeeded(merged.outcome), eq=not conflicted)
            if conflicted:
                self._edit(root, ours, "resolved\n")
        runner = shutil.which(c.Infra.SETUP_PREK_TOOL)
        assert runner is not None

        tm.ok(
            u.Cli.run(
                (
                    "bash",
                    c.Infra.GIT_HOOK_VALIDATOR_RELPATH,
                    c.Infra.SETUP_PRE_COMMIT_STAGE,
                ),
                m.Cli.RunRequest(
                    cwd=root,
                    env={"PREK": runner},
                    remove_env_keys=c.Tests.MAKE_ISOLATION_ENV_KEYS,
                ),
            )
        )

        tm.that(
            {path.name.removeprefix("ran-") for path in tmp_path.glob("ran-*")},
            eq={c.Infra.VERB_CHECK, *selected},
        )

    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("sides", "by_hand", "selected"),
        [
            ({"side": "docs/guide.md"}, ("add", "module.py"), {"tests"}),
            ({"side": "module.py"}, ("rm", "--force", "module.py"), {"tests"}),
            ({"side": "module.py", "other": "docs/guide.md"}, None, {"tests"}),
            ({"side": "custom.mk"}, None, {"setup", "tests"}),
        ],
        ids=[
            "merge-with-an-edit-by-hand",
            "merge-with-a-removal-by-hand",
            "merge-of-two-heads",
            "merge-brings-a-setup-input",
        ],
    )
    def test_merge_commit_selects_rows_by_what_it_commits(
        self,
        tmp_path: Path,
        sides: dict[str, str],
        by_hand: tuple[str, ...] | None,
        selected: set[str],
    ) -> None:
        """The real ``git commit`` of a merge selects rows by its whole change.

        Each side edits the file it names. The commit runs the rendered script
        as its hook, so the script reads the index that Git hands to a hook; an
        edit that is not staged stays in the working tree.
        """
        root = self._rendered_repository(tmp_path)
        for side, relative in sides.items():
            u.Tests.git_run(root, "switch", "-c", side)
            self._edit(root, relative, f"{side}\n")
            u.Tests.git_run(root, "commit", "-m", side)
            u.Tests.git_run(root, "switch", "-")
        self._edit(root, "ours.py", "ours\n")
        u.Tests.git_run(root, "commit", "-m", "ours")
        u.Tests.git_run(root, "merge", "--no-ff", "--no-commit", *sides)
        if by_hand is not None:
            if by_hand[0] == "add":
                (root / by_hand[-1]).write_text(
                    "by hand\n", encoding=c.DEFAULT_ENCODING
                )
            u.Tests.git_run(root, *by_hand)
        unstaged = root / "ours.py"
        unstaged.write_text("not staged\n", encoding=c.DEFAULT_ENCODING)
        hooks = tmp_path / "hooks"
        hooks.mkdir()
        hook = hooks / c.Infra.SETUP_PRE_COMMIT_STAGE
        hook.write_text(
            "#!/usr/bin/env bash\n"
            f"exec bash {c.Infra.GIT_HOOK_VALIDATOR_RELPATH} "
            f"{c.Infra.SETUP_PRE_COMMIT_STAGE}\n",
            encoding=c.DEFAULT_ENCODING,
        )
        hook.chmod(0o755)
        u.Tests.git_run(root, "config", "core.hooksPath", str(hooks))
        runner = shutil.which(c.Infra.SETUP_PREK_TOOL)
        assert runner is not None

        tm.ok(
            u.Cli.run(
                (c.Infra.GIT, "commit", "-m", "merge"),
                m.Cli.RunRequest(
                    cwd=root,
                    env={"PREK": runner},
                    remove_env_keys=c.Tests.MAKE_ISOLATION_ENV_KEYS,
                ),
            )
        )

        tm.that(
            {path.name.removeprefix("ran-") for path in tmp_path.glob("ran-*")},
            eq={c.Infra.VERB_CHECK, *selected},
        )
        tm.that(unstaged.read_text(encoding=c.DEFAULT_ENCODING), eq="not staged\n")
