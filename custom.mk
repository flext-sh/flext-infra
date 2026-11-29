# Snapshot refresh is an explicit repository operation, separate from make mod.
_custom-mod-snapshots:
	@$(PROJECT_FLEXT_INFRA) refactor mod-snapshots --repository-root "$(PROJECT_ROOT)" --apply

_custom-tests:
	+@status=0; \
	$(SELF_MAKE) _builtin-tests || status=$$?; \
	$(SELF_MAKE) _builtin-tests-full || { \
		qualification_status=$$?; \
		[ "$$status" -ne 0 ] || status=$$qualification_status; \
	}; \
	exit "$$status"
