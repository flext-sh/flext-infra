"""Public census evidence for constants declared outside their owning family.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import flext_infra
from flext_infra import infra
from flext_infra.refactor import FlextInfraRefactorCensus
from tests import c, m, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraConstantsCensusOwnership:
    """The constants contract overrides a containing file's behavior family."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_checkout_ancestor_cannot_elect_a_source_family(
        tmp_path: Path,
    ) -> None:
        """A family-named checkout parent is outside the module's namespace."""
        unrelated = u.Infra.facade_families()["m"]
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path / unrelated.directory,
            project_name="flext-demo",
            package_name="flext_demo",
        )
        path = package / "domain.py"
        class_name = "Declaration"
        path.write_text(
            "from __future__ import annotations\n"
            "from typing import ClassVar\n"
            f"class {class_name}:\n"
            "    PROTOCOL_TOKEN: ClassVar[str] = 'fixture-token'\n"
            f"__all__ = [{class_name!r}]\n",
            encoding=c.DEFAULT_ENCODING,
        )
        with infra.rope_workspace(root) as workspace:
            constants = tuple(
                item
                for item in workspace.objects(
                    path,
                    include_local_scopes=True,
                    include_references=False,
                )
                if item.name == "PROTOCOL_TOKEN"
            )
        tm.that(constants, empty=False)
        for item in constants:
            tm.that(item.actual_tier, eq=class_name)
            tm.that(item.expected_tier, eq=u.Infra.facade_families()["c"].suffix)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_family_directory_owns_a_conflicting_facade_filename(
        tmp_path: Path,
    ) -> None:
        """A filename cannot replace the family that contains its declaration."""
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="flext-demo",
            package_name="flext_demo",
        )
        families = u.Infra.facade_families()
        containing = families["m"]
        filename_owner = families["c"]
        directory = package / containing.directory
        directory.mkdir()
        path = directory / min(filename_owner.file_names)
        path.write_text(
            "from __future__ import annotations\n"
            "from typing import ClassVar\n"
            "class Declaration:\n"
            "    PROTOCOL_TOKEN: ClassVar[str] = 'fixture-token'\n"
            "__all__ = ['Declaration']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        with infra.rope_workspace(root) as workspace:
            constants = tuple(
                item
                for item in workspace.objects(
                    path,
                    include_local_scopes=True,
                    include_references=False,
                )
                if item.name == "PROTOCOL_TOKEN"
            )
        tm.that(constants, empty=False)
        for item in constants:
            tm.that(item.actual_tier, eq=containing.suffix)
            tm.that(item.expected_tier, eq=filename_owner.suffix)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_conflicting_family_directories_fail_before_classification(
        tmp_path: Path,
    ) -> None:
        """Nested families cannot silently depend on catalog iteration order."""
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="flext-demo",
            package_name="flext_demo",
        )
        families = u.Infra.facade_families()
        directory = package / families["m"].directory / families["c"].directory
        directory.mkdir(parents=True)
        path = directory / "domain.py"
        path.write_text(
            "from __future__ import annotations\n"
            "from typing import ClassVar\n"
            "class Declaration:\n"
            "    PROTOCOL_TOKEN: ClassVar[str] = 'fixture-token'\n",
            encoding=c.DEFAULT_ENCODING,
        )
        with (
            infra.rope_workspace(root) as workspace,
            flext_infra.FlextInfraTestRunner.nodes.raises(
                ValueError, match="ambiguous facade family directories"
            ),
        ):
            _ = workspace.objects(
                path,
                include_local_scopes=True,
                include_references=False,
            )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("nested", [False, True])
    def test_exported_constants_keep_their_declared_family(
        tmp_path: Path,
        *,
        nested: bool,
    ) -> None:
        """Exporting a class does not rename the family of its constants."""
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="flext-demo",
            package_name="flext_demo",
        )
        family = u.Infra.facade_families()["c"]
        directory = package / family.directory
        if nested:
            directory /= "domain"
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / "base.py"
        path.write_text(
            "from __future__ import annotations\n"
            "from typing import ClassVar\n"
            "class Declaration:\n"
            "    PROTOCOL_TOKEN: ClassVar[str] = 'fixture-token'\n"
            "__all__ = ['Declaration']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        with infra.rope_workspace(root) as workspace:
            constants = tuple(
                item
                for item in workspace.objects(
                    path,
                    include_local_scopes=True,
                    include_references=False,
                )
                if item.name == "PROTOCOL_TOKEN"
            )
        tm.that(constants, empty=False)
        for item in constants:
            tm.that(item.actual_tier, eq=family.suffix)
            tm.that(item.expected_tier, eq=family.suffix)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "relative_module",
        [
            "_utilities/base.py",
            "_protocols/base.py",
            "_models/base.py",
            "service.py",
        ],
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("typing_import", "name", "annotation"),
        [
            ("from typing import ClassVar", "PROTOCOL_TOKEN", "ClassVar[str]"),
            ("from typing import Final", "protocol_token", "Final[str]"),
            (
                "from typing import Final as Immutable",
                "protocol_token",
                "Immutable[str]",
            ),
            ("import typing as types", "protocol_token", "types.Final[str]"),
        ],
    )
    def test_constant_is_owned_by_constants_in_every_source_family(
        tmp_path: Path,
        relative_module: str,
        typing_import: str,
        name: str,
        annotation: str,
    ) -> None:
        """Observe the real Rope census without freezing configuration values."""
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="flext-demo",
            package_name="flext_demo",
        )
        path = package / relative_module
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            "from __future__ import annotations\n"
            f"{typing_import}\n"
            "class Declaration:\n"
            f"    {name}: {annotation} = 'fixture-token'\n",
            encoding=c.DEFAULT_ENCODING,
        )
        with infra.rope_workspace(root) as workspace:
            constants = tuple(
                item
                for item in workspace.objects(
                    path,
                    include_local_scopes=True,
                    include_references=False,
                )
                if item.name == name
            )
        tm.that(constants, none=False, empty=False)
        expected_family = u.Infra.facade_families()["c"].suffix
        for item in constants:
            tm.that(item.expected_tier, eq=expected_family)
            tm.that(item.actual_tier, ne=expected_family)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_user_final_homonym_remains_an_attribute(tmp_path: Path) -> None:
        """A user-defined Final name does not prove an immutable declaration."""
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="flext-demo",
            package_name="flext_demo",
        )
        path = package / "service.py"
        path.write_text(
            "from __future__ import annotations\n"
            "class Final:\n"
            "    pass\n"
            "class Declaration:\n"
            "    token: Final = 'fixture-token'\n",
            encoding=c.DEFAULT_ENCODING,
        )
        with infra.rope_workspace(root) as workspace:
            declaration = next(
                item
                for item in workspace.objects(
                    path,
                    include_local_scopes=True,
                    include_references=False,
                )
                if item.scope_path == "Declaration.token"
            )
        tm.that(declaration.kind, eq="attribute")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_generated_initializer_declares_no_census_object(
        tmp_path: Path,
    ) -> None:
        """A generated lazy map is a projection, not an authored constant."""
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="flext-demo",
            package_name="flext_demo",
        )
        body = (
            "from __future__ import annotations\n"
            '_LAZY_IMPORTS: dict[str, str] = {"Owner": ".owner"}\n'
            "__all__ = ('Owner',)\n"
            "install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)\n"
        )
        generated = package / "generated.py"
        generated.write_text(
            f"{c.Infra.AUTOGEN_MARKER}Regenerate with: make check\n{body}",
            encoding=c.DEFAULT_ENCODING,
        )
        authored = package / "authored.py"
        authored.write_text(body, encoding=c.DEFAULT_ENCODING)
        service = FlextInfraRefactorCensus(
            workspace_factory=infra.rope_workspace,
            repository_root=root,
            source_preview=infra.source_preview(root),
            options=m.Infra.CensusInput(
                repository_root=root,
                families=("c",),
                rules=("duplicate", "wrong_tier"),
            ),
        )
        objects = tuple(
            item
            for project in service.build_report().projects
            for item in project.objects
        )
        tm.that(
            [
                item.name
                for item in objects
                if Path(item.file_path).name == generated.name
            ],
            eq=[],
        )
        tm.that(
            [
                item.name
                for item in objects
                if Path(item.file_path).name == authored.name
            ],
            has="_LAZY_IMPORTS",
        )
