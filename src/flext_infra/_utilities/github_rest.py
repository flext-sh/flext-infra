"""Native GitHub CLI owner of every REST call of the publication lanes.

``gh api`` is the only entry: the other ``gh`` subcommands resolve pull
requests and releases through GraphQL, which some hosts do not reach.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal
from urllib.parse import quote

from flext_cli import u

from flext_infra import c, m, p, r


class FlextInfraUtilitiesGithubRest:
    """Run one ``gh api`` call per operation and keep its native failure."""

    @staticmethod
    def github_rest(
        root: Path,
        *arguments: str,
        output: c.Cli.ProcessOutputMode = c.Cli.ProcessOutputMode.TEXT,
        check: bool = True,
    ) -> p.Result[p.Cli.CommandOutput]:
        """Call the REST API of the repository checked out at ``root``.

        Returns:
            The native output, or the failure that names the call and its cause.

        """
        return u.Cli.run(
            [c.Infra.GH, "api", *arguments],
            m.Cli.RunRequest(cwd=root, output=output, check=check),
        )

    @staticmethod
    def github_rest_lines(root: Path, *arguments: str) -> p.Result[tuple[str, ...]]:
        """Read the lines a ``--jq`` projection prints.

        Returns:
            The projected lines, empty for an empty answer, or the read failure.

        """
        return FlextInfraUtilitiesGithubRest.github_rest(root, *arguments).map(
            lambda output: tuple(filter(None, output.stdout.split("\n")))
        )

    @staticmethod
    def github_rest_write(
        root: Path, method: Literal["POST", "PATCH"], *arguments: str
    ) -> p.Result[bool]:
        """Apply one REST effect.

        Returns:
            Success once GitHub accepted the write, or its refusal.

        """
        return FlextInfraUtilitiesGithubRest.github_rest(
            root, "--method", method, *arguments
        ).map(lambda _: True)

    @staticmethod
    def github_rest_answers(root: Path, endpoint: str) -> p.Result[bool]:
        """Prove a host is reachable and admits the caller, without a write.

        A host that serves only writes answers a read with a client error, so
        any answer counts except a denial or a server failure.

        Returns:
            Success once the host answered, or the refusal with its cause.

        """
        probed = FlextInfraUtilitiesGithubRest.github_rest(
            root, "--include", endpoint, check=False
        )
        if probed.failure:
            return r[bool].from_failure(probed)
        answer = c.Infra.GH_HTTP_STATUS_RE.match(probed.value.stdout)
        if answer is not None:
            status = int(answer.group(1))
            if (
                status not in c.Infra.GH_REFUSED_STATUSES
                and status < c.Infra.GH_SERVER_ERROR_STATUS
            ):
                return r[bool].ok(value=True)
        cause = "\n".join(
            filter(None, (probed.value.stderr.strip(), probed.value.stdout.strip()))
        )
        return r[bool].fail(f"GitHub refused {endpoint}: {cause}")

    @staticmethod
    def github_open_pull_requests(
        root: Path, branch: str, projection: str, *, base: str = ""
    ) -> p.Result[tuple[str, ...]]:
        """Project the open pull requests from ``branch`` of this repository.

        Returns:
            One line per projected value, or the read failure.

        """
        endpoint = (
            f"{c.Infra.GH_REPOSITORY_ENDPOINT}/pulls?state=open"
            f"&head={{owner}}:{quote(branch, safe='')}"
        )
        if base:
            endpoint = f"{endpoint}&base={quote(base, safe='')}"
        return FlextInfraUtilitiesGithubRest.github_rest_lines(
            root, endpoint, "--jq", projection
        )


__all__: list[str] = ["FlextInfraUtilitiesGithubRest"]
