"""Centralized constants for the core subpackage.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from enum import IntEnum, StrEnum, unique
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, ClassVar

from flext_core import c

from flext_infra._constants import FlextInfraConstantsCheck
from flext_infra._pytest import FlextInfraPytestProfileChild

if TYPE_CHECKING:
    from flext_infra import t


class FlextInfraConstantsSharedInfra:
    """Shared infrastructure constants consumed by flext_infra.constants."""

    @unique
    class PytestConnectivityProperty(StrEnum):
        """Wire properties proving a connectivity prerequisite skip."""

        REASON = "flext_connectivity_prerequisite"
        PHASE = "flext_connectivity_prerequisite_phase"
        CAPABILITY = "flext_connectivity_prerequisite_capability"
        NODE = "flext_connectivity_prerequisite_node"

    @unique
    class PytestExitCode(IntEnum):
        """Pytest's documented process exit codes (external protocol)."""

        OK = 0
        TESTS_FAILED = 1
        INTERRUPTED = 2
        INTERNAL_ERROR = 3
        USAGE_ERROR = 4
        NO_TESTS_COLLECTED = 5

    PYTEST_COMPLETED_FAILURES: ClassVar[frozenset[int]] = frozenset({
        PytestExitCode.TESTS_FAILED,
        PytestExitCode.INTERRUPTED,
    })
    "Failing codes pytest reports after finishing a suite lifecycle."

    @unique
    class ScriptExitCode(IntEnum):
        """Canonical exit codes for infra-owned validation scripts."""

        PASS = 0
        FAIL = 1
        USAGE = 2
        INFRA = 3

    ALIAS_NAMES: ClassVar[frozenset[str]] = frozenset({
        "c",
        "t",
        "m",
        "p",
        "u",
        "r",
        "d",
        "e",
        "h",
        "s",
        "x",
        "tc",
    })
    SKILLS_DIR: ClassVar[Path] = Path(".agents/skills")
    BASELINE_DEFAULT: ClassVar[str] = ".agents/skills/{skill}/baseline.json"
    CLI_START_COMMANDS: ClassVar[Mapping[bool, Mapping[str, str]]] = MappingProxyType({
        profiled: MappingProxyType({
            "name": "command",
            "value": value,
            "group": "flext_infra.start",
        })
        for profiled, value in (
            (False, "flext_infra.cli:FlextInfraCli.infra_main"),
            (True, "flext_infra.cprofile:FlextInfraFlextInfraCprofile.infra_main"),
        )
    })
<<<<<<< 9664f19dbed5cc8c069d6e8c84a666c39db249cd
    "The command a process starts, by whether its settings request a profile."
=======
    "The CLI every process runs; a requested capture loads it inside itself."
    PROFILER_COMMAND: ClassVar[Mapping[str, str]] = MappingProxyType({
        "name": "profiler",
        "value": "flext_infra.cprofile:FlextInfraFlextInfraCprofile.infra_main",
        "group": "flext_infra.profile",
    })
    "The profiler, loaded only when a run asks for a capture."
