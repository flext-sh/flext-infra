"""Facade-letter election for lazy-init root namespaces (``u.Infra``).

A root namespace inherits the facade letters of its facade parents: the
nearest parent that declares a letter wins, else the nearest that serves it
through its effective published surface. A letter is a published name its
declaring module binds to a class; the project's own root declarations also
propagate, while a foreign parent's values and the lazy owner's machinery
never do. The public root also publishes its
manifest-declared upstream facets after native identity verification.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from flext_infra import c, m, p, t
from flext_infra._utilities import (
    FlextInfraUtilitiesBase,
    FlextInfraUtilitiesProjectManagedArtifacts,
    FlextInfraUtilitiesPythonModel,
)
from flext_infra._utilities._pyproject import FlextInfraUtilitiesPyprojectConform
from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntime


class FlextInfraUtilitiesLazyInitLetters:
    """Elect inherited facade letters over one lazy-init run."""

    @staticmethod
    def lazy_init_text(run: m.Infra.LazyInitRun, path: Path) -> str | None:
        """Return one source through the run's view, ``None`` when absent.

        Returns:
            The source text, or ``None`` when ``path`` is not a file.

        """
        view = run.model.source_project
        return view.source_text(path) if view.source_query(path, "isfile") else None

    @staticmethod
    def lazy_init_public_root(
        run: m.Infra.LazyInitRun, project_root: Path
    ) -> Path | None:
        """Return the project's declared public ``src`` package directory.

        Returns:
            The package directory, or ``None`` without a declared package.

        """
        package = run.packages.get(project_root)
        if package is None:
            package = FlextInfraUtilitiesPyprojectConform.project_package_name(
                project_root, source_project=run.model.source_project
            )
            run.packages[project_root] = package
        return (
            project_root.joinpath(c.Infra.DEFAULT_SRC_DIR, *package.split("."))
            if package
            else None
        )

    @classmethod
    def lazy_init_resolve_aliases(
        cls,
        run: m.Infra.LazyInitRun,
        context: p.Infra.LazyInitPackageContext,
        lazy_map: t.MutableLazyAliasMap,
    ) -> None:
        """Inherit facade letters of a root namespace from its facade parents.

        Discovery reads the nearest-first facade chain; the election walks
        only this project's chain (foreign parents are leaves) and takes the
        nearest parent that declares the letter, else the nearest actual
        publisher. A transitive dependency does not establish publication.
        Local owners win; manifest facets require identical upstream bindings.
        """
        python = FlextInfraUtilitiesPythonModel
        pkg_dir, current = context.pkg_dir, context.current_pkg
        entry = run.index.packages_by_dir.get(str(pkg_dir))
        project = entry.project_root if entry is not None else None
        if project is None or (
            pkg_dir.parent != project
            and pkg_dir != cls.lazy_init_public_root(run, project)
        ):
            return
        view = run.model.source_project
        local_owners = {
            owner[0]
            for child in view.source_children(pkg_dir)
            if child.suffix == c.Infra.EXT_PYTHON
            and child.name != c.Infra.INIT_PY
            and child.stem.isidentifier()
            and view.source_query(child, "isfile")
            and (
                owner := python.python_model_facade_owner(
                    python.python_model_module_at(
                        run.model, child, f"{current}.{child.stem}"
                    )
                )
            )
            is not None
        }
        root_package = run.index.project_package_by_root.get(str(project), "")
        direct = (*cls.lazy_init_parent_packages(run, pkg_dir), root_package)
        election = tuple(
            name
            for name in cls._lazy_init_facade_chain(run, direct, within=project)
            if name != current
        )
        letters = dict.fromkeys(
            name
            for package in cls._lazy_init_facade_chain(run, direct, within=None)
            if package != current
            for name in sorted(cls._lazy_init_package_names(run, package))
            if name.isidentifier()
            and name.islower()
            and not name.startswith("_")
            and cls._lazy_init_inherits(run, (package, name), root_package)
        )
        for letter in letters:
            existing = lazy_map.get(letter)
            if letter in local_owners or (
                existing is not None and existing[0] != current
            ):
                continue
            publishers = tuple(
                package
                for package in election
                if letter in cls._lazy_init_package_names(run, package)
                and cls._lazy_init_inherits(run, (package, letter), root_package)
            )
            owner = next(
                (
                    package
                    for package in publishers
                    if letter in cls._lazy_init_declared_letters(run, package)
                ),
                "",
            ) or next(iter(publishers), "")
            if owner:
                lazy_map[letter] = (owner, letter)
            elif existing is not None:
                del lazy_map[letter]
        if pkg_dir == cls.lazy_init_public_root(run, project):
            cls._lazy_init_inherited_facets(run, context, lazy_map, local_owners)

    @classmethod
    def lazy_init_inherit_source(
        cls,
        run: m.Infra.LazyInitRun,
        context: p.Infra.LazyInitPackageContext,
        lazy_map: t.MutableLazyAliasMap,
    ) -> None:
        """Re-export from ``src`` each public name the tests root does not redeclare.

        Every public ``src`` package (the root and each subpackage without a
        private segment) serves its published names, shallowest package first,
        so a name the root publishes keeps the root as its provider. A name
        that two packages of the same depth publish has no single owner and
        is not re-exported, nor taken from a deeper package.
        """
        entry = run.index.packages_by_dir.get(str(context.pkg_dir))
        project = entry.project_root if entry is not None else None
        source = (
            run.index.project_package_by_root.get(str(project), "") if project else ""
        )
        if not source:
            return
        root_dir = run.index.package_dir_by_name.get(source)
        root = run.index.packages_by_dir.get(str(root_dir)) if root_dir else None
        subpackages = sorted(
            (
                package
                for child in (root.descendant_child_dirs if root is not None else ())
                if (package := run.index.packages_by_dir[str(child)].package_name)
                and not any(part.startswith("_") for part in package.split("."))
            ),
            key=lambda package: (package.count("."), package),
        )
        by_depth: dict[int, list[str]] = {}
        for package in (source, *subpackages):
            by_depth.setdefault(package.count("."), []).append(package)
        claimed = set(lazy_map)
        for packages in by_depth.values():
            publishers: dict[str, list[str]] = {}
            for package in packages:
                for name in cls._lazy_init_package_names(run, package):
                    if not name.startswith("_") and name not in claimed:
                        publishers.setdefault(name, []).append(package)
            for name, owners in sorted(publishers.items()):
                if len(owners) == 1:
                    lazy_map[name] = (owners[0], name)
            claimed.update(publishers)

    @classmethod
    def _lazy_init_inherited_facets(
        cls,
        run: m.Infra.LazyInitRun,
        context: p.Infra.LazyInitPackageContext,
        lazy_map: t.MutableLazyAliasMap,
        local_owners: set[str],
    ) -> None:
        """Publish only explicitly declared upstream facets by native identity.

        An absent optional project subsection declares no manifest-only facets;
        ordinary source-derived letters remain governed by ADR-018.

        Raises:
            ValueError: If a declared owner or inherited publication is invalid.

        """
        view = run.model.source_project
        project = run.index.packages_by_dir[str(context.pkg_dir)].project_root
        if project is None:
            msg = f"lazy-init public root has no repository owner: {context.pkg_dir}"
            raise ValueError(msg)
        declaration = (
            FlextInfraUtilitiesProjectManagedArtifacts
            .load_repository_declaration_inputs(project, source_project=view)
            .unwrap()
            .spec.project
        )
        if declaration is None:
            return
        upstream = declaration.upstream
        facets = dict.fromkeys(declaration.inherited_facets)
        for name in cls._lazy_init_imported_facets(run, context, upstream):
            facets.setdefault(name)
        for name in facets:
            if name in local_owners:
                continue
            if name not in cls._lazy_init_package_names(run, upstream):
                msg = f"lazy-init upstream '{upstream}' does not publish facet '{name}'"
                raise ValueError(msg)
            canonical = cls._lazy_init_facet_binding(run, (upstream, name))
            existing = lazy_map.get(name)
            if existing is not None and existing[0] != context.current_pkg:
                actual = cls._lazy_init_facet_binding(run, existing)
                if actual.get_object() is not canonical.get_object():
                    msg = (
                        f"lazy-init ambiguous inherited facet '{name}': "
                        f"{existing} differs from {(upstream, name)}"
                    )
                    raise ValueError(msg)
            lazy_map[name] = (upstream, name)

    @classmethod
    def _lazy_init_imported_facets(
        cls,
        run: m.Infra.LazyInitRun,
        context: p.Infra.LazyInitPackageContext,
        upstream: str,
    ) -> Sequence[str]:
        """Identify consumer imports bound to the declared upstream facets.

        Returns:
            Imported facet names in their native source traversal order.

        """
        view = run.model.source_project
        declared = cls._lazy_init_declared_letters(run, upstream)
        imported: list[str] = []
        for child in view.source_children(context.pkg_dir):
            if (
                child.suffix != c.Infra.EXT_PYTHON
                or child.name == c.Infra.INIT_PY
                or not view.source_query(child, "isfile")
            ):
                continue
            module = FlextInfraUtilitiesPythonModel.python_model_module_at(
                run.model, child, f"{context.current_pkg}.{child.stem}"
            )
            for name, target in module.imports.items():
                provider, _, attribute = target.rpartition(".")
                if (
                    provider in {upstream, context.current_pkg}
                    and name == attribute
                    and name in declared
                ):
                    imported.append(name)
        return imported

    @classmethod
    def _lazy_init_inherits(
        cls,
        run: m.Infra.LazyInitRun,
        target: tuple[str, str],
        root_package: str,
    ) -> bool:
        """Return whether a root namespace inherits one published name.

        A root namespace inherits facade letters from its whole facade chain,
        and its project's own root declarations; anything a foreign parent
        merely re-publishes (singletons, functions) is that parent's surface,
        never this namespace's. The lazy owner's declarations are the runtime
        machinery every generated initializer imports from that owner, so
        they are never inherited exports.

        Returns:
            Whether the name is a facade letter or declared by the own root.

        """
        module, letter = cls._lazy_init_declaration(run, target)
        if module == c.Infra.LAZY_BOOTSTRAP_MODULE:
            return False
        return letter or (
            bool(root_package)
            and (module == root_package or module.startswith(f"{root_package}."))
        )

    @classmethod
    def _lazy_init_declaration(
        cls, run: m.Infra.LazyInitRun, target: tuple[str, str]
    ) -> tuple[str, bool]:
        """Return the module that binds a published name and its letter status.

        The publication route is followed through this run's plans and the
        static import bindings of every initializer it crosses until the module
        that binds the name itself; that module's own letter derivation
        (``python_model_letters``: an exported alias of a class) decides.

        A route has no declaration (``""``) when it ends at a package this run
        plans without that name, or at a generated initializer that no longer
        binds it: those surfaces are projections this generation owns, never
        declaration owners, so a stale projection elsewhere cannot resurrect
        what they dropped.

        Returns:
            The declaring module name, ``""`` without one, and whether it
            declares a facade letter; resolved once per run when final.

        """
        cached = run.declarations.get(target)
        if cached is not None:
            return cached
        declaration, final = cls._lazy_init_route_declaration(run, target)
        if final:
            run.declarations[target] = declaration
        return declaration

    @classmethod
    def _lazy_init_route_declaration(
        cls, run: m.Infra.LazyInitRun, target: tuple[str, str]
    ) -> tuple[tuple[str, bool], bool]:
        """Walk one publication route for ``_lazy_init_declaration``.

        A route is final when every indexed package it crosses is already
        planned: plans never change once decided and every other source is
        fixed for the run, so only such a route may be remembered.

        Returns:
            The declaring module name (``""`` without one) with its letter
            status, and whether the route is final.

        Raises:
            ValueError: If the route is cyclic or an authored module publishes
                a name it never binds.

        """
        seen: set[tuple[str, str]] = set()
        final = True
        while target not in seen:
            seen.add(target)
            module_name, attribute = target
            package_dir, path = cls._lazy_init_source(run, module_name)
            plan = run.plans.get(package_dir) if package_dir is not None else None
            final = final and (
                plan is not None or str(package_dir) not in run.index.packages_by_dir
            )
            if plan is not None and (
                plan.action
                not in {c.Infra.LazyInitAction.WRITE, c.Infra.LazyInitAction.RETAIN}
                or attribute not in plan.exports
            ):
                return ("", False), final
            route = plan.lazy_map.get(attribute) if plan is not None else None
            if route is not None and route != target:
                target = route
                continue
            declaration, target = cls._lazy_init_module_binding(run, target, path)
            if declaration is not None:
                return declaration, final
        msg = f"lazy-init cyclic publication: {target}"
        raise ValueError(msg)

    @classmethod
    def _lazy_init_module_binding(
        cls, run: m.Infra.LazyInitRun, target: tuple[str, str], path: Path
    ) -> tuple[tuple[str, bool] | None, tuple[str, str]]:
        """Read one route hop at the module source that publishes the name.

        Returns:
            The declaration when this module ends the route (``None`` when it
            re-exports), and the next hop of the route.

        Raises:
            ValueError: If an authored module publishes a name it never binds.

        """
        python = FlextInfraUtilitiesPythonModel
        module_name, attribute = target
        module = python.python_model_module_at(run.model, path, module_name)
        if python.python_model_defines(module, attribute):
            return (
                module_name,
                attribute in python.python_model_letters(module),
            ), target
        imported = module.imports.get(attribute, "")
        if imported and (
            imported in run.model.module_files
            or cls._lazy_init_package_dir(run, imported)[0] is not None
        ):
            # ``from pkg import sub`` binds the submodule itself: the
            # module is its own declaration, never a facade letter.
            return (imported, False), target
        provider, name = imported.rpartition(".")[::2]
        if not provider:
            text = cls.lazy_init_text(run, path)
            if text is not None and text.startswith(c.Infra.AUTOGEN_MARKER):
                return ("", False), target
            msg = f"lazy-init published name has no static binding: {target}"
            raise ValueError(msg)
        return None, (provider, name)

    @staticmethod
    def _lazy_init_source(
        run: m.Infra.LazyInitRun, module_name: str
    ) -> tuple[Path | None, Path]:
        """Return a module's package directory, if any, and its source file.

        This run's index answers its own modules; one election through the
        native project answers every other module.

        Returns:
            The package directory (``None`` for a plain module) and the file.

        Raises:
            ValueError: If the module resolves to no source.

        """
        package_dir = run.index.package_dir_by_name.get(module_name)
        if package_dir is not None:
            return package_dir, package_dir / c.Infra.INIT_PY
        indexed = run.model.module_files.get(module_name)
        if indexed is not None:
            return None, indexed
        elected = run.model.source_project.find_module(module_name)
        if elected is None:
            msg = f"lazy-init published module resolves to no source: {module_name}"
            raise ValueError(msg)
        found = Path(elected.real_path)
        return (
            (found, found / c.Infra.INIT_PY) if elected.is_folder() else (None, found)
        )

    @staticmethod
    def _lazy_init_facet_binding(
        run: m.Infra.LazyInitRun, target: tuple[str, str]
    ) -> p.Infra.RopePyName:
        """Resolve the effective publication route through the run's native engine.

        Returns:
            The original class binding, never an inferred string identity.

        Raises:
            ValueError: If the planned publication is absent, incomplete or cyclic.

        """
        seen: set[tuple[str, str]] = set()
        while target not in seen:
            seen.add(target)
            module, attribute = target
            package_dir = run.index.package_dir_by_name.get(module)
            plan = run.plans.get(package_dir) if package_dir is not None else None
            if plan is None:
                break
            if (
                plan.action
                not in {
                    c.Infra.LazyInitAction.WRITE,
                    c.Infra.LazyInitAction.RETAIN,
                }
                or attribute not in plan.exports
            ):
                msg = f"lazy-init facet route is not published by its plan: {target}"
                raise ValueError(msg)
            route = plan.lazy_map.get(attribute)
            if route is None:
                msg = f"lazy-init published facet has no planned route: {target}"
                raise ValueError(msg)
            if route == target and plan.ownership == "authored":
                break
            target = route
        else:
            msg = f"lazy-init cyclic facet publication: {target}"
            raise ValueError(msg)
        reference = m.Infra.SourceClassReference(
            target=target[0],
            attributes=(target[1],),
            qualified_base=f"{target[0]}.{target[1]}",
        )
        binding = FlextInfraUtilitiesRopeRuntime.qualified_name(
            run.model.source_project,
            ".".join(reference.attributes),
            module_name=reference.target,
        )
        FlextInfraUtilitiesRopeRuntime.require_class_object(
            binding.get_object(), reference.qualified_base
        )
        return binding

    @classmethod
    def _lazy_init_facade_chain(
        cls, run: m.Infra.LazyInitRun, packages: Sequence[str], *, within: Path | None
    ) -> Sequence[str]:
        """Expand facade parents breadth-first, nearest first.

        ``within`` limits expansion to that project's packages; parents of
        other projects stay leaves served through their published surface.

        Returns:
            The packages followed by their transitive facade parents.

        """
        ordered: list[str] = []
        queue = list(packages)
        while queue:
            package = queue.pop(0)
            if not package or package in ordered:
                continue
            ordered.append(package)
            package_dir = run.index.package_dir_by_name.get(package)
            if package_dir is None:
                continue
            entry = run.index.packages_by_dir.get(str(package_dir))
            if within is None or (entry is not None and entry.project_root == within):
                queue.extend(cls.lazy_init_parent_packages(run, package_dir))
        return tuple(ordered)

    @classmethod
    def lazy_init_parent_packages(
        cls, run: m.Infra.LazyInitRun, pkg_dir: Path
    ) -> Sequence[str]:
        """Return the facade parents declared by ``constants.py`` class bases.

        Returns:
            The parent package names, nearest first.

        """
        cached = run.parents.get(pkg_dir)
        if cached is None:
            entry = run.index.packages_by_dir.get(str(pkg_dir))
            constants = pkg_dir / c.Infra.CONSTANTS_PY
            cached = (
                cls._lazy_init_constants_parents(
                    run,
                    constants,
                    entry.package_name if entry is not None else "",
                    set(),
                )
                if run.model.source_project.source_query(constants, "isfile")
                else ()
            )
            run.parents[pkg_dir] = cached
        return cached

    @classmethod
    def _lazy_init_constants_parents(
        cls, run: m.Infra.LazyInitRun, path: Path, current: str, seen: set[Path]
    ) -> Sequence[str]:
        """Follow ``*Constants`` class bases, recursing into same-package owners.

        Returns:
            The declared parent packages in declaration order.

        Raises:
            ValueError: If a declared base resolves to no package.

        """
        python = FlextInfraUtilitiesPythonModel
        seen.add(path)
        entry = run.index.modules_by_path.get(str(path))
        module = python.python_model_module_at(
            run.model, path, entry.module_name if entry else current
        )
        imports = module.imports
        targets = tuple(
            f"{target}.{tail}" if tail else target
            for name, bases in module.classes.items()
            if c.Infra.LAZY_INIT_CONSTANTS_MARKER in name
            for base in bases
            for head, _, tail in (base.partition("."),)
            if (target := imports.get(head))
        )
        found: list[str] = []
        for target in cls._lazy_init_replaced_facade_targets(run, path, targets):
            if target.startswith(f"{current}."):
                continue
            parts = target.split(".")
            # External parents use the captured native project's resource election;
            # only this run's indexed tree contributes publication plans.
            package = next(
                (
                    ".".join(parts[:size])
                    for size in range(len(parts), 0, -1)
                    if ".".join(parts[:size]) in run.index.package_dir_by_name
                ),
                "",
            ) or (
                parts[0]
                if cls._lazy_init_package_dir(run, parts[0])[0] is not None
                else ""
            )
            if not package:
                msg = (
                    f"lazy-init: declared facade parent '{parts[0]}' "
                    "resolves nowhere in this run's indexed or native source view"
                )
                raise ValueError(msg)
            found.append(package)
        for target in targets:
            if not target.startswith(f"{current}."):
                continue
            head, _, last = target.rpartition(".")
            owner = run.model.module_files.get(head if last[:1].isupper() else target)
            if owner is not None and owner not in seen:
                found.extend(
                    cls._lazy_init_constants_parents(run, owner, current, seen)
                )
        return tuple(dict.fromkeys(name for name in found if name and name != current))

    @staticmethod
    def _lazy_init_replaced_facade_targets(
        run: m.Infra.LazyInitRun, path: Path, targets: t.StrTuple
    ) -> t.StrTuple:
        """Resolve the prior generated roots in the pre-candidate lazy census.

        Returns:
            Parent routes over the same explicit supplier replacements.

        """
        view = run.model.source_project
        entry = run.index.modules_by_path.get(str(path))
        if (
            entry is None
            or entry.project_root is None
            or not view.source_text(path).startswith(c.Infra.AUTOGEN_MARKER)
        ):
            return targets
        declaration = FlextInfraUtilitiesProjectManagedArtifacts
        replacements = (
            declaration
            .load_repository_declaration_inputs(entry.project_root, source_project=view)
            .unwrap()
            .spec.facade_upstream_replacements
        )
        return tuple(
            replacements.get(head, head) + separator + tail
            for head, separator, tail in (target.partition(".") for target in targets)
        )

    @staticmethod
    def _lazy_init_package_dir(
        run: m.Infra.LazyInitRun, package: str
    ) -> tuple[Path | None, bool]:
        """Return a package's directory and whether this run indexes it.

        Per-repository resolution law: only this run's one indexed tree is the
        plan surface. The captured native project elects an unindexed parent's
        resource for read-only inheritance; its sources never enter this run's plan.

        Returns:
            The elected package directory and the indexed flag.

        """
        indexed = run.index.package_dir_by_name.get(package)
        if indexed is not None:
            return indexed, True
        elected = run.model.source_project.find_module(package)
        return (
            (Path(elected.real_path), False)
            if elected is not None and elected.is_folder()
            else (None, False)
        )

    @classmethod
    def _lazy_init_declared_letters(
        cls, run: m.Infra.LazyInitRun, package: str
    ) -> frozenset[str]:
        """Return the facade letters a package's own modules declare.

        An indexed package's generated initializer is this run's output and
        never a declaration owner; other packages are read only through the
        resources elected by this run's captured native project.

        Returns:
            The declared letters.

        """
        python = FlextInfraUtilitiesPythonModel
        cached = run.declared.get(package)
        if cached is None:
            package_dir, indexed = cls._lazy_init_package_dir(run, package)
            view = run.model.source_project
            cached = frozenset(
                letter
                for child in (
                    view.source_children(package_dir) if package_dir is not None else ()
                )
                if child.suffix == c.Infra.EXT_PYTHON
                and not (indexed and child.name == c.Infra.INIT_PY)
                and view.source_query(child, "isfile")
                for letter in python.python_model_letters(
                    python.python_model_module_at(
                        run.model,
                        child,
                        package
                        if child.name == c.Infra.INIT_PY
                        else f"{package}.{child.stem}",
                    )
                )
            )
            run.declared[package] = cached
        return cached

    @classmethod
    def _lazy_init_package_names(
        cls, run: m.Infra.LazyInitRun, package: str
    ) -> frozenset[str]:
        """Return a parent's effective published names, never candidate declarations.

        Returns:
            The effectively published names of one parent.

        Raises:
            ValueError: If an installed parent is a module, not a package.

        """
        python = FlextInfraUtilitiesPythonModel
        package_dir, indexed = cls._lazy_init_package_dir(run, package)
        if package_dir is None:
            msg = (
                f"lazy-init facade parent '{package}' resolves to a module,"
                " not a package, in the active environment"
            )
            raise ValueError(msg)
        plan = run.plans.get(package_dir)
        if plan is not None:
            return (
                frozenset(plan.exports)
                if plan.action
                in {c.Infra.LazyInitAction.WRITE, c.Infra.LazyInitAction.RETAIN}
                else frozenset()
            )
        init_path = package_dir / c.Infra.INIT_PY
        text = cls.lazy_init_text(run, init_path)
        names: Sequence[str] = ()
        generated = text is not None and text.startswith(c.Infra.AUTOGEN_MARKER)
        if text is not None and not (
            indexed
            and generated
            and FlextInfraUtilitiesBase.first_merge_conflict_marker(text)
        ):
            module = python.python_model_module_at(run.model, init_path, package)
            declared = python.python_model_exports(module)
            names = (
                python.python_model_implicit_exports(module)
                if declared is None and indexed and not generated
                else declared or ()
            )
        return frozenset(names)


__all__: list[str] = ["FlextInfraUtilitiesLazyInitLetters"]
