# Snapshot refresh is an explicit repository operation, separate from make mod.
_custom-mod-snapshots:
	@$(PROJECT_FLEXT_INFRA) refactor mod-snapshots --repository-root "$(PROJECT_ROOT)" --apply

_custom-tests:
	+@FLEXT_INFRA_PROFILE=true $(SELF_MAKE) _builtin-tests PYTEST_REPORTS_DIR=.reports/gates/tests