>>>>>>> ed2c0eb8a0fcf25a2eea441679f353db989c8743
    CPROFILE_RECEIPT_ARGUMENT_COUNT: ClassVar[int] = 3
    "``argv`` length when an explicit run receipt accompanies the profile path."
    PYTHON_IMPORT_NAME_RE: ClassVar[t.RegexPattern] = re.compile(
        r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)*$",
    )
    MISSING_IMPORT_RE: ClassVar[t.RegexPattern] = re.compile(
        r"Cannot find module `([^`]+)` \[missing-import\]",
    )
    INTERNAL_PREFIXES: ClassVar[tuple[str, ...]] = ("flext_", "flext-")

    # --- File names (was: class Files) ---
    PYPROJECT_FILENAME: ClassVar[str] = c.PYPROJECT_FILENAME
    MAKEFILE_FILENAME: ClassVar[str] = "Makefile"
    GITMODULES: ClassVar[str] = ".gitmodules"
    GITMODULE_MANAGED_KEY: ClassVar[str] = "flext-managed"
    GITMODULE_LAYER_KEY: ClassVar[str] = "flext-layer"
    "``.gitmodules`` key whose non-``true`` value opts a member out of governance."
    GITMODULE_SECTION_PREFIX: ClassVar[str] = "submodule."
    GITMODULE_PATH_KEY: ClassVar[str] = "path"
    GITMODULE_URL_KEY: ClassVar[str] = "url"
    GITMODULE_BRANCH_KEY: ClassVar[str] = "branch"
    FOLLOW_SUPERPROJECT_BRANCH: ClassVar[str] = "."
    GITIGNORE: ClassVar[str] = ".gitignore"
    PRE_COMMIT_CONFIG_FILENAME: ClassVar[str] = ".pre-commit-config.yaml"
    "Hook-config projection whose presence decides whether a checkout runs hooks."
    MARKDOWN_CONFIG_FILENAME: ClassVar[str] = ".rumdl.toml"
    "The one Markdown projection (SSOT: tooling.tools.markdown), read by rumdl."
    MARKDOWN_RULE_ID_PATTERN: ClassVar[re.Pattern[str]] = re.compile(r"^MD\d{3}$")
    MARKDOWN_GENERATOR_OWNED_TABLES: ClassVar[frozenset[str]] = frozenset({"global"})
    "Native tables the renderer owns; a project declaration cannot replace them."
    SONARCLOUD_PROPERTIES_FILENAME: ClassVar[str] = ".sonarcloud.properties"
    "Generated SonarCloud automatic-analysis scope (SSOT: codegen.sonarcloud)."
    SONARCLOUD_ISSUE_IGNORE_KEY: ClassVar[str] = "sonar.issue.ignore.multicriteria"
    "Server-side PROPERTY_SET that automatic analysis honors for issue exclusions."
    SONARCLOUD_API_AUTH_VALIDATE_PATH: ClassVar[str] = "/api/authentication/validate"
    SONARCLOUD_API_ISSUES_SEARCH_PATH: ClassVar[str] = "/api/issues/search"
    SONARCLOUD_ISSUES_SEARCH_LIMIT: ClassVar[int] = 10000
    "Maximum result window documented by SonarSource for issue search."
    SONARCLOUD_API_SETTINGS_VALUES_PATH: ClassVar[str] = "/api/settings/values"
    SONARCLOUD_API_SETTINGS_SET_PATH: ClassVar[str] = "/api/settings/set"
    SONARCLOUD_API_SETTINGS_RESET_PATH: ClassVar[str] = "/api/settings/reset"
    "SonarCloud web API routes of the proven settings-sync contract."
    SONARCLOUD_PROJECT_KEY_SEPARATOR: ClassVar[str] = "_"
    "Joins organization and repository into the SonarCloud project key."
    GITIGNORE_DERIVED_SECTION_NAME: ClassVar[str] = "Derived build and tool artifacts"
    "Heading of the trailing .gitignore section holding derived artifacts."
    GITIGNORE_MANAGED_SECTION_NAME: ClassVar[str] = "Tracked managed artifacts"
    "Heading of the trailing .gitignore section that re-allows managed files."
    GITIGNORE_LAYOUT_SECTION_NAME: ClassVar[str] = "Project layout exceptions"
    GITIGNORE_PROJECT_SECTION_NAME: ClassVar[str] = (
        "Project ignore patterns (config/*.yaml ManagedArtifacts.Gitignore)"
    )
    "Heading of the trailing .gitignore section holding layout-SSOT additions."
    MANAGED_FILE_POLICY_FULL: ClassVar[str] = "full"
    INIT_PY: ClassVar[str] = "__init__.py"
    API_PY: ClassVar[str] = "api.py"
    CONSTANTS_PY: ClassVar[str] = "constants.py"
    MODELS_PY: ClassVar[str] = "models.py"
    RESULT_PY: ClassVar[str] = "result.py"
    UTILITIES_PY: ClassVar[str] = "utilities.py"
    TYPINGS_PY: ClassVar[str] = "typings.py"
    PROTOCOLS_PY: ClassVar[str] = "protocols.py"
    PY_TYPED: ClassVar[str] = "py.typed"

    # --- Git constants (was: class Git) ---
    GIT_DIR: ClassVar[str] = c.GIT_DIR_NAME
    GIT_ORIGIN: ClassVar[str] = "origin"
    GIT_MAIN: ClassVar[str] = "main"
    GIT_HEAD: ClassVar[str] = "HEAD"
    SOURCE_PREVIEW_PREFIX: ClassVar[str] = "flext-source-preview-"
    "Directory prefix of the staged source preview beside the mutation lock."

    # --- Package name prefixes (was: class Packages) ---
    PKG_CORE: ClassVar[str] = "flext-core"
    PKG_CORE_UNDERSCORE: ClassVar[str] = "flext_core"
    PKG_TESTS_UNDERSCORE: ClassVar[str] = "flext_tests"
    PKG_INFRA_UNDERSCORE: ClassVar[str] = "flext_infra"
    PKG_ROOT: ClassVar[str] = "flext"
    PKG_PREFIX_HYPHEN: ClassVar[str] = "flext-"
    PKG_PREFIX_UNDERSCORE: ClassVar[str] = "flext_"

    # --- Dunder names (was: class Dunders) ---
    DUNDER_ALL: ClassVar[str] = "__all__"
    DUNDER_VERSION: ClassVar[str] = "__version__"
    VERSION_MODULE: ClassVar[str] = "version"
    "Per-package module that owns ``__version__``; plain name, never the dunder."
    DUNDER_PYCACHE: ClassVar[str] = "__pycache__"

    # --- File extensions (was: class Extensions) ---
    EXT_PYTHON: ClassVar[str] = ".py"
    EXT_SHELL: ClassVar[str] = ".sh"
    EXT_PYTHON_GLOB: ClassVar[str] = "*.py"
    EXT_PYTHON_STUB: ClassVar[str] = ".pyi"
    PYTHON_SOURCE_SUFFIXES: ClassVar[tuple[str, ...]] = (
        EXT_PYTHON,
        EXT_PYTHON_STUB,
    )
    "Suffixes of Python source the rule engine scans: modules and stubs."

    # --- Directory names (was: class Directories) ---
    DIR_TESTS: ClassVar[str] = "tests"
    DIR_EXAMPLES: ClassVar[str] = "examples"
    DIR_SCRIPTS: ClassVar[str] = "scripts"
    "imports directly as the bottom of the c/t/p/m/u chain."
    DIR_DOCS: ClassVar[str] = "docs"
    DIR_BUILD: ClassVar[str] = "build"
    DIR_SITE: ClassVar[str] = "site"

    # --- Timeout values in seconds (was: class Timeouts) ---
    TIMEOUT_DEFAULT: ClassVar[int] = 300
    TIMEOUT_SHORT: ClassVar[int] = 60
    TIMEOUT_MEDIUM: ClassVar[int] = 120
    TIMEOUT_LONG: ClassVar[int] = 600

    # --- Path constants (was: class Paths) ---
    DEFAULT_SRC_DIR: ClassVar[str] = "src"

    # --- Fresh-process import probe templates ---
    FRESH_IMPORT_WARNING: ClassVar[str] = "fresh-import-budget: "
    """Prefix of a probe finding that is reported without refusing the probe.

    Until the facades fit the budget these only warn (operator decisions
    2026-12-25): module weight and the ``FRESH_IMPORT_PENDING_*`` rows. A nested
    part warns too, which those decisions do not cover. Every other finding
    refuses its probe.
    """
    FRESH_IMPORT_BUDGET_SUBJECT: ClassVar[str] = " module budget"
    """Ending of the subject of a probe that measures one import surface."""
    # The prelude imports only the standard library and the third-party
    # validators: no FLEXT package loads before every probed package's import
    # and eager-binding snapshot, so a check owner's own import can never bind
    # a probed package's exports and grade the probe instead of the package.
    FRESH_IMPORT_PRELUDE: ClassVar[str] = (
        "import importlib, sys\n"
        "from importlib.metadata import EntryPoint\n"
        "from pathlib import Path\n"
    )
    FRESH_IMPORT_PROFILE_CODE: ClassVar[str] = FlextInfraPytestProfileChild.source_stub(
        FlextInfraConstantsCheck.PYTEST_PROFILE_CLOCK_MODULE
    )
    FRESH_IMPORT_EXPORT_IMPORT_CODE: ClassVar[str] = (
        "_modules_before = set(sys.modules)\n"
        "module = importlib.import_module({package!r})\n"
        "_modules_loaded = set(sys.modules) - _modules_before\n"
        "_libraries = [name.partition('.')[0] for name in _modules_loaded]\n"
        "for _library in sorted(set(_libraries)):\n"
        "    if not _library.startswith({prefix!r}) and _library != {library!r}:\n"
        "        continue\n"
        "    _limit = {limits!r}.get(_library, {max_modules!r})\n"
        "    if _libraries.count(_library) >= _limit:\n"
        "        print(\n"
        "            f'{warning}{{module.__name__}}: the import added '\n"
        "            f'{{_libraries.count(_library)}} modules of {{_library}}; '\n"
        "            f'its budget is fewer than {{_limit}}'\n"
        "        )\n"
        "_eager = [n for n in getattr(module, '__all__', ()) if n in vars(module)]\n"
        # Only Core publishes the installer it uses to attach the lazy hooks.
        # Inspect the already loaded owner without resolving a single export.
        "if module.__name__ == {bootstrap_root!r}:\n"
        "    _owner = sys.modules.get({bootstrap_module!r})\n"
        "    _lazy = vars(module).get('_LAZY_IMPORTS')\n"
        "    if _owner is not None and isinstance(_lazy, dict):\n"
        "        _eager = [n for n in _eager if not (\n"
        "            n in {bootstrap_helpers!r} and n not in _lazy\n"
        "            and callable(vars(module)[n])\n"
        "            and vars(module)[n] is vars(_owner).get(n)\n"
        "        )]\n"
        # A package with a module from outside the checkout is left to the origin gate,
        # which reports its foreign path.
        "_pre_discovery[module.__name__] = _eager\n"
    )
    # The budget probe loads nothing of its own before it counts, standard
    # library included: a prelude would warm the very modules under measure.
    FRESH_IMPORT_BUDGET_CODE: ClassVar[str] = (
        "{host}"
        "import sys\n"
        "_before = frozenset(sys.modules)\n"
        "{load}"
        "_owners = [name.partition('.')[0] for name in sys.modules.keys() - _before]\n"
        "_late = sorted({pending!r} & set(_owners))\n"
        "if _late:\n"
        "    print(f'{warning}{subject}: first access loaded {{_late}}')\n"
        "_banned = sorted({forbidden!r} & set(_owners))\n"
        "if _banned:\n"
        "    raise ImportError(f'{subject}: first access loaded {{_banned}}')\n"
        "_weights = {{\n"
        "    name: _owners.count(name) for name in set(_owners)\n"
        "    if name.startswith({prefix!r}) or name == {package!r}\n"
        "}}\n"
        "_limits = {{\n"
        "    name: {limits!r}.get(name, {max_modules!r}) for name in _weights\n"
        "}}\n"
        "_over = sorted(\n"
        "    (name for name in _weights if _weights[name] >= _limits[name]),\n"
        "    key=lambda name: (-_weights[name], name),\n"
        ")\n"
        "if _over:\n"
        "    _excess = ', '.join(\n"
        "        f'{{name}} {{_weights[name]}} (fewer than {{_limits[name]}})'\n"
        "        for name in _over\n"
        "    )\n"
        "    print(\n"
        "        f'{warning}{subject}: first access added too many modules of one '\n"
        "        f'library: {{_excess}}'\n"
        "    )\n"
    )
    FRESH_IMPORT_LETTER_LOAD_CODE: ClassVar[str] = (
        "import {package} as module\n"
        "if {letter!r} not in getattr(module, '__all__', ()):\n"
        "    raise SystemExit\n"
        "_facade = getattr(module, {letter!r})\n"
        "_home = str(getattr(_facade, '__module__', ''))\n"
        "_names = {owners!r}\n"
        "if (\n"
        "    not isinstance(_facade, type)\n"
        "    or _home.rpartition('.')[2] not in _names\n"
        "    or vars(sys.modules[_home]).get({letter!r}) is not _facade\n"
        "):\n"
        "    _said = (\n"
        "        f'{package}:{letter} resolves to {{_facade!r}}, not to the class '\n"
        "        f'that {letter} names in its facade module {{_names}}'\n"
        "    )\n"
        # Only the class of one of its parts may still stand for a pending letter.
        "    _held = {{f'_{{name}}' for name in _names}} & set(_home.split('.'))\n"
        "    if not ({pending!r} and isinstance(_facade, type) and _held):\n"
        "        raise ImportError(_said)\n"
        "    print(f'{warning}{{_said}}')\n"
        "_parts = sorted(\n"
        "    name\n"
        "    for name in sys.modules.keys() - _before\n"
        "    if (_place := name.split('.'))[0].startswith({prefix!r})\n"
        "    or _place[0] == {package!r}\n"
        "    if _place[1:2] and _place[1] in {families!r}\n"
        "    and (_place[3:] or any(step.startswith('_') for step in _place[2:]))\n"
        "    and (\n"
        "        not hasattr(sys.modules[name], '__path__')\n"
        "        or any(\n"
        "            isinstance(value, type) and value.__module__ == name\n"
        "            for value in vars(sys.modules[name]).values()\n"
        "        )\n"
        "    )\n"
        ")\n"
        "if _parts:\n"
        "    print(\n"
        "        f'{warning}{package}:{letter}: first access loaded nested parts '\n"
        "        f'{{_parts[:5]}}'\n"
        "    )\n"
    )
    """Open one letter: the class its facade module binds, and no nested part.

    The facade inherits its direct parts, so they load with it. What a part keeps
    in a package below its family loads on first use.
    """
    FRESH_IMPORT_ENTRY_LOAD_CODE: ClassVar[str] = (
        "from importlib import import_module\n"
        "from operator import attrgetter\n"
        "_module = import_module({module!r})\n"
        "for _object in {objects!r}:\n"
        "    attrgetter(_object)(_module)\n"
    )
    "Open an entry module as its host does: the module, then what it declares."
    FRESH_IMPORT_ROUTER_MODULE: ClassVar[str] = "cli"
    "Command router module, weighed even when a console entry serves help first."
    FRESH_IMPORT_PYDANTIC: ClassVar[frozenset[str]] = frozenset({
        "pydantic",
        "pydantic_core",
    })
    FRESH_IMPORT_PYTEST: ClassVar[frozenset[str]] = frozenset({"pytest", "_pytest"})
    "Test runner modules, never loaded by the source of a package (ADR-028 R6)."
    FRESH_IMPORT_PYTEST_PACKAGE: ClassVar[str] = "flext_tests"
    "The one package whose source may load the test runner."
    FRESH_IMPORT_CEILING_MODULES: ClassVar[int] = 200
