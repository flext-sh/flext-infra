"""Pyproject provenance and custom Make policy projections.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from pathlib import Path

from flext_infra import __version__, c, m, p, r, t
from flext_infra.codegen._conform import FlextInfraCodegenConformFilePlans
from flext_infra.deps import FlextInfraExtraPathsManager


class FlextInfraCodegenConformPyprojectPolicy(FlextInfraCodegenConformFilePlans):
    """Pyproject provenance and custom Make policy projections."""

    @classmethod
    def rendered_by_stamp(cls) -> str:
        """Return the render-provenance line for the running generator.

        Returns:
            The provenance marker followed by the generator version.

        """
        return f"{c.Infra.RENDERED_BY_MARKER}{__version__}"

    @classmethod
    def published_pyproject_source(cls, formatted: str) -> str:
        """Return the final pyproject bytes every writer of one run publishes.

        Replace only the leading generated header and render provenance. The
        remaining source retains its authored comments, and publishing it again
        keeps exactly one current header.

        Returns:
            The header-carrying pyproject source.

        """
        source = formatted.lstrip()
        if source.startswith(c.Infra.BANNER):
            source = source.removeprefix(c.Infra.BANNER)
            if source.startswith(c.Infra.RENDERED_BY_MARKER):
                source = source.partition("\n")[2]
        return f"{c.Infra.BANNER}{cls.rendered_by_stamp()}\n{source.lstrip()}"

    @staticmethod
    def _scaffold_python_dirs(
        entries: Sequence[p.Infra.TemplateEntrySpec],
        profile: c.Infra.MakeProfile,
        *,
        root: Path,
        package: bool = True,
    ) -> Sequence[str]:
        """Return Python roots the selected scaffold manifest actually creates.

        Returns:
            Python roots the selected scaffold manifest actually creates.

        """
        generated_roots = {
            Path(entry.destination).parts[0]
            for entry in entries
            if profile in entry.profiles
            and entry.source is not None
            and Path(entry.destination).parts
        }
        rules = FlextInfraExtraPathsManager.pyrefly_path_rules(root)
        source_dir = rules.source_dir
        return tuple(
            directory
            for directory in rules.env_dirs
            if directory in generated_roots and (package or directory != source_dir)
        )

    @classmethod
    def _existing_topology(
        cls,
        target: p.Infra.RepositoryConformTarget,
        codegen: p.Infra.CodegenConfigSpec,
    ) -> p.Infra.PyprojectDeclaredTopology:
        """Declare one existing repository's topology for every manifest owner.

        Returns:
            The declared shipped shape, scaffold roots and analysis exclusions.

        """
        project = target.project
        return m.Infra.PyprojectDeclaredTopology(
            root_modules=project.root_modules if project is not None else (),
            root_packages=project.root_packages if project is not None else (),
            repository_namespace_packages=(
                project.repository_namespace_packages if project is not None else ()
            ),
            packaged_data_paths=(
                project.packaged_data_paths if project is not None else ()
            ),
            packaged_data_excludes=(
                project.packaged_data_excludes if project is not None else ()
            ),
            declared_python_dirs=tuple(
                cls._scaffold_python_dirs(
                    codegen.templates.entries,
                    target.make_profile,
                    root=target.root,
                    package=target.repository.package,
                ),
            ),
            analysis_exclusions=tuple(
                path.as_posix() for path in target.external_dependency_paths
            ),
        )

    @classmethod
    def validate_custom_make(
        cls,
        content: str,
        policy: p.Infra.CustomHandlerPolicy,
    ) -> p.Result[bool]:
        """Reject public targets, aliases, includes, and toolchain declarations.

        Returns:
            The resulting custom-handler validation.

        """
        target_re = re.compile(policy.target_pattern)
        logical_lines = cls._logical_make_lines(content, policy)
        if logical_lines.failure:
            return r[bool].from_failure(logical_lines)
        in_define = False
        for line_number, raw_line in logical_lines.value:
            if in_define:
                in_define = not raw_line.startswith("endef")
                continue
            if raw_line.startswith("define "):
                if not policy.allow_toolchain_declarations:
                    return r[bool].fail(
                        f"{policy.filename} line {line_number} "
                        "declares a macro, which this profile forbids",
                    )
                in_define = True
                continue
            if cls._skippable_make_line(raw_line):
                continue
            verdict = cls._judge_make_line(target_re, policy, line_number, raw_line)
            if verdict is not None:
                return verdict
        return r[bool].ok(value=True)

    @staticmethod
    def _judge_make_line(
        target_re: t.RegexPattern,
        policy: p.Infra.CustomHandlerPolicy,
        line_number: int,
        raw_line: str,
    ) -> p.Result[bool] | None:
        """Judge one logical make line against the custom-handler policy.

        Returns:
            A validation failure or None when the line is accepted.

        """
        phony_names = (
            raw_line.partition(":")[2].strip().split()
            if raw_line.startswith(".PHONY:")
            else None
        )
        target = raw_line.partition(":")[0].strip() if ":" in raw_line else ""
        banned = target in {"pre-commit", "_custom-pre-commit"} or (
            phony_names is not None
            and bool({"pre-commit", "_custom-pre-commit"} & set(phony_names))
        )
        if banned:
            return r[bool].fail("mandatory approval cannot be a custom target")
        if phony_names is not None:
            if phony_names and all(target_re.fullmatch(name) for name in phony_names):
                return None
        elif target and target_re.fullmatch(target):
            return None
        if c.Infra.MAKE_ASSIGNMENT_RE.match(
            raw_line,
        ) or c.Infra.MAKE_DIRECTIVE_RE.match(raw_line):
            return (
                None
                if policy.allow_toolchain_declarations
                else r[bool].fail(
                    f"{policy.filename} line {line_number} "
                    "declares a variable, which this profile forbids",
                )
            )
        if target and policy.allow_public_targets:
            return None
        return r[bool].fail(
            f"{policy.filename} line {line_number} is not a private custom handler",
        )

    @staticmethod
    def _skippable_make_line(raw_line: str) -> bool:
        """Whether a logical make line carries no handler-decision weight.

        Returns:
            Whether this line needs no handler validation.

        """
        if not raw_line or raw_line.lstrip().startswith("#"):
            return True
        if raw_line[0].isspace():
            return True
        return bool(c.Infra.MAKE_CONDITIONAL_RE.match(raw_line))

    @staticmethod
    def _logical_make_lines(
        content: str,
        policy: p.Infra.CustomHandlerPolicy,
    ) -> p.Result[tuple[tuple[int, str], ...]]:
        """Collapse backslash continuations into reportable logical lines.

        Returns:
            The logical lines and their first physical line numbers.

        """
        result_type = r[tuple[tuple[int, str], ...]]
        logical_lines: list[tuple[int, str]] = []
        pending_line: str | None = None
        pending_number: int = 0
        for line_number, raw_line in enumerate(content.splitlines(), start=1):
            if (
                raw_line
                and not raw_line[0].isspace()
                and raw_line.rstrip().endswith("\\")
            ):
                trimmed = raw_line.rstrip()[:-1].rstrip()
                if pending_line is None:
                    pending_line = trimmed
                    pending_number = line_number
                else:
                    pending_line += " " + trimmed
                continue
            logical_line = raw_line
            logical_number = line_number
            if pending_line is not None:
                joined = pending_line + " " + raw_line.strip()
                if joined.rstrip().endswith("\\"):
                    pending_line = joined.rstrip()[:-1].rstrip()
                    continue
                logical_line = joined
                logical_number = pending_number
                pending_line = None
            logical_lines.append((logical_number, logical_line))
        if pending_line is not None:
            if pending_line.startswith(".PHONY:"):
                return result_type.fail(
                    f"{policy.filename} has an unterminated .PHONY continuation",
                )
            logical_lines.append((pending_number, pending_line))
        return result_type.ok(tuple(logical_lines))


__all__: list[str] = ["FlextInfraCodegenConformPyprojectPolicy"]
