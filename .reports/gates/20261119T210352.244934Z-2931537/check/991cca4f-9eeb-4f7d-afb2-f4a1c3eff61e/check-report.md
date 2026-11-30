# Workspace Check Report

Generated: 2026-11-19 21:04:32 UTC
Check phase: primary
Execution: COMPLETE
Projects reached: 1/1

## Summary

| Project | Status | Findings |
| --- |---:|---:|
| flext-7hcvh | FAIL | 16 |

## Details

### flext-7hcvh
Root: `/home/marlonsc/flext/worktrees/flext-7hcvh`
- lint: PASS (0 issues)
  - Native output receipt: [lint.raw.log](file:///home/marlonsc/flext/worktrees/flext-7hcvh/.reports/gates/20261119T210352.244934Z-2931537/check/991cca4f-9eeb-4f7d-afb2-f4a1c3eff61e/flext-7hcvh/lint.raw.log)
- pyrefly: FAIL (16 issues)
  - conftest.py:16:1 [missing-import] Cannot find module `flext_tests`
  Looked in these locations (from config in `/home/marlonsc/flext/worktrees/flext-7hcvh/pyproject.toml`):
  Search path (from config file): ["/home/marlonsc/flext/worktrees/flext-7hcvh/src", "/home/marlonsc/flext/worktrees/flext-7hcvh"]
  Import root (inferred from project layout): "/home/marlonsc/flext/worktrees/flext-7hcvh/src"
  Site packages path queried from interpreter: ["/home/marlonsc/flext/worktrees/flext-7hcvh/.venv/lib/python3.13/site-packages", "/home/marlonsc/flext/worktrees/flext-7hcvh/src"]
  - tests/__init__.py:15:5 [missing-import] Cannot find module `flext_tests`
  Looked in these locations (from config in `/home/marlonsc/flext/worktrees/flext-7hcvh/pyproject.toml`):
  Search path (from config file): ["/home/marlonsc/flext/worktrees/flext-7hcvh/src", "/home/marlonsc/flext/worktrees/flext-7hcvh"]
  Import root (inferred from project layout): "/home/marlonsc/flext/worktrees/flext-7hcvh/src"
  Site packages path queried from interpreter: ["/home/marlonsc/flext/worktrees/flext-7hcvh/.venv/lib/python3.13/site-packages", "/home/marlonsc/flext/worktrees/flext-7hcvh/src"]
  - tests/base.py:9:1 [missing-import] Cannot find module `flext_tests`
  Looked in these locations (from config in `/home/marlonsc/flext/worktrees/flext-7hcvh/pyproject.toml`):
  Search path (from config file): ["/home/marlonsc/flext/worktrees/flext-7hcvh/src", "/home/marlonsc/flext/worktrees/flext-7hcvh"]
  Import root (inferred from project layout): "/home/marlonsc/flext/worktrees/flext-7hcvh/src"
  Site packages path queried from interpreter: ["/home/marlonsc/flext/worktrees/flext-7hcvh/.venv/lib/python3.13/site-packages", "/home/marlonsc/flext/worktrees/flext-7hcvh/src"]
  - tests/constants.py:21:1 [missing-import] Cannot find module `flext_tests`
  Looked in these locations (from config in `/home/marlonsc/flext/worktrees/flext-7hcvh/pyproject.toml`):
  Search path (from config file): ["/home/marlonsc/flext/worktrees/flext-7hcvh/src", "/home/marlonsc/flext/worktrees/flext-7hcvh"]
  Import root (inferred from project layout): "/home/marlonsc/flext/worktrees/flext-7hcvh/src"
  Site packages path queried from interpreter: ["/home/marlonsc/flext/worktrees/flext-7hcvh/.venv/lib/python3.13/site-packages", "/home/marlonsc/flext/worktrees/flext-7hcvh/src"]
  - tests/models.py:13:1 [missing-import] Cannot find module `flext_tests`
  Looked in these locations (from config in `/home/marlonsc/flext/worktrees/flext-7hcvh/pyproject.toml`):
  Search path (from config file): ["/home/marlonsc/flext/worktrees/flext-7hcvh/src", "/home/marlonsc/flext/worktrees/flext-7hcvh"]
  Import root (inferred from project layout): "/home/marlonsc/flext/worktrees/flext-7hcvh/src"
  Site packages path queried from interpreter: ["/home/marlonsc/flext/worktrees/flext-7hcvh/.venv/lib/python3.13/site-packages", "/home/marlonsc/flext/worktrees/flext-7hcvh/src"]
  - tests/protocols.py:16:1 [missing-import] Cannot find module `flext_tests`
  Looked in these locations (from config in `/home/marlonsc/flext/worktrees/flext-7hcvh/pyproject.toml`):
  Search path (from config file): ["/home/marlonsc/flext/worktrees/flext-7hcvh/src", "/home/marlonsc/flext/worktrees/flext-7hcvh"]
  Import root (inferred from project layout): "/home/marlonsc/flext/worktrees/flext-7hcvh/src"
  Site packages path queried from interpreter: ["/home/marlonsc/flext/worktrees/flext-7hcvh/.venv/lib/python3.13/site-packages", "/home/marlonsc/flext/worktrees/flext-7hcvh/src"]
  - tests/typings.py:15:1 [missing-import] Cannot find module `flext_tests`
  Looked in these locations (from config in `/home/marlonsc/flext/worktrees/flext-7hcvh/pyproject.toml`):
  Search path (from config file): ["/home/marlonsc/flext/worktrees/flext-7hcvh/src", "/home/marlonsc/flext/worktrees/flext-7hcvh"]
  Import root (inferred from project layout): "/home/marlonsc/flext/worktrees/flext-7hcvh/src"
  Site packages path queried from interpreter: ["/home/marlonsc/flext/worktrees/flext-7hcvh/.venv/lib/python3.13/site-packages", "/home/marlonsc/flext/worktrees/flext-7hcvh/src"]
  - tests/unit/codemod/test_declaration_relocation.py:13:8 [missing-import] Cannot find module `flext_tests`
  Looked in these locations (from config in `/home/marlonsc/flext/worktrees/flext-7hcvh/pyproject.toml`):
  Search path (from config file): ["/home/marlonsc/flext/worktrees/flext-7hcvh/src", "/home/marlonsc/flext/worktrees/flext-7hcvh"]
  Import root (inferred from project layout): "/home/marlonsc/flext/worktrees/flext-7hcvh/src"
  Site packages path queried from interpreter: ["/home/marlonsc/flext/worktrees/flext-7hcvh/.venv/lib/python3.13/site-packages", "/home/marlonsc/flext/worktrees/flext-7hcvh/src"]
  - tests/unit/docs/presentation_workflow_tests.py:58:30 [bad-return] Function declared to return `Never` but is missing an explicit `return`
  - tests/unit/github/gate_attestation_tests.py:371:60 [unbound-name] `payload` may be uninitialized
  - tests/unit/test_cli_repository_root_contract.py:82:18 [missing-attribute] Object of class `ResultCommandRoute` has no attribute `resolved_model_cls`
  - tests/unit/test_infra_rope_runtime_pymodule.py:409:46 [no-matching-overload] No matching overload found for function `flext_infra._utilities._rope.pymodule.FlextInfraUtilitiesRopeCorePyModule.resolve_pymodule` called with arguments: (FlextInfraProtocolsWorkspaceSnapshot.RopeProject, FlextInfraProtocolsWorkspaceSnapshot.RopeResource | None)
  Possible overloads:
    (rope_project: FlextInfraProtocolsWorkspaceSnapshot.RopeProject, resource: FlextInfraProtocolsWorkspaceSnapshot.RopeFile) -> FlextInfraProtocolsRopeRuntime.RopeSourceModule [closest match]
    (rope_project: FlextInfraProtocolsWorkspaceSnapshot.RopeProject, resource: FlextInfraProtocolsWorkspaceSnapshot.RopeResource) -> FlextInfraProtocolsRopeRuntime.RopeParsedModule
  Argument `FlextInfraProtocolsWorkspaceSnapshot.RopeResource | None` is not assignable to parameter `resource` with type `FlextInfraProtocolsWorkspaceSnapshot.RopeFile` in function `flext_infra._utilities._rope.pymodule.FlextInfraUtilitiesRopeCorePyModule.resolve_pymodule`
  - tests/unit/test_infra_rope_runtime_pymodule.py:416:65 [bad-argument-type] Argument `FlextInfraProtocolsWorkspaceSnapshot.RopeResource | None` is not assignable to parameter `resource` with type `FlextInfraProtocolsWorkspaceSnapshot.RopeResource` in function `flext_infra._utilities._rope.pymodule.FlextInfraUtilitiesRopeCorePyModule.resolve_module_imports`
  Protocol `RopeResource` requires attribute `is_folder`
  The declared type does not allow `None`. Consider narrowing the value with an `is not None` check.
  - tests/unit/test_infra_rope_runtime_pymodule.py:446:46 [no-matching-overload] No matching overload found for function `flext_infra._utilities._rope.pymodule.FlextInfraUtilitiesRopeCorePyModule.resolve_pymodule` called with arguments: (FlextInfraProtocolsWorkspaceSnapshot.RopeProject, FlextInfraProtocolsWorkspaceSnapshot.RopeResource | None)
  Possible overloads:
    (rope_project: FlextInfraProtocolsWorkspaceSnapshot.RopeProject, resource: FlextInfraProtocolsWorkspaceSnapshot.RopeFile) -> FlextInfraProtocolsRopeRuntime.RopeSourceModule [closest match]
    (rope_project: FlextInfraProtocolsWorkspaceSnapshot.RopeProject, resource: FlextInfraProtocolsWorkspaceSnapshot.RopeResource) -> FlextInfraProtocolsRopeRuntime.RopeParsedModule
  Argument `FlextInfraProtocolsWorkspaceSnapshot.RopeResource | None` is not assignable to parameter `resource` with type `FlextInfraProtocolsWorkspaceSnapshot.RopeFile` in function `flext_infra._utilities._rope.pymodule.FlextInfraUtilitiesRopeCorePyModule.resolve_pymodule`
  - tests/unit/test_pytest_project_context.py:11:1 [missing-import] Cannot find module `flext_tests`
  Looked in these locations (from config in `/home/marlonsc/flext/worktrees/flext-7hcvh/pyproject.toml`):
  Search path (from config file): ["/home/marlonsc/flext/worktrees/flext-7hcvh/src", "/home/marlonsc/flext/worktrees/flext-7hcvh"]
  Import root (inferred from project layout): "/home/marlonsc/flext/worktrees/flext-7hcvh/src"
  Site packages path queried from interpreter: ["/home/marlonsc/flext/worktrees/flext-7hcvh/.venv/lib/python3.13/site-packages", "/home/marlonsc/flext/worktrees/flext-7hcvh/src"]
  - tests/utilities.py:16:1 [missing-import] Cannot find module `flext_tests`
  Looked in these locations (from config in `/home/marlonsc/flext/worktrees/flext-7hcvh/pyproject.toml`):
  Search path (from config file): ["/home/marlonsc/flext/worktrees/flext-7hcvh/src", "/home/marlonsc/flext/worktrees/flext-7hcvh"]
  Import root (inferred from project layout): "/home/marlonsc/flext/worktrees/flext-7hcvh/src"
  Site packages path queried from interpreter: ["/home/marlonsc/flext/worktrees/flext-7hcvh/.venv/lib/python3.13/site-packages", "/home/marlonsc/flext/worktrees/flext-7hcvh/src"]
  - Native output receipt: [pyrefly.raw.log](file:///home/marlonsc/flext/worktrees/flext-7hcvh/.reports/gates/20261119T210352.244934Z-2931537/check/991cca4f-9eeb-4f7d-afb2-f4a1c3eff61e/flext-7hcvh/pyrefly.raw.log)
