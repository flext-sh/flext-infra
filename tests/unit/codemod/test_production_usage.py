"""Production reachability through the public Rope callback route.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from flext_infra import infra
from flext_infra.services import FlextInfraCliModProgress
from tests import c, m, tm, u


class TestsFlextInfraProductionUsage:
    """Prove application, negative cases and a second clean pass."""

    @staticmethod
    @c.Tests.MARK.slow
    def test_usage_converges(tmp_path: Path) -> None:
        """Retire a test-only cycle while preserving production dispatch."""
        (tmp_path / "pyproject.toml").write_text(
            '[project]\nname="sample"\nversion="1.0"\n', encoding="utf-8"
        )
        package = tmp_path / "src" / "sample"
        package.mkdir(parents=True)
        facade = package / "__init__.py"
        facade.write_text(
            'from .service import Service, retired\n__all__ = ["Service", "retired"]\n',
            encoding="utf-8",
        )
        service = package / "service.py"
        service.write_text(
            """from math import ceil, sqrt

__all__ = ["Service", "retired", "FLAG", "Dead", "unused_alias"]
FLAG = True
unused_alias = FLAG

class Dead:
    pass

def retired():
    return sqrt(sibling())

def sibling():
    return retired()

class Ancestor:
    def protocol(self):
        return 10

class Derived(Ancestor):
    def protocol(self):
        return 20
    def local_computation(self):
        return 7
    def unused_computation(self):
        return 42
    def consume(self):
        return self.local_computation()

assert Derived().consume() == 7

class Service:
    def local(self):
        return ceil(1)

    def run(self):
        return self.local()

    def old(self):
        return False

    def dynamic(self):
        return 2

def main():
    return Service().run() + getattr(Service(), "dynamic")()

main()
""",
            encoding="utf-8",
        )
        consumer = tmp_path / "tests" / "test_service.py"
        consumer.parent.mkdir()
        consumer.write_text(
            """from sample import Service, retired

def test_retired():
    assert retired()

class TestSubject:
    @staticmethod
    def test_old():
        "Check one assigned result."
        service = Service()
        result = service.old()
        assert result is False

def test_live():
    assert Service().run() == 1
""",
            encoding="utf-8",
        )
        u.Tests.initialize_git_repo(tmp_path)
        for check in (False, True):
            request = m.Infra.ModCommand(
                repository_root=tmp_path,
                rule_id="callback:production-usage",
                check=check,
            )
            tm.ok(infra.mod(request, FlextInfraCliModProgress()))
            tm.that(facade.read_text(encoding="utf-8"), lacks="retired")
            result = service.read_text(encoding="utf-8")
            tests = consumer.read_text(encoding="utf-8")
            for name in (
                "sqrt",
                "retired",
                "sibling",
                "unused_computation",
                "FLAG",
                "unused_alias",
                "Dead",
                "old",
            ):
                tm.that(result, lacks=name)
                tm.that(tests, lacks=name)
            for name in (
                "from math import ceil",
                "def _local(",
                "self._local()",
                "def dynamic(",
                "self._local_computation()",
                "def protocol(",
                "def run(",
            ):
                tm.that(result, has=name)
            tm.that(tests, has="test_live")
