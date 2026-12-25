"""Owner-merge dispatch for governed .vscode/settings.json artifacts.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from traceback import walk_tb

from tests import (
    FlextInfraCodegenConform,
    FlextInfraConfig,
    FlextInfraTestRunner,
    c,
    config,
    infra,
    m,
    t,
    tm,
    u,
)


class TestsFlextInfraVscodeOwnerMerge:
    """Prove the vscode owner merge renders canonical settings in conform."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_shared_editor_defaults_need_no_repository_override(tmp_path: Path) -> None:
        """An absent or redundant project layer renders the same portable defaults."""
        root = tmp_path / "standalone"
        directory = root / c.CONFIG_DIR_NAME
        directory.mkdir(parents=True)
        # Environment binding resolves the checkout's runtime through Git.
        u.Tests.initialize_git_repo(root)
        baseline = tm.ok(FlextInfraCodegenConform.Generate.load_vscode_spec(root))
        inherited = tm.ok(
            FlextInfraCodegenConform.Generate.render_vscode_settings(
                root,
                spec=baseline,
            ),
        )
        tm.that(
            FlextInfraCodegenConform.Generate.vscode_settings(baseline),
            eq=FlextInfraCodegenConform.Generate.vscode_settings(
                config.Infra.codegen.vscode
            ),
        )
        tm.ok(
            u.Cli.yaml_dump(
                directory / c.Infra.CODEGEN_CONFIG_FILENAME,
                {
                    "Infra": {
                        "codegen": {
                            "vscode": {
                                "settings": baseline.model_dump(mode="json")[
                                    "settings"
                                ],
                            },
                        },
                    },
                },
            ),
        )
        explicit = tm.ok(FlextInfraCodegenConform.Generate.load_vscode_spec(root))
        tm.that(
            FlextInfraCodegenConform.Generate.vscode_settings(explicit),
            eq=FlextInfraCodegenConform.Generate.vscode_settings(baseline),
        )
        tm.that(
            tm.ok(
                FlextInfraCodegenConform.Generate.render_vscode_settings(
                    root,
                    spec=explicit,
                ),
            ),
            eq=inherited,
        )
        document = tm.ok(
            FlextInfraCodegenConform.Generate.parse_vscode_settings(inherited)
        )
        delta = tm.ok(
            FlextInfraCodegenConform.Generate.vscode_declaration_delta(
                root,
                document,
                spec=baseline,
            ),
        )
        tm.that(delta.values, eq={})

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_full_config_loader_binds_policy_and_captured_projection(
        tmp_path: Path,
    ) -> None:
        """Gate policy and editor settings share an explicit root and source receipt."""
        root = tmp_path / "consumer"
        directory = root / c.CONFIG_DIR_NAME
        directory.mkdir(parents=True)
        path = directory / c.Infra.CODEGEN_CONFIG_FILENAME
        baseline = c.Infra.GateAcceptancePolicy(
            config.Infra.codegen.make.gate_acceptance_policy,
        )
        chosen = next(
            policy for policy in c.Infra.GateAcceptancePolicy if policy != baseline
        )
        tm.ok(
            u.Cli.yaml_dump(
                path,
                {
                    "Infra": {
                        "codegen": {"make": {"gate_acceptance_policy": chosen.value}}
                    }
                },
            ),
        )
        u.Tests.initialize_git_repo(root)
        captured = tm.ok(u.Infra.load_codegen_inputs(root))
        tm.that(captured.spec.make.gate_acceptance_policy, eq=chosen)
        tm.that(
            tm.ok(FlextInfraCodegenConform.Generate.load_vscode_spec(root)),
            eq=captured.spec.vscode,
        )
        tm.ok(
            u.Cli.yaml_dump(
                path,
                {
                    "Infra": {
                        "codegen": {"make": {"gate_acceptance_policy": baseline.value}}
                    }
                },
            ),
        )
        projected = tm.ok(u.Infra.project_codegen_inputs(root, captured))
        tm.that(projected.spec.make.gate_acceptance_policy, eq=chosen)
        fresh = tm.ok(u.Infra.load_codegen_inputs(root))
        tm.that(fresh.spec.make.gate_acceptance_policy, eq=baseline)
        tm.that(projected.sources, eq=captured.sources)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_repository_policy_does_not_admit_unrelated_editor_policy(
        tmp_path: Path,
    ) -> None:
        """Topology validates its policy while editor rejection retains its cause."""
        directory = tmp_path / c.CONFIG_DIR_NAME
        directory.mkdir()
        u.Tests.initialize_git_repo(tmp_path)
        path = directory / c.Infra.CODEGEN_CONFIG_FILENAME
        tm.ok(
            u.Cli.yaml_dump(
                path,
                {
                    "Infra": {
                        "codegen": {
                            "repository": {"read_only": True},
                            "vscode": {"unrecognized_setting": True},
                        }
                    },
                },
            )
        )
        declaration = tm.ok(u.Infra.load_repository_declaration_inputs(tmp_path))
        tm.ok(declaration.spec.read_only)
        tm.ok(path in {state.path for state in declaration.sources})
        complete = u.Infra.load_codegen_inputs(tmp_path)
        tm.ok(complete.failure)
        tm.ok(complete.exception is not None)
        tm.ok(
            u.Cli.yaml_dump(
                path,
                {
                    "Infra": {"codegen": {"repository": {"unknown_policy": True}}},
                },
            )
        )
        invalid = u.Infra.load_repository_declaration_inputs(tmp_path)
        tm.ok(invalid.failure)
        tm.ok(invalid.exception is not None)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_invalid_policy_precedes_native_project_classification(
        tmp_path: Path,
    ) -> None:
        """Invalid captured policy retains its cause before native source parsing."""
        u.Tests.write_native_resolution_project(tmp_path, "policy-project")
        u.Tests.initialize_git_repo(tmp_path)
        path = tmp_path / c.CONFIG_DIR_NAME / c.Infra.CODEGEN_CONFIG_FILENAME
        path.parent.mkdir()
        tm.ok(
            u.Cli.yaml_dump(
                path,
                {
                    "Infra": {
                        "codegen": {
                            "vscode": {"settings": [["", {"invalid": "empty key"}]]},
                        },
                    },
                },
            ),
        )
        manifest = tmp_path / c.PYPROJECT_FILENAME
        malformed = "[project]\nname =\n"
        manifest.write_text(malformed, encoding=c.DEFAULT_ENCODING)

        loaded = u.Infra.load_codegen_inputs(tmp_path)

        tm.fail(loaded, has="vscode.settings")
        error = tm.not_none(loaded.exception)
        tm.ok(isinstance(error, ValueError))
        tm.that(str(error), has=str(tmp_path))
        tm.ok(isinstance(error.__cause__, c.ValidationError))
        path.unlink()
        parsed = u.Cli.toml_read_document(manifest, source=malformed)
        tm.fail(parsed)
        expected = tm.not_none(parsed.exception)
        tm.that(type(expected).__name__, eq="UnexpectedCharError")
        recovered = u.Infra.recover_live_pyproject_text(malformed)
        tm.fail(recovered)
        original = tm.not_none(recovered.exception)
        producer = tm.not_none(original.__traceback__)
        native = u.Infra.load_codegen_inputs(tmp_path)
        tm.fail(native)
        cause = tm.not_none(native.exception)
        tm.ok(cause is original)
        tm.ok(type(cause) is type(expected))
        tm.that(str(cause), eq=str(expected))
        tm.ok(
            any(
                frame is producer.tb_frame and line == producer.tb_lineno
                for frame, line in walk_tb(cause.__traceback__)
            ),
        )
        details = m.ConfigMap.model_validate_json(cause.__notes__[-1])
        tm.that(
            details["error"],
            eq=f"failed to read pyproject payload at {manifest}: {recovered.error}",
        )
        tm.that(details.get("error_code"), eq=recovered.error_code)
        tm.that(details.get("error_data"), eq=recovered.error_data)
        tm.that(native.error, has=str(cause))
        tm.that(manifest.read_text(encoding=c.DEFAULT_ENCODING), eq=malformed)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_captured_yaml_values_are_isolated_and_new_bytes_revalidated() -> None:
        """Memoized parsing never shares mutable values or accepts malformed edits."""
        original = b"Infra:\n  values:\n    nested: [first]\n"
        first = tm.ok(u.Infra.read_codegen_config_document(original))
        nested = u.Cli.JSON_MAPPING_ADAPTER.validate_python(first["Infra"])
        values = u.Cli.JSON_MAPPING_ADAPTER.validate_python(nested["values"])
        mutable = tm.not_none(
            first if isinstance(first, dict) else None,
            msg="the parsed document is the caller's own mutable mapping",
        )
        mutable["Infra"] = {"values": {"nested": ["changed"]}}
        again = tm.ok(u.Infra.read_codegen_config_document(original))
        tm.that(again, eq={"Infra": {"values": {"nested": ["first"]}}})
        tm.that(values["nested"], eq=["first"])
        malformed = b"Infra: [\n"
        with FlextInfraTestRunner.nodes.raises(u.Yaml.YAMLError):
            u.Infra.read_codegen_config_document(malformed)
        corrected = tm.ok(
            u.Infra.read_codegen_config_document(
                b"Infra:\n  values:\n    nested: [second]\n",
            )
        )
        tm.that(corrected, eq={"Infra": {"values": {"nested": ["second"]}}})

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_composed_document_values_belong_to_their_caller(tmp_path: Path) -> None:
        """A caller that edits nested values changes no later document."""
        u.Tests.initialize_git_repo(tmp_path)
        layer = tmp_path / c.CONFIG_DIR_NAME / "infra.yaml"
        layer.parent.mkdir()
        layer.write_text(
            "Infra:\n  release:\n    maintenance_line: [7, 4]\n",
            encoding=c.DEFAULT_ENCODING,
        )

        def load() -> t.JsonMapping:
            return tm.ok(
                u.Infra.load_config_document_inputs(tmp_path, filename=layer.name)
            ).values

        edited = load()
        expected = deepcopy(edited)
        section = edited["Infra"]
        release = section["release"] if isinstance(section, dict) else None
        line = release["maintenance_line"] if isinstance(release, dict) else None
        tm.not_none(line if isinstance(line, list) else None).clear()
        tm.not_none(section if isinstance(section, dict) else None).clear()
        tm.that(edited, ne=expected)
        tm.that(load(), eq=expected)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "replacement", [["child", "parent"], []]
    )
    def test_portable_declaration_replaces_lists_in_exact_order(
        tmp_path: Path,
        replacement: t.JsonValue,
    ) -> None:
        """A setting pair replaces an array completely, including its empty value."""
        # Environment binding resolves the checkout's runtime through Git.
        u.Tests.initialize_git_repo(tmp_path)
        key = "extension.scopes"
        spec = m.Infra.CodegenVscodeSpec.model_validate({
            **config.Infra.codegen.vscode.model_dump(),
            "settings": (
                *config.Infra.codegen.vscode.settings,
                (key, ["parent", "retired"]),
            ),
        })
        planned = tm.ok(
            FlextInfraCodegenConform.Generate.vscode_declaration_delta(
                tmp_path,
                {key: replacement},
                spec=spec,
            )
        )
        tm.that(planned.values, eq={"settings": [[key, replacement]]})
        composed = tm.ok(
            FlextInfraCodegenConform.Generate.compose_vscode_delta(spec, planned)
        )
        rendered = tm.ok(
            FlextInfraCodegenConform.Generate.render_vscode_settings(
                tmp_path, spec=composed
            )
        )
        tm.that(
            tm.ok(FlextInfraCodegenConform.Generate.parse_vscode_settings(rendered))[
                key
            ],
            eq=replacement,
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_scoped_config_uses_project_then_local_layers(tmp_path: Path) -> None:
        """Two injected repositories retain independent committed and local choices."""
        key = "python.analysis.userFileIndexingLimit"
        baseline = u.type_adapter(int).validate_python(
            FlextInfraCodegenConform.Generate.vscode_settings(
                config.Infra.codegen.vscode
            )[key],
        )
        project_choice = baseline + 7
        local_choice = baseline + 13
        other_choice = baseline + 23
        first = tmp_path / "first"
        second = tmp_path / "second"
        for root, chosen in ((first, project_choice), (second, other_choice)):
            directory = root / c.CONFIG_DIR_NAME
            directory.mkdir(parents=True)
            u.Tests.initialize_git_repo(root)
            tm.ok(
                u.Cli.yaml_dump(
                    directory / c.Infra.CODEGEN_CONFIG_FILENAME,
                    {"Infra": {"codegen": {"vscode": {"settings": [[key, chosen]]}}}},
                ),
            )
        local = (
            first
            / c.CONFIG_DIR_NAME
            / Path(c.Infra.CODEGEN_CONFIG_FILENAME).with_name(
                f"{Path(c.Infra.CODEGEN_CONFIG_FILENAME).stem}.local.yaml",
            )
        )
        tm.ok(
            u.Cli.yaml_dump(
                local,
                {"Infra": {"codegen": {"vscode": {"settings": [[key, local_choice]]}}}},
            ),
        )
        chosen = tm.ok(FlextInfraCodegenConform.Generate.load_vscode_spec(first))
        other = tm.ok(FlextInfraCodegenConform.Generate.load_vscode_spec(second))
        tm.that(
            FlextInfraCodegenConform.Generate.vscode_settings(chosen)[key],
            eq=local_choice,
        )
        tm.that(
            FlextInfraCodegenConform.Generate.vscode_settings(other)[key],
            eq=other_choice,
        )
        tm.that(
            FlextInfraConfig.config_sources_for_repository(
                first,
                filename=c.Infra.CODEGEN_CONFIG_FILENAME,
            )[-2:],
            eq=(first / c.CONFIG_DIR_NAME / c.Infra.CODEGEN_CONFIG_FILENAME, local),
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_generic_setting_layers_replace_values_without_merging_arrays(
        tmp_path: Path,
    ) -> None:
        """Project and local pairs retain complete, last-pair-owned JSON values."""
        root = tmp_path / "project"
        directory = root / c.CONFIG_DIR_NAME
        directory.mkdir(parents=True)
        # Environment binding resolves the checkout's runtime through Git.
        u.Tests.initialize_git_repo(root)
        key = "extension.scopes"
        project = directory / c.Infra.CODEGEN_CONFIG_FILENAME
        local = project.with_name(f"{project.stem}.local.yaml")
        tm.ok(
            u.Cli.yaml_dump(
                project,
                {
                    "Infra": {
                        "codegen": {
                            "vscode": {
                                "settings": [
                                    [key, ["project", "removed"]],
                                    ["operator.payload", {"removed": [1, 2]}],
                                ]
                            }
                        }
                    }
                },
            )
        )
        values: t.JsonMapping = {
            key: [],
            "operator.payload": {
                "enabled": True,
                "ratio": 0.5,
                "unset": None,
                "items": [{"name": "second"}, {"name": "first"}],
            },
        }
        tm.ok(
            u.Cli.yaml_dump(
                local,
                {
                    "Infra": {
                        "codegen": {
                            "vscode": {
                                "settings": [
                                    [name, value] for name, value in values.items()
                                ]
                            }
                        }
                    }
                },
            )
        )
        elected = tm.ok(FlextInfraCodegenConform.Generate.load_vscode_spec(root))
        rendered = tm.ok(
            FlextInfraCodegenConform.Generate.render_vscode_settings(root, spec=elected)
        )
        document = tm.ok(
            FlextInfraCodegenConform.Generate.parse_vscode_settings(rendered)
        )
        for name, value in values.items():
            tm.that(
                FlextInfraCodegenConform.Generate.vscode_settings(elected)[name],
                eq=value,
            )
            tm.that(document[name], eq=value)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_generic_declaration_delta_round_trips_null_and_nested_values(
        tmp_path: Path,
    ) -> None:
        """Portable deltas preserve unfamiliar JSON values, including explicit null."""
        # Environment binding resolves the checkout's runtime through Git.
        u.Tests.initialize_git_repo(tmp_path)
        values: t.JsonMapping = {
            "operator.empty": None,
            "operator.payload": {
                "enabled": False,
                "weight": 1.25,
                "rules": [{"name": "last"}, {"name": "first"}],
            },
        }
        specification = config.Infra.codegen.vscode
        delta = tm.ok(
            FlextInfraCodegenConform.Generate.vscode_declaration_delta(
                tmp_path, values, spec=specification
            )
        )
        composed = tm.ok(
            FlextInfraCodegenConform.Generate.compose_vscode_delta(specification, delta)
        )
        rendered = tm.ok(
            FlextInfraCodegenConform.Generate.render_vscode_settings(
                tmp_path, spec=composed
            )
        )
        document = tm.ok(
            FlextInfraCodegenConform.Generate.parse_vscode_settings(rendered)
        )
        for key, value in values.items():
            tm.that(document[key], eq=value)


class TestsFlextInfraVscodeOwnerMergePublication:
    """Prove the vscode owner merge publishes through generation and Git."""

    @staticmethod
    def _bound_declaration(root: Path, value: t.JsonValue) -> t.JsonValue:
        """Bind the declared runtime token to the repository's own environment.

        The committed projection serves the repository cloned alone, so the
        binding is its own ``.venv`` even when the checkout is attached to a
        workspace with a shared runtime (operator decision 2026-12-21).

        Returns:
            The declared value as the checkout's editor projection carries it.

        """
        environment = u.Infra.runtime_environment_dir(
            root,
            runtime_root=root,
        ).relative_to(root.resolve(), walk_up=True)
        token = tm.not_none(config.Infra.codegen.vscode.runtime_environment_token)
        text = tm.ok(u.Cli.json_dumps(value)).replace(
            token, f"${{workspaceFolder}}/{environment.as_posix()}"
        )
        return u.Cli.JSON_VALUE_ADAPTER.validate_json(text)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_generation_plans_missing_versioned_editor_settings(
        tmp_path: Path,
    ) -> None:
        """The public generation plan includes an absent versioned editor file."""
        root = tmp_path / "project"
        u.Tests.standalone_workspace(root)
        u.Tests.copy_tracked_mise_seeds(root)
        request = m.Infra.CodegenConformRequest(
            root=root,
            what=c.Infra.CodegenConformSurface.EDITOR,
            scope=c.Infra.CodegenConformScope.SELF,
        )
        plan = tm.ok(u.Tests.conform_plan_result(root, request))
        governed = next(
            item
            for item in config.Infra.codegen.managed_file_specs
            if item.owner == c.Infra.CODEGEN_OWNER_VSCODE
        )
        settings_path = root / governed.path
        file = next(item for item in plan.files if item.path == settings_path)
        tm.that(file.tracking, eq=governed.tracking)
        tm.fail(settings_path.exists())
        tm.that(
            u.Tests.codegen_file_text(file),
            eq=tm.ok(FlextInfraCodegenConform.Generate.render_vscode_settings(root)),
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.usefixtures("isolated_gate_admission")
    def test_editor_generation_creates_missing_directory_and_converges(
        tmp_path: Path,
    ) -> None:
        """The public editor surface creates its files without a project venv."""
        root = tmp_path / "project"
        u.Tests.standalone_workspace(root)
        u.Tests.copy_tracked_mise_seeds(root)
        request = m.Infra.CodegenGenerateRequest(
            root=root,
            what=c.Infra.CodegenConformSurface.EDITOR,
            scope=c.Infra.CodegenConformScope.SELF,
        )
        first = tm.ok(infra.codegen_generate(request))
        governed = next(
            item
            for item in config.Infra.codegen.managed_file_specs
            if item.owner == c.Infra.CODEGEN_OWNER_VSCODE
        )
        tm.ok(root / governed.path in first.written_files)
        rendered = (root / governed.path).read_text(encoding=c.DEFAULT_ENCODING)
        tm.that(
            rendered,
            eq=tm.ok(FlextInfraCodegenConform.Generate.render_vscode_settings(root)),
        )
        second = tm.ok(infra.codegen_generate(request))
        tm.that(second.written_files, empty=True)
        tm.fail((root / c.Infra.VENV_DIR).exists())

    @staticmethod
    # Why (suite budget): the call renders workspace editor settings through
    # the real codegen over a Git fixture; a loaded host measured 1.53 s
    # against the 2 s ordinary budget.
    @FlextInfraTestRunner.nodes.mark.slow
    def test_invalid_member_config_keeps_versioned_workspace_settings(
        attached_workspace_member: tuple[Path, Path],
    ) -> None:
        """An invalid member never changes the workspace's committed editor file."""
        root, member = attached_workspace_member
        settings_path = root / c.Infra.VSCODE_DIRNAME / c.Infra.VSCODE_SETTINGS_FILENAME
        settings_path.parent.mkdir(parents=True, exist_ok=True)
        rendered = tm.ok(FlextInfraCodegenConform.Generate.render_vscode_settings(root))
        settings_path.write_text(rendered, encoding=c.DEFAULT_ENCODING)
        directory = member / c.CONFIG_DIR_NAME
        directory.mkdir(exist_ok=True)
        local = directory / Path(c.Infra.CODEGEN_CONFIG_FILENAME).with_name(
            f"{Path(c.Infra.CODEGEN_CONFIG_FILENAME).stem}.local.yaml",
        )
        tm.ok(
            u.Cli.yaml_dump(
                local,
                {
                    "Infra": {
                        "codegen": {
                            "vscode": {
                                "settings": [["", {"invalid": "empty key"}]],
                            },
                        },
                    },
                },
            ),
        )
        # Conformance exceptions propagate unchanged from the public handler.
        with FlextInfraTestRunner.nodes.raises(ValueError, match="settings"):
            infra.codegen_conform(
                m.Infra.CodegenConformRequest(
                    root=root,
                    what=c.Infra.CodegenConformSurface.MAKEFILE,
                    scope=c.Infra.CodegenConformScope.ALL,
                    mode=c.Infra.CodegenConformMode.APPLY,
                ),
            )
        tm.that(settings_path.read_text(encoding=c.DEFAULT_ENCODING), eq=rendered)
        tm.ok(local.is_file())

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_editor_artifact_is_versioned() -> None:
        """The editor projection belongs in Git and is generated by make check."""
        governed = next(
            item
            for item in config.Infra.codegen.managed_file_specs
            if item.owner == c.Infra.CODEGEN_OWNER_VSCODE
        )
        tm.that(governed.tracking, eq="versioned")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_git_sees_generated_editor_settings(tmp_path: Path) -> None:
        """The generated ignore rules leave the editor projection available to Git."""
        root = tmp_path / "project"
        root.mkdir()
        tm.ok(u.Infra.git_init(m.Infra.GitRepoRequest(repo_root=root)))
        governed = next(
            item
            for item in config.Infra.codegen.managed_file_specs
            if item.owner == c.Infra.CODEGEN_OWNER_VSCODE
        )
        settings_path = root / governed.path
        settings_path.parent.mkdir(parents=True)
        settings_path.write_text(
            tm.ok(FlextInfraCodegenConform.Generate.render_vscode_settings(root)),
            encoding=c.DEFAULT_ENCODING,
        )
        (root / c.Infra.GITIGNORE).write_text(
            tm.ok(
                u.Infra.render_project_gitignore(
                    config.Infra.codegen,
                    profile=c.Infra.MakeProfile.STANDALONE,
                    project_name=root.name,
                ),
            ),
            encoding=c.DEFAULT_ENCODING,
        )
        visible = tm.ok(
            u.Cli.run(
                (
                    c.Infra.GIT,
                    "ls-files",
                    "--others",
                    "--exclude-standard",
                    "--",
                    governed.path.as_posix(),
                ),
                m.Cli.RunRequest(cwd=root),
            ),
        )
        tm.that(visible.stdout.strip(), eq=governed.path.as_posix())

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_runtime_ignore_projection_follows_declared_paths(tmp_path: Path) -> None:
        """Git consumes a local-artifact rule derived from an arbitrary declaration."""
        root = tmp_path / "project"
        root.mkdir()
        tm.ok(u.Infra.git_init(m.Infra.GitRepoRequest(repo_root=root)))
        path = Path("generated") / "runtime.json"
        # Managed views derive from the template catalog's ownership; the
        # arbitrary runtime-local declaration is one more owned entry.
        declared = config.Infra.codegen.model_dump(exclude_computed_fields=True)
        entries = declared["templates"]["entries"]
        seed = next(entry for entry in entries.values() if entry.get("ownership"))
        entries[path.as_posix()] = {
            **{key: value for key, value in seed.items() if key != "destination"},
            "ownership": {**seed["ownership"], "tracking": "runtime-local"},
        }
        codegen = m.Infra.CodegenConfigSpec.model_validate(declared)
        rendered = tm.ok(
            u.Infra.render_project_gitignore(
                codegen,
                profile=c.Infra.MakeProfile.STANDALONE,
                project_name=root.name,
            ),
        )
        (root / c.Infra.GITIGNORE).write_text(rendered, encoding=c.DEFAULT_ENCODING)
        ignored = tm.ok(
            u.Cli.run(
                (c.Infra.GIT, "check-ignore", "--no-index", path.as_posix()),
                m.Cli.RunRequest(cwd=root),
            ),
        )
        tm.that(ignored.stdout.strip(), eq=path.as_posix())

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_explicit_settings_preserve_local_custom_content(tmp_path: Path) -> None:
        """A typed resolved project spec keeps local keys outside its ownership."""
        root = tmp_path / "project"
        path = root / c.Infra.VSCODE_DIRNAME / c.Infra.VSCODE_SETTINGS_FILENAME
        path.parent.mkdir(parents=True)
        # Environment binding resolves the checkout's runtime through Git.
        u.Tests.initialize_git_repo(root)
        original = '{"workbench.colorTheme": "operator-theme"}\n'
        path.write_text(original, encoding=c.DEFAULT_ENCODING)
        spec = config.Infra.codegen.vscode.model_copy(
            update={
                "settings": (
                    *config.Infra.codegen.vscode.settings,
                    ("editor.fontLigatures", True),
                ),
            },
        )
        rendered = tm.ok(
            FlextInfraCodegenConform.Generate.render_vscode_settings(
                root,
                spec=spec,
            ),
        )
        settings = tm.ok(
            FlextInfraCodegenConform.Generate.parse_vscode_settings(rendered)
        )
        tm.that(settings["editor.fontLigatures"], eq=True)
        tm.that(settings["workbench.colorTheme"], eq="operator-theme")
        tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=original)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_merge_marks_drift_and_renders_canonical_content(
        tmp_path: Path,
    ) -> None:
        """Plan a changed merge artifact with canonical and custom keys."""
        root = tmp_path / "project"
        settings_path = root / ".vscode" / "settings.json"
        settings_path.parent.mkdir(parents=True)
        tm.ok(u.Infra.git_init(m.Infra.GitRepoRequest(repo_root=root)))
        _ = settings_path.write_text(
            '{"python.languageServer": "None"}\n',
            encoding="utf-8",
        )

        result = FlextInfraCodegenConform.Generate.render_vscode_settings(root)

        tm.ok(result)
        doc = tm.ok(
            FlextInfraCodegenConform.Generate.parse_vscode_settings(result.value)
        )
        for key, expected_value in FlextInfraCodegenConform.Generate.vscode_settings(
            config.Infra.codegen.vscode
        ).items():
            if key in config.Infra.codegen.vscode.stripped_keys:
                continue
            if key == "python.defaultInterpreterPath":
                interpreter = u.type_adapter(str).validate_python(doc[key])
                projected = root / interpreter.removeprefix("${workspaceFolder}/")
                tm.that(projected.resolve(), eq=u.Infra.runtime_python(root))
            elif key == "pyrefly.lspPath":
                executable = u.type_adapter(str).validate_python(doc[key])
                projected = root / executable
                expected_interpreter = u.Infra.runtime_python(root)
                tm.that(
                    projected.resolve(),
                    eq=expected_interpreter.with_name(
                        f"{c.Infra.PYREFLY}{expected_interpreter.suffix}"
                    ),
                )
            else:
                tm.that(
                    doc[key],
                    eq=TestsFlextInfraVscodeOwnerMergePublication._bound_declaration(
                        root, expected_value
                    ),
                )
        for stripped in config.Infra.codegen.vscode.stripped_keys:
            tm.fail(stripped in doc)
        search_paths_key = c.Infra.VSCODE_PYTHON_ENVS_SEARCH_PATHS_KEY
        tm.that(
            doc[search_paths_key],
            eq=FlextInfraCodegenConform.Generate.vscode_settings(
                config.Infra.codegen.vscode
            )[search_paths_key],
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_merge_reaches_fixed_point_after_apply(tmp_path: Path) -> None:
        """Replan a written merge artifact with zero residual drift."""
        root = tmp_path / "project"
        settings_path = root / ".vscode" / "settings.json"
        settings_path.parent.mkdir(parents=True)
        tm.ok(u.Infra.git_init(m.Infra.GitRepoRequest(repo_root=root)))
        _ = settings_path.write_text("{}\n", encoding="utf-8")
        first = FlextInfraCodegenConform.Generate.render_vscode_settings(root)
        tm.ok(first)
        _ = settings_path.write_text(first.value, encoding="utf-8")

        second = FlextInfraCodegenConform.Generate.render_vscode_settings(root)

        tm.ok(second)
        tm.that(second.value, eq=first.value)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_merge_removes_keys_absent_from_artifact_authority(
        tmp_path: Path,
    ) -> None:
        """Artifact exclude maps are exact projections, not append-only unions."""
        root = tmp_path / "project"
        settings_path = root / ".vscode" / "settings.json"
        settings_path.parent.mkdir(parents=True)
        tm.ok(u.Infra.git_init(m.Infra.GitRepoRequest(repo_root=root)))
        stale_key = "**/.retired-runtime"
        _ = settings_path.write_text(
            tm.ok(u.Cli.json_dumps({"files.exclude": {stale_key: True}})),
            encoding="utf-8",
        )

        result = FlextInfraCodegenConform.Generate.render_vscode_settings(root)

        tm.ok(result)
        doc = tm.ok(
            FlextInfraCodegenConform.Generate.parse_vscode_settings(result.value)
        )
        tm.that(
            doc["files.exclude"],
            eq=dict(config.Infra.codegen.vscode_files_exclude_map),
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_merge_strips_retired_analysis_keys(tmp_path: Path) -> None:
        """Keys owned by the analyzer configuration are stripped, not preserved."""
        root = tmp_path / "project"
        settings_path = root / ".vscode" / "settings.json"
        settings_path.parent.mkdir(parents=True)
        tm.ok(u.Infra.git_init(m.Infra.GitRepoRequest(repo_root=root)))
        _ = settings_path.write_text(
            tm.ok(
                u.Cli.json_dumps({
                    "python.analysis.typeCheckingMode": "standard",
                    "python.analysis.diagnosticSeverityOverrides": {
                        "reportMissingTypeStubs": "error",
                    },
                    "ruff.nativeServer": True,
                }),
            ),
            encoding="utf-8",
        )

        result = FlextInfraCodegenConform.Generate.render_vscode_settings(root)

        tm.ok(result)
        doc = tm.ok(
            FlextInfraCodegenConform.Generate.parse_vscode_settings(result.value)
        )
        tm.fail("python.analysis.typeCheckingMode" in doc)
        tm.fail("python.analysis.diagnosticSeverityOverrides" in doc)
        tm.fail("ruff.nativeServer" in doc)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_attached_member_keeps_portable_opened_folder_settings(
        tmp_path: Path,
    ) -> None:
        """Attached and independent projects emit the same portable editor bytes."""
        parent = tmp_path / "parent"
        member = u.Tests.WorktreeFixture.copied_member(
            parent,
            "fixture-parent",
            workspace="fixture-workspace",
            database="fixture-database",
            issue_prefix="fixture-prefix",
        )
        u.Tests.WorktreeFixture.attach_submodule(
            parent,
            member,
            distribution="fixture-member",
            relative_path=member.relative_to(parent).as_posix(),
        )
        path = member / c.Infra.VSCODE_DIRNAME / c.Infra.VSCODE_SETTINGS_FILENAME
        path.parent.mkdir(parents=True, exist_ok=True)
        tm.ok(
            u.Cli.atomic_write_text_file(
                path,
                tm.ok(
                    u.Cli.json_dumps({
                        "terminal.integrated.env.linux": {
                            "PATH": "${workspaceFolder}/.venv/bin:${env:PATH}",
                            "VIRTUAL_ENV": "${workspaceFolder}/.venv",
                        },
                        "ruff.interpreter": ["${workspaceFolder}/.venv/bin/python"],
                        "ruff.path": ["${workspaceFolder}/.venv/bin/ruff"],
                        "operator.note": (
                            "${workspaceFolder}/.venv-is-not-the-environment"
                        ),
                    }),
                ),
            ),
        )
        original = path.read_text(encoding=c.DEFAULT_ENCODING)
        rendered = tm.ok(
            FlextInfraCodegenConform.Generate.render_vscode_settings(member)
        )
        doc = tm.ok(FlextInfraCodegenConform.Generate.parse_vscode_settings(rendered))
        declared = dict(
            FlextInfraCodegenConform.Generate.vscode_settings(
                config.Infra.codegen.vscode
            )
        )
        member_expected = u.Cli.JSON_MAPPING_ADAPTER.validate_python(
            TestsFlextInfraVscodeOwnerMergePublication._bound_declaration(
                member, declared
            )
        )
        for key, expected in member_expected.items():
            if key in config.Infra.codegen.vscode.stripped_keys:
                continue
            if key == "pyrefly.lspPath":
                # The raw relative path targets the member's own environment,
                # the one that exists when the repository is cloned alone.
                interpreter = u.Infra.runtime_python(parent)
                tm.that(
                    u.type_adapter(str).validate_python(doc[key]),
                    eq=(
                        f"{c.Infra.ENVIRONMENT_DIRECTORY}/bin/"
                        f"{c.Infra.PYREFLY}{interpreter.suffix}"
                    ),
                )
            else:
                tm.that(doc[key], eq=expected)
        tm.that(
            doc["operator.note"],
            eq="${workspaceFolder}/.venv-is-not-the-environment",
        )
        tm.fail(str(tmp_path) in rendered)
        migrated = tm.ok(
            FlextInfraCodegenConform.Generate.vscode_declaration_delta(
                member,
                doc,
                spec=tm.ok(FlextInfraCodegenConform.Generate.load_vscode_spec(member)),
            ),
        )
        tm.that(
            migrated.values["settings"],
            eq=[["operator.note", doc["operator.note"]]],
        )
        standalone = tmp_path / "standalone"
        config_dir = standalone / c.CONFIG_DIR_NAME
        config_dir.mkdir(parents=True)
        u.Tests.initialize_git_repo(standalone)
        tm.ok(
            u.Cli.yaml_dump(
                config_dir / c.Infra.CODEGEN_CONFIG_FILENAME,
                {"Infra": {"codegen": {"vscode": dict(migrated.values)}}},
            ),
        )
        standalone_rendered = tm.ok(
            FlextInfraCodegenConform.Generate.render_vscode_settings(
                standalone,
            ),
        )
        standalone_doc = tm.ok(
            FlextInfraCodegenConform.Generate.parse_vscode_settings(standalone_rendered)
        )
        standalone_expected = u.Cli.JSON_MAPPING_ADAPTER.validate_python(
            TestsFlextInfraVscodeOwnerMergePublication._bound_declaration(
                standalone, declared
            )
        )
        tm.that(
            standalone_doc["terminal.integrated.env.linux"],
            eq=standalone_expected["terminal.integrated.env.linux"],
        )
        tm.that(
            standalone_doc["ruff.interpreter"],
            eq=standalone_expected["ruff.interpreter"],
        )
        tm.that(standalone_doc["operator.note"], eq=doc["operator.note"])
        tm.that(
            path.read_text(encoding=c.DEFAULT_ENCODING),
            eq=original,
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_delta_preserves_other_declared_defaults() -> None:
        """A new option replaces its value without discarding shared options."""
        spec = config.Infra.codegen.vscode
        key = "operator.orderedOptions"
        preferred: t.JsonValue = ["child", "parent"]
        expected = dict(FlextInfraCodegenConform.Generate.vscode_settings(spec))
        expected[key] = preferred
        delta = m.Infra.CodegenVscodeDeclarationDelta(
            values={"settings": [[key, preferred]]}
        )
        composed = tm.ok(
            FlextInfraCodegenConform.Generate.compose_vscode_delta(spec, delta)
        )
        tm.that(
            FlextInfraCodegenConform.Generate.vscode_settings(composed), eq=expected
        )


class TestsFlextInfraMarkdownEditorRetirement:
    """rumdl is the only Markdown engine; markdownlint never reaches the editor."""

    APPLIES_TO: str = "markdownlint.appliesTo"
    RETIRED: tuple[str, ...] = (
        "markdownlint.config",
        "markdownlint.lintWorkspaceGlobs",
    )

    @staticmethod
    def governed_root(tmp_path: Path) -> Path:
        """Materialize one minimal governed root for editor rendering.

        Returns:
            The declared repository root.

        """
        root = tmp_path / "markdown-editor"
        directory = root / c.CONFIG_DIR_NAME
        directory.mkdir(parents=True)
        tm.ok(
            u.Cli.yaml_dump(
                directory / c.Infra.CODEGEN_CONFIG_FILENAME,
                {"Infra": {"codegen": {"repository": {}}}},
            ),
        )
        tm.ok(u.Infra.git_init(m.Infra.GitRepoRequest(repo_root=root)))
        return root

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_render_silences_markdownlint_and_strips_its_policy(
        tmp_path: Path,
    ) -> None:
        """Stale markdownlint keys converge away; an installed extension is off."""
        retirement = TestsFlextInfraMarkdownEditorRetirement
        root = retirement.governed_root(tmp_path)
        settings_path = root / c.Infra.VSCODE_DIRNAME / c.Infra.VSCODE_SETTINGS_FILENAME
        settings_path.parent.mkdir(parents=True)
        _ = settings_path.write_text(
            tm.ok(
                u.Cli.json_dumps({
                    "markdownlint.config": {"default": True, "MD013": False},
                    "markdownlint.lintWorkspaceGlobs": ["**/*.md"],
                })
            ),
            encoding=c.DEFAULT_ENCODING,
        )

        rendered = tm.ok(FlextInfraCodegenConform.Generate.render_vscode_settings(root))
        document = tm.ok(
            FlextInfraCodegenConform.Generate.parse_vscode_settings(rendered)
        )

        tm.that(set(retirement.RETIRED) & document.keys(), eq=set())
        tm.that(document[retirement.APPLIES_TO], eq="noFiles")
        tm.that(
            u.Cli.json_as_mapping(document["[markdown]"])["editor.defaultFormatter"],
            eq="rvben.rumdl",
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_markdownlint_ignore_projection_is_retired() -> None:
        """Generation removes the old ignore projection instead of rendering it."""
        codegen = config.Infra.codegen
        retired = {
            Path(entry if isinstance(entry, str) else entry.path).as_posix()
            for entry in codegen.retired_projections
        }
        rendered = {entry.destination for entry in codegen.templates.entries}
        tm.that(".markdownlintignore" in retired, eq=True)
        tm.that(".markdownlintignore" in rendered, eq=False)
