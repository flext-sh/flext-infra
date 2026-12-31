"""A utility subfacade opens a part only when one of its operations is called.

The module ``x.py`` publishes the private domain ``_x``. Inheriting a part, or
importing it at the top, would load the whole domain and its libraries as soon
as the family facade opens. Each public operation of the domain is therefore
rendered as a static method that imports its part inside the body, through the
domain package. The part keeps its own MRO, so ``cls`` resolves there; an operation
that a call cannot answer for exactly is refused, never left out.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator, Mapping, Sequence, Set as AbstractSet
from inspect import cleandoc
from pathlib import Path
from textwrap import indent
from typing import ClassVar, Literal

from flext_infra import c, m, p, r
from flext_infra._utilities import (
    FlextInfraUtilitiesFacadeComponents,
    FlextInfraUtilitiesLintRecipes,
    FlextInfraUtilitiesProtectedEditLinting,
    FlextInfraUtilitiesPythonModel,
    FlextInfraUtilitiesWorkspaceSnapshot,
)
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeAst,
    FlextInfraUtilitiesRopeImports,
    FlextInfraUtilitiesRopeModulePatch,
    FlextInfraUtilitiesRopeRuntime,
    FlextInfraUtilitiesRopeRuntimeModules,
    FlextInfraUtilitiesRopeRuntimeTypes,
    FlextInfraUtilitiesRopeStructure,
)
from flext_infra._utilities._semantic_cutover import (
    FlextInfraUtilitiesDeclarationPayload,
)


class FlextInfraUtilitiesFacadeOperations(FlextInfraUtilitiesFacadeComponents):
    """Render each domain operation as a call that imports its part."""

    # Decorators whose effect stays inside the part when the part is called.
    _PART_DECORATORS: ClassVar[AbstractSet[str]] = frozenset({
        "cache",
        "classmethod",
        "lru_cache",
        "overload",
        "override",
        "staticmethod",
    })
    # A private name asked of an object by its name, unless of a receiver.
    _QUOTED: ClassVar[re.Pattern[str]] = re.compile(
        r"""attr(?:getter\(|\(\s*(?!(?:cls|self)\s*,)"""
        rf"""{FlextInfraUtilitiesFacadeComponents.FIRST_ARGUMENT},)"""
        r"""\s*(["'])(_[A-Za-z]\w*)\1"""
    )
    _COMMENT: ClassVar[re.Pattern[str]] = re.compile(
        r"""[ \t]*#[^\n]*|("{3}.*?(?<!\\)"{3}|'{3}.*?(?<!\\)'{3}"""
        r"""|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')""",
        re.DOTALL,
    )
    _IMPORTS: ClassVar[AbstractSet[c.Infra.StatementCategory]] = frozenset({
        c.Infra.StatementCategory.IMPORT,
        c.Infra.StatementCategory.FROM_IMPORT,
    })

    @classmethod
    def facade_operation_source(
        cls,
        project: p.Infra.RopeProject,
        facade: Path,
        domain: Path,
        owner_name: str,
        *,
        adopts: AbstractSet[Path] = frozenset(),
    ) -> p.Result[str]:
        """Render the subfacade of one private domain.

        An operation the subfacade declares itself stays authored and wins over
        the part's operation of the same name. A subfacade publishes the parts it
        inherits or calls: any other part stays its private detail until an author
        inherits it. One that only declares operations is returned as it is, once
        each imports its part inside its body; an empty one publishes its whole
        domain. ``adopts`` names what this very run made public: the domain of a
        subfacade it created, or each part it moved there.

        Returns:
            The rendered source, or every member that has no exact call form.

        """
        module = FlextInfraUtilitiesRopeRuntimeTypes.require_source_module(
            project.get_pymodule(
                FlextInfraUtilitiesRopeRuntimeModules.file_resource_at(project, facade)
            )
        )
        owner = module.get_attributes()[owner_name].get_object()
        if not FlextInfraUtilitiesRopeRuntimeTypes.py_class(owner):
            return r[str].fail(f"Subfacade is not a class: {facade}:{owner_name}")
        package = project.get_pymodule(
            project.get_folder(
                domain.relative_to(Path(project.root.real_path)).as_posix()
            )
        ).get_name()
        declared = cls.facade_component_declarations(project, domain)
        called = cls._call_groups(
            owner, tuple(part for _path, part in declared), package
        )
        if called.failure:
            return r[str].fail(f"{facade}: {called.error}")
        if package in c.Infra.LAZY_ENGINE_DOMAINS:
            return cls._engine_facade(project, facade, domain, owner, called.value)
        authored = {item.get_name() for item in cls._functions(owner)}
        if authored and not (adopts or called.value or cls._composes(owner, domain)):
            return cls._opening_nothing(
                module, cls._unheaded(module.source_code), package
            )
        parts = tuple(
            part
            for part in cls._published(
                owner, declared, called.value, (domain, package, adopts)
            )
            if FlextInfraUtilitiesDeclarationPayload.utility_namespace_declaration(
                project, part
            )
            and not cls._utility_provider_nominal(project, part, ())
        )
        elected = cls._operations(
            parts,
            domain,
            frozenset(owner.get_scope().get_defined_names()),
            frozenset(owner.get_attributes()),
        )
        rendered = {
            name: cls._member(name, part, function, package)
            for name, (part, function) in sorted(elected[0].items())
        }
        gaps = [
            *elected[1].values(),
            *(str(item.error) for item in rendered.values() if item.failure),
        ]
        gaps.extend(
            cls._unanswered(
                project,
                owner,
                domain,
                rendered.keys() | authored | elected[1].keys(),
            )
        )
        gaps.extend(
            cls._withdrawn(
                project,
                owner,
                called.value,
                declared,
                rendered.keys() | authored | elected[1].keys(),
            )
        )
        imports, clashes = cls._merged_imports(
            module, {name: item for name, item in rendered.items() if item.success}
        )
        gaps.extend(clashes)
        if rendered and not re.search(
            r"^from __future__ import .*\bannotations\b",
            module.source_code,
            re.MULTILINE,
        ):
            gaps.append(
                cls._site(
                    module,
                    1,
                    "write 'from __future__ import annotations' for the calls",
                )
            )
        if gaps:
            return r[str].fail("\n".join(gaps))
        members: dict[str, list[str]] = {}
        for name, item in rendered.items():
            declaring = cls._declaring_scope(elected[0][name][1]).pyobject.get_name()
            members.setdefault(declaring, []).append(item.value[0])
        source = cls._with_groups(
            cls._without_domain(module, owner, called.value, domain),
            owner_name,
            members,
        )
        return (
            FlextInfraUtilitiesProtectedEditLinting
            .normalize_source(
                Path(project.root.real_path),
                facade,
                cls._with_imports(project, facade, source, imports),
            )
            .flat_map(lambda text: cls._opening_nothing(module, text, package))
            .flat_map(
                lambda text: (
                    cls._headed(module, text, owner_name, package)
                    if members
                    else r[str].ok(cls._unheaded(text))
                )
            )
        )

    @staticmethod
    def engine_domain(project: p.Infra.RopeProject, directory: Path) -> str:
        """Return the elected private engine package, empty outside the pilot."""
        path = directory.relative_to(project.root.real_path)
        if not any(
            path.parts[-len(parts) :] == tuple(parts)
            for name in c.Infra.LAZY_ENGINE_DOMAINS
            if (parts := name.split("."))
        ):
            return ""
        package = project.get_pymodule(project.get_folder(path.as_posix())).get_name()
        return package if package in c.Infra.LAZY_ENGINE_DOMAINS else ""

    @classmethod
    def engine_sources(
        cls, project: p.Infra.RopeProject, directory: Path
    ) -> p.Result[Mapping[Path, str]]:
        """Return the atomic set of engine, typing and part source rewrites."""
        result = r[Mapping[Path, str]]
        package = cls.engine_domain(project, directory)
        if not package:
            return result.ok({})
        library = c.Infra.LAZY_ENGINE_DOMAINS[package][0]
        types = directory.parent.parent / "_typings" / f"{directory.name[1:]}.py"
        runtime = FlextInfraUtilitiesRopeRuntime
        typing = runtime.require_source_module(
            project.get_pymodule(runtime.file_resource_at(project, types))
        )
        owners = tuple(
            scope
            for scope in typing.get_scope().get_scopes()
            if scope.get_kind() == c.Infra.RopeScopeKind.CLASS
        )
        if len(owners) != 1:
            return result.fail(f"{types}: ambiguous engine type owner")
        aliases = cls._engine_aliases(typing, library, owners[0])
        bindings: dict[str, str] = {}
        missing: dict[str, str] = {}
        changes: dict[Path, str] = {}
        for path in sorted({
            path for path, _ in cls.facade_component_declarations(project, directory)
        }):
            part = runtime.require_source_module(
                project.get_pymodule(runtime.file_resource_at(project, path))
            )
            changed = cls._engine_part(part, package, (aliases, missing, bindings))
            if changed.failure:
                return result.from_failure(changed)
            if changed.value != part.source_code:
                changes[path] = changed.value
        engine = directory / "engine.py"
        if changes:
            if project.source_query(engine, "isfile"):
                return result.fail(f"{engine}: engine boundary already exists")
            changes[engine] = cls._engine_source(
                bindings,
                FlextInfraUtilitiesLintRecipes.copyright_notice(
                    directory, module=engine, source_project=project
                ),
            )
        if missing:
            extra = cls._engine_types(typing, owners[0], missing)
            if extra.failure:
                return result.from_failure(extra)
            changes[types] = extra.value
        return cls._formatted_engine_sources(project, changes, engine)

    @staticmethod
    def _formatted_engine_sources(
        project: p.Infra.RopeProject, changes: dict[Path, str], engine: Path
    ) -> p.Result[Mapping[Path, str]]:
        """Return a single verified candidate for the domain and its types."""
        result = r[Mapping[Path, str]]
        for path, text in changes.items():
            formatted = FlextInfraUtilitiesProtectedEditLinting.normalize_source(
                Path(project.root.real_path),
                path,
                text,
                before_source=None if path == engine else project.source_text(path),
            )
            if formatted.failure:
                return result.from_failure(formatted)
            changes[path] = formatted.value
        return result.ok(changes)

    @staticmethod
    def _engine_aliases(
        module: p.Infra.RopeSourceModule, library: str, owner: p.Infra.RopeScope
    ) -> dict[tuple[str, str], str]:
        """Return guarded type aliases by their bound provider and symbol."""
        index = module.get_source_binding_index()
        aliases: dict[tuple[str, str], str] = {}
        values = FlextInfraUtilitiesFacadeOperations._alias_values(index)
        for layout, direct, guarded in index.import_contexts():
            provider = layout.module_name
            if not (
                direct
                and guarded
                and provider
                and provider.partition(".")[0] == library
            ):
                continue
            for name, alias, _ in layout.aliases:
                for ref in index.name_references(alias or name):
                    value = values.get(id(ref.context.annotation_owner))
                    if not value or (value.start, value.end) != (ref.start, ref.end):
                        continue
                    if ref.context.structural_scope is not owner:
                        continue
                    line = module.lines.get_line_number(ref.start)
                    for key, binding in owner.get_defined_names().items():
                        if binding.get_definition_location()[1] == line:
                            aliases[provider, name] = key
        return aliases

    @staticmethod
    def _alias_values(
        index: p.Infra.RopeSourceBindingIndex,
    ) -> dict[int, p.Infra.RopeSourceFragment]:
        """Return the complete value expression of each type alias."""
        values: dict[int, p.Infra.RopeSourceFragment] = {}
        for fragment in index.fragments:
            if fragment.context.role == c.Infra.ROPE_ALIAS_VALUE:
                identity = id(fragment.context.annotation_owner)
                if identity not in values or values[identity].depth > fragment.depth:
                    values[identity] = fragment
        return values

    @staticmethod
    def _engine_types(
        module: p.Infra.RopeSourceModule,
        owner: p.Infra.RopeScope,
        missing: Mapping[str, str],
    ) -> p.Result[str]:
        """Return additional engine aliases at the existing typing owner."""
        lines = module.lines
        offset = lines.get_line_end(owner.get_end())
        start = lines.get_line_start(owner.get_start())
        prefix = module.get_name().split(".")[-1].title()
        imports = "if TYPE_CHECKING:\n"
        if "TYPE_CHECKING" not in module.get_scope().get_names():
            imports = "from typing import TYPE_CHECKING\n\n" + imports
        elif not FlextInfraUtilitiesFacadeOperations._engine_import(
            module, "typing", "TYPE_CHECKING", before=start
        ):
            return r[str].fail(f"{module.get_name()}: conflicting TYPE_CHECKING")
        aliases = "\n\n    if TYPE_CHECKING:\n"
        for name, provider in sorted(missing.items()):
            key = f"{prefix}Engine{name}"
            if (
                key in owner.get_defined_names()
                or name in module.get_scope().get_names()
            ):
                return r[str].fail(
                    f"{module.get_name()}: conflicting type binding {name}"
                )
            imports += f"    from {provider} import {name}\n"
            aliases += f"        type {key} = {name}\n"
        source = module.source_code
        return r[str].ok(
            source[:start]
            + imports
            + "\n\n"
            + source[start:offset]
            + aliases
            + source[offset:]
        )

    @staticmethod
    def _engine_source(bindings: Mapping[str, str], notice: str) -> str:
        """Return a private module using Core's typed lazy export mechanism."""
        return (
            f"{c.Infra.AUTOGEN_HEADER}\n"
            f'"""Engine values resolved on first operation.\n\n{notice}\n"""\n\n'
            "from __future__ import annotations\n\n"
            "from typing import TYPE_CHECKING\n"
            "from flext_core.lazy import install_lazy_exports\n\n"
            "if TYPE_CHECKING:\n"
            + "".join(
                f"    import {provider}\n"
                for provider in sorted(set(bindings.values()))
            )
            + "".join(
                f"    {name} = {provider}.{name}\n"
                for name, provider in sorted(bindings.items())
            )
            + "\n__getattr__, __dir__ = install_lazy_exports(__name__, globals(), {\n"
            + "".join(
                f'    "{name}": "{provider}",\n'
                for name, provider in sorted(bindings.items())
            )
            + "})\n"
        )

    @staticmethod
    def _engine_import(
        module: p.Infra.RopeSourceModule,
        provider: str,
        name: str,
        *,
        before: int | None = None,
    ) -> bool:
        """Return whether one effective import precedes its point of use."""
        index = module.get_source_binding_index()
        layouts = index.import_bindings().get(name, ())
        return (
            len(layouts) == 1
            and FlextInfraUtilitiesRopeRuntimeTypes.imported_name(
                module.get_scope().lookup(name)
            )
            and (
                before is None
                or (
                    layouts[0].region[1] <= before
                    and module.lines.get_line_start(
                        module.lines.get_line_number(layouts[0].region[0])
                    )
                    == layouts[0].region[0]
                )
            )
            and not layouts[0].level
            and layouts[0].module_name == provider
            and any(
                original == name and alias in {None, name}
                for original, alias, _ in layouts[0].aliases
            )
        )

    @classmethod
    def _engine_part(
        cls,
        module: p.Infra.RopeSourceModule,
        package: str,
        inventory: tuple[Mapping[tuple[str, str], str], dict[str, str], dict[str, str]],
    ) -> p.Result[str]:
        """Return the part with late references to the actual engine values."""
        library, _namespace = c.Infra.LAZY_ENGINE_DOMAINS[package]
        index = module.get_source_binding_index()
        edits: list[p.Infra.SourceRewrite] = []
        for layout, direct, guarded in index.import_contexts():
            provider = layout.module_name
            if guarded or layout.level:
                continue
            if not provider and any(
                name.partition(".")[0] == library for name, _, _ in layout.aliases
            ):
                return r[str].fail(f"{module.get_name()}: import of module {library}")
            if not provider or provider.partition(".")[0] != library:
                continue
            if not direct or "engine" in module.get_scope().get_names():
                return r[str].fail(
                    f"{module.get_name()}: ambiguous import of {provider}"
                )
            for name, alias, _ in layout.aliases:
                reads = cls._engine_reads(
                    module, package, (provider, name, alias or name), inventory
                )
                if reads.failure:
                    return r[str].from_failure(reads)
                edits.extend(reads.value)
            edits.append(
                m.Infra.SourceRewrite(
                    start=layout.region[0], end=layout.region[1], text=""
                )
            )
        if not edits:
            return r[str].ok(module.source_code)
        source = FlextInfraUtilitiesRopeRuntime.changed_source(
            module.source_code, edits
        )
        patch = FlextInfraUtilitiesRopeModulePatch
        with patch.candidate_module(module, source) as updated:
            source = patch.ensure_from_import(updated, module=package, name="engine")
        if not any(edit.text.startswith("t.") for edit in edits):
            return r[str].ok(source)
        return cls._typed_engine_part(module, source, package.partition(".")[0])

    @classmethod
    def _typed_engine_part(
        cls, module: p.Infra.RopeSourceModule, source: str, namespace: str
    ) -> p.Result[str]:
        """Return the part with its package type namespace and postponed annotations."""
        if not cls._engine_import(module, "__future__", "annotations"):
            return r[str].fail(f"{module.get_name()}: evaluated engine annotation")
        if "t" in module.get_scope().get_names():
            if not cls._engine_import(module, namespace, "t"):
                return r[str].fail(f"{module.get_name()}: conflicting type binding t")
            return r[str].ok(source)
        patch = FlextInfraUtilitiesRopeModulePatch
        with patch.candidate_module(module, source) as updated:
            return r[str].ok(
                patch.ensure_from_import(updated, module=namespace, name="t")
            )

    @staticmethod
    def _engine_reads(
        module: p.Infra.RopeSourceModule,
        package: str,
        binding: tuple[str, str, str],
        inventory: tuple[Mapping[tuple[str, str], str], dict[str, str], dict[str, str]],
    ) -> p.Result[tuple[p.Infra.SourceRewrite, ...]]:
        """Return edits for one import without changing similarly named locals."""
        aliases, missing, bindings = inventory
        provider, name, bound = binding
        index = module.get_source_binding_index()
        result = r[tuple[p.Infra.SourceRewrite, ...]]
        site = f"{module.get_name()}: {provider}.{name} as {bound}"
        if (
            name == "*"
            or len(index.import_bindings().get(bound, ())) != 1
            or index.quoted_annotation_references(bound)
            or bound in (module.get_string_sequence(c.Infra.DUNDER_ALL) or ())
            or bindings.setdefault(name, provider) != provider
        ):
            return result.fail(f"{site}: ambiguous binding or reexport")
        edits: list[p.Infra.SourceRewrite] = []
        for ref in index.name_references(bound):
            ctx = ref.context
            if (
                ctx.access != "read"
                or ctx.structural_scope.get_kind() != c.Infra.RopeScopeKind.FUNCTION
                or ctx.environment.lookup("engine") is not None
            ):
                return result.fail(f"{site}: eager or shadowed binding")
            text = f"engine.{name}"
            if ctx.role in c.Infra.ROPE_ANNOTATION_ROLES:
                if ctx.environment.lookup("t") is not module.get_scope().lookup("t"):
                    return result.fail(f"{site}: type namespace shadowed")
                key = aliases.get((provider, name))
                if key is None:
                    missing[name] = provider
                    key = f"{package.rsplit('.', 1)[1][1:].title()}Engine{name}"
                text = f"t.{c.Infra.LAZY_ENGINE_DOMAINS[package][1]}.{key}"
            elif ctx.role not in {"function-body", "comprehension-inner"}:
                return result.fail(f"{site}: evaluated in {ctx.role}")
            edits.append(m.Infra.SourceRewrite(start=ref.start, end=ref.end, text=text))
        return result.ok(tuple(edits))

    @classmethod
    def _engine_facade(
        cls,
        project: p.Infra.RopeProject,
        facade: Path,
        domain: Path,
        owner: p.Infra.RopeSourceClass,
        groups: Sequence[p.Infra.RopeSourceClass],
    ) -> p.Result[str]:
        """Replace authenticated call groups with their native component MRO.

        Returns:
            The inherited facade or the original owner refusal.

        """
        module = FlextInfraUtilitiesRopeRuntime.require_source_module(
            owner.get_module()
        )
        name = owner.get_name()
        if not project.source_query(domain / "engine.py", "isfile"):
            return r[str].fail(f"{facade}: {name} needs engine import normalization")
        if not groups:
            return cls.facade_component_source(
                project, facade, domain, family=c.Infra.FacadeFamily.U, owner_name=name
            )
        if not module.source_code.startswith(c.Infra.AUTOGEN_MARKER):
            return r[str].fail(f"{facade}: {name} has authored call groups")
        source = cls._without_domain(module, owner, groups, domain)
        source = FlextInfraUtilitiesRopeModulePatch.prune_released_imports(
            module, source
        )
        plans = FlextInfraUtilitiesWorkspaceSnapshot.workspace_declared_sources(
            Path(project.root.real_path), (), {facade: source}, source_project=project
        )
        with project.source_view(declared_files=plans, additional_source_folders=None):
            return cls.facade_component_source(
                project, facade, domain, family=c.Infra.FacadeFamily.U, owner_name=name
            )

    @classmethod
    def _published(
        cls,
        owner: p.Infra.RopeSourceClass,
        declared: Sequence[tuple[Path, p.Infra.RopeSourceClass]],
        groups: Sequence[p.Infra.RopeSourceClass],
        scope: tuple[Path, str, AbstractSet[Path]],
    ) -> tuple[p.Infra.RopeSourceClass, ...]:
        """Select the parts that a subfacade offers.

        Returns:
            Each part it inherits, calls, or received in this very run, with their
            ancestors, and the facade of each nested domain that they fill. The whole
            domain for a subfacade that offers nothing yet.

        """
        domain, package, adopts = scope
        if not (groups or cls._functions(owner) or cls._composes(owner, domain)):
            return tuple(part for _path, part in declared)
        opened = {
            FlextInfraUtilitiesRopeImports.called_part(item, package)
            for group in groups
            for item in cls._functions(group)
        }
        roots = (
            owner,
            *(
                part
                for path, part in declared
                if part.get_name() in opened
                or any(path.is_relative_to(adopted) for adopted in adopts)
            ),
        )
        reached = {
            id(ancestor)
            for klass in roots
            for ancestor in (klass, *cls._native_ancestors(klass))
        }
        return tuple(
            part
            for path, part in declared
            if id(part) in reached or cls._composes_nested(path, part, reached)
        )

    @classmethod
    def _composes_nested(
        cls, path: Path, part: p.Infra.RopeSourceClass, reached: AbstractSet[int]
    ) -> bool:
        """Whether a part is the facade of a nested domain that is all published.

        It stands for the parts it composes, and adds no name of its own.

        Returns:
            True when it declares nothing and every class it inherits is published.

        """
        nested = path.with_name(f"_{path.stem}")
        ancestors = tuple(
            ancestor
            for ancestor in cls._native_ancestors(part)
            if FlextInfraUtilitiesRopeRuntimeTypes.py_class(ancestor)
        )
        return (
            not part.get_scope().get_defined_names()
            and {id(ancestor) for ancestor in ancestors} <= reached
            and any(
                resource is not None and Path(resource.real_path).is_relative_to(nested)
                for ancestor in ancestors
                for resource in (ancestor.get_module().get_resource(),)
            )
        )

    @staticmethod
    def _unheaded(source: str) -> str:
        """Take the generated header off.

        Returns:
            The source that follows it.

        """
        marked = source.startswith(c.Infra.AUTOGEN_MARKER)
        return source.partition("\n")[2] if marked else source

    @classmethod
    def _headed(
        cls,
        current: p.Infra.RopeSourceModule,
        source: str,
        owner_name: str,
        package: str,
    ) -> p.Result[str]:
        """Mark a subfacade that holds nothing but generated calls.

        The import law and Ruff admit an import inside a method only under this
        marker, so a call never stands beside what an author wrote.

        Returns:
            The source with the generated header, or the line that an author wrote.

        """
        body = cls._unheaded(source)
        module = FlextInfraUtilitiesRopeRuntimeModules.build_string_module(None, body)
        found = cls._authored_text(module, owner_name, package)
        if found is None:
            return r[str].ok(f"{c.Infra.AUTOGEN_HEADER}\n{body}")
        lines = [line.strip() for line in current.source_code.splitlines()]
        return r[str].fail(
            cls._site(
                current,
                lines.index(found) + 1 if found in lines else 1,
                f"{found or owner_name}: authored beside generated calls; move it to a"
                " part",
            )
        )

    @classmethod
    def _authored_text(
        cls, module: p.Infra.RopeSourceModule, owner_name: str, package: str
    ) -> str | None:
        """Find what does not have the form that a generator writes.

        Returns:
            The first line that an author wrote, empty for a missing summary or
            export; none for imports, classes of calls, the subfacade that inherits
            just those classes, and its export.

        """
        groups = tuple(
            scope.pyobject
            for scope in module.get_scope().get_scopes()
            if FlextInfraUtilitiesRopeRuntimeTypes.py_class(scope.pyobject)
            and cls._functions(scope.pyobject)
            and not cls._authored_statements(scope.pyobject, package)
        )
        index = module.get_source_binding_index()
        covered = {
            line
            for group in groups
            for line in cls._region_lines(
                module, index.class_layout(group.get_scope()).region
            )
        }
        bases = r",\s*".join(sorted(re.escape(item.get_name()) for item in groups))
        literal = r'r?""".*"""'
        expected = [
            literal,
            rf"class {owner_name}\(\s*{bases},?\s*\):",
            rf"__all__(?::[^=]+)? = [\[(]\s*\"{owner_name}\",?\s*[\])]",
        ]
        expected.insert(2, literal)
        decorator = "@final"
        for statement in FlextInfraUtilitiesRopeStructure.logical_statements(
            module.source_code
        ):
            lines = range(statement.line, statement.end_line + 1)
            text = statement.text.strip()
            if not covered.isdisjoint(lines):
                continue
            covered.update(lines)
            if FlextInfraUtilitiesRopeStructure.opens_type_checking(text) or (
                statement.category in cls._IMPORTS
                and (statement.type_checking_guarded or not statement.indent)
            ):
                continue
            if text.startswith("@"):
                decorator = text
                continue
            if not expected or not re.fullmatch(expected.pop(0), text, re.DOTALL):
                return text.partition("\n")[0]
            if decorator != "@final":
                return decorator
        loose = (
            line.strip()
            for number, line in enumerate(module.source_code.splitlines(), 1)
            if number not in covered and line.strip()
        )
        return next(loose, "" if expected else None)

    @staticmethod
    def _region_lines(
        module: p.Infra.RopeSourceModule, region: tuple[int, int]
    ) -> range:
        """Number the lines that a source region covers.

        Returns:
            Every line from its first character to its last one.

        """
        first, last = region
        lines = module.lines
        return range(
            lines.get_line_number(first),
            lines.get_line_number(max(first, last - 1)) + 1,
        )

    @classmethod
    def _authored_statements(
        cls, group: p.Infra.RopeSourceClass, package: str
    ) -> Sequence[str]:
        """Name what a class of calls holds beside generated calls.

        Returns:
            Each other operation by its name, and each other statement by its line.

        """
        module = FlextInfraUtilitiesRopeRuntimeTypes.require_source_module(
            group.get_module()
        )
        layout = module.get_source_binding_index().class_layout(group.get_scope())
        lines = cls._region_lines(module, layout.region)
        texts = [module.lines.get_line(line) for line in lines]
        statements = FlextInfraUtilitiesRopeStructure.logical_statements(
            "\n".join(texts)
        )
        body = tuple(statement for statement in statements if statement.indent)
        name = group.get_name()
        summary = f'"""Calls to ``{name.removeprefix("_")}``."""'
        found = [
            item.get_name()
            for item in cls._functions(group)
            if cls._decorators(item) - {"staticmethod", "overload"}
            or not (
                cls._stubbed(item)
                if "overload" in cls._decorators(item)
                else FlextInfraUtilitiesRopeImports.called_part(item, package)
            )
        ]
        level = body[0].indent if body else 0
        found.extend(
            f"line {lines.start + statement.line - 1}"
            for place, statement in enumerate(body)
            if statement.indent == level
            and not statement.text.lstrip().startswith(("def ", "async def ", "@"))
            and (place or statement.text.strip() != summary)
        )
        covered = {
            line
            for statement in statements
            if cls._COMMENT.sub(r"\1", statement.text) == statement.text
            for line in range(statement.line, statement.end_line + 1)
        }
        found.extend(
            f"line {lines.start + line - 1}"
            for line, text in enumerate(texts, 1)
            if text.strip() and line not in covered
        )
        if texts[0].rstrip() != f"class {name}:" or cls._decorators(group):
            found.append(f"line {lines.start}")
        return found

    @classmethod
    def _stubbed(cls, function: p.Infra.RopeSourceFunction) -> bool:
        """Whether an overload only declares its signature.

        Returns:
            True when nothing but an ellipsis follows the signature.

        """
        header = cls._header(function)
        if header.failure:
            return False
        lines = function.get_module().lines
        start, signature = header.value
        rest = function.get_module().source_code[
            start + len(signature) : lines.get_line_end(function.get_scope().get_end())
        ]
        return "".join(rest.split()) == ":..."

    @classmethod
    def _opening_nothing(
        cls, module: p.Infra.RopeSourceModule, source: str, package: str
    ) -> p.Result[str]:
        """Accept the final source of a subfacade only if it opens no part.

        Only a generated call imports a part inside its body: the import law moves
        any other inline import to the top, where it opens the part. The code of an
        author that uses a part belongs to a part.

        Returns:
            The source, or the line in the current file of each import that opens
            a part with the subfacade or binds the private folder itself.

        """
        kept = {
            route
            for route, _line, _reason in cls._opened_parts(
                FlextInfraUtilitiesRopeRuntimeModules.build_string_module(None, source),
                package,
            )
        }
        found = "\n".join(
            cls._site(
                module,
                line,
                f"{reason}; move the code that uses it to a part",
            )
            for route, line, reason in cls._opened_parts(module, package)
            if route in kept
        )
        return r[str].fail(found) if found else r[str].ok(source)

    @staticmethod
    def _opened_parts(
        module: p.Infra.RopeSourceModule, package: str
    ) -> Sequence[tuple[str, int, str]]:
        """Find what a subfacade imports of its domain outside the call form.

        Whatever stands outside a function runs when the module loads, under any
        block and in any class body, and the import law moves there what an authored
        function imports. The type checker's imports open nothing.

        Returns:
            The name that each import reaches, its line and its fault.

        """
        index = module.get_source_binding_index()
        guarded = {
            line
            for statement in FlextInfraUtilitiesRopeStructure.logical_statements(
                module.source_code
            )
            if statement.type_checking_guarded
            or FlextInfraUtilitiesRopeStructure.opens_type_checking(statement.text)
            for line in range(statement.line, statement.end_line + 1)
        }

        def called(line: int) -> bool:
            function = module.get_scope().get_inner_scope_for_line(line).pyobject
            return (
                FlextInfraUtilitiesRopeRuntimeTypes.py_function(function)
                and FlextInfraUtilitiesRopeImports.called_part(function, package)
                is not None
            )

        folders = package.split(".")
        found: list[tuple[str, int, str]] = []
        for layout in index.import_layouts():
            line = module.lines.get_line_number(layout.region[0])
            if line in guarded:
                continue
            # The subfacade stands beside the private folder.
            above = folders[: -layout.level] if layout.level else []
            for imported, _alias, _span in layout.aliases:
                route = ".".join(filter(None, (*above, layout.module_name, imported)))
                if route == package or (
                    not (layout.module_name or layout.level)
                    and route.startswith(f"{package}.")
                ):
                    found.append((
                        route,
                        line,
                        f"{folders[-1]}: read as a module object",
                    ))
                elif route.startswith(f"{package}.") and not called(line):
                    found.append((
                        route,
                        line,
                        f"{imported}: opened outside a generated call",
                    ))
        return found

    @classmethod
    def _withdrawn(
        cls,
        project: p.Infra.RopeProject,
        owner: p.Infra.RopeSourceClass,
        groups: Sequence[p.Infra.RopeSourceClass],
        declared: Sequence[tuple[Path, p.Infra.RopeSourceClass]],
        names: AbstractSet[str],
    ) -> Iterator[str]:
        """Name each call whose operation left the parts the subfacade offers.

        An operation that no part declares is deleted: its call leaves as well,
        unless a module of this project still reads it.

        Yields:
            The line of the call, with the internal part that declares it now or
            the place of each read.

        """
        for group in groups:
            for item in cls._functions(group):
                name = item.get_name()
                if name in names or "overload" in cls._decorators(item):
                    continue
                kept = [
                    f"moved to {part.get_name()}, which the subfacade does not"
                    " publish; inherit that part, or move the operation back"
                    if name in part.get_scope().get_defined_names()
                    else f"{part.get_name()} inherits it from outside the domain,"
                    " where no call reaches it; move the operation back"
                    for _path, part in declared
                    if name in part.get_attributes()
                ]
                read = re.compile(rf"\.\s*{name}\b")
                reasons = kept or [
                    f"deleted from its part, and still read {reader}"
                    for reader in (
                        *cls._outside_readers(
                            project,
                            (name, group.get_scope().get_names()[name]),
                            owner,
                            [
                                resource
                                for resource in project.get_python_files()
                                if read.search(
                                    project.source_text(Path(resource.real_path))
                                )
                            ],
                            "",
                        ),
                        *cls._unresolved_readers(project, name, owner),
                    )
                ]
                for reason in reasons:
                    yield cls._site(
                        group.get_module(),
                        item.get_scope().get_start(),
                        f"{name}: {reason}",
                    )

    @classmethod
    def _merged_imports(
        cls,
        module: p.Infra.RopeSourceModule,
        rendered: Mapping[
            str, p.Result[tuple[str, Mapping[str, p.Infra.RopeImportInfo]]]
        ],
    ) -> tuple[Mapping[str, p.Infra.RopeImportInfo], Sequence[str]]:
        """Join what the signatures read into the module of the subfacade.

        Returns:
            The import of each name, and each name that already means another
            object there or in another part.

        """

        def named(statement: str, binding: str) -> p.Infra.RopePyObject:
            source = FlextInfraUtilitiesRopeRuntimeModules.build_string_module(
                None, f"{statement}\n"
            )
            return source.get_attributes()[binding].get_object()

        bound = module.get_attributes()
        routes = {
            alias or imported.partition(".")[0]: (layout.module_name, imported, span)
            for layout in module.get_source_binding_index().import_layouts()
            for imported, alias, span in layout.aliases
        }
        imports: dict[str, p.Infra.RopeImportInfo] = {}
        clashes: list[str] = []
        for name, item in rendered.items():
            for binding, information in item.value[1].items():
                statement = information.get_import_statement()
                known = imports.setdefault(binding, information)
                if known.get_import_statement() != statement:
                    clashes.append(f"{name}: another part binds {binding} differently")
                if binding not in bound:
                    continue
                source, imported, span = routes.get(binding, (None, "", None))
                route = (
                    f"from {source} import {imported}"
                    if source
                    else f"import {imported}"
                )
                if statement.partition(" as ")[0] != route and (
                    bound[binding].get_object() is not named(statement, binding)
                ):
                    _origin, line = bound[binding].get_definition_location()
                    if span is not None:
                        line = module.lines.get_line_number(span[0])
                    clashes.append(
                        cls._site(
                            module,
                            line,
                            f"{name}: the subfacade binds another {binding}",
                        )
                    )
        return imports, clashes

    @classmethod
    def subfacade_form(
        cls, project: p.Infra.RopeProject, facade: Path, domain: Path, owner_name: str
    ) -> Literal["calls", "parts", "own", "empty"]:
        """Tell how a subfacade publishes its domain in the bound source view.

        Returns:
            Calls also when an author changed one since; own for a subfacade that
            only declares its operations; empty for one that offers nothing yet.

        """
        module = FlextInfraUtilitiesRopeRuntimeTypes.require_source_module(
            project.get_pymodule(
                FlextInfraUtilitiesRopeRuntimeModules.file_resource_at(project, facade)
            )
        )
        owner = module.get_attributes()[owner_name].get_object()
        if not FlextInfraUtilitiesRopeRuntimeTypes.py_class(owner):
            return "empty"
        called = cls._call_groups(
            owner,
            tuple(
                part
                for _path, part in cls.facade_component_declarations(project, domain)
            ),
            f"{module.get_name().rpartition('.')[0]}.{domain.name}",
        )
        if called.failure or called.value:
            return "calls"
        if cls._composes(owner, domain):
            return "parts"
        return "own" if cls._functions(owner) else "empty"

    @classmethod
    def _composes(cls, owner: p.Infra.RopeSourceClass, domain: Path) -> bool:
        """Whether a class inherits a part of the domain, directly or not.

        Returns:
            True when a module of the domain declares one of its ancestors.

        """
        return any(
            (resource := ancestor.get_module().get_resource()) is not None
            and Path(resource.real_path).is_relative_to(domain)
            for ancestor in cls._native_ancestors(owner)
            if FlextInfraUtilitiesRopeRuntimeTypes.py_class(ancestor)
        )

    @classmethod
    def _with_imports(
        cls,
        project: p.Infra.RopeProject,
        facade: Path,
        source: str,
        imports: Mapping[str, p.Infra.RopeImportInfo],
    ) -> str:
        """Bind what the signatures read, at runtime only where Python reads it.

        An annotation is never evaluated, so its import stays under the typing
        guard: a subfacade must not load the libraries of its parts.

        Returns:
            The source with every import it lacked.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        module = runtime.build_string_module(None, source)
        index = module.get_source_binding_index()
        # An indented import is guarded: the type checker sees it, a default not.
        bound = {
            alias or imported.partition(".")[0]: source[: layout.region[0]].endswith(
                "\n"
            )
            for layout in index.import_layouts(scope=module.get_scope())
            for imported, alias, _span in layout.aliases
        }
        read = cls._evaluated_names(
            module,
            (
                function
                for item in module.get_scope().get_scopes()
                if FlextInfraUtilitiesRopeRuntimeTypes.py_class(item.pyobject)
                for function in cls._functions(item.pyobject)
            ),
        )
        missing = {
            binding: information
            for binding, information in imports.items()
            if not bound.get(binding) and (binding in read or binding not in bound)
        }
        evaluated = {
            binding: information
            for binding, information in missing.items()
            if binding in read
        }
        if typed := "".join(
            f"    {information.get_import_statement()}\n"
            for binding, information in missing.items()
            if binding not in evaluated
        ):
            guard = "TYPE_CHECKING"
            evaluated[guard] = runtime.from_import("typing", 0, ((guard, None),))
            header = f"if {guard}:\n"
            place = source.find(f"\n{header}")
            if place < 0:
                place = max(
                    layout.region[1]
                    for layout in index.import_layouts(scope=module.get_scope())
                )
                typed = f"\n\n{header}{typed}"
            else:
                place += len(header) + 1
            source = f"{source[:place]}{typed}{source[place:].lstrip(chr(10))}"
        return cls._facade_sorted_imports(
            project,
            facade,
            runtime.file_resource_at(project, facade),
            source,
            tuple(evaluated.values()),
        )

    @classmethod
    def _call_groups(
        cls,
        owner: p.Infra.RopeSourceClass,
        parts: Sequence[p.Infra.RopeSourceClass],
        package: str,
    ) -> p.Result[tuple[p.Infra.RopeSourceClass, ...]]:
        """Find the classes of calls a former run wrote beside the subfacade.

        Returns:
            Each class of calls, or the refusal of one that an author changed.

        """
        called = FlextInfraUtilitiesRopeImports.called_part
        names = {f"_{part.get_name()}" for part in parts}
        groups = tuple(
            scope.pyobject
            for scope in owner.get_module().get_scope().get_scopes()
            if FlextInfraUtilitiesRopeRuntimeTypes.py_class(scope.pyobject)
            and scope.pyobject is not owner
            and (
                scope.pyobject.get_name() in names
                or any(called(item, package) for item in cls._functions(scope.pyobject))
            )
        )
        mixed = ", ".join(
            f"{group.get_name()}.{item}"
            for group in groups
            for item in cls._authored_statements(group, package)
        )
        result_type = r[tuple[p.Infra.RopeSourceClass, ...]]
        if mixed:
            return result_type.fail(f"authored among generated calls: {mixed}")
        return result_type.ok(groups)

    @classmethod
    def _evaluated_names(
        cls,
        module: p.Infra.RopeSourceModule,
        functions: Iterable[p.Infra.RopeSourceFunction],
    ) -> AbstractSet[str]:
        """Name what Python evaluates while it defines the operations.

        Returns:
            The names each decorator and each parameter default reads.

        """
        offset = FlextInfraUtilitiesRopeRuntimeModules.source_offset
        index = module.get_source_binding_index()
        found: set[str] = set()
        for function in functions:
            found |= cls._decorators(function)
            for value in function.get_parameter_defaults().values():
                first = offset(module.source_code, value)
                last = offset(module.source_code, value, end=True)
                found.update(
                    name
                    for name in index.accessed_names()
                    if any(
                        first <= reference.start < last
                        for reference in index.name_references(name)
                    )
                )
        return found

    @classmethod
    def _called_operation(cls, value: p.Infra.RopePyObject) -> p.Infra.RopePyObject:
        """Follow the generated calls of a nested subfacade to the operation.

        Returns:
            The operation a part implements, or the value itself.

        """
        while FlextInfraUtilitiesRopeRuntimeTypes.py_function(value):
            layouts = (
                value
                .get_module()
                .get_source_binding_index()
                .import_layouts(scope=value.get_scope())
            )
            package = layouts[0].module_name if len(layouts) == 1 else None
            name = (
                None
                if package is None
                else FlextInfraUtilitiesRopeImports.called_part(value, package)
            )
            if name is None:
                break
            part = value.get_scope().get_names()[name].get_object()
            value = part.get_attributes()[value.get_name()].get_object()
        return value

    @staticmethod
    def _public_origin(name: str, binding: p.Infra.RopePyName, domain: Path) -> bool:
        """Whether a member is public and declared by a module of the domain.

        Returns:
            True when only a part of the domain declares the member.

        """
        origin, _line = binding.get_definition_location()
        resource = None if origin is None else origin.get_resource()
        return (
            not name.startswith("_")
            and resource is not None
            and Path(resource.real_path).is_relative_to(domain)
        )

    @classmethod
    def _outside_readers(
        cls,
        project: p.Infra.RopeProject,
        member: tuple[str, p.Infra.RopePyName],
        owner: p.Infra.RopeSourceClass,
        readers: Sequence[p.Infra.RopeFile],
        added: str,
    ) -> Iterator[str]:
        """Find who reads, through the subfacade, what only the part has.

        A reader that names the part itself, or a class that inherits the part
        without the subfacade, is served.

        Yields:
            Where each read stands.

        """
        name, binding = member
        types = FlextInfraUtilitiesRopeRuntimeTypes
        origin, line = binding.get_definition_location()
        declaring = None if origin is None else origin.get_resource()
        if not readers or origin is None or declaring is None or line is None:
            return
        module = types.require_source_module(origin)
        start = module.lines.get_line_start(line)
        offsets = FlextInfraUtilitiesRopeAst.name_offsets(module.source_code, name)
        for location in FlextInfraUtilitiesRopeImports.find_occurrences(
            project,
            declaring,
            next(offset for offset in offsets if offset >= start),
            resources=readers,
            options=m.Infra.RopeOccurrenceOptions(unsure=name.startswith("_")),
        ):
            resource = location.resource
            if resource is None:
                continue
            reader = types.require_source_module(project.get_pymodule(resource))
            text = reader.source_code
            start, end = location.region
            if (
                re.match(added, text[end:])
                and re.search(r"\.[ \t]*$", text[:start])
                and not cls._reads_beside(reader, start, owner)
            ):
                yield f"from {resource.path}:{location.lineno}"

    @classmethod
    def _unresolved_readers(
        cls, project: p.Infra.RopeProject, name: str, owner: p.Infra.RopeSourceClass
    ) -> Iterator[str]:
        """Find the reads of one operation that Rope resolves to nothing.

        They are ``super()`` in an heir of the subfacade, and the text of the name
        given to ``getattr`` and its like, whatever object it asks.

        Yields:
            Where each read stands.

        """
        first = FlextInfraUtilitiesFacadeComponents.FIRST_ARGUMENT
        asked = re.compile(
            rf"""(?P<heir>super\(\s*\)\s*\.\s*{name}\b)"""
            rf"""|attr(?:getter\(|\(\s*{first},)\s*(?P<quote>["']){name}(?P=quote)"""
        )
        for resource in project.get_python_files():
            text = project.source_text(Path(resource.real_path))
            for found in asked.finditer(text):
                line = text.count("\n", 0, found.end()) + 1
                if found["heir"] is not None:
                    scope: p.Infra.RopeScope | None = (
                        project
                        .get_pymodule(resource)
                        .get_scope()
                        .get_inner_scope_for_line(line)
                    )
                    while scope is not None and scope.get_kind() != "Class":
                        scope = scope.parent
                    heir = None if scope is None else scope.pyobject
                    if (
                        not FlextInfraUtilitiesRopeRuntimeTypes.py_class(heir)
                        or owner not in heir.get_mro()
                    ):
                        continue
                yield f"from {resource.path}:{line}"

    @classmethod
    def _reads_beside(
        cls,
        reader: p.Infra.RopeSourceModule,
        place: int,
        owner: p.Infra.RopeSourceClass,
    ) -> bool:
        """Whether the receiver of one read reaches the part without the subfacade.

        The receiver is a class by its name, or the class around the read by the
        first parameter of its method.

        Returns:
            True for a class that has the member and not the subfacade. A variable
            may hold either.

        """
        receiver = re.search(r"(\w+)\s*\.\s*$", reader.source_code[:place])
        if receiver is None:
            return False
        name = receiver[1]
        first, last = reader.logical_lines.logical_line_in(
            reader.lines.get_line_number(place)
        )
        lines = reader.lines
        if re.search(
            rf"\blambda\b[^:]*\b{name}\b|\bfor\s(?:(?!\sin\s).)*\b{name}\b",
            reader.source_code[lines.get_line_start(first) : lines.get_line_end(last)],
            re.DOTALL,
        ):
            return False
        scope: p.Infra.RopeScope | None = reader.get_scope().get_inner_scope_for_line(
            reader.lines.get_line_number(place)
        )
        while scope is not None and (
            scope.get_kind() not in {"Function", "Module"}
            or name not in scope.get_names()
        ):
            scope = scope.parent
        if scope is None:
            return False
        types = FlextInfraUtilitiesRopeRuntimeTypes
        klass = scope.get_names()[name].get_object()
        if types.py_function(holder := scope.pyobject) and (
            holder.get_kind() in {"classmethod", "method"}
            and holder.get_param_names()[:1] == [name]
        ):
            klass = cls._declaring_scope(holder).pyobject
        elif types.assigned_name(binding := scope.get_names()[name]) or (
            types.parameter_name(binding)
        ):
            return False
        return (
            types.py_class(klass)
            and klass is not owner
            and owner not in klass.get_mro()
        )

    @classmethod
    def _unanswered(
        cls,
        project: p.Infra.RopeProject,
        owner: p.Infra.RopeSourceClass,
        domain: Path,
        answered: AbstractSet[str],
    ) -> Iterator[str]:
        """Find the names that leave the subfacade with its parts.

        The readers of a public name may live in another repository, so none is
        looked for. A private name, or what a cache adds to an operation, leaves
        only when no module reads it from a class that may be the subfacade, or by
        its name in a string. What the subfacade declares, or a
        base outside the domain gives it, stays.

        Yields:
            The place of each name, with what keeps a call from answering.

        """
        own = owner.get_module().get_resource()
        facade = None if own is None else Path(own.real_path)
        kept = {
            name
            for base in owner.get_superclasses()
            if FlextInfraUtilitiesRopeRuntimeTypes.py_class(base)
            and (resource := base.get_module().get_resource()) is not None
            and Path(resource.real_path) != facade
            and not Path(resource.real_path).is_relative_to(domain)
            for name in base.get_attributes()
        }
        kept.update(owner.get_scope().get_defined_names())
        added = r"\s*\.\s*(?:cache_\w+|__wrapped__)"
        read = re.compile(rf"\.\s*(\w+)(?=({added})?)")
        spelled: dict[tuple[str, bool], list[p.Infra.RopeFile]] = {}
        quoted: dict[str, str] = {}
        for resource in project.get_python_files():
            text = project.source_text(Path(resource.real_path))
            for name, extra in set(read.findall(text)):
                for cached in {False, bool(extra)}:
                    spelled.setdefault((name, cached), []).append(resource)
            for found in cls._QUOTED.finditer(text):
                line = text.count("\n", 0, found.start()) + 1
                quoted.setdefault(found[2], f"from {resource.path}:{line}")
        for name, binding in sorted(owner.get_attributes().items()):
            origin, line = binding.get_definition_location()
            resource = None if origin is None else origin.get_resource()
            # A bare annotation binds nothing: its composer supplies the member.
            if (
                name.startswith("__")
                or name in kept
                or line is None
                or resource is None
                or Path(resource.real_path) == facade
            ):
                continue
            if name in answered or name.startswith("_"):
                cached = name in answered
                for reader in cls._outside_readers(
                    project,
                    (name, binding),
                    owner,
                    spelled.get((name, cached), ()),
                    added if cached else "",
                ):
                    yield cls._site(origin, line, f"{name}: a call hides it {reader}")
                if not cached and name in quoted:
                    yield cls._site(
                        origin, line, f"{name}: a call hides it {quoted[name]}"
                    )
                continue
            reason = (
                "a call cannot answer for it"
                if Path(resource.real_path).is_relative_to(domain)
                else "inherited from outside the domain"
            )
            yield cls._site(origin, line, f"{name}: {reason}")

    @classmethod
    def _suppliers(
        cls, part: p.Infra.RopeSourceClass
    ) -> Mapping[str, p.Infra.RopeSourceClass | None]:
        """Name the class that answers for each member of a part at runtime.

        Returns:
            The first class of its MRO that declares the member; none for a
            member that is only declared to the type checker.

        """
        answered: dict[str, p.Infra.RopeSourceClass | None] = {}
        for ancestor in part.get_consistent_mro() or ():
            if not FlextInfraUtilitiesRopeRuntimeTypes.py_class(ancestor):
                continue
            type_only = cls._facade_type_only_members(ancestor)
            for name in ancestor.get_scope().get_defined_names():
                if name in type_only:
                    answered.setdefault(name, None)
                elif answered.get(name) is None:
                    answered[name] = ancestor
        return answered

    @classmethod
    def _borrowed(
        cls,
        function: p.Infra.RopeSourceFunction,
        own: Mapping[str, p.Infra.RopeSourceClass | None],
        heirs: Sequence[Mapping[str, p.Infra.RopeSourceClass | None]],
        authored: AbstractSet[str],
    ) -> AbstractSet[str]:
        """Find what an operation reads from a class other than its part.

        A part may expect the subfacade or a sibling part to supply a member, or
        an heir may override one. A call runs on the part alone and reaches
        neither. What a body does with its whole receiver, or with the class after
        its own, is not known here, so both are borrowed.

        Returns:
            The members its own body, or one it reaches, would answer otherwise.

        """
        borrowed: set[str] = set()
        read: set[str] = set()
        pending = [function]
        while pending:
            current = pending.pop()
            if cls._cooperates(current):
                borrowed.add("super()")
            for name in cls._receiver_reads(current) - read:
                read.add(name)
                supplier = own.get(name)
                if (
                    name == cls._WHOLE_RECEIVER
                    or name in authored
                    or (name in own and supplier is None)
                    or any(heir.get(name) is not supplier for heir in heirs)
                ):
                    borrowed.add(name)
                elif supplier is not None:
                    value = supplier.get_scope().get_names()[name].get_object()
                    if FlextInfraUtilitiesRopeRuntimeTypes.py_function(value):
                        pending.append(value)
        return borrowed

    @staticmethod
    def _cooperates(function: p.Infra.RopeSourceFunction) -> bool:
        """Whether an operation hands over to the next class of its caller.

        A call runs on the part alone, so ``super()`` there never reaches a
        class that the subfacade or its heirs place after the part.

        Returns:
            True when the body reads ``super`` without naming a class.

        """
        module = function.get_module()
        lines = module.lines
        scope = function.get_scope()
        first = lines.get_line_start(scope.get_start())
        last = lines.get_line_end(scope.get_end())
        return any(
            first <= reference.start < last
            and module.source_code[reference.end :].startswith("()")
            for reference in module.get_source_binding_index().name_references("super")
        )

    @classmethod
    def _answering_part(
        cls,
        holders: Sequence[tuple[p.Infra.RopeSourceClass, p.Infra.RopeSourceFunction]],
        authored: AbstractSet[str],
        offered: AbstractSet[str],
    ) -> tuple[p.Infra.RopeSourceClass, AbstractSet[str]]:
        """Elect the lowest part that answers as every one of its heirs would.

        The part that declares the operation opens the fewest modules. An heir
        that supplies or overrides what the operation reads answers instead.

        Returns:
            The part, with what even it borrows from the class that composes it.

        """
        suppliers = {id(part): cls._suppliers(part) for part, _value in holders}
        borrowed: AbstractSet[str] = frozenset()
        elected = holders[0][0]
        for elected, function in sorted(
            holders,
            key=lambda item: sum(other in item[0].get_mro() for other, _ in holders),
        ):
            borrowed = cls._borrowed(
                function,
                suppliers[id(elected)],
                tuple(
                    suppliers[id(heir)]
                    for heir, _value in holders
                    if heir is not elected and elected in heir.get_mro()
                ),
                authored | (offered - suppliers[id(elected)].keys()),
            )
            if not borrowed:
                break
        return elected, borrowed

    @classmethod
    def _operations(
        cls,
        parts: Sequence[p.Infra.RopeSourceClass],
        domain: Path,
        authored: AbstractSet[str],
        offered: AbstractSet[str],
    ) -> tuple[
        Mapping[str, tuple[p.Infra.RopeSourceClass, p.Infra.RopeSourceFunction]],
        Mapping[str, str],
    ]:
        """Elect the part that answers each public name of the domain.

        A part that overrides an operation answers instead of its ancestor. A
        class or a value nested in a part is not an operation: it stays there.

        Returns:
            The part and function by name, and the fault of each name that has
            no single owner or reads beyond its part.

        """
        holders: dict[
            str, list[tuple[p.Infra.RopeSourceClass, p.Infra.RopePyObject]]
        ] = {}
        for part in parts:
            for name, binding in part.get_attributes().items():
                if name not in authored and cls._public_origin(name, binding, domain):
                    holders.setdefault(name, []).append((
                        part,
                        cls._called_operation(binding.get_object()),
                    ))
        elected: dict[
            str, tuple[p.Infra.RopeSourceClass, p.Infra.RopeSourceFunction]
        ] = {}
        gaps: dict[str, str] = {}
        offered = frozenset(offered).union(*(part.get_attributes() for part in parts))
        for name, found in sorted(holders.items()):
            effective = [
                (part, value)
                for part, value in found
                if not any(
                    other is not part and part in other.get_mro() and value is not held
                    for other, held in found
                )
            ]
            if len({id(value) for _part, value in effective}) != 1:
                first = effective[0][0]
                gaps[name] = cls._site(
                    *first.get_attributes()[name].get_definition_location(),
                    f"{name}: declared by"
                    f" {sorted(part.get_name() for part, _value in effective)}",
                )
                continue
            function = effective[0][1]
            if FlextInfraUtilitiesRopeRuntimeTypes.py_function(function):
                part, borrowed = cls._answering_part(
                    tuple((holder, function) for holder, _value in effective),
                    authored,
                    offered,
                )
                elected[name] = (part, function)
                if borrowed:
                    gaps[name] = "\n".join(
                        cls._site(
                            function.get_module(),
                            function.get_scope().get_start(),
                            f"{part.get_name()}.{name}: reads {member}, which the part"
                            " alone does not have",
                        )
                        for member in sorted(borrowed)
                    )
        return elected, gaps

    @classmethod
    def _member(
        cls,
        name: str,
        part: p.Infra.RopeSourceClass,
        function: p.Infra.RopeSourceFunction,
        package: str,
    ) -> p.Result[tuple[str, Mapping[str, p.Infra.RopeImportInfo]]]:
        """Render one operation with the contract its part declares.

        Returns:
            The method source and the imports its signature reads.

        """
        label = cls._site(
            function.get_module(),
            function.get_scope().get_start(),
            f"{part.get_name()}.{name}",
        )
        documentation = function.get_doc()
        result_type = r[tuple[str, Mapping[str, p.Infra.RopeImportInfo]]]
        if function.get_name() != name:
            return result_type.fail(f"{label}: another name of {function.get_name()}")
        if function.get_kind() not in {"classmethod", "staticmethod"}:
            return result_type.fail(f"{label}: an operation belongs to its class")
        contracts = r.traverse(
            tuple(
                scope.pyobject
                for scope in cls._declaring_scope(function).get_scopes()
                if scope.pyobject.get_name() == name
                and FlextInfraUtilitiesRopeRuntimeTypes.py_function(scope.pyobject)
            ),
            cls._operation_contract,
        )
        if contracts.failure:
            return result_type.fail(f"{label}: {contracts.error}")
        if any(
            argument == "part"
            for _role, argument in cls._operation_parameters(function)
        ):
            return result_type.fail(f"{label}: a parameter hides the called part")
        *overloads, (signature, _imports) = contracts.value
        silent = signature.endswith(("-> None", "-> NoReturn"))
        stated = (
            f"{cls._operation_documentation(documentation, silent=silent)}\n"
            if documentation
            else ""
        )
        body = indent(
            f"{stated}from {package} import {part.get_name()}\n\n"
            f"part = {part.get_name()}\n"
            f"{'' if silent else 'return '}"
            f"part.{name}({FlextInfraUtilitiesRopeImports.passed_arguments(function)})\n",
            "    ",
        )
        required = {
            binding: information
            for _signature, imports in contracts.value
            for binding, information in imports.items()
        }
        if overloads:
            required["overload"] = FlextInfraUtilitiesRopeRuntimeModules.from_import(
                "typing", 0, (("overload", None),)
            )
        stubs = "".join(
            f"@staticmethod\n@overload\n{stub}: ...\n\n" for stub, _imports in overloads
        )
        return result_type.ok((
            f"{stubs}@staticmethod\n{signature}:\n{body}",
            required,
        ))

    @staticmethod
    def _operation_documentation(documentation: str, *, silent: bool) -> str:
        """Repeat the summary of an operation; its part keeps the rest.

        The documentation law asks what a call returns unless the summary says
        so, and a summary that fills its line needs a section below it: the call
        then points to the part that documents it.

        Returns:
            The docstring literal, raw when the summary holds a backslash.

        """
        summary = cleandoc(documentation).partition("\n")[0]
        quoted = '"""' in summary
        prefix = "r" if "\\" in summary and not quoted else ""
        if quoted:
            summary = summary.replace("\\", "\\\\").replace('"""', '\\"\\"\\"')
        stated = silent or summary.partition(" ")[0] in {"Return", "Returns"}
        if stated and "\n" not in documentation.strip():
            return f'{prefix}"""{summary}"""'
        rest = (
            "The part documents the rest."
            if stated
            else "Returns:\n    The result of the part."
        )
        return f'{prefix}"""{summary}\n\n{rest}\n\n"""'

    @classmethod
    def _operation_parameters(
        cls, function: p.Infra.RopeSourceFunction
    ) -> tuple[tuple[str, str], ...]:
        """List what a caller passes, without the class receiver.

        Returns:
            The kind and name of each parameter.

        """
        return function.get_parameter_layout()[function.get_kind() == "classmethod" :]

    @classmethod
    def _operation_contract(
        cls, function: p.Infra.RopeSourceFunction
    ) -> p.Result[tuple[str, Mapping[str, p.Infra.RopeImportInfo]]]:
        """Copy the signature a caller sees, without the comments of its part.

        A context manager declares the generator it is written as; its caller
        sees the manager the decorator returns.

        Returns:
            The signature and the imports it reads.

        """
        result_type = r[tuple[str, Mapping[str, p.Infra.RopeImportInfo]]]
        header = cls._header(function)
        if header.failure:
            return result_type.from_failure(header)
        start, signature = header.value
        region = (start, start + len(signature))
        required: dict[str, p.Infra.RopeImportInfo] = {}
        omitted: list[tuple[int, int]] = []
        decorators = cls._decorators(function) - cls._PART_DECORATORS
        if decorators == {"contextmanager"}:
            manager = "AbstractContextManager"
            required[manager] = FlextInfraUtilitiesRopeRuntimeModules.from_import(
                "contextlib", 0, ((manager, None),)
            )
            signature, skipped, length = cls._managed(signature, manager)
            omitted.append((start + skipped, start + skipped + length))
        elif decorators:
            return result_type.fail(
                f"decorators {sorted(decorators)} have no call form"
            )
        if function.get_kind() == "classmethod":
            signature, first, last = cls._without_receiver(
                signature, function.get_param_names()[0]
            )
            omitted.append((start + first, start + last))
        return cls._signature_imports(function, region, omitted, required).map(
            lambda imports: (cls._COMMENT.sub(r"\1", signature), imports)
        )

    @staticmethod
    def _without_receiver(signature: str, name: str) -> tuple[str, int, int]:
        """Drop the first parameter, with the comma or the marker that it needs.

        A receiver that alone was positional-only takes its marker along. Rope
        blanks the strings and comments, whose brackets close nothing.

        Returns:
            The signature, and where the receiver started and ended.

        """
        code = str(
            FlextInfraUtilitiesRopeRuntimeModules.runtime_callable(
                "rope.base.simplify", "real_code"
            )(signature)
        )
        first = FlextInfraUtilitiesRopeAst.name_offsets(signature, name)[0]
        last, depth = first, 0
        while depth >= 0 and (depth or code[last] != ","):
            depth += (code[last] in "([{") - (code[last] in ")]}")
            last += depth >= 0
        marker = re.match(r",?(?:\s*/\s*,?)?", code[last:])
        others = signature[last + (marker.end() if marker else 0) :]
        return signature[:first] + others.lstrip(" "), first, last

    @staticmethod
    def _managed(signature: str, manager: str) -> tuple[str, int, int]:
        """Return the manager of what a generator signature yields.

        Returns:
            The signature, and where the generator it replaces starts and how
            long it is.

        """
        head, arrow, returned = signature.rpartition("->")
        generator, _opening, yielded = returned.rpartition("]")[0].partition("[")
        value = " ".join(yielded.split()).removesuffix(",")
        value = value.removesuffix(", None, None")
        return f"{head}{arrow} {manager}[{value}]", len(head + arrow), len(generator)

    @staticmethod
    def _header(function: p.Infra.RopeSourceFunction) -> p.Result[tuple[int, str]]:
        """Read the signature of a function as its author wrote it.

        Returns:
            The source offset and text, from ``def`` up to the closing colon.

        """
        module = function.get_module()
        lines = module.lines
        number = function.get_scope().get_start()
        text = lines.get_line(number).lstrip()
        if not text.startswith("def "):
            return r[tuple[int, str]].fail("an async operation has no call form")
        _first, last = module.logical_lines.logical_line_in(number)
        start = lines.get_line_end(number) - len(text)
        header = module.source_code[start : lines.get_line_end(last)].rstrip()
        header = header.removesuffix("...").rstrip()
        if not header.endswith(":"):
            return r[tuple[int, str]].fail("the signature does not end its line")
        return r[tuple[int, str]].ok((start, header.removesuffix(":")))

    @staticmethod
    def _decorators(
        owner: p.Infra.RopeSourceFunction | p.Infra.RopeSourceClass,
    ) -> AbstractSet[str]:
        """Name the decorators of a function or a class.

        Returns:
            The last name of each decorator.

        """
        module = FlextInfraUtilitiesRopeRuntimeTypes.require_source_module(
            owner.get_module()
        )
        number = owner.get_scope().get_start() - 1
        found: set[str] = set()
        while number > 0:
            number = module.logical_lines.logical_line_in(number)[0]
            text = module.lines.get_line(number).strip()
            if text.startswith("@"):
                found.add(text[1:].partition("(")[0].rpartition(".")[2].strip())
            elif text and not text.startswith("#"):
                break
            number -= 1
        return found

    @classmethod
    def _quoted_names(
        cls,
        module: p.Infra.RopeSourceModule,
        function: p.Infra.RopeSourceFunction,
        region: tuple[int, int],
    ) -> AbstractSet[str]:
        """Name what a signature reads inside a quoted annotation.

        A default and a literal type hold text, never a name.

        Returns:
            Each word of every other string.

        """
        offset = FlextInfraUtilitiesRopeRuntimeModules.source_offset
        source = module.source_code
        text = source[region[0] : region[1]]
        for value in function.get_parameter_defaults().values():
            first = offset(source, value) - region[0]
            last = offset(source, value, end=True) - region[0]
            text = f"{text[:first]}{' ' * (last - first)}{text[last:]}"
        text = re.sub(r"\bLiteral\s*\[[^\]]*\]", "", text)
        # Two words side by side are prose, such as the metadata of an annotation.
        return frozenset(
            word
            for found in cls._COMMENT.finditer(text)
            if found[1] and not re.search(r"\w\s+\w", found[1])
            for word in re.findall(r"\w+", found[1])
        )

    @staticmethod
    def _bound_imports(
        module: p.Infra.RopeSourceModule, names: Iterable[str]
    ) -> Mapping[str, p.Infra.RopeImportInfo]:
        """Read the one import that gives each name its value.

        A name that the module binds twice is not what one import gives, and a
        relative import means another module beside the subfacade.

        Returns:
            The absolute import of every other name.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        types = FlextInfraUtilitiesRopeRuntimeTypes
        scope = module.get_scope()
        bindings = module.get_source_binding_index().import_bindings(scope)
        found: dict[str, p.Infra.RopeImportInfo] = {}
        for name in names:
            layouts = bindings.get(name, ())
            if (
                len(layouts) != 1
                or layouts[0].level
                or types.assigned_name(scope.get_names()[name])
            ):
                continue
            alias = next(
                (imported, alias)
                for imported, alias, _span in layouts[0].aliases
                if name == (alias or imported.partition(".")[0])
            )
            found[name] = (
                runtime.from_import(layouts[0].module_name, 0, (alias,))
                if layouts[0].module_name
                else runtime.normal_import((alias,))
            )
        return found

    @classmethod
    def _signature_imports(
        cls,
        function: p.Infra.RopeSourceFunction,
        region: tuple[int, int],
        omitted: Sequence[tuple[int, int]],
        added: Mapping[str, p.Infra.RopeImportInfo],
    ) -> p.Result[Mapping[str, p.Infra.RopeImportInfo]]:
        """Resolve every module name the signature reads to its import.

        Returns:
            Each import by the name it binds, or the names that only the part
            or its module can resolve.

        """
        result_type = r[Mapping[str, p.Infra.RopeImportInfo]]
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        module = FlextInfraUtilitiesRopeRuntimeTypes.require_source_module(
            function.get_module()
        )
        index = module.get_source_binding_index()
        scope = module.get_scope()
        builtin = c.Infra.DUPLICATE_BUILTIN_NAMES
        rebound = builtin & scope.get_defined_names().keys()
        types = FlextInfraUtilitiesRopeRuntimeTypes

        def copied(reference: p.Infra.RopeSourceFragment) -> bool:
            return region[0] <= reference.start < region[1] and not any(
                first <= reference.start < last for first, last in omitted
            )

        quoted = cls._quoted_names(module, function, region)
        read = {
            name
            for name in scope.get_names().keys() - (builtin - rebound)
            if name in quoted
            or any(copied(reference) for reference in index.name_references(name))
        }
        required = {**added, **cls._bound_imports(module, read - rebound)}
        declaring = cls._declaring_scope(function)
        own = {
            name
            for name in declaring.get_defined_names()
            if name in quoted
            or any(
                copied(reference)
                for reference in index.name_references(name, declaring)
            )
        }
        evaluated = cls._evaluated_names(module, (function,))
        own |= {name for name in evaluated if re.fullmatch(r"__\w+__", name)}
        # A default is evaluated as the subfacade loads, and would open the part.
        exported = (
            frozenset(
                FlextInfraUtilitiesPythonModel.python_model_exports_tree(
                    module.get_ast()
                )
            )
            - evaluated
        )
        for name, binding in scope.get_defined_names().items():
            if (
                name in read - required.keys()
                and name in exported
                and types.py_class(binding.get_object())
            ):
                required[name] = runtime.from_import(
                    module.get_name().rpartition(".")[0], 0, ((name, None),)
                )
        if private := sorted((read - required.keys()) | own):
            return result_type.fail(
                f"the signature reads {private}, which only its module binds"
            )
        return result_type.ok(required)

    @classmethod
    def _without_domain(
        cls,
        module: p.Infra.RopeSourceModule,
        owner: p.Infra.RopeSourceClass,
        groups: Sequence[p.Infra.RopeSourceClass],
        domain: Path,
    ) -> str:
        """Drop the previous projection and every inherited domain part.

        Returns:
            The authored source of the subfacade.

        """
        layout = module.get_source_binding_index().class_layout(owner.get_scope())
        source = module.source_code
        inherited = [
            span
            for span, binding in layout.base_bindings
            if binding is not None
            and FlextInfraUtilitiesRopeRuntimeTypes.py_class(
                base := binding.get_object()
            )
            and (
                base in groups
                or (
                    (resource := base.get_module().get_resource()) is not None
                    and Path(resource.real_path).is_relative_to(domain)
                )
            )
        ]
        dropped = frozenset(source[start:end] for start, end in inherited)
        for span in sorted(inherited, reverse=True):
            source = cls._facade_without_base(source, span)
        source = cls._facade_without_empty_bases(source, layout.bases_insertion_offset)
        # Every group stands before the class that inherits it.
        for group in reversed(groups):
            first, last = (
                module.get_source_binding_index().class_layout(group.get_scope()).region
            )
            source = source[:first] + source[last:].lstrip("\n")
        return cls._facade_prune_dropped_imports(source, dropped, "")

    @staticmethod
    def _with_groups(
        source: str, owner_name: str, members: Mapping[str, Sequence[str]]
    ) -> str:
        """Declare the operations of each part in one class the subfacade inherits.

        Returns:
            The source with one class per declaring part before the subfacade.

        Raises:
            TypeError: If the source no longer declares the subfacade class.

        """
        if not members:
            return source
        module = FlextInfraUtilitiesRopeRuntimeModules.build_string_module(None, source)
        owner = module.get_attributes()[owner_name].get_object()
        if not FlextInfraUtilitiesRopeRuntimeTypes.py_class(owner):
            raise TypeError(owner_name)
        layout = module.get_source_binding_index().class_layout(owner.get_scope())
        declared = "".join(
            f'class _{part}:\n    """Calls to ``{part}``."""\n\n'
            + "\n".join(indent(member, "    ") for member in rendered)
            + "\n\n"
            for part, rendered in sorted(members.items())
        )
        names = ", ".join(f"_{part}" for part in sorted(members))
        # A decorator belongs to the subfacade, never to a class of calls.
        start = min(
            layout.region[0],
            *(
                module.lines.get_line_start(decorator.lineno)
                for decorator in owner.get_ast().decorator_list
            ),
            len(source),
        )
        if layout.arguments_region is None:
            at = layout.bases_insertion_offset
            bases = f"({names})"
        else:
            at = layout.arguments_region[0]
            bases = f"{names}, "
        return f"{source[:start]}{declared}{source[start:at]}{bases}{source[at:]}"


__all__: list[str] = ["FlextInfraUtilitiesFacadeOperations"]
