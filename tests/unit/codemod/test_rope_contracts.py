"""Real Pydantic consumer evidence for native Rope contract migrations.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import importlib.util
import runpy
import shutil
import sys
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from types import MappingProxyType
from typing import get_protocol_members

import flext_infra
from flext_infra.transformers import FlextInfraTransformersSemantic
from tests import c, config, m, p, t, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraRopeContractCatalog:
    """Validate rule ownership, catalogue composition and public export retirement."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_native_source_module_matches_its_runtime_protocol(tmp_path: Path) -> None:
        """The real Rope module satisfies the provider port at runtime."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        path = package / "native.py"
        path.write_text("value = 1\n", encoding=c.DEFAULT_ENCODING)
        with u.Infra.facade_source_project(root) as (project, _sources):
            module = u.Infra.require_source_module(
                project.get_pymodule(
                    project.get_resource(path.relative_to(root).as_posix())
                )
            )
        missing = tuple(
            name
            for name in get_protocol_members(p.Infra.RopeSourceModule)
            if not hasattr(module, name)
        )
        tm.that(missing, empty=True)
        tm.that(isinstance(module, p.Infra.RopeSourceModule), eq=True)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_provider_module_enters_source_binding_collector(tmp_path: Path) -> None:
        """Inventory a real flext-core provider through the typed source port.

        Raises:
            RuntimeError: If flext-core source package is unavailable.

        """
        provider_spec = importlib.util.find_spec("flext_core")
        if provider_spec is None or provider_spec.submodule_search_locations is None:
            msg = "flext-core source package is unavailable"
            raise RuntimeError(msg)
        source_package = Path(next(iter(provider_spec.submodule_search_locations)))
        root = tmp_path / "provider-project"
        source_root = root / "src"
        source_root.mkdir(parents=True)
        shutil.copytree(
            source_package.resolve(),
            source_root / "flext_core",
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
        # Source discovery reads the Git-tracked tree, so the provider project
        # must be a checkout exactly as a real workspace member is.
        u.Tests.initialize_git_repo(root)
        with u.Infra.facade_source_project(root, project_roots=(source_root,)) as (
            project,
            _sources,
        ):
            resource = tm.not_none(project.get_resource("src/flext_core/handlers.py"))
            provider = u.Infra.require_source_module(project.get_pymodule(resource))
            tm.that(isinstance(provider, p.Infra.RopeSourceModule), eq=True)
            spec = m.Infra.SourceBindingCollectorSpec(
                module="flext_core.handlers",
                provider=provider,
                package="flext_core",
                source_owned=project.source_owned(Path(resource.real_path)),
                definitions={},
                lexical={},
            )
            resolver = u.Infra.source_member_resolver(project, sources={})
            binding = resolver(
                m.Infra.SourceClassReference(
                    target="flext_core.handlers",
                    attributes=("FlextHandlers",),
                )
            )
        tm.that(spec.provider is provider, eq=True)
        tm.that(
            binding.get_object()
            is provider.get_attribute("FlextHandlers").get_object(),
            eq=True,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("source", "expected"),
        [
            ("__all__ = ('First', 'Second')\n", ("First", "Second")),
            (
                "__all__ = ('Stale',)\n__all__ = ('First', 'Second')\n",
                ("First", "Second"),
            ),
            ("__all__ = ['First']\n__all__ += ['Second']\n", ("First", "Second")),
        ],
    )
    def test_source_export_reader_uses_binding_index_contract(
        source: str,
        expected: tuple[str, ...],
        tmp_path: Path,
    ) -> None:
        """Read the effective exports, last binding plus ``+=``, through Rope."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        path = package / "exports.py"
        path.write_text(source, encoding=c.DEFAULT_ENCODING)
        with u.Infra.facade_source_project(root) as (project, _sources):
            module = u.Infra.require_source_module(
                project.get_pymodule(
                    project.get_resource(path.relative_to(root).as_posix())
                )
            )
            tm.that(
                u.Infra.module_assignment_strings_source(module, c.Infra.DUNDER_ALL),
                eq=expected,
            )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_pydantic_field_facade_transfer_preserves_runtime_and_refuses_conflicts(
        rope_contract_consumer: tuple[p.Infra.RopeWorkspaceDsl, Path],
    ) -> None:
        """Reuse a satisfying facade, transfer other spellings, refuse shadowing."""
        workspace, path = rope_contract_consumer
        # A Rope wildcard binds exactly one AST node and call arity is matched
        # exactly, so the pattern spells the keyword metadata it transfers.
        rule = m.Infra.RopeContractRule(
            id="consumer-core-pydantic-field-facade",
            pattern="${field}(min_length=${length}, description=${description})",
            goal="u.Field(min_length=${length}, description=${description})",
            arguments={
                "field": "name=flext_core._models.pydantic.FlextModelsPydantic.Field"
            },
            imports={"u": "from flext_core import u"},
            bindings={
                "u.Field": "flext_core._models.pydantic.FlextModelsPydantic.Field"
            },
        )
        goal = rule.goal.replace("${length}", "2").replace(
            "${description}", "'Retained'"
        )
        local, member = goal.partition("(")[0].split(".")
        template = (
            "from typing import Annotated\n"
            "from flext_core import m\n"
            "{prelude}"
            "# Retained model-field metadata.\n"
            "class Payload(m.BaseModel):\n"
            "    value: Annotated[str, {call}]\n"
            "evidence = (Payload(value='ok').model_dump_json(), "
            "Payload.model_json_schema())\n"
        )
        # A richer facade already republishing the destination is kept as is.
        satisfied = template.format(
            prelude="from flext_infra import u\nother = u.empty\n", call=goal
        )
        path.write_text(satisfied, encoding=c.DEFAULT_ENCODING)
        before = runpy.run_path(str(path))["evidence"]
        tm.that(
            tm.ok(u.Infra.plan_contract_rules(workspace, {path: satisfied}, (rule,))),
            empty=True,
        )
        tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=satisfied)
        tm.that(runpy.run_path(str(path))["evidence"], eq=before)
        # Another binding of the same declaration is moved to the destination.
        spelling = goal.replace(f"{local}.{member}", f"m.{member}", 1)
        source = template.format(prelude="", call=spelling)
        path.write_text(source, encoding=c.DEFAULT_ENCODING)
        tm.that(runpy.run_path(str(path))["evidence"], eq=before)
        edits = tm.ok(u.Infra.plan_contract_rules(workspace, {path: source}, (rule,)))
        tm.that(len(edits), eq=1)
        tm.that(edits[0].file_path, eq=path)
        updated = edits[0].updated_source
        tm.that(updated, contains=goal)
        tm.fail(spelling in updated)
        tm.that(updated, contains="# Retained model-field metadata.")
        path.write_text(updated, encoding=c.DEFAULT_ENCODING)
        namespace = runpy.run_path(str(path))
        tm.that(namespace["evidence"], eq=before)
        tm.that(
            getattr(namespace[local], member) is getattr(namespace["m"], member),
            eq=True,
        )
        tm.that(
            tm.ok(u.Infra.plan_contract_rules(workspace, {path: updated}, (rule,))),
            empty=True,
        )
        # The destination's local name bound to another identity is refused.
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError,
            match=rf"{rule.id}: destination u\.Field is shadowed",
        ):
            u.Infra.plan_contract_rules(
                workspace,
                {
                    path: template.format(
                        prelude=f"import string as {local}\nother = {local}.digits\n",
                        call=spelling,
                    )
                },
                (rule,),
            )
        tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=updated)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_facade_surface_materializes_only_a_missing_declared_base(
        rope_contract_consumer: tuple[p.Infra.RopeWorkspaceDsl, Path],
    ) -> None:
        """Insert the declared surface once and keep a satisfied facade unchanged."""
        workspace, path = rope_contract_consumer
        surface = path.with_name("surface.py")
        surface.write_text("class Surface:\n    pass\n", encoding=c.DEFAULT_ENCODING)
        rule = m.Infra.RopeContractRule(
            id="facade-surface-materialization",
            operation=c.Infra.RopeContractOperation.MATERIALIZE_FACADE_SURFACE,
            pattern="${facade}",
            goal="${facade}",
            arguments={},
            scope=m.Infra.RopeContractScope(
                targets=(
                    m.Infra.RopeContractScopeTarget(
                        distribution="flext-test-project",
                        module="flext_test_project.consumer",
                    ),
                )
            ),
            bindings={"Surface": "flext_test_project.surface.Surface"},
        )
        source = (
            "from flext_test_project.surface import Surface\n\n"
            "class Facade:\n"
            "    pass\n"
        )
        path.write_text(source, encoding=c.DEFAULT_ENCODING)
        edits = tm.ok(u.Infra.plan_contract_rules(workspace, {path: source}, (rule,)))
        tm.that(len(edits), eq=1)
        updated = edits[0].updated_source
        tm.that(updated, contains="class Facade(Surface):")
        tm.that(
            tm.ok(u.Infra.plan_contract_rules(workspace, {path: updated}, (rule,))),
            empty=True,
        )
        satisfied = (
            "from flext_test_project.surface import Surface\n\n"
            "class Facade(Surface):\n"
            "    pass\n"
        )
        tm.that(
            tm.ok(u.Infra.plan_contract_rules(workspace, {path: satisfied}, (rule,))),
            empty=True,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_contract_scope_selects_exact_distribution_module_and_reaches_fixed_point(
        rope_contract_consumer: tuple[p.Infra.RopeWorkspaceDsl, Path],
    ) -> None:
        """Change the declared Pydantic module and leave its sibling untouched."""
        workspace, consumer = rope_contract_consumer
        scoped = consumer.with_name("config_models.py")
        sibling = consumer.with_name("other_models.py")
        source = "from pydantic import TypeAdapter\nvalue = TypeAdapter(str)\n"
        scoped.write_text(source, encoding=c.DEFAULT_ENCODING)
        sibling.write_text(source, encoding=c.DEFAULT_ENCODING)
        rule = m.Infra.RopeContractRule(
            id="scoped-pydantic-adapter",
            pattern="${adapter}(${contract})",
            goal="u.type_adapter(TypeForm(${contract}))",
            arguments={"adapter": "name=pydantic.TypeAdapter"},
            imports={"u": "from flext_core import u", "t": "from flext_core import t"},
            bindings={
                "u.type_adapter": "pydantic.TypeAdapter",
                "TypeForm": "typing_extensions.TypeForm",
            },
            scope=m.Infra.RopeContractScope(
                targets=(
                    m.Infra.RopeContractScopeTarget(
                        distribution="flext-test-project",
                        module="flext_test_project.config_models",
                    ),
                )
            ),
        )
        edits = tm.ok(
            u.Infra.plan_contract_rules(
                workspace, {scoped: source, sibling: source}, (rule,)
            )
        )
        tm.that(len(edits), eq=1)
        tm.that(edits[0].file_path, eq=scoped)
        tm.that(edits[0].updated_source, contains="u.type_adapter")
        tm.that(sibling.read_text(encoding=c.DEFAULT_ENCODING), eq=source)
        tm.that(
            tm.ok(
                u.Infra.plan_contract_rules(
                    workspace,
                    {scoped: edits[0].updated_source, sibling: source},
                    (rule,),
                )
            ),
            empty=True,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_contract_scope_refuses_noncanonical_or_duplicate_targets() -> None:
        """Scope data is validated before it can widen a Rope planning pass."""
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            m.ValidationError, match="canonical PEP 503"
        ):
            m.Infra.RopeContractScopeTarget(
                distribution="Flext_Grpc", module="flext_grpc.config_models"
            )
        target = m.Infra.RopeContractScopeTarget(
            distribution="flext-grpc", module="flext_grpc.config_models"
        )
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            m.ValidationError, match="targets must be unique"
        ):
            m.Infra.RopeContractScope(targets=(target, target))

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "operation", ["lower", "upper"]
    )
    def test_semantic_dry_run_validates_the_real_staged_consumer_without_effects(
        tmp_path: Path, operation: str
    ) -> None:
        """Explicit preview validation accepts or rejects actual consumer execution."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        path = package / "consumer.py"
        source = "def normalize(value: str) -> str: return value.strip()\n"
        path.write_text(source, encoding=c.DEFAULT_ENCODING)
        before = tm.ok(u.Cli.atomic_read_binary_file_state(path, required=True))
        candidate = source.replace("value.strip()", f"value.strip().{operation}()")
        observations: list[Path] = []

        def validate(view_root: Path) -> p.Result[bool]:
            """Execute the staged module through the real interpreter.

            Returns:
                The native process verdict with its original execution failure.

            """
            observations.append(view_root)
            return u.Cli.run(
                (
                    sys.executable,
                    "-c",
                    (
                        f"from {package.name}.consumer import normalize; "
                        "assert normalize(' AbC ') == 'abc'"
                    ),
                ),
                m.Cli.RunRequest(
                    cwd=view_root,
                    env={"PYTHONPATH": str(view_root / c.Infra.DEFAULT_SRC_DIR)},
                ),
            ).map(lambda consumer: u.Cli.process_succeeded(consumer.outcome))

        preview = FlextInfraTransformersSemantic.publish_semantic_artifact_plans(
            (
                m.Infra.CodegenFilePlan(
                    project=root,
                    path=path,
                    before=before,
                    desired_content=candidate.encode(c.DEFAULT_ENCODING),
                    desired_mode=before.mode,
                ),
            ),
            repository_root=root,
            options=m.Infra.SemanticPublicationOptions(validator=validate),
            publish=False,
        )
        tm.that(preview.success, eq=operation == "lower")
        tm.that(len(observations), eq=1)
        tm.fail(observations[0] == root)
        tm.ok(u.Cli.atomic_verify_binary_file_states((before,)))
        tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=source)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("condition", "typing_guard"),
        [
            ("checking", True),
            ("typing.TYPE_CHECKING is True", True),
            ("flag", False),
            ("flag and enabled", False),
            ("len(()) > 0", False),
            ("False", False),
        ],
    )
    def test_native_import_cleanup_authenticates_only_typing_guards(
        tmp_path: Path, condition: str, *, typing_guard: bool
    ) -> None:
        """Ordinary conditions never enter the native identifier-only resolver."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        path = package / "guarded.py"
        source = (
            "from typing import TYPE_CHECKING as checking\n"
            "import typing\n"
            "flag = enabled = True\n"
            f"if {condition}:\n"
            "    from contextlib import nullcontext\n"
        )
        path.write_text(source, encoding=c.DEFAULT_ENCODING)
        with u.Infra.facade_source_project(root) as (project, _sources):
            module = u.Infra.require_source_module(
                project.get_pymodule(
                    project.get_resource(path.relative_to(root).as_posix())
                )
            )
            imports = u.Infra.native_import_infos(project, module)
        tm.that(
            any(
                item.get_import_statement() == "from contextlib import nullcontext"
                for item in imports
            ),
            eq=typing_guard,
        )
        tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=source)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_annotation_owner_preserves_existing_runtime_protocol(
        rope_contract_consumer: tuple[p.Infra.RopeWorkspaceDsl, Path],
    ) -> None:
        """An existing native protocol remains the canonical annotation owner."""
        workspace, path = rope_contract_consumer
        source = (
            "from __future__ import annotations\n"
            "from flext_cli import p\n"
            "def consume(value: p.Cli.AtomicFileState): return value\n"
        )
        path.write_text(source, encoding=c.DEFAULT_ENCODING)
        rule = m.Infra.RopeContractRule(
            id="preserve-protocol-owner",
            pattern="${receiver}.${member}",
            goal="p.Cli.${member}",
            arguments={},
            annotation_member_source="p.Cli",
            bindings={"p.Cli": "flext_cli.protocols.FlextCliProtocols.Cli"},
            annotation_only=True,
            scope=m.Infra.RopeContractScope(
                targets=(
                    m.Infra.RopeContractScopeTarget(
                        distribution=workspace.repository_root.name,
                        module=f"{path.parent.name}.{path.stem}",
                    ),
                )
            ),
        )
        tm.that(
            tm.ok(u.Infra.plan_contract_rules(workspace, {path: source}, (rule,))),
            empty=True,
        )
        tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=source)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("source", "target_owner", "message"),
        [
            (
                (
                    "from flext_cli import m, p\n"
                    "def consume(value: m.Cli.AtomicFileState): return value\n"
                ),
                "flext_core.protocols.FlextProtocols",
                "has no member in declared owner",
            ),
            (
                (
                    "from flext_cli import m, p\n"
                    "def consume(value: m.Cli.Missing): return value\n"
                ),
                "flext_cli.protocols.FlextCliProtocols.Cli",
                "model annotation source is undeclared",
            ),
            (
                (
                    "from missing_model_package import m\n"
                    "from flext_cli import p\n"
                    "def consume(value: m.Cli.AtomicFileState): return value\n"
                ),
                "flext_cli.protocols.FlextCliProtocols.Cli",
                "source namespace .* is unknown",
            ),
        ],
    )
    def test_annotation_owner_refuses_unproven_native_members(
        rope_contract_consumer: tuple[p.Infra.RopeWorkspaceDsl, Path],
        source: str,
        target_owner: str,
        message: str,
    ) -> None:
        """Missing model or protocol declarations never produce a guessed edit."""
        workspace, path = rope_contract_consumer
        source = "from __future__ import annotations\n" + source
        path.write_text(source, encoding=c.DEFAULT_ENCODING)
        rule = m.Infra.RopeContractRule(
            id="strict-protocol-owner",
            pattern="${receiver}.${member}",
            goal="p.Cli.${member}",
            arguments={},
            annotation_member_source="m.Cli",
            bindings={
                "m.Cli": "flext_cli.models.FlextCliModels.Cli",
                "p.Cli": target_owner,
            },
            annotation_only=True,
            scope=m.Infra.RopeContractScope(
                targets=(
                    m.Infra.RopeContractScopeTarget(
                        distribution=workspace.repository_root.name,
                        module=f"{path.parent.name}.{path.stem}",
                    ),
                )
            ),
        )
        with flext_infra.FlextInfraTestRunner.nodes.raises(ValueError, match=message):
            u.Infra.plan_contract_rules(workspace, {path: source}, (rule,))
        tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=source)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_annotation_owner_catalog_rejects_model_typing() -> None:
        """Model destinations fail at catalogue admission, before Rope planning."""
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            m.ValidationError, match="cannot produce model typing"
        ):
            m.Infra.RopeContractRule(
                id="prohibited-model-owner",
                pattern="${receiver}.${member}",
                goal="m.Cli.${member}",
                arguments={},
                annotation_member_source="p.Cli",
            )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "pattern", ["p.Cli.${member}", "${receiver}.${member}"]
    )
    def test_annotation_owner_catalog_rejects_unbound_templates(pattern: str) -> None:
        """Protocol templates require scoped source and destination identities."""
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            m.ValidationError, match="native source and bound target"
        ):
            m.Infra.RopeContractRule(
                id="unbound-protocol-owner",
                pattern=pattern,
                goal="p.Cli.${member}",
                arguments={},
                annotation_member_source="m.Cli",
                annotation_only=True,
            )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_catalog_phases_roundtrip_and_reject_unknown_values(
        tmp_path: Path,
    ) -> None:
        """Configured rules retain enum identities, never an unvalidated phase."""
        for declared in u.Infra.declared_contract_rules(tmp_path):
            rule = m.Infra.RopeContractRule.model_validate(
                declared, from_attributes=True
            )
            payload = rule.model_dump(round_trip=True)
            restored = m.Infra.RopeContractRule.model_validate_json(
                rule.model_dump_json(round_trip=True)
            )
            tm.ok(restored.phase is rule.phase)
            tm.that(type(rule.phase), eq=c.Infra.SemanticCutoverPhase)
            tm.that(type(rule.operation), eq=c.Infra.RopeContractOperation)
            tm.that(
                {type(kind) for kind in rule.scope_kinds},
                eq={c.Infra.RopeScopeKind} if rule.scope_kinds else set(),
            )
            payload["phase"] = "".join(c.Infra.SemanticCutoverPhase)
            with flext_infra.FlextInfraTestRunner.nodes.raises(
                ValueError, match="phase"
            ):
                m.Infra.RopeContractRule.model_validate(payload)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "field", ["operation", "phase", "scope_kinds"]
    )
    def test_python_rules_reject_document_tokens_without_ingress_context(
        field: str,
    ) -> None:
        """The source codec never relaxes an ordinary strict Python constructor."""
        rule = m.Infra.RopeContractRule(
            id="strict-python-contract",
            pattern="${value}",
            goal="${value}",
            arguments={},
            scope_kinds=(c.Infra.RopeScopeKind.CLASS,),
        )
        payload = rule.model_dump()
        serialized = rule.model_dump(mode="json")
        payload[field] = (
            tuple(serialized[field]) if field == "scope_kinds" else serialized[field]
        )

        with flext_infra.FlextInfraTestRunner.nodes.raises(m.ValidationError):
            m.Infra.RopeContractRule.model_validate(payload)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_repository_overlay_composes_after_packaged_rules(
        tmp_path: Path,
    ) -> None:
        """A repository's own rules extend the universal catalogue, in order."""
        packaged = tuple(rule.id for rule in u.Infra.declared_contract_rules(tmp_path))
        overlay = tmp_path / c.Infra.CODEMOD_ROPE_CONTRACTS_RELPATH
        overlay.parent.mkdir(parents=True)
        overlay.write_text(
            "rules:\n"
            "  - id: consumer-own-helper\n"
            "    pattern: '${helper}(${value})'\n"
            "    goal: 'str(${value})'\n"
            "    arguments:\n"
            "      helper: name=consumer.helpers.Helpers.render\n",
            encoding=c.DEFAULT_ENCODING,
        )
        loaded = u.Infra.declared_contract_rules(tmp_path)
        composed = tuple(rule.id for rule in loaded)
        tm.that(composed, eq=(*packaged, "consumer-own-helper"))
        tm.that(loaded[-1].owner_root, eq=tmp_path.resolve())

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_workspace_loads_only_declared_member_overlays(tmp_path: Path) -> None:
        """One workspace catalogue discovers member policy without directory sweeps."""
        packaged = tuple(rule.id for rule in u.Infra.declared_contract_rules(tmp_path))
        member, _ = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="governed",
            package_name="governed",
        )
        (tmp_path / ".gitmodules").write_text(
            '[submodule "governed"]\n\tpath = governed\n\turl = https://example.invalid/governed.git\n',
            encoding=c.DEFAULT_ENCODING,
        )
        overlay = member / c.Infra.CODEMOD_ROPE_CONTRACTS_RELPATH
        overlay.parent.mkdir(parents=True, exist_ok=True)
        overlay.write_text(
            "rules:\n  - id: governed-member-contract\n"
            "    pattern: '${helper}(${value})'\n"
            "    goal: 'str(${value})'\n"
            "    arguments:\n      helper: name=consumer.helpers.Helpers.render\n",
            encoding=c.DEFAULT_ENCODING,
        )
        outsider = tmp_path / "not-declared" / c.Infra.CODEMOD_ROPE_CONTRACTS_RELPATH
        outsider.parent.mkdir(parents=True)
        outsider.write_text("not valid policy", encoding=c.DEFAULT_ENCODING)
        rules = u.Infra.declared_contract_rules(tmp_path)
        tm.that(
            tuple(rule.id for rule in rules), eq=(*packaged, "governed-member-contract")
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_repository_overlay_cannot_redeclare_a_packaged_rule(
        tmp_path: Path,
    ) -> None:
        """A rule identity has one owner; an overlay redeclaration fails loud."""
        packaged = u.Infra.declared_contract_rules(tmp_path)[0]
        overlay = tmp_path / c.Infra.CODEMOD_ROPE_CONTRACTS_RELPATH
        overlay.parent.mkdir(parents=True)
        overlay.write_text(
            "rules:\n"
            f"  - id: {packaged.id}\n"
            f"    pattern: {packaged.pattern!r}\n"
            f"    goal: {packaged.goal!r}\n"
            "    arguments: {}\n",
            encoding=c.DEFAULT_ENCODING,
        )
        with flext_infra.FlextInfraTestRunner.nodes.raises(ValueError) as raised:
            u.Infra.declared_contract_rules(tmp_path)
        packaged_catalogue = (
            config.ssot_config_dir().parent / c.Infra.CODEMOD_ROPE_CONTRACTS_RELPATH
        )
        message = str(raised.value)
        tm.that(
            message,
            has=f"duplicate Rope contract rule identities: {packaged.id}",
        )
        tm.that(message, has=str(packaged_catalogue))
        tm.that(message, has=str(overlay))

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "asynchronous", [False, True]
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "rejected", ["", "callback", "prototype", "snapshot", "default", "decorator"]
    )
    def test_native_delegation_contract(
        rope_contract_consumer: tuple[p.Infra.RopeWorkspaceDsl, Path],
        *,
        asynchronous: bool,
        rejected: str,
    ) -> None:
        """Preserve calling conventions and dynamic ports, or reject before effects."""
        workspace, path = rope_contract_consumer
        prefix = "async " if asynchronous else ""
        source = (
            "from __future__ import annotations\n"
            "from functools import update_wrapper\n"
            "from collections.abc import Callable\n"
            "from typing import Concatenate, get_type_hints, overload\n"
            "from pydantic import ConfigDict\n"
            "import asyncio\n"
            "import inspect\n"
            "class Binding[Receiver, Service, **Params, Result]:\n"
            "    def __init__(self, operation: Callable[[Receiver], "
            "Callable[Params, Result]], prototype: "
            "Callable[Concatenate[Service, Params], Result]) -> None:\n"
            "        self.operation = operation\n"
            "        def invoke(self: Receiver, *args: Params.args, "
            "**kwargs: Params.kwargs) -> Result:\n"
            "            return operation(self)(*args, **kwargs)\n"
            "        update_wrapper(invoke, prototype)\n"
            "        invoke.__annotations__ = get_type_hints(prototype)\n"
            "        self.unbound = invoke\n"
            "    @overload\n"
            "    def __get__(self, instance: None, owner: type[Receiver] | None "
            "= None) -> Callable[Concatenate[Receiver, Params], Result]: ...\n"
            "    @overload\n"
            "    def __get__(self, instance: Receiver, owner: type[Receiver] | None "
            "= None) -> Callable[Params, Result]: ...\n"
            "    def __get__(self, instance: Receiver | None, "
            "owner: type[Receiver] | None = None):\n"
            "        if instance is None:\n"
            "            return self.unbound\n"
            "        return self.operation(instance)\n"
            "class Port:\n"
            "    def __init__(self, bias):\n"
            "        self.bias = bias\n"
            f"    {prefix}def perform[Item: int](self, item: Item, /, "
            "extra: int | None = None, *values: int, "
            "flag: bool = True, **labels: str) -> tuple:\n"
            "        '''Perform the selected port operation.'''\n"
            "        if item < 0:\n"
            "            raise ValueError('native failure')\n"
            "        return (self.bias, item, extra, values, flag, labels)\n"
            "class Other:\n"
            "    def perform(self, item):\n"
            "        return item\n"
            "class Application:\n"
            "    port: Port\n"
            "    model_config = ConfigDict(extra='forbid', "
            "ignored_types=(Binding, str), frozen=True)\n"
            "    @staticmethod\n"
            "    def bind[Service, **Params, Result](operation: "
            "Callable[[Application], Callable[Params, Result]], "
            "prototype: Callable[Concatenate[Service, Params], Result]) "
            "-> Binding[Application, Service, Params, Result]:\n"
            "        return Binding(operation, prototype)\n"
            "    execute = bind(lambda self: self.port.perform, Port.perform)\n"
            "    def __init__(self):\n"
            "        self.port = Port(1)\n"
            "application = Application()\n"
            "def complete(value):\n"
            "    return asyncio.run(value) if inspect.isawaitable(value) else value\n"
            "first = complete(application.execute(3, 4, 5, flag=False, label='a'))\n"
            "application.port = Port(2)\n"
            "second = complete(Application.execute(application, 3, label='b'))\n"
            "try:\n"
            "    complete(application.execute(-1))\n"
            "except ValueError as error:\n"
            "    failure = str(error)\n"
            "evidence = (first, second, failure, "
            "str(inspect.signature(Application.execute)), "
            "Application.execute.__doc__)\n"
            "default_identity = inspect.signature(Application.execute)."
            "parameters['extra'].default is inspect.signature(Port.perform)."
            "parameters['extra'].default\n"
        )
        if rejected == "callback":
            source = source.replace(
                "lambda self: self.port.perform", "lambda self: self.port.perform()"
            )
        elif rejected == "prototype":
            source = source.replace(
                "self.port.perform, Port.perform)", "self.port.perform, Other.perform)"
            )
        elif rejected == "snapshot":
            source = source.replace(
                "return self.operation(instance)", "return self.unbound"
            )
        elif rejected == "default":
            source = source.replace("extra: int | None = None", "extra: int = int()")
        elif rejected == "decorator":
            source = source.replace(
                "class Port:",
                "decorator_events = []\ndef decorate(function):\n"
                "    decorator_events.append('decorate')\n"
                "    return function\nclass Port:",
            )
            source = source.replace(
                f"    {prefix}def perform[Item: int](self, item: Item",
                f"    @decorate\n    {prefix}def perform[Item: int](self, item: Item",
            )
        path.write_text(source, encoding=c.DEFAULT_ENCODING)
        rules = tuple(
            rule
            for rule in u.Infra.declared_contract_rules(workspace.repository_root)
            if m.Infra.RopeContractRule.model_validate(
                rule, from_attributes=True
            ).operation
            == "materialize-delegations"
        )
        tm.that(len(rules), eq=1)
        if asynchronous and not rejected:
            with flext_infra.FlextInfraTestRunner.nodes.raises(
                ValueError, match="async prototype"
            ):
                u.Infra.plan_contract_rules(workspace, {path: source}, rules)
            tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=source)
            return
        if rejected:
            decorated = runpy.run_path(str(path)) if rejected == "decorator" else None
            if decorated is not None:
                tm.that(decorated["decorator_events"], eq=["decorate"])
            with flext_infra.FlextInfraTestRunner.nodes.raises(
                ValueError,
                match=r"delegation|descriptor|prototype|port|default|callback|async",
            ):
                u.Infra.plan_contract_rules(workspace, {path: source}, rules)
            if decorated is not None:
                tm.that(decorated["decorator_events"], eq=["decorate"])
            tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=source)
            return
        before = runpy.run_path(str(path))["evidence"]
        sources = {
            workspace.repository_root / resource.path: resource.read()
            for resource in workspace.rope_project.get_python_files()
        }
        sources[path] = source
        edits = tm.ok(u.Infra.plan_contract_rules(workspace, sources, rules))
        tm.that(len(edits), eq=1)
        updated = edits[0].updated_source
        tm.that(
            updated, contains=f"{prefix}def execute[Item: int](self, item: Item, /,"
        )
        tm.that(updated, contains="ignored_types=(str,)")
        tm.that(updated, contains="extra='forbid'")
        tm.that(updated, contains="frozen=True")
        tm.that("def bind[" in updated, eq=True)
        tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=source)
        path.write_text(updated, encoding=c.DEFAULT_ENCODING)
        after = runpy.run_path(str(path))
        tm.that(after["evidence"], eq=before)
        tm.that(after["default_identity"], eq=True)
        sources[path] = updated
        tm.that(
            tm.ok(u.Infra.plan_contract_rules(workspace, sources, rules)),
            empty=True,
        )


