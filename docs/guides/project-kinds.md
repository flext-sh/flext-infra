# Project kinds

<!-- Revision 2026-11-28.1; Marlon Costa <marlon.costa@datacosmos.com.br>; Datacosmos. -->
<!-- Revision 2026-11-29.3; Marlon Costa <marlon.costa@datacosmos.com.br>; Datacosmos: explicit curated documentation scopes. -->
<!-- Revision 2026-11-29.4; Marlon Costa <marlon.costa@datacosmos.com.br>; Datacosmos: named complete validation on demand. -->
<!-- Revision 2026-12-13.1; Marlon Costa <marlon.costa@datacosmos.com.br>; Datacosmos: planned auxiliary facade bootstrap. -->

<!-- TOC START -->

- [Consumer repositories](#consumer-repositories)
  - [What it may contain](#what-it-may-contain)
  - [Declaration](#declaration)
  - [What is generated](#what-is-generated)
  - [Gates](#gates)
  - [Bootstrap](#bootstrap)
  - [Adding a dependency](#adding-a-dependency)
- [Explicit curated documentation sites](#explicit-curated-documentation-sites)

<!-- TOC END -->

The FLEXT toolchain governs a repository by its kind. Generation, the gates and the Make
verbs follow it. A project declaration that omits `package_name` derives the `consumer`
kind; every other kind owns its package.

| Kind               | Owns a `src` package | Use it for                                                |
| ------------------ | -------------------- | --------------------------------------------------------- |
| `internal_flext`   | yes                  | A FLEXT library, service or application (the default).    |
| `consumer`         | no                   | A deployment or client repository over a pinned engine.   |
| `internal`         | yes                  | A first-party repository outside the FLEXT facade family. |
| `third_party_fork` | external             | A fork that keeps its upstream contracts.                 |

## Consumer repositories

A `consumer` repository has no code of its own. It pins the distribution it consumes,
which provides the CLI and the public API, and carries only configuration,
documentation and tests that exercise that distribution. A client incident repository
that runs an engine against the client's databases is the model case.

Use `consumer` when every behavior lives in the consumed distribution. A repository that
owns Python modules under `src/` needs a package declaration and the corresponding
detected governance kind: a consumer rejects an authored `src` tree when scaffolded.

### What it may contain

- `config/` for the declaration, the tooling overlay and the consumed engine's inputs.
- `docs/` for authored documentation; the generated portal and guides index are added.
- `tests/` for pytest suites over the installed distribution's public API, with the
  FLEXT test conventions: one test class per module and imports through the generated
  `tests` namespace.
- `scripts/` for thin command surfaces declared as Make verbs.

### Declaration

The consumed distribution is a runtime requirement of the declaration. A private source
is pinned by commit, so the lock and every checkout resolve the same engine. The
`project` block declares no `package_name`: that omission is what makes the repository a
consumer. `upstream` names the import package whose public facades (`c`, `m`, `p`, `t`,
`u`) the test facades compose.

```yaml
Infra:
  codegen:
    repository:
      project:
        class_stem: ClientIncident
        namespace: ClientIncident
        constant_name: client-incident
        namespace_attribute: incident
        alias: incident
        environment_prefix: CLIENT_INCIDENT_
        description: Client incident repository over an upstream engine
        license: MIT
        author_name: Author Name
        author_email: author@example.com
        upstream: example_engine
        flext_source: flext-infra @ git+https://github.com/flext-sh/flext-infra.git@0.12.0-dev
        runtime_dependency_overlay:
        - example-engine @ git+ssh://git@github.com/example/example-engine.git@<commit-sha>
        namespace_scan_dirs: []
        homepage: https://github.com/example/client-incident
        documentation: https://github.com/example/client-incident/blob/main/README.md
        repository_root_rel: .
        year: 2026
      integration:
        provider: example
        branch: main
      namespace_scan_dirs: [tests]
```

The declaration is validated once: a consumer declares its `project`, and ships no
package, module, data or console script. Every other kind declares its `package_name`.

### What is generated

Local `make check` projects the same governed surface as for any project, without the package
parts:

- `pyproject.toml` is an unpackaged uv project: no `[build-system]`, no Hatch targets,
  `[tool.uv] package = false`, and the consumed distribution under `dependencies`. uv
  locks it as a virtual project and installs the dependency with its console scripts,
  so the engine's CLI is on the project's `.venv/bin`.
- `Makefile`, `.mise.toml`, `.gitignore`, `.envrc`, CI workflows, the README and the
  documentation portal. The README and portal omit the module map and the public
  surface, which a repository without a package does not have.
- `tests/__init__.py`, the generated `tests` namespace.
- Nothing under `src/`: the scaffold seeds no package family and no `_config.py`,
  `_settings.py` or protocol model projection.

### Gates

Each gate selects applicability from the repository's own facts. Local
`make check-full` selects the complete active inventory on demand or when the
active acceptance requires it; bare `make check` selects primary admission.
Applicable gates include lint, format,
Pyrefly type checking, security, markdown, duplication, layout, direnv, the lock
and environment proofs and the codemod catalog over the repository's declared
surfaces. Two gates are not applicable because they judge a
package's own source: the fresh-process import gate imports the checkout's package, and
the dependency scan compares the imports of production source with the declaration. A
consumer owns neither; its tests prove the consumed distribution is importable and
usable.

### Bootstrap

A new consumer starts from its declaration, its documentation and its tests.
Prepare its Git checkout and complete the cold bootstrap through `make setup`
using the [recovery runbook](recovery.md#broken-bootstrap-the-checkouts-makefile-misbehaves).
Once the consumed distribution is installed, seed the test facades. Local agents run
these verbs through the command wrapper their environment declares.

```bash
flext-infra codegen scaffold --repository-root .
make check
make tests
```

Request `make check-full` and `make tests-full` separately when complete
qualification is requested or required by the active acceptance.

When scaffold artifacts already declare an auxiliary root such as `tests`,
composition admits that root from the candidate plan before its directory exists.
It uses the existing templates and MRO, with no manual directory-creation pass.
The generated public consumer must collect and execute its cases, and repeated
generation must reach a fixed point. The
[testing standard](https://github.com/flext-sh/flext/blob/0.12.0-dev/docs/standards/testing.md#test-facade-mro)
owns the public boundary; a scaffold file alone is not execution evidence.

`codegen init` runs before the consumed distribution is installed, so it does not seed
test facades: those compose the distribution's facades and are seeded by
`codegen scaffold` once `make setup` installed it. If authored sources need semantic
migration, select the applicable rules or laws through `make mod` before checking;
the [Make command guide](make-commands.md) owns that selection contract.

### Adding a dependency

Declare the new requirement in the repository declaration and run `make upg`. It
resolves the new requirement into the locks; `make upg` is the only verb that writes
locks or moves a pin. It ends with the frozen installation.

## Explicit curated documentation sites

A repository can own a MkDocs site without being a Python project or a FLEXT
`consumer`. A Node frontend with an authored `package.json`, `mkdocs.yml` and
documentation is one such repository. Keep those sources and its existing
`flext-managed` selection; a documentation check does not enroll it in code generation
or create a `pyproject.toml`.

The public docs services admit that site only through an explicit relative path in
`projects`, such as `.` for the current repository. The CLI exposes the same selector
as `--projects .`. Names discovered from governed project metadata retain their
existing meaning. Automatic workspace discovery does not add curated sites.

The selected physical path owns the scope identity and reports. `.` and `./` resolve
to one scope named `.`, without a second aggregate-root report for the same site.
An explicit member path keeps that relative path as its scope name. A present broken
`pyproject.toml` remains an error; it is never replaced with a curated-site fallback.
Configuration files and selected directories must be physical, without symbolic-link
aliases. The builder's existing primary `mkdocs.yml` and optional product `mkdocs.yaml`
configurations remain the supported inputs.

`audit` retains all selected content checks and their failures. `build` runs the native
ProperDocs strict build. For an explicitly selected curated site, `validate` delegates
its configuration, navigation and document validation to that same strict engine,
rather than requiring the generated Python API tree. It writes only the native
derived site under `.reports/docs/site` (or `site-product` for the product configuration)
and the existing validation reports. README, navigation, site configuration and
authored document bytes are preserved. A native configuration error, warning or missing
navigation target remains a failed validation.

The native docs owner authenticates lexical report and site directories before
materialization or the engine's clean operation. It retains the original ancestry and
creation receipts, verifies them after a successful operation, and refuses live or
dangling symbolic-link aliases. JSON and Markdown report publication failures also
remain failures. The per-project docs-output lock coordinates only documentation
writers; the existing short Git mutation lease remains independent. This cooperative
contract does not claim compare-and-swap against writers that ignore that lock.

Lock metadata remains in the native Git directory or, for a file scope without Git,
in the repository's `.state` directory. The parent chain receives a physical preflight;
that plan validates the observed path and is not a creation receipt. The existing SDK
`file_changes_lock` factory owns creation of a missing metadata parent before lock
acquisition. This native bootstrap is not the guarded output transaction: the original
plans and creation receipts above apply to report and site directories while the docs
lock is held. A file scope does not need a Git repository initialized for documentation.

This admission does not apply to `generate`: a curated site without governed project
metadata fails before source publication. Governed Python projects, package-less
consumers and aggregate workspace roots retain their existing structural contracts.
Run the project's declared Make gates in its installed runtime; this scope contract
does not install the provider, select a new toolchain or restore the retired `basemk`
command.
