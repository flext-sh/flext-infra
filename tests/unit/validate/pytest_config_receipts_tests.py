"""Observable config-receipt contract of the per-test Testmon recorder.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from importlib import import_module
from importlib.metadata import entry_points
from operator import attrgetter
from pathlib import Path

from tests import FlextInfraTestRunner, c, config, t, tm, u


class TestsFlextInfraPytestConfigReceipts:
    """A FLEXT checkout's config root always yields its leaf receipts."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("publication", "publish_class"),
        [("instance", False), ("class", True), ("lazy", False)],
        ids=["instance", "class", "lazy"],
    )
    def test_class_and_instance_exports_bind_leaf_receipts(
        pytester: t.Tests.Pytester,
        *,
        publication: str,
        publish_class: bool,
    ) -> None:
        """Bind real package config exports without launching another interpreter."""
        package_name = "receipt_sample"
        source = pytester.path / c.Infra.DEFAULT_SRC_DIR
        package = source / package_name
        packaged_config = package / c.CONFIG_DIR_NAME
        packaged_config.mkdir(parents=True)
        pytester.makepyprojecttoml(
            '[project]\nname = "receipt-sample"\nversion = "0.1.0"\n'
            f'dependencies = ["{c.Infra.PKG_CORE}"]\n'
        )
        (packaged_config / "sample.yaml").write_text(
            "alpha: 7\nbeta: 11\n", encoding=c.DEFAULT_ENCODING
        )
        config_owner = "owner_config.py" if publication == "lazy" else c.Infra.INIT_PY
        (package / config_owner).write_text(
            "from flext_core import FlextConfig\n\n"
            "class Root(FlextConfig):\n    alpha: int\n    beta: int\n\n"
            f"config = {'Root' if publish_class else 'Root.fetch_global()'}\n",
            encoding=c.DEFAULT_ENCODING,
        )
        if publication == "lazy":
            (package / c.Infra.INIT_PY).write_text(
                "from flext_core.lazy import install_lazy_exports\n\n"
                "_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = "
                "{'config': '.owner_config'}\n"
                "__all__ = ('config',)\n\n"
                "install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)\n",
                encoding=c.DEFAULT_ENCODING,
            )
        pytester.syspathinsert(source)
        cache = config.Infra.codegen.make.testmon_cache
        receipts = pytester.path / cache.config_receipts_directory
        (plugin,) = entry_points(
            group=c.Infra.PYTEST_PLUGIN_ENTRY_POINT_GROUP,
            name=c.Infra.PYTEST_COLLECTION_PLUGIN,
        )
        recorder = plugin.load().ConfigDependencyRecorder(
            rootdir=pytester.path,
            receipts=receipts,
            insensitive=frozenset(cache.config_insensitive_executables),
            controller=True,
            executes=True,
        )
        try:
            recorder.bind()
            suffix = c.Infra.PYTEST_CONFIG_RECEIPT_SUFFIX
            tm.that(
                {path.name for path in receipts.glob(f"*{suffix}")},
                eq={f"alpha{suffix}", f"beta{suffix}"},
            )
            tm.that(
                (receipts / f"alpha{suffix}").read_text(encoding=c.DEFAULT_ENCODING),
                ne=(receipts / f"beta{suffix}").read_text(encoding=c.DEFAULT_ENCODING),
            )
            tm.that(
                isinstance(import_module(package_name).config, type),
                eq=publish_class,
            )
        finally:
            recorder.unbind()

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("read", "receipts"),
        [
            ("Sample.paint.shade", {"Sample.paint.shade"}),
            ("Sample.paint.coats", {"Sample.paint"}),
            ("Sample.paint.model_dump", {"Sample.paint"}),
            ("Sample.wood.grain", {"Sample.wood"}),
            ("Sample.documents", {"Sample"}),
        ],
        ids=["section", "default", "domain", "rewritten", "view"],
    )
    def test_an_on_demand_config_view_names_only_what_a_test_reads(
        pytester: t.Tests.Pytester, *, read: str, receipts: set[str]
    ) -> None:
        """A read names its section, or all that its value may come from."""
        source = pytester.path / c.Infra.DEFAULT_SRC_DIR
        package = source / "view_sample"
        (package / c.CONFIG_DIR_NAME).mkdir(parents=True)
        pytester.makepyprojecttoml(
            '[project]\nname = "view-sample"\nversion = "0.1.0"\n'
            f'dependencies = ["{c.Infra.PKG_CORE}"]\n'
        )
        (package / c.CONFIG_DIR_NAME / "sample.yaml").write_text(
            "Sample:\n"
            "  paint:\n    shade: red\n    gloss: 2\n"
            "  wood:\n    prefix: old\n    grain: oak\n"
            "  stone:\n    refused: true\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (package / c.Infra.INIT_PY).write_text(
            "from collections.abc import Mapping\n"
            "from typing import Annotated\n\n"
            "from flext_core import FlextConfig, m\n"
            "from pydantic import ConfigDict\n\n\n"
            "class Paint(m.BaseModel):\n"
            "    shade: str\n    gloss: int\n    coats: int = 1\n\n\n"
            "class Wood(m.BaseModel):\n"
            "    prefix: str\n    grain: str\n\n"
            "    @m.model_validator(mode='before')\n"
            "    @classmethod\n"
            "    def _prefixed(cls, data):\n"
            "        return {**data, 'grain': data['prefix'] + data['grain']}\n\n\n"
            "class Stone(m.BaseModel):\n    accepted: bool\n\n\n"
            "PARTS = {'paint': Paint, 'wood': Wood, 'stone': Stone}\n\n\n"
            "class View(Mapping):\n"
            "    def __init__(self, documents):\n"
            "        self.documents = dict(documents)\n\n"
            "    def __getattr__(self, name):\n"
            "        if name not in PARTS:\n"
            "            raise AttributeError(name)\n"
            "        value = PARTS[name].model_validate(self.documents[name])\n"
            "        object.__setattr__(self, name, value)\n"
            "        return value\n\n"
            "    def __getitem__(self, key):\n        return self.documents[key]\n\n"
            "    def __iter__(self):\n        return iter(self.documents)\n\n"
            "    def __len__(self):\n        return len(self.documents)\n\n\n"
            "class Root(FlextConfig):\n"
            "    model_config = ConfigDict(arbitrary_types_allowed=True)\n"
            "    Sample: Annotated[View, m.BeforeValidator(View)]\n\n\n"
            "config = Root.fetch_global()\n",
            encoding=c.DEFAULT_ENCODING,
        )
        pytester.syspathinsert(source)
        cache = config.Infra.codegen.make.testmon_cache
        (plugin,) = entry_points(
            group=c.Infra.PYTEST_PLUGIN_ENTRY_POINT_GROUP,
            name=c.Infra.PYTEST_COLLECTION_PLUGIN,
        )
        recorder = plugin.load().ConfigDependencyRecorder(
            rootdir=pytester.path,
            receipts=pytester.path / cache.config_receipts_directory,
            insensitive=frozenset(cache.config_insensitive_executables),
            controller=True,
            executes=True,
        )
        try:
            recorder.bind()
            singleton = import_module("view_sample").config
            loaded = set(vars(singleton.Sample))
            for case in ("first", "second"):
                recorder.pytest_runtest_logstart(case)
                attrgetter(read)(singleton)
                recorder.pytest_runtest_logfinish()
            named = {
                case: {
                    Path(name).name.removesuffix(c.Infra.PYTEST_CONFIG_RECEIPT_SUFFIX)
                    for name in recorder.by_test[case]
                }
                for case in ("first", "second")
            }
        finally:
            recorder.unbind()

        tm.that(loaded, eq={"documents"})
        tm.that(named, eq={"first": receipts, "second": receipts})

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_lazily_published_config_root_writes_leaf_receipts(
        tmp_path: Path,
    ) -> None:
        """Binding the controller recorder writes one receipt per typed leaf.

        A FLEXT package publishes ``config`` as a lazy stand-in whose
        ``fetch_global()`` returns a settings model. Without receipts every
        test depends on every config file, so Testmon reselects the whole
        suite on each run and a fresh checkout never finishes inside its
        run budget.
        """
        root = u.Tests.infra_source_checkout(tmp_path)
        cache = config.Infra.codegen.make.testmon_cache
        receipts = root / cache.config_receipts_directory
        (plugin,) = entry_points(
            group=c.Infra.PYTEST_PLUGIN_ENTRY_POINT_GROUP,
            name=c.Infra.PYTEST_COLLECTION_PLUGIN,
        )
        recorder = plugin.load().ConfigDependencyRecorder(
            rootdir=root,
            receipts=receipts,
            insensitive=frozenset(cache.config_insensitive_executables),
            controller=True,
            executes=True,
        )

        recorder.bind()
        try:
            written = sorted(
                receipts.glob(f"*{c.Infra.PYTEST_CONFIG_RECEIPT_SUFFIX}"),
            )
        finally:
            recorder.unbind()

        tm.that(bool(written), truth=True)
        tm.that(bool(recorder.retained), truth=True)

    @staticmethod
    def test_binding_refuses_data_testmon_did_not_leave(
        pytester: t.Tests.Pytester,
    ) -> None:
        """A foreign object under Testmon's config name fails and says its type."""
        (plugin,) = entry_points(
            group=c.Infra.PYTEST_PLUGIN_ENTRY_POINT_GROUP,
            name=c.Infra.PYTEST_COLLECTION_PLUGIN,
        )
        receipts = pytester.path / "receipts"
        native = pytester.parseconfig(
            f"{c.Infra.PYTEST_CONFIG_RECEIPTS_OPTION}={receipts}"
        )
        vars(native)["testmon_data"] = "foreign"

        with FlextInfraTestRunner.nodes.raises(
            TypeError, match="must be Testmon's data, not str"
        ):
            plugin.load().config_dependencies_bind(native)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_recording_starts_after_project_conftest_configuration(
        cached_runner_project: Path,
    ) -> None:
        """A conftest that configures before the package import keeps that order.

        Recording binds at session start, after every ``pytest_configure``, so a
        consumer conftest may refuse a package imported before its own setup.
        """
        cache = config.Infra.codegen.make.testmon_cache
        tests_root = cached_runner_project / cache.target_directory
        (tests_root / "conftest.py").write_text(
            "import sys\n"
            "def pytest_configure(config):\n"
            "    assert 'runner_sample' not in sys.modules\n",
            encoding=c.DEFAULT_ENCODING,
        )
        runner = u.Tests.PytestRunner.runner_for(cached_runner_project)

        tm.that(
            tm.ok(runner.execute()),
            eq=FlextInfraTestRunner.nodes.ExitCode.OK,
        )
