"""The release forge reaches GitHub only through the REST calls of the native gh.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
from json import dumps, loads
from pathlib import Path

from tests import FlextInfraReleaseRelease, FlextInfraTestRunner, c, m, t, tm, u


class TestsFlextInfraReleaseForge:
    """Behavior contract for the release forge's REST reads and effects."""

    TAG = "v0.12.1"
    TAG_REF = "api repos/{owner}/{repo}/git/ref/tags/v0.12.1 "
    UPLOADS = "https://uploads.github.com/repos/{owner}/{repo}/releases"
    COMMIT = "a" * 40

    _GH = Path(__file__).parents[2] / "fixtures" / "release-forge-gh"

    @classmethod
    def _serve(cls, tmp_path: Path, *answers: tuple[str, int, bytes]) -> t.StrMapping:
        """Route ``gh`` to the double and answer each call by its arguments.

        An answer is the text its call contains, the exit status and the output.

        Returns:
            The environment scope that serves those answers.

        """
        served = tmp_path / "answers"
        served.mkdir(exist_ok=True)
        for position, (pattern, status, output) in enumerate(answers):
            (served / f"{position:02}").write_bytes(
                f"{pattern}\n{status}\n".encode() + output
            )
        return {
            "PATH": f"{cls._GH}{os.pathsep}{os.environ['PATH']}",
            "RELEASE_FORGE_ANSWERS": str(served),
            "RELEASE_FORGE_CALLS": str(tmp_path / "calls.log"),
        }

    @classmethod
    def _pages(cls, tmp_path: Path, pages: tuple[str, ...]) -> t.StrMapping:
        """Serve one JSON document per page for every call.

        Returns:
            The environment scope that serves those pages.

        """
        return cls._serve(
            tmp_path, ("", 0, "".join(f"{page}\n" for page in pages).encode())
        )

    @staticmethod
    def _calls(tmp_path: Path) -> tuple[str, ...]:
        """Return the arguments of every recorded ``gh`` call, in order."""
        return tuple((tmp_path / "calls.log").read_text(encoding="utf-8").splitlines())

    @classmethod
    def _tagged(cls) -> tuple[str, int, bytes]:
        """Return the answer of a lightweight release tag on origin."""
        return (cls.TAG_REF, 0, f"commit {cls.COMMIT}\n".encode())

    @classmethod
    def test_release_title_requires_an_open_local_matching_head(
        cls, tmp_path: Path
    ) -> None:
        """Reject stale heads, drafts, fork requests and inactive requests."""
        root = u.Tests.git_repository(tmp_path / "repo")
        head = u.Tests.git_capture(root, "rev-parse", "HEAD").strip()
        title = "chore(release): publish candidate"
        request = {
            "title": title,
            "head": head,
            "state": "open",
            "draft": False,
            "external": False,
        }
        with tm.scope(env=cls._pages(tmp_path, (dumps(request),))):
            tm.that(tm.ok(u.Infra.release_forge_pr_title(root, head)), eq=title)
            tm.that(u.Infra.release_forge_pr_title(root, "stale").failure, eq=True)
        for update in (
            {"draft": True},
            {"external": True},
            {"state": "closed"},
            {"title": ""},
        ):
            with tm.scope(env=cls._pages(tmp_path, (dumps(request | update),))):
                tm.that(u.Infra.release_forge_pr_title(root, head).failure, eq=True)
        for ambiguous in ((), (dumps(request), dumps(request))):
            with tm.scope(env=cls._pages(tmp_path, ambiguous)):
                tm.fail(
                    u.Infra.release_forge_pr_title(root, head),
                    has=f"expected one open pull request on {c.Infra.RELEASE_BRANCH}",
                )

    @classmethod
    def test_releases_join_every_page(cls, tmp_path: Path) -> None:
        """Each page validates on its own and the inventory keeps API order."""
        first = m.Infra.GithubReleaseIdentity(id=2, tag_name="v0.12.1", draft=False)
        second = m.Infra.GithubReleaseIdentity(id=1, tag_name="v0.12.0", draft=True)
        env = cls._pages(
            tmp_path,
            tuple(
                m.Infra.GithubReleaseInventory(releases=(release,)).model_dump_json()
                for release in (first, second)
            ),
        )

        with tm.scope(env=env):
            inventory = tm.ok(u.Infra.release_forge_releases(tmp_path))

        tm.that(inventory.releases, eq=(first, second))

    @classmethod
    def test_assets_join_every_page(cls, tmp_path: Path) -> None:
        """Assets of every page form the one release asset inventory."""
        wheel = m.Infra.GithubReleaseAsset(
            id=1, name="flext_infra.whl", state="uploaded"
        )
        sdist = m.Infra.GithubReleaseAsset(id=2, name="flext_infra.tar.gz", state="new")
        env = cls._pages(
            tmp_path,
            tuple(
                m.Infra.GithubReleaseAssets(assets=(asset,)).model_dump_json()
                for asset in (wheel, sdist)
            ),
        )

        with tm.scope(env=env):
            inventory = tm.ok(u.Infra.release_forge_assets(tmp_path, 7))

        tm.that(inventory.assets, eq=(wheel, sdist))

    @classmethod
    def test_a_page_outside_the_contract_fails(cls, tmp_path: Path) -> None:
        """A page carrying an undeclared field fails strict validation."""
        release = m.Infra.GithubReleaseIdentity(id=1, tag_name="v0.12.0", draft=False)
        page = loads(
            m.Infra.GithubReleaseInventory(releases=(release,)).model_dump_json()
        )
        page["undeclared"] = True
        env = cls._pages(tmp_path, (dumps(page),))

        with tm.scope(env=env):
            result = u.Infra.release_forge_releases(tmp_path)

        tm.that(result.failure, eq=True)

    @classmethod
    def test_a_missing_gh_is_a_typed_failure(cls, tmp_path: Path) -> None:
        """A host without ``gh`` names the missing tool instead of raising."""
        with tm.scope(env={"PATH": str(tmp_path)}):
            result = u.Infra.release_forge_tag_commit(tmp_path, cls.TAG)

        tm.fail(result, has=[c.Infra.GH, "not found"])

    @classmethod
    def test_a_refused_gh_keeps_the_cause(cls, tmp_path: Path) -> None:
        """An unauthenticated ``gh`` fails with its own message."""
        cause = b"To get started with GitHub CLI, please run:  gh auth login\n"
        with tm.scope(env=cls._serve(tmp_path, ("", 4, cause))):
            result = u.Infra.release_forge_releases(tmp_path)

        tm.fail(result, has="gh auth login")

    @classmethod
    def test_the_tag_resolves_through_its_exact_ref(cls, tmp_path: Path) -> None:
        """An annotated tag is peeled to its commit; an absent one fails."""
        annotated = "b" * 40
        env = cls._serve(
            tmp_path,
            (cls.TAG_REF, 0, f"tag {annotated}\n".encode()),
            (f"/git/tags/{annotated} ", 0, f"commit {cls.COMMIT}\n".encode()),
        )
        with tm.scope(env=env):
            tm.ok(u.Infra.release_forge_tag_commit(tmp_path, cls.TAG), eq=cls.COMMIT)
            tm.fail(
                u.Infra.release_forge_tag_commit(tmp_path, "v9.9.9"), has="HTTP 404"
            )
        with tm.scope(env=cls._serve(tmp_path, cls._tagged())):
            tm.ok(u.Infra.release_forge_tag_commit(tmp_path, cls.TAG), eq=cls.COMMIT)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("tag", "prerelease"), [(TAG, "false"), ("v0.12.1rc2", "true")]
    )
    def test_the_draft_is_created_after_every_check(
        cls, tmp_path: Path, tag: str, prerelease: str
    ) -> None:
        """Both checks answer before the one write; a candidate is a pre-release."""
        notes = tmp_path / "notes.md"
        env = cls._serve(
            tmp_path,
            (cls.TAG_REF.replace(cls.TAG, tag), 0, f"commit {cls.COMMIT}\n".encode()),
            (cls.UPLOADS, 1, b"HTTP/2.0 404 Not Found\r\n\r\n"),
            ("--method POST", 0, b"{}\n"),
        )
        with tm.scope(env=env):
            tm.ok(
                u.Infra.release_forge_create_draft(
                    tmp_path, tag, f"Release {tag}", notes
                )
            )

        *checks, write = cls._calls(tmp_path)
        tm.that(len(checks), eq=2)
        tm.that(any("--method" in check for check in checks), eq=False)
        tm.that(
            write,
            eq="api --method POST repos/{owner}/{repo}/releases "
            f"-f tag_name={tag} -f name=Release {tag} "
            f"-F body=@{notes} -F draft=true -F prerelease={prerelease}",
        )

    @classmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("tagged", "uploads", "cause"),
        [
            (False, b"", "HTTP 404"),
            (True, b"HTTP/1.1 403 Forbidden\r\n\r\nhost refused", "host refused"),
            (True, b"HTTP/2.0 401 Unauthorized\r\n\r\nBad credentials", "Bad cred"),
            (True, b"HTTP/2.0 502 Bad Gateway\r\n\r\n", "502"),
            (True, b"dial tcp: no such host", "no such host"),
        ],
        ids=("tag", "forbidden", "unauthorized", "unavailable", "unreachable"),
    )
    def test_a_refused_check_creates_no_draft(
        cls, tmp_path: Path, uploads: bytes, cause: str, *, tagged: bool
    ) -> None:
        """Without the tag or the upload host nothing is written to GitHub."""
        env = cls._serve(
            tmp_path,
            *((cls._tagged(),) if tagged else ()),
            (cls.UPLOADS, 1, uploads),
            ("--method POST", 0, b"{}\n"),
        )
        with tm.scope(env=env):
            result = u.Infra.release_forge_create_draft(
                tmp_path, cls.TAG, "Release v0.12.1", tmp_path / "notes.md"
            )

        tm.fail(result, has=cause)
        tm.that("\n".join(cls._calls(tmp_path)), lacks="--method")

    @classmethod
    def test_assets_upload_as_bytes_to_the_upload_host(cls, tmp_path: Path) -> None:
        """Each file is one binary upload; the first refusal ends the upload."""
        first, refused, last = (
            str(tmp_path / name) for name in ("a.whl", "b.whl", "c.whl")
        )
        env = cls._serve(
            tmp_path,
            ("name=b.whl", 1, b"already_exists"),
            (cls.UPLOADS, 0, b"{}\n"),
        )
        with tm.scope(env=env):
            tm.ok(u.Infra.release_forge_upload(tmp_path, 7, (first, last)))
            tm.fail(
                u.Infra.release_forge_upload(tmp_path, 7, (refused, last)),
                has="already_exists",
            )

        calls = cls._calls(tmp_path)
        tm.that(len(calls), eq=3)
        tm.that(
            calls[0],
            eq=f"api --method POST {cls.UPLOADS}/7/assets -f name=a.whl "
            f"-H Content-Type: application/octet-stream --input {first}",
        )

    @classmethod
    def test_publication_keeps_the_tag_of_the_draft(cls, tmp_path: Path) -> None:
        """GitHub drops the tag of a release whose update does not name it."""
        with tm.scope(env=cls._serve(tmp_path, ("--method PATCH", 0, b"{}\n"))):
            tm.ok(u.Infra.release_forge_publish(tmp_path, cls.TAG, 7))

        (write,) = cls._calls(tmp_path)
        tm.that(
            write,
            eq="api --method PATCH repos/{owner}/{repo}/releases/7 "
            f"-f tag_name={cls.TAG} -F draft=false",
        )

    @classmethod
    def test_a_download_keeps_the_exact_bytes(cls, tmp_path: Path) -> None:
        """An asset is binary; a refused download leaves no file behind."""
        content = b"PK\x03\x04\xff\x00\r\n\n"
        destination = tmp_path / "asset"
        env = cls._serve(tmp_path, ("/releases/assets/5 ", 0, content))
        with tm.scope(env=env):
            tm.fail(
                u.Infra.release_forge_download(tmp_path, 6, destination),
                has="HTTP 404",
            )
            tm.that(destination.exists(), eq=False)
            tm.ok(u.Infra.release_forge_download(tmp_path, 5, destination))

        tm.that(destination.read_bytes(), eq=content)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.parametrize("draft", [True, False])
    def test_a_release_with_other_assets_is_never_written(
        cls, tmp_path: Path, *, draft: bool
    ) -> None:
        """Whether draft or public, foreign assets fail with reads alone."""
        root = u.Tests.git_repository(tmp_path / "repo")
        u.Tests.git_run(root, "tag", cls.TAG)
        head = u.Tests.git_capture(root, "rev-parse", "HEAD").strip()
        release = m.Infra.GithubReleaseIdentity(id=7, tag_name=cls.TAG, draft=draft)
        foreign = m.Infra.GithubReleaseAsset(id=1, name="other.whl", state="uploaded")
        assets = m.Infra.GithubReleaseAssets(assets=(foreign,))
        inventory = m.Infra.GithubReleaseInventory(releases=(release,))
        env = cls._serve(
            tmp_path,
            (cls.TAG_REF, 0, f"commit {head}\n".encode()),
            ("/releases/7/assets ", 0, f"{assets.model_dump_json()}\n".encode()),
            ("/releases ", 0, f"{inventory.model_dump_json()}\n".encode()),
        )
        with tm.scope(env=env):
            result = FlextInfraReleaseRelease.github_release(
                m.Infra.ReleasePhaseDispatchConfig(
                    repository_root=root,
                    version=cls.TAG.removeprefix(c.Infra.TAG_PREFIX),
                    tag=cls.TAG,
                    phase=c.Infra.ReleasePhase.PUBLISH,
                ),
                m.Infra.BuildReport.model_construct(records=()),
                u.Infra,
            )

        tm.fail(result, has="assets the receipt does not attest: other.whl")
        tm.that("\n".join(cls._calls(tmp_path)), lacks="--method")