<<<<<<< 9664f19dbed5cc8c069d6e8c84a666c39db249cd
    "Highest budget configuration may declare: R6 decides fewer than 200."
=======
    "Highest budget configuration may declare: fewer than 200 modules per library."
>>>>>>> ed2c0eb8a0fcf25a2eea441679f353db989c8743
    FRESH_IMPORT_LETTER_OWNERS: ClassVar[Mapping[str, tuple[str, ...]]] = (
        MappingProxyType({
            "c": ("constants",),
            "t": ("typings",),
            "p": ("protocols",),
            "m": ("models",),
            "u": ("utilities",),
            "d": ("decorators",),
            "e": ("exceptions",),
            "h": ("handlers",),
            "r": ("result",),
            "s": ("service", "base"),
            "x": ("mixins",),
        })
    )
    "Facade modules that bind each letter; `_<name>` is the package of its parts."
    FRESH_IMPORT_LETTER_FORBIDDEN: ClassVar[Mapping[str, frozenset[str]]] = (
        MappingProxyType({"u": FRESH_IMPORT_PYDANTIC})
    )
    "Libraries a letter never loads, whatever its module count."
    # Refusals that only warn until the codemod converts the library chain
    # (operator, 2026-12-25). Each one fails again once its row is deleted.
    FRESH_IMPORT_PENDING_LIBRARIES: ClassVar[Mapping[str, frozenset[str]]] = (
        MappingProxyType({
            "u": FRESH_IMPORT_PYDANTIC | FRESH_IMPORT_PYTEST,
            "s": FRESH_IMPORT_PYTEST,
        })
    )
    "Libraries a letter still loads."
    FRESH_IMPORT_PENDING_ENTRY_LIBRARIES: ClassVar[frozenset[str]] = FRESH_IMPORT_PYTEST
    "Libraries an entry point still loads."
    FRESH_IMPORT_PENDING_FACADES: ClassVar[frozenset[str]] = frozenset({"d"})
    "Letters whose facade module still names the class of a part."
    FRESH_IMPORT_ENTRY_HOSTS: ClassVar[Mapping[str, str]] = MappingProxyType({
        "pytest11": "import pytest\n"
    })
    "Entry-point groups whose host is already loaded when the entry is opened."
    FRESH_IMPORT_RECEIVERS_CODE: ClassVar[str] = (
        "module = importlib.import_module({package!r})\n"
        "for name in getattr(module, '__all__', ()):\n"
        "    getattr(module, name)\n"
        "for name in {receivers!r}:\n"
        "    importlib.import_module(name)\n"
    )
    "Import one package, its public names and the modules a change reaches."
    # Synthetic concat keeps the placeholder out of one plain literal: the
    # marker is template text substituted at render time, never an f-string.
    FRESH_IMPORT_ORIGINS_PLACEHOLDER: ClassVar[str] = "{" + "origins!r}"
    # Graded before the check owners load: they import Core's letters, which
    # fails on the very package under test when it binds its exports early.
    FRESH_IMPORT_EAGER_VERDICT_CODE: ClassVar[str] = (
        "_homes = dict({origins!r})\n"
        "for _package, _eager in _pre_discovery.items():\n"
        "    _home = _homes.get(_package)\n"
        "    _files = [\n"
        "        getattr(_loaded, '__file__', None)\n"
        "        for _name, _loaded in tuple(sys.modules.items())\n"
        "        if _name == _package or _name.startswith(_package + '.')\n"
        "    ]\n"
        "    if _home and any(\n"
        "        _file and not Path(_file).resolve().is_relative_to(_home)\n"
        "        for _file in _files\n"
        "    ):\n"
        "        continue\n"
        "    if _eager:\n"
        "        raise ImportError(\n"
        "            f'{_package}: pre-discovery bound {_eager[:5]} '\n"
        "            'before the first access'\n"
        "        )\n"
    )
    # The origin gate runs between the import and the name resolution: a
    # module loaded from outside this checkout must fail with the origin
    # error naming the foreign path, never with a phantom-attribute error
    # raised while resolving a stale export name.
    # After the exports resolve, the initializer contract holds: the published
    # names are the literal __all__ tuple and no removed lazy machinery is
    # bound, so nothing resolves through a stand-in or a deferred table.
    # Finally, every pydantic class reachable from them must be complete at
    # import: a deferred annotation would need the banned ``model_rebuild`` or
    # fail at first use.
    # Each resolution re-reads its own probed package, because the imports of
    # every probed package run first, before the check owners load.
    FRESH_IMPORT_EXPORT_RESOLVE_CODE: ClassVar[str] = (
        "module = sys.modules[{package!r}]\n"
        "for name in (*{exports!r}, *getattr(module, '__all__', ())):\n"
        "    getattr(module, name)\n"
        "if not isinstance(getattr(module, '__all__', ()), tuple):\n"
        "    raise ImportError(\n"
        "        f'{{module.__name__}}: __all__ is not the literal tuple'\n"
        "    )\n"
        "for removed_name in {removed!r}:\n"
        "    if removed_name in vars(module):\n"
        "        raise ImportError(\n"
        "            f'{{module.__name__}}: removed lazy machinery '\n"
        "            f'{{removed_name}} is published'\n"
        "        )\n"
        "FlextInfraValidateFreshImport.require_complete_models(module, {prefix!r})\n"
    )
    # The origin gate runs inside the same probe namespace as the export
    # resolution, so its loop names must never rebind the probed ``module``.
    FRESH_IMPORT_ORIGIN_CODE: ClassVar[str] = (
        "for loaded_name in tuple(sys.modules):\n"
        "    for package, directory in {origins!r}:\n"
        "        if loaded_name == package or loaded_name.startswith(package + '.'):\n"
        "            origin = FlextInfraWorkspaceEnvironmentProvenanceModuleSource"
        ".module_source(loaded_name).unwrap()\n"
        "            if not origin.resolve().is_relative_to(Path(directory)):\n"
        "                raise ImportError(\n"
        "                    f'{loaded_name}: origin {origin!r} '\n"
        "                    f'is outside {directory}'\n"
        "                )\n"
    )


__all__: list[str] = ["FlextInfraConstantsSharedInfra"]
