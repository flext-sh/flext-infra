# Snapshot refresh is an explicit repository operation, separate from make mod.
_custom-mod-snapshots:
	@$(PROJECT_FLEXT_INFRA) refactor mod-snapshots --repository-root "$(PROJECT_ROOT)" --apply

# Qualify native local integrations through the existing focused test route.
post-tests:
ifeq ($(CI),1)
	@$(PROJECT_FLEXT_INFRA) workspace tests --repository-root "$(PROJECT_ROOT)" --scope self --file tests/unit/workspace/test_setup_integration.py
endif
