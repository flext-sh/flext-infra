"""pytest and pytest-markdown-docs types, declared once for the whole fleet.

flext-infra ships the runner's pytest plugin, so pytest and its Markdown SDK
are libraries of its facade families. ``t.Infra.Pytest`` is the single owner:
flext-tests inherits it under ``t.Tests`` and adds only test-tier extras.
Annotation-only types are PEP 695 aliases; classes checked or constructed at
runtime stay fields bound to the class itself.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from pytest_markdown_docs.definitions import FenceTestDefinition
from pytest_markdown_docs.plugin import (
    FenceSyntax,
    MarkdownInlinePythonItem,
    MarkdownTextFile,
)

if TYPE_CHECKING:
    import xdist.workermanage

    from flext_infra import FlextInfraTestRunner


class FlextInfraTypesPytest:
    """pytest types published under ``t.Infra.Pytest``."""

    class TestRunner:
        """Native types used by the runner and test tier."""

        type CaptureFixture[AnyStrT: (str, bytes)] = (
            FlextInfraTestRunner.nodes.CaptureFixture[AnyStrT]
        )
        type Collector = FlextInfraTestRunner.nodes.Collector
        type Config = FlextInfraTestRunner.nodes.Config
        type ExceptionInfo[E: BaseException] = FlextInfraTestRunner.nodes.ExceptionInfo[
            E
        ]
        type FenceDefinition = FlextInfraTestRunner.definitions.FenceTestDefinition
        type FixtureRequest = FlextInfraTestRunner.nodes.FixtureRequest
        type Item = FlextInfraTestRunner.nodes.Item
        type LogCaptureFixture = FlextInfraTestRunner.nodes.LogCaptureFixture
        type MarkDecorator = FlextInfraTestRunner.nodes.MarkDecorator
        type MarkdownItem = FlextInfraTestRunner.markdown.MarkdownInlinePythonItem
        type Metafunc = FlextInfraTestRunner.nodes.Metafunc
        type MonkeyPatch = FlextInfraTestRunner.nodes.MonkeyPatch
        type Parser = FlextInfraTestRunner.nodes.Parser
        type PytestPluginManager = FlextInfraTestRunner.nodes.PytestPluginManager
        type Pytester = FlextInfraTestRunner.nodes.Pytester
        type RunResult = FlextInfraTestRunner.nodes.RunResult
        type Session = FlextInfraTestRunner.nodes.Session
        type StashKey[V] = FlextInfraTestRunner.nodes.StashKey[V]
        type TempPathFactory = FlextInfraTestRunner.nodes.TempPathFactory
        type TestReport = FlextInfraTestRunner.nodes.TestReport
        type WorkerController = FlextInfraTestRunner.workers.WorkerController
        # What xdist hands ``pytest_testnodedown``: None (clean finish), a
        # str (lost connection / keyboard interrupt), the execnet remote error
        # (``BaseException``) or the captured ``ExceptionInfo`` of a crash
        # (xdist workermanage.py / dsession.py).
        type WorkerDownError = (
            str
            | BaseException
            | FlextInfraTestRunner.nodes.ExceptionInfo[BaseException]
            | None
        )

    class Pytest:
        """pytest and Markdown SDK types; flext-tests inherits them."""

        type CaptureFixture[AnyStrT: (str, bytes)] = pytest.CaptureFixture[AnyStrT]
        type Collector = pytest.Collector
        type Config = pytest.Config
        type ExceptionInfo[E: BaseException] = pytest.ExceptionInfo[E]
        type FenceDefinition = FenceTestDefinition
        type FixtureRequest = pytest.FixtureRequest
        type Item = pytest.Item
        type LogCaptureFixture = pytest.LogCaptureFixture
        type MarkDecorator = pytest.MarkDecorator
        type MarkdownItem = MarkdownInlinePythonItem
        type Metafunc = pytest.Metafunc
        type MonkeyPatch = pytest.MonkeyPatch
        type Parser = pytest.Parser
        type PytestPluginManager = pytest.PytestPluginManager
        type Pytester = pytest.Pytester
        type RunResult = pytest.RunResult
        type Session = pytest.Session
        type StashKey[V] = pytest.StashKey[V]
        type TempPathFactory = pytest.TempPathFactory
        type TestReport = pytest.TestReport
        type WorkerController = xdist.workermanage.WorkerController
        # What xdist hands ``pytest_testnodedown``: None (clean finish), a
        # str (lost connection / keyboard interrupt), the execnet remote error
        # (``BaseException``) or the captured ``ExceptionInfo`` of a crash
        # (xdist workermanage.py / dsession.py).
        type WorkerDownError = (
            str | BaseException | pytest.ExceptionInfo[BaseException] | None
        )
        FenceSyntax = FenceSyntax
        MarkdownInlinePythonItem = MarkdownInlinePythonItem
        MarkdownTextFile = MarkdownTextFile
        failed = pytest.fail.Exception


__all__: list[str] = ["FlextInfraTypesPytest"]
