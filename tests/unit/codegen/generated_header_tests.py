"""Every governed file the generator publishes names itself in its own header.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from tests import FlextInfraTestRunner, c, config, m, tm, u

_PYTHON_SUFFIX = ".py"


class TestsFlextInfraGeneratedHeader:
    """A header proves ownership, and its value is the declared policy."""

    @staticmethod
    def _plan(path: Path, content: bytes, **ownership: str) -> m.Infra.CodegenFilePlan:
        """Build one effect through the public plan contract.

        Returns:
            The validated plan.

        """
        return m.Infra.CodegenFilePlan.model_validate({
            "project": path.parent,
            "path": path,
            "before": tm.ok(u.Infra.codegen_target_snapshot(path)),
            "desired_content": content,
            "desired_mode": 0o644,
            "owner": "codegen",
            **ownership,
        })

    @staticmethod
    def test_no_template_passes_for_what_it_renders() -> None:
        """A template is somebody's work: only its output names the generator."""
        root = Path(flext_infra.__file__).parent / "templates"
        templates = [path for path in root.rglob("*") if path.is_file()]
        tm.that(templates, empty=False)
        tm.that(
            [
                path
                for path in templates
                if u.Infra.generated_content(path.read_bytes())
            ],
            eq=[],
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_a_consumer_without_headers_receives_each_once(tmp_path: Path) -> None:
        """Files an older generator wrote gain one header and then stay still."""
        root = tmp_path / "fixture-project"
        workspace = u.Tests.standalone_workspace(root)
        u.Tests.copy_tracked_mise_seeds(root)
        makefile = root / c.Infra.MAKEFILE_FILENAME

        def planned() -> str | None:
            plan = u.Tests.conform_plan(
                root, workspace, what=c.Infra.CodegenConformSurface.MAKEFILE
            )
            return next(
                (
                    tm.not_none(file.desired_content).decode(c.DEFAULT_ENCODING)
                    for file in plan.files
                    if file.path == makefile
                    and file.desired_content != file.before.content
                ),
                None,
            )

        stamped = tm.not_none(planned())
        tm.that(stamped.count(c.Infra.GENERATED_KEY), eq=1)
        bare = "".join(
            line
            for line in stamped.splitlines(keepends=True)
            if c.Infra.GENERATED_KEY not in line
        )
        makefile.write_text(bare, encoding=c.DEFAULT_ENCODING)
        tm.that(tm.not_none(planned()), eq=stamped)
        makefile.write_text(stamped, encoding=c.DEFAULT_ENCODING)
        tm.that(planned(), none=True)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("members", "profile"),
        [
            ((), c.Infra.MakeProfile.STANDALONE),
            (("fixture-member",), c.Infra.MakeProfile.WORKSPACE),
        ],
        ids=["standalone", "workspace"],
    )
    def test_governed_entries_name_their_policy(
        tmp_path: Path, members: tuple[str, ...], profile: c.Infra.MakeProfile
    ) -> None:
        """Each planned governed file is recognized and names its own policy."""
        root = tmp_path / "fixture-project"
        planned = {
            file.path.relative_to(root).as_posix(): file.desired_content
            for file in u.Tests.scaffold_plan(root, members=members).files
            if file.path.is_relative_to(root)
        }
        governed = {
            entry.destination: entry.ownership.policy
            for entry in config.Infra.codegen.templates.entries
            if entry.ownership is not None
            and entry.ownership.tracking == "versioned"
            and profile in entry.profiles
            # The fixture declares no release, so its workflows are not selected.
            and not entry.requires_release_protocol
            and not entry.requires_ci_maintenance
            # The fixture workspace provides no bootstrap distribution.
            and entry.bootstrap_distribution is None
        }
        tm.that(governed, empty=False)
        for entry in config.Infra.codegen.templates.entries:
            if entry.requires_ci_maintenance:
                # The fixture distribution declares no native CI maintenance.
                tm.that(planned, lacks=entry.destination)
        failures: dict[str, str] = {}
        for destination, policy in governed.items():
            content = tm.not_none(planned[destination])
            header = content.splitlines()[: c.Infra.GENERATED_HEADER_LINES]
            expected = (
                c.Infra.AUTOGEN_MARKER
                if destination.endswith(_PYTHON_SUFFIX)
                else f"{c.Infra.GENERATED_KEY} {policy}"
            )
            named = sum(expected.encode() in line for line in header)
            if named != 1 or not u.Infra.generated_content(content):
                failures[destination] = f"{expected!r} named {named} times"
        tm.that(failures, eq={})

    @FlextInfraTestRunner.nodes.mark.parametrize("policy", ["full", "merge"])
    def test_plan_without_header_is_refused(self, tmp_path: Path, policy: str) -> None:
        """The refusal names the file that would be published unidentified."""
        path = tmp_path / "artifact.toml"
        with FlextInfraTestRunner.nodes.raises(ValueError, match=str(path)):
            self._plan(path, b"key = 1\n", policy=policy)

    def test_plan_with_another_policy_is_refused(self, tmp_path: Path) -> None:
        """A partly generated file never passes for a generated one."""
        path = tmp_path / "artifact.toml"
        for marker, policy in (
            (f"{c.Infra.GENERATED_KEY} full", "merge"),
            (f"{c.Infra.GENERATED_KEY} merge", "full"),
            (c.Infra.GENERATED_NOTICE, "merge"),
        ):
            content = f"# {marker}\nkey = 1\n".encode()
            with FlextInfraTestRunner.nodes.raises(
                ValueError, match=f"not {policy}: {path}"
            ):
                self._plan(path, content, policy=policy)
        earlier = f"# {c.Infra.GENERATED_NOTICE}\nkey = 1\n".encode()
        tm.that(self._plan(path, earlier, policy="full").desired_content, eq=earlier)

    def test_plan_exemptions_follow_the_declaration(self, tmp_path: Path) -> None:
        """Only a governed, versioned file owes a header."""
        path = tmp_path / "artifact.toml"
        authored = b"key = 1\n"
        header = f"# {c.Infra.GENERATED_KEY} full\n".encode()
        tm.that(self._plan(path, authored).desired_content, eq=authored)
        local = self._plan(path, authored, policy="merge", tracking="runtime-local")
        tm.that(local.desired_content, eq=authored)
        governed = self._plan(path, header + authored, policy="full")
        tm.that(governed.desired_content, eq=header + authored)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("suffix", "content", "expected"),
        [
            (".toml", "a = 1\n", "# @flext-generated: full\na = 1\n"),
            (
                ".sh",
                "#!/bin/sh\nexit 0\n",
                "#!/bin/sh\n# @flext-generated: full\nexit 0\n",
            ),
            (
                ".Dockerfile",
                "# syntax=docker/dockerfile:1\nFROM a\n",
                "# syntax=docker/dockerfile:1\n# @flext-generated: full\nFROM a\n",
            ),
            (
                ".json",
                '{\n  "a": 1\n}\n',
                '{\n  "description": "@flext-generated: full",\n  "a": 1\n}\n',
            ),
            (
                ".jsonc",
                '{\n  "a": 1\n}\n',
                '// @flext-generated: full\n{\n  "a": 1\n}\n',
            ),
            (
                ".md",
                "# Title\n\nBody\n",
                "# Title\n\n<!-- @flext-generated: full -->\n\nBody\n",
            ),
        ],
    )
    def test_stamp_uses_the_format_syntax_once(
        suffix: str, content: str, expected: str
    ) -> None:
        """A second stamp changes nothing and a new policy replaces the old one."""
        stamped = u.Infra.stamp_generated(content, "full", suffix=suffix)
        tm.that(stamped, eq=expected)
        tm.that(u.Infra.stamp_generated(stamped, "full", suffix=suffix), eq=expected)
        tm.that(
            u.Infra.stamp_generated(stamped, "merge", suffix=suffix),
            eq=expected.replace("full", "merge"),
        )
        tm.ok(u.Infra.generated_content(stamped.encode()))

    @staticmethod
    def test_long_contents_never_push_a_page_header_down() -> None:
        """The notice follows the title, before any table of contents."""
        sections = "\n".join(f"## Section {index}\n\nBody.\n" for index in range(20))
        page = f"# Title\n\n{c.Infra.GENERATED_HEADER}\n\n{sections}"
        updated, _ = u.Infra.contract_update_toc(page)
        tm.ok(u.Infra.generated_content(updated.encode()))
        tm.that(
            updated.index(c.Infra.GENERATED_HEADER) < updated.index(c.Infra.TOC_START),
            eq=True,
        )
        tm.that(u.Infra.contract_update_toc(updated)[0], eq=updated)


__all__: list[str] = []
