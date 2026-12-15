"""Public generated config lifecycle contract.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import flext_infra
from flext_infra import config, infra, settings
from flext_infra.gates import FlextInfraGatesRuffFormat, FlextInfraGatesRuffLint
from tests import c, m, p, tm, u
from tests.unit.codegen import test_codegen_ci_matrix

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraCodegenConfigLifecycle:
    """Exercise the generated public config rather than inspect source spelling."""

    @flext_infra.FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def installed_generated_config(tmp_path: Path) -> Path:
        """Generate and install the real consumer before exercising its settings.

        Returns:
            The installed checkout after its authored test survives the gates.

        """
        root = test_codegen_ci_matrix.TestsFlextInfraCodegenCiMatrix.render_project(
            tmp_path / "generated-contract",
        )
        manifest = root / c.PYPROJECT_FILENAME
        payload = u.Tests.toml_payload(manifest.read_text(encoding="utf-8"))
        project = dict(u.Tests.toml_mapping(payload["project"]))
        upstream_source = u.Tests.flext_source("flext-cli")
        upstream = tm.not_none(u.Infra.dep_name(upstream_source))
        dependencies = u.Tests.toml_strings(project["dependencies"])
        project["dependencies"] = [
            upstream_source
            if u.Infra.dep_name(requirement) == upstream
            else requirement
            for requirement in dependencies
        ]
        tm.ok(u.Cli.toml_write_mapping(manifest, {**payload, "project": project}))
        retained_tests = tuple(
            tm.ok(u.Cli.atomic_read_binary_file_state(path, required=True))
            for path in sorted({
                path
                for directory in u.Infra.native_tool_setting(
                    config.Infra.tooling,
                    "pytest.ini_options",
                    "testpaths",
                    Sequence[str],
                )
                for pattern in u.Infra.native_tool_setting(
                    config.Infra.tooling,
                    "pytest.ini_options",
                    "python_files",
                    Sequence[str],
                )
                for path in (root / directory).rglob(pattern)
                if path.is_file()
            })
        )
        tm.that(
            retained_tests,
            empty=False,
            msg="The generated project must own executable Python tests",
        )
        for state in retained_tests:
            tm.ok(
                u.Cli.atomic_write_binary_file_guarded(
                    state,
                    tm.not_none(state.content)
                    + b"\n# Authored test changes survive managed generation.\n",
                    permission_mode=tm.not_none(state.mode),
                ),
            )
        test_directory, *_ = u.Infra.native_tool_setting(
            config.Infra.tooling, "pytest.ini_options", "testpaths", Sequence[str]
        )
        test_pattern, *_ = u.Infra.native_tool_setting(
            config.Infra.tooling, "pytest.ini_options", "python_files", Sequence[str]
        )
        authored = root / test_directory / test_pattern.replace("*", "consumer_config")
        authored.parent.mkdir(parents=True, exist_ok=True)
        tm.ok(
            u.Cli.atomic_write_text_file(
                authored,
                (
                    '"""Consumer-owned config contract.\n\n'
                    f'{u.Infra.copyright_notice(root, module=authored)}\n"""\n\n'
                    "from flext_demo import FlextDemoConfig, config\n\n\n"
                    "def test_config_is_the_consumer_singleton() -> None:\n"
                    '    """Resolve the installed consumer-owned config."""\n'
                    "    assert FlextDemoConfig.fetch_global() is config\n"
                ),
            ),
        )
        retained_tests = (
            *(
                tm.ok(u.Cli.atomic_read_binary_file_state(state.path, required=True))
                for state in retained_tests
            ),
            tm.ok(u.Cli.atomic_read_binary_file_state(authored, required=True)),
        )
        for verb in ("upg", "setup", "build"):
            output = tm.ok(
                u.Tests.run_isolated_make(
                    [verb],
                    cwd=root,
                    env={
                        "GITHUB_TOKEN": settings.env_required("GITHUB_TOKEN"),
                        config.Infra.codegen.make.ci.variable: (
                            "" if verb == "upg" else config.Infra.codegen.make.ci.value
                        ),
                        c.Infra.ENV_VAR_GITHUB_ACTIONS: (
                            "" if verb == "upg" else c.ParserBooleanToken.TRUE.value
                        ),
                    },
                ),
            )
            tm.that(
                u.Cli.process_succeeded(output.outcome),
                eq=True,
                msg=output.stdout + output.stderr,
            )
            if verb == "upg":
                u.Tests.commit_git_changes(
                    root,
                    "resolve the generated consumer declarations and locks",
                )
        for verb in ("check", "tests-full"):
            output = tm.ok(
                u.Tests.run_isolated_make(
                    [verb],
                    cwd=root,
                    env={
                        "GITHUB_TOKEN": settings.env_required("GITHUB_TOKEN"),
                        config.Infra.codegen.make.ci.variable: (""),
                        c.Infra.ENV_VAR_GITHUB_ACTIONS: (
                            c.ParserBooleanToken.TRUE.value
                        ),
                    },
                ),
            )
            if not u.Cli.process_succeeded(output.outcome):
                reports = "\n".join(
                    report.read_text(encoding="utf-8")
                    for name in ("lint.raw.log", "pyrefly.raw.log")
                    for report in sorted((root / ".reports").rglob(name))
                )
                tm.reject(output.stdout + output.stderr + reports)
            tm.ok(u.Cli.atomic_verify_binary_file_states(retained_tests))
        return root

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_generated_config_keeps_settings_independent(
        installed_generated_config: Path,
    ) -> None:
        """The real generated package loads typed YAML and freezes only config."""
        root = installed_generated_config
        script = """
import os
import sys
from importlib.metadata import distribution
from importlib.resources import files
from pathlib import Path
from typing import get_protocol_members, get_type_hints, is_protocol

from flext_cli import FlextCliConfig

from flext_core import c
from flext_demo import FlextDemo, FlextDemoConfig, config, m, p, settings
from flext_tests import tm

assert FlextDemoConfig.fetch_global() is config
assert FlextCliConfig.fetch_global() is not config
assert type(settings).fetch_global() is settings
for port, namespace, singleton in (
    (p.Demo.Config, p.Demo.ConfigNamespace, config),
    (p.Demo.Settings, p.Demo.SettingsNamespace, settings),
):
    assert get_type_hints(port.Demo.fget, localns={"p": p})["return"] is namespace
    assert is_protocol(namespace)
    expected_members = get_protocol_members(p.BaseModel) | set(
        type(singleton.Demo).model_fields
    )
    assert get_protocol_members(namespace) == expected_members
    assert isinstance(singleton.Demo, namespace)
assert Path(str(files("flext_demo"))).resolve().is_relative_to(
    Path(sys.prefix).resolve(),
)
source = u.Cli.yaml_safe_load(Path(str(files("flext_demo") / "config/Demo.yaml")))
assert source.success, source.error
assert config.Demo.model_dump() == source.value["Demo"]
before = config.model_dump()
try:
    config.Demo = config.Demo
except m.ValidationError as error:
    assert all(item["type"] == "frozen_instance" for item in error.errors())
else:
    tm.reject("Generated config is mutable")
adjusted = settings.clone(debug=not settings.debug)
assert adjusted.debug != settings.debug
assert config.model_dump() == before
isolated_settings = settings.clone(Demo={"enabled": not settings.Demo.enabled})
for runtime in (settings, isolated_settings):
    service = FlextDemo(
        configuration=config,
        runtime_options=runtime,
        runtime_settings=runtime,
    )
    assert service.settings is runtime
    result = service.ping(m.Demo.PingInput())
    tm.ok(result.success), result.error
    expected = (
        config.Demo.ping_reply if runtime.Demo.enabled else config.Demo.disabled_reply
    )
    assert result.value.message == expected
assert settings.Demo.enabled != isolated_settings.Demo.enabled
try:
    FlextDemo()
except m.ValidationError as error:
    assert all(item["type"] == "missing" for item in error.errors())
else:
    tm.reject("Generated service accepts missing dependency ports")
message = f"  {config.Demo.ping_reply}\\n"
reply = m.Demo.PingResult(message=message)
assert reply.message == message
for schema, payload in (
    (m.Demo.ConfigNamespace, config.Demo.model_dump()),
    (m.Demo.SettingsNamespace, settings.Demo.model_dump()),
    (m.Demo.PingInput, {}),
    (m.Demo.PingResult, {"message": message}),
):
    value = schema.model_validate(payload)
    assert schema.model_validate_json(value.model_dump_json()) == value
    try:
        schema.model_validate({**payload, "__unexpected__": True})
    except m.ValidationError as error:
        assert all(item["type"] == "extra_forbidden" for item in error.errors())
    else:
        tm.reject(f"Generated schema accepts undeclared input: {schema}")
for schema, payload, error_type in (
    (m.Demo.PingResult, {"message": message.encode()}, "string_type"),
    (m.Demo.SettingsNamespace, {"enabled": c.ParserBooleanToken.FALSE}, "bool_type"),
):
    try:
        schema.model_validate(payload)
    except m.ValidationError as error:
        assert all(item["type"] == error_type for item in error.errors())
    else:
        tm.reject(
            f"Generated schema coerces an incompatible input: {schema}"
        )
enabled = not settings.Demo.enabled
prefix = type(settings).model_config["env_prefix"]
namespace_key = f"{prefix}Demo"
environment_key = (
    f"{namespace_key}{type(settings).model_config['env_nested_delimiter']}enabled"
)
normalize = str if type(settings).model_config["case_sensitive"] else str.casefold
namespace_inputs = tuple(
    key for key in os.environ
    if normalize(key) == normalize(namespace_key)
    or normalize(key).startswith(
        normalize(
            f"{namespace_key}{type(settings).model_config['env_nested_delimiter']}"
        ),
    )
)
native = u.Cli.run(
    [
        sys.executable, "-c",
        "from flext_demo import settings; "
        f"assert settings.Demo.enabled is {enabled!r}",
    ],
    m.Cli.RunRequest(
        cwd=Path.cwd(),
        check=False,
        env={environment_key: str(enabled).lower()},
        remove_env_keys=tuple(
            key for key in namespace_inputs if key != environment_key
        ),
    ),
)
assert native.success, native.error
assert u.Cli.process_succeeded(native.value.outcome), native.value.stderr
runtime_root = Path.cwd() / "settings-runtime"
runtime_root.mkdir()
scoped_env_file = Path(type(settings).model_config["env_file"]).name
(runtime_root / scoped_env_file).write_text(
    f"{environment_key}={str(enabled).lower()}\\n", encoding="utf-8",
)
selected_env_file = Path.cwd() / f"{c.ENV_FILE_DEFAULT}.selected"
selected_env_file.write_text(
    f"{environment_key}={str(settings.Demo.enabled).lower()}\\n", encoding="utf-8",
)
for expected, overrides, removed in (
    (enabled, {}, (*namespace_inputs, c.ENV_FILE_ENV_VAR)),
    (
        settings.Demo.enabled,
        {c.ENV_FILE_ENV_VAR: str(selected_env_file)},
        namespace_inputs,
    ),
):
    observed = u.Cli.run(
        [
            sys.executable, "-c",
            "from flext_demo import settings; "
            f"assert settings.Demo.enabled is {expected!r}",
        ],
        m.Cli.RunRequest(
            cwd=runtime_root,
            check=False,
            env=overrides,
            remove_env_keys=removed,
        ),
    )
    assert observed.success, observed.error
    assert u.Cli.process_succeeded(observed.value.outcome), observed.value.stderr
entry = next(
    item for item in distribution(config.Demo.name).entry_points
    if item.group == "console_scripts" and item.name == config.Demo.name
)
expected_reply = (
    config.Demo.ping_reply if settings.Demo.enabled else config.Demo.disabled_reply
)
for argv in (
    [sys.executable, "-m", "flext_demo", config.Demo.ping_command_name],
    [str(Path(sys.executable).parent / entry.name), config.Demo.ping_command_name],
):
    called = u.Cli.run(argv, m.Cli.RunRequest(cwd=Path.cwd(), check=False))
    assert called.success, called.error
    assert u.Cli.process_succeeded(called.value.outcome), called.value.stderr
    assert expected_reply in called.value.stdout
print(
    "generated config: frozen YAML, subclass identity, "
    "independent settings, typed payloads, native CLI entrypoints"
)
"""
        process = tm.ok(
            u.Cli.run(
                [str(u.Infra.runtime_python(root)), "-c", script],
                m.Cli.RunRequest(
                    check=False, cwd=root, remove_env_keys=(c.ENV_FILE_ENV_VAR,)
                ),
            ),
        )
        tm.that(
            u.Cli.process_succeeded(process.outcome),
            eq=True,
            msg=process.stdout + process.stderr,
        )
        tm.that(process.stdout, has="generated config: frozen YAML")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_initializer_no_op_publishes_observable_request_proof(
        installed_artifact_consumer: Path,
    ) -> None:
        """First publication is policy-clean and repeated APPLY retains its proof."""
        root, package = u.Tests.create_lazy_init_workspace(installed_artifact_consumer)
        u.Tests.WorktreeFixture.attach_submodule(
            installed_artifact_consumer,
            root,
            distribution=root.name,
            relative_path=str(root.relative_to(installed_artifact_consumer)),
        )
        metadata = root / c.PYPROJECT_FILENAME
        document = tm.not_none(
            u.Cli.toml_parse_text(metadata.read_text(encoding=c.DEFAULT_ENCODING)),
        )
        document["tool"] = {
            "ruff": {
                "indent-width": 2,
                "format": {"quote-style": "single"},
                "lint": {"select": ["F", "I"]},
            },
        }
        metadata.write_text(u.Cli.toml_dumps(document), encoding=c.DEFAULT_ENCODING)
        authored_module = package / "authored.py"
        owner = u.Infra.project_prefix(authored_module) + "Authored"
        notice = u.Infra.copyright_notice(package, module=authored_module)
        authored_module.write_text(
            '"""Authored module retained by initializer publication.\n\n'
            f'{notice}\n"""\n\n\n'
            f"class {owner}:\n"
            '  """Public authored declaration."""\n\n\n'
            f"__all__: list[str] = ['{owner}']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        authored = (
            tm.ok(u.Cli.atomic_read_binary_file_state(authored_module, required=True)),
        )
        request = u.Tests.conform_request(
            root,
            what=c.Infra.CodegenConformSurface.LAZY_INIT,
            scope=c.Infra.CodegenConformScope.SELF,
            mode=c.Infra.CodegenConformMode.APPLY,
        )
        first = tm.ok(infra.codegen_conform(request))
        plan = tm.not_none(first.plan)
        tm.ok(bool(first.written_files))
        for file in plan.files:
            tm.that(file.path.read_bytes(), eq=file.desired_content)
        context = m.Infra.GateContext(repository_root=root, reports_dir=root)
        for gate in (FlextInfraGatesRuffLint(root), FlextInfraGatesRuffFormat(root)):
            checked = gate.check_files(
                tuple(file.path for file in plan.files),
                root,
                context,
            )
            tm.that(checked.result.passed, eq=True, msg=checked.raw_output)
        tm.ok(u.Cli.atomic_verify_binary_file_states(authored))
        tm.that(tm.ok(infra.codegen_conform(request)).written_files, eq=())
        tm.ok(u.Cli.atomic_verify_binary_file_states(authored))
        before = tuple(
            tm.ok(u.Cli.atomic_read_binary_file_state(file.path)) for file in plan.files
        )
        checked = tm.ok(
            infra.codegen_conform(
                request.model_copy(update={"mode": c.Infra.CodegenConformMode.CHECK}),
            ),
        )
        tm.that(checked.written_files, eq=())
        tm.ok(u.Cli.atomic_verify_binary_file_states(before))

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "target_exists", [False, True]
    )
    def test_directed_initializer_uses_literal_mapping_when_proxy_is_banned(
        tmp_path: Path,
        session_runtime: p.Tests.SessionRuntime,
        *,
        target_exists: bool,
    ) -> None:
        """A literal map keeps generated initializers independent of proxy imports."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        metadata = root / c.PYPROJECT_FILENAME
        document = tm.not_none(
            u.Cli.toml_parse_text(metadata.read_text(encoding=c.DEFAULT_ENCODING)),
        )
        wheel = u.Cli.toml_ensure_path(
            document,
            ("tool", "hatch", "build", "targets", "wheel"),
        )
        wheel["packages"] = [package.relative_to(root).as_posix()]
        ruff = u.Cli.toml_ensure_path(document, ("tool", "ruff"))
        ruff["lint"] = {
            "select": ["F", "I", "TID251"],
            "flake8-tidy-imports": {
                "banned-api": {
                    "types.MappingProxyType": {
                        "msg": "Fixture rejects the template's immutable mapping API",
                    },
                },
            },
        }
        metadata.write_text(u.Cli.toml_dumps(document), encoding=c.DEFAULT_ENCODING)
        destination = package / c.Infra.INIT_PY
        u.Tests.write_lazy_init_namespace_module(
            package / "constants.py",
            class_name=u.Infra.project_prefix(destination) + "Constants",
            alias="c",
        )
        if not target_exists:
            destination.unlink()
        request = u.Tests.conform_request(
            root,
            what=c.Infra.CodegenConformSurface.LAZY_INIT,
            scope=c.Infra.CodegenConformScope.SELF,
            mode=c.Infra.CodegenConformMode.APPLY,
        )
        tm.ok(
            u.Tests.create_python_environment(
                root,
                dependency_projects=u.Tests.python_dependency_projects(
                    root, session_runtime=session_runtime
                ),
                session_runtime=session_runtime,
            )
        )
        tm.ok(infra.codegen_conform(request))
        generated = destination.read_text(encoding=c.DEFAULT_ENCODING)
        tm.that(generated, lacks="MappingProxyType")
        tm.that(generated, has="install_lazy_exports(")
