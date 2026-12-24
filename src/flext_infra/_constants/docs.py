"""Centralized constants for the docs subpackage.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from enum import Enum
from typing import TYPE_CHECKING, ClassVar, Literal

if TYPE_CHECKING:
    from flext_infra import t


class FlextInfraConstantsDocs:
    """Docs infrastructure constants."""

    class DocumentationText(Enum):
        """Finite presentation messages, English baseline and Brazilian Portuguese."""

        DOCUMENTATION = ("Documentation", "Documentação")
        MODEL_PROTOCOL_MODULE = (
            "Source-derived structural model contracts.",
            "Contratos estruturais derivados dos modelos de origem.",
        )
        MODEL_PROTOCOL_OWNER = (
            "Own the structural contracts declared by its model source.",
            "Reúne os contratos estruturais declarados pelos modelos de origem.",
        )
        MODEL_PROTOCOL_CONTRACT = (
            "Structural data contract projected from the owning model.",
            "Contrato estrutural de dados projetado do modelo responsável.",
        )
        MODEL_PROTOCOL_MEMBER = (
            "Structural member projected from the owning model.",
            "Membro estrutural projetado do modelo responsável.",
        )
        VERSION = ("Version", "Versão")
        PROJECT_CLASS = ("Project class", "Classe do projeto")
        PACKAGE = ("Package", "Pacote")
        PACKAGE_DOCSTRING = ("{package_name} package.", "Pacote {package_name}.")
        DESCRIPTION = ("Description", "Descrição")
        UNKNOWN = ("unknown", "desconhecida")
        NOT_DECLARED = ("*not declared*", "*não declarado*")
        NONE = ("*none*", "*nenhum*")
        MORE = ("more", "a mais")
        COLLECTION_RULES = ("Collection Rules", "Regras da coleção")
        COLLECTION_BODY = (
            (
                "Read [`/flext/AGENTS.md`]({agents_link}) and this project's "
                "`AGENTS.md` for the current authority chain, execution "
                "boundaries and required validation."
            ),
            (
                "Leia [`/flext/AGENTS.md`]({agents_link}) e o `AGENTS.md` deste "
                "projeto para conhecer a cadeia de autoridade atual, os limites "
                "de execução e a validação exigida."
            ),
        )
        QUALITY_GATES = ("Quality Gates", "Verificações de qualidade")
        QUALITY_BODY = (
            (
                "Consult `make help` for the current command surface. Local agents "
                "run these verbs through the command wrapper their environment "
                "declares. "
                "Keep bootstrap, internal recipes, hooks and CI direct. "
                "`make setup` installs the committed "
                "frozen locks; only `make upg` resolves updates and writes locks. "
                "After source changes, run `make gen` to regenerate managed files "
                "and lazy exports, then `make lints` and incremental `make tests`. "
                "Commit hooks and CI own `make check`. Run `make check-full` and "
                "`make tests-full` only on explicit operator request. "
                "Both check forms converge generation, repairs "
                "and formatting locally before verifying their selected phase. "
                "In CI and commit hooks, checking runs without repairs or "
                "publication. Outside commit hooks, complete checking adds "
                "projection and documentation validation. Environment setup "
                "delegates tool provisioning to Mise and project/workspace "
                "installation to native uv declarations and locks. Python runs "
                "the installed project; no custom Python bootstrap or lock parser "
                "precedes installation."
            ),
            (
                "Consulte `make help` para conhecer os comandos atuais. Agentes "
                "locais executam esses comandos pelo wrapper declarado no seu "
                "ambiente. "
                "A instalação inicial, as receitas internas, os hooks e a CI "
                "continuam diretos. `make setup` instala os locks "
                "congelados e versionados; somente `make upg` resolve atualizações "
                "e escreve locks. Após alterar o código, execute `make gen` para "
                "regenerar arquivos gerenciados e exportações lazy, seguido de "
                "`make lints` e `make tests` incremental. Os hooks de commit e a "
                "CI executam `make check`. Execute `make check-full` e "
                "`make tests-full` apenas por solicitação explícita do operador. Os "
                "dois comandos de verificação fazem geração, reparos e "
                "formatação convergirem localmente antes de verificar a fase "
                "selecionada. As verificações em CI e hooks de commit ocorrem "
                "sem reparos nem publicação. Fora dos hooks de commit, a "
                "verificação completa inclui a validação de projeções e "
                "documentação. O setup delega as ferramentas ao Mise e a "
                "instalação do projeto/workspace às declarações e locks nativos "
                "do uv. Python executa o projeto instalado; nenhum bootstrap Python "
                "ou parser de lock próprio precede a instalação."
            ),
        )
        QUALITY_LINK = (
            (
                "See [`/flext/AGENTS.md`]({agents_link}) for the build, test, "
                "and Python quality gates."
            ),
            (
                "Consulte [`/flext/AGENTS.md`]({agents_link}) para as verificações "
                "de compilação, testes e qualidade de Python."
            ),
        )
        GOVERNANCE = ("Governance Pointer", "Referências de governança")
        ENGINEERING_LAW = ("Engineering law", "Regras de engenharia")
        GOVERNANCE_ADRS = ("Governance + ADRs", "Governança e ADRs")
        SKILLS_INDEX = ("Skills index", "Índice de habilidades")
        ONBOARDING = ("Onboarding", "Integração inicial")
        PORTAL_BODY = (
            (
                "This project portal is generated from `pyproject.toml`, "
                "package exports, and real docstrings."
            ),
            (
                "Este portal do projeto é gerado a partir de `pyproject.toml`, "
                "das exportações do pacote e das docstrings reais."
            ),
        )
        START_HERE = ("Start Here", "Comece aqui")
        GUIDES = ("Guides", "Guias")
        API_REFERENCE = ("API Reference", "Referência da API")
        GENERATED_OVERVIEW = ("Generated API Overview", "Visão geral gerada da API")
        GENERATED_MODULE_INDEX = ("Generated Module Index", "Índice gerado de módulos")
        PUBLIC_SURFACE_SUMMARY = (
            "Public Surface Summary",
            "Resumo da interface pública",
        )
        README_METADATA = (
            (
                "**Version**: `{version}` | **Python**: see `pyproject.toml` "
                "`requires-python` | **Project class**: `{project_class}`"
            ),
            (
                "**Versão**: `{version}` | **Python**: consulte `requires-python` "
                "em `pyproject.toml` | **Classe do projeto**: `{project_class}`"
            ),
        )
        ALPHA_NOTE = (
            (
                "> **Alpha (0.12.0).** This package is alpha quality. Every "
                "package in the workspace must be re-checked and re-validated "
                "at 0.12.0 before any promotion beyond alpha; treat interfaces "
                "as unstable."
            ),
            (
                "> **Alfa (0.12.0).** Este pacote está em estágio alfa. Cada "
                "pacote do workspace deve ser verificado e validado novamente "
                "na versão 0.12.0 antes de qualquer promoção além de alfa; "
                "considere as interfaces instáveis."
            ),
        )
        PURPOSE = ("Purpose", "Finalidade")
        MODULE_MAP = ("Module Map", "Mapa de módulos")
        OPERATION_FLOW = ("Operation Flow", "Fluxo de operação")
        PUBLIC_SURFACE_LINK = (
            (
                "- Public surface: see [`docs/index.md`](docs/index.md) and "
                "[`docs/api-reference/README.md`](docs/api-reference/README.md)."
            ),
            (
                "- Interface pública: consulte [`docs/index.md`](docs/index.md) e "
                "[`docs/api-reference/README.md`](docs/api-reference/README.md)."
            ),
        )
        GENERATED_MODULE_LINK = (
            (
                "- Generated module overview: "
                "[`docs/api-reference/generated/overview.md`]"
                "(docs/api-reference/generated/overview.md)."
            ),
            (
                "- Visão geral gerada dos módulos: "
                "[`docs/api-reference/generated/overview.md`]"
                "(docs/api-reference/generated/overview.md)."
            ),
        )
        SETTINGS_PREFIX = (
            (
                "- Settings env prefix: see project `pyproject.toml` "
                "`[tool.flext]` and `FlextSettings` ConfigDict."
            ),
            (
                "- Prefixo das variáveis de ambiente: consulte `[tool.flext]` no "
                "`pyproject.toml` do projeto e o ConfigDict de `FlextSettings`."
            ),
        )
        INTEGRATION_POINTS = ("Integration Points", "Pontos de integração")
        PARENT_CHAIN = (
            (
                "- Parent FLEXT chain: read this project's `pyproject.toml` "
                "`dependencies` array filtered by `flext-*`. The FLEXT cascade "
                "is encoded in the inheritance lists of the facade classes "
                "listed under Module Map above."
            ),
            (
                "- Cadeia de dependências FLEXT: leia a lista `dependencies` do "
                "`pyproject.toml` deste projeto, filtrando por `flext-*`. A cascata "
                "FLEXT está codificada nas listas de herança das classes de "
                "fachada relacionadas no Mapa de módulos acima."
            ),
        )
        PUBLIC_EXTENSIONS = (
            "- Public extensions exposed by this project: {facades}.",
            "- Extensões públicas expostas por este projeto: {facades}.",
        )
        LIBRARY_BOUNDARIES = (
            (
                "- Library abstraction boundaries: see the project `AGENTS.md` "
                "and the referenced parent architecture rules."
            ),
            (
                "- Limites de abstração da biblioteca: consulte o `AGENTS.md` do "
                "projeto e as regras de arquitetura do proprietário referenciadas "
                "nele."
            ),
        )
        FULL_PORTAL = (
            "- Full project portal: [`docs/index.md`](docs/index.md).",
            "- Portal completo do projeto: [`docs/index.md`](docs/index.md).",
        )
        GUIDES_BODY = (
            (
                "Curated operational guides live here. Keep API behavior in "
                "generated reference pages sourced from code and docstrings."
            ),
            (
                "Os guias operacionais mantidos ficam aqui. Mantenha o "
                "comportamento da API nas páginas de referência geradas a partir "
                "do código e das docstrings."
            ),
        )
        BACK_TO_DOCS = ("Back to project docs", "Voltar à documentação do projeto")
        API_BODY = (
            "This section is generated from public exports and real docstrings.",
            (
                "Esta seção é gerada a partir das exportações públicas e das "
                "docstrings reais."
            ),
        )
        SOURCE_OF_TRUTH = ("Source of Truth", "Fonte de verdade")
        METADATA = ("metadata", "metadados")
        EXPORTS = ("exports", "exportações")
        MODULE_DOCSTRINGS = ("Module docstrings", "Docstrings dos módulos")
        CLASS_DOCSTRINGS = (
            "Class and function docstrings",
            "Docstrings das classes e funções",
        )
        GENERATED_PAGES = ("Generated Pages", "Páginas geradas")
        OVERVIEW = ("Overview", "Visão geral")
        PUBLIC_API = ("Public API", "API pública")
        MODULE_INDEX = ("Module Index", "Índice de módulos")
        SURFACE_SUMMARY = ("Surface Summary", "Resumo da interface")
        PRIMARY_FACADES = ("Primary facades", "Fachadas principais")
        GENERATED_MODULE_PAGES = (
            "Generated module pages",
            "Páginas de módulos geradas",
        )
        BACK_LINK = (
            "Back to [project docs](../index.md).",
            "Voltar à [documentação do projeto](../index.md).",
        )
        API_OVERVIEW = ("API Overview", "Visão geral da API")
        DOC_SUMMARY = ("Doc summary", "Resumo da documentação")
        CLASSIFIERS = ("Classifiers", "Classificadores")
        KEYWORDS = ("Keywords", "Palavras-chave")
        MAIN_FACADES = ("Main facades", "Fachadas principais")
        ALIAS_EXPORTS = ("Alias exports", "Exportações de aliases")
        PUBLIC_SYMBOL_EXPORTS = (
            "Public symbol exports",
            "Exportações de símbolos públicos",
        )
        MODULE_SHORTCUTS = (
            "Exported module shortcuts",
            "Atalhos de módulos exportados",
        )
        NEXT_PAGES = ("Next Pages", "Próximas páginas")
        MODULES_BODY = (
            "These pages are generated from public modules and their docstrings.",
            (
                "Estas páginas são geradas a partir dos módulos públicos e de "
                "suas docstrings."
            ),
        )
        NO_MODULES = (
            "_No public modules discovered._",
            "_Nenhum módulo público encontrado._",
        )
        NO_PUBLIC_API = (
            "_No package here: the API is the consumed distribution's._",
            "_Sem pacote próprio: a API é a da distribuição consumida._",
        )
        DARK_MODE = ("Switch to dark mode", "Alternar para o modo escuro")
        LIGHT_MODE = ("Switch to light mode", "Alternar para o modo claro")
        ROOT_SITE_DESCRIPTION = (
            "Workspace documentation generated from code and curated root docs",
            (
                "Documentação do workspace gerada a partir do código e da "
                "documentação mantida na raiz"
            ),
        )
        PROJECT_SITE_DESCRIPTION = (
            "Generated documentation for",
            "Documentação gerada de",
        )

        def localized(self, language: t.Infra.DocumentationLanguage) -> str:
            """Return one message in the supported presentation language.

            Returns:
                The selected immutable message.

            """
            return self.value[1 if language == "pt-BR" else 0]

    DOCS_ENGINE_MODULE: ClassVar[str] = "properdocs"
    "Docs engine run as ``python -m``; its CLI installs the MkDocs plugin alias."
    DOCS_GIT_MINIMUM_VERSION: ClassVar[str] = "2.51.0"
    (
        "Oldest Git whose negative-only ``--diff-filter`` selects commits "
        "(Git 2.51.0 release notes, jk/all-negative-diff-filter-fix). The "
        "revision-date plugin reads page history with ``--diff-filter=r``; an "
        "older Git returns no history and the strict build aborts."
    )
    DOCS_CURATED_PROJECT_CLASS: ClassVar[str] = "curated"
    DOCS_OUTPUT_LOCK_FILENAME: ClassVar[str] = "docs-output.lock"
    DEFAULT_DOCS_OUTPUT_DIR: ClassVar[str] = ".reports/docs"
    "Rooted exclusions: the project README mirror and the curated API mirror."
    # Registered docs CLI action names; make.docs.actions must stay inside this
    # surface so the generated Makefile loop can never dispatch a missing verb.
    DOCS_ACTION_IDS: ClassVar[frozenset[str]] = frozenset({
        "audit",
        "build",
        "collect",
        "fix",
        "fmt",
        "generate",
        "serve",
        "validate",
    })
    DOCS_CONFIG_FILENAME: ClassVar[str] = "docs_config.json"
    # Structured docs reports: the report files the docs phases publish,
    # and the only ones generated CI dumps and uploads.
    DOCS_AUDIT_SUMMARY_FILENAME: ClassVar[str] = "audit-summary.json"
    DOCS_AUDIT_REPORT_FILENAME: ClassVar[str] = "audit-report.md"
    DOCS_VALIDATE_SUMMARY_FILENAME: ClassVar[str] = "validate-summary.json"
    DOCS_VALIDATE_REPORT_FILENAME: ClassVar[str] = "validate-report.md"
    DOCS_BUILD_SUMMARY_FILENAME: ClassVar[str] = "build-summary.json"
    DOCS_BUILD_REPORT_FILENAME: ClassVar[str] = "build-report.md"
    DOCS_STRUCTURED_REPORT_FILENAMES: ClassVar[tuple[str, ...]] = (
        DOCS_AUDIT_SUMMARY_FILENAME,
        DOCS_AUDIT_REPORT_FILENAME,
        DOCS_VALIDATE_SUMMARY_FILENAME,
        DOCS_VALIDATE_REPORT_FILENAME,
        DOCS_BUILD_SUMMARY_FILENAME,
        DOCS_BUILD_REPORT_FILENAME,
    )
    DOCS_INSECURE_WEB_SCHEME: ClassVar[str] = "http"
    DOCS_SECURE_WEB_SCHEME: ClassVar[str] = "https"
    # A generated document may point outward, never carry a payload: a `data:`
    # target embeds its content in the link and can execute in a rendered page,
    # which is why the sanitizer has always stripped it. Declaring it here as a
    # preserved scheme made the catalog disagree with the only consumer.
    DOCS_EXTERNAL_SCHEMES: ClassVar[frozenset[str]] = frozenset({
        DOCS_SECURE_WEB_SCHEME,
        "mailto",
        "tel",
    })
    DOCS_FRAGMENT_PREFIX: ClassVar[str] = "#"
    DOCS_PROJECTION_MARKER: ClassVar[str] = (
        "<!-- AUTO-GENERATED FILE — regenerate through `make check` "
        "from the workspace root. -->"
    )
    "First line of a member guide projected from the workspace source."
    DOCS_PROJECTION_DIGEST_PREFIX: ClassVar[str] = "<!-- Projection digest: sha256:"
    "Third line of a member guide: the digest of its bytes without this line."
    DOCS_PROJECTION_DIGEST_SUFFIX: ClassVar[str] = "; a hand edit fails make check. -->"
    PYTHON_FENCE_RUFF_EXTEND_IGNORE: ClassVar[Sequence[str]] = (
        # A documentation example's lines are its content: an import-only block
        # shows the API to use or avoid, a repeated name contrasts good and bad.
        # The fence fixer never deletes, merges or reorders example code
        # (flext-s2ugf.3.13, flext-core clean-architecture and contributing).
        "unused-import",
        "redefined-while-unused",
        "unused-variable",
        "commented-out-code",
        "unnecessary-placeholder",
        "unsorted-imports",
        "single-line-implicit-string-concatenation",
        "undocumented-public-module",
        "undocumented-public-function",
        "undocumented-public-class",
        "undocumented-public-method",
        "undocumented-public-init",
        "missing-copyright-notice",
        "implicit-namespace-package",
        "shebang-not-executable",
        "print",
        "assert",
        "boolean-positional-value-in-call",
        "no-self-use",
        "pytest-assert-in-except",
        "magic-value-comparison",
        "docstring-missing-returns",
        "docstring-missing-exception",
    )
    """Only module-header (docstring, copyright notice) and package rules are
    inapplicable to a standalone Markdown fence, which is not a module file;
    a fence is materialized as one non-executable temporary file for the
    native batch, so a shebang in its content has no executable-file contract;
    the pydocstyle public-surface family is inapplicable for the same reason
    (the surrounding prose is the fence's documentation), as is the
    docstring-completeness contract (example helpers keep their one-line
    docstrings; full Args/Returns sections are authored-source law),
    ``print`` is the fence demonstrating its output, ``assert`` and the
    pytest-idiom rules are the test-idiom contract of executable fences,
    which the pytest markdown-docs plugin runs as tests during ``make tests``
    (the fleet's justified per-rule S101/PT test-idiom exception) — fences
    teaching exception semantics show real ``except`` blocks, the
    boolean-trap call-site rule is inapplicable because a fence must
    faithfully demonstrate the owning API's declared call signature;
    ``no-self-use`` is inapplicable for the same reason on adapter fences,
    where ``self`` is the port protocol's interface contract rather than an
    unused receiver, and magic-value-comparison is inapplicable because a
    fence's concrete
    literals are narrative data illustrating one scenario, never
    config-owned values. Example lines are content: unused and redefined
    imports or variables, commented-out code, placeholders, import order and
    implicit string concatenation are not reported or fixed in a fence, so the
    fixer never deletes, merges or reorders example code (flext-s2ugf.3.13).
    Every other name, behavior, type and security rule remains active and
    requires correction in the authored source."""
    MACHINE_PATH_RE: ClassVar[t.RegexPattern] = re.compile(
        r"(?<![\w./-])/(?:home|Users)/(?P<user>[A-Za-z0-9_.-]+)(?=/|\b)",
    )
    """Regex matching a per-user absolute root (``/home/<user>``, ``/Users/<user>``)."""
    # NOTE: MACHINE_PATH_CONTAINER_USERS was removed: container/CI home
    # identities are declared documentation-audit contract
    # (config/codegen.yaml repository.docs_audit.container_home_identities,
    # rendered into docs_config.json and validated by DocsAuditPolicySpec),
    # and the detector flags per-user absolute paths outside the checkout
    # root instead of allowlisting names.
    DOCS_GITHUB_BLOB_TREE_RE: ClassVar[t.RegexPattern] = re.compile(
        r"^https://github\.com/"
        r"(?P<org>[^/]+)/(?P<repo>[^/]+)/"
        r"(?P<kind>blob|tree)/"
        r"(?P<refpath>[^/?#]+/[^?#]*)"
        r"(?P<suffix>[?#].*)?$",
    )
    """Match a github.com blob/tree documentation URL by its named parts.

    ``refpath`` is the whole ``<ref>/<path>`` remainder: Git refs may contain
    ``/``, so the ref/path boundary is only decidable against the governed
    branch a consumer knows. ``suffix`` keeps a ``?query`` or ``#fragment``
    (for example ``#L10``) out of the filesystem path.
    """
    DOCS_ARTIFACT_MODE: ClassVar[Literal[0o644]] = 0o644
    """File mode every rendered documentation artifact is published with."""
    DOCS_OWNED_HEADER_LINES: ClassVar[int] = 2
    """Lines an owned member guide carries before its body: marker + source."""
    DOCS_BARE_NOTEST_TOKENS: ClassVar[int] = 2
    """Token count of a bare ``<lang> notest`` fence info string."""
    DOCS_NOTEST_ATTR_INFO_FORMAT: ClassVar[str] = "{{.{} .notest}}"
    """``attr_list`` fence info that superfences renders and the code gates skip."""
    DOCS_INLINE_COMMAND_DIRECTIVE_RE: ClassVar[t.RegexPattern] = re.compile(
        r"\b(?:run|execute|invoke|try|use)(?:\s+the\s+command)?\s*$",
        re.IGNORECASE,
    )
    """Recognize an instruction preceding a shell command in inline code."""
    STRING_LITERAL_RE: ClassVar[t.RegexPattern] = re.compile(
        r"""["']([a-zA-Z0-9_\.]+)["']""",
    )
    """Match quoted string literals, capturing the content."""

    DOCS_MAKE_COMMAND_RE: ClassVar[t.RegexPattern] = re.compile(
        r"^\s*(?:\$\s*)?make\s+(?P<verb>[a-z][a-z0-9_-]*)(?P<args>.*)$",
        re.IGNORECASE,
    )
    """Match an executable Make command and capture its verb and arguments."""
    DOCS_SHELL_FENCE_LANGUAGES: ClassVar[frozenset[str]] = frozenset({
        "",
        "bash",
        "console",
        "fish",
        "sh",
        "shell",
        "zsh",
    })
    """Markdown fence languages whose lines are executable shell commands."""
    DOCS_APPLY_RE: ClassVar[t.RegexPattern] = re.compile(r"\bAPPLY\s*=")
    """Reject the removed mutation selector for every supplied value."""
    DOCS_COMMAND_CONTRACT_DIRNAMES: ClassVar[frozenset[str]] = frozenset({
        "guides",
        "standards",
    })
    """Live documentation trees governed by the command contract."""
    DOCS_RAW_PYTEST_COMMAND_RE: ClassVar[t.RegexPattern] = re.compile(
        r"^\s*(?:\$\s*)?(?:(?:[A-Za-z_][A-Za-z0-9_]*=\S+)\s+)*"
        r"(?:(?:uv|poetry|pdm)\s+run\s+|"
        r"python(?:3(?:\.\d+)?)?\s+-m\s+)?pytest(?:\s|$)",
        re.IGNORECASE,
    )
    """Match direct pytest execution that bypasses the root Testmon verb."""
    DOCS_RAW_TOOL_COMMAND_RE: ClassVar[t.RegexPattern] = re.compile(
        r"^\s*(?:\$\s*)?(?:(?:[A-Za-z_][A-Za-z0-9_]*=\S+)\s+)*"
        r"(?:(?:ruff|pyrefly|mkdocs|properdocs|uv|poetry|pdm|tox|nox|pre-commit)(?=\s|$)|"
        r"python(?:3(?:\.\d+)?)?(?:\s+-m|\s+[^\s]+\.py\b))",
        re.IGNORECASE,
    )
    """Match tool and script commands that bypass the root Make dispatcher."""
    ISO_DATE_STRING_LENGTH: ClassVar[int] = 10
    """Length of an ISO date string ``YYYY-MM-DD``."""
    DOCS_TEST_DOUBLE_CODE_RE: ClassVar[t.RegexPattern] = re.compile(
        r"(?:from\s+unittest(?:\.mock)?\s+import|import\s+unittest\.mock|"
        r"(?:^|\W)(?:MagicMock|Mock|patch)\s*\(|mock\.patch\s*\(|"
        r"monkeypatch\.[A-Za-z_]|class\s+(?:Fake|Stub)[A-Za-z0-9_]*|"
        r"(?:^|\W)(?:fake|stub)_[A-Za-z0-9_]+)",
        re.IGNORECASE,
    )
    """Match test-double construction inside executable Python examples."""
    DOCS_TEST_DOUBLE_HEADING_RE: ClassVar[t.RegexPattern] = re.compile(
        r"^\s*#{1,6}\s+.*\b(?:mock(?:ing|s)?|fake(?:s)?|stub(?:bing|s)?|"
        r"patch(?:ing)?)\b",
        re.IGNORECASE,
    )
    """Match headings that introduce test-double guidance."""


__all__: list[str] = ["FlextInfraConstantsDocs"]
