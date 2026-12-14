"""PEP 695 aliases for the test runner. Only a value read loads its SDK."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from pytest_markdown_docs.definitions import FenceTestDefinition
from pytest_markdown_docs.plugin import (
    FenceSyntax,
    MarkdownInlinePythonItem,
    MarkdownTextFile,
)

import flext_infra

if TYPE_CHECKING:
    import xdist.workermanage


class FlextInfraTypesPytest:
    """Test runner annotations."""

    class TestRunner:
        """Native types used by the runner and test tier."""

        type CaptureFixture[AnyStrT: (str, bytes)] = (
            flext_infra.FlextInfraTestRunner.nodes.CaptureFixture[AnyStrT]
        )
        type Collector = flext_infra.FlextInfraTestRunner.nodes.Collector
        type Config = flext_infra.FlextInfraTestRunner.nodes.Config
        type ExceptionInfo[E: BaseException] = (
            flext_infra.FlextInfraTestRunner.nodes.ExceptionInfo[E]
        )
        type FenceDefinition = (
            flext_infra.FlextInfraTestRunner.definitions.FenceTestDefinition
        )
        type FixtureRequest = flext_infra.FlextInfraTestRunner.nodes.FixtureRequest
        type Item = flext_infra.FlextInfraTestRunner.nodes.Item
        type LogCaptureFixture = (
            flext_infra.FlextInfraTestRunner.nodes.LogCaptureFixture
        )
        type MarkDecorator = flext_infra.FlextInfraTestRunner.nodes.MarkDecorator
        type MarkdownItem = (
            flext_infra.FlextInfraTestRunner.markdown.MarkdownInlinePythonItem
        )
        type Metafunc = flext_infra.FlextInfraTestRunner.nodes.Metafunc
        type MonkeyPatch = flext_infra.FlextInfraTestRunner.nodes.MonkeyPatch
        type Parser = flext_infra.FlextInfraTestRunner.nodes.Parser
        type PytestPluginManager = (
            flext_infra.FlextInfraTestRunner.nodes.PytestPluginManager
        )
        type Pytester = flext_infra.FlextInfraTestRunner.nodes.Pytester
        type RunResult = flext_infra.FlextInfraTestRunner.nodes.RunResult
        type Session = flext_infra.FlextInfraTestRunner.nodes.Session
        type StashKey[V] = flext_infra.FlextInfraTestRunner.nodes.StashKey[V]
        type TempPathFactory = flext_infra.FlextInfraTestRunner.nodes.TempPathFactory
        type TestReport = flext_infra.FlextInfraTestRunner.nodes.TestReport
        type WorkerController = (
            flext_infra.FlextInfraTestRunner.workers.WorkerController
        )
        # What xdist hands ``pytest_testnodedown``: None (clean finish), a
        # str (lost connection / keyboard interrupt), the execnet remote error
        # (``BaseException``) or the captured ``ExceptionInfo`` of a crash
        # (xdist workermanage.py / dsession.py).
        type WorkerDownError = (
            str
            | BaseException
            | flext_infra.FlextInfraTestRunner.nodes.ExceptionInfo[BaseException]
            | None
        )

    class Pytest:
        """pytest and Markdown SDK types; flext-tests inherits them."""

        type CaptureFixture[AnyStrT: (str, bytes)] = (
            flext_infra.FlextInfraTestRunner.nodes.CaptureFixture[AnyStrT]
        )
        type Collector = flext_infra.FlextInfraTestRunner.nodes.Collector
        type Config = flext_infra.FlextInfraTestRunner.nodes.Config
        type ExceptionInfo[E: BaseException] = (
            flext_infra.FlextInfraTestRunner.nodes.ExceptionInfo[E]
        )
        type FenceDefinition = (
            flext_infra.FlextInfraTestRunner.definitions.FenceTestDefinition
        )
        type FixtureRequest = flext_infra.FlextInfraTestRunner.nodes.FixtureRequest
        type Item = flext_infra.FlextInfraTestRunner.nodes.Item
        type LogCaptureFixture = (
            flext_infra.FlextInfraTestRunner.nodes.LogCaptureFixture
        )
        type MarkDecorator = flext_infra.FlextInfraTestRunner.nodes.MarkDecorator
        type MarkdownItem = (
            flext_infra.FlextInfraTestRunner.markdown.MarkdownInlinePythonItem
        )
        type Metafunc = flext_infra.FlextInfraTestRunner.nodes.Metafunc
        type MonkeyPatch = flext_infra.FlextInfraTestRunner.nodes.MonkeyPatch
        type Parser = flext_infra.FlextInfraTestRunner.nodes.Parser
        type PytestPluginManager = (
            flext_infra.FlextInfraTestRunner.nodes.PytestPluginManager
        )
        type Pytester = flext_infra.FlextInfraTestRunner.nodes.Pytester
        type RunResult = flext_infra.FlextInfraTestRunner.nodes.RunResult
        type Session = flext_infra.FlextInfraTestRunner.nodes.Session
        type StashKey[V] = flext_infra.FlextInfraTestRunner.nodes.StashKey[V]
        type TempPathFactory = flext_infra.FlextInfraTestRunner.nodes.TempPathFactory
        type TestReport = flext_infra.FlextInfraTestRunner.nodes.TestReport
        type WorkerController = (
            flext_infra.FlextInfraTestRunner.workers.WorkerController
        )
        # What xdist hands ``pytest_testnodedown``: None (clean finish), a
        # str (lost connection / keyboard interrupt), the execnet remote error
        # (``BaseException``) or the captured ``ExceptionInfo`` of a crash
        # (xdist workermanage.py / dsession.py).
        type WorkerDownError = (
            str
            | BaseException
            | flext_infra.FlextInfraTestRunner.nodes.ExceptionInfo[BaseException]
            | None
        )


__all__: list[str] = ["FlextInfraTypesPytest"]
