"""Phase: Ensure standard Ruff configuration inline with known-first-party overlay.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from flext_infra import c, m, p, t, u
from flext_infra.check import FlextInfraGateRegistry
from flext_infra.deps import FlextInfraExtraPathsManager
from flext_infra.workspace import FlextInfraWorkspaceDetector


class FlextInfraEnsureRuffConfigPhase:
    """Ensure standard Ruff configuration inline with known-first-party overlay."""

    def __init__(
        self,
        tool_config: p.Infra.ToolConfigDocument,
        *,
        codegen: p.Infra.CodegenConfigSpec,
    ) -> None:
        """Bind the shared native policy without repository exemption overlays."""
        self._tool_config = tool_config
        self._codegen = codegen

    @staticmethod
    def _workspace_exclusion_globs(project_dir: Path) -> Sequence[str]:
        """Return immutable repository and explicit exclusion path globs.

        Content-only repositories are foreign, read-only trees and therefore
        never enter Ruff. Explicit ``exclusions`` extend that same typed scope
        for non-repository paths without duplicating repository declarations.

        Returns:
            Immutable repository and explicit exclusion path globs.

        Raises:
            ValueError: If ``paths.failure``.

        """
        if not (project_dir / c.PYPROJECT_FILENAME).is_file():
            return ()
        paths = FlextInfraWorkspaceDetector.analysis_exclusion_paths(project_dir)
        if paths.failure:
            raise ValueError(paths.error or "workspace analysis scope is unavailable")
        return sorted(path.as_posix() for path in paths.value)

    @staticmethod
    def _analysis_exclusion_root_set(project_dir: Path) -> frozenset[str]:
        """First segments of the detector's declared analysis exclusions.

        Deliberately a DIFFERENT authority from
        ``FlextInfraToolTablesPhase.excluded_roots`` (the manifest
        non-participant set): this
        set drives the namespace-packages projection and follows the
        workspace detector's analysis-exclusion paths (gitmodules-driven).
        Like the manifest authority it is order-independent: a repository
        declares a retired tree once and every root-scoped projection
        converges.

        Returns:
            The resulting ``frozenset[str]``.

        Raises:
            ValueError: If ``paths.failure``.

        """
        if not (project_dir / c.PYPROJECT_FILENAME).is_file():
            return frozenset()
        paths = FlextInfraWorkspaceDetector.analysis_exclusion_paths(project_dir)
        if paths.failure:
            raise ValueError(
                paths.error or "workspace analysis exclusions are unavailable",
            )
        return frozenset(p.parts[0] for p in paths.value if Path(p).parts)

    def per_file_ignores(
        self,
        project_root: Path,
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> t.JsonDict:
        """Compose the declared rows with one exact row per generated subfacade.

        Returns:
            The complete table for the published or the candidate sources.

        """
        rows = u.Cli.toml_mapping_ensure_path(
            u.Infra.native_tool_configuration(self._tool_config, c.Infra.RUFF),
            (c.Infra.LINT_SECTION, c.Infra.PER_FILE_IGNORES),
        )
        rules = self._tool_config.tools.ruff.lint.subfacade_rules
        return {
            **rows,
            **{
                module.as_posix(): list[t.JsonValue](rules)
                for module in u.Infra.subfacade_modules(
                    project_root, source_project=source_project
                )
                if rules
            },
        }

    def _phase(
        self,
        *,
        path: Path,
        facts: p.Infra.RuffProjectFacts,
    ) -> p.Infra.PhaseConfig:
        """Build the canonical Ruff phase for one project path.

        Returns:
            The resulting ``m.Infra.DepsToml.PhaseConfig``.

        """
        ruff_cfg = self._tool_config.tools.ruff
        delegated_rules = FlextInfraGateRegistry.default().delegated_lint_rules(
            ruff_cfg.lint.rule_owners,
            check_gates=self._codegen.make.check_gates_default,
            repair_gates=(
                *self._codegen.make.check_gates_fixable,
                *self._codegen.make.fmt_gates,
            ),
        )
        workspace_exclusions = (
            self._workspace_exclusion_globs(path.parent)
            if facts.analysis_exclusions is None
            else facts.analysis_exclusions
        )
        # Dev/tooling source roots are config-declared, but a repository that
        # retired a tree (e.g. scripts/) must not keep analyzer entries naming
        # it: ruff fails hard on src roots whose directories do not exist, and
        # the namespace-packages contract only holds for roots on disk. The
        # declared lists stay the SSOT; existence filters the projection, with
        # roots the active plan is materializing accepted as present (the
        # extra-paths manager owns that declared set). In a Git checkout a root
        # is present only when Git tracks it: an ignored or untracked local
        # tree (a scratch scripts/ dir) must not change the projection, or the
        # local and CI renders of the same commit diverge.
        generated_roots = FlextInfraExtraPathsManager(
            repository_root=path.parent,
            generated_python_roots=facts.generated_python_roots,
        ).generated_python_roots
        tracked_roots = u.Infra.git_tracked_top_level_dir_names(path.parent)

        def _present(directory: str) -> bool:
            if directory in generated_roots:
                return True
            if tracked_roots is not None:
                return directory in tracked_roots
            return (path.parent / directory).is_dir()

        existing_root = tuple(
            directory
            for directory in u.Infra.native_tool_strings(
                self._tool_config,
                "ruff",
                "src",
            )
            if _present(directory)
        )
        excluded_roots = self._analysis_exclusion_root_set(path.parent)
        existing_namespace_packages = {
            directory
            for directory in (
                *u.Infra.native_tool_strings(
                    self._tool_config,
                    "ruff",
                    "namespace-packages",
                ),
                *facts.repository_namespace_packages,
            )
            if directory not in excluded_roots
        }
        toml = m.Infra.DepsToml
        ruff_options = u.Infra.native_tool_configuration(
            self._tool_config, c.Infra.RUFF
        )
        ruff_options["target-version"] = (
            "py" + self._codegen.toolchain.python_version.replace(".", "")
        )
        ruff_options.update({
            "extend-exclude": list[t.JsonValue](
                sorted({
                    *self._codegen.analyzer_exclude_globs,
                    *workspace_exclusions,
                })
            ),
            "namespace-packages": list[t.JsonValue](
                sorted(existing_namespace_packages)
            ),
            "src": list[t.JsonValue](sorted(existing_root)),
        })
        lint_options = u.Cli.toml_mapping_ensure_table(
            ruff_options, c.Infra.LINT_SECTION
        )
        lint_options["ignore"] = list[t.JsonValue](
            sorted({
                *delegated_rules,
                *ruff_cfg.lint.ruling_disabled_rules,
                *u.Infra.native_tool_strings(
                    self._tool_config,
                    "ruff.lint",
                    "ignore",
                ),
            })
        )
        lint_options[c.Infra.PER_FILE_IGNORES] = self.per_file_ignores(path.parent)
        isort_options = u.Cli.toml_mapping_ensure_table(lint_options, c.Infra.ISORT)
        isort_options[c.Infra.KNOWN_FIRST_PARTY_HYPHEN] = list[t.JsonValue](
            sorted(facts.first_party)
        )
        return toml.PhaseConfig(
            name="ruff",
            operations=(toml.SetOp(key=c.Infra.RUFF, value=ruff_options),),
        )

    def apply_payload(
        self,
        payload: t.MutableJsonMapping,
        *,
        path: Path,
        analysis_exclusions: Sequence[str] | None = None,
        generated_python_roots: Sequence[str] = (),
        repository_namespace_packages: t.StrTuple = (),
    ) -> Sequence[str]:
        """Apply canonical Ruff settings directly to one normalized payload.

        ``analysis_exclusions`` is the caller's declared topology; ``None``
        derives the workspace exclusion globs on disk.

        Returns:
            The resulting ``Sequence[str]``.

        """
        changes = list(
            u.Infra.apply_toml_phases(
                payload,
                self._phase(
                    path=path,
                    facts=m.Infra.RuffProjectFacts(
                        first_party=u.Infra.first_party_namespaces(
                            path=path.parent,
                        ),
                        analysis_exclusions=analysis_exclusions,
                        generated_python_roots=generated_python_roots,
                        repository_namespace_packages=repository_namespace_packages,
                    ),
                ),
            ),
        )
        if u.Cli.toml_mapping_remove_key_if_present(payload, c.Infra.LINT_SECTION):
            changes.append("removed stale top-level [lint] section")
        return changes


__all__: list[str] = ["FlextInfraEnsureRuffConfigPhase"]