class TestsFlextInfraRopeConstructorContracts:
    """Preserve constructor targets, injected ports and native adapter behavior."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("readonly", [False, True])
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("chained", [False, True])
    def test_constructor_target_preserves_arguments_and_noncall_references(
        rope_contract_consumer: tuple[p.Infra.RopeWorkspaceDsl, Path],
        *,
        readonly: bool,
        chained: bool,
    ) -> None:
        """Replace native callees without a signature catalogue or argument rewrite."""
        workspace, path = rope_contract_consumer
        source = (
            "events = []\n"
            "class Service:\n"
            "    def __init__(self, value, *, label, registry=None):\n"
            "        self.value, self.label = value, label\n"
            "class Api(Service):\n"
            "    pass\n"
            "class FinalApi(Api):\n"
            "    pass\n"
            "class Child(Service):\n"
            "    pass\n"
            "selected: type[Service] = Service\n"
            "def load():\n"
            "    events.append('positional')\n"
            "    return 3\n"
            "def tag():\n"
            "    events.append('keyword')\n"
            "    return 'label'\n"
            "result = Service(load(), label=tag())\n"
            "explicit = Service(load(), label=tag(), registry=object())\n"
            "evidence = (result.value, result.label, tuple(events))\n"
        )
        path.write_text(source, encoding=c.DEFAULT_ENCODING)
        before = runpy.run_path(str(path))["evidence"]
        module = f"{path.parent.name}.{path.stem}"
        rule = m.Infra.RopeContractRule(
            id="service-constructor-composition",
            pattern="${service}",
            goal="Api",
            arguments={"service": f"name={module}.Service"},
            bindings={"Api": f"{module}.Api"},
            call_target="service",
            missing_keywords=("registry",),
        )
        rules = [rule]
        target = "Api"
        if chained:
            rules.append(
                m.Infra.RopeContractRule(
                    id="service-constructor-final-composition",
                    pattern="${service}",
                    goal="FinalApi",
                    arguments={"service": f"name={module}.Api"},
                    bindings={"FinalApi": f"{module}.FinalApi"},
                    call_target="service",
                    missing_keywords=("registry",),
                )
            )
            target = "FinalApi"
        sources = {path: source}
        edits = tm.ok(
            u.Infra.plan_contract_rules(
                workspace,
                MappingProxyType(sources) if readonly else sources,
                rules,
            )
        )
        tm.that(len(edits), eq=1)
        updated = edits[0].updated_source
        tm.that(updated, contains=f"result = {target}(load(), label=tag())")
        tm.that(updated, contains="class Child(Service):")
        tm.that(updated, contains="selected: type[Service] = Service")
        tm.that(
            updated,
            contains="explicit = Service(load(), label=tag(), registry=object())",
        )
        tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=source)
        path.write_text(updated, encoding=c.DEFAULT_ENCODING)
        tm.that(runpy.run_path(str(path))["evidence"], eq=before)
        tm.that(
            tm.ok(u.Infra.plan_contract_rules(workspace, {path: updated}, rules)),
            empty=True,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_constructor_missing_port_proof_rejects_expanded_keywords(
        rope_contract_consumer: tuple[p.Infra.RopeWorkspaceDsl, Path],
    ) -> None:
        """Unproven expanded keywords never authorize a second composition graph."""
        workspace, path = rope_contract_consumer
        source = (
            "class Service:\n    pass\n"
            "class Api(Service):\n    pass\n"
            "kwargs = {}\nresult = Service(**kwargs)\n"
        )
        path.write_text(source, encoding=c.DEFAULT_ENCODING)
        module = f"{path.parent.name}.{path.stem}"
        rule = m.Infra.RopeContractRule(
            id="service-constructor-injected-port",
            pattern="${service}",
            goal="Api",
            arguments={"service": f"name={module}.Service"},
            bindings={"Api": f"{module}.Api"},
            call_target="service",
            missing_keywords=("registry",),
        )
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="expanded keywords"
        ):
            u.Infra.plan_contract_rules(workspace, {path: source}, (rule,))
        tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=source)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "rope_contract_consumer",
        u.Tests.contract_rule_targets("pydantic-adapter-construction"),
        indirect=True,
    )
    def test_aliased_adapter_preserves_validation_and_failure_modes(
        rope_contract_consumer: tuple[p.Infra.RopeWorkspaceDsl, Path],
    ) -> None:
        """The public constructor preserves native coercion and rejection."""
        source = (
            "from pydantic import TypeAdapter as Parse, ValidationError\n"
            "from flext_tests import tm\n"
            "def consume():\n"
            "    adapter = Parse(list[int])\n"
            "    accepted = adapter.validate_json('[1, \"2\"]')\n"
            "    try:\n"
            "        adapter.validate_python(['invalid'])\n"
            "    except ValidationError as error:\n"
            "        return accepted, tuple(item['type'] for item in error.errors())\n"
            "    tm.reject('invalid input was accepted')\n"
            "evidence = consume()\n"
        )
        u.Tests.prove_contract_migration(rope_contract_consumer, source)


class TestsFlextInfraRopeTypePositionContracts:
    """Distinguish quoted type references from Literal and Annotated payload data."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "rope_contract_consumer",
        u.Tests.contract_rule_targets("pydantic-empty-factory"),
        indirect=True,
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("alias", [False, True])
    def test_quoted_type_positions_require_explicit_declaring_source_repair(
        rope_contract_consumer: tuple[p.Infra.RopeWorkspaceDsl, Path],
        *,
        alias: bool,
    ) -> None:
        """A quoted owner is not converted into a runtime type by string surgery."""
        workspace, path = rope_contract_consumer
        declaration = "type Contract = Sequence['Domain.Item']\n" if alias else ""
        annotation = "Contract" if alias else "Sequence['Domain.Item']"
        source = (
            "from collections.abc import Sequence\n"
            "from pydantic import BaseModel, Field\n"
            "class Domain:\n"
            "    class Item(BaseModel):\n"
            "        label: str\n"
            f"{declaration}"
            "class Payload(BaseModel):\n"
            f"    values: {annotation} = Field(default_factory=list)\n"
        )
        path.write_text(source, encoding=c.DEFAULT_ENCODING)
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="fix the declaring source"
        ):
            u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.CONTRACT_NORMALIZATION,
                rope_workspace=workspace,
                sources={path: source},
            )
        tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=source)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "rope_contract_consumer",
        u.Tests.contract_rule_targets("pydantic-annotated-empty-factory"),
        indirect=True,
    )
    def test_literal_and_annotated_payload_strings_remain_data(
        rope_contract_consumer: tuple[p.Infra.RopeWorkspaceDsl, Path],
    ) -> None:
        """The existing native payload classifier never unquotes literal metadata."""
        source = (
            "from collections.abc import Sequence\n"
            "from typing import Annotated, Literal\n"
            "from pydantic import BaseModel, Field\n"
            "class Payload(BaseModel):\n"
            "    values: Annotated[Sequence[Literal['entry']], 'metadata'] = "
            "Field(default_factory=list)\n"
            "first, second = Payload(), Payload()\n"
            "evidence = (first.values is not second.values, first.model_dump_json(), "
            "second.model_dump_json())\n"
        )
        u.Tests.prove_contract_migration(rope_contract_consumer, source)
        _workspace, path = rope_contract_consumer
        updated = path.read_text(encoding=c.DEFAULT_ENCODING)
        tm.that(updated, contains="Literal['entry']")
        tm.that(updated, contains="'metadata'")


