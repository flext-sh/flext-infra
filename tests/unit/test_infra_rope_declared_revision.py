"""Rope revision guard: the installed Rope must be the one flext-infra declares.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from importlib import metadata

import pytest

from tests import p, t

_BRANCH = "dc-use"
_DECLARED = "a" * 40
_REQUIREMENT = f"rope @ git+https://example.invalid/rope.git@{_DECLARED}"


class _Distribution:
    def __init__(self, provenance: str | None) -> None:
        self._provenance = provenance

    def read_text(self, _name: str) -> str | None:
        return self._provenance


@pytest.mark.usefixtures("rope_runtime")
class TestsFlextInfraRopeDeclaredRevision:
    """A stale Rope override fails with a typed, actionable error."""

    @staticmethod
<<<<<<< a90db363f09cabf6d819389b622b0cf9b74780b3
    def _guard(tmp_path: Path) -> type:
        root, _package = u.Tests.create_lazy_init_workspace(tmp_path)
        u.Tests.initialize_git_repo(root)
        with infra.rope_workspace(root) as workspace:
            return type(workspace.rope_project)

    @staticmethod
    def _patch(
        monkeypatch: t.Tests.MonkeyPatch,
        provenance: str | None,
        requirement: str = _REQUIREMENT,
    ) -> None:
=======
    def _patch(monkeypatch: t.Tests.MonkeyPatch, provenance: str | None) -> None:
>>>>>>> ed2c0eb8a0fcf25a2eea441679f353db989c8743
        def requires(_name: str) -> list[str]:
            return [requirement]

        def distribution(_name: str) -> _Distribution:
            return _Distribution(provenance)

        monkeypatch.setattr(metadata, "requires", requires)
        monkeypatch.setattr(metadata, "distribution", distribution)

    @pytest.mark.parametrize(
        "provenance",
        [
            '{"vcs_info": {"commit_id": "' + "b" * 40 + '"}}',
            '{"vcs_info": {"commit_id": "'
            + "b" * 40
            + '", "requested_revision": "other-branch"}}',
        ],
        ids=["without-requested-revision", "another-branch"],
    )
    def test_stale_revision_names_the_bootstrap(
        self,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        monkeypatch: t.Tests.MonkeyPatch,
        provenance: str,
    ) -> None:
        """A commit or branch other than the declared one names the bootstrap."""
        guard: type = type(rope_workspace.rope_project)
        self._patch(monkeypatch, provenance)
        guard.require_declared_rope.cache_clear()
        try:
            with pytest.raises(RuntimeError, match="uv pip install"):
                guard.require_declared_rope()
        finally:
            guard.require_declared_rope.cache_clear()

    @pytest.mark.parametrize(
        ("requested", "accepted"), [(_BRANCH, True), ("b" * 40, False)]
    )
    def test_declared_branch_accepts_only_its_own_installs(
        self,
        tmp_path: Path,
        monkeypatch: t.Tests.MonkeyPatch,
        *,
        requested: str,
        accepted: bool,
    ) -> None:
        """A branch declaration accepts its installs and refuses a stale pin."""
        guard = self._guard(tmp_path)
        self._patch(
            monkeypatch,
            f'{{"vcs_info": {{"commit_id": "{"b" * 40}", '
            f'"requested_revision": "{requested}"}}}}',
            f"rope @ git+https://example.invalid/rope.git@{_BRANCH}",
        )
        guard.require_declared_rope.cache_clear()
        try:
            if accepted:
                guard.require_declared_rope()
            else:
                with pytest.raises(RuntimeError, match=_BRANCH):
                    guard.require_declared_rope()
        finally:
            guard.require_declared_rope.cache_clear()

    @pytest.mark.parametrize(
        "provenance",
        [
            f'{{"vcs_info": {{"commit_id": "{_DECLARED}"}}}}',
            '{"vcs_info": {"commit_id": "'
            + "b" * 40
            + f'", "requested_revision": "{_DECLARED}"}}}}',
            None,
            '{"url": "x"}',
        ],
    )
    def test_declared_or_unversioned_rope_is_accepted(
        self,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        monkeypatch: t.Tests.MonkeyPatch,
        provenance: str | None,
    ) -> None:
        """The declared revision, or a Rope without VCS provenance, passes."""
        guard: type = type(rope_workspace.rope_project)
        self._patch(monkeypatch, provenance)
        guard.require_declared_rope.cache_clear()
        try:
            guard.require_declared_rope()
        finally:
            guard.require_declared_rope.cache_clear()
