"""Production reachability through the public Rope callback route.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from tests import FlextInfraCliModProgress, FlextInfraTestRunner, infra, m, tm, u


class TestsFlextInfraProductionUsage:
    """Prove application, negative cases and a second clean pass.

    No fixture declares the callback: every project receives it packaged.
    """

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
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

def dead_dynamic():
    return getattr(Service(), "orphan_dynamic")()

def retired():
    return sqrt(sibling())

def sibling():
    def inner():
        return retired()
    return inner()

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
    def orphan_dynamic(self):
        return 1

    def local(self):
        return ceil(1)

    def run(self):
        return self.local()

    def old(self):
        return False

    def dynamic(self):
        return 2

    def indirect(self):
        return 3

    def named(self):
        return 4

    def aliased(self):
        return 5

    def legacy_only(self):
        return 6

    def read_both(self):
        alias = Service
        return Service.named(self) + alias.aliased(self)

def main():
    name = "indirect"
    alias = name
    result = Service().run() + getattr(Service(), "dynamic")()
    result += Service().read_both()
    return result + getattr(Service(), alias)()

main()
""",
            encoding="utf-8",
        )
        legacy = package / "legado" / "report.py"
        legacy.parent.mkdir()
        legacy.write_text(
            "from sample import Service\nprint(Service().legacy_only())\n",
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

def test_negated_old():
    assert not Service().old()

def test_reversed_old():
    assert False is Service().old()

def test_local_only():
    assert Service().local() == 1

def test_live():
    assert Service().local() == 1
    assert Service().run() == 1
""",
            encoding="utf-8",
        )
        u.Tests.initialize_git_repo(tmp_path)
        original = service.read_bytes()
        preview = m.Infra.ModCommand(
            repository_root=tmp_path,
            rule_id="callback:production-usage",
            check=True,
        )
        tm.fail(
            infra.mod(preview, FlextInfraCliModProgress()),
            has="mod: selected callback production-usage proposes",
        )
        tm.that(service.read_bytes(), eq=original)
        for request in (preview.model_copy(update={"check": False}), preview):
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
                "orphan_dynamic",
                "dead_dynamic",
            ):
                tm.that(result, lacks=name)
                tm.that(tests, lacks=name)
            for name in (
                "from math import ceil",
                "def local(",
                "self.local()",
                "def dynamic(",
                "def indirect(",
                "self._local_computation()",
                "Service._named(self) + alias.aliased(self)",
                "def protocol(",
                "def legacy_only(",
                "def run(",
            ):
                tm.that(result, has=name)
            tm.that(tests, has="test_live")
            tm.that(
                tests, has="def test_local_only():\n    assert Service().local() == 1"
            )
            tm.that(tests, has="Service().run()")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_standard_cache_and_docstring_follow_the_method(tmp_path: Path) -> None:
        """Judge a ``functools`` cache as a method and rename its own docstring."""
        (tmp_path / "pyproject.toml").write_text(
            '[project]\nname="sample"\nversion="1.0"\n', encoding="utf-8"
        )
        package = tmp_path / "src" / "sample"
        package.mkdir(parents=True)
        (package / "__init__.py").write_text(
            'from .report import Report\n__all__ = ["Report"]\n', encoding="utf-8"
        )
        (package / "local.py").write_text(
            "def cache(function):\n    return function\n\n"
            "def registered(function):\n    return function\n",
            encoding="utf-8",
        )
        report = package / "report.py"
        report.write_text(
            """import functools
from functools import cache as remember, lru_cache

from .local import cache

try:
    from .local import registered
except ImportError:
    from functools import cache as registered

__all__ = ["Report", "stale"]


@lru_cache
def stale():
    return 1


class Report:
    def unused(self):
        return Report._orphan("a")

    @staticmethod
    @lru_cache(maxsize=8)
    def _orphan(path):
        return path

    @staticmethod
    @functools.cache
    def rows(path):
        \"\"\"Lê ``rows``, não ``rowset`` nem rows.\"\"\"
        return Report.cells(path)

    @staticmethod
    @remember
    def cells(path):
        return [path]

    @cache
    def foreign(self):
        return 1

    @registered
    def rebound(self):
        return 1

    @remember
    def label(self):
        "Name ``label``."; note = "``label``"
        return note

    def run(self):
        \"\"\"Return what ``rows`` reads.\"\"\"
        return [self.label(), *Report.rows("a")]


print(Report().run())
""",
            encoding="utf-8",
        )
        u.Tests.initialize_git_repo(tmp_path)
        request = m.Infra.ModCommand(
            repository_root=tmp_path, rule_id="callback:production-usage", check=False
        )
        for command in (request, request.model_copy(update={"check": True})):
            tm.ok(infra.mod(command, FlextInfraCliModProgress()))
            result = report.read_text(encoding="utf-8")
            for name in ("unused", "_orphan", "lru_cache", "stale"):
                tm.that(result, lacks=name)
            for text in (
                "@functools.cache\n    def _rows(path):",
                "Lê ``_rows``, não ``rowset`` nem rows.",
                "@remember\n    def _cells(path):",
                "return Report._cells(path)",
                "@cache\n    def foreign(self):",
                "@registered\n    def rebound(self):",
                "Name ``_label``.",
                'note = "``label``"',
                "Return what ``rows`` reads.",
                '[self._label(), *Report._rows("a")]',
            ):
                tm.that(result, has=text)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_private_name_of_the_hierarchy_keeps_the_method_public(
        tmp_path: Path,
    ) -> None:
        """Refuse a rename that a base, a subclass or a sibling would answer."""
        (tmp_path / "pyproject.toml").write_text(
            '[project]\nname="sample"\nversion="1.0"\n', encoding="utf-8"
        )
        package = tmp_path / "src" / "sample"
        package.mkdir(parents=True)
        (package / "__init__.py").write_text(
            'from .service import Service\n__all__ = ["Service"]\n', encoding="utf-8"
        )
        service = package / "service.py"
        service.write_text(
            """class Base:
    def _inherited(self):
        return "base"

    def describe(self):
        return self._inherited()


class Service(Base):
    def inherited(self):
        return "service"

    def overridden(self):
        return "service"

    def assigned(self):
        return "service"

    def composed(self):
        return "service"

    def outside(self):
        return "service"

    def foreign(self):
        return "service"

    def unrelated(self):
        return "service"

    def run(self):
        return (
            self.inherited(),
            self.overridden(),
            self.assigned(),
            self.composed(),
            self.outside(),
            self.foreign(),
            self.unrelated(),
        )


class Child(Service):
    def __init__(self):
        self._assigned = "child"

    def _overridden(self):
        return "child"

    def ask(self):
        return self._overridden()


class Mixin:
    def _composed(self):
        return "mixin"

    def mix(self):
        return self._composed()


class Facade:
    class Nested(Mixin, Service):
        pass


class Stranger:
    def _unrelated(self):
        return "stranger"

    def ask(self):
        return self._unrelated()


print(Service().describe(), Child().run(), Child().ask())
print(Facade.Nested().mix(), Stranger().ask())
""",
            encoding="utf-8",
        )
        legacy = package / "legado" / "report.py"
        legacy.parent.mkdir()
        legacy.write_text(
            """from ..service import Service


class Report(Service):
    def _outside(self):
        return "report"


print(Report().run())
""",
            encoding="utf-8",
        )
        guest = tmp_path.parent / f"{tmp_path.name}-guest"
        consumer = guest / "src" / "guest"
        consumer.mkdir(parents=True)
        (guest / "pyproject.toml").write_text(
            '[project]\nname="guest"\nversion="1.0"\n', encoding="utf-8"
        )
        (consumer / "__init__.py").write_text("", encoding="utf-8")
        (consumer / "first.py").write_text(
            "from sample import Service\n\n\nclass First(Service):\n    pass\n",
            encoding="utf-8",
        )
        (consumer / "second.py").write_text(
            """from guest.first import First


class Second(First):
    def _foreign(self):
        return "guest"


print(Second().run())
""",
            encoding="utf-8",
        )
        u.Tests.initialize_git_repo(guest)
        u.Tests.initialize_git_repo(tmp_path)
        request = m.Infra.ModCommand(
            repository_root=tmp_path,
            consumer_roots=(guest,),
            rule_id="callback:production-usage",
            check=False,
        )
        names = ("inherited", "overridden", "assigned", "composed", "outside")
        for command in (request, request.model_copy(update={"check": True})):
            tm.ok(infra.mod(command, FlextInfraCliModProgress()))
            result = service.read_text(encoding="utf-8")
            for name in (*names, "foreign"):
                tm.that(result, has=f"    def {name}(self):")
                tm.that(result, has=f"self.{name}(),")
            tm.that(result, has="self._unrelated(),")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_workspace_keeps_cross_project_dispatch(tmp_path: Path) -> None:
        """Privatize the helper but preserve the service consumed by a sibling."""
        workspace = tmp_path / "workspace"
        workspace.mkdir()
        member = u.Tests.WorktreeFixture.governed_workspace_with_member(workspace)
        guest = tmp_path / "guest"
        external = guest / "src" / "consumer.py"
        external.parent.mkdir(parents=True)
        (guest / "pyproject.toml").write_text(
            '[project]\nname="guest"\nversion="1.0"\n', encoding="utf-8"
        )
        external.write_text(
            """from sample_member.service import Service
value = Service().external_only()
assert getattr(Service(), "dynamic_only")() == 42

class Different:
    def homonym(self):
        return 9

assert Different().homonym() == 9
""",
            encoding="utf-8",
        )
        u.Tests.initialize_git_repo(guest)
        provider = member / "src/sample_member/service.py"
        client = workspace / "src/sample_workspace/consumer.py"
        for path in (provider, client):
            path.parent.mkdir(parents=True, exist_ok=True)
            (path.parent / "__init__.py").touch()
        provider.write_text(
            """class Service:
    def compute_answer(self):
        return 42

    def answer(self):
        return self.compute_answer()

    def external_only(self):
        return self.answer()

    def dynamic_only(self):
        return 42

    def homonym(self):
        return 123

    def obsolete_method(self):
        return None
""",
            encoding="utf-8",
        )
        consumer = (
            "from sample_member.service import Service\nvalue = Service().answer()\n"
        )
        client.write_text(consumer, encoding="utf-8")
        fixtures = member / "tests" / "fixtures"
        fixtures.mkdir(parents=True, exist_ok=True)
        orphan = fixtures / "orphan_aliases.py"
        orphan.write_text(
            "class OrphanFixture:\n    type Values = tuple[str, ...]\n",
            encoding="utf-8",
        )
        used = fixtures / "kept_aliases.py"
        used.write_text(
            "class ActiveFixture:\n    type Values = tuple[str, ...]\n",
            encoding="utf-8",
        )
        (member / "tests" / "test_public.py").write_text(
            "from tests.fixtures.kept_aliases import ActiveFixture\n"
            "def test_public():\n    assert ActiveFixture.Values\n",
            encoding="utf-8",
        )
        u.Tests.git_bootstrap(member, ("add", "tests"))
        for repository in (member, workspace):
            u.Tests.git_bootstrap(repository, ("add", "src"))
        for check in (False, True):
            request = m.Infra.ModCommand(
                repository_root=workspace,
                consumer_roots=(guest,),
                rule_id="callback:production-usage",
                check=check,
            )
            tm.ok(infra.mod(request, FlextInfraCliModProgress()))
            source = provider.read_text(encoding="utf-8")
            tm.that(source, lacks="obsolete_method")
            tm.that(source, lacks="homonym")
            tm.that(orphan.exists(), eq=False)
            tm.that(used.is_file(), eq=True)
            tm.that(source, has="def external_only(")
            tm.that(source, has="def dynamic_only(")
            tm.that(source, has="self._compute_answer()")
            tm.that(source, has="def answer(")
            tm.that(client.read_text(encoding="utf-8"), eq=consumer)