class TestsFlextInfraRopeLoggingContracts:
    """Preserve logger identity, emission contracts and CLI diagnostic effects."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("declaration", "factory"),
        [
            ("from logging import getLogger as acquire", "acquire"),
            ("import logging as diagnostics", "diagnostics.getLogger"),
            ("from structlog import get_logger as acquire", "acquire"),
            ("import structlog as diagnostics", "diagnostics.get_logger"),
        ],
    )
    def test_logging_factory_identity_imports_and_real_printf(
        rope_contract_consumer: tuple[p.Infra.RopeWorkspaceDsl, t.Infra.RopeSourcePath],
        declaration: str,
        factory: str,
    ) -> None:
        """Native aliases migrate once, complete imports and emit through Core."""
        workspace, path = rope_contract_consumer
        source = (
            f"{declaration}\n"
            "names = []\n"
            "def module_name():\n"
            "    names.append('evaluated')\n"
            "    return 'contract.consumer'\n"
            f"logger = {factory}(module_name())\n"
            "logger.info('worker %s', 'ready')\n"
            "logger.debug('filtered %s %s', 'one argument')\n"
            "evidence = tuple(names)\n"
        )
        path.write_text(source, encoding=c.DEFAULT_ENCODING)
        edits = tm.ok(
            u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.CONTRACT_NORMALIZATION,
                rope_workspace=workspace,
                sources={path: source},
            )
        )
        tm.that(len(edits), eq=1)
        updated = edits[0].updated_source
        tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=source)
        path.write_text(updated, encoding=c.DEFAULT_ENCODING)
        stream = StringIO()
        original_settings, original_options = u.logging_settings(), u.logging_options()
        handler = u.create_logging_handler(stream=stream)
        try:
            selected = u.resolve_logging_settings(
                runtime_settings=original_settings,
                log_level="INFO",
                debug=False,
                trace=False,
            )
            u.configure_structlog(
                settings=m.StructlogOptions(handlers=(handler,), async_logging=False),
                runtime_settings=selected,
            )
            namespace = runpy.run_path(str(path))
            tm.that(namespace["evidence"], eq=("evaluated",))
            tm.that(stream.getvalue(), contains="worker ready")
            tm.fail("filtered" in stream.getvalue())
        finally:
            u.configure_structlog(
                settings=original_options, runtime_settings=original_settings
            )
            handler.close()
        tm.that(
            tm.ok(
                u.Infra.plan_semantic_cutover(
                    c.Infra.SemanticCutoverPhase.CONTRACT_NORMALIZATION,
                    rope_workspace=workspace,
                    sources={path: updated},
                )
            ),
            empty=True,
        )
        # The retired native factory import had a real use before this cut.
        # No wholesale unused-import sweep is part of the contract planner.
        tm.fail(declaration in updated)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "source",
        [
            (
                "import logging\n"
                "def configure():\n"
                "    logger = logging.getLogger('thirdparty')\n"
                "    logger.addHandler(logging.NullHandler())\n"
                "    return logger\n"
            ),
            (
                "from logging import getLogger\n"
                "__all__ = ['logger']\n"
                "logger = getLogger(__name__)\n"
                "logger.info('exported interface')\n"
            ),
            (
                "from logging import getLogger\n"
                "logger = getLogger(__name__)\n"
                "def inject(logger):\n"
                "    return logger\n"
                "injected = inject(logger)\n"
            ),
            (
                "from logging import getLogger\n"
                "logger = getLogger(__name__)\n"
                "alias = logger\n"
                "alias.info('escaped alias')\n"
            ),
            (
                "import logging\n"
                "logger = logging.getLogger()\n"
                "logger.info('native root logger')\n"
            ),
            (
                "import logging\n"
                "logger = logging.getLogger(None)\n"
                "logger.info('explicit native root logger')\n"
            ),
            (
                "import logging\n"
                "class Service:\n"
                "    logger = logging.getLogger(__name__)\n"
                "    def run(self):\n"
                "        self.logger.info('service interface')\n"
            ),
            (
                "import logging\n"
                "def run(logging):\n"
                "    logger = logging.getLogger(__name__)\n"
                "    logger.info('parameter is not the module')\n"
            ),
            (
                "import structlog\n"
                "def run(structlog):\n"
                "    return structlog.get_logger()\n"
                "HELP = 'structlog.get_logger() and logging.getLogger(__name__)'\n"
            ),
            (
                "from structlog import get_logger as acquire\n"
                "def run(__name__):\n"
                "    return acquire()\n"
            ),
        ],
        ids=[
            "handler-setup",
            "export",
            "di-escape",
            "assigned-alias",
            "root-logger",
            "none-root-logger",
            "service-interface",
            "stdlib-shadow",
            "structlog-shadow-and-prose",
            "implicit-module-name-shadow",
        ],
    )
    def test_logging_factory_preserves_unproven_native_interfaces(
        rope_contract_consumer: tuple[p.Infra.RopeWorkspaceDsl, t.Infra.RopeSourcePath],
        source: str,
    ) -> None:
        """Unrelated symbols and richer native interfaces are never guessed."""
        workspace, path = rope_contract_consumer
        path.write_text(source, encoding=c.DEFAULT_ENCODING)
        edits = tm.ok(
            u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.CONTRACT_NORMALIZATION,
                rope_workspace=workspace,
                sources={path: source},
            )
        )
        tm.that(edits, empty=True)
        tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=source)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "emission",
        [
            "logger.log(logging.WARNING, 'numeric contract')",
            "logger.warn('deprecated native alias')",
            "logger.exception('implicit exception state is not proven')",
            "logger.info('event', extra={'native': 'context'})",
            "logger.info('event', stack_info=True)",
            "logger.info('event', stacklevel=2)",
            "logger.info(msg='keyword native message')",
            "logger.info(42)",
        ],
    )
    def test_logging_factory_blocks_unproven_emission_signatures_before_effects(
        rope_contract_consumer: tuple[p.Infra.RopeWorkspaceDsl, t.Infra.RopeSourcePath],
        emission: str,
    ) -> None:
        """A method name alone never proves printf, context or level equivalence."""
        workspace, path = rope_contract_consumer
        source = (
            "import logging\n"
            "logger = logging.getLogger('contract.arguments')\n"
            f"{emission}\n"
        )
        path.write_text(source, encoding=c.DEFAULT_ENCODING)
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match=r"unproven native logging|proven string message"
        ):
            u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.CONTRACT_NORMALIZATION,
                rope_workspace=workspace,
                sources={path: source},
            )
        tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=source)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "factory_arguments", ["'contract.bound'", ""]
    )
    def test_structlog_bound_context_and_stdout_are_not_collapsed(
        rope_contract_consumer: tuple[p.Infra.RopeWorkspaceDsl, t.Infra.RopeSourcePath],
        factory_arguments: str,
    ) -> None:
        """Only the native factory changes; bound context and output stay authored."""
        workspace, path = rope_contract_consumer
        source = (
            "from structlog import get_logger as acquire\n"
            "from io import StringIO\n"
            "from contextlib import redirect_stdout\n"
            f"logger = acquire({factory_arguments}).bind(component='receiver')\n"
            "output = StringIO()\n"
            "with redirect_stdout(output):\n"
            "    print('result')\n"
            "logger.info('bound %s', 'event')\n"
            "HELP = 'acquire(\"contract.bound\") is prose'\n"
            "evidence = (output.getvalue(), HELP)\n"
        )
        path.write_text(source, encoding=c.DEFAULT_ENCODING)
        edits = tm.ok(
            u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.CONTRACT_NORMALIZATION,
                rope_workspace=workspace,
                sources={path: source},
            )
        )
        tm.that(len(edits), eq=1)
        updated = edits[0].updated_source
        tm.that(updated, contains=".bind(component='receiver')")
        tm.that(updated, contains="logger.info('bound %s', 'event')")
        tm.that(updated, contains="print('result')")
        tm.that(updated, contains="HELP = 'acquire(\"contract.bound\") is prose'")
        path.write_text(updated, encoding=c.DEFAULT_ENCODING)
        stream = StringIO()
        original_settings, original_options = u.logging_settings(), u.logging_options()
        handler = u.create_logging_handler(stream=stream)
        try:
            u.configure_structlog(
                settings=m.StructlogOptions(handlers=(handler,), async_logging=False),
                runtime_settings=u.resolve_logging_settings(
                    runtime_settings=original_settings, log_level="INFO", debug=False
                ),
            )
            namespace = runpy.run_path(str(path))
            tm.that(
                namespace["evidence"],
                eq=("result\n", 'acquire("contract.bound") is prose'),
            )
            tm.that(stream.getvalue(), contains="bound event")
            tm.that(stream.getvalue(), contains="receiver")
        finally:
            u.configure_structlog(
                settings=original_options, runtime_settings=original_settings
            )
            handler.close()

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "implementation", ["_native_logging", "moved_logging"]
    )
    def test_factory_contract_keeps_only_the_native_backend_unrewritten(
        rope_contract_consumer: tuple[p.Infra.RopeWorkspaceDsl, t.Infra.RopeSourcePath],
        implementation: str,
    ) -> None:
        """A constructor's native factory survives; an importing consumer does not."""
        workspace, path = rope_contract_consumer
        package = path.parent
        namespace = package.name
        backend_path = package / "_logging_backend.py"
        backend = (
            "import structlog\n"
            "class NativeBackend:\n"
            "    def create(self, name):\n"
            "        return structlog.get_logger('native.backend')\n"
        )
        (package / f"{implementation}.py").write_text(
            "from ._logging_backend import NativeBackend\n"
            "class Logging:\n"
            "    @staticmethod\n"
            "    def fetch(name):\n"
            "        return NativeBackend().create(name)\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (package / "logging_api.py").write_text(
            f"from .{implementation} import Logging as Utilities\n",
            encoding=c.DEFAULT_ENCODING,
        )
        backend_path.write_text(backend, encoding=c.DEFAULT_ENCODING)
        consumer = (
            "from structlog import get_logger as acquire\n"
            "from .logging_api import Utilities\n"
            "logger = acquire('consumer.backend')\n"
            "logger.info('consumer event')\n"
        )
        path.write_text(consumer, encoding=c.DEFAULT_ENCODING)
        rules = tuple(
            m.Infra.RopeContractRule.model_validate(
                rule, from_attributes=True
            ).model_copy(
                update={
                    "implementation_owner": (
                        f"{namespace}.logging_api",
                        "Utilities.fetch",
                    )
                }
            )
            for rule in u.Infra.declared_contract_rules(workspace.repository_root)
            if rule.implementation_owner is not None
        )
        edits = tm.ok(
            u.Infra.plan_contract_rules(
                workspace, {backend_path: backend, path: consumer}, rules
            )
        )
        tm.that(tuple(edit.file_path for edit in edits), eq=(path,))
        tm.that(backend_path.read_text(encoding=c.DEFAULT_ENCODING), eq=backend)
        tm.that(edits[0].updated_source, contains="u.fetch_logger('consumer.backend')")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_logging_factory_keeps_live_imports_and_a_richer_utilities_facade(
        rope_contract_consumer: tuple[p.Infra.RopeWorkspaceDsl, t.Infra.RopeSourcePath],
    ) -> None:
        """Retire only the disappeared factory use, not a live alias or CLI facade."""
        workspace, path = rope_contract_consumer
        source = (
            "from flext_cli import u\n"
            "import logging as diagnostics\n"
            "from logging import getLogger as acquire\n"
            "level = diagnostics.WARNING\n"
            "logger = acquire('contract.imports')\n"
            "logger.info('retained %s', level)\n"
            "evidence = u.Cli.env_read("
            "'consumer_key', {'consumer_key': 'value'}).unwrap()\n"
        )
        path.write_text(source, encoding=c.DEFAULT_ENCODING)
        edits = tm.ok(
            u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.CONTRACT_NORMALIZATION,
                rope_workspace=workspace,
                sources={path: source},
            )
        )
        tm.that(len(edits), eq=1)
        updated = edits[0].updated_source
        tm.that(updated, contains="from flext_cli import u")
        tm.that(updated, contains="import logging as diagnostics")
        tm.fail("from logging import getLogger" in updated)
        tm.fail("from flext_core import u" in updated)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_logging_factory_refuses_a_shadowed_destination(
        rope_contract_consumer: tuple[p.Infra.RopeWorkspaceDsl, t.Infra.RopeSourcePath],
    ) -> None:
        """A correct source identity cannot overwrite an authored u binding."""
        workspace, path = rope_contract_consumer
        source = (
            "from logging import getLogger\n"
            "u = 'authored consumer binding'\n"
            "logger = getLogger('contract.shadow')\n"
            "logger.info('authored %s', u)\n"
        )
        path.write_text(source, encoding=c.DEFAULT_ENCODING)
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match=r"destination u.fetch_logger is shadowed"
        ):
            u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.CONTRACT_NORMALIZATION,
                rope_workspace=workspace,
                sources={path: source},
            )
        tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=source)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("literal", [True, False])
    def test_cli_result_error_retires_only_literal_verbose_flags(
        rope_contract_consumer: tuple[p.Infra.RopeWorkspaceDsl, t.Infra.RopeSourcePath],
        *,
        literal: bool,
    ) -> None:
        """Keep native receiver and argument evaluation when removing a flag."""
        workspace, path = rope_contract_consumer
        source = (
            "from flext_cli import u as cli\n"
            "from flext_core import r\n"
            "calls = []\n"
            "def result():\n"
            "    calls.append('result')\n"
            "    return r.fail('command error')\n"
            "def unrelated(emit):\n"
            f"    emit(result(), verbose={literal})\n"
            "def report():\n"
            f"    cli.Cli.commands_emit_result_error(result(), verbose={literal})\n"
            "report()\n"
            "evidence = tuple(calls)\n"
        )
        path.write_text(source, encoding=c.DEFAULT_ENCODING)
        edits = tm.ok(
            u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.CONTRACT_NORMALIZATION,
                rope_workspace=workspace,
                sources={path: source},
            )
        )
        tm.that(len(edits), eq=1)
        updated = edits[0].updated_source
        tm.that(updated, contains="cli.Cli.commands_emit_result_error(result())")
        tm.that(updated, contains=f"emit(result(), verbose={literal})")
        tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=source)
        path.write_text(updated, encoding=c.DEFAULT_ENCODING)
        stream = StringIO()
        original_settings, original_options = u.logging_settings(), u.logging_options()
        handler = u.create_logging_handler(stream=stream)
        try:
            u.configure_structlog(
                settings=m.StructlogOptions(handlers=(handler,), async_logging=False),
                runtime_settings=original_settings,
            )
            with redirect_stderr(stream):
                namespace = runpy.run_path(str(path))
            tm.that(namespace["evidence"], eq=("result",))
            tm.that(stream.getvalue(), contains="command error")
        finally:
            u.configure_structlog(
                settings=original_options, runtime_settings=original_settings
            )
            handler.close()
        tm.that(
            tm.ok(
                u.Infra.plan_semantic_cutover(
                    c.Infra.SemanticCutoverPhase.CONTRACT_NORMALIZATION,
                    rope_workspace=workspace,
                    sources={path: updated},
                )
            ),
            empty=True,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "expression", ["detail()", "settings.verbose", "verbose"]
    )
    def test_cli_result_error_never_discards_authored_argument_evaluation(
        rope_contract_consumer: tuple[p.Infra.RopeWorkspaceDsl, t.Infra.RopeSourcePath],
        expression: str,
    ) -> None:
        """Keep call, property and name lookup effects or fail before publication."""
        workspace, path = rope_contract_consumer
        source = (
            "from flext_cli import u as cli\n"
            "def report(result, settings, verbose, detail):\n"
            f"    cli.Cli.commands_emit_result_error(result, verbose={expression})\n"
        )
        path.write_text(source, encoding=c.DEFAULT_ENCODING)
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="cannot discard authored evaluation of verbose"
        ):
            u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.CONTRACT_NORMALIZATION,
                rope_workspace=workspace,
                sources={path: source},
            )
        tm.that(path.read_text(encoding=c.DEFAULT_ENCODING), eq=source)


