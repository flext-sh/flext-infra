"""pytest and pytest-markdown-docs types, declared once for the whole fleet.

flext-infra ships the runner's pytest plugin, so pytest and its Markdown SDK
are libraries of its facade families. ``t.Infra.TestRunner`` names them for that
plugin only; the test tier reads the types flext-tests owns under ``t.Tests``.
Every member is an annotation-only PEP 695 alias, so opening ``t`` never loads
pytest; ``FlextInfraTestRunner`` serves the runtime objects.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from flext_infra import FlextInfraTestRunner


class FlextInfraTypesPytest:
    """pytest types published under ``t.Infra.TestRunner``."""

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


__all__: list[str] = ["FlextInfraTypesPytest"]
