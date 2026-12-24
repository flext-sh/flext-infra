"""Repairs for lint findings Ruff reports without a fix of its own.

The tooling owner maps each Ruff rule code to one recipe
(``tools.ruff.lint.fix-recipes``); ``make check`` applies Ruff's own fixes and
then these recipes to the findings left. Every repair is derived from the
source itself: a docstring section from the signature, the summary and the
raise statement, a summary from the declared name, the notice from the
project's declared copyright holder, license, year and module path, and a static
method from a method Ruff reports as never reading its instance: only its
receiver parameter and its decorator list change, its body keeps every byte. A
finding the recipe cannot place raises; nothing is skipped.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
import io
import re
import textwrap
import tokenize
from collections.abc import Mapping, MutableMapping, Sequence
from functools import lru_cache
from itertools import pairwise
from operator import itemgetter
from pathlib import Path

from flext_cli import u

from flext_infra import FlextInfraConfig, c, config, m, p, r, t
from flext_infra._utilities import (
    FlextInfraUtilitiesLintSourcePositions,
    FlextInfraUtilitiesProjectManagedArtifacts,
    FlextInfraUtilitiesScriptMetadata,
)
from flext_infra._utilities._pyproject import FlextInfraUtilitiesPyprojectConform
from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis


class FlextInfraUtilitiesLintRecipes(
    FlextInfraUtilitiesLintSourcePositions,
    FlextInfraUtilitiesScriptMetadata,
):
    """Lint-gate policy and repair utilities behind the ``u.Infra`` facade."""

    @staticmethod
    def blocking_gate_findings(
        issues: Sequence[p.Infra.Issue],
    ) -> tuple[p.Infra.Issue, ...]:
        """Retain every finding as blocking under the approved quality baseline.

        Returns:
            The same diagnostic instances, without filtering or reconstruction.

        """
        return tuple(issues)

    @staticmethod
    def project_notice_identity(
        project_root: Path,
        declared: p.Infra.ProjectSpec | None,
        scaffold: p.Infra.ScaffoldProjectSpec,
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> p.Result[tuple[str, str, int]]:
        """Resolve the copyright holder, license and year a project declares.

        The repository's ``Infra.codegen.repository.project`` declaration owns
        all three: ``author_name`` is the copyright holder, ``license`` the
        SPDX identifier and ``year`` the notice year. A tree without that
        declaration derives them from its live PEP 621 manifest, the
        existing-tree rule: the first author is the holder, ``project.license``
        the license, and the scaffold copyright year the year.
        ``scaffold.supported_licenses`` only validates the result: a license
        without complete templates is rejected, never replaced.

        Returns:
            The ``(holder, license, year)`` triple, or the first missing or
            unsupported declaration.

        """
        result_type = r[tuple[str, str, int]]
        if declared is not None:
            identity = (declared.author_name, declared.license, declared.year)
        else:
            metadata = FlextInfraUtilitiesPyprojectConform.read_project_metadata_result(
                project_root,
                source_project=source_project,
            )
            if metadata.failure:
                return result_type.from_failure(metadata)
            authors = metadata.value.project.authors
            holder = authors[0].name if authors else None
            if not holder:
                return result_type.fail(
                    f"project manifest declares no author name: {project_root}",
                )
            license_id = u.Cli.json_walk_path(
                FlextInfraUtilitiesPyprojectConform.pyproject_payload(
                    project_root / c.PYPROJECT_FILENAME,
                    source_project=source_project,
                ),
                (c.Infra.PROJECT, c.Infra.LICENSE),
            )
            if not isinstance(license_id, str) or not license_id:
                return result_type.fail(
                    "project manifest declares no SPDX project.license and the "
                    f"repository declares no codegen project: {project_root}",
                )
            identity = (holder, license_id, scaffold.copyright_year)
        if identity[1] not in scaffold.supported_licenses:
            supported = ", ".join(scaffold.supported_licenses)
            return result_type.fail(
                f"unsupported scaffold license: {identity[1]}; "
                f"supported licenses: {supported}",
            )
        return result_type.ok(identity)

    @staticmethod
    @lru_cache(maxsize=c.Infra.CONTENT_CACHE_MAXSIZE)
    def _declared_notice_identity(
        project_root: Path,
        inputs: tuple[bytes | None, ...],
    ) -> p.Result[tuple[str, str, int]]:
        """Resolve one project's notice identity once per exact input content.

        ``inputs`` holds the bytes of the repository's own codegen layers and
        its manifest, so an edited input is a new key, never a stale identity.
        The repository declaration is still read through its owner, which must
        observe the same layer bytes the key carries.

        Returns:
            The ``project_notice_identity`` result for the declared inputs.

        """
        result_type = r[tuple[str, str, int]]
        artifacts = FlextInfraUtilitiesProjectManagedArtifacts
        declaration = artifacts.load_repository_declaration_inputs(project_root)
        if declaration.failure:
            return result_type.from_failure(declaration)
        observed = tuple(state.content for state in declaration.value.sources[1:])
        if observed != inputs[: len(observed)]:
            return result_type.fail(
                f"codegen declaration changed during notice resolution: {project_root}",
            )
        return FlextInfraUtilitiesLintRecipes.project_notice_identity(
            project_root,
            declaration.value.spec.project,
            config.Infra.codegen.scaffold.project,
        )

    @staticmethod
    def render_copyright_notice(
        holder: str, license_id: str, year: int, *, marker: str | None = None
    ) -> str:
        """Format the declared notice, optionally recording its module identity.

        Returns:
            The copyright sentence, optional identity, and SPDX identifier.

        """
        return "\n".join((
            f"Copyright (c) {year} {holder}. All rights reserved.",
            *((marker,) if marker is not None else ()),
            f"SPDX-License-Identifier: {license_id}",
        ))

    @classmethod
    def copyright_notice(
        cls,
        pkg_dir: Path,
        *,
        module: Path | None = None,
        source_project: p.Infra.RopeProject | None = None,
        declaration_inputs: p.Infra.RepositoryDeclarationInputs | None = None,
    ) -> str:
        """Render the copyright notice of the project that owns ``pkg_dir``.

        The holder, license and year come from the owning repository's
        declaration through ``project_notice_identity``, the same owner the
        conform render consumes. ``module`` names the file that carries the
        notice. Its project-relative path, without the suffix every module
        shares, is the line between the copyright sentence and the SPDX line:
        the sentence and the license stay legal, and the notice is not one
        stamp.
        ``declaration_inputs`` reuses an already validated declaration of that
        owning root, including its original source observations.

        Returns:
            The copyright sentence, that module identity when ``module`` is
            given, and the SPDX line.

        Raises:
            ValueError: If the path is outside any project manifest, the
                project declares no holder or a missing or unsupported
                license, or ``module`` has no identity.

        """
        candidates = (
            (pkg_dir,)
            if declaration_inputs is not None
            else (pkg_dir, *pkg_dir.parents)
        )
        for candidate in candidates:
            if declaration_inputs is None and not (
                (candidate / c.PYPROJECT_FILENAME).is_file()
                if source_project is None
                else source_project.source_query(
                    candidate / c.PYPROJECT_FILENAME, "isfile"
                )
            ):
                continue
            root = candidate.resolve()
            layers = FlextInfraConfig.config_layer_paths_for_repository(
                root,
                filename=c.Infra.CODEGEN_CONFIG_FILENAME,
            )
            if source_project is None and declaration_inputs is None:
                notice = cls._declared_notice_identity(
                    root,
                    tuple(
                        u.Cli.files_read_binary(path).unwrap()
                        if path.is_file()
                        else None
                        for path in (*layers[1:], root / c.PYPROJECT_FILENAME)
                    ),
                )
            else:
                declaration = declaration_inputs
                if declaration is None:
                    artifacts = FlextInfraUtilitiesProjectManagedArtifacts
                    declaration = artifacts.load_repository_declaration_inputs(
                        root,
                        source_project=source_project,
                    ).unwrap()
                notice = cls.project_notice_identity(
                    root,
                    declaration.spec.project,
                    config.Infra.codegen.scaffold.project,
                    source_project=source_project,
                )
            if notice.failure:
                raise ValueError(notice.error)
            holder, license_id, year = notice.value
            if module is None:
                return cls.render_copyright_notice(holder, license_id, year)
            try:
                identity = module.resolve().relative_to(candidate.resolve())
            except ValueError:
                identity = module
            marker = identity.with_suffix("").as_posix()
            if (
                not marker
                or marker == "."
                or len(marker)
                > FlextInfraUtilitiesProjectManagedArtifacts.native_tool_setting(
                    FlextInfraUtilitiesProjectManagedArtifacts
                    .load_tooling_inputs(root, source_project=source_project)
                    .unwrap()
                    .document,
                    "ruff",
                    "line-length",
                    int,
                )
            ):
                marker = identity.stem
            if not marker:
                msg = f"module has no notice identity: {module}"
                raise ValueError(msg)
            return cls.render_copyright_notice(holder, license_id, year, marker=marker)
        msg = f"package is outside any project manifest: {pkg_dir}"
        raise ValueError(msg)

    @classmethod
    def apply_lint_recipes(
        cls,
        source: str,
        issues: Sequence[p.Infra.Issue],
        *,
        path: Path,
        recipes: Mapping[str, c.Infra.LintFixRecipe],
    ) -> str:
        """Return ``source`` with the declared recipe of every issue applied.

        A static-method finding on an override chain or on a method that reads
        its receiver is filtered out by the caller (``overridden_findings``)
        and never reaches here.

        ``path`` names the module in every refusal and locates the project
        whose declared author signs the notice; the notice is derived only
        when a copyright finding asks for it.

        Callers compose whole-module import normalization and line wrapping
        before passing planned edits to this utility.

        Returns:
            The repaired module source.

        """
        tree = FlextInfraUtilitiesRopeAnalysis.Tree.parse_module_source(source)
        lines = source.splitlines(keepends=True)
        sections, removed, summaries, wants_notice = cls._collected_sections(
            tree,
            issues,
            path,
            recipes,
        )
        edits = list(cls._static_method_plan(source, tree, issues, path, recipes))
        edits.extend(cls._docstring_section_edits(lines, sections, removed, path))
        edits.extend(
            cls._summary_edit(lines, definition, text)
            for definition, text in summaries.items()
        )
        if wants_notice:
            edits.append(cls._notice_edit(lines, tree, path))
        return cls._applied_edits(source, edits)

    @classmethod
    def _collected_sections(
        cls,
        tree: t.Infra.AstModule,
        issues: Sequence[p.Infra.Issue],
        path: Path,
        recipes: Mapping[str, c.Infra.LintFixRecipe],
    ) -> tuple[
        MutableMapping[
            t.Infra.AstFunctionDefinition,
            MutableMapping[str, list[str]],
        ],
        MutableMapping[t.Infra.AstFunctionDefinition, set[str]],
        MutableMapping[t.Infra.AstClassDefinition | t.Infra.AstFunctionDefinition, str],
        bool,
    ]:
        """Dispatch every issue's recipe into section, summary, or notice plans.

        Returns:
            The resulting ``(sections, removed raises, summaries, wants notice)``
            quad.

        Raises:
            ValueError: If a whole-module recipe reaches the edit planner.

        """
        sections: MutableMapping[
            t.Infra.AstFunctionDefinition,
            MutableMapping[str, list[str]],
        ] = {}
        removed: MutableMapping[t.Infra.AstFunctionDefinition, set[str]] = {}
        summaries: MutableMapping[
            t.Infra.AstClassDefinition | t.Infra.AstFunctionDefinition,
            str,
        ] = {}
        wants_notice = False
        for issue in issues:
            recipe = cls._recipe_for(issue, recipes, path)
            match recipe:
                case c.Infra.LintFixRecipe.RETURNS_SECTION:
                    function = cls._documented_at(tree, issue.line, path)
                    sections.setdefault(function, {}).setdefault("Returns", []).append(
                        cls._returns_entry(function),
                    )
                case c.Infra.LintFixRecipe.YIELDS_SECTION:
                    function = cls._documented_at(tree, issue.line, path)
                    sections.setdefault(function, {}).setdefault("Yields", []).append(
                        cls._yields_entry(function),
                    )
                case c.Infra.LintFixRecipe.RAISES_SECTION:
                    function = cls._enclosing_function(tree, issue.line, path)
                    sections.setdefault(function, {}).setdefault("Raises", []).append(
                        cls._raises_entry(function, issue, path),
                    )
                case c.Infra.LintFixRecipe.EXTRANEOUS_RAISES:
                    function = cls._documented_at(tree, issue.line, path)
                    removed.setdefault(function, set()).add(
                        cls._finding_exception(issue, path).rsplit(".", maxsplit=1)[-1],
                    )
                case c.Infra.LintFixRecipe.SUMMARY_DOCSTRING:
                    definition = cls._defined_at(tree, issue.line, path)
                    summaries[definition] = cls._summary_for(definition)
                case c.Infra.LintFixRecipe.COPYRIGHT_NOTICE:
                    wants_notice = True
                case c.Infra.LintFixRecipe.STATIC_METHOD:
                    # Planned per method below, after duplicates collapse.
                    continue
                case (
                    c.Infra.LintFixRecipe.NORMALIZE_IMPORTS
                    | c.Infra.LintFixRecipe.WRAP_LONG_LINE
                ):
                    # The ruff-lint gate applies both as whole-module rewrites
                    # before planning; reaching the planner breaks that contract.
                    msg = (
                        f"{path}:{issue.line}: : lint recipe {recipe.value} for "
                        f"{issue.code} is a whole-module recipe and requires the "
                        "Ruff lint gate; it never reaches the edit planner"
                    )
                    raise ValueError(msg)
        return sections, removed, summaries, wants_notice

    @classmethod
    def _docstring_section_edits(
        cls,
        lines: Sequence[str],
        sections: Mapping[
            t.Infra.AstFunctionDefinition,
            Mapping[str, list[str]],
        ],
        removed: Mapping[t.Infra.AstFunctionDefinition, set[str]],
        path: Path,
    ) -> list[tuple[int, int, str]]:
        """Build one section edit per documented function.

        A function whose docstring both gains and loses entries receives a
        single edit, so the two never overlap.

        Returns:
            The resulting ``list[tuple[int, int, str]]``.

        Raises:
            ValueError: If a function at line has no docstring.

        """
        edits: list[tuple[int, int, str]] = []
        for function in dict.fromkeys((*sections, *removed)):
            docstring = cls._docstring_expr(function)
            if docstring is None:
                msg = f"{path}: function at line {function.lineno} has no docstring"
                raise ValueError(msg)
            start, end, raw = cls._literal(lines, docstring, path)
            indent = " " * docstring.col_offset
            text = cls._without_raises(raw, indent, removed.get(function, set()))
            if function in sections:
                text = cls._with_sections(text, indent, sections[function])
            edits.append((start, end, text))
        return edits

    @classmethod
    def _without_raises(cls, raw: str, indent: str, names: set[str]) -> str:
        """Return the docstring literal without the named ``Raises`` entries.

        Only the entries of the named exceptions leave; the section header
        leaves with its last entry. Every other line is kept verbatim.

        Returns:
            The docstring literal without the named ``Raises`` entries.

        """
        prefix, inner = cls._split_literal(raw)
        inner = inner.rstrip()
        section = re.search(rf"^{re.escape(indent)}Raises:\s*$", inner, re.MULTILINE)
        if not names or section is None:
            return raw
        following = re.search(
            rf"^{re.escape(indent)}\S[^\n]*:\s*$",
            inner[section.end() :],
            re.MULTILINE,
        )
        cut = section.end() + following.start() if following else len(inner)
        # One entry per line at the section's entry indent; deeper lines
        # continue the entry above them.
        entries = re.split(
            rf"(?m)^(?={re.escape(indent)}    \S)",
            inner[section.end() : cut].strip("\n"),
        )
        kept = [
            text.rstrip()
            for text in entries
            if text.strip()
            and text.strip().split(":", 1)[0].rsplit(".", 1)[-1] not in names
        ]
        parts = [inner[: section.start()].rstrip()]
        if kept:
            parts.append("\n".join((f"{indent}Raises:", *kept)))
        if inner[cut:].strip():
            parts.append(inner[cut:].strip("\n"))
        body = "\n\n".join(parts)
        if "\n" not in body:
            return f'{prefix}"""{body}"""'
        return f'{prefix}"""{body}\n{indent}"""'

    @classmethod
    def _notice_edit(
        cls,
        lines: Sequence[str],
        tree: t.Infra.AstModule,
        path: Path,
    ) -> tuple[int, int, str]:
        """Build the copyright-notice edit for the module docstring.

        A module without a docstring receives one, summarized from its name,
        to carry the notice.

        Returns:
            The resulting ``(start, end, text)`` edit triple.

        """
        notice = cls.copyright_notice(path.parent, module=path)
        module_docstring = cls._docstring_expr(tree)
        if module_docstring is None:
            offset = len(lines[0]) if lines and lines[0].startswith("#!") else 0
            stem = path.parent.name if path.stem == "__init__" else path.stem
            summary = stem.strip("_").replace("_", " ").capitalize()
            return (offset, offset, f'"""{summary} module.\n\n{notice}\n"""\n\n')
        start, end, raw = cls._literal(lines, module_docstring, path)
        return (start, end, cls._with_notice(raw, notice))

    @staticmethod
    def _applied_edits(
        source: str,
        edits: Sequence[tuple[int, int, str]],
    ) -> str:
        """Apply every edit back-to-front over the source text.

        Returns:
            The repaired module source.

        """
        rewritten = source
        for start, end, text in sorted(
            edits,
            key=itemgetter(0, 1),
            reverse=True,
        ):
            rewritten = f"{rewritten[:start]}{text}{rewritten[end:]}"
        return rewritten

    @classmethod
    def _summary_edit(
        cls,
        lines: Sequence[str],
        definition: t.Infra.AstClassDefinition | t.Infra.AstFunctionDefinition,
        text: str,
    ) -> tuple[int, int, str]:
        """Return the edit that places ``text`` as ``definition``'s summary.

        A body on its own line receives the summary before that line. A body
        that shares the suite colon's line is legal Python, including a
        protocol stub on a wrapped signature: that line expands so the summary
        and the same suite occupy the following lines.

        Returns:
            The span to replace and the summary text that replaces it.

        """
        width = FlextInfraUtilitiesProjectManagedArtifacts.native_tool_setting(
            config.Infra.tooling, "ruff", "line-length", int
        )

        def literal(indent: str) -> str:
            delimiter = chr(34) * 3
            single = f"{delimiter}{text}{delimiter}"
            if len(indent) + len(single) <= width:
                return single
            available = max(width - len(indent) - 3, 1)
            short = textwrap.shorten(text, width=available, placeholder=".")
            description = textwrap.wrap(
                text,
                width=max(width - len(indent), 1),
                break_long_words=False,
                break_on_hyphens=False,
            )
            body = "\n".join(f"{indent}{line}" for line in description)
            return f"{delimiter}{short}\n\n{body}\n{indent}{delimiter}"

        first = definition.body[0]
        line = lines[first.lineno - 1]
        body_at = cls._utf8_chars(line, first.col_offset)
        colon = body_at
        while colon > 0 and line[colon - 1] in " \t":
            colon -= 1
        if colon == 0 or line[colon - 1] != ":":
            decorators = (
                first.decorator_list
                if isinstance(first, c.Infra.AST_DEFINITION_TYPES)
                else ()
            )
            first_line = min((first.lineno, *(item.lineno for item in decorators)))
            offset = cls._offset(lines, first_line, 0)
            indent = " " * first.col_offset
            return (offset, offset, f"{indent}{literal(indent)}\n")
        suite = line[body_at:].removesuffix("\n").removesuffix("\r")
        header = lines[definition.lineno - 1]
        block = " " * (cls._utf8_chars(header, definition.col_offset) + 4)
        start = cls._offset(lines, first.lineno, 0)
        return (
            start,
            start + len(line),
            f"{line[:colon]}\n{block}{literal(block)}\n{block}{suite}\n",
        )

    @classmethod
    def _static_method_plan(
        cls,
        source: str,
        tree: t.Infra.AstModule,
        issues: Sequence[p.Infra.Issue],
        path: Path,
        recipes: Mapping[str, c.Infra.LintFixRecipe],
    ) -> tuple[tuple[int, int, str], ...]:
        """Plan the static-method edits of every finding that selects them.

        Returns:
            The decorator insertions and receiver removals, one pair per method.

        """
        lines = source.splitlines(keepends=True)
        methods = dict.fromkeys(
            cls._receiver_method_at(tree, issue, path)[1]
            for issue in issues
            if recipes.get(issue.code) is c.Infra.LintFixRecipe.STATIC_METHOD
        )
        return tuple(
            edit
            for method in methods
            for edit in cls._static_method_edits(source, lines, method, path)
        )

    @staticmethod
    def _recipe_for(
        issue: p.Infra.Issue,
        recipes: Mapping[str, c.Infra.LintFixRecipe],
        path: Path,
    ) -> c.Infra.LintFixRecipe:
        """Return the declared recipe of one finding.

        Returns:
            The recipe the tooling owner maps the finding's rule to.

        Raises:
            ValueError: If the finding's rule has no declared recipe.

        """
        recipe = recipes.get(issue.code)
        if recipe is None:
            msg = f"{path}: lint finding {issue.code} has no declared fix recipe"
            raise ValueError(msg)
        return recipe

    @staticmethod
    def overridden_methods(
        sources: Sequence[str],
    ) -> frozenset[tuple[str, str]]:
        """Return each ``(class, method)`` on an override chain in ``sources``.

        Ruff judges a method alone and cannot see its override chain: both the
        base method a subclass redefines and the redefinition itself stay
        instance methods, since declaring either static breaks the chain's
        shared signature. Bases are matched by their declared name,
        transitively, so an ambiguous name only keeps more methods with their
        owner.

        Returns:
            The ``(class name, method name)`` pairs on an override chain.

        """
        bases: MutableMapping[str, set[str]] = {}
        methods: MutableMapping[str, set[str]] = {}
        for source in sources:
            for node in FlextInfraUtilitiesRopeAnalysis.walk_ast_nodes(
                FlextInfraUtilitiesRopeAnalysis.Tree.parse_module_source(source)
            ):
                if not isinstance(node, FlextInfraUtilitiesRopeAnalysis.Tree.ClassDef):
                    continue
                bases.setdefault(node.name, set()).update(
                    FlextInfraUtilitiesRopeAnalysis.Tree.unparse(base).rsplit(
                        ".", maxsplit=1
                    )[-1]
                    for base in node.bases
                )
                methods.setdefault(node.name, set()).update(
                    item.name
                    for item in node.body
                    if isinstance(item, c.Infra.AST_FUNCTION_TYPES)
                )
        ancestors: MutableMapping[str, set[str]] = {}
        for name in bases:
            seen: set[str] = set()
            pending = list(bases[name])
            while pending:
                base = pending.pop()
                if base not in seen:
                    seen.add(base)
                    pending.extend(bases.get(base, ()))
            ancestors[name] = seen
        return frozenset(
            pair
            for name, found in ancestors.items()
            for ancestor in found
            for method in methods[name] & methods.get(ancestor, set())
            for pair in ((ancestor, method), (name, method))
        )

    @classmethod
    def overridden_findings(
        cls,
        source: str,
        issues: Sequence[p.Infra.Issue],
        *,
        path: Path,
        recipes: Mapping[str, c.Infra.LintFixRecipe],
        overridden: frozenset[tuple[str, str]],
    ) -> tuple[p.Infra.Issue, ...]:
        """Return the static-method findings the recipe must not convert.

        A method on an override chain, or one whose body reads its receiver,
        keeps its receiver.

        Returns:
            The findings the static-method recipe leaves to their owner.

        """
        return tuple(
            issue
            for issue, owner, method in cls._static_method_candidates(
                source,
                issues,
                path=path,
                recipes=recipes,
            )
            if (owner.name, method.name) in overridden or cls._reads_receiver(method)
        )

    @classmethod
    def _static_method_candidates(
        cls,
        source: str,
        issues: Sequence[p.Infra.Issue],
        *,
        path: Path,
        recipes: Mapping[str, c.Infra.LintFixRecipe],
    ) -> tuple[
        tuple[p.Infra.Issue, t.Infra.AstClassDefinition, t.Infra.AstFunctionDefinition],
        ...,
    ]:
        """Pair each static-method finding with its owner and method.

        Returns:
            The ``(issue, owner, method)`` triples the static-method recipe
            targets.

        """
        tree = FlextInfraUtilitiesRopeAnalysis.Tree.parse_module_source(source)
        return tuple(
            (issue, owner, method)
            for issue in issues
            if recipes.get(issue.code) is c.Infra.LintFixRecipe.STATIC_METHOD
            for owner, method in (cls._receiver_method_at(tree, issue, path),)
        )

    @staticmethod
    def _reads_receiver(method: t.Infra.AstFunctionDefinition) -> bool:
        """Tell whether the body reads its receiver, by name or through ``super()``.

        Zero-argument ``super()`` and ``__class__`` bind the receiver
        implicitly, so a static declaration would break them as well.

        Returns:
            Whether the body reads its receiver.

        """
        receiver = (*method.args.posonlyargs, *method.args.args)[0].arg
        return any(
            isinstance(node, FlextInfraUtilitiesRopeAnalysis.Tree.Name)
            and node.id in {receiver, "super", "__class__"}
            for statement in method.body
            for node in FlextInfraUtilitiesRopeAnalysis.walk_ast_nodes(statement)
        )

    @classmethod
    def service_operation_findings(
        cls,
        source: str,
        issues: Sequence[p.Infra.Issue],
        *,
        path: Path,
        recipes: Mapping[str, c.Infra.LintFixRecipe],
    ) -> tuple[p.Infra.Issue, ...]:
        """Return the static-method findings on methods of a service subclass.

        A service operation must stay a plain public instance function
        (ADR-019): core discovery excludes staticmethods, classmethods and
        properties, so converting such a method silently removes the
        operation and every derived route raises ``no operation``. The
        static-method recipe leaves these findings to their owner.

        Returns:
            The findings the static-method recipe leaves to their owner.

        """
        return tuple(
            issue
            for issue, owner, _method in cls._static_method_candidates(
                source,
                issues,
                path=path,
                recipes=recipes,
            )
            if cls._declares_service_base(owner)
        )

    @staticmethod
    def _declares_service_base(owner: t.Infra.AstClassDefinition) -> bool:
        """Return whether the class declares a FLEXT service base.

        Bases are matched by their declared root name, so ``s[Status]``,
        ``FlextService[Status]`` and ``service.FlextService[Status]`` all
        declare; an ambiguous name only keeps more methods with their owner.

        """
        for base in owner.bases:
            root = FlextInfraUtilitiesRopeAnalysis.Tree.unparse(base).split(
                "[", maxsplit=1
            )[0]
            if root.rsplit(".", maxsplit=1)[-1].strip() in c.Infra.SERVICE_BASE_ROOTS:
                return True
        return False

    @staticmethod
    def _receiver_method_at(
        tree: t.Infra.AstModule,
        issue: p.Infra.Issue,
        path: Path,
    ) -> tuple[t.Infra.AstClassDefinition, t.Infra.AstFunctionDefinition]:
        """Return the class method Ruff reports as never reading its receiver.

        Ruff reports the finding at the method's name on its ``def`` line and
        names the method in its message, so line and name select one method.

        Returns:
            The owning class and the method the finding names.

        Raises:
            ValueError: If no class method with a receiver matches the finding.

        """
        for owner in FlextInfraUtilitiesRopeAnalysis.walk_ast_nodes(tree):
            if not isinstance(owner, FlextInfraUtilitiesRopeAnalysis.Tree.ClassDef):
                continue
            for method in owner.body:
                if (
                    isinstance(method, c.Infra.AST_FUNCTION_TYPES)
                    and method.lineno == issue.line
                    and f"`{method.name}`" in issue.message
                    and (*method.args.posonlyargs, *method.args.args)
                ):
                    return owner, method
        msg = f"{path}: no class method with a receiver matches line {issue.line}"
        raise ValueError(msg)

    @classmethod
    def _static_method_edits(
        cls,
        source: str,
        lines: Sequence[str],
        method: t.Infra.AstFunctionDefinition,
        path: Path,
    ) -> tuple[tuple[int, int, str], ...]:
        """Declare ``method`` static: drop its receiver, add the decorator.

        The receiver is removed with the separator that follows it; a receiver
        that was the only parameter leaves empty parentheses. ``@staticmethod``
        becomes the outermost decorator at the method's own indentation. No
        other byte of the method changes.

        Returns:
            The decorator insertion and the receiver removal.

        Raises:
            ValueError: If a comment or a default sits beside the receiver, or
                the method does not start its own line.

        """
        args = method.args
        receiver = (*args.posonlyargs, *args.args)[0]
        start = cls._offset(lines, receiver.lineno, receiver.col_offset)
        cursor = cls._skip_blank(
            source,
            cls._offset(
                lines,
                receiver.end_lineno or receiver.lineno,
                receiver.end_col_offset or 0,
            ),
            path,
        )
        if source[cursor] == ",":
            cursor = cls._skip_blank(source, cursor + 1, path)
            if args.posonlyargs == [receiver] and source[cursor] == "/":
                cursor = cls._skip_blank(source, cursor + 1, path)
                if source[cursor] == ",":
                    cursor = cls._skip_blank(source, cursor + 1, path)
        elif source[cursor] != ")":
            msg = f"{path}: receiver of {method.name} is not a plain parameter"
            raise ValueError(msg)
        if source[cursor] == ")":
            opening = source.rindex("(", 0, start) + 1
            if source[opening:start].strip():
                msg = f"{path}: signature of {method.name} holds more than its receiver"
                raise ValueError(msg)
            start = opening
        first_line = min((
            method.lineno,
            *(decorator.lineno for decorator in method.decorator_list),
        ))
        head = lines[first_line - 1]
        indent = head[: len(head) - len(head.lstrip(" \t"))]
        if not head.lstrip(" \t").startswith(("@", "def ", "async ")):
            msg = f"{path}: {method.name} does not start its own line"
            raise ValueError(msg)
        line_start = cls._offset(lines, first_line, 0)
        return (
            (line_start, line_start, f"{indent}@staticmethod\n"),
            (start, cursor, ""),
        )

    @staticmethod
    def _skip_blank(source: str, index: int, path: Path) -> int:
        """Return the first index at or after ``index`` that is not blank.

        Returns:
            The index of the next signature token.

        Raises:
            ValueError: If a comment or line continuation sits in the span.

        """
        while source[index] in " \t\r\n":
            index += 1
        if source[index] in "#\\":
            msg = f"{path}: comment or continuation beside a removed receiver"
            raise ValueError(msg)
        return index

    @staticmethod
    def _offset(lines: Sequence[str], lineno: int, col_offset: int) -> int:
        """Convert an AST position (1-based line, UTF-8 column) to a str index.

        Returns:
            The resulting ``int``.

        """
        prefix = sum(len(text) for text in lines[: lineno - 1])
        column = len(
            lines[lineno - 1]
            .encode(c.DEFAULT_ENCODING)[:col_offset]
            .decode(c.DEFAULT_ENCODING),
        )
        return prefix + column

    @classmethod
    def _literal(
        cls,
        lines: Sequence[str],
        docstring: t.Infra.AstExpressionStatement,
        path: Path,
    ) -> tuple[int, int, str]:
        """Return the span and text of one triple-double-quoted docstring.

        Returns:
            The span and text of one triple-double-quoted docstring.

        Raises:
            ValueError: If the docstring is not a triple-double-quoted literal.

        """
        value = docstring.value
        start = cls._offset(lines, value.lineno, value.col_offset)
        end = cls._offset(
            lines,
            value.end_lineno or value.lineno,
            value.end_col_offset or 0,
        )
        raw = "".join(lines)[start:end]
        body = raw.lstrip("rRuU")
        delimiter = '"""'
        if not (
            body.startswith(delimiter)
            and body.endswith(delimiter)
            and len(body) >= 2 * len(delimiter)
        ):
            msg = f'{path}: docstring at line {value.lineno} is not a """ literal'
            raise ValueError(msg)
        return start, end, raw

    @staticmethod
    def _split_literal(raw: str) -> tuple[str, str]:
        """Split a docstring literal into its string prefix and inner text.

        Returns:
            The resulting ``tuple[str, str]``.

        """
        prefix = raw[: len(raw) - len(raw.lstrip("rRuU"))]
        # A blank line inside a docstring carries no indentation.
        inner = re.sub(r"(?m)^[ \t]+$", "", raw[len(prefix) + 3 : -3])
        return prefix, inner

    @staticmethod
    def _returns_entry(function: t.Infra.AstFunctionDefinition) -> str:
        """Describe the returned value: the summary's object, else its type.

        Returns:
            The resulting ``str``.

        """
        summary = (
            FlextInfraUtilitiesRopeAnalysis.Tree.docstring(function) or ""
        ).splitlines()[0]
        match = re.match(r"(?i)returns?\s+(?P<rest>.+)", summary.strip().rstrip("."))
        if match:
            rest = match.group("rest")
            return f"{rest[:1].upper()}{rest[1:]}."
        if function.returns is None:
            return "The resulting value."
        rendered = FlextInfraUtilitiesRopeAnalysis.Tree.unparse(function.returns)
        return f"The resulting ``{rendered}``."

    @staticmethod
    def _yields_entry(function: t.Infra.AstFunctionDefinition) -> str:
        """Describe each yielded value by the iterator's element type.

        Returns:
            The resulting ``str``.

        """
        if isinstance(function.returns, FlextInfraUtilitiesRopeAnalysis.Tree.Subscript):
            element = function.returns.slice
            if (
                isinstance(element, FlextInfraUtilitiesRopeAnalysis.Tree.Tuple)
                and element.elts
            ):
                element = element.elts[0]
            return f"Each ``{FlextInfraUtilitiesRopeAnalysis.Tree.unparse(element)}``."
        return "Each yielded value."

    @classmethod
    def _raises_entry(
        cls,
        function: t.Infra.AstFunctionDefinition,
        issue: p.Infra.Issue,
        path: Path,
    ) -> str:
        """Name the raised exception and the conditions that raise it.

        Every ``raise`` of the named exception in the function contributes
        its condition: the static text its message states, else the ``if``
        test that guards it.

        Returns:
            The ``Raises`` entry for the exception.

        Raises:
            ValueError: If no raise of the named exception in the function
                states or is guarded by a condition.

        """
        name = cls._finding_exception(issue, path)
        parents = FlextInfraUtilitiesRopeAnalysis.ast_parent_map(function)
        clauses = [
            cls._raise_condition(function, raised, parents)
            for raised in FlextInfraUtilitiesRopeAnalysis.walk_ast_nodes(function)
            if isinstance(raised, FlextInfraUtilitiesRopeAnalysis.Tree.Raise)
            and name.rsplit(".", maxsplit=1)[-1] in cls._raised_names(raised, parents)
        ]
        if not clauses:
            msg = f"{path}: {function.name} holds no raise of {name}"
            raise ValueError(msg)
        joined = "; or ".join(dict.fromkeys(clauses))
        return f"{name}: {joined[:1].upper()}{joined[1:]}."

    @staticmethod
    def _finding_exception(issue: p.Infra.Issue, path: Path) -> str:
        """Return the exception a raise-documentation finding names.

        Returns:
            The exception name quoted in the finding message.

        Raises:
            ValueError: If the finding names no exception.

        """
        named = re.search(r"`(?P<name>[^`]+)`", issue.message)
        if named is None:
            msg = f"{path}: raise finding names no exception: {issue.message}"
            raise ValueError(msg)
        return named.group("name")

    @staticmethod
    def _raised_names(
        raised: t.Infra.AstRaiseStatement,
        parents: Mapping[int, t.Infra.RopeAstNode],
    ) -> frozenset[str]:
        """Return the exception names one ``raise`` statement raises.

        A bare ``raise`` re-raises what its enclosing handler caught.

        Returns:
            The unqualified names of the raised exception classes.

        """
        if raised.exc is not None:
            target = (
                raised.exc.func
                if isinstance(raised.exc, FlextInfraUtilitiesRopeAnalysis.Tree.Call)
                else raised.exc
            )
            return frozenset({
                FlextInfraUtilitiesRopeAnalysis.Tree.unparse(target).rsplit(
                    ".", maxsplit=1
                )[-1]
            })
        node: t.Infra.RopeAstNode = raised
        while (parent := parents.get(id(node))) is not None:
            if (
                isinstance(parent, FlextInfraUtilitiesRopeAnalysis.Tree.ExceptHandler)
                and parent.type is not None
            ):
                caught = (
                    parent.type.elts
                    if isinstance(
                        parent.type, FlextInfraUtilitiesRopeAnalysis.Tree.Tuple
                    )
                    else (parent.type,)
                )
                return frozenset(
                    FlextInfraUtilitiesRopeAnalysis.Tree.unparse(item).rsplit(
                        ".", maxsplit=1
                    )[-1]
                    for item in caught
                )
            node = parent
        return frozenset()

    @classmethod
    def _raise_condition(
        cls,
        function: t.Infra.AstFunctionDefinition,
        raised: t.Infra.AstRaiseStatement,
        parents: Mapping[int, t.Infra.RopeAstNode],
    ) -> str:
        """Return the clause under which one ``raise`` statement runs.

        Returns:
            ``if`` and the static text of the raised message up to its first
            colon; else ``if`` and the nearest guarding ``if`` test or caught
            exception; else ``always``, for a raise the body always reaches.

        """
        if (
            isinstance(raised.exc, FlextInfraUtilitiesRopeAnalysis.Tree.Call)
            and raised.exc.args
        ):
            message = raised.exc.args[0]
            if isinstance(message, FlextInfraUtilitiesRopeAnalysis.Tree.Name):
                assigned = [
                    node.value
                    for node in FlextInfraUtilitiesRopeAnalysis.walk_ast_nodes(function)
                    if isinstance(node, FlextInfraUtilitiesRopeAnalysis.Tree.Assign)
                    and node.lineno < raised.lineno
                    and any(
                        isinstance(target, FlextInfraUtilitiesRopeAnalysis.Tree.Name)
                        and target.id == message.id
                        for target in node.targets
                    )
                ]
                if assigned:
                    message = max(assigned, key=lambda value: value.lineno)
            # The literal prefix of an f-string stops at its first placeholder,
            # which can leave the opener or quote that wrapped it dangling.
            stated = (
                cls
                ._static_text(message)
                .split(":", maxsplit=1)[0]
                .rstrip(" .([{'\"`")
                .strip()
            )
            if stated:
                return f"if {stated}"
        node: t.Infra.RopeAstNode = raised
        while (parent := parents.get(id(node))) is not None and parent is not function:
            if isinstance(parent, FlextInfraUtilitiesRopeAnalysis.Tree.If):
                test = FlextInfraUtilitiesRopeAnalysis.Tree.unparse(parent.test)
                return (
                    f"if ``{test}``" if node in parent.body else f"if ``not ({test})``"
                )
            if (
                isinstance(parent, FlextInfraUtilitiesRopeAnalysis.Tree.ExceptHandler)
                and parent.type is not None
            ):
                caught = FlextInfraUtilitiesRopeAnalysis.Tree.unparse(parent.type)
                return f"if a ``{caught}`` is caught"
            node = parent
        return "always"

    @staticmethod
    def _static_text(node: t.Infra.AstExpression) -> str:
        """Return the literal prefix of a string or f-string expression.

        Returns:
            The literal prefix of a string or f-string expression.

        """
        if isinstance(
            node, FlextInfraUtilitiesRopeAnalysis.Tree.Constant
        ) and isinstance(node.value, str):
            return node.value
        if isinstance(node, FlextInfraUtilitiesRopeAnalysis.Tree.JoinedStr):
            prefix: list[str] = []
            for part in node.values:
                if not (
                    isinstance(part, FlextInfraUtilitiesRopeAnalysis.Tree.Constant)
                    and isinstance(part.value, str)
                ):
                    break
                prefix.append(part.value)
            return "".join(prefix)
        return ""

    @staticmethod
    def _summary_for(
        definition: t.Infra.AstClassDefinition | t.Infra.AstFunctionDefinition,
    ) -> str:
        """Derive a one-line summary from a definition's declared name.

        Returns:
            The resulting ``str``.

        """
        name = definition.name
        if isinstance(definition, FlextInfraUtilitiesRopeAnalysis.Tree.ClassDef):
            return (
                f"Tests for ``{name.removeprefix('Tests')}``."
                if name.startswith("Tests") and name != "Tests"
                else f"Define ``{name}``."
            )
        if name == "__init__":
            return "Initialize the instance."
        if name.startswith("test_"):
            return f"Test {name.removeprefix('test_').replace('_', ' ')}."
        return f"Provide ``{name}``."

    @classmethod
    def _with_sections(
        cls,
        raw: str,
        indent: str,
        wanted: Mapping[str, Sequence[str]],
    ) -> str:
        """Return the docstring literal with the wanted sections appended.

        Returns:
            The docstring literal with the wanted sections appended.

        """
        width = FlextInfraUtilitiesProjectManagedArtifacts.native_tool_setting(
            config.Infra.tooling, "ruff", "line-length", int
        )
        prefix, inner = cls._split_literal(raw)
        inner = inner.rstrip()
        appended: list[str] = []
        for header in ("Returns", "Yields", "Raises"):
            entries = wanted.get(header)
            if not entries:
                continue
            block = [
                wrapped
                for entry in dict.fromkeys(entries)
                for wrapped in textwrap.wrap(
                    cls._literal_safe(entry, prefix),
                    width=width,
                    initial_indent=f"{indent}    ",
                    subsequent_indent=f"{indent}        ",
                    break_long_words=False,
                    break_on_hyphens=False,
                )
            ]
            existing = re.search(
                rf"^{re.escape(indent)}{header}:\s*$",
                inner,
                re.MULTILINE,
            )
            if existing is None:
                appended.append("\n".join((f"{indent}{header}:", *block)))
                continue
            following = re.search(
                rf"^{re.escape(indent)}\S[^\n]*:\s*$",
                inner[existing.end() :],
                re.MULTILINE,
            )
            cut = existing.end() + following.start() if following else len(inner)
            inner = f"{inner[:cut].rstrip()}\n" + "\n".join(block) + inner[cut:]
        if appended:
            inner = f"{inner}\n\n" + "\n\n".join(appended)
        return f'{prefix}"""{inner}\n{indent}"""'

    @staticmethod
    def _notice_span(inner: str, path: Path) -> tuple[int, int, str]:
        """Locate the notice paragraph span and the text that follows it.

        The notice paragraph starts at the line the declared notice pattern
        (``settings.ruff.lint.flake8-copyright.notice-rgx``) matches and runs to the
        next blank line.

        Returns:
            The resulting ``(first, last, after)`` notice span.

        Raises:
            ValueError: If module docstring carries no copyright notice.

        """
        found = re.search(
            FlextInfraUtilitiesProjectManagedArtifacts.native_tool_setting(
                config.Infra.tooling, "ruff.lint.flake8-copyright", "notice-rgx", str
            ),
            inner,
        )
        if found is None:
            msg = f"{path}: module docstring carries no copyright notice"
            raise ValueError(msg)
        first = inner.rfind("\n", 0, found.start()) + 1
        blank = inner.find("\n\n", found.end())
        last = len(inner) if blank < 0 else blank
        return first, last, inner[last:].strip("\n")

    @classmethod
    def notice_last(cls, source: str, *, path: Path) -> str:
        """Return ``source`` with its docstring notice paragraph as the last text.

        The notice paragraph starts at the line the declared notice pattern
        (``settings.ruff.lint.flake8-copyright.notice-rgx``) matches and runs to the
        next blank line; the other paragraphs keep their order. ``path`` names
        the module in every refusal.

        Returns:
            The rewritten source; ``source`` itself when the notice already
            closes the docstring.

        Raises:
            ValueError: If the module has no docstring or its docstring
                carries no notice.

        """
        docstring = cls._docstring_expr(
            FlextInfraUtilitiesRopeAnalysis.Tree.parse_module_source(
                source, filename=str(path)
            )
        )
        if docstring is None:
            msg = f"{path}: module has no docstring carrying a notice"
            raise ValueError(msg)
        start, end, raw = cls._literal(
            source.splitlines(keepends=True),
            docstring,
            path,
        )
        prefix, inner = cls._split_literal(raw)
        first, last, after = cls._notice_span(inner, path)
        if not after.strip():
            return source
        before = inner[:first].rstrip("\n")
        text = f"{before}\n\n{after}" if before.strip() else after
        updated = cls._with_notice(f'{prefix}"""{text}"""', inner[first:last].strip())
        rewritten = f"{source[:start]}{updated}{source[end:]}"
        FlextInfraUtilitiesRopeAnalysis.Tree.parse_module_source(
            rewritten, filename=str(path)
        )
        return rewritten

    @classmethod
    def _with_notice(cls, raw: str, notice: str) -> str:
        """Return the module docstring with the notice as its last lines.

        Returns:
            The module docstring with the notice as its last lines.

        """
        prefix, inner = cls._split_literal(raw)
        return f'{prefix}"""{inner.strip()}\n\n{notice}\n"""'

    @staticmethod
    def _literal_safe(text: str, prefix: str) -> str:
        r"""Return ``text`` escaped for a ``\"\"\"`` literal with ``prefix``.

        A raw literal keeps backslashes verbatim, so only a run of three
        double quotes is rewritten; a plain literal escapes its backslashes
        and quote runs. Derived text then cannot end or alter the literal it
        is written into.

        Returns:
            ``text`` as it can be written inside the literal.

        """
        if "r" in prefix.lower():
            return text.replace('"""', "'''")
        return text.replace("\\", "\\\\").replace('"""', '\\"\\"\\"')

    # -- line-too-long: wrap what Ruff format cannot ---------------------------------

    @classmethod
    def wrap_long_lines(
        cls,
        source: str,
        line_numbers: Sequence[int],
        *,
        limit: int,
    ) -> str:
        """Return ``source`` with every wrappable long line wrapped.

        Ruff format wraps expressions but never splits a string literal or a
        comment. A long single-line string literal is split after spaces into
        implicit concatenation, inside its enclosing brackets or inside new
        parentheses; a long full-line comment is reflowed at the same indent,
        and a trailing comment on an otherwise fitting code line moves to its
        own line at the same indent. An annotated name is parenthesized, so
        the formatter can put it on its own line. Directives that bind to their line
        (``type:``, ``noqa``, ``fmt:``, ``ruff:``, ``pylint:``, ``isort:``)
        keep their position. The parser folds implicit
        concatenation and drops comments, so the repaired module's AST must
        equal the original one. A line holding neither keeps its text and its
        finding.

        A line inside a ``# /// <type>`` structured comment block keeps its
        text and its finding: the block carries TOML that a reflow breaks
        while the AST stays equal, so the repaired module must also keep
        every such block byte for byte.

        Returns:
            The repaired source.

        Raises:
            ValueError: If a repair would change the module AST or the text of
                a structured comment block.

        """
        tree = FlextInfraUtilitiesRopeAnalysis.Tree.parse_module_source(source)
        before = FlextInfraUtilitiesRopeAnalysis.Tree.dump(tree)
        blocks = cls.script_metadata_blocks(source)
        structured = {
            number
            for block in blocks
            for number in range(
                source.count("\n", 0, block.start()) + 1,
                source.count("\n", 0, block.end()) + 2,
            )
        }
        lines = source.splitlines(keepends=True)
        tokens = tuple(tokenize.generate_tokens(io.StringIO(source).readline))
        for number in sorted(set(line_numbers) - structured, reverse=True):
            line = lines[number - 1]
            if len(line.rstrip("\r\n")) <= limit:
                continue
            replacement = (
                cls._line_wrap_trailing_comment(line, number, tokens, limit)
                or cls._line_wrap_comment(
                    line,
                    number,
                    tokens,
                    limit,
                )
                or cls._line_wrap_literal(line, number, tokens, limit)
                or cls.line_wrap_annotation(line, number, tree)
            )
            if replacement is not None:
                lines[number - 1] = replacement
        repaired = "".join(lines)
        if (
            FlextInfraUtilitiesRopeAnalysis.Tree.dump(
                FlextInfraUtilitiesRopeAnalysis.Tree.parse_module_source(repaired)
            )
            != before
        ):
            msg = "line wrap changed the module AST"
            raise ValueError(msg)
        if [block.group(0) for block in cls.script_metadata_blocks(repaired)] != [
            block.group(0) for block in blocks
        ]:
            msg = "line wrap changed a structured comment block"
            raise ValueError(msg)
        return repaired

    @staticmethod
    def line_wrap_annotation(line: str, number: int, tree: ast.Module) -> str | None:
        """Parenthesize an annotation the formatter has no point to split.

        Returns:
            The annotation, the value of a named mapping key, or the first
            operand the formatter left alone on the line, inside parentheses;
            ``None`` when the line holds anything else.

        """
        match = re.fullmatch(r"([ \t]*)(\w+): ([\w.\[\], |]+?)(,?)(\r?\n?)", line)
        if match is None:
            return None
        indent, name, annotation, comma, ending = match.groups()
        first, last = (len(line[:end].encode()) for end in match.span(3))
        expressions = (
            expression
            for node in ast.walk(tree)
            for expression in (
                node.values
                if isinstance(node, ast.Dict)
                else (node.annotation,)
                if isinstance(node, (ast.arg, ast.AnnAssign))
                else ()
            )
            if expression is not None
        )
        if (number, first, number, last) not in {
            (item.lineno, item.col_offset, item.end_lineno, item.end_col_offset)
            for expression in expressions
            for item in ast.walk(expression)
            if isinstance(item, ast.expr)
        }:
            return None
        return f"{indent}{name}: (\n{indent}    {annotation}\n{indent}){comma}{ending}"

    @staticmethod
    def _line_wrap_trailing_comment(
        line: str,
        number: int,
        tokens: Sequence[tokenize.TokenInfo],
        limit: int,
    ) -> str | None:
        """Move a trailing comment above its code line when the code fits.

        Returns:
            The code line with the comment on its own line, or ``None`` when
            the line has no trailing comment, when the code part alone exceeds
            the limit, or when the comment is a line-binding directive.

        """
        comment = next(
            (
                token
                for token in tokens
                if token.start[0] == number and token.type == tokenize.COMMENT
            ),
            None,
        )
        indent = line[: len(line) - len(line.lstrip())]
        if comment is None or comment.start[1] == len(indent):
            return None
        code = line[: comment.start[1]].rstrip()
        if not code or len(code) > limit:
            return None
        directive = comment.string.lstrip("# ").lower()
        if directive.startswith((
            "type:",
            "noqa",
            "fmt:",
            "ruff:",
            "pylint:",
            "isort:",
        )):
            return None
        newline = line[len(line.rstrip("\r\n")) :]
        return f"{indent}{comment.string}{newline}{code}{newline}"

    @staticmethod
    def _line_wrap_comment(
        line: str,
        number: int,
        tokens: Sequence[tokenize.TokenInfo],
        limit: int,
    ) -> str | None:
        """Reflow one full-line comment into lines within the limit.

        Returns:
            The reflowed comment lines, or ``None`` when the line is no
            full-line comment or one of its words alone exceeds the limit.

        """
        comment = next(
            (
                token
                for token in tokens
                if token.start[0] == number and token.type == tokenize.COMMENT
            ),
            None,
        )
        indent = line[: len(line) - len(line.lstrip())]
        if comment is None or comment.start[1] != len(indent):
            return None
        prefix = f"{indent}{comment.string[:1]} "
        wrapped = textwrap.wrap(
            comment.string[1:].strip(),
            width=limit - len(prefix),
            break_long_words=False,
            break_on_hyphens=False,
        )
        if len(wrapped) <= 1 or any(
            len(prefix) + len(part) > limit for part in wrapped
        ):
            return None
        newline = line[len(line.rstrip("\r\n")) :]
        return "".join(f"{prefix}{part}{newline}" for part in wrapped)

    @classmethod
    def _line_wrap_literal(
        cls,
        line: str,
        number: int,
        tokens: Sequence[tokenize.TokenInfo],
        limit: int,
    ) -> str | None:
        """Split the longest splittable single-line string literal of one line.

        Returns:
            The line with its literal split, or ``None`` when no literal on the
            line can be split within the limit.

        """
        literals = sorted(
            cls._line_wrap_literals(tokens, number),
            key=lambda literal: literal.end - literal.start,
            reverse=True,
        )
        for literal in literals:
            text = line[literal.start : literal.end]
            column = literal.start if literal.bracketed else literal.start + 1
            cuts = cls._line_wrap_cuts(
                text, literal, column, limit - len(line[literal.end :].rstrip("\r\n"))
            )
            if not cuts:
                continue
            pieces = cls._line_wrap_pieces(text, literal, cuts)
            joined = f"\n{' ' * column}".join(pieces)
            body = joined if literal.bracketed else f"({joined})"
            return f"{line[: literal.start]}{body}{line[literal.end :]}"
        return None

    @staticmethod
    def _line_wrap_cuts(
        text: str,
        literal: p.Infra.LineWrapLiteral,
        column: int,
        limit: int,
    ) -> Sequence[int]:
        """Pick split offsets after spaces so every piece fits the limit.

        A split never lands inside an escape sequence or an f-string
        replacement field.

        Returns:
            The split offsets, or an empty sequence when the literal cannot fit.

        """
        opening = len(literal.prefix) + len(literal.quote)
        closing = len(literal.quote)
        safe: list[int] = []
        braces = 0
        escaped = False
        for index in range(opening, len(text) - closing):
            char = text[index]
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == "{":
                braces += 1
            elif char == "}":
                braces = max(braces - 1, 0)
            elif char in {" ", ",", ";"} and not braces:
                safe.append(index + 1)
        cuts: list[int] = []
        anchor = 0
        while column + (opening if cuts else 0) + len(text) - anchor > limit:
            reopen = opening if cuts else 0
            fitting = [
                cut
                for cut in safe
                if cut > anchor and column + reopen + cut - anchor + closing <= limit
            ]
            if not fitting:
                return ()
            anchor = fitting[-1]
            cuts.append(anchor)
        return tuple(cuts)

    @staticmethod
    def _line_wrap_pieces(
        text: str,
        literal: p.Infra.LineWrapLiteral,
        cuts: Sequence[int],
    ) -> Sequence[str]:
        """Split one literal at the given offsets into closed literals.

        Returns:
            The literal pieces, each with its own prefix and quotes.

        """
        reopen = f"{literal.prefix}{literal.quote}"
        bounds = (0, *cuts, len(text))
        return tuple(
            (reopen if index else "")
            + text[start:end]
            + (literal.quote if index < len(bounds) - 2 else "")
            for index, (start, end) in enumerate(pairwise(bounds))
        )

    @classmethod
    def _line_wrap_literals(
        cls,
        tokens: Sequence[tokenize.TokenInfo],
        number: int,
    ) -> Sequence[p.Infra.LineWrapLiteral]:
        """Return each single-quoted single-line string literal of one line.

        Returns:
            The literals of the line with their bracket context.

        """
        depths = cls._line_wrap_bracket_depths(tokens, number)
        literals: list[p.Infra.LineWrapLiteral] = []
        for start, end, head in cls._line_wrap_spans(tokens, number):
            body = head.lstrip("rRbBuUfFtT")
            quote = body[:1]
            if body[:3] == quote * 3:
                continue
            literals.append(
                m.Infra.LineWrapLiteral(
                    start=start,
                    end=end,
                    prefix=head[: len(head) - len(body)],
                    quote=quote,
                    bracketed=depths.get(start, 0) > 0,
                ),
            )
        return tuple(literals)

    @staticmethod
    def _line_wrap_bracket_depths(
        tokens: Sequence[tokenize.TokenInfo],
        number: int,
    ) -> Mapping[int, int]:
        """Map each token column of one line to its bracket nesting depth.

        Returns:
            Column to bracket depth for every token starting on the line.

        """
        depth = 0
        depths: MutableMapping[int, int] = {}
        for token in tokens:
            if token.start[0] > number:
                break
            if token.start[0] == number:
                depths.setdefault(token.start[1], depth)
            if token.type == tokenize.OP and token.string in {"(", "[", "{"}:
                depth += 1
            elif token.type == tokenize.OP and token.string in {")", "]", "}"}:
                depth -= 1
        return depths

    @staticmethod
    def _line_wrap_spans(
        tokens: Sequence[tokenize.TokenInfo],
        number: int,
    ) -> Sequence[tuple[int, int, str]]:
        """Return the column span and opening text of each literal on one line.

        Returns:
            ``(start, end, opening)`` per plain or f-string literal of the line.

        """
        spans: list[tuple[int, int, str]] = []
        opened: tokenize.TokenInfo | None = None
        for token in tokens:
            if token.type == tokenize.FSTRING_START:
                opened = token
            elif token.type == tokenize.FSTRING_END and opened is not None:
                if opened.start[0] == token.end[0] == number:
                    spans.append((opened.start[1], token.end[1], opened.string))
                opened = None
            elif (
                opened is None
                and token.type == tokenize.STRING
                and token.start[0] == token.end[0] == number
            ):
                spans.append((token.start[1], token.end[1], token.string))
        return tuple(spans)


__all__: list[str] = ["FlextInfraUtilitiesLintRecipes"]