class TestsFlextInfraRopeExportRetirement:
    """Retire one runtime alias export through its native source region."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("source", "expected"),
        [
            (
                "__all__ = ['u']; side_effect()\n",
                "__all__: list[str] = []; side_effect()\n",
            ),
            (
                "side_effect(); __all__ = ['u']\n",
                "side_effect(); __all__: list[str] = []\n",
            ),
        ],
    )
    def test_export_retirement_keeps_statements_sharing_its_line(
        source: str,
        expected: str,
        tmp_path: Path,
    ) -> None:
        """The region writer replaces only the export; shared effects survive."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        path = package / "exports.py"
        path.write_text(source, encoding="utf-8")
        with u.Infra.facade_source_project(root) as (project, _sources):
            module = u.Infra.require_source_module(
                project.get_pymodule(
                    project.get_resource(path.relative_to(root).as_posix())
                )
            )
            tm.that(u.Infra.remove_runtime_alias_export(module, alias="u"), eq=expected)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "source",
        [
            "PUBLIC = __all__ = ['u']\n",
            "__all__ = ['u']\n__all__ += ['kept']\n",
        ],
    )
    def test_export_retirement_refuses_chained_and_augmented_targets(
        source: str,
        tmp_path: Path,
    ) -> None:
        """The owned writer cannot discard another public binding."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        path = package / "exports.py"
        path.write_text(source, encoding="utf-8")
        with u.Infra.facade_source_project(root) as (project, _sources):
            module = u.Infra.require_source_module(
                project.get_pymodule(
                    project.get_resource(path.relative_to(root).as_posix())
                )
            )
            with flext_infra.FlextInfraTestRunner.nodes.raises(
                ValueError, match=r"__all__|exports"
            ):
                u.Infra.remove_runtime_alias_export(module, alias="u")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_export_retirement_keeps_an_explicit_empty_literal(tmp_path: Path) -> None:
        """Empty literal exports stay explicit, so unrelated statements stay intact."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        path = package / "exports.py"
        path.write_text("kept = 'kept'\n__all__ = ['u']\n", encoding="utf-8")
        with u.Infra.facade_source_project(root) as (project, _sources):
            module = u.Infra.require_source_module(
                project.get_pymodule(
                    project.get_resource(path.relative_to(root).as_posix())
                )
            )
            updated = u.Infra.remove_runtime_alias_export(module, alias="u")
        path.write_text(updated, encoding="utf-8")
        namespace = runpy.run_path(str(path))
        tm.that(namespace["__all__"], empty=True)
        tm.that(namespace["kept"], eq="kept")
