"""Per-test Testmon dependencies on project config files and typed config leaves.

pytest-testmon tracks Python coverage. Its database also fingerprints any
other file a test's batch names, as one whole-file block, and selects the
test again when that file's content changes. This recorder names config in
that batch, so an edited YAML selects only the tests that consume it instead
of the whole inventory:

- a project ``config/*.yaml`` file opened while a test runs is a dependency of
  that test (the ``open`` audit event);
- a typed config leaf (``root.namespace.file.section``) read from the project
  package's ``config`` singleton is a dependency on that leaf's receipt, a
  one-line digest of its value that the controller refreshes at session
  start. Testmon already compared fingerprints in its own configure, before
  any receipt could be refreshed, so it compares twice: the recorder discards
  that first decision and Testmon decides again on the fresh receipts; an
  edit that leaves the value unchanged (a comment) selects nothing;
- a view that validates a config domain only when it is read keeps that: its
  receipts are digests of the documents it holds, by section and by domain;
- a reload of the singleton between tests is no read of a test, unless it fails;
- a child process outside the declared config-insensitive programs reads
  config Testmon cannot observe, so its test depends on every config file.

A read during module-level code (an import, a class body, a parametrize
argument) belongs to every module on that import stack: Testmon already ties
each test to every project module it covers, so the module's tests receive the
read exactly as they receive the module's own top-level code. Any other read
outside a test (a collection hook) is a dependency of every test.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import inspect
import json
import os
import sys
import sysconfig
from collections.abc import Callable, Mapping, MutableMapping
from hashlib import sha256
from importlib import import_module
from importlib.util import find_spec
from pathlib import Path

from flext_core import FlextConfig

from flext_infra import FlextInfraConfig, FlextInfraTestRunner, c, p, t
from flext_infra._pytest import FlextInfraUtilitiesPytestCollection
from flext_infra._utilities import FlextInfraUtilitiesCodegenNamespace


class FlextInfraUtilitiesPytestConfigDependencies:
    """The runner's per-test config dependency recorder for pytest-testmon."""

    @classmethod
    def config_dependencies_bind(cls, config: t.Infra.TestRunner.Config) -> None:
        """Start recording per-test config dependencies for Testmon.

        Runs at session start, after every ``pytest_configure`` (project
        conftests included) and before collection imports any test module, so
        a conftest that configures settings before the package is imported
        keeps that order.

        Raises:
            TypeError: If ``config.testmon_data`` is present but is not
                Testmon's data.

        """
        receipts = config.getoption(c.Infra.PYTEST_CONFIG_RECEIPTS_OPTION)
        if receipts is None:
            return
        cache = FlextInfraConfig.fetch_global().Infra.codegen.make.testmon_cache
        worker = hasattr(config, "workerinput")
        recorder = cls.ConfigDependencyRecorder(
            rootdir=config.rootpath,
            receipts=Path(receipts),
            insensitive=frozenset(cache.config_insensitive_executables),
            controller=not worker,
            executes=worker or getattr(config.option, "dist", "no") == "no",
        )
        recorder.bind()
        config.pluginmanager.register(recorder)
        config.add_cleanup(recorder.unbind)
        testmon_data = getattr(config, "testmon_data", None)
        if recorder.controller and testmon_data is not None:
            if not isinstance(testmon_data, p.Infra.TestmonData):
                msg = (
                    "config.testmon_data must be Testmon's data, not "
                    f"{type(testmon_data).__qualname__}"
                )
                raise TypeError(msg)
            recorder.refresh_selection(config, testmon_data)

    class ConfigDependencyRecorder:
        """Record config reads per test and name them in Testmon's batches."""

        def __init__(
            self,
            *,
            rootdir: Path,
            receipts: Path,
            insensitive: frozenset[str],
            controller: bool,
            executes: bool,
        ) -> None:
            self.rootdir = rootdir.resolve()
            self.receipts = receipts
            self.insensitive = insensitive
            self.controller = controller
            self.executes = executes
            self.excluded = tuple(
                Path(path).resolve()
                for key, path in sysconfig.get_paths().items()
                if key.endswith("lib")
            )
            self.sources: dict[str, str] = {}
            self.current: str | None = None
            self.armed = False
            self.by_test: dict[str, set[str]] = {}
            self.by_module: dict[str, set[str]] = {}
            self.common: set[str] = set()
            self.module_files: dict[str, str | None] = {}
            self.retained: tuple[p.BaseModel, ...] = ()
            self.reads: dict[int, t.Infra.ConfigLeafReads] = {}
            self.reloading: set[str] | None = None
            self.validating: set[int] = set()
            self.replaced: list[tuple[type, str, object]] = []
            self.observed: dict[
                type[p.BaseModel | p.Infra.ConfigView],
                Callable[..., t.Infra.ConfigLeafValue] | None,
            ] = {}

        def bind(self) -> None:
            """Elect the config sources and leaves, then start observing reads.

            Raises:
                TypeError: If the package's ``config`` does not resolve to a
                    model, so its leaf receipts could not be recorded.

            """
            root = self.receipts.parent
            layout = FlextInfraUtilitiesCodegenNamespace.layout(root)
            package_dir = None if layout is None else layout.package_dir
            for directory in (root, *(() if package_dir is None else (package_dir,))):
                for source in sorted((directory / c.CONFIG_DIR_NAME).glob("*.yaml")):
                    self.sources[os.path.realpath(source)] = self.relative(source)
            if package_dir is not None and find_spec(package_dir.name) is not None:
                singleton = getattr(import_module(package_dir.name), "config", None)
                if isinstance(singleton, type) and issubclass(singleton, FlextConfig):
                    # A config class also satisfies the structural model protocol;
                    # its own fetch_global() publishes and returns the instance.
                    singleton = singleton.fetch_global()
                if singleton is not None:
                    if isinstance(singleton, type) or not isinstance(
                        singleton, p.BaseModel
                    ):
                        msg = (
                            f"{package_dir.name}.config does not resolve to a "
                            f"model: {type(singleton).__qualname__}"
                        )
                        raise TypeError(msg)
                    self.observe(singleton)
                    if isinstance(singleton, FlextConfig):
                        self._observe_reload(type(singleton))
            sys.addaudithook(self.audit)
            self.armed = True

        def refresh_selection(
            self,
            config: t.Infra.TestRunner.Config,
            testmon_data: p.Infra.TestmonData,
        ) -> None:
            """Let Testmon's selection see this session's receipt refresh.

            Testmon decides stability, and its selecting plugin copies that
            decision, in its own ``pytest_configure``: before the session
            start that binds this recorder (the package config can only be
            imported after every conftest has configured). That decision
            compared the previous run's receipts. The leaf receipts now hold
            the current values: forget the receipt files Testmon already
            read, let it decide again and replace the plugin's copy. Testmon
            registers its selecting plugin whenever it holds data; its absence
            is checked and raises.

            Raises:
                RuntimeError: If Testmon holds data but registered no selecting
                    plugin.

            """
            prefix = self.relative(self.receipts) + os.sep
            cache = testmon_data.source_tree.cache
            for name in tuple(cache):
                if name.startswith(prefix):
                    del cache[name]
            testmon_data.determine_stable()
            name = FlextInfraUtilitiesPytestCollection.testmon_select_plugin
            selecting = config.pluginmanager.get_plugin(name)
            if selecting is None:
                msg = f"Testmon holds data but registered no {name} plugin"
                raise RuntimeError(msg)
            config.pluginmanager.unregister(name=name)
            config.pluginmanager.register(type(selecting)(config, testmon_data), name)

        def unbind(self) -> None:
            """Stop observing; the process-wide audit hook stays inert."""
            self.armed = False
            for model, original in self.observed.items():
                if original is None:
                    del model.__getattribute__
                else:
                    model.__getattribute__ = original
            self.observed.clear()
            while self.replaced:
                owner, name, own = self.replaced.pop()
                if own is None:
                    delattr(owner, name)
                else:
                    setattr(owner, name, own)

        def relative(self, path: Path | str) -> str:
            """Return ``path`` as Testmon names it: relative to pytest's rootdir.

            Returns:
                The rootdir-relative path.

            """
            return os.path.relpath(Path(path).resolve(), self.rootdir)

        def observe(self, singleton: p.BaseModel) -> None:
            """Write one receipt per typed leaf and record reads of each leaf.

            Reads resolve through the singleton node's own path. Another
            instance of an observed model (a reloaded or test-built config)
            records the union of that model's leaves.

            The model-field owner propagates ``TypeError`` when a config
            node's class lacks model metadata.

            """
            depth = c.Infra.PYTEST_CONFIG_RECEIPT_DEPTH
            leaves: dict[tuple[str, ...], str] = {}
            nodes: list[tuple[tuple[str, ...], p.BaseModel, dict[str, str]]] = []
            pending: list[tuple[tuple[str, ...], p.BaseModel]] = [((), singleton)]
            while pending:
                path, node = pending.pop()
                owned: dict[str, str] = {}
                nodes.append((path, node, owned))
                for name in self._model_fields(node):
                    key = (*path, name)
                    value = node.__dict__[name]
                    if isinstance(value, p.BaseModel) and len(key) < depth:
                        pending.append((key, value))
                        continue
                    # A dict answers from its own storage, past any observer:
                    # the read of its field is the one that can be recorded.
                    if isinstance(value, p.Infra.ConfigView) and not isinstance(
                        value, dict
                    ):
                        self.observe_view(key, value, leaves)
                        continue
                    owned[name] = leaves[key] = self.receipt(key, value)
            if self.controller:
                current = {self.receipts / Path(name).name for name in leaves.values()}
                suffix = c.Infra.PYTEST_CONFIG_RECEIPT_SUFFIX
                for stale in self.receipts.glob(f"*{suffix}"):
                    if stale not in current:
                        stale.unlink()
            reads = self.reads
            unions: dict[type[p.BaseModel], t.Infra.ConfigLeafReads] = {}
            for path, node, owned in nodes:
                whole = frozenset(
                    receipt
                    for key, receipt in leaves.items()
                    if key[: len(path)] == path
                )
                fields = {name: frozenset({receipt}) for name, receipt in owned.items()}
                reads[id(node)] = (fields, whole)
                no_reads: t.Infra.ConfigLeafReads = ({}, frozenset())
                union_fields, union_whole = unions.get(type(node), no_reads)
                unions[type(node)] = (
                    {
                        name: union_fields.get(name, frozenset())
                        | fields.get(name, frozenset())
                        for name in union_fields.keys() | fields.keys()
                    },
                    union_whole | whole,
                )
            self.retained = tuple(node for _, node, _ in nodes)
            for model, union in unions.items():
                self.install(model, reads, union)

        def observe_view(
            self,
            path: tuple[str, ...],
            view: p.Infra.ConfigView,
            leaves: dict[tuple[str, ...], str],
        ) -> None:
            """Write the receipts of a view that validates a domain when it is read.

            They come from the documents that the view holds, so no domain is
            validated for them: one of the view, one per domain and one per
            section of a domain. A read whose value may come from more than one
            of them names the wider receipt.
            """
            depth = c.Infra.PYTEST_CONFIG_RECEIPT_DEPTH
            whole = leaves[path] = self.receipt(path, dict(view.items()))
            domains: dict[str, tuple[str, dict[str, str]]] = {}
            for name, document in view.items():
                key = (*path, name)
                sections: dict[str, str] = {}
                leaves[key] = self.receipt(key, document)
                if (
                    isinstance(document, Mapping)
                    and len(key) < depth
                    and all(map(str.isidentifier, document))
                ):
                    for section, value in document.items():
                        sections[section] = leaves[*key, section] = self.receipt(
                            (*key, section), value
                        )
                domains[name] = (leaves[key], sections)
            self.install_view(view, domains, frozenset({whole}))

        def install_view(
            self,
            view: p.Infra.ConfigView,
            domains: Mapping[str, tuple[str, Mapping[str, str]]],
            whole: frozenset[str],
        ) -> None:
            """Record the reads of a view, and observe each domain it validates."""
            model = type(view)
            original = model.__getattribute__
            validate = model.__getattr__

            def observed(
                instance: p.Infra.ConfigView, name: str
            ) -> t.Infra.ConfigLeafValue:
                if name not in domains:
                    if id(instance) not in self.validating and (
                        name in c.Infra.PYTEST_CONFIG_WHOLE_READS
                        or name in original(instance, "__dict__")
                    ):
                        self.record(whole)
                    return original(instance, name)
                domain, sections = domains[name]
                try:
                    value = original(instance, name)
                except AttributeError:
                    value = self._own_read(validate, instance, name)
                if instance is view and isinstance(value, p.BaseModel):
                    self.adopt(value, domain, sections)
                else:
                    self.record(frozenset({domain}))
                return value

            self.observed.setdefault(model, vars(model).get("__getattribute__"))
            model.__getattribute__ = observed
            self._observe_keys(
                model,
                {name: frozenset({domain}) for name, (domain, _) in domains.items()},
                whole,
            )

        def _observe_keys(
            self,
            model: type[p.Infra.ConfigView],
            domains: Mapping[str, frozenset[str]],
            whole: frozenset[str],
        ) -> None:
            """Record a read by key as a read of its domain."""
            document = model.__getitem__

            def item(instance: p.Infra.ConfigView, key: str) -> t.JsonValue:
                if id(instance) in self.validating:
                    return document(instance, key)
                self.record(domains.get(key, whole))
                return self._own_read(document, instance, key)

            self._replace(model, "__getitem__", item)

        def _own_read[V](
            self,
            read: Callable[[p.Infra.ConfigView, str], V],
            instance: p.Infra.ConfigView,
            name: str,
        ) -> V:
            """Let a view read its own documents: none of it is a read of the test.

            Returns:
                What the view answers.

            """
            self.validating.add(id(instance))
            try:
                return read(instance, name)
            finally:
                self.validating.discard(id(instance))

        def adopt(
            self, value: p.BaseModel, domain: str, sections: Mapping[str, str]
        ) -> None:
            """Observe one validated domain through the receipts of its document.

            A field that its document does not name holds a default. A model that
            rewrites its document before it validates, and a field with its own
            validator, may build one section from another. These answer for the
            whole domain. Another instance of the model has no reads here: the
            view records its domain when it hands the instance out.
            """
            if id(value) in self.reads:
                return
            model = type(value)
            decorators = vars(model)["__pydantic_decorators__"]
            validators = decorators.model_validators.values()
            rewritten = any(item.info.mode != "after" for item in validators)
            checked = {
                name
                for item in decorators.field_validators.values()
                for name in item.info.fields
            }
            if "*" in checked:
                rewritten = True
            whole = frozenset({domain})
            reads: t.Infra.ConfigLeafReads = (
                {
                    name: frozenset({sections[name]})
                    if name in sections and name not in checked and not rewritten
                    else whole
                    for name in self._model_fields(value)
                },
                whole,
            )
            self.reads[id(value)] = reads
            self.retained = (*self.retained, value)
            if model not in self.observed:
                self.install(model, self.reads, ({}, frozenset()))

        def receipt(self, key: tuple[str, ...], value: t.Infra.ConfigLeafValue) -> str:
            """Refresh one leaf receipt in the controller and return its name.

            Returns:
                The receipt's rootdir-relative path.

            """
            path = self.receipts / (
                ".".join(key) + c.Infra.PYTEST_CONFIG_RECEIPT_SUFFIX
            )
            if self.controller:
                canonical = json.dumps(self.canonical(value), separators=(",", ":"))
                digest = sha256(canonical.encode()).hexdigest() + "\n"
                if not path.is_file() or path.read_text(encoding="utf-8") != digest:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(digest, encoding="utf-8")
            return self.relative(path)

        @classmethod
        def canonical(cls, value: t.Infra.ConfigLeafValue) -> t.JsonValue:
            """Return a hash-seed independent JSON form of one leaf value.

            The model-field owner propagates ``TypeError`` when a model
            value's class lacks model metadata.

            Returns:
                The value with models as mappings, sets sorted and other
                scalars as their text.

            """
            match value:
                case p.BaseModel():
                    return {
                        name: cls.canonical(value.__dict__[name])
                        for name in cls._model_fields(value)
                    }
                case Mapping():
                    return {key: cls.canonical(item) for key, item in value.items()}
                case set() | frozenset():
                    return sorted(
                        (cls.canonical(item) for item in value),
                        key=json.dumps,
                    )
                case list() | tuple():
                    return [cls.canonical(item) for item in value]
                case str() | int() | float() | bool() | None:
                    return value
                case _:
                    return str(value)

        @staticmethod
        def _model_fields(value: p.BaseModel) -> Mapping[str, p.ModelField]:
            """Return the native class field mapping used by config receipts.

            Returns:
                The model class's original field mapping.

            Raises:
                TypeError: The class lacks model field metadata.

            """
            model_type = type(value)
            fields = getattr(model_type, "model_fields", None)
            if not isinstance(fields, Mapping):
                msg = (
                    f"{model_type.__qualname__} must expose model_fields "
                    "class metadata for config receipts"
                )
                raise TypeError(msg)
            return fields

        def install(
            self,
            model: type[p.BaseModel],
            reads: Mapping[int, t.Infra.ConfigLeafReads],
            union: t.Infra.ConfigLeafReads,
        ) -> None:
            """Record each read of an observed model's leaf fields."""
            original = model.__getattribute__
            record = self.record
            whole_reads = c.Infra.PYTEST_CONFIG_WHOLE_READS

            def observed(instance: p.BaseModel, name: str) -> t.Infra.ConfigLeafValue:
                value = original(instance, name)
                fields, whole = reads.get(id(instance), union)
                receipts = fields.get(name)
                if receipts is not None:
                    record(receipts)
                elif name in whole_reads:
                    record(whole)
                return value

            self.observed.setdefault(model, vars(model).get("__getattribute__"))
            model.__getattribute__ = observed

        def _observe_reload(self, owner: type[FlextConfig]) -> None:
            """Keep the reads that a reload of the singleton makes out of its test.

            A project resets its config around each test. That reads every
            source and the whole state, and none of it is a read of the test:
            each value it uses later is observed on its own. A reload that
            fails leaves no value to observe, so its test depends on all that
            the reload read.
            """
            original = owner.reset_for_testing.__func__

            def reset(cls: type[FlextConfig]) -> None:
                if cls is not owner:
                    original(cls)
                    return
                outer, self.reloading = self.reloading, set()
                try:
                    original(cls)
                except BaseException:
                    refused, self.reloading = self.reloading, outer
                    self.record(frozenset(refused))
                    raise
                self.reloading = outer

            self._replace(owner, c.Infra.PYTEST_CONFIG_RELOAD, classmethod(reset))

        def _replace(self, owner: type, name: str, observer: object) -> None:
            """Install one observer and keep what ``unbind`` restores."""
            self.replaced.append((owner, name, vars(owner).get(name)))
            setattr(owner, name, observer)

        def record(self, dependencies: frozenset[str], *, spawn: bool = False) -> None:
            """Attribute config dependencies to the test and import stack in effect."""
            if not self.armed:
                return
            if self.reloading is not None:
                self.reloading.update(dependencies)
                return
            modules = self.import_stack()
            for module in modules:
                self.by_module.setdefault(module, set()).update(dependencies)
            if self.current is not None:
                self.by_test.setdefault(self.current, set()).update(dependencies)
            elif not modules and not spawn:
                self.common.update(dependencies)

        def import_stack(self) -> tuple[str, ...]:
            """Return the project modules whose top-level code is executing.

            Returns:
                The rootdir-relative files of every executing ``<module>`` frame.

            """
            frame = inspect.currentframe()
            modules: list[str] = []
            while frame is not None:
                code = frame.f_code
                if code.co_name == "<module>":
                    module = self.module_file(code.co_filename)
                    if module is not None:
                        modules.append(module)
                frame = frame.f_back
            return tuple(modules)

        def module_file(self, filename: str) -> str | None:
            """Return a project source file's Testmon name, or None outside it.

            Returns:
                The rootdir-relative path of a project module, else None.

            """
            if filename not in self.module_files:
                path = Path(filename).resolve()
                inside = (
                    path.suffix == ".py"
                    and path.is_relative_to(self.rootdir)
                    and not any(path.is_relative_to(lib) for lib in self.excluded)
                )
                self.module_files[filename] = self.relative(path) if inside else None
            return self.module_files[filename]

        def audit(self, event: str, arguments: tuple[object, ...]) -> None:
            """Record config file opens and config-reading child processes."""
            if not self.armed:
                return
            if event == "open":
                target = arguments[0]
                if isinstance(target, (str, bytes, os.PathLike)):
                    name = os.fsdecode(target)
                    if name.endswith(".yaml"):
                        source = self.sources.get(os.path.realpath(name))
                        if source is not None:
                            self.record(frozenset({source}))
            elif (
                event in c.Infra.PYTEST_CONFIG_SPAWN_EVENTS
                and self.program(event, arguments) not in self.insensitive
            ):
                self.record(frozenset(self.sources.values()), spawn=True)

        @staticmethod
        def program(event: str, arguments: tuple[object, ...]) -> str:
            """Return the started program's basename, or empty when unknown.

            Returns:
                The executable basename, empty for shells and forks.

            """
            match event:
                case "subprocess.Popen" | "os.posix_spawn":
                    executable = arguments[0]
                case "os.spawn":
                    executable = arguments[1]
                case _:
                    return ""
            if isinstance(executable, (str, bytes, os.PathLike)):
                return Path(os.fsdecode(executable)).name
            return ""

        def pytest_runtest_logstart(self, nodeid: str) -> None:
            """Attribute reads from setup through teardown to the running test."""
            self.current = nodeid

        def pytest_runtest_logfinish(self) -> None:
            """End the running test's attribution after its teardown report."""
            self.current = None

        @FlextInfraTestRunner.nodes.hookimpl(tryfirst=True)
        def pytest_runtest_logreport(
            self, report: t.Infra.TestRunner.TestReport
        ) -> None:
            """Name config dependencies in the batch Testmon attaches on teardown.

            Testmon attaches each flushed batch to the teardown report of the
            process that ran the tests: a worker sends it to the controller,
            a single process saves it in its own report hook. This hook runs
            first, in that process only, so the batch carries config too.
            """
            batch = report.__dict__.get("nodes_files_lines")
            if (
                not self.executes
                or report.when != "teardown"
                or not isinstance(batch, MutableMapping)
            ):
                return
            for nodeid, files in batch.items():
                if not isinstance(files, MutableMapping):
                    continue
                dependencies = set(self.common)
                dependencies.update(self.by_test.pop(nodeid, ()))
                for module in tuple(files):
                    dependencies.update(self.by_module.get(module, ()))
                for dependency in dependencies:
                    files.setdefault(dependency, {1})


__all__ = ["FlextInfraUtilitiesPytestConfigDependencies"]
