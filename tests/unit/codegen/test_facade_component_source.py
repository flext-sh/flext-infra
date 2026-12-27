"""Behavior tests for composing a facade from its declared family providers.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from functools import partial
from typing import TYPE_CHECKING, ClassVar

from tests import FlextInfraRopeWorkspace, FlextInfraTestRunner, c, infra, p, tm, u

pytestmark = FlextInfraTestRunner.nodes.mark.slow

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraFacadeComponentSource:
    """Validate that the composed facade is built from the facade's own source."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_nested_namespace_from_family_keeps_facade_source(
        tmp_path: Path,
    ) -> None:
        """A nested namespace whose base lives in the family stays the facade's.

        Premise: inspecting the namespace's family bases must not rebind the
        facade resource. When it did, the composed text came from the last
        inspected provider module while the class layout came from the facade,
        splicing the facade header into the provider body.
        """
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="flext-sample",
            package_name="flext_sample",
        )
        family = u.Infra.facade_family_declared_by(c.Infra.CONSTANTS_PY)
        directory = package / family.directory
        (package / c.Infra.INIT_PY).write_text("", encoding=c.DEFAULT_ENCODING)
        (directory / c.Infra.INIT_PY).parent.mkdir(parents=True, exist_ok=True)
        (directory / c.Infra.INIT_PY).write_text(
            "from flext_sample._constants.base import FlextSampleConstantsBase\n"
            "__all__ = ['FlextSampleConstantsBase']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (directory / "base.py").write_text(
            '"""Provider body that must never become the facade."""\n\n'
            "class FlextSampleConstantsBase:\n"
            "    PROVIDER_ONLY = 'provider-only-marker'\n"
            "    PADDING = (\n"
            + "".join(f"        'line-{index}',\n" for index in range(40))
            + "    )\n\n"
            "__all__ = ['FlextSampleConstantsBase']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        facade = package / c.Infra.CONSTANTS_PY
        facade.write_text(
            '"""Sample facade."""\n\n'
            "from flext_sample._constants import FlextSampleConstantsBase\n\n\n"
            "class FlextSampleConstants:\n"
            "    class Sample(FlextSampleConstantsBase):\n"
            "        pass\n\n\n"
            "c = FlextSampleConstants\n"
            "__all__ = ['FlextSampleConstants', 'c']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            rendered = tm.ok(
                u.Infra.facade_component_source(
                    rope.rope_project,
                    facade,
                    directory,
                    family=c.Infra.FacadeFamily.C,
                )
            )
        ast.parse(rendered)
        tm.that(rendered, has="class FlextSampleConstants")
        tm.that("provider-only-marker" in rendered, eq=False)

    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("declaration", "expected_names"),
        [
            FlextInfraTestRunner.nodes.param(
                'class Composer:\n    """Published aliases."""\n    Part = Part\n',
                ("Part",),
                id="direct-alias-with-docstring",
            ),
            FlextInfraTestRunner.nodes.param(
                "class Composer(Part):\n    Part = Part\n",
                ("Composer", "Part"),
                id="direct-base",
            ),
            FlextInfraTestRunner.nodes.param(
                "class Composer:\n    Part = Part\n"
                "    def deliver(self) -> str:\n        return 'part'\n",
                ("Composer", "Part"),
                id="direct-behavior",
            ),
            FlextInfraTestRunner.nodes.param(
                "if True:\n    class Composer:\n        Part = Part\n",
                ("Composer", "Part"),
                id="conditional-alias",
            ),
        ],
    )
    def test_declarations_follow_candidate_ast_and_restore_provider_identity(
        self,
        tmp_path: Path,
        declaration: str,
        expected_names: tuple[str, ...],
    ) -> None:
        """Candidate ASTs preserve selection, unchanged owners and physical sources."""
        root, directory, _facade = self._sample_family(
            tmp_path,
            {"Part": "    pass\n"},
            "class FlextSampleConstants:\n    pass",
        )
        composer = directory / "composer.py"
        prefix = "from flext_sample._constants.part import Part\n"
        suffix = "__all__ = ['Composer']\n"
        original = f"{prefix}class Composer:\n    Part = Part\n{suffix}"
        composer.write_text(original, encoding=c.DEFAULT_ENCODING)
        with FlextInfraRopeWorkspace.open_workspace(root) as workspace:
            project = workspace.rope_project
            before = u.Infra.facade_component_declarations(project, directory)
            tm.that(tuple(owner.get_name() for _path, owner in before), eq=("Part",))
            provider = before[0][1]
            declared = u.Infra.workspace_declared_sources(
                root,
                (),
                {composer: f"{prefix}{declaration}{suffix}"},
                source_project=project,
            )
            with project.source_view(
                declared_files=declared, additional_source_folders=None
            ):
                changed = u.Infra.facade_component_declarations(project, directory)
                tm.that(
                    tuple(owner.get_name() for _path, owner in changed),
                    eq=expected_names,
                )
                tm.that(dict(changed)[directory / "part.py"] is provider, eq=True)
            restored = u.Infra.facade_component_declarations(project, directory)
            tm.that(tuple(owner.get_name() for _path, owner in restored), eq=("Part",))
            tm.that(restored[0][1] is provider, eq=True)
        tm.that(composer.read_text(encoding=c.DEFAULT_ENCODING), eq=original)

    @staticmethod
    def _sample_family(
        tmp_path: Path, parts: dict[str, str], facade: str
    ) -> tuple[Path, Path, Path]:
        """Write a ``flext_sample`` constants family and its facade.

        Returns:
            The workspace root, the family directory and the facade path.

        """
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="flext-sample",
            package_name="flext_sample",
        )
        family = u.Infra.facade_family_declared_by(c.Infra.CONSTANTS_PY)
        directory = package / family.directory
        (package / c.Infra.INIT_PY).write_text("", encoding=c.DEFAULT_ENCODING)
        directory.mkdir(parents=True, exist_ok=True)
        (directory / c.Infra.INIT_PY).write_text(
            "".join(
                f"from flext_sample._constants.{module} import {name}\n"
                for module, name in ((name.lower(), name) for name in parts)
            )
            + f"__all__ = {sorted(parts)!r}\n",
            encoding=c.DEFAULT_ENCODING,
        )
        for name, body in parts.items():
            (directory / f"{name.lower()}.py").write_text(
                '"""Sample part."""\n\n'
                "from typing import ClassVar\n\n\n"
                f"class {name}:\n{body}\n\n"
                f"__all__ = [{name!r}]\n",
                encoding=c.DEFAULT_ENCODING,
            )
        path = package / c.Infra.CONSTANTS_PY
        path.write_text(
            '"""Sample facade."""\n\n'
            "from flext_core import FlextConstants\n\n"
            "from flext_sample._constants import "
            + ", ".join(sorted(parts))
            + "\n\n\n"
            + facade
            + "\n\nc = FlextSampleConstants\n"
            "__all__ = ['FlextSampleConstants', 'c']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        return root, directory, path

    @staticmethod
    def _render(root: Path, directory: Path, facade: Path) -> str:
        """Render the facade once through the public composition owner.

        Returns:
            The rendered facade source.

        """
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            return tm.ok(
                u.Infra.facade_component_source(
                    rope.rope_project, facade, directory, family=c.Infra.FacadeFamily.C
                )
            )

    @staticmethod
    def _class_bases(source: str, *path: str) -> list[str]:
        """Read the base expressions of a (nested) class.

        Returns:
            The class's base expressions in declaration order.

        """
        body: list[ast.stmt] = ast.parse(source).body
        node: ast.ClassDef | None = None
        for name in path:
            node = next(
                item
                for item in body
                if isinstance(item, ast.ClassDef) and item.name == name
            )
            body = node.body
        return [ast.unparse(base) for base in tm.not_none(node).bases]

    PARTS: ClassVar[dict[str, str]] = {
        "FlextSampleConstantsBase": "    MARKER: ClassVar[str] = 'base'\n",
        "FlextSampleConstantsExtra": "    EXTRA: ClassVar[str] = 'extra'\n",
    }

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "facade",
        [
            (
                "class FlextSampleConstants(\n"
                "    FlextConstants,\n"
                "    # authored note between bases\n"
                "    FlextSampleConstantsBase,\n"
                "    FlextSampleConstantsExtra,\n"
                "):\n"
                '    """Sample constants."""'
            ),
            (
                "class FlextSampleConstants(\n"
                "    FlextConstants, FlextSampleConstantsBase\n"
                "):\n"
                '    """Sample constants."""\n\n'
                "    class Sample(\n"
                "        FlextSampleConstantsExtra,\n"
                "    ):\n"
                '        """Domain namespace."""'
            ),
            'class FlextSampleConstants(FlextConstants):\n    """Sample constants."""',
            (
                "class FlextSampleConstants(\n"
                "    FlextConstants,\n"
                "    FlextSampleConstantsBase,\n"
                "    FlextSampleConstantsExtra,\n"
                "):\n"
                '    """Sample constants."""\n\n'
                "    class Sample(\n"
                "        FlextSampleConstantsBase,\n"
                "        FlextSampleConstantsExtra,\n"
                "    ):\n"
                '        """Domain namespace."""'
            ),
        ],
        ids=["flat", "root-and-multiline-nested", "family-only", "trailing-run"],
    )
    def test_own_parts_compose_the_nested_domain_namespace(
        self, tmp_path: Path, facade: str
    ) -> None:
        """Own parts never flatten onto a facade composed on an upstream family.

        Premise (flext-0in0k.32): with no inherited namespace the planner
        composed the package parts on the outer class, so ``c.Sample`` did
        not exist; a facade with parts on both the root and the nested class
        composed them twice. The outer class keeps only the upstream family,
        the nested domain class composes every part, and a second render of
        the generated facade is byte-identical.
        """
        root, directory, path = self._sample_family(tmp_path, self.PARTS, facade)
        rendered = self._render(root, directory, path)
        tm.that(
            self._class_bases(rendered, "FlextSampleConstants"), eq=["FlextConstants"]
        )
        tm.that(
            sorted(self._class_bases(rendered, "FlextSampleConstants", "Sample")),
            eq=sorted(self.PARTS),
        )
        path.write_text(rendered, encoding=c.DEFAULT_ENCODING)
        tm.that(self._render(root, directory, path), eq=rendered)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_holder_part_composes_its_domain_class(self, tmp_path: Path) -> None:
        """A part that only holds the domain class contributes ``Part.<Domain>``.

        Composing the holder whole would nest the namespace twice
        (``c.Sample.Sample.X``); its own domain class keeps ``c.Sample.X``.
        """
        root, directory, path = self._sample_family(
            tmp_path,
            {
                "FlextSampleConstantsBase": "    class Sample:\n"
                "        MARKER: ClassVar[str] = 'held'\n"
            },
            "class FlextSampleConstants(FlextConstants, FlextSampleConstantsBase):\n"
            '    """Sample constants."""',
        )
        rendered = self._render(root, directory, path)
        tm.that(
            self._class_bases(rendered, "FlextSampleConstants", "Sample"),
            eq=["FlextSampleConstantsBase.Sample"],
        )

    @FlextInfraTestRunner.nodes.mark.slow
    def test_earlier_generated_header_is_rewritten(self, tmp_path: Path) -> None:
        """A facade still carrying the pre-ADR-037 header gets the current one.

        Premise: the facade kept its whole prefix, so a header naming the
        retired ``make check`` verb survived every ``make check``. The marker
        keeps the file generated; the line is rewritten to
        ``c.Infra.AUTOGEN_HEADER`` and a second render is byte-identical.
        """
        root, directory, path = self._sample_family(
            tmp_path,
            self.PARTS,
            "class FlextSampleConstants(FlextConstants, "
            + ", ".join(sorted(self.PARTS))
            + "):\n"
            '    """Sample constants."""',
        )
        path.write_text(
            f"{c.Infra.AUTOGEN_MARKER}Regenerate with: make check\n"
            + path.read_text(encoding=c.DEFAULT_ENCODING),
            encoding=c.DEFAULT_ENCODING,
        )
        rendered = self._render(root, directory, path)
        tm.that(rendered.partition("\n")[0], eq=c.Infra.AUTOGEN_HEADER)
        path.write_text(rendered, encoding=c.DEFAULT_ENCODING)
        tm.that(self._render(root, directory, path), eq=rendered)

    def test_unchanged_facade_revalidates_candidate_provider(
        self, tmp_path: Path
    ) -> None:
        """An unchanged facade rejects an invalid provider and restores its view."""
        root, directory, path = self._sample_family(
            tmp_path,
            self.PARTS,
            'class FlextSampleConstants(FlextConstants):\n    """Sample constants."""',
        )
        rendered = self._render(root, directory, path)
        path.write_text(rendered, encoding=c.DEFAULT_ENCODING)
        provider = directory / "flextsampleconstantsextra.py"
        original = provider.read_text(encoding=c.DEFAULT_ENCODING)
        with FlextInfraRopeWorkspace.open_workspace(root) as workspace:
            render = partial(
                u.Infra.facade_component_source,
                workspace.rope_project,
                path,
                directory,
                family=c.Infra.FacadeFamily.C,
            )
            tm.that(tm.ok(render()), eq=rendered)
            with workspace.rope_project.source_view(
                declared_files=u.Infra.workspace_declared_sources(
                    root,
                    (),
                    {
                        provider: "class Left: pass\nclass Right: pass\n"
                        "class Forward(Left, Right): pass\n"
                        "class Reverse(Right, Left): pass\n"
                        "class FlextSampleConstantsExtra(Forward, Reverse): pass\n"
                        "__all__ = ['FlextSampleConstantsExtra']\n"
                    },
                    source_project=workspace.rope_project,
                ),
                additional_source_folders=None,
            ):
                tm.that(workspace.rope_project.source_text(path), eq=rendered)
                tm.fail(render(), has="Inconsistent class MRO:")
            tm.that(tm.ok(render()), eq=rendered)
        tm.that(provider.read_text(encoding=c.DEFAULT_ENCODING), eq=original)
        tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=rendered)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_part_declaring_the_domain_beside_members_composes_whole(
        self, tmp_path: Path
    ) -> None:
        """A part with a real domain class beside other members composes whole.

        ``flext-tap-ldap`` precedent: consumers read ``p.TapLdap.TapLdap``
        and ``p.TapLdap.Root`` through the nested namespace.
        """
        root, directory, path = self._sample_family(
            tmp_path,
            {
                "FlextSampleConstantsBase": "    OTHER: ClassVar[str] = 'loose'\n\n"
                "    class Sample:\n"
                "        MARKER: ClassVar[str] = 'held'\n"
            },
            "class FlextSampleConstants(FlextConstants, FlextSampleConstantsBase):\n"
            '    """Sample constants."""',
        )
        rendered = self._render(root, directory, path)
        tm.that(
            self._class_bases(rendered, "FlextSampleConstants", "Sample"),
            eq=["FlextSampleConstantsBase"],
        )

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("heirs", "bases"),
        [
            ({"SecondPart": "FirstPart[str]"}, ["SecondPart", "FirstPart[int]"]),
            (
                {"SecondPart": "FirstPart[str]", "ThirdPart": "FirstPart[str]"},
                ["ThirdPart", "SecondPart", "FirstPart[int]"],
            ),
            (
                {"SecondPart[T]": "FirstPart[str]", "ThirdPart": "SecondPart[int]"},
                ["ThirdPart", "SecondPart[str]", "FirstPart[int]"],
            ),
        ],
        ids=["one-heir", "two-heirs", "chain"],
    )
    def test_root_precedence_keeps_a_parameterized_base_behind_its_heirs(
        self,
        native_consumer: p.Tests.NativeConsumer,
        tmp_path: Path,
        heirs: dict[str, str],
        bases: list[str],
    ) -> None:
        """A root that names only the covered base never moves it before its heirs."""
        root, directory, path = self._sample_family(
            tmp_path,
            {"FirstPart": "    pass\n"},
            "class FlextSampleConstants(FlextConstants):\n"
            "    class Sample(FirstPart):\n        pass",
        )
        domain = directory / "_domain"
        domain.mkdir()
        owner = directory / "domain.py"
        module = "flext_sample._constants._domain"
        parts = {"FirstPart[T]": "", **heirs}
        imports = {
            name: f"from {module}.{name.lower()} import {name}\n"
            for name in (declared.partition("[")[0] for declared in parts)
        }
        sources = {
            path: path.read_text(encoding=c.DEFAULT_ENCODING).replace(
                "from flext_sample._constants import FirstPart\n", imports["FirstPart"]
            ),
            directory / c.Infra.INIT_PY: "",
            domain / c.Infra.INIT_PY: (
                "".join(imports.values()) + f"__all__ = {sorted(imports)!r}\n"
            ),
            owner: (
                "".join(imports.values())
                + f"class SampleDomain({', '.join(bases)}):\n    pass\n"
                + "__all__ = ['SampleDomain']\n"
            ),
        }
        for name, (declared, base) in zip(imports, parts.items(), strict=True):
            sources[domain / f"{name.lower()}.py"] = (
                imports.get(base.partition("[")[0], "")
                + f"class {declared}({base}):\n    {name.upper()} = 'kept'\n"
                + f"__all__ = [{name!r}]\n"
            )
        for source_path, source in sources.items():
            source_path.write_text(source, encoding=c.DEFAULT_ENCODING)
        (directory / "firstpart.py").unlink()
        generations: list[str] = []
        for _generation in range(2):
            with FlextInfraRopeWorkspace.open_workspace(root) as rope:
                rendered = tm.ok(
                    u.Infra.facade_component_source(
                        rope.rope_project,
                        owner,
                        domain,
                        family=c.Infra.FacadeFamily.C,
                        owner_name="SampleDomain",
                    )
                )
            tm.that(self._class_bases(rendered, "SampleDomain"), eq=bases)
            owner.write_text(rendered, encoding=c.DEFAULT_ENCODING)
            generations.append(rendered)
        tm.that(generations[1], eq=generations[0])
        native_consumer(
            f"sys.path.insert(0, {str(path.parent.parent)!r})\n"
            "from flext_sample._constants.domain import SampleDomain\n"
            "assert SampleDomain.__orig_bases__[-1].__args__ == (int,)\n",
            cwd=root,
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_upstream_base_keeps_comments_and_layout(
        tmp_path: Path,
    ) -> None:
        """Composing on an upstream family keeps its class name and the layout.

        Premise (flext-7snh0): the canonicalizer re-rendered the whole facade,
        dropping every comment. The upstream base stays its class name
        (ADR-028 Decision 10, ``facade-base-by-class-name``) and the authored
        domain namespace survives with its note.
        """
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="flext-sample",
            package_name="flext_sample",
        )
        family = u.Infra.facade_family_declared_by(c.Infra.CONSTANTS_PY)
        directory = package / family.directory
        (package / c.Infra.INIT_PY).write_text("", encoding=c.DEFAULT_ENCODING)
        directory.mkdir(parents=True, exist_ok=True)
        (directory / c.Infra.INIT_PY).write_text("", encoding=c.DEFAULT_ENCODING)
        facade = package / c.Infra.CONSTANTS_PY
        facade.write_text(
            '"""Sample facade."""\n\n'
            "from typing import ClassVar\n\n"
            "from flext_core import FlextConstants\n\n\n"
            "class FlextSampleConstants(FlextConstants):\n"
            "    # Authored note that must survive the canonical projection.\n"
            "    class Sample:\n"
            "        MARKER: ClassVar[str] = 'kept'\n\n\n"
            "c = FlextSampleConstants\n"
            "__all__ = ['FlextSampleConstants', 'c']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            rendered = tm.ok(
                u.Infra.facade_component_source(
                    rope.rope_project,
                    facade,
                    directory,
                    family=c.Infra.FacadeFamily.C,
                )
            )
        ast.parse(rendered)
        tm.that(rendered, has="# Authored note that must survive")
        tm.that(rendered, has="from flext_core import FlextConstants")
        tm.that(rendered, has="class FlextSampleConstants(FlextConstants):")
        tm.that(rendered, has="    class Sample:")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "case",
        [
            FlextInfraTestRunner.nodes.param(
                (None, None, False, False, "flext_retired_fixture"), id="undeclared"
            ),
            FlextInfraTestRunner.nodes.param(
                ("flext_api", None, False, False, None), id="fresh-import"
            ),
            FlextInfraTestRunner.nodes.param(
                ("flext_api", None, False, True, None), id="replay"
            ),
            FlextInfraTestRunner.nodes.param(
                ("flext_absent_fixture", None, False, False, "flext_absent_fixture"),
                id="absent-successor",
            ),
            FlextInfraTestRunner.nodes.param(
                ("flext_api", "Api.AuthOnly", False, False, "c.Api.AuthOnly"),
                id="removed-nested-member",
            ),
            FlextInfraTestRunner.nodes.param(
                ("flext_api", None, True, False, "needs one proven import"),
                id="competing-import",
            ),
        ],
    )
    def test_generated_facade_can_replace_a_removed_upstream(
        tmp_path: Path,
        native_consumer: p.Tests.NativeConsumer,
        case: tuple[str | None, str | None, bool, bool, str | None],
    ) -> None:
        """A generated facade can move to a published base without the old package."""
        successor, used_member, competing, replay, refusal = case
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        facade = package / c.Infra.CONSTANTS_PY
        retired = "from flext_retired_fixture import FlextRetiredFixtureConstants\n"
        guard = (
            f"from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    {retired}\n"
            if competing
            else ""
        )
        source = (
            f"{c.Infra.AUTOGEN_MARKER}\n{retired}{guard}"
            "from flext_infra import FlextInfraConstants\n"
            "\n"
            "class FlextTestProjectConstants(\n"
            "    FlextRetiredFixtureConstants, FlextInfraConstants\n"
            "):\n"
            "    class TestProject:\n"
            "        VALUE = 'preserved'\n"
            "\n"
            "c = FlextTestProjectConstants\n"
            "__all__ = ['FlextTestProjectConstants', 'c']\n"
        )
        facade.write_text(source, encoding=c.DEFAULT_ENCODING)
        if used_member is not None:
            (package / "consumer.py").write_text(
                f"from {package.name} import c as published\n"
                f"VALUE = published.{used_member}\n",
                encoding=c.DEFAULT_ENCODING,
            )
        request = u.Tests.conform_request(
            root,
            what=c.Infra.CodegenConformSurface.FACADES,
            mode=c.Infra.CodegenConformMode.APPLY,
            module=f"{package.name}.constants",
        )
        if successor is None:
            with FlextInfraTestRunner.nodes.raises(
                ValueError, match="flext_retired_fixture"
            ):
                infra.codegen_conform(request)
            tm.that(facade.read_text(encoding=c.DEFAULT_ENCODING), eq=source)
            return
        config_path = root / c.CONFIG_DIR_NAME / c.Infra.CODEGEN_CONFIG_FILENAME
        config_path.parent.mkdir(exist_ok=True)
        tm.ok(
            u.Cli.yaml_dump(
                config_path,
                {
                    "Infra": {
                        "codegen": {
                            "repository": {
                                "facade_upstream_replacements": {
                                    "flext_retired_fixture": successor
                                },
                            }
                        }
                    },
                },
            )
        )
        if refusal is not None:
            with FlextInfraTestRunner.nodes.raises(ValueError, match=refusal):
                infra.codegen_conform(request)
            tm.that(facade.read_text(encoding=c.DEFAULT_ENCODING), eq=source)
            return
        u.Tests.write_standalone_workspace_manifest(root, root.name)
        tm.ok(
            infra.codegen_conform(
                u.Tests.conform_request(
                    root,
                    what=c.Infra.CodegenConformSurface.LAZY_INIT,
                    mode=c.Infra.CodegenConformMode.APPLY,
                )
            )
        )
        if replay:
            checked = tm.ok(
                infra.codegen_conform(
                    u.Tests.conform_request(
                        root,
                        what=c.Infra.CodegenConformSurface.LAZY_INIT,
                    )
                )
            )
            tm.that(checked.written_files, eq=())
            return
        native_consumer(
            "from importlib.util import find_spec\n"
            "from flext_api import c as api\n"
            "from flext_infra import c as tooling\n"
            f"sys.path.insert(0, {str(package.parent)!r})\n"
            f"from {package.name} import c\n"
            "assert find_spec('flext_retired_fixture') is None\n"
            "assert c.__bases__ == (api, tooling)\n"
            "assert c.TestProject.VALUE == 'preserved'\n",
            cwd=root,
        )
