"""Contract for a repository's own config layers over the packaged policy.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from importlib import import_module, invalidate_caches
from pathlib import Path
from zipfile import ZipFile

from flext_infra import FlextInfraConfig
from tests import c, e, m, p, tm, u


class TestsFlextInfraConfigLocalOverrides:
    """Prove repository and local layers merge over packaged defaults."""

    @staticmethod
    @c.Tests.MARK.parametrize("archived", [False, True])
    def test_packaged_policy_requires_filesystem_resources(
        tmp_path: Path,
        *,
        archived: bool,
    ) -> None:
        """Native directory resources resolve; native ZIP resources stay rejected."""
        package_name = "fixture_config_policy"
        source = (
            "from flext_infra import FlextInfraConfig\n\n"
            "class Config(FlextInfraConfig):\n"
            '    """Own the fixture package policy."""\n'
        )
        package = tmp_path / package_name
        import_root = tmp_path
        if archived:
            import_root = tmp_path / "policy.zip"
            with ZipFile(import_root, "w") as archive:
                archive.writestr(f"{package_name}/__init__.py", source)
        else:
            package.mkdir()
            (package / FlextInfraConfig.CONFIG_DIR_NAME).mkdir()
            (package / "__init__.py").write_text(source, encoding=c.DEFAULT_ENCODING)
        sys.path.insert(0, str(import_root))
        invalidate_caches()
        try:
            config_type = import_module(package_name).Config
            if archived:
                with u.Tests.raises(
                    TypeError,
                    match="packaged config source requires a filesystem package",
                ):
                    config_type.ssot_config_dir()
            else:
                tm.that(
                    config_type.ssot_config_dir(),
                    eq=package / FlextInfraConfig.CONFIG_DIR_NAME,
                )
        finally:
            sys.modules.pop(package_name, None)
            sys.path.remove(str(import_root))
            invalidate_caches()

    @staticmethod
    def test_cache_defaults_validate_and_serialize_for_concrete_contracts() -> None:
        """Concrete cache owners preserve validated defaults and native wire values."""
        make = FlextInfraConfig.fetch_global().Infra.codegen.make
        for spec in (make.ruff_cache,):
            cache_type = type(spec)
            cache = cache_type.model_validate(
                {"external_storage_directory": spec.external_storage_directory},
            )
            tm.that(
                cache.data_home_environment_variable,
                eq=c.Infra.CacheHomeEnvironment.DATA_HOME.value,
            )
            tm.that(
                cache.user_home_environment_variable,
                eq=c.Infra.CacheHomeEnvironment.USER_HOME.value,
            )
            tm.that(type(cache.data_home_environment_variable), eq=str)
            tm.that(type(cache.user_home_environment_variable), eq=str)
            tm.that(
                cache_type.model_validate_json(cache.model_dump_json()),
                eq=cache,
            )

    @staticmethod
    def test_absent_repository_layers_keep_the_packaged_policy(
        tmp_path: Path,
    ) -> None:
        """A repository without layers reads the current packaged policy.

        The expectation comes from the packaged SSOT, so a legitimate config
        change keeps both loads equal.
        """
        baseline = FlextInfraConfig.fetch_global()
        u.Tests.initialize_git_repo(tmp_path)
        inputs = tm.ok(u.Infra.load_codegen_inputs(tmp_path))
        tm.that(
            inputs.spec.loc_cap.max_lines,
            eq=baseline.Infra.codegen.loc_cap.max_lines,
        )

    @staticmethod
    def test_packaged_prerequisite_worker_policy_is_required_and_inherited(
        tmp_path: Path,
    ) -> None:
        """Repository codegen parsing retains the explicit packaged worker policy."""
        baseline = FlextInfraConfig.fetch_global().Infra.codegen.make
        u.Tests.initialize_git_repo(tmp_path)
        inherited = tm.ok(u.Infra.load_codegen_inputs(tmp_path)).spec.make
        tm.that(
            inherited.check_prerequisite_pyrefly_workers,
            eq=baseline.check_prerequisite_pyrefly_workers,
        )
        payload = baseline.model_dump(exclude_computed_fields=True)
        payload.pop("check_prerequisite_pyrefly_workers")
        with u.Tests.raises(
            e.PydanticValidationError,
            match="check_prerequisite_pyrefly_workers",
        ):
            m.Infra.MakeSpec.model_validate(payload)

    @staticmethod
    def test_empty_native_overlay_keeps_selected_global_policy(
        tmp_path: Path,
    ) -> None:
        """An empty native option layer retains policy supplied by its owner."""
        baseline = FlextInfraConfig.fetch_global().Infra.tooling
        _, _, local = FlextInfraConfig.config_layer_paths_for_repository(
            tmp_path,
            filename="tooling.yaml",
        )
        local.parent.mkdir(parents=True)
        local.write_text(
            "Infra:\n  tooling:\n    settings:\n      codespell: []\n",
            encoding="utf-8",
        )
        tooling = tm.ok(u.Infra.load_tooling_inputs(tmp_path)).document
        tm.that(
            u.Infra.native_tool_settings(tooling, "codespell"),
            eq=u.Infra.native_tool_settings(baseline, "codespell"),
        )

    @staticmethod
    def test_local_layer_dict_entries_add_beside_packaged_ones(
        tmp_path: Path,
    ) -> None:
        """A dict-typed registry gains the local entry and keeps packaged ones."""
        baseline = (
            FlextInfraConfig.fetch_global().Infra.codegen.layout.project_overrides
        )
        _, _, local = FlextInfraConfig.config_layer_paths_for_repository(
            tmp_path,
            filename=c.Infra.CODEGEN_CONFIG_FILENAME,
        )
        local.parent.mkdir()
        local.write_text(
            "Infra:\n"
            "  codegen:\n"
            "    layout:\n"
            "      project_overrides:\n"
            "        example-project:\n"
            "          ignore_globs:\n"
            "            - example\n",
            encoding="utf-8",
        )
        u.Tests.initialize_git_repo(tmp_path)
        inputs = tm.ok(u.Infra.load_codegen_inputs(tmp_path))
        overrides = inputs.spec.layout.project_overrides
        tm.that(set(overrides), eq={*baseline, "example-project"})

    @staticmethod
    def test_target_and_local_layers_use_explicit_repository_root(
        tmp_path: Path,
    ) -> None:
        """Explicit target layers merge independently of the ambient directory."""
        root = tmp_path / "consumer"
        directory = root / c.Infra.CODEGEN_CONFIG_DIR
        directory.mkdir(parents=True)
        (directory / "codegen.yaml").write_text(
            "Infra:\n  codegen:\n    make:\n      docs:\n"
            "        overview_preview_limits:\n          aliases: 23\n",
            encoding="utf-8",
        )
        (directory / "codegen.local.yaml").write_text(
            "Infra:\n  codegen:\n    make:\n      docs:\n"
            "        overview_preview_limits:\n          aliases: 31\n",
            encoding="utf-8",
        )
        u.Tests.initialize_git_repo(root)
        inputs = tm.ok(u.Infra.load_codegen_inputs(root))
        tm.that(inputs.spec.make.docs.overview_preview_limits.aliases, eq=31)
        tm.that(
            tuple(state.path for state in inputs.sources)[-2:],
            eq=(directory / "codegen.yaml", directory / "codegen.local.yaml"),
        )

    @staticmethod
    def test_captured_tool_layers_preserve_additions_and_projected_replacement(
        tmp_path: Path,
    ) -> None:
        """Captured layers share the strict source's additive list contract."""
        baseline = FlextInfraConfig.fetch_global().Infra.codegen.toolchain.tools
        seed = next(iter(baseline))
        project_tool, local_tool, replacement_tool = (
            m.Infra.MiseToolEntry.model_validate(
                seed.model_dump(round_trip=True)
                | {"name": f"{seed.name}-{suffix}", "selector": None},
            )
            for suffix in ("project", "local", "replacement")
        )
        _, project_path, local_path = (
            FlextInfraConfig.config_layer_paths_for_repository(
                tmp_path,
                filename=c.Infra.CODEGEN_CONFIG_FILENAME,
            )
        )
        project_path.parent.mkdir()
        for path, tool in (
            (project_path, project_tool),
            (local_path, local_tool),
        ):
            tm.ok(
                u.Cli.yaml_dump(
                    path,
                    {
                        "Infra": {
                            "codegen": {
                                "toolchain": {
                                    "tools": [
                                        tool.model_dump(mode="json", round_trip=True),
                                    ],
                                },
                            },
                        },
                    },
                ),
            )
        u.Tests.initialize_git_repo(tmp_path)
        captured = tm.ok(u.Infra.load_codegen_inputs(tmp_path))
        tm.that(
            captured.spec.toolchain.tools,
            eq=(*baseline, project_tool, local_tool),
        )
        projected = tm.ok(
            u.Infra.project_codegen_inputs(
                tmp_path,
                captured,
                projections=(
                    m.Infra.CodegenLayerProjection(
                        path=project_path,
                        values={
                            "Infra": {
                                "codegen": {
                                    "toolchain": {
                                        "tools": [
                                            replacement_tool.model_dump(
                                                mode="json",
                                                round_trip=True,
                                            ),
                                        ],
                                    },
                                },
                            },
                        },
                    ),
                ),
            ),
        )
        tm.that(
            projected.spec.toolchain.tools,
            eq=(*baseline, replacement_tool, local_tool),
        )

    @staticmethod
    def test_provider_registry_declaration_fails_validation(
        tmp_path: Path,
    ) -> None:
        """The exterminated provider registry cannot come back through a layer."""
        _, _, local = FlextInfraConfig.config_layer_paths_for_repository(
            tmp_path,
            filename=c.Infra.CODEGEN_CONFIG_FILENAME,
        )
        local.parent.mkdir()
        local.write_text(
            "Infra:\n"
            "  codegen:\n"
            "    providers:\n"
            "      - name: example-org\n"
            "        organization: example-org\n"
            "        base_url: https://github.com/example-org\n"
            "        branch: main\n",
            encoding="utf-8",
        )
        inputs = u.Infra.load_codegen_inputs(tmp_path)
        tm.fail(inputs)
        tm.that(inputs.error, has="providers")

    @staticmethod
    def test_packaged_config_rejects_zip_resources(
        tmp_path: Path,
        fixture_tree: p.Tests.FixtureTree,
    ) -> None:
        """A ZIP resource never becomes a filesystem config directory."""
        fixture = fixture_tree("config-zip-resources")
        archive_path = tmp_path / "config-fixture.zip"
        with ZipFile(archive_path, "w") as archive:
            archive.write(
                fixture / "package_init.py",
                "zip_config_fixture/__init__.py",
            )
            archive.writestr(
                "zip_config_fixture/config/example.yaml", "fixture: true\n"
            )
        u.Tests.run_lazy_init_probe(
            (fixture / "reject_zip_resources.py").read_text(
                encoding=c.DEFAULT_ENCODING,
            ),
            python_paths=(str(archive_path),),
            cwd=tmp_path,
        )
