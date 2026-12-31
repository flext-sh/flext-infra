"""Declared project queries and immutable dependency payload boundaries.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from tests import (
    FlextInfraCodegenLazyInit,
    FlextInfraTestRunner,
    c,
    config,
    infra,
    m,
    p,
    tm,
    u,
)

pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraSourceOwnership:
    """Exercise the native source reader through its public planning facade."""

    @staticmethod
    def test_selected_lazy_package_leaves_other_utility_domains_unpublished(
        tmp_path: Path,
    ) -> None:
        """An explicitly selected initializer leaves an unrelated subfacade alone."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        u.Tests.standalone_workspace(root, root.name)
        u.Tests.copy_tracked_mise_seeds(root)
        selected = package / "services" / "_runtime"
        family = package / "_utilities"
        domain = family / "state.py"
        facade_name = "FlextTestProjectUtilitiesState"
        reader_name = f"{facade_name}Reader"
        original = (
            '"""State facade."""\n\n'
            "from __future__ import annotations\n"
            f"from {package.name}._utilities._state import {reader_name}\n"
            f"class {facade_name}({reader_name}):\n"
            '    """Read registered state."""\n'
            f'__all__: list[str] = ["{facade_name}"]\n'
        )
        for path, text in {
            selected.parent / c.Infra.INIT_PY: "",
            selected / c.Infra.INIT_PY: "",
            selected / "worker.py": "class Worker: pass\n__all__ = ['Worker']\n",
            package / c.Infra.UTILITIES_PY: (
                f"from {package.name}._utilities.state import {facade_name}\n"
                f"class FlextTestProjectUtilities({facade_name}):\n    pass\n"
                "u = FlextTestProjectUtilities\n"
                "__all__ = ['FlextTestProjectUtilities', 'u']\n"
            ),
            family / c.Infra.INIT_PY: "",
            family / "_state" / c.Infra.INIT_PY: (
                f"from .reader import {reader_name}\n__all__ = [{reader_name!r}]\n"
            ),
            family / "_state" / "reader.py": (
                '"""State reader."""\n\n'
                f"class {reader_name}:\n"
                '    """Read a stored state."""\n'
                "    @staticmethod\n"
                "    def read() -> int:\n"
                '        """Return the state value."""\n'
                "        return 1\n"
                f"__all__ = [{reader_name!r}]\n"
            ),
            domain: original,
        }.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding=c.DEFAULT_ENCODING)

        request = m.Infra.CodegenGenerateRequest(
            root=root,
            what=c.Infra.CodegenConformSurface.LAZY_INIT,
            scope=c.Infra.CodegenConformScope.SELF,
            module=f"{package.name}.services._runtime",
        )
        complete = tm.ok(
            u.Tests.conform_plan_result(
                root,
                request.model_copy(
                    update={
                        "what": c.Infra.CodegenConformSurface.ALL,
                        "module": None,
                    }
                ),
            )
        )
        generated = next(file for file in complete.files if file.path == domain)
        rendered = tm.not_none(generated.desired_content).decode(c.DEFAULT_ENCODING)
        tm.that(rendered.startswith(c.Infra.AUTOGEN_MARKER), eq=True)
        tm.that(
            rendered,
            has=[f"from {package.name}._utilities._state import", "return part.read()"],
        )
        manifest = next(
            file for file in complete.files if file.path == root / c.PYPROJECT_FILENAME
        )
        ruff_rows = u.Tests.toml_table_at(
            tm.not_none(manifest.desired_content).decode(c.DEFAULT_ENCODING),
            "tool",
            c.Infra.RUFF,
            c.Infra.LINT_SECTION,
            c.Infra.PER_FILE_IGNORES,
        )
        tm.that(
            ruff_rows[domain.relative_to(root).as_posix()],
            has="import-outside-top-level",
        )
        plan = tm.ok(u.Tests.conform_plan_result(root, request))
        tm.that(
            tuple(file.path for file in plan.files),
            has=selected / c.Infra.INIT_PY,
            lacks=[domain, family / c.Infra.INIT_PY],
        )
        tm.that(domain.read_text(encoding=c.DEFAULT_ENCODING), eq=original)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("width", ["short", "wrapped"])
    def test_future_local_exports_keep_the_elected_package_resource(
        tmp_path: Path, installed_dependency_path: Path, width: str
    ) -> None:
        """An ambient regular package cannot replace an elected future declaration."""
        root = u.Tests.git_repository(tmp_path / "planned")
        package_name = "future_owned"
        if width == "wrapped":
            limit = u.Infra.native_tool_setting(
                config.Infra.tooling, "ruff", "line-length", int
            )
            while len(f"    from {package_name}._constants.settings import (") <= limit:
                package_name += "_x"
        provider = installed_dependency_path / package_name
        provider.mkdir()
        (provider / c.Infra.INIT_PY).write_text(
            "__all__ = []\n", encoding=c.DEFAULT_ENCODING
        )
        (root / c.PYPROJECT_FILENAME).write_text(
            "[project]\nname = 'future-owned'\nversion = '1.0.0'\n"
            "authors = [{name = 'Native Source Test'}]\n"
            "license = 'MIT'\n"
            "[tool.hatch.build.targets.wheel]\n"
            f"packages = ['src/{package_name}']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        package = root / c.Infra.DEFAULT_SRC_DIR / package_name
        settings = package / "_constants" / "settings.py"
        planned = {
            settings: (
                "class FlextFutureOwnedSettingsConstants: pass\n"
                "c = FlextFutureOwnedSettingsConstants\n"
                "__all__ = ['FlextFutureOwnedSettingsConstants', 'c']\n"
            ),
        }
        with u.Infra.facade_source_project(root, planned_sources=planned) as (
            project,
            _,
        ):
            tm.that(project.source_query(settings, "isfile"), eq=True)
            tm.that(
                Path(tm.not_none(project.find_module(package_name)).real_path),
                eq=provider,
            )
            analysis = tm.ok(
                FlextInfraCodegenLazyInit(repository_root=root).plan_files(
                    source_project=project
                )
            )
            target = next(
                file
                for file in analysis
                if file.path == settings.parent / c.Infra.INIT_PY
            )
            text = tm.not_none(target.desired_content).decode(c.DEFAULT_ENCODING)
            tm.that(text, contains="FlextFutureOwnedSettingsConstants")
            tm.fail(package.exists())

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "surface",
        [
            c.Infra.CodegenConformSurface.LAZY_INIT,
            c.Infra.CodegenConformSurface.FACADES,
        ],
    )
    def test_scoped_publication_leaves_unselected_tracked_content(
        tmp_path: Path,
        session_runtime: p.Tests.SessionRuntime,
        surface: c.Infra.CodegenConformSurface,
    ) -> None:
        """Scoped generation publishes once and never touches unselected content."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        layout = tm.not_none(u.Infra.layout(root))
        family = u.Infra.facade_family_declared_by(c.Infra.UTILITIES_PY)
        utilities = package / c.Infra.UTILITIES_PY
        u.Tests.write_lazy_init_namespace_module(
            utilities, class_name=f"{layout.class_stem}{family.suffix}", alias="u"
        )
        owner = package / family.directory
        owner.mkdir()
        reader = f"{layout.class_stem}{family.suffix}Reader"
        (owner / c.Infra.INIT_PY).write_text(
            f"from .reader import {reader}\n\n__all__ = [{reader!r}]\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (owner / "reader.py").write_text(
            f"class {reader}:\n"
            "    @staticmethod\n"
            "    def read() -> int:\n"
            "        return 1\n"
            f"__all__ = [{reader!r}]\n",
            encoding=c.DEFAULT_ENCODING,
        )
        guide = root / "docs" / "guides" / "execution-context.md"
        guide.parent.mkdir(parents=True)
        guide.write_text("# Original unselected guide\n", encoding=c.DEFAULT_ENCODING)
        u.Tests.git_bootstrap(root, ("add", "--", str(guide.relative_to(root))))
        tm.ok(
            u.Tests.create_python_environment(
                root,
                dependency_projects=u.Tests.python_dependency_projects(
                    root, session_runtime=session_runtime
                ),
                session_runtime=session_runtime,
            )
        )
        request = m.Infra.CodegenGenerateRequest(
            root=root,
            what=surface,
            module=(
                package.name
                if surface == c.Infra.CodegenConformSurface.LAZY_INIT
                else f"{package.name}.{utilities.stem}"
            ),
        )
        tm.ok(infra.codegen_generate(request))
        target = (
            package / c.Infra.INIT_PY
            if surface == c.Infra.CodegenConformSurface.LAZY_INIT
            else utilities
        )
        published = target.read_bytes()
        tm.ok(infra.codegen_generate(request))
        tm.that(target.read_bytes(), eq=published)
        tm.that(
            u.Tests.run_lazy_init_probe(
                f"from {package.name}.utilities import u\n"
                f"assert u.__name__ == {f'{layout.class_stem}{family.suffix}'!r}\n"
                + (
                    "assert u.read() == 1\n"
                    if surface == c.Infra.CodegenConformSurface.FACADES
                    else f"import {package.name} as package\nassert package.u is u\n"
                )
                + "print('consumed')\n",
                python_paths=(str(layout.src_dir),),
                cwd=root,
            ),
            eq=["consumed"],
        )
        tm.that(
            guide.read_text(encoding=c.DEFAULT_ENCODING),
            eq="# Original unselected guide\n",
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("nested", [False, True])
    def test_dependency_membership_is_not_project_ownership(
        tmp_path: Path, *, nested: bool
    ) -> None:
        """The elected runtime has the same query boundary inside or outside root."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        runtime = u.Tests.git_repository(
            root if nested else tmp_path, name="dependency_runtime"
        )
        source = runtime / "provider.py"
        source.write_text("class Provider:\n    pass\n", encoding=c.DEFAULT_ENCODING)
        candidate = runtime / "new_package" / "__init__.py"
        with (
            tm.scope(python_paths=(str(runtime),)),
            u.Infra.facade_source_project(root) as (project, sources),
        ):
            tm.fail(project.source_query(candidate, "isfile"))
            tm.that(project.source_children(runtime), has=source)
            tm.that(project.source_text(source), eq="class Provider:\n    pass\n")
            tm.fail(any(path.is_relative_to(runtime) for path in sources))
            tm.that(project.source_query(package / "absent.py", "isfile"), eq=False)
