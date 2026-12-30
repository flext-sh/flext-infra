"""Fileno-backed Git stdin boundary.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
import tempfile
from collections.abc import Callable, Generator
from contextlib import contextmanager
from typing import TYPE_CHECKING, BinaryIO

from gitdb.util import LockedFD

from flext_infra import c
from flext_infra._utilities import FlextInfraUtilitiesBase

if TYPE_CHECKING:
    from pathlib import Path

    from git import Repo


class FlextInfraUtilitiesGitWorktreeIO:
    """Own pipes and streams for native Git operations."""

    @staticmethod
    @contextmanager
    def hold_index(index: Path) -> Generator[None]:
        """Hold Git's index lock without electing the writer of its contents.

        Yields:
            Control while the repository index lock is owned by the caller.

        """
        lock = LockedFD(index)
        lock.open(write=True)
        try:
            yield
        finally:
            lock.rollback()

    @staticmethod
    @contextmanager
    def git_stdin(data: bytes | None) -> Generator[BinaryIO | None]:
        """Yield a seekable stream accepted by GitPython's ``istream`` boundary.

        Yields:
            Each ``BinaryIO | None``.

        """
        if data is None:
            yield None
            return
        with tempfile.TemporaryFile() as stream:
            stream.write(data)
            stream.seek(0)
            yield stream

    @staticmethod
    def commit_ref_transaction[T](
        repo: Repo,
        commands: str,
        verify: Callable[[], T],
        *,
        no_deref: bool,
    ) -> T:
        """Validate live source state while Git holds the prepared ref locks.

        Returns:
            The callback result while all requested native ref locks were held.

        Raises:
            ValueError: If native Git does not acknowledge preparation.

        """
        child_fd, writer_fd = os.pipe()
        with (
            os.fdopen(writer_fd, "wb") as stream,
            FlextInfraUtilitiesBase.bounded_pool(1) as reader,
        ):
            with os.fdopen(child_fd, "rb") as source:
                transaction = repo.git.update_ref(
                    "--stdin", "-z", istream=source, as_process=True, no_deref=no_deref
                )
            with transaction.proc as process:
                # A reference hook can fill stderr before acknowledging prepare.
                diagnostics = reader.submit(process.stderr.read)
                verified: tuple[T, ...] = ()
                with stream:
                    stream.write(
                        f"start\0{commands}prepare\0".encode(c.DEFAULT_ENCODING)
                    )
                    stream.flush()
                    replies = (process.stdout.readline(), process.stdout.readline())
                    if replies == (b"start: ok\n", b"prepare: ok\n"):
                        verified = (verify(),)
                        stream.write(b"commit\0")
                transaction.wait(stderr=diagnostics.result())
                if not verified:
                    msg = "Git did not prepare the reference transaction"
                    raise ValueError(msg)
                return verified[0]


__all__: list[str] = ["FlextInfraUtilitiesGitWorktreeIO"]
