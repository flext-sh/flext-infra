"""Lazy-init initializer rendering in its Ruff fixed-point form (``u.Infra``).

The layout is a pure function of the plan, the static Python model and the
owning project's declarations; Ruff isort/format owns every ordering and
wrapping rule reproduced here, so the `make check` generation and fix passes converge.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Mapping, Sequence
from pathlib import Path

from flext_cli import u

from flext_infra import FlextInfraConfig, c, config, m, p, t
from flext_infra._utilities import (
    FlextInfraUtilitiesCodegenNamespace,
    FlextInfraUtilitiesLintRecipes,
    FlextInfraUtilitiesNativeTooling,
    FlextInfraUtilitiesProjectDiscovery,
    FlextInfraUtilitiesProjectManagedArtifacts,
)
from flext_infra._utilities._docs import FlextInfraUtilitiesDocsScopeState


class FlextInfraUtilitiesLazyInitRender:
    """Render planned initializers through the canonical template."""

    @staticmethod
    def lazy_init_width() -> int:
        """Return the Ruff line length every generated line fits.

        Returns:
            The configured line length.

        """
        return FlextInfraUtilitiesNativeTooling.native_tool_setting(
            config.Infra.tooling, "ruff", "line-length", int
        )

    @staticmethod
    def lazy_init_project_root(run: p.Infra.PythonModelRun, pkg_dir: Path) -> Path:
        """Return the canonical owner of an initializer, including bootstrap.

        Returns:
            The owning project root of ``pkg_dir``.

        Raises:
            ValueError: If the initializer has no declared owner.

        """
        owner = FlextInfraUtilitiesProjectDiscovery.nearest_project_root(
            Path(run.source_project.root.real_path),
            pkg_dir,
            source_project=run.source_project,
        )
        if owner is None:
            msg = f"lazy-init package has no repository owner: {pkg_dir}"
            raise ValueError(msg)
        return owner

    @classmethod
    def lazy_init_render(
        cls,
        plan: p.Infra.LazyInitPlan,
        *,
        model: p.Infra.PythonModelRun,
        first_party: frozenset[str],
    ) -> str:
        """Render one written initializer.

        ``first_party`` names the owning project's first-party namespaces.

        Returns:
            The initializer source, compiled before it is returned.

        """
        current = plan.context.current_pkg
        helpers = (
            c.Infra.LAZY_BOOTSTRAP_HELPERS
            if current == c.Infra.LAZY_BOOTSTRAP_ROOT_PACKAGE
            else ()
        )
        public = {
            name: target
            for name, target in plan.lazy_map.items()
            if name in plan.exports and name not in helpers
        }
        entries = {
            name: (cls._lazy_init_compact_module(current, module), attr)
            for name, (module, attr) in public.items()
        }
        project_root = cls.lazy_init_project_root(model, plan.context.pkg_dir)
        first_party |= {current}
        rendered = u.Cli.template_render(
            FlextInfraConfig.ssot_config_dir().parent
            / "templates"
            / c.Infra.TEMPLATE_ROOT_INIT,
            m.Infra.LazyInitRootRender(
                autogen_header=c.Infra.AUTOGEN_HEADER,
                docstring=cls._lazy_init_docstring(plan, project_root, model),
                runtime_import_lines=cls._lazy_init_runtime_imports(helpers),
                type_checking_lines="\n".join(
                    cls._lazy_init_type_checking(public, first_party)
                ),
                lazy_export_mapping=cls.lazy_init_mapping(entries),
                lazy_export_all=cls.lazy_init_all((*entries, *helpers)),
            ),
        ).unwrap()
        cls.lazy_init_refuse_removed(rendered)
        compile(rendered, str(plan.context.init_path), "exec")
        return rendered.rstrip() + "\n"

    @staticmethod
    def _lazy_init_docstring(
        plan: p.Infra.LazyInitPlan,
        project_root: Path,
        model: p.Infra.PythonModelRun,
    ) -> str:
        """Return the package docstring in the owning project's language.

        Returns:
            The docstring literal carrying the repository copyright notice.

        """
        # Language and notice depend only on the owning project; every package
        # of that project in this run shares one read of its declaration.
        known = model.project_notices.get(project_root)
        if known is None:
            view = model.source_project
            artifacts = FlextInfraUtilitiesProjectManagedArtifacts
            scope_state = FlextInfraUtilitiesDocsScopeState
            declaration = artifacts.load_repository_declaration_inputs(
                project_root, source_project=view
            ).unwrap()
            language = (
                declaration.spec.project.documentation_language
                if declaration.spec.project is not None
                else scope_state.docs_documentation_language({
                    "documentation_language": m.Infra.ProjectSpec.model_fields[
                        "documentation_language"
                    ].get_default(),
                })
            )
            known = (
                language,
                FlextInfraUtilitiesLintRecipes.copyright_notice(
                    project_root,
                    source_project=view,
                    declaration_inputs=declaration,
                ),
            )
            model.project_notices[project_root] = known
        language, notice = known
        label = plan.context.current_pkg.replace("_", " ").replace("-", " ").strip()
        summary = c.Infra.DocumentationText.PACKAGE_DOCSTRING.localized(
            language
        ).format(package_name=" ".join(word.capitalize() for word in label.split()))
        return f'"""{summary}\n\n{notice}\n"""'

    @staticmethod
    def lazy_init_export_key(name: str) -> tuple[int, str]:
        """Order one public name like Ruff ``RUF022``.

        Returns:
            Constants, then classes, then lower-case names, ASCII within each.

        """
        return (0 if name.isupper() else 1 if name[:1].isupper() else 2, name)

    @staticmethod
    def _lazy_init_section(
        module: str, first_party: frozenset[str]
    ) -> tuple[int, tuple[str, str]]:
        """Rank an import by Ruff isort section, then by module.

        Returns:
            Third-party, then first-party, then relative imports.

        """
        section = (
            2 if module.startswith(".") else int(module.split(".", 1)[0] in first_party)
        )
        return section, FlextInfraUtilitiesCodegenNamespace.isort_name_key(module)

    @staticmethod
    def _lazy_init_item_key(
        item: tuple[str, str],
    ) -> tuple[tuple[int, tuple[str, str]], bool]:
        """Order an imported member like Ruff isort ``order-by-type``.

        Returns:
            The member's type group and natural-order name, then its alias flag.

        """
        export, imported = item
        return FlextInfraUtilitiesCodegenNamespace.isort_member_key(
            imported or export
        ), export != imported

    @classmethod
    def source_import_lines(
        cls, indent: str, module: str, parts: Sequence[str]
    ) -> Sequence[str]:
        """Emit one Ruff-canonical ``from`` import.

        Line length is the formatter's concern: an import that does not fit is
        emitted in Ruff's parenthesized one-member-per-line form, even when the
        owner line itself is longer than the configured width.

        Returns:
            The compact line, or one member per wrapped line.

        """
        compact = f"{indent}from {module} import {', '.join(parts)}"
        if len(compact) <= cls.lazy_init_width():
            return (compact,)
        return (
            f"{indent}from {module} import (",
            *(f"{indent}    {part}," for part in parts),
            f"{indent})",
        )

    @classmethod
    def _lazy_init_runtime_imports(cls, helpers: Sequence[str]) -> str:
        """Render the lazy-helper import, the only pre-installer runtime import.

        Returns:
            The runtime import lines.

        """
        names = sorted({
            *(helpers or ("install_lazy_exports",)),
        })
        return "\n".join(
            cls.source_import_lines("", c.Infra.LAZY_BOOTSTRAP_MODULE, names)
        )

    @staticmethod
    def _lazy_init_import_groups(
        public: t.LazyAliasMap,
    ) -> Mapping[str, Sequence[tuple[str, str]]]:
        """Group public targets by the module their static import names.

        Preserve the elected origin used by the runtime lazy mapping. A module
        object export (no attribute) is imported from its parent package.

        Returns:
            The ``(export, imported)`` pairs per importing module.

        """
        groups: defaultdict[str, list[tuple[str, str]]] = defaultdict(list)
        for name in sorted(public):
            module, attr = public[name]
            if not attr:
                module, _, attr = module.rpartition(".")
            groups[module].append((name, attr))
        return groups

    @classmethod
    def _lazy_init_type_checking(
        cls,
        public: t.LazyAliasMap,
        first_party: frozenset[str],
    ) -> Sequence[str]:
        """Render the static import contract of the public exports.

        Every name is imported from the module that declares it, never
        assigned: an initializer reexports direct declarations and never declares.

        Returns:
            The ``if TYPE_CHECKING:`` block lines, empty without exports.

        """
        merged = cls._lazy_init_import_groups(public)
        if not merged:
            return ()
        lines = ["if TYPE_CHECKING:"]
        previous: int | None = None
        for module in sorted(
            merged, key=lambda name: cls._lazy_init_section(name, first_party)
        ):
            section = cls._lazy_init_section(module, first_party)[0]
            if previous is not None and section != previous:
                lines.append("")
            previous = section
            lines.extend(cls._lazy_init_module_lines(module, merged[module]))
        return lines

    @classmethod
    def _lazy_init_module_lines(
        cls, module: str, items: Sequence[tuple[str, str]]
    ) -> Sequence[str]:
        """Render one importing module's static member import.

        Returns:
            The member import lines.

        """
        parts = tuple(
            dict.fromkeys(
                attr if attr == name else f"{attr} as {name}"
                for name, attr in sorted(items, key=cls._lazy_init_item_key)
            )
        )
        return cls.source_import_lines("    ", module, parts) if parts else ()

    @classmethod
    def lazy_init_mapping(cls, entries: t.LazyAliasMap) -> str:
        """Render the initializer's literal ``_LAZY_IMPORTS`` dict as Ruff formats it.

        Returns:
            The annotated ``_LAZY_IMPORTS: ... = {...}`` assignment line(s).

        """
        ordered = sorted(entries, key=cls.lazy_init_export_key)
        inner = ", ".join(
            f'"{name}": "{module}"'
            if name == attr
            else f'"{name}": ("{module}", "{attr}")'
            for name in ordered
            for module, attr in (entries[name],)
        )
        declaration = f"{c.Infra.LAZY_IMPORTS}: {c.Infra.LAZY_IMPORTS_ANNOTATION}"
        compact = f"{declaration} = {{{inner}}}"
        if len(compact) <= cls.lazy_init_width():
            return compact
        lines = [f"{declaration} = {{"]
        indent = "    "
        for name in ordered:
            module, attr = entries[name]
            if attr == name:
                line = f'{indent}"{name}": "{module}",'
                lines.extend(
                    (line,)
                    if len(line) <= cls.lazy_init_width()
                    else (
                        f'{indent}"{name}": (',
                        f'{indent}    "{module}"',
                        f"{indent}),",
                    )
                )
                continue
            line = f'{indent}"{name}": ("{module}", "{attr}"),'
            lines.extend(
                (line,)
                if len(line) <= cls.lazy_init_width()
                else (
                    f'{indent}"{name}": (',
                    f'{indent}    "{module}",',
                    f'{indent}    "{attr}",',
                    f"{indent}),",
                )
            )
        lines.append("}")
        return "\n".join(lines)

    @classmethod
    def lazy_init_all(cls, names: Sequence[str]) -> str:
        """Render the literal ``__all__`` tuple of exported names as Ruff formats it.

        The names are the lazy mapping keys plus the eager bootstrap helpers
        the root package imports at runtime.

        Returns:
            The ``__all__ = (...)`` assignment, one line when it fits the width,
            otherwise one name per line with the trailing comma.

        """
        ordered = sorted(names, key=cls.lazy_init_export_key)
        inner = ", ".join(f'"{name}"' for name in ordered)
        compact = f"__all__ = ({inner}{',' if len(ordered) == 1 else ''})"
        if len(compact) <= cls.lazy_init_width():
            return compact
        body = "\n".join(f'    "{name}",' for name in ordered)
        return f"__all__ = (\n{body}\n)"

    @staticmethod
    def lazy_init_refuse_removed(source: str) -> None:
        """Refuse initializer text that emits a removed lazy-machinery name.

        The check reads the emitted text, so a name written as an export, an
        import, a call or a keyword argument is refused alike.

        Raises:
            ValueError: If the text names something the lazy runtime removed.

        """
        removed = sorted(
            name
            for name in c.Infra.LAZY_REMOVED_NAMES
            if re.search(rf"\b{re.escape(name)}\b", source)
        )
        if removed:
            msg = (
                f"lazy-init refuses removed lazy-machinery names {removed}: the "
                "runtime resolves a name on first access and publishes no "
                "stand-in, deferred member or class-level lazy helper"
            )
            raise ValueError(msg)

    @staticmethod
    def _lazy_init_compact_module(current: str, module: str) -> str:
        """Express a lazy target relative to ``current`` when they share a root.

        Returns:
            The relative module path, or ``module`` unchanged when foreign.

        """
        if not current or module.startswith("."):
            return module
        root = current.split(".", 1)[0]
        if module.split(".", 1)[0] == root:
            current_parts, module_parts = current.split("."), module.split(".")
            common = 0
            while (
                common < len(current_parts)
                and common < len(module_parts)
                and current_parts[common] == module_parts[common]
            ):
                common += 1
            return "." * (len(current_parts) - common + 1) + ".".join(
                module_parts[common:]
            )
        return module


__all__: list[str] = ["FlextInfraUtilitiesLazyInitRender"]
