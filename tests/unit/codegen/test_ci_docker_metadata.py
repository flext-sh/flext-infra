"""Native Docker proofs admit both checkout and bare Git metadata.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import re
from pathlib import Path

import flext_infra
from flext_infra import config
from tests import c, m, tm, u


class TestsFlextInfraCiDockerMetadata:
    """Every generated distro keeps one fail-closed native bootstrap."""

    _root = Path(__file__).resolve().parents[3]

    @classmethod
    def _rendered(cls, distro: str) -> str:
        """Render one distro Dockerfile through the generator's template contract.

        Returns:
            The rendered Dockerfile text.

        """
        spec = m.Infra.DistroDockerRenderSpec.model_validate({
            "package_name": "fixture_package",
            "python_version": config.Infra.codegen.toolchain.python_version,
            "make": config.Infra.codegen.make,
        })
        rendered: str = tm.ok(
            u.Cli.template_render(
                cls._root
                / "src/flext_infra/templates/project/base/tests/fixtures/ci/docker"
                / f"{distro}.Dockerfile.j2",
                spec,
            )
        )
        return rendered

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "distro", ["ubuntu", "debian", "fedora", "alpine", "arch"]
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_native_metadata_binding_preserves_checkout_inputs(distro: str) -> None:
        """Bare-only hydration preserves ordinary checkout/index semantics."""
        root = TestsFlextInfraCiDockerMetadata._root
        rendered = TestsFlextInfraCiDockerMetadata._rendered(distro)
        tm.that(rendered, has="--from=git")
        tm.that(rendered, has="rev-parse --is-bare-repository")
        tm.that(rendered, has="core.worktree /workspace")
        tm.that(rendered, has='if [ "$metadata_bare" = true ]; then')
        tm.that(
            rendered, has="git ls-files --deleted -z | git checkout-index -z --stdin"
        )
        tm.that(rendered, lacks="git reset")
        tm.that(rendered, lacks="git clean")
        tm.that(rendered, has="required=true")
        tm.that(rendered, has="make setup")
        tm.that(rendered, lacks="set +e")
        artifact = root / c.Infra.REPORTS_DIR_NAME / "docker-qualification"
        artifact.mkdir(parents=True, exist_ok=True)
        tm.ok(u.Cli.atomic_write_text_file(artifact / f"{distro}.Dockerfile", rendered))

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "distro", ["ubuntu", "debian", "fedora", "alpine", "arch"]
    )
    def test_container_user_is_declared_once_and_home_derives_from_it(
        distro: str,
    ) -> None:
        """The container user is one ARG; HOME and every reference derive from it.

        A literal home such as ``/home/runner`` equals the GitHub runner's own
        HOME, so consumer HOME-leak gates reject it. The rendered image carries
        no literal home path and names the user only in its one declaration.
        """
        rendered = TestsFlextInfraCiDockerMetadata._rendered(distro)
        instructions = [
            line
            for line in rendered.splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        ]
        declarations = [
            line for line in instructions if line.startswith("ARG RUNNER_USER")
        ]
        tm.that(declarations, eq=["ARG RUNNER_USER=runner"])
        tm.that(rendered, has="ENV HOME=/home/${RUNNER_USER}")
        tm.that(re.findall(r"/home/(?!\$\{RUNNER_USER\})", rendered), eq=[])
        literal_users = [
            line
            for line in instructions
            if re.search(r"\brunner\b", line) and line not in declarations
        ]
        tm.that(literal_users, eq=[])
        creation = (
            'adduser -S -G "${RUNNER_USER}" "${RUNNER_USER}"'
            if distro == "alpine"
            else 'useradd --create-home --shell /bin/bash "${RUNNER_USER}"'
        )
        for reference in (
            creation,
            'chown -R "${RUNNER_USER}:${RUNNER_USER}" /workspace',
            "COPY --from=git --chown=${RUNNER_USER}:${RUNNER_USER} ",
            "USER ${RUNNER_USER}",
        ):
            tm.that(rendered, has=reference)
