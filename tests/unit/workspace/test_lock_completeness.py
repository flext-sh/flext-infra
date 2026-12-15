"""The committed uv.lock carries every distribution it references.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from json import dumps
from pathlib import Path

import flext_infra
from flext_infra.workspace import (
    FlextInfraWorkspaceDetector,
    FlextInfraWorkspaceLockCompleteness,
)
from tests import c, m, tm, u


class TestsFlextInfraWorkspaceLockCompleteness:
    """An interrupted resolution must never pass as a complete lock."""

    @staticmethod
    def _selected_lock(root: Path) -> Path:
        """Consume the same physical owner and resolver view as public validation.

        Returns:
            The resolved lock path.

        """
        return tm.ok(FlextInfraWorkspaceDetector.resolution_context(root)).lock_path

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_native_leaf_omissions_have_fresh_empty_groups() -> None:
        """UV omits empty edge collections without omitting package identity."""
        payload = (
            '{"name":"audit-leaf","version":"1.0",'
            '"source":{"registry":"https://example.com/simple"}}'
        )
        first = m.Infra.LockedPackage.model_validate_json(payload)
        second = m.Infra.LockedPackage.model_validate_json(payload)
        tm.that(first.dependencies, eq=())
        tm.that(first.resolution_markers, eq=())
        tm.that(len(first.optional_dependencies), eq=0)
        tm.that(len(first.dev_dependencies), eq=0)
        tm.fail(first.optional_dependencies is second.optional_dependencies)
        tm.fail(first.dev_dependencies is second.dev_dependencies)
        tm.that(
            m.Infra.LockedPackage.model_validate_json(
                first.model_dump_json(by_alias=True),
            ),
            eq=first,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "missing", ["name", "version", "source"]
    )
    def test_required_locked_identity_never_defaults(missing: str) -> None:
        """Collection defaults cannot turn an incomplete identity into a package."""
        package = m.Infra.LockedPackage.model_validate_json(
            '{"name":"audit-leaf","version":"1.0",'
            '"source":{"registry":"https://example.com/simple"}}'
        )
        payload = package.model_dump_json(by_alias=True, exclude={missing})
        with flext_infra.FlextInfraTestRunner.nodes.raises(ValueError, match=missing):
            m.Infra.LockedPackage.model_validate_json(payload)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_native_edge_identity_and_groups_survive_round_trip() -> None:
        """Typed defaults preserve provided sources, extras, groups and markers."""
        payload = """{
            "name": "audit-root", "version": "1.0",
            "source": {"virtual": "."},
            "dependencies": [{
                "name": "audit-edge", "version": "2.0",
                "source": {"registry": "https://example.com/simple"},
                "marker": "python_version >= '3.13'", "extra": ["feature"]
            }],
            "optional-dependencies": {"feature": [{"name": "audit-optional"}]},
            "dev-dependencies": {"audit": [{"name": "audit-dev"}]},
            "resolution-markers": ["sys_platform == 'linux'"]
        }"""
        package = m.Infra.LockedPackage.model_validate_json(payload)
        tm.that(package.dependencies[0].version, eq="2.0")
        tm.ok(package.dependencies[0].source is not None)
        tm.that(package.dependencies[0].extra, eq=("feature",))
        tm.that(package.dependencies[0].marker, eq="python_version >= '3.13'")
        tm.that(package.optional_dependencies["feature"][0].name, eq="audit-optional")
        tm.that(package.dev_dependencies["audit"][0].name, eq="audit-dev")
        tm.that(package.resolution_markers, eq=("sys_platform == 'linux'",))
        tm.that(
            m.Infra.LockedPackage.model_validate_json(
                package.model_dump_json(by_alias=True),
            ),
            eq=package,
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "provisioned_infra_checkout", ["lock-completeness-native"], indirect=True
    )
    def test_a_native_lock_passes_without_mutation(
        self,
        provisioned_infra_checkout: tuple[str, Path],
    ) -> None:
        """The provisioned checkout keeps its existing native lock bytes."""
        _, locked_project = provisioned_infra_checkout
        lock = self._selected_lock(locked_project)
        before = lock.read_bytes()
        tm.ok(FlextInfraWorkspaceLockCompleteness.verify_lock(locked_project))
        tm.that(lock.read_bytes(), eq=before)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "provisioned_infra_checkout", ["lock-completeness-malformed"], indirect=True
    )
    def test_malformed_manifest_groups_fail_without_lock_mutation(
        self,
        provisioned_infra_checkout: tuple[str, Path],
    ) -> None:
        """Native manifest validation precedes permissive requirement extraction."""
        _, locked_project = provisioned_infra_checkout
        lock = self._selected_lock(locked_project)
        before = lock.read_bytes()
        path = locked_project / c.PYPROJECT_FILENAME
        document = tm.ok(u.Cli.toml_read_document(path))
        u.Cli.toml_sync_value(
            document,
            c.Infra.DEPENDENCY_GROUPS,
            {"invalid-audit-group": [42]},
        )
        tm.ok(u.Cli.files_write_text(path, u.Cli.toml_dumps(document)))
        tm.fail(FlextInfraWorkspaceLockCompleteness.verify_lock(locked_project))
        tm.that(lock.read_bytes(), eq=before)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "provisioned_infra_checkout", ["lock-completeness-partial"], indirect=True
    )
    def test_a_partial_lock_fails_loud_without_repairing_it(
        self, provisioned_infra_checkout: tuple[str, Path]
    ) -> None:
        """Removing a real active package never passes as an empty closure."""
        _, locked_project = provisioned_infra_checkout
        lock = self._selected_lock(locked_project)
        document = tm.ok(u.Cli.toml_read_document(lock))
        packages = document.item("package")
        if not u.Cli.toml_is_aot(packages):
            tm.reject("The provisioned uv.lock must contain native package tables")
        name = next(
            name
            for requirement in u.Tests.toml_strings_at(
                (locked_project / c.PYPROJECT_FILENAME).read_text(encoding="utf-8"),
                "project",
                "dependencies",
            )
            if (name := u.Infra.dep_name(requirement, active_only=True)) is not None
        )
        matching = [i for i, package in enumerate(packages) if package["name"] == name]
        tm.that(matching, truth=True)
        for index in reversed(matching):
            del packages[index]
        tm.ok(u.Cli.files_write_text(lock, u.Cli.toml_dumps(document)))
        before = lock.read_bytes()
        tm.fail(
            FlextInfraWorkspaceLockCompleteness.verify_lock(locked_project), has=name
        )
        tm.that(lock.read_bytes(), eq=before)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "provisioned_infra_checkout", ["lock-completeness-stale"], indirect=True
    )
    def test_a_requirement_drift_names_upg_without_relocking(
        self, provisioned_infra_checkout: tuple[str, Path]
    ) -> None:
        """A requirement changed outside upg fails loud and names its only cure."""
        _, locked_project = provisioned_infra_checkout
        lock = self._selected_lock(locked_project)
        before = lock.read_bytes()
        manifest = locked_project / c.PYPROJECT_FILENAME
        document = tm.ok(u.Cli.toml_read_document(manifest))
        project = tm.not_none(u.Cli.toml_table_child(document, c.Infra.PROJECT))
        requirements = u.Tests.toml_strings_at(
            manifest.read_text(encoding="utf-8"), "project", "dependencies"
        )
        tm.that(requirements, truth=True)
        u.Cli.toml_sync_string_list(project, c.Infra.DEPENDENCIES, requirements[1:])
        tm.ok(u.Cli.files_write_text(manifest, u.Cli.toml_dumps(document)))
        tm.fail(
            FlextInfraWorkspaceLockCompleteness.verify_lock(locked_project),
            has="run `make upg`",
        )
        tm.that(lock.read_bytes(), eq=before)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_the_infra_checkout_lock_is_complete() -> None:
        """The repository's own committed lock always passes its own gate."""
        root = Path(__file__).parents[3]
        tm.ok(FlextInfraWorkspaceLockCompleteness.verify_lock(root))

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_toml_array_transport_validates_through_the_json_boundary(
        tmp_path: Path,
    ) -> None:
        """Committed TOML arrays stay lists until the JSON boundary coerces them."""
        lock = tmp_path / c.Infra.UV_LOCK_FILENAME
        lock.write_text(
            "[manifest]\n"
            'members = ["flext-infra"]\n'
            "[[package]]\n"
            'name = "audit-leaf"\n'
            'version = "1.0"\n'
            'source = {registry = "https://example.com/simple"}\n'
            'dependencies = [{name = "flext-core", extra = ["full"]}]\n'
            'resolution-markers = ["py3-none-any"]\n'
            "[package.dev-dependencies]\n"
            'codegen = [{name = "flext-cli"}]\n',
            encoding="utf-8",
        )
        payload = tm.ok(u.Cli.toml_read_json(lock))
        tm.ok(isinstance(payload["package"], list))

        locked = m.Infra.LockedEnvironment.model_validate_json(dumps(payload))

        tm.that(locked.members, eq=("flext-infra",))
        tm.that(len(locked.package), eq=1)
        leaf = locked.package[0]
        tm.that(
            leaf.dependencies,
            eq=(m.Infra.LockedDependency(name="flext-core", extra=("full",)),),
        )
        tm.that(leaf.resolution_markers, eq=("py3-none-any",))
        tm.that(len(leaf.dev_dependencies), eq=1)
        tm.that(
            next(iter(leaf.dev_dependencies.values())),
            eq=(m.Infra.LockedDependency(name="flext-cli"),),
        )
