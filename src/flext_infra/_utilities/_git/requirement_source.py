"""Pure Git direct-source parsing shared by repository and dependency owners.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING
from urllib.parse import urlparse

import flext_infra

if TYPE_CHECKING:
    from flext_infra import p


class FlextInfraUtilitiesGitRequirementSource:
    """Parse declared Git requirement sources without guessing their policy."""

    @staticmethod
    def _canonical_https_url(url: str) -> p.Result[str]:
        """Canonicalize one Git remote URL to its HTTPS form, fail loud.

        Returns:
            The resulting ``p.Result[str]``.

        """
        if url.startswith("https://"):
            candidate = url
        elif url.startswith("http://"):
            candidate = f"https://{url.removeprefix('http://')}"
        elif url.startswith("ssh://"):
            candidate = f"https://{url.removeprefix('ssh://').removeprefix('git@')}"
        elif url.startswith("git@") and ":" in url:
            host, _, path = url.removeprefix("git@").partition(":")
            candidate = f"https://{host}/{path}"
        else:
            return flext_infra.r[str].fail(
                f"git remote url is not canonicalizable to HTTPS: {url}"
            )
        # A URL without a host (``https:///repo``) or without a repository
        # path (``https://host``) carries no origin identity: reject it as a
        # declared remote rather than letting a generated source point at it.
        parsed = urlparse(candidate)
        if not parsed.netloc or not parsed.path.strip("/"):
            return flext_infra.r[str].fail(
                f"git remote url must name a host and repository path: {url}",
            )
        return flext_infra.r[str].ok(candidate)

    @staticmethod
    def ref_is_commit(ref: str) -> bool:
        """Whether one Git ref names a commit rather than an integration line.

        Classification does not decide source policy. Conformance preserves
        authored refs, while integration-line detection requires a branch
        selector rather than a commit.

        Returns:
            The resulting ``bool``.

        """
        return flext_infra.c.Infra.GIT_COMMIT_REF_RE.fullmatch(ref) is not None

    @staticmethod
    def declared_git_source(requirement: str) -> p.Result[tuple[str, str]]:
        """Parse one requirement's declared direct Git source.

        Returns ``(canonical_url, ref)`` for a requirement that declares
        ``name @ git+URL@REF``, or the empty pair when the requirement declares
        no direct source at all. The declaration owns the dependency's URL and
        ref: canonicalization normalizes the transport scheme (``ssh://``,
        SCP-style, ``http``) to ``https`` and never invents an organization,
        host, or ref. A declared source that is
        not a Git URL, or a Git URL without a ref, fails loudly. Whether a
        commit ref is admissible for a particular operation is the caller's
        decision (``ref_is_commit``).

        Returns:
            The resulting ``p.Result[tuple[str, str]]``.

        """
        requirement_part, _, _ = requirement.partition(";")
        head_match = flext_infra.c.Infra.PEP621_REQUIREMENT_HEAD_RE.match(
            requirement_part.strip()
        )
        if head_match is None:
            return flext_infra.r[tuple[str, str]].fail(
                f"invalid requirement head: {requirement}"
            )
        _, at_separator, source = requirement_part.partition("@")
        if not at_separator:
            # Plain workspace requirement: no direct git source is declared.
            # Success payloads are never None (flext-core result law), so the
            # caller reads the empty pair as "no declared source".
            return flext_infra.r[tuple[str, str]].ok(("", ""))
        source = source.strip()
        if not source.startswith(flext_infra.c.Infra.GIT_URL_SCHEME_PREFIX):
            return flext_infra.r[tuple[str, str]].fail(
                f"internal dependency direct source must be a git URL: {requirement}",
            )
        url, ref_separator, ref = source.rpartition("@")
        url = url.removeprefix(flext_infra.c.Infra.GIT_URL_SCHEME_PREFIX).strip()
        ref = ref.strip()
        if not ref_separator or not ref:
            return flext_infra.r[tuple[str, str]].fail(
                f"internal dependency git source must declare a branch or ref: "
                f"{requirement}",
            )
        canonical = FlextInfraUtilitiesGitRequirementSource._canonical_https_url(url)
        if canonical.failure:
            return flext_infra.r[tuple[str, str]].from_failure(canonical)
        return flext_infra.r[tuple[str, str]].ok((canonical.value, ref))


__all__: list[str] = ["FlextInfraUtilitiesGitRequirementSource"]
