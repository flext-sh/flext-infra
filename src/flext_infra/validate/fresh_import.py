"""Verify published exports and real entrypoints in fresh child processes.

The ``fresh-import`` check gate runs this guard in the checkout's provisioned
runtime. Each entrypoint loads before any package smoke so cached imports cannot hide
consumer-order defects. Imported workspace modules must belong to this checkout.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from collections import defaultdict
from collections.abc import Iterable, Mapping, MutableMapping, MutableSequence, Sequence
from importlib.metadata import EntryPoint
from inspect import getsource
from pathlib import Path
from textwrap import dedent, indent
from types import ModuleType
from typing import Annotated, cast, override

from pydantic.warnings import UnsupportedFieldAttributeWarning
from typing_extensions import TypeForm

from flext_infra import c, config, m, p, r, s, settings, t, u
from flext_infra.workspace import FlextInfraWorkspaceEnvironment


class FlextInfraValidateFreshImport(s[bool]):
    """Verify consumers and publication contracts without inherited import state."""

    packages: Annotated[
        Sequence[str],
        m.Field(description="Packages to validate in fresh subprocesses"),
    ] = (c.Infra.PKG_CORE_UNDERSCORE, "flext_infra", "flext_tests")
    runtime_root: Annotated[
        Path | None,
        m.Field(
            description=(
                "Declared runtime root whose environment runs the probes; "
                "undeclared, the target checkout's own environment"
            ),
        ),
    ] = m.Field(default_factory=lambda: settings.fetch_global().Infra.runtime_root)

    def build_report(
        self,
        packages: Sequence[str] = (),
        *,
        publications: Sequence[p.Infra.LazyInitPlan] = (),
        repository_roots: Sequence[Path] = (),
    ) -> p.Result[p.Infra.ValidationReport]:
        """Validate complete publications, stopping at the first causal failure.

        Returns:
            The resulting ``p.Result[p.Infra.ValidationReport]``.

        """
        layouts_result = self._project_layouts(repository_roots)
        if layouts_result.failure:
            return r[p.Infra.ValidationReport].from_failure(layouts_result)
        layouts = layouts_result.value
        origins = self._origins(layouts)
        declared = self._budget_exceptions(repository_roots)
        if declared.failure:
            return r[p.Infra.ValidationReport].from_failure(declared)
        limits = declared.value
        probes: MutableSequence[p.Infra.FreshImportProbe] = []
        for layout in layouts:
            built = self._layout_probes(layout, origins, publications, limits)
            if built.failure:
                return r[p.Infra.ValidationReport].from_failure(built)
            probes.extend(built.value)
        packaged = self._package_probes(packages, origins, limits)
        if packaged.failure:
            return r[p.Infra.ValidationReport].from_failure(packaged)
        probes.extend(packaged.value)
        if not probes:
            return r[p.Infra.ValidationReport].ok(
                m.Infra.ValidationReport(
                    passed=True,
                    violations=(),
                    summary="0 fresh-import probe(s) passed",
                ),
            )
        return self._execute_probes(probes, layouts, limits)

    def _budget_exceptions(
        self, repository_roots: Sequence[Path]
    ) -> p.Result[Mapping[str, Mapping[str, int]]]:
        """Collect the authorized limits that every validated repository declares.

        A root that the run does not validate keeps its exceptions to itself: no
        probe measures its surfaces, so they would be refused as unknown.

        Returns:
            The limit of each library, by the surface that may load it.

        """
        limits: MutableMapping[str, dict[str, int]] = defaultdict(dict)
        for root in dict.fromkeys(repository_roots or (self.repository_root,)):
            policy = u.Infra.load_codegen_inputs(root)
            if policy.failure:
                return r[Mapping[str, Mapping[str, int]]].from_failure(policy)
            for allowed in policy.value.spec.fresh_import_budget_exceptions:
                limits[allowed.surface][allowed.library] = allowed.max_modules
                u.Cli.info(
                    f"fresh-import: {allowed.surface} may load fewer than "
                    f"{allowed.max_modules} modules of {allowed.library}: "
                    f"{allowed.authorization}"
                )
        return r[Mapping[str, Mapping[str, int]]].ok(limits)

    def accept(self, repository_roots: Sequence[Path]) -> p.Result[bool]:
        """Accept repositories whose packages hold every fresh-import law.

        Returns:
            Acceptance, or the failure carrying the refused probe's own output.

        """
        return self.build_report(repository_roots=repository_roots).flat_map(
            self._verdict
        )

    def accept_receivers(
        self, repository_roots: Sequence[Path], receivers: Sequence[str]
    ) -> p.Result[bool]:
        """Accept a source change whose receivers import in a fresh process.

        Each package resolves its public names and then imports its modules
        among ``receivers``. The laws of the import are not graded, because the
        change did not write them.

        Returns:
            Acceptance, or the failure carrying the refused probe's own output.

        """
        projected = self._project_layouts(repository_roots)
        if projected.failure:
            return r[bool].from_failure(projected)
        layouts = projected.value
        if not layouts:
            return r[bool].ok(value=True)
        origins = self._origins(layouts)
        probes = tuple(
            m.Infra.FreshImportProbe(
                subject=package,
                code=(
                    self._probe_prelude()
                    + c.Infra.FRESH_IMPORT_RECEIVERS_CODE.format(
                        package=package,
                        receivers=tuple(
                            name
                            for name in receivers
                            if name.partition(".")[0] == package
                        ),
                    )
                    + self._probe_owners()
                    + self._origin_code(origins)
                ),
            )
            for package, _directory in origins
        )
        return self._execute_probes(probes, layouts, {}).flat_map(self._verdict)

    @staticmethod
    def _verdict(report: p.Infra.ValidationReport) -> p.Result[bool]:
        """Turn one gate report into an acceptance.

        Returns:
            Acceptance, or a failure with the report's findings.

        """
        if report.passed:
            return r[bool].ok(value=True)
        return r[bool].fail("\n".join((report.summary, *report.violations)))

    @staticmethod
    def _project_layouts(
        repository_roots: Sequence[Path],
    ) -> p.Result[tuple[p.Infra.RopeProjectLayout, ...]]:
        """Resolve package layouts without treating explicit non-packages as packages.

        A missing layout is accepted only when the native project metadata
        explicitly declares ``tool.uv.package = false``. Invalid metadata and
        every other missing package layout remain failures.

        Returns:
            The resulting project layouts.

        """
        layouts: MutableSequence[p.Infra.RopeProjectLayout] = []
        for root in repository_roots:
            layout = u.Infra.layout(root)
            if layout is None:
                metadata = u.Infra.read_project_metadata_state(root)
                if metadata.failure:
                    return r[tuple[p.Infra.RopeProjectLayout, ...]].from_failure(
                        metadata
                    )
                if metadata.value.packaging.uv_package is False:
                    continue
                return r[tuple[p.Infra.RopeProjectLayout, ...]].fail(
                    f"fresh-import has no Python layout for {root}",
                )
            layouts.append(layout)
        return r[tuple[p.Infra.RopeProjectLayout, ...]].ok(tuple(layouts))

    @staticmethod
    def _origins(
        layouts: Sequence[p.Infra.RopeProjectLayout],
    ) -> tuple[tuple[str, str], ...]:
        """Pair each probed package with the directory it must load from.

        Returns:
            The package name and resolved directory of every layout.

        """
        return tuple(
            (layout.package_name, str(layout.package_dir.resolve()))
            for layout in layouts
        )

    @staticmethod
    def _origin_code(origins: Sequence[tuple[str, str]]) -> str:
        """Render the origin-containment guard code for the probed layouts.

        Returns:
            The origin guard source injected into every probe.

        """
        return c.Infra.FRESH_IMPORT_ORIGIN_CODE.replace(
            c.Infra.FRESH_IMPORT_ORIGINS_PLACEHOLDER,
            repr(origins),
        )

    def _layout_probes(
        self,
        layout: p.Infra.RopeProjectLayout,
        origins: Sequence[tuple[str, str]],
        publications: Sequence[p.Infra.LazyInitPlan],
        limits: Mapping[str, Mapping[str, int]],
    ) -> p.Result[MutableSequence[p.Infra.FreshImportProbe]]:
        """Build one layout's entry-point and export probes.

        Returns:
            The resulting probes for the layout.

        """
        source = u.Cli.files_read_text(layout.project_root / c.PYPROJECT_FILENAME)
        if source.failure:
            return r[MutableSequence[p.Infra.FreshImportProbe]].from_failure(source)
        payload = u.Cli.toml_mapping_from_text(source.value)
        if payload is None:
            return r[MutableSequence[p.Infra.FreshImportProbe]].fail(
                f"invalid published pyproject in {layout.project_root}",
            )
        metadata = m.Infra.FreshImportMetadata.model_validate(payload).project
        probes = self._entry_point_probes(layout, metadata, origins)
        export = self._export_probe(layout, origins, publications, limits)
        if export.failure:
            return r[MutableSequence[p.Infra.FreshImportProbe]].from_failure(export)
        probes.append(export.value)
        probes.extend(self._budget_probes(layout, metadata, limits))
        return r[MutableSequence[p.Infra.FreshImportProbe]].ok(probes)

    @staticmethod
    def _budget_probes(
        layout: p.Infra.RopeProjectLayout,
        metadata: p.Infra.FreshImportEntryPoints,
        limits: Mapping[str, Mapping[str, int]],
    ) -> Sequence[p.Infra.FreshImportProbe]:
        """Build one bare-process module budget per letter and entry point.

        Each surface needs its own process: the first letter touched loads what
        the next one shares, so a common process would hide its weight. The
        command router counts even when no entry names it, because every verb
        loads it. Opening a facade letter loads the parts it inherits and none
        of the private packages below them: those load on first use. The budget
        is counted for each FLEXT library on its own.

        Only a repository layout carries these budgets. ``packages=`` names
        installed packages, which have no manifest to read entries from; their
        whole import is measured by the publication probe.

        Returns:
            The budget probes of the package.

        """
        package = layout.package_name
        nothing: frozenset[str] = frozenset()
        runner = (
            nothing
            if package == c.Infra.FRESH_IMPORT_PYTEST_PACKAGE
            else c.Infra.FRESH_IMPORT_PYTEST
        )
        letter_owners = c.Infra.FRESH_IMPORT_LETTER_OWNERS
        families = tuple(
            f"_{owner}" for owners in letter_owners.values() for owner in owners
        )
        surfaces = [
            (
                f"{package}:{letter}",
                "",
                c.Infra.FRESH_IMPORT_LETTER_LOAD_CODE.format(
                    package=package,
                    letter=letter,
                    owners=owners,
                    families=families,
                    prefix=c.Infra.PKG_PREFIX_UNDERSCORE,
                    pending=letter in c.Infra.FRESH_IMPORT_PENDING_FACADES,
                    warning=c.Infra.FRESH_IMPORT_WARNING,
                ),
                runner | c.Infra.FRESH_IMPORT_LETTER_FORBIDDEN.get(letter, nothing),
                c.Infra.FRESH_IMPORT_PENDING_LIBRARIES.get(letter, nothing),
            )
            for letter, owners in letter_owners.items()
        ]
        router = c.Infra.FRESH_IMPORT_ROUTER_MODULE
        opened: MutableMapping[tuple[str, str], set[str]] = defaultdict(set)
        if (layout.package_dir / f"{router}{c.Infra.EXT_PYTHON}").is_file():
            opened[f"{package}.{router}", ""] = set()
        for group, declared in FlextInfraValidateFreshImport._entry_groups(metadata):
            host = c.Infra.FRESH_IMPORT_ENTRY_HOSTS.get(group, "")
            for name, value in declared.items():
                entry = EntryPoint(name=name, value=value, group=group)
                # A value that names no module already fails its own entry probe.
                if entry.pattern.match(value):
                    opened[entry.module, host].update(filter(None, (entry.attr,)))
        surfaces.extend(
            (
                module,
                host,
                c.Infra.FRESH_IMPORT_ENTRY_LOAD_CODE.format(
                    module=module, objects=sorted(objects)
                ),
                nothing if host else runner,
                nothing,
            )
            for (module, host), objects in sorted(opened.items())
        )
        return tuple(
            m.Infra.FreshImportProbe(
                subject=f"{subject}{c.Infra.FRESH_IMPORT_BUDGET_SUBJECT}",
                code=c.Infra.FRESH_IMPORT_BUDGET_CODE.format(
                    host=host,
                    load=load,
                    package=package,
                    prefix=c.Infra.PKG_PREFIX_UNDERSCORE,
                    forbidden=forbidden - pending,
                    pending=forbidden & pending,
                    subject=subject,
                    max_modules=config.Infra.codegen.fresh_import_max_modules,
                    limits=limits.get(subject, {}),
                    warning=c.Infra.FRESH_IMPORT_WARNING,
                ),
            )
            for subject, host, load, forbidden, pending in surfaces
        )

    @staticmethod
    def _entry_groups(
        metadata: p.Infra.FreshImportEntryPoints,
    ) -> Sequence[tuple[str, Mapping[str, str]]]:
        """List every declared console, GUI and entry-point group.

        Returns:
            Each group name with its declared entries.

        """
        return (
            ("console_scripts", metadata.scripts or {}),
            ("gui_scripts", metadata.gui_scripts or {}),
            *(metadata.entry_points or {}).items(),
        )

    @staticmethod
    def _entry_point_probes(
        layout: p.Infra.RopeProjectLayout,
        metadata: p.Infra.FreshImportEntryPoints,
        origins: Sequence[tuple[str, str]],
    ) -> MutableSequence[p.Infra.FreshImportProbe]:
        """Build one probe per declared console, GUI, and entry point.

        Returns:
            The entry-point probes of the layout.

        """
        probes: MutableSequence[p.Infra.FreshImportProbe] = []
        for group, entries in FlextInfraValidateFreshImport._entry_groups(metadata):
            for name, value in entries.items():
                probes.append(
                    m.Infra.FreshImportProbe(
                        subject=f"{layout.package_name}: {group}/{name}={value}",
                        code=(
                            FlextInfraValidateFreshImport._probe_prelude()
                            + f"EntryPoint(name={name!r}, "
                            f"value={value!r}, group={group!r}).load()\n"
                            + FlextInfraValidateFreshImport._probe_owners()
                            + FlextInfraValidateFreshImport._origin_code(origins)
                        ),
                    ),
                )
        return probes

    @staticmethod
    def _export_probe(
        layout: p.Infra.RopeProjectLayout,
        origins: Sequence[tuple[str, str]],
        publications: Sequence[p.Infra.LazyInitPlan],
        limits: Mapping[str, Mapping[str, int]],
    ) -> p.Result[p.Infra.FreshImportProbe]:
        """Build one layout's public-export probe from its plan contract.

        A publication plan describes a package the generation rewrote. The
        lazy-init planner only covers the packages of a single Rope workspace
        index, so a workspace root plans its own packages while a generation
        that also declares member repositories
        leaves those members planless (their initializers are owned by their
        own self-scoped runs). A layout no plan claims is therefore verified
        against its real on-disk contract: import it in the fresh runtime and
        resolve the exports it declares. A plan that does claim the layout
        must still carry an importable, non-removal contract, and a
        broken live package fails on its import or on a declared name that
        cannot resolve.

        Returns:
            The resulting export probe of the layout.

        """
        layout_plans = tuple(
            plan
            for plan in publications
            if plan.context.pkg_dir.is_relative_to(layout.package_dir)
        )
        if layout_plans:
            owned = tuple(
                plan
                for plan in layout_plans
                if plan.context.importable
                and plan.action != c.Infra.LazyInitAction.REMOVE
            )
            if not any(plan.context.pkg_dir == layout.package_dir for plan in owned):
                return r[p.Infra.FreshImportProbe].fail(
                    f"missing public export contract for {layout.package_name}",
                )
            targets = tuple(
                (plan.context.current_pkg, tuple(plan.exports)) for plan in owned
            )
        else:
            targets = ((layout.package_name, ()),)
        return r[p.Infra.FreshImportProbe].ok(
            m.Infra.FreshImportProbe(
                subject=layout.package_name,
                code=FlextInfraValidateFreshImport._export_code(
                    targets, origins, limits
                )
                + FlextInfraValidateFreshImport._origin_code(origins),
            ),
        )

    @staticmethod
    def _package_probes(
        packages: Sequence[str],
        origins: Sequence[tuple[str, str]],
        limits: Mapping[str, Mapping[str, int]],
    ) -> p.Result[MutableSequence[p.Infra.FreshImportProbe]]:
        """Build one whole-package import probe per declared package name.

        Returns:
            The resulting package probes.

        """
        probes: MutableSequence[p.Infra.FreshImportProbe] = []
        for package in packages:
            if not c.Infra.PYTHON_IMPORT_NAME_RE.fullmatch(package):
                return r[MutableSequence[p.Infra.FreshImportProbe]].fail(
                    f"{package}: not a valid Python package name",
                )
            probes.append(
                m.Infra.FreshImportProbe(
                    subject=package,
                    code=FlextInfraValidateFreshImport._export_code(
                        ((package, ()),), origins, limits
                    ),
                ),
            )
        return r[MutableSequence[p.Infra.FreshImportProbe]].ok(probes)

    def _execute_probes(
        self,
        probes: Sequence[p.Infra.FreshImportProbe],
        layouts: Sequence[p.Infra.RopeProjectLayout],
        limits: Mapping[str, Mapping[str, int]],
    ) -> p.Result[p.Infra.ValidationReport]:
        """Run every probe in the declared runtime and judge the outcomes.

        A budget exception for a surface that no probe measures is refused first:
        it would raise nothing, as a misspelled name does.

        The probes execute the target checkout's code, so they run in the
        declared runtime root's environment (the generated Makefile's
        RUNTIME_ROOT), never the one hosting this tool: probing with the
        host's dependency set would grade the target against packages it
        does not install.

        Returns:
            The resulting ``p.Result[p.Infra.ValidationReport]``.

        """
        measured = {
            probe.subject.removesuffix(c.Infra.FRESH_IMPORT_BUDGET_SUBJECT)
            for probe in probes
        }
        if layouts and (unknown := sorted(limits.keys() - measured)):
            return r[p.Infra.ValidationReport].ok(
                m.Infra.ValidationReport(
                    passed=False,
                    violations=tuple(
                        f"fresh_import_budget_exceptions names {surface}, "
                        "which no probe measures"
                        for surface in unknown
                    ),
                    summary="fresh-import failed: unknown budget exception",
                ),
            )
        workers = u.Infra.pool_width(
            config.Infra.codegen.fresh_import_workers, items=len(probes)
        )
        # The deadline is the target's own policy: a consumer whose import is
        # slower declares it in its config/codegen.yaml layer.
        policy = u.Infra.load_codegen_inputs(self.repository_root)
        if policy.failure:
            return r[p.Infra.ValidationReport].from_failure(policy)
        deadline = policy.value.spec.fresh_import_timeout_seconds
        environment = self._probe_environment()
        source_roots = tuple(layout.src_dir for layout in layouts)
        u.Cli.info(f"fresh-import: running {len(probes)} probes with {workers} workers")

        # Each source travels on stdin because the workspace export probe may
        # exceed the kernel's single-argument limit. map preserves report order.
        def run_probe(
            indexed: tuple[int, p.Infra.FreshImportProbe],
        ) -> p.Result[p.Cli.CommandOutput]:
            index, probe = indexed
            u.Cli.info(f"fresh-import: probe {index} start {probe.subject}")
            result = self._run_probe(
                probe,
                environment=environment,
                deadline=deadline,
                source_roots=source_roots,
                profile_slot=index,
            )
            if result.failure:
                u.Cli.error(f"fresh-import: probe {index} failed: {result.error}")
            else:
                output = result.value
                succeeded = u.Cli.process_succeeded(output.outcome)
                u.Cli.info(f"fresh-import: probe {index} end success={succeeded}")
                if not succeeded:
                    u.Cli.error(output.stderr)
            return result

        with u.Infra.bounded_pool(workers) as executor:
            outcomes = tuple(executor.map(run_probe, enumerate(probes)))
        # A probed module may leave its last line open, so a warning can start
        # anywhere in a line.
        warnings = tuple(
            c.Infra.FRESH_IMPORT_WARNING + finding
            for smoke in outcomes
            if smoke.success
            for line in smoke.value.stdout.splitlines()
            for finding in line.split(c.Infra.FRESH_IMPORT_WARNING)[1:]
        )
        for warning in warnings:
            u.Cli.warning(warning)
        for probe, smoke in zip(probes, outcomes, strict=True):
            if smoke.failure:
                return r[p.Infra.ValidationReport].from_failure(smoke)
            output = smoke.value
            if u.Cli.process_succeeded(output.outcome):
                continue
            outcome = m.Cli.ProcessOutcome.model_validate(
                output.outcome,
                from_attributes=True,
            )
            detail = (
                f"{probe.subject}: {outcome.model_dump_json()}\n"
                f"stdout:\n{output.stdout}\nstderr:\n{output.stderr}"
            )
            return r[p.Infra.ValidationReport].ok(
                m.Infra.ValidationReport(
                    passed=False,
                    violations=(detail,),
                    summary="\n".join((
                        f"fresh-import failed: {probe.subject}",
                        *warnings,
                    )),
                ),
            )
        verdict = (
            f"{len(probes)} fresh-import probe(s) passed, "
            f"{len(warnings)} budget warning(s)"
        )
        summary = "\n".join((verdict, *warnings))
        return r[p.Infra.ValidationReport].ok(
            m.Infra.ValidationReport(passed=True, violations=(), summary=summary),
        )

    @staticmethod
    def _export_code(
        targets: Sequence[tuple[str, Sequence[str]]],
        origins: Sequence[tuple[str, str]],
        limits: Mapping[str, Mapping[str, int]],
    ) -> str:
        """Render one export probe that snapshots every target before the owners.

        Every probed package is imported and its eager-binding snapshot taken
        while no FLEXT package is loaded by the probe itself. The snapshot is
        graded at once, except for a package with a module from another checkout:
        the origin gate names that foreign path instead. Only then do the check
        owners load (their ``flext_core`` import resolves letters that
        bind names on ``flext_core``), followed by the origin gate and each
        target's name resolution, so the snapshot grades the package's own
        import and never the check's.

        Returns:
            The complete probe source for the targets.

        """
        imports = "".join(
            c.Infra.FRESH_IMPORT_EXPORT_IMPORT_CODE.format(
                package=package,
                library=package.partition(".")[0],
                max_modules=config.Infra.codegen.fresh_import_max_modules,
                limits=limits.get(package, {}),
                warning=c.Infra.FRESH_IMPORT_WARNING,
                prefix=c.Infra.PKG_PREFIX_UNDERSCORE,
                bootstrap_root=c.Infra.LAZY_BOOTSTRAP_ROOT_PACKAGE,
                bootstrap_module=c.Infra.LAZY_BOOTSTRAP_MODULE,
                bootstrap_helpers=c.Infra.LAZY_BOOTSTRAP_HELPERS,
            )
            for package, _ in targets
        )
        resolutions = "".join(
            c.Infra.FRESH_IMPORT_EXPORT_RESOLVE_CODE.format(
                package=package,
                exports=tuple(exports),
                prefix=c.Infra.PKG_ROOT,
                removed=c.Infra.LAZY_REMOVED_NAMES,
            )
            for package, exports in targets
        )
        verdict = c.Infra.FRESH_IMPORT_EAGER_VERDICT_CODE.replace(
            c.Infra.FRESH_IMPORT_ORIGINS_PLACEHOLDER, repr(origins)
        )
        return (
            FlextInfraValidateFreshImport._probe_prelude()
            + "_pre_discovery = {}\n"
            + imports
            + verdict
            + FlextInfraValidateFreshImport._probe_owners()
            + FlextInfraValidateFreshImport._origin_code(origins)
            + resolutions
        )

    @staticmethod
    def _probe_prelude() -> str:
        """Render the probe's imports that load no FLEXT package.

        The probed package (or entry point) loads right after this prelude,
        before any check owner, so nothing but the probed code itself can bind
        its exports or warm its imports.

        Returns:
            The standard-library imports of the probe.

        """
        return (
            "from __future__ import annotations\n"
            + c.Infra.FRESH_IMPORT_PRELUDE
            + "import os, sysconfig\n"
            "from collections.abc import Iterable, Mapping, MutableSequence, Sequence\n"
            "from contextlib import ExitStack\n"
            "from importlib import import_module\n"
            "from importlib.machinery import BuiltinImporter, ExtensionFileLoader, "
            "FrozenImporter, ModuleSpec\n"
            "from sys import modules\n"
            "from types import ModuleType\n"
            "from typing import cast\n"
        )

    @staticmethod
    def _probe_owners() -> str:
        """Project the installed check owners into the consumer's stdin probe.

        Only canonical packaged source is transferred. The child needs the
        runtime APIs of Core, never an installation of the Infra tool. The
        owners load after the probed code, because resolving Core's letters
        binds names on ``flext_core``.

        Returns:
            The runtime imports and the unchanged validation definitions.

        """
        origin = next(
            owner
            for owner in FlextInfraWorkspaceEnvironment.__mro__
            if "module_source" in vars(owner)
        )
        return (
            "from pydantic.warnings import UnsupportedFieldAttributeWarning\n"
            "from typing_extensions import TypeForm\n"
            "from flext_core import c, p, r, t, u\n"
            + getsource(origin)
            + "\nclass FlextInfraValidateFreshImport:\n"
            + "\n".join(
                indent(dedent(getsource(method)), "    ")
                for method in (
                    FlextInfraValidateFreshImport.require_complete_models,
                    FlextInfraValidateFreshImport._require_schema_fields,
                )
            )
        )

    @staticmethod
    def require_complete_models(module: t.RegistryModule, prefix: str) -> None:
        """Fail when a pydantic class reachable from the exports cannot build.

        The walk starts at the module's declared exports (the facades and the
        settings, config and service classes it publishes) and follows the
        classes nested in each FLEXT class through its MRO, so the scope is
        derived from the public surface, never from a list. The ``m.*``
        presets defer model builds to first use, so a class still pending
        after import is expected; each one the probed package defines is
        built here through the canonical type adapter, exactly as its first
        use would. An annotation that stays unresolved (a ``TYPE_CHECKING``-
        only type, a misspelled name) still fails that build, and pydantic's
        own error escapes unchanged naming the unresolved name. Inherited
        classes belong to their own package's probe.

        """
        package = module.__name__.partition(".")[0]
        pending: MutableSequence[type] = [
            value
            for name in getattr(module, "__all__", ())
            if isinstance(value := getattr(module, name), type)
        ]
        seen: set[type] = set()
        incomplete: MutableSequence[type] = []
        while pending:
            klass = pending.pop()
            if klass in seen or not klass.__module__.startswith(prefix):
                continue
            seen.add(klass)
            if vars(klass).get("__pydantic_complete__") is False:
                incomplete.append(klass)
            pending.extend(
                member
                for base in klass.__mro__
                for member in vars(base).values()
                if isinstance(member, type)
            )
        owned = sorted(
            (
                klass
                for klass in incomplete
                if klass.__module__.partition(".")[0] == package
            ),
            key=lambda klass: f"{klass.__module__}.{klass.__qualname__}",
        )
        FlextInfraValidateFreshImport._require_schema_fields(package, seen)
        for klass in owned:
            u.type_adapter(klass).rebuild(raise_errors=True)

    @staticmethod
    def _require_schema_fields(package: str, classes: Iterable[type]) -> None:
        """Fail on the first declared field without its own native schema.

        Every model of the probed package has each field built independently,
        including its validation metadata, through the canonical type adapter.
        A field type without a schema raises pydantic's own schema-generation
        error, which escapes unchanged with a note naming the model and field;
        its owner type (a ``t.Port`` or a validated ``t`` alias) is the fix.

        Raises:
            c.PydanticSchemaGenerationError: For the first such field.
            AttributeError: A field annotation does not resolve in its module.
            NameError: A field annotation names an unbound symbol.
            UnsupportedFieldAttributeWarning: For field metadata on an alias.

        """
        models = sorted(
            (
                klass
                for klass in classes
                if klass.__module__.partition(".")[0] == package
                and "__pydantic_fields__" in vars(klass)
            ),
            key=lambda klass: f"{klass.__module__}.{klass.__qualname__}",
        )
        probe_module = ModuleType("_flext_fresh_import_probe")
        sys.modules[probe_module.__name__] = probe_module
        try:
            for klass in models:
                # The model is built natively first, in its own module namespace
                # (Pydantic's resolution), so each field annotation below is the
                # resolved type rather than a forward reference of another frame.
                u.type_adapter(klass)
                # A synthetic subclass in an empty module reproduces cross-module
                # inheritance: any field left incomplete when `klass` was defined
                # is re-evaluated in `probe_module` and fails through Pydantic's
                # public TypeAdapter build.
                probe_subclass = type(
                    f"_Probe{klass.__name__}",
                    (klass,),
                    {"__module__": probe_module.__name__},
                )
                # The synthetic subclass declares no PEP 695 parameters of its own,
                # so the ones its inherited annotations name come from `klass`.
                parent_namespace = (
                    dict(vars(sys.modules[klass.__module__]))
                    | {
                        parameter.__name__: parameter
                        for parameter in getattr(klass, "__type_params__", ())
                    }
                    | {klass.__name__: klass}
                )
                inheritance_error: c.PydanticSchemaGenerationError | None = None
                try:
                    u.type_adapter(cast(TypeForm[object], probe_subclass)).rebuild(
                        force=True,
                        raise_errors=True,
                        _types_namespace=parent_namespace,
                    )
                except c.PydanticSchemaGenerationError as exc:
                    # The per-field probe below rebuilds each annotation alone,
                    # names the offending field and raises with its note; the
                    # inheritance error is kept only when no field is to blame.
                    inheritance_error = exc
                fields: Mapping[str, t.FieldInfo] = vars(klass)["__pydantic_fields__"]
                for name, info in fields.items():
                    if info.annotation is None:
                        continue
                    # An inherited field's annotation is written in its declaring
                    # class's module; resolving it in the subclass module reads
                    # a different binding of the same letter.
                    owner = next(
                        (
                            base
                            for base in klass.__mro__
                            if name in vars(base).get("__annotations__", {})
                        ),
                        klass,
                    )
                    namespace = (
                        vars(sys.modules[klass.__module__])
                        | vars(sys.modules[owner.__module__])
                        | dict(vars(owner))
                        | {
                            parameter.__name__: parameter
                            for parameter in getattr(klass, "__type_params__", ())
                        }
                        | {klass.__name__: klass, owner.__name__: owner}
                    )
                    try:
                        # Deferred build: an eager adapter resolves forward
                        # references in this probe's own frame (whose letters are
                        # flext-infra's), not in the declaring module namespace.
                        annotation = info.rebuild_annotation()
                        # The probe body runs in a fresh script that binds only
                        # flext-core's ``c, p, r, t, u``: no ``m`` here.
                        if isinstance(annotation, type) and (
                            "__pydantic_fields__" in vars(annotation)
                        ):
                            # A model field type builds in its own module namespace.
                            u.type_adapter(cast(TypeForm[object], annotation))
                        else:
                            u.type_adapter(
                                cast(TypeForm[object], annotation),
                                config={"defer_build": True},
                            ).rebuild(
                                force=True,
                                raise_errors=True,
                                _types_namespace=namespace,
                            )
                    except c.PydanticSchemaGenerationError as exc:
                        exc.add_note(
                            f"{klass.__module__}.{klass.__qualname__}.{name} needs "
                            "arbitrary_types_allowed: declare its type through t.Port "
                            "or a validated t alias"
                        )
                        raise
                    except (AttributeError, NameError) as exc:
                        exc.add_note(
                            f"{klass.__module__}.{klass.__qualname__}.{name} "
                            f"annotation "
                            f"does not resolve in {owner.__module__}"
                        )
                        raise
                    except UnsupportedFieldAttributeWarning as exc:
                        exc.add_note(
                            f"{klass.__module__}.{klass.__qualname__}.{name} places "
                            "field metadata inside an Annotated alias"
                        )
                        raise
                if inheritance_error is not None:
                    raise inheritance_error
        finally:
            sys.modules.pop(probe_module.__name__, None)

    def execute_probe(
        self,
        probe: p.Infra.FreshImportProbe,
        *,
        deadline: int,
        source_roots: Sequence[Path] = (),
        profile_slot: int = 0,
    ) -> p.Result[p.Cli.CommandOutput]:
        """Run the selected native consumer in its declared physical runtime.

        Returns:
            Result carrying the consumer's command output, or a failure when
            the runtime is not a physical directory or the interpreter is
            missing.

        """
        return self._run_probe(
            probe,
            environment=self._probe_environment(),
            deadline=deadline,
            source_roots=source_roots,
            profile_slot=profile_slot,
        )

    def _probe_environment(self) -> Path:
        """Resolve runtime ownership once per set of probes.

        Returns:
            The declared or discovered environment directory.

        """
        return u.Infra.runtime_environment_dir(
            self.repository_root,
            runtime_root=self.runtime_root,
        )

    def _run_probe(
        self,
        probe: p.Infra.FreshImportProbe,
        *,
        environment: Path,
        deadline: int,
        source_roots: Sequence[Path],
        profile_slot: int,
    ) -> p.Result[p.Cli.CommandOutput]:
        """Check the physical runtime immediately before each launch.

        Returns:
            The command output or the original probe failure.

        """
        if environment.is_symlink() or not environment.is_dir():
            return r[p.Cli.CommandOutput].fail(
                f"fresh-import runtime must be physical: {environment}",
            )
        interpreter = u.Infra.environment_python(environment)
        if not interpreter.is_file():
            return r[p.Cli.CommandOutput].fail(
                f"fresh-import target interpreter is missing: {interpreter}; "
                "make setup provisions it",
            )
        source = probe.code
        if settings.Infra.profile or settings.Infra.profile_children:
            destination = settings.Infra.profile_output
            if destination is None:
                return r[p.Cli.CommandOutput].fail(
                    "fresh-import profiling requires the command profile destination"
                )
            source = c.Infra.FRESH_IMPORT_PROFILE_CODE.format(
                source=source,
                output=str(
                    destination.with_stem(
                        f"{destination.stem}-fresh-import-{profile_slot}"
                    )
                ),
            )
        return u.Cli.run(
            [
                str(interpreter),
                *("-O",) * sys.flags.optimize,
                "-W",
                "error",
                "-",
            ],
            m.Cli.RunRequest(
                check=False,
                cwd=self.repository_root,
                timeout=deadline,
                env=self._workspace_import_env(source_roots),
                input_data=source,
            ),
        )

    def _workspace_import_env(
        self,
        source_roots: Sequence[Path] = (),
    ) -> Mapping[str, str]:
        """Prefer the complete candidate fleet over inherited editable installs.

        Returns:
            The resulting ``Mapping[str, str]``.

        """
        inherited_env = u.Cli.process_env()
        import_roots = (
            *(str(root) for root in source_roots),
            str(self.repository_root),
            str(self.repository_root / c.Infra.DEFAULT_SRC_DIR),
        )
        existing = inherited_env.get(c.Infra.ORCHESTRATOR_ENV_PYTHONPATH, "")
        pythonpath = c.Infra.ORCHESTRATOR_ENV_PATH_SEPARATOR.join(
            part for part in (*import_roots, existing) if part
        )
        return u.Cli.process_env(
            overrides={c.Infra.ORCHESTRATOR_ENV_PYTHONPATH: pythonpath},
        )

    @override
    def execute(self) -> p.Result[bool]:
        """Execute the same guard used by managed publication.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        result = self.build_report(packages=self.packages)
        if result.failure:
            return r[bool].from_failure(result)
        report = result.value
        return (
            r[bool].ok(value=True)
            if report.passed
            else r[bool].fail("\n".join((report.summary, *report.violations)))
        )


__all__: Sequence[str] = ("FlextInfraValidateFreshImport",)
