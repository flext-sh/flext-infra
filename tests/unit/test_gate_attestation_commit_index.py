"""Gate attestation binds the commit's own index, not the default one.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from git import Repo

from flext_infra import config
from tests import c, m, tm, u

_HOOK_TEMPLATE = (
    Path(__file__).resolve().parents[2]
    / "src"
    / "flext_infra"
    / "templates"
    / "project"
    / "base"
    / ".pre-commit-config.yaml.j2"
)


class TestsFlextInfraGateAttestationCommitIndex:
    """The hook carries the commit index across its Git env unset."""

    @staticmethod
    def _repo_with_commit_index(root: Path, index: Path) -> tuple[Repo, Path]:
        repo = Repo.init(root)
        (root / "a.txt").write_text("base\n", encoding=c.DEFAULT_ENCODING)
        repo.git.add("a.txt")
        repo.git.execute([
            "git",
            "-c",
            "user.name=t",
            "-c",
            "user.email=t@t",
            "commit",
            "-m",
            "b",
        ])
        with repo.git.custom_environment(GIT_INDEX_FILE=str(index)):
            repo.git.read_tree("HEAD")
            (root / "b.txt").write_text("staged\n", encoding=c.DEFAULT_ENCODING)
            repo.git.add("b.txt")
        return repo, index

    @staticmethod
    def test_template_carries_index_before_unset() -> None:
        """The rendered hook exports the commit index before the env unset."""
        rendered = tm.ok(
            u.Cli.template_render(
                _HOOK_TEMPLATE,
                m.Infra.MakeWorkflowRenderSpec(
                    dist="flext-demo", make=config.Infra.codegen.make
                ),
            )
        )
        export = f"export {c.Infra.GATE_INDEX_FILE_ENV}"
        unset = "unset $(git rev-parse --local-env-vars)"
        tm.that(export in rendered and unset in rendered, eq=True)
        tm.that(rendered.index(export) < rendered.index(unset), eq=True)
        tm.that(
            f'{c.Infra.GATE_INDEX_FILE_ENV}=$(realpath "$GIT_INDEX_FILE")' in rendered,
            eq=True,
        )

    def test_tree_and_dirty_follow_commit_index(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """With the carrier inside the repository, tree and dirty follow it."""
        root = tmp_path / "repo"
        root.mkdir()
        repo, index = self._repo_with_commit_index(root, tmp_path / "commit.index")
        carried = Path(repo.git_dir) / "next-index.lock"
        shutil.copy(index, carried)
        monkeypatch.delenv(c.Infra.GATE_INDEX_FILE_ENV, raising=False)
        default_tree = u.Infra.git_index_tree(root)
        request = m.Infra.GitRepoRequest(repo_root=root)
        tm.that(tm.ok(u.Infra.git_identity(request)).dirty, eq=True)
        monkeypatch.setenv(c.Infra.GATE_INDEX_FILE_ENV, str(carried))
        with repo.git.custom_environment(GIT_INDEX_FILE=str(carried)):
            expected = repo.git.write_tree()
        tree = u.Infra.git_index_tree(root)
        tm.that(tree, eq=expected)
        tm.that(tree != default_tree, eq=True)
        identity = tm.ok(
            u.Infra.git_identity(request, index_file=u.Infra.git_commit_index(root))
        )
        tm.that(identity.porcelain.splitlines(), eq=["A  b.txt"])

    def test_other_repository_is_unaffected(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A carried index of repository A never applies to repository B."""
        root_a = tmp_path / "a"
        root_b = tmp_path / "b"
        root_a.mkdir()
        root_b.mkdir()
        repo_a, index_a = self._repo_with_commit_index(root_a, tmp_path / "a.index")
        carried = Path(repo_a.git_dir) / "next-index.lock"
        shutil.copy(index_a, carried)
        repo_b, _ = self._repo_with_commit_index(root_b, tmp_path / "b.index")
        monkeypatch.delenv(c.Infra.GATE_INDEX_FILE_ENV, raising=False)
        tree_b = u.Infra.git_index_tree(root_b)
        request_b = m.Infra.GitRepoRequest(repo_root=root_b)
        porcelain_b = tm.ok(u.Infra.git_identity(request_b)).porcelain
        monkeypatch.setenv(c.Infra.GATE_INDEX_FILE_ENV, str(carried))
        tm.that(u.Infra.git_commit_index(root_b), eq=None)
        tm.that(u.Infra.git_index_tree(root_b), eq=tree_b)
        tm.that(tm.ok(u.Infra.git_identity(request_b)).porcelain, eq=porcelain_b)
        tm.that(repo_b.git.write_tree(), eq=tree_b)
