"""Scanned fixture environments share one closure and stay case-isolated.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from tests import c, m, p, tm, u


class TestsFlextInfraFixtureEnvironmentIsolation:
    """Real provisioned fixture interpreters, observed through their own Python."""

    @staticmethod
    def _probe(root: Path, source: str) -> p.Result[str]:
        python = u.Infra.runtime_python(root)
        return u.Cli.run(
            (str(python), "-I", "-c", source),
            m.Cli.RunRequest(cwd=root),
        ).map(lambda output: output.stdout.strip())

    @staticmethod
    def _footprint(directory: Path) -> int:
        return sum(
            path.lstat().st_size
            for path in directory.rglob("*")
            if path.is_file() and not path.is_symlink()
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_case_changes_never_reach_another_fixture_environment(
        tmp_path: Path,
        session_runtime: p.Tests.SessionRuntime,
    ) -> None:
        """Installs and recreation stay local while the closure is installed once."""
        roots = tuple(
            u.Tests.create_lazy_init_workspace(tmp_path / case)[0]
            for case in ("first", "second")
        )
        for root in roots:
            tm.ok(
                u.Tests.provision_scan_workspace(root, session_runtime=session_runtime)
            )
        first, second = roots
        probe = TestsFlextInfraFixtureEnvironmentIsolation._probe
        footprint = TestsFlextInfraFixtureEnvironmentIsolation._footprint
        environments = tuple(u.Infra.runtime_environment_dir(root) for root in roots)
        tm.that(environments[0], ne=environments[1])
        locate = "import flext_infra; print(flext_infra.__file__)"
        owners = tuple(tm.ok(probe(root, locate)) for root in roots)
        tm.that(owners[0], eq=owners[1])
        closure = Path(owners[0]).parents[1]
        tm.that(environments[0] in Path(owners[0]).parents, eq=False)
        tm.that(footprint(environments[0]) * 10, lt=footprint(closure))
        own_site = next(environments[0].glob("lib/python*/site-packages"))
        (own_site / "case_local_marker.py").write_text(
            "MARK = 'first'\n", encoding=c.DEFAULT_ENCODING
        )
        marker = "import case_local_marker; print(case_local_marker.MARK)"
        tm.that(tm.ok(probe(first, marker)), eq="first")
        tm.fail(probe(second, marker), has="case_local_marker")
        tm.ok(u.Tests.create_python_environment(first))
        tm.that(tm.ok(probe(second, locate)), eq=owners[1])
        tm.that(Path(owners[0]).is_file(), eq=True)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_only_the_bound_closure_provides_a_checkout_executable(
        tmp_path: Path,
        session_runtime: p.Tests.SessionRuntime,
    ) -> None:
        """A tool linked from any other closure is a conflict, never accepted."""
        root = u.Tests.create_lazy_init_workspace(tmp_path / "case")[0]
        tm.ok(u.Tests.provision_scan_workspace(root, session_runtime=session_runtime))
        u.Tests.provision_checkout(root)
        tool = u.Infra.runtime_python(root).with_name(c.Infra.PYTEST)
        bound = tool.readlink()
        foreign = tmp_path / bound.parents[2].name / "other"
        (foreign / "lib" / "python3" / "site-packages").mkdir(parents=True)
        (foreign / tool.parent.name).mkdir()
        (foreign / tool.parent.name / tool.name).write_bytes(bound.read_bytes())
        for target in (foreign / tool.parent.name / tool.name, Path("/bin/sh")):
            tool.unlink()
            tool.symlink_to(target)
            with flext_infra.FlextInfraTestRunner.nodes.raises(
                FileExistsError, match="conflicts with provisioned executable"
            ):
                u.Tests.provision_checkout(root)
        tool.unlink()
        tool.symlink_to(bound)
        u.Tests.provision_checkout(root)
