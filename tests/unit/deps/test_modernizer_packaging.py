"""Public conformance contract for declared Python distribution roots.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path, PurePosixPath
from typing import Literal

import flext_infra
from flext_infra import FlextInfraCli
from flext_infra.deps import FlextInfraPyprojectModernizer
from tests import c, m, t, tm, u


class TestsFlextInfraDepsModernizerPackaging:
    """Conformance contract for declared Python distribution roots."""

    @staticmethod
    def _declared_roots() -> tuple[t.NonEmptyStr, t.NonEmptyStr]:
        """Derive arbitrary valid roots from the typed project fixture owner.

        Returns:
            The resulting ``tuple[t.NonEmptyStr, t.NonEmptyStr]``.

        """
        package_name = u.Tests.project_spec("flext-packaging-fixture").package_name
        return f"{package_name}_entry", f"{package_name}_client"

    def _prepare_project(
        self,
        root: Path,
        *,
        materialize_module: bool,
        materialize_package: bool,
    ) -> tuple[t.NonEmptyStr, t.NonEmptyStr]:
        """Materialize one provider-governed project through shared typed fixtures.

        Returns:
            The resulting ``tuple[t.NonEmptyStr, t.NonEmptyStr]``.

        """
        _ = u.Tests.standalone_workspace(root, "flext-packaging-fixture")
        root_module, root_package = self._declared_roots()
        source_root = root / c.Infra.DEFAULT_SRC_DIR
        if materialize_module:
            tm.ok(
                u.Cli.atomic_write_text_file(
                    source_root / f"{root_module}.py",
                    "VALUE = 1\n",
                ),
            )
        if materialize_package:
            # The declared root keeps its initializer, and the distribution
            # root package gets a real module with declared exports: the
            # planner only emits a WRITE plan (the public export contract the
            # fresh-import validation demands) for a root that publishes at
            # least one local module.
            tm.ok(
                u.Cli.atomic_write_text_file(
                    source_root / root_package / c.Infra.INIT_PY,
                    '"""Fixture."""\n',
                ),
            )
            module_root = source_root / "flext_packaging_fixture"
            tm.ok(
                u.Cli.atomic_write_text_file(
                    module_root / "core.py",
                    'VALUE = 1\n\n__all__: list[str] = ["VALUE"]\n',
                ),
            )
            tm.ok(
                u.Cli.atomic_write_text_file(
                    module_root / c.Infra.INIT_PY,
                    '"""Fixture package."""\n',
                ),
            )
        _ = u.Tests.write_standalone_workspace_manifest(
            root,
            "flext-packaging-fixture",
            declaration=u.Tests.StandaloneManifestDeclaration(
                root_modules=[root_module],
                root_packages=[root_package],
                # The fixture package ships no cli module, so it declares none.
                cli_module=False,
            ),
        )
        u.Tests.git_bootstrap(
            root,
            (
                "remote",
                "set-url",
                c.Infra.GIT_ORIGIN,
                u.Tests.repository_ref("flext-packaging-fixture").url,
            ),
        )
        u.Tests.copy_tracked_mise_seeds(root)
        return root_module, root_package

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def _conform_self(infra_git_repo: Path) -> int:
        """Run codegen conform self-apply through the public CLI entrypoint.

        Returns:
            The resulting ``int``.

        """
        return FlextInfraCli.infra_main([
            c.Infra.CLI_GROUP_CODEGEN,
            "conform",
            "--root",
            str(infra_git_repo),
            "--scope",
            c.Infra.CodegenConformScope.SELF.value,
            "--mode",
            c.Infra.CodegenConformMode.APPLY.value,
        ])

    @staticmethod
    def _assert_uv_cache_keys(manifest: str, package_root: PurePosixPath) -> None:
        """Assert the uv cache keys follow sources and ignore written bytecode."""
        # uv rebuilds a non-editable install only when a cache key changes, so
        # the package sources are keys beside uv's own manifest defaults.
        cache_keys = {
            str(u.Tests.toml_mapping(entry)["file"])
            for entry in u.Tests.toml_list(
                u.Tests.toml_table_at(manifest, c.Infra.TOOL, "uv")["cache-keys"]
            )
        }
        tm.that(
            cache_keys,
            eq={
                *c.Infra.UV_PROJECT_CACHE_KEY_FILES,
                *(
                    f"{c.Infra.DEFAULT_SRC_DIR}/{pattern}"
                    for pattern in c.Infra.UV_TREE_CACHE_KEY_GLOBS
                ),
            },
        )
        # Bytecode an import writes under the sources is no key, so running the
        # package never makes uv rebuild its editable install; sources still are.
        for path, keyed in (
            (package_root / "__pycache__" / "m.cpython-313.pyc", False),
            (package_root / "__pycache__" / "m.cpython-313-pytest-9.2.0.pyc", False),
            (package_root / "m.py", True),
            (package_root / "py.typed", True),
            (package_root / "templates" / "x.j2", True),
            (package_root / "abc", True),
        ):
            tm.that(
                any(path.full_match(key) for key in cache_keys),
                eq=keyed,
                msg=str(path),
            )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_conform_packages_every_declared_python_root(
        self,
        infra_git_repo: Path,
    ) -> None:
        """The public generator emits matching bounded wheel and sdist targets."""
        root_module, root_package = self._prepare_project(
            infra_git_repo,
            materialize_module=True,
            materialize_package=True,
        )

        applied = self._conform_self(infra_git_repo)

        tm.that(applied, eq=0)
        manifest = (infra_git_repo / c.PYPROJECT_FILENAME).read_text(encoding="utf-8")
        wheel = u.Tests.toml_table_at(
            manifest,
            c.Infra.TOOL,
            "hatch",
            "build",
            "targets",
            "wheel",
        )
        sdist = u.Tests.toml_table_at(
            manifest,
            c.Infra.TOOL,
            "hatch",
            "build",
            "targets",
            "sdist",
        )
        primary_package = u.Tests.project_spec("flext-packaging-fixture").package_name
        package_paths = {
            f"{c.Infra.DEFAULT_SRC_DIR}/{primary_package}",
            f"{c.Infra.DEFAULT_SRC_DIR}/{root_package}",
        }
        module_path = f"{c.Infra.DEFAULT_SRC_DIR}/{root_module}.py"
        tm.that(
            set(u.Tests.toml_list(wheel["only-include"])),
            eq=package_paths,
        )
        tm.that(
            u.Tests.toml_mapping(wheel["force-include"]),
            has=module_path,
            msg=manifest,
        )
        tm.that(
            u.Tests.toml_mapping(wheel["force-include"])[module_path],
            eq=f"{root_module}.py",
        )
        included = set(u.Tests.toml_list(sdist["only-include"]))
        tm.ok(package_paths <= included)
        tm.that(u.Tests.toml_mapping(sdist["force-include"]), has=module_path)
        tm.that(
            u.Tests.toml_mapping(sdist["force-include"])[module_path],
            eq=module_path,
        )
        # Hatch copies forced files into editable wheels, so nothing may be
        # forced at an import package's location; the producer declaration
        # rides as distribution metadata instead.
        tm.that(
            u.Tests.toml_mapping(wheel["extra-metadata"])[c.PYPROJECT_FILENAME],
            eq=c.PYPROJECT_FILENAME,
        )
        forced_destinations = {
            str(destination)
            for destination in u.Tests.toml_mapping(wheel["force-include"]).values()
        }
        tm.that(forced_destinations, eq={f"{root_module}.py"})
        tm.that(
            u.Tests.toml_strings(wheel.get("exclude", [])),
            lacks=f"/{c.Infra.DEFAULT_SRC_DIR}/{primary_package}/{c.CONFIG_DIR_NAME}",
        )
        tm.that(
            u.Tests.toml_mapping(sdist["force-include"])[c.PYPROJECT_FILENAME],
            eq=c.PYPROJECT_FILENAME,
        )
        self._assert_uv_cache_keys(
            manifest,
            PurePosixPath(c.Infra.DEFAULT_SRC_DIR, tm.not_none(primary_package)),
        )

        fixed_point = FlextInfraCli.infra_main([
            c.Infra.CLI_GROUP_CODEGEN,
            "conform",
            "--root",
            str(infra_git_repo),
            "--scope",
            c.Infra.CodegenConformScope.SELF.value,
            "--mode",
            c.Infra.CodegenConformMode.CHECK.value,
        ])
        tm.that(fixed_point, eq=0)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_conform_repairs_a_stale_sdist_entry(self, infra_git_repo: Path) -> None:
        """Conformance keeps the declared forced files and drops any other."""
        root_module, _root_package = self._prepare_project(
            infra_git_repo,
            materialize_module=True,
            materialize_package=True,
        )
        manifest_path = infra_git_repo / c.PYPROJECT_FILENAME
        sdist = ("hatch", "build", "targets", "sdist")
        tm.ok(
            u.Cli.atomic_write_text_file(
                manifest_path,
                manifest_path.read_text(encoding="utf-8")
                + f"\n[tool.{'.'.join(sdist)}.force-include]\n"
                '"stale.txt" = "stale.txt"\n',
            ),
        )
        tm.that(self._conform_self(infra_git_repo), eq=0)
        forced = u.Tests.toml_mapping(
            u.Tests.toml_table_at(
                manifest_path.read_text(encoding="utf-8"), c.Infra.TOOL, *sdist
            )["force-include"]
        )
        tm.that(forced, has=f"{c.Infra.DEFAULT_SRC_DIR}/{root_module}.py")
        tm.that(forced, lacks="stale.txt")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_modernizer_preserves_declared_packaging_surfaces(
        self,
        infra_git_repo: Path,
    ) -> None:
        """Template and modernization agree on packages, namespaces and hooks."""
        self._prepare_project(
            infra_git_repo,
            materialize_module=True,
            materialize_package=True,
        )
        manifest = tm.ok(u.Infra.load_workspace_manifest(infra_git_repo))[0]
        project = tm.not_none(manifest.project)
        namespace = f"{project.package_name}_assets"
        hook = Path("build_tools") / f"{project.package_name}_build.py"
        tm.ok(u.Cli.ensure_dir(infra_git_repo / namespace))
        tm.ok(u.Cli.ensure_dir((infra_git_repo / hook).parent))
        tm.ok(
            u.Cli.atomic_write_text_file(
                infra_git_repo / hook, '"""Declared project build hook."""\n'
            )
        )
        tm.ok(
            u.Cli.yaml_dump(
                u.Infra.workspace_manifest_path(infra_git_repo),
                manifest.model_copy(
                    update={
                        "project": m.Infra.ProjectSpec.model_validate({
                            **project.model_dump(),
                            "hatch_build_hook_path": hook,
                            "repository_namespace_packages": (namespace,),
                        })
                    }
                ).model_dump(mode="json"),
            )
        )
        tm.that(self._conform_self(infra_git_repo), eq=0)
        generated = (infra_git_repo / c.PYPROJECT_FILENAME).read_text(
            encoding=c.DEFAULT_ENCODING
        )
        tm.that(
            FlextInfraPyprojectModernizer(
                repository_root=infra_git_repo,
                apply_changes=True,
                skip_check=True,
            ).run(),
            eq=0,
        )
        source = (infra_git_repo / c.PYPROJECT_FILENAME).read_text(
            encoding=c.DEFAULT_ENCODING,
        )
        for target in ("wheel", "sdist"):
            expected = u.Tests.toml_table_at(
                generated, "tool", "hatch", "build", "targets", target
            )
            observed = u.Tests.toml_table_at(
                source, "tool", "hatch", "build", "targets", target
            )
            tm.that(observed["force-include"], eq=expected["force-include"])
            tm.that(observed.get("extra-metadata"), eq=expected.get("extra-metadata"))
            tm.that(
                set(u.Tests.toml_strings(observed["only-include"])),
                eq=set(u.Tests.toml_strings(expected["only-include"])),
            )
        tm.that(
            u.Tests.toml_table_at(
                source, "tool", "hatch", "build", "targets", "wheel", "sources"
            ),
            eq=u.Tests.toml_table_at(
                generated, "tool", "hatch", "build", "targets", "wheel", "sources"
            ),
        )
        tm.that(
            u.Tests.toml_table_at(
                source, "tool", "hatch", "build", "targets", "sdist", "force-include"
            )[hook.as_posix()],
            eq=hook.as_posix(),
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "missing_kind", ["module", "package"]
    )
    def test_conform_rejects_missing_declared_python_root(
        self,
        infra_git_repo: Path,
        missing_kind: Literal["module", "package"],
    ) -> None:
        """A declaration never produces a phantom wheel or sdist path."""
        _ = self._prepare_project(
            infra_git_repo,
            materialize_module=missing_kind != "module",
            materialize_package=missing_kind != "package",
        )
        before = (infra_git_repo / c.PYPROJECT_FILENAME).read_bytes()

        with flext_infra.FlextInfraTestRunner.nodes.raises(
            FileNotFoundError, match=f"root {missing_kind}"
        ):
            self._conform_self(infra_git_repo)
        tm.that((infra_git_repo / c.PYPROJECT_FILENAME).read_bytes(), eq=before)
