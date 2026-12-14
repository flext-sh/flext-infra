"""Resolve ast-grep fixture owners and detect snapshot residue.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import stat
from collections.abc import Mapping, MutableMapping, Sequence
from pathlib import Path

from flext_infra import c, m, p, t, u


class FlextInfraCodemodSnapshotReconciler:
    """Resolve fixture owners and report snapshots no rule or test produces."""

    @classmethod
    def project_test_directories(
        cls,
        project_root: Path,
        *,
        project: p.Infra.ProjectSpec | None,
        excluded_roots: Sequence[Path] = (),
    ) -> tuple[str, ...]:
        """Resolve declared rule tests owned by this repository's packages.

        Package discovery uses only the checkout's source and flat layouts.
        Installed providers and separate member repositories own their scopes.

        Returns:
            Repository-relative test directories from the owned catalogs.

        """
        root = project_root.resolve()
        search_paths = (str(root / c.Infra.DEFAULT_SRC_DIR), str(root))
        package_names = (
            (
                project.package_name,
                *project.root_packages,
                *project.repository_namespace_packages,
            )
            if project is not None
            else (u.Infra.project_package_name(root),)
        )
        providers = {root}
        for name in filter(None, package_names):
            package = u.Infra.declared_package_dir(name, search_paths=search_paths)
            if package is not None:
                providers.add(package)
        excluded = tuple(path.resolve() for path in excluded_roots)
        test_dirs: set[str] = set()
        for provider in sorted(providers):
            config_path = provider / c.Infra.CODEMOD_ROPE_CONTRACTS_RELPATH
            if not config_path.is_file():
                continue
            resolved = config_path.resolve()
            if not resolved.is_relative_to(root) or any(
                resolved.is_relative_to(member) for member in excluded
            ):
                continue
            directories = cls.fixture_directories(
                config_path.parent,
                require_tests=False,
            )
            for directory in directories.test_dirs:
                resolved_directory = directory.resolve()
                if any(
                    resolved_directory.is_relative_to(member) for member in excluded
                ):
                    continue
                test_dirs.add(resolved_directory.relative_to(root).as_posix())
        return tuple(sorted(test_dirs))

    @staticmethod
    def config_root(rule: Path) -> Path:
        """Resolve the nearest ast-grep configuration that owns a rule.

        Returns:
            The resulting ``Path``.

        Raises:
            ValueError: If ast-grep rule has no owning sgconfig.yml.

        """
        for ancestor in rule.resolve().parents:
            if (ancestor / c.Infra.CODEMOD_ROPE_CONTRACTS_RELPATH.name).is_file():
                return ancestor
        msg = f"native rule has no owning contracts.yaml: {rule}"
        raise ValueError(msg)

    @classmethod
    def fixture_directories(
        cls,
        config_root: Path,
        *,
        require_tests: bool = True,
    ) -> p.Infra.ModFixtureDirectories:
        """Resolve only declared fixture directories without crossing symlinks.

        Scope discovery permits catalogs without tests; fixture operations
        still require their test configuration by default.

        Returns:
            The resulting ``m.Infra.ModFixtureDirectories``.

        """
        return cls._configuration_directories(
            config_root,
            fixtures=True,
            require_tests=require_tests,
        )

    @classmethod
    def scanner_directories(cls, config_root: Path) -> p.Infra.ModFixtureDirectories:
        """Resolve the native scanner's declared rule and utility directories.

        Returns:
            Rule and utility directories; fixture directories are not scan inputs.

        """
        return cls._configuration_directories(config_root, fixtures=False)

    @classmethod
    def _configuration_directories(
        cls,
        config_root: Path,
        *,
        fixtures: bool,
        require_tests: bool = True,
    ) -> p.Infra.ModFixtureDirectories:
        """Read one configuration through the shared declared-directory owner.

        Returns:
            The directories the selected native operation consumes.

        Raises:
            ValueError: If the native scanner configuration is not a regular file.

        """
        config_path = config_root / (
            c.Infra.CODEMOD_ROPE_CONTRACTS_RELPATH.name
            if fixtures
            else c.Infra.CODEMOD_CONFIG_FILENAME
        )
        if not stat.S_ISREG(config_path.lstat().st_mode):
            msg = f"ast-grep config must be a regular file: {config_path}"
            raise ValueError(msg)
        payload = u.Cli.yaml_safe_load(config_path).unwrap()
        if fixtures:
            catalog = u.Cli.config_decode(
                payload,
                m.Infra.RopeContractRules,
                source_path=config_path,
                metadata=m.Infra.RopeContractOrigin(owner_root=config_root),
            )
            if require_tests and not catalog.test_configs:
                msg = f"native catalog declares no testConfigs: {config_path}"
                raise ValueError(msg)
            declared = {
                c.Infra.CODEMOD_RULE_DIRS_KEY: (),
                c.Infra.CODEMOD_UTIL_DIRS_KEY: (),
                c.Infra.CODEMOD_TEST_DIR_KEY: tuple(
                    item.test_dir.as_posix() for item in catalog.test_configs
                ),
            }
        else:
            declared = cls._declared_directories(
                config_path, payload, fixtures=False, require_tests=require_tests
            )
        resolved = cls._resolved_directories(
            config_root,
            config_path,
            declared,
        )
        return m.Infra.ModFixtureDirectories(
            rule_dirs=resolved[c.Infra.CODEMOD_RULE_DIRS_KEY],
            util_dirs=resolved[c.Infra.CODEMOD_UTIL_DIRS_KEY],
            test_dirs=resolved[c.Infra.CODEMOD_TEST_DIR_KEY] if fixtures else (),
        )

    @staticmethod
    def _declared_directories(
        config_path: Path,
        payload: Mapping[str, t.JsonValue],
        *,
        fixtures: bool,
        require_tests: bool = True,
    ) -> Mapping[str, Sequence[t.JsonValue]]:
        """Read every declared fixture directory list from the ast-grep config.

        Returns:
            The declared rule, utility, and test directory entries.

        Raises:
            TypeError: If invalid ast-grep testConfigs contract; or if invalid
                ast-grep; or if ast-grep testConfig must be a mapping.

        """
        declared: MutableMapping[str, Sequence[t.JsonValue]] = {}
        for key in (c.Infra.CODEMOD_RULE_DIRS_KEY, c.Infra.CODEMOD_UTIL_DIRS_KEY):
            raw_value = payload.get(
                key,
                () if key == c.Infra.CODEMOD_UTIL_DIRS_KEY else None,
            )
            if not isinstance(raw_value, Sequence) or isinstance(raw_value, str):
                msg = f"invalid ast-grep {key} contract: {config_path}"
                raise TypeError(msg)
            declared[key] = raw_value
        if not fixtures:
            return declared
        raw_test_configs = payload.get(
            c.Infra.CODEMOD_TEST_CONFIGS_KEY,
            None if require_tests else (),
        )
        if not isinstance(raw_test_configs, Sequence) or isinstance(
            raw_test_configs,
            str,
        ):
            msg = f"invalid ast-grep testConfigs contract: {config_path}"
            raise TypeError(msg)
        test_dirs: list[t.JsonValue] = []
        for raw_test_config in raw_test_configs:
            if not isinstance(raw_test_config, Mapping):
                msg = f"ast-grep testConfig must be a mapping: {config_path}"
                raise TypeError(msg)
            test_dirs.append(raw_test_config.get(c.Infra.CODEMOD_TEST_DIR_KEY))
        declared[c.Infra.CODEMOD_TEST_DIR_KEY] = test_dirs
        return declared

    @staticmethod
    def _resolved_directories(
        config_root: Path,
        config_path: Path,
        declared: Mapping[str, Sequence[t.JsonValue]],
    ) -> Mapping[str, tuple[Path, ...]]:
        """Resolve every declared fixture directory under its config root.

        Returns:
            The resolved rule, utility, and test directories, deduplicated.

        Raises:
            ValueError: If invalid ast-grep; or if ast-grep; or if ast-grep
                fixture path must not be a symlink.

        """
        resolved: MutableMapping[str, tuple[Path, ...]] = {}
        for key, declared_paths in declared.items():
            directories: list[Path] = []
            for raw_dir in declared_paths:
                if not isinstance(raw_dir, str) or not raw_dir.strip():
                    msg = f"invalid ast-grep {key} entry: {config_path}"
                    raise ValueError(msg)
                relative = Path(raw_dir)
                if (
                    relative.is_absolute()
                    or ".." in relative.parts
                    or not relative.parts
                ):
                    msg = f"ast-grep {key} escapes or selects its owner: {raw_dir}"
                    raise ValueError(msg)
                directory = config_root
                for part in relative.parts:
                    directory /= part
                    if directory.is_symlink():
                        msg = (
                            f"ast-grep fixture path must not be a symlink: {directory}"
                        )
                        raise ValueError(msg)
                if not directory.is_dir():
                    msg = f"ast-grep {key} directory is missing: {directory}"
                    raise ValueError(msg)
                directories.append(directory)
            resolved[key] = tuple(dict.fromkeys(directories))
        return resolved

    @classmethod
    def stale_snapshots(
        cls,
        config_root: Path,
        rule_ids: frozenset[str] | None = None,
    ) -> Sequence[str]:
        """Describe every committed snapshot projection no current test produces.

        ``ast-grep test`` rejects a drifted or missing snapshot but accepts the
        snapshot file of a removed rule and the entry of a deleted test case.
        Report both for review without changing the fixtures. A selection
        limits the report to the requested rule IDs.

        Returns:
            The resulting ``Sequence[str]``.

        """
        directories = cls.fixture_directories(config_root)
        active_rule_ids = frozenset(
            rule.id
            for rule in u.Infra.codemod_catalog_rules(
                str(config_root),
                config_root / c.Infra.CODEMOD_CONFIG_FILENAME,
            ).unwrap()
        )
        stale: list[str] = []
        for test_dir in directories.test_dirs:
            snapshot_dir = test_dir / c.Infra.CODEMOD_SNAPSHOT_DIRNAME
            if not snapshot_dir.is_dir():
                continue
            invalid_cases = cls._invalid_cases(test_dir)
            for snapshot in sorted(
                snapshot_dir.glob(f"*{c.Infra.CODEMOD_SNAPSHOT_SUFFIX}"),
            ):
                rule_id = snapshot.name.removesuffix(c.Infra.CODEMOD_SNAPSHOT_SUFFIX)
                if rule_id not in active_rule_ids:
                    stale.append(f"{snapshot}: rule {rule_id} is not declared")
                    continue
                if rule_ids is not None and rule_id not in rule_ids:
                    continue
                declared = invalid_cases.get(rule_id, frozenset())
                stale.extend(
                    f"{snapshot}: no invalid test case produces {case!r}"
                    for case in cls._snapshot_cases(snapshot)
                    if case not in declared
                )
        return tuple(stale)

    @staticmethod
    def _invalid_cases(test_dir: Path) -> Mapping[str, frozenset[str]]:
        """Map every rule test in one test directory to its invalid cases.

        Returns:
            The resulting ``Mapping[str, frozenset[str]]``.

        Raises:
            TypeError: If invalid ast-grep rule-test contract.

        """
        cases: MutableMapping[str, frozenset[str]] = {}
        for test_file in sorted(test_dir.glob(f"*{c.Infra.CODEMOD_RULE_SUFFIX}")):
            documents = u.Cli.yaml_load_documents(test_file).unwrap()
            if not documents:
                msg = f"empty ast-grep rule-test document stream: {test_file}"
                raise TypeError(msg)
            for payload in documents:
                rule_id = payload.get(c.Infra.CODEMOD_RULE_TEST_ID_KEY)
                invalid = payload.get(c.Infra.CODEMOD_RULE_TEST_INVALID_KEY, ())
                if (
                    not isinstance(rule_id, str)
                    or not isinstance(invalid, Sequence)
                    or isinstance(invalid, str)
                    or not all(isinstance(case, str) for case in invalid)
                ):
                    msg = f"invalid ast-grep rule-test contract: {test_file}"
                    raise TypeError(msg)
                cases[rule_id] = cases.get(rule_id, frozenset()) | frozenset(
                    str(case) for case in invalid
                )
        return cases

    @staticmethod
    def _snapshot_cases(snapshot: Path) -> Sequence[str]:
        """Return the test cases one committed snapshot file projects.

        Returns:
            The test cases one committed snapshot file projects.

        Raises:
            TypeError: If invalid ast-grep snapshot contract.

        """
        payload = u.Cli.yaml_safe_load(snapshot).unwrap()
        projections = payload.get(c.Infra.CODEMOD_SNAPSHOTS_KEY, {})
        if not isinstance(projections, Mapping):
            msg = f"invalid ast-grep snapshot contract: {snapshot}"
            raise TypeError(msg)
        return tuple(projections)


__all__: Sequence[str] = ("FlextInfraCodemodSnapshotReconciler",)
