"""Pytest entry-point plugin enforcing the runner's collection manifest.

The hook class only orchestrates: every hook delegates to its owner utility
(``FlextInfraUtilitiesPytestCollection`` for the manifest, Markdown and worker
accounting; ``FlextInfraUtilitiesPytestConfigDependencies`` for config
dependencies), imported from the family package instead of the composed ``u``
facade, so loading the plugin does not compose every flext-infra utility.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

from flext_infra._utilities import (
    FlextInfraUtilitiesPytest,
    FlextInfraUtilitiesPytestCollection,
    FlextInfraUtilitiesPytestConfigDependencies,
)

if TYPE_CHECKING:
    from collections.abc import Generator
    from pathlib import Path

    from flext_infra import t


class FlextInfraPytestCollection:
    """Pytest entry-point plugin for the runner's explicit selection contract."""

    @staticmethod
    def pytest_collectstart(collector: t.Infra.Pytest.Collector) -> None:
        """Measure Markdown eligibility before the collector can omit an item."""
        FlextInfraUtilitiesPytestCollection.markdown_collect_start(collector)

    @staticmethod
    def pytest_itemcollected(item: t.Infra.Pytest.Item) -> None:
        """Retain actual Markdown node identities before selector hooks run."""
        FlextInfraUtilitiesPytestCollection.markdown_item_collected(item)

    @staticmethod
    def pytest_deselected(items: list[t.Infra.Pytest.Item]) -> None:
        """Account for selector effects through their public notification."""
        FlextInfraUtilitiesPytestCollection.markdown_deselected(items)

    @staticmethod
    @FlextInfraUtilitiesPytest.Pytest.hookimpl(
        wrapper=True, specname="pytest_runtest_call"
    )
    def pytest_markdown_module(item: t.Infra.Pytest.Item) -> Generator[None]:
        """Scope the Markdown SDK's execution module around one test call."""
        yield from FlextInfraUtilitiesPytestCollection.markdown_module_scope(item)

    @staticmethod
    @FlextInfraUtilitiesPytest.Pytest.hookimpl(wrapper=True)
    def pytest_runtest_call(item: t.Infra.Pytest.Item) -> Generator[None]:
        """Observe the real Markdown runner without replacing its execution."""
        yield from FlextInfraUtilitiesPytestCollection.markdown_runtest_call(item)

    @staticmethod
    def pytest_addoption(parser: t.Infra.Pytest.Parser) -> None:
        """Require explicit activation by the canonical runner."""
        FlextInfraUtilitiesPytestCollection.collection_add_options(parser)

    @staticmethod
    @FlextInfraUtilitiesPytest.Pytest.hookimpl(tryfirst=True)
    def pytest_configure(config: t.Infra.Pytest.Config) -> None:
        """Record warnings once; Testmon keeps its native in-checkout default."""
        FlextInfraUtilitiesPytestCollection.collection_configure(config)

    @staticmethod
    def pytest_sessionstart(session: t.Infra.Pytest.Session) -> None:
        """Bind config-dependency recording once every conftest has configured."""
        FlextInfraUtilitiesPytestConfigDependencies.config_dependencies_bind(
            session.config
        )

    @classmethod
    @FlextInfraUtilitiesPytest.Pytest.hookimpl(tryfirst=True)
    def pytest_ignore_collect(
        cls,
        collection_path: Path,
        config: t.Infra.Pytest.Config,
    ) -> bool | None:
        """Keep Testmon's stable files collected in the selection collection.

        Returns:
            The veto result of the other plugins, or no opinion.

        """
        return FlextInfraUtilitiesPytestCollection.collection_keep_stable_files(
            collection_path, config, cls
        )

    @staticmethod
    @FlextInfraUtilitiesPytest.Pytest.hookimpl(trylast=True)
    def pytest_collection_modifyitems(
        config: t.Infra.Pytest.Config,
        items: list[t.Infra.Pytest.Item],
    ) -> None:
        """Record the complete inventory ahead of Testmon's deselection."""
        FlextInfraUtilitiesPytestCollection.collection_record_inventory(config, items)

    @staticmethod
    @FlextInfraUtilitiesPytest.Pytest.hookimpl(optionalhook=True)
    def pytest_configure_node(node: t.Infra.Pytest.WorkerController) -> None:
        """Admit each actual native worker into this invocation's inventory."""
        FlextInfraUtilitiesPytestCollection.collection_configure_node(node)

    @staticmethod
    @FlextInfraUtilitiesPytest.Pytest.hookimpl(optionalhook=True)
    def pytest_xdist_node_collection_finished(
        node: t.Infra.Pytest.WorkerController,
        ids: Sequence[str],
    ) -> None:
        """Retain the controller's native node order before test dispatch."""
        FlextInfraUtilitiesPytestCollection.collection_node_finished(node, ids)

    @staticmethod
    @FlextInfraUtilitiesPytest.Pytest.hookimpl(optionalhook=True)
    def pytest_testnodedown(
        node: t.Infra.Pytest.WorkerController,
        error: t.Infra.Pytest.WorkerDownError,
    ) -> None:
        """Publish one manifest after every admitted worker supplies its facts."""
        FlextInfraUtilitiesPytestCollection.collection_node_down(node, error)

    @staticmethod
    @FlextInfraUtilitiesPytest.Pytest.hookimpl(wrapper=True, tryfirst=True)
    def pytest_collection_finish(session: t.Infra.Pytest.Session) -> Generator[None]:
        """Validate the selection before xdist publishes worker IDs."""
        yield from FlextInfraUtilitiesPytestCollection.collection_finish(session)


__all__: list[str] = ["FlextInfraPytestCollection"]
