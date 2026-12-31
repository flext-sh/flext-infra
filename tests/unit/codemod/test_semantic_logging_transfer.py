"""Logging ownership transfer evidence for staged semantic cutovers.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING

from tests import (
    FlextInfraCodemodSemanticApply,
    FlextInfraTestRunner,
    c,
    infra,
    m,
    r,
    t,
    tm,
    u,
)

pytestmark = FlextInfraTestRunner.nodes.mark.slow

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from tests import p


class TestsFlextInfraSemanticLoggingTransfer:
    """Native receivers, old owners and generated exports cut over together."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "case",
        [
            "complete",
            "marker",
            "dynamic",
            "member-alias",
            "signature",
            "external",
            "unused-import",
            "module-marker",
            "opaque",
            "source-drift",
            "call-carrier",
            "subscript-carrier",
            "shared-export-line",
            "chained-exports",
            "mixed-exports",
        ],
    )
    def test_logging_ownership_transfer_uses_the_real_mod_publication_group(
        tmp_path: t.Infra.RopeSourcePath, case: str
    ) -> None:
        """Native receivers, old owners and generated exports cut over together."""
        root, package = (
            TestsFlextInfraSemanticLoggingTransfer._prepare_logging_transfer(
                tmp_path, case
            )
        )
        tm.ok(u.Tests.provision_python_project_environment(root))
        legacy = package / "services" / "logging_integration.py"
        original = {
            path: path.read_bytes()
            for path in (
                legacy,
                package / "_utilities" / "domains.py",
                package / c.Infra.API_PY,
                package / "logging_consumer.py",
                root / c.Infra.CODEMOD_ROPE_CONTRACTS_RELPATH,
            )
        }
        if case == "source-drift":
            original[legacy] += b"# concurrent edit\n"
            with infra.rope_workspace(root) as workspace:
                tm.fail(
                    FlextInfraCodemodSemanticApply.apply(
                        root,
                        workspace,
                        workspace_factory=TestsFlextInfraSemanticLoggingTransfer._drifting_workspaces(
                            root, legacy, original[legacy]
                        ),
                    ),
                    has=legacy.name,
                )
        elif case != "complete":
            messages = {
                "marker": "marker/dynamic",
                "dynamic": "marker/dynamic",
                "member-alias": "surviving native usage",
                "signature": "callable signature",
                "external": "outside its project|external library",
                "unused-import": "surviving imported alias",
                "module-marker": "surviving module usage",
                "opaque": "unproven transferred receiver",
                "call-carrier": "marker/dynamic",
                "subscript-carrier": "marker/dynamic",
                "shared-export-line": "unsupported module statements",
                "chained-exports": "requires a single owned assignment target",
                "mixed-exports": "invalid __all__",
            }
            with infra.rope_workspace(root) as workspace:
                apply = partial(
                    FlextInfraCodemodSemanticApply.apply,
                    root,
                    workspace,
                    workspace_factory=infra.rope_workspace,
                )
                if case in {"shared-export-line", "chained-exports"}:
                    # Class nesting plans first and refuses the module statement.
                    tm.fail(apply(), has=messages[case])
                else:
                    with FlextInfraTestRunner.nodes.raises(
                        ValueError, match=messages[case]
                    ):
                        apply()
        else:
            TestsFlextInfraSemanticLoggingTransfer._publish_logging_transfer(
                root, package
            )
            return
        for path, contents in original.items():
            tm.that(path.read_bytes(), eq=contents)

    @staticmethod
    def _prepare_logging_transfer(
        tmp_path: t.Infra.RopeSourcePath, case: str
    ) -> tuple[Path, Path]:
        """Prepare real source owners and their generated publication baseline.

        Returns:
            The workspace root and declared package directory.

        """
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        layout = u.Infra.layout(root)
        if layout is None:
            FlextInfraTestRunner.nodes.fail(
                "logging fixture must have a declared package layout"
            )
        namespace, owner = layout.package_name, layout.class_stem
        domain = u.derive_class_stem(u.Infra.package_alias(package_name=namespace))
        TestsFlextInfraSemanticLoggingTransfer._write_logging_sources(
            package, namespace, owner, domain, case
        )
        TestsFlextInfraSemanticLoggingTransfer._write_logging_recipe(
            root, namespace, owner, domain, case
        )
        facade = package / c.Infra.UTILITIES_PY
        facade.write_text(
            '"""Utility facade.\n\n'
            "Copyright (c) 2026 FLEXT Team. All rights reserved.\n"
            'SPDX-License-Identifier: MIT\n"""\n\n'
            "from __future__ import annotations\n\n\n"
            f"class {owner}Utilities:\n"
            '    """Compose the utility domains."""\n\n'
            f"    class {domain}:\n"
            '        """Own the project domain."""\n\n\n'
            f"u = {owner}Utilities\n\n"
            f'__all__ = ["{owner}Utilities", "u"]\n',
            encoding=c.DEFAULT_ENCODING,
        )
        u.Tests.commit_git_changes(root, "Declare logging transfer sources")
        # Match the adapter worker's SOURCE-PREP without deleting legacy sources.
        tm.ok(u.Tests.materialize_lazy_init(u.Tests.create_lazy_init_service(root)))
        projection = u.Infra.render_utility_facade(package)
        if projection is None:
            FlextInfraTestRunner.nodes.fail(
                "the logging utility owner must have a native facade projection"
            )
        rendered = tm.ok(projection)
        before = tm.ok(u.Cli.atomic_read_binary_file_state(facade, required=True))
        tm.ok(
            u.Tests.materialize_codegen_plans(
                r.ok((
                    m.Infra.CodegenFilePlan(
                        project=root,
                        path=facade,
                        before=before,
                        desired_content=rendered.encode(c.DEFAULT_ENCODING),
                        desired_mode=before.mode,
                    ),
                ))
            )
        )
        tm.ok(u.Tests.materialize_lazy_init(u.Tests.create_lazy_init_service(root)))
        if case in {"shared-export-line", "chained-exports", "mixed-exports"}:
            legacy = package / "services" / "logging_integration.py"
            legacy_name = f"{owner}Logging"
            unsafe_exports = (
                f"__all__ = [{legacy_name!r}]; side_effect()\n"
                if case == "shared-export-line"
                else (
                    f"PUBLIC = __all__ = [{legacy_name!r}]\n"
                    if case == "chained-exports"
                    else f"__all__ = [{legacy_name!r}, side_effect()]\n"
                )
            )
            legacy.write_text(
                legacy.read_text(encoding=c.DEFAULT_ENCODING).replace(
                    f'__all__ = ["{legacy_name}"]\n', unsafe_exports
                ),
                encoding=c.DEFAULT_ENCODING,
            )
        return root, package

    @staticmethod
    def _write_logging_sources(
        package: Path, namespace: str, owner: str, domain: str, case: str
    ) -> None:
        """Write the legacy owner, native provider and consumer counterexample."""
        legacy_name, utility_name = f"{owner}Logging", f"{owner}UtilitiesDomains"
        legacy = package / "services" / "logging_integration.py"
        provider = package / "_utilities" / "domains.py"
        api = package / c.Infra.API_PY
        consumer = package / "logging_consumer.py"
        for directory in (legacy.parent, provider.parent):
            directory.mkdir(parents=True, exist_ok=True)
        header = (
            "\n\nCopyright (c) 2026 FLEXT Team. All rights reserved.\n"
            'SPDX-License-Identifier: MIT\n"""\n\n'
            "from __future__ import annotations\n\n"
        )
        legacy.write_text(
            f'"""Legacy logging owner.{header}\n'
            f"class {legacy_name}:\n"
            '    """Own the logging stage before its transfer."""\n\n'
            "    class ContextStage:\n"
            '        """Return each event unchanged."""\n\n'
            "        def __call__(self, event: str) -> str:\n"
            '            """Return the event."""\n'
            "            return event\n\n\n"
            f'__all__ = ["{legacy_name}"]\n',
            encoding=c.DEFAULT_ENCODING,
        )
        api.write_text(
            f'"""Public API.{header}'
            f"from {namespace}.services.logging_integration import {legacy_name}\n\n\n"
            f"class {owner}({legacy_name}):\n"
            '    """Compose the legacy logging owner."""\n\n'
            "    @staticmethod\n"
            "    def compose_logging(value: str, *, enabled: bool = True) "
            "-> tuple[str, bool]:\n"
            '        """Return the configured pair."""\n'
            "        return value, enabled\n\n"
            "    @staticmethod\n"
            "    def unrelated() -> str:\n"
            '        """Return the value of another domain."""\n'
            '        return "other-domain"\n\n\n'
            f'__all__ = ["{owner}"]\n',
            encoding=c.DEFAULT_ENCODING,
        )
        default = "False" if case == "signature" else "True"
        provider.write_text(
            f'"""Logging utilities.{header}'
            "from typing import TYPE_CHECKING\n\n"
            "if TYPE_CHECKING:\n"
            "    from flext_core import p\n\n\n"
            f"class {utility_name}:\n"
            '    """Own the logging stage after its transfer."""\n\n'
            "    class ContextStage:\n"
            '        """Return each event unchanged for one context."""\n\n'
            "        def __init__(self, *, context: p.AttributeProbe) -> None:\n"
            '            """Keep the context."""\n'
            "            self._context = context\n\n"
            "        def __call__(self, event: str) -> str:\n"
            '            """Return the event."""\n'
            "            return event\n\n"
            "    @staticmethod\n"
            f"    def compose_logging(value: str, *, enabled: bool = {default}) "
            "-> tuple[str, bool]:\n"
            '        """Return the configured pair."""\n'
            "        return value, enabled\n\n\n"
            f'__all__ = ["{utility_name}"]\n',
            encoding=c.DEFAULT_ENCODING,
        )
        suffix = {
            "complete": "",
            "marker": "marker = hasattr(Api, 'compose_logging')\n",
            "dynamic": "selected = 'ContextStage'\nmarker = getattr(Api, selected)\n",
            "member-alias": "marker = Api.ContextStage\n",
            "signature": "",
            "external": "",
            "unused-import": (
                f"from {namespace}.services.logging_integration "
                f"import {legacy_name} as Spare\n"
            ),
            "module-marker": (
                f"import {namespace}.services.logging_integration as legacy_module\n"
                "marker = legacy_module.__name__\n"
            ),
            "opaque": (
                "def unknown_owner(candidate):\n    return candidate.ContextStage()\n"
            ),
            "source-drift": "",
            "call-carrier": "marker = getattr(Api(), 'ContextStage')\n",
            "subscript-carrier": "marker = getattr((Api,)[0], 'compose_logging')\n",
            "shared-export-line": "",
            "chained-exports": "",
            "mixed-exports": "",
        }[case]
        consumer.write_text(
            f'"""Logging consumer.{header}'
            f"from {namespace} import u\n"
            f"from {namespace}.api import {owner} as Api\n\n\n"
            "class Unrelated:\n"
            '    """Own a homonym of the transferred method."""\n\n'
            "    @staticmethod\n"
            "    def compose_logging(value: str) -> str:\n"
            '        """Return the value."""\n'
            "        return value\n\n"
            "    @staticmethod\n"
            "    def shadow() -> str:\n"
            '        """Return the homonym result."""\n'
            '        return Unrelated.compose_logging("unrelated")\n\n\n'
            "instance = Api()\n"
            f"direct = u.{domain}.ContextStage(context=Api())\n"
            "configure = Api.compose_logging\n"
            "evidence: tuple[str, tuple[str, bool]] = (\n"
            '    instance.ContextStage()("event"),\n'
            '    configure("configured"),\n'
            ")\n\n\n"
            'HELP = "compose_logging and ContextStage are documentation"\n' + suffix,
            encoding=c.DEFAULT_ENCODING,
        )

    @staticmethod
    def _write_logging_recipe(
        root: Path, namespace: str, owner: str, domain: str, case: str
    ) -> None:
        """Declare the paired native context and compose ownership transfers."""
        legacy_name, utility_name = f"{owner}Logging", f"{owner}UtilitiesDomains"
        recipe = root / c.Infra.CODEMOD_ROPE_CONTRACTS_RELPATH
        recipe.parent.mkdir(parents=True, exist_ok=True)
        context_owner = (
            ("logging", "getLogger")
            if case == "external"
            else (
                f"{namespace}.services.logging_integration",
                f"{legacy_name}.ContextStage",
            )
        )
        rules = m.Infra.RopeContractRules(
            rules=(
                m.Infra.RopeContractRule(
                    id="logging-context-owner",
                    pattern="${receiver}.ContextStage()",
                    goal=f"u.{domain}.ContextStage(context=${{receiver}})",
                    arguments={"receiver": f"name={namespace}.api.{owner}"},
                    imports={"u": f"from {namespace} import u"},
                    bindings={
                        f"u.{domain}.ContextStage": (
                            f"{namespace}._utilities.domains.{utility_name}.ContextStage"
                        )
                    },
                    ownership_transfer=context_owner,
                ),
                m.Infra.RopeContractRule(
                    id="logging-compose-owner",
                    pattern="${receiver}.compose_logging",
                    goal=f"u.{domain}.compose_logging",
                    arguments={"receiver": f"name={namespace}.api.{owner}"},
                    imports={"u": f"from {namespace} import u"},
                    bindings={
                        f"u.{domain}.compose_logging": (
                            f"{namespace}._utilities.domains.{utility_name}.compose_logging"
                        )
                    },
                    ownership_transfer=(f"{namespace}.api", f"{owner}.compose_logging"),
                ),
            )
        )
        tm.ok(u.Cli.yaml_dump(recipe, rules.model_dump(mode="json")))

    @staticmethod
    def _drifting_workspaces(
        root: Path, legacy: Path, drifted: bytes
    ) -> Callable[[Path, Path | None], p.Infra.RopeWorkspaceDsl]:
        """Return a validator factory that rewrites a planned source meanwhile.

        Returns:
            The factory whose first staged validation races the live source.

        """
        checked = u.Tests.checked_rope_workspaces(root)

        def open_drifting(
            view: Path, structural_root: Path | None = None
        ) -> p.Infra.RopeWorkspaceDsl:
            legacy.write_bytes(drifted)
            return checked(view, structural_root)

        return open_drifting

    @staticmethod
    def _publish_logging_transfer(
        root: Path,
        package: Path,
    ) -> None:
        """Share native source facts, then prove publication and consumer behavior."""
        legacy = package / "services" / "logging_integration.py"
        provider = package / "_utilities" / "domains.py"
        api = package / c.Infra.API_PY
        consumer = package / "logging_consumer.py"
        service_init = legacy.parent / c.Infra.INIT_PY
        layout = tm.not_none(u.Infra.layout(root))
        namespace, owner = layout.package_name, layout.class_stem
        legacy_name = f"{owner}Logging"
        with infra.rope_workspace(root) as workspace:
            inventory = FlextInfraCodemodSemanticApply.source_inventory(
                root, source_project=workspace.rope_project
            )
            transferred = tm.ok(
                u.Infra.plan_semantic_cutover(
                    c.Infra.SemanticCutoverPhase.CONTRACT_NORMALIZATION,
                    rope_workspace=workspace,
                    sources=inventory,
                )
            )
            tm.that({edit.file_path for edit in transferred}, lacks=provider)
            composed = tm.ok(
                FlextInfraCodemodSemanticApply.plan_semantic_edits(
                    root, workspace, inventory
                )
            )
            tm.that({edit.file_path for edit in composed}, has=[api, consumer])
            tm.that(
                {edit.file_path for edit in composed if edit.retire_file},
                eq={legacy},
            )
            tm.ok(
                FlextInfraCodemodSemanticApply.apply(
                    root,
                    workspace,
                    workspace_factory=u.Tests.checked_rope_workspaces(root),
                )
            )
        tm.fail(legacy.exists())
        tm.that(
            "def compose_logging" in api.read_text(encoding=c.DEFAULT_ENCODING),
            eq=False,
        )
        tm.fail(legacy_name in api.read_text(encoding=c.DEFAULT_ENCODING))
        if service_init.exists():
            tm.that(
                legacy_name in service_init.read_text(encoding=c.DEFAULT_ENCODING),
                eq=False,
            )
        tm.that(
            consumer.read_text(encoding=c.DEFAULT_ENCODING),
            has="compose_logging and ContextStage are documentation",
        )
        with infra.rope_workspace(root) as workspace:
            changed_again = tm.ok(
                FlextInfraCodemodSemanticApply.apply(
                    root,
                    workspace,
                    workspace_factory=u.Tests.checked_rope_workspaces(root),
                )
            )
        tm.fail(changed_again)
        TestsFlextInfraSemanticLoggingTransfer._verify_logging_consumer(
            root, namespace, owner
        )
        tm.fail(legacy.exists())

    @staticmethod
    def _verify_logging_consumer(root: Path, namespace: str, owner: str) -> None:
        """Execute the published consumer and detect surviving legacy owners."""
        probe = root / "verify_logging_cutover.py"
        probe.write_text(
            f"from {namespace}.api import {owner} as API\n"
            f"from {namespace}.logging_consumer import Unrelated\n"
            "if Unrelated.evidence != ('event', ('configured', True)):\n"
            "    raise RuntimeError('logging consumer changed behavior')\n"
            "if Unrelated.shadow() != 'unrelated':\n"
            "    raise RuntimeError('logging consumer changed behavior')\n"
            "if API().unrelated() != 'other-domain':\n"
            "    raise RuntimeError('an unrelated domain changed')\n"
            "if hasattr(API, 'ContextStage') or hasattr(API, 'compose_logging'):\n"
            "    raise RuntimeError("
            "'old logging owners remain as compatibility stubs')\n",
            encoding=c.DEFAULT_ENCODING,
        )
        outcome = tm.ok(
            u.Cli.run(
                (str(u.Infra.runtime_python(root)), str(probe)),
                m.Cli.RunRequest(check=False, cwd=root),
            )
        )
        tm.that(u.Cli.process_succeeded(outcome.outcome), eq=True, msg=outcome.stderr)
