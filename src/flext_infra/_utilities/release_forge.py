"""Native GitHub CLI owner of the release forge port.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from flext_cli import u

from flext_infra import c, m, p, r
from flext_infra._utilities import (
    FlextInfraUtilitiesGithubRest,
    FlextInfraUtilitiesVersioning,
)


class FlextInfraUtilitiesReleaseForge(FlextInfraUtilitiesGithubRest):
    """Bind every release forge read and effect to GitHub's REST API."""

    @classmethod
    def release_forge_pr_title(cls, root: Path, head: str) -> p.Result[str]:
        """Resolve the open release request at the checked-out commit.

        Returns:
            The authenticated title or a failed read, admission or head match.

        """
        listed = cls.github_open_pull_requests(
            root,
            c.Infra.RELEASE_BRANCH,
            ".[] | {title, head: .head.sha, state, draft,"
            " external: (.head.repo.full_name != .base.repo.full_name)}",
        )
        if listed.failure:
            return r[str].from_failure(listed)
        if len(listed.value) != 1:
            return r[str].fail(
                f"expected one open pull request on {c.Infra.RELEASE_BRANCH}, "
                f"found {len(listed.value)}"
            )
        request = u.validate_value(
            m.Infra.GithubReleasePullRequest, listed.value[0], from_json=True
        )
        if request.failure:
            return r[str].from_failure(request)
        if request.value.head != head:
            return r[str].fail("Release pull request no longer matches checkout")
        return r[str].ok(request.value.title)

    @classmethod
    def release_forge_tag_commit(cls, root: Path, tag: str) -> p.Result[str]:
        """Return the commit the remote tag resolves to.

        The exact tag ref is read, so a branch of the same name never answers
        for an absent tag, and an annotated tag is peeled to its commit.

        Returns:
            The remote commit SHA, or the first read failure.

        """
        git = f"{c.Infra.GH_REPOSITORY_ENDPOINT}/git"
        endpoint = f"{git}/ref/tags/{tag}"
        while True:
            read = cls.github_rest(
                root, endpoint, "--jq", '.object | "\\(.type) \\(.sha)"'
            )
            if read.failure:
                return r[str].from_failure(read)
            kind, _, oid = read.value.stdout.strip().partition(" ")
            if kind == "commit":
                return r[str].ok(oid)
            if kind != "tag":
                return r[str].fail(f"remote tag {tag} points to a {kind}: {oid}")
            endpoint = f"{git}/tags/{oid}"

    @classmethod
    def _release_forge_pages[TPage: p.StrictBoundaryModel](
        cls,
        root: Path,
        endpoint: str,
        page_filter: str,
        page_model: type[TPage],
    ) -> p.Result[tuple[TPage, ...]]:
        """Read every page of one paginated endpoint as a validated page model.

        ``gh api --paginate`` applies ``--jq`` to each page and prints one
        JSON document per page (``--slurp`` is rejected together with
        ``--jq``), so each line is one page validated by its strict model.

        Returns:
            The validated pages in API order, or the first read or validation
            failure.

        """
        captured = cls.github_rest_lines(
            root, endpoint, "--paginate", "--jq", page_filter
        )
        if captured.failure:
            return r[tuple[TPage, ...]].from_failure(captured)
        pages: list[TPage] = []
        for line in captured.value:
            page = u.validate_value(page_model, line, from_json=True)
            if page.failure:
                return r[tuple[TPage, ...]].from_failure(page)
            pages.append(page.value)
        return r[tuple[TPage, ...]].ok(tuple(pages))

    @classmethod
    def release_forge_releases(
        cls,
        root: Path,
    ) -> p.Result[p.Infra.GithubReleaseInventory]:
        """Return the complete paginated release inventory, drafts included.

        Returns:
            The typed inventory, or the first read or validation failure.

        """
        pages = cls._release_forge_pages(
            root,
            f"{c.Infra.GH_REPOSITORY_ENDPOINT}/releases",
            "{releases: [.[] | {id, tag_name, draft}]}",
            m.Infra.GithubReleaseInventory,
        )
        return pages.map(
            lambda inventories: m.Infra.GithubReleaseInventory(
                releases=tuple(
                    release for page in inventories for release in page.releases
                ),
            ),
        )

    @classmethod
    def release_forge_assets(
        cls,
        root: Path,
        release_id: int,
    ) -> p.Result[p.Infra.GithubReleaseAssets]:
        """Return the complete paginated asset inventory of one release.

        Returns:
            The typed asset inventory, or the first read or validation failure.

        """
        pages = cls._release_forge_pages(
            root,
            f"{c.Infra.GH_REPOSITORY_ENDPOINT}/releases/{release_id}/assets",
            "{assets: [.[] | {id, name, digest, state}]}",
            m.Infra.GithubReleaseAssets,
        )
        return pages.map(
            lambda inventories: m.Infra.GithubReleaseAssets(
                assets=tuple(asset for page in inventories for asset in page.assets),
            ),
        )

    @classmethod
    def release_forge_download(
        cls,
        root: Path,
        asset_id: int,
        destination: Path,
    ) -> p.Result[bool]:
        """Download one release asset's bytes to ``destination``.

        Returns:
            Success once the asset is written, or its failure.

        """
        downloaded = cls.github_rest(
            root,
            f"{c.Infra.GH_REPOSITORY_ENDPOINT}/releases/assets/{asset_id}",
            "-H",
            "Accept: application/octet-stream",
            output=c.Cli.ProcessOutputMode.BYTES,
        )
        if downloaded.failure:
            return r[bool].from_failure(downloaded)
        try:
            destination.write_bytes(downloaded.value.stdout_bytes)
        except OSError as exc:
            return r[bool].fail_op(f"write release asset {destination}", exc)
        return r[bool].ok(value=True)

    @classmethod
    def release_forge_create_draft(
        cls,
        root: Path,
        tag: str,
        title: str,
        notes: Path,
    ) -> p.Result[bool]:
        """Create an unpublished draft release for an existing remote tag.

        GitHub creates an absent tag with the release and takes the assets on
        another host, so both must answer before the draft exists. A candidate
        is marked pre-release, which GitHub never shows as the latest release.

        Returns:
            Success once the draft exists, or the first refusal.

        """
        prerelease = FlextInfraUtilitiesVersioning.is_prerelease_version(
            tag.removeprefix(c.Infra.TAG_PREFIX)
        )
        if prerelease.failure:
            return r[bool].from_failure(prerelease)
        return (
            cls
            .release_forge_tag_commit(root, tag)
            .flat_map(
                lambda _: cls.github_rest_answers(root, c.Infra.GH_UPLOADS_ENDPOINT)
            )
            .flat_map(
                lambda _: cls.github_rest_write(
                    root,
                    "POST",
                    f"{c.Infra.GH_REPOSITORY_ENDPOINT}/releases",
                    "-f",
                    f"tag_name={tag}",
                    "-f",
                    f"name={title}",
                    "-F",
                    f"body=@{notes}",
                    "-F",
                    "draft=true",
                    "-F",
                    f"prerelease={str(prerelease.value).lower()}",
                )
            )
        )

    @classmethod
    def release_forge_upload(
        cls,
        root: Path,
        release_id: int,
        paths: Sequence[str],
    ) -> p.Result[bool]:
        """Upload local files as assets of the identified release.

        Returns:
            Success once every file was uploaded, or the first refusal.

        """
        for path in paths:
            uploaded = cls.github_rest_write(
                root,
                "POST",
                f"{c.Infra.GH_UPLOADS_ENDPOINT}/{release_id}/assets",
                "-f",
                f"name={Path(path).name}",
                "-H",
                "Content-Type: application/octet-stream",
                "--input",
                path,
            )
            if uploaded.failure:
                return uploaded
        return r[bool].ok(value=True)

    @classmethod
    def release_forge_publish(
        cls, root: Path, tag: str, release_id: int
    ) -> p.Result[bool]:
        """Publish the identified draft of ``tag``: the single commit point.

        GitHub drops the tag of a release whose update does not name it.

        Returns:
            Success once the release is public, or the native failure.

        """
        return cls.github_rest_write(
            root,
            "PATCH",
            f"{c.Infra.GH_REPOSITORY_ENDPOINT}/releases/{release_id}",
            "-f",
            f"tag_name={tag}",
            "-F",
            "draft=false",
        )


__all__: list[str] = ["FlextInfraUtilitiesReleaseForge"]
