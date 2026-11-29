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

_custom-check:
	+@status=0; \
	$(SELF_MAKE) _builtin-check || status=$$?; \
	if [ "$(CHECK_PHASE)" != "complete" ]; then \
		$(SELF_MAKE) _builtin-check CHECK_PHASE=complete || { \
			complete_status=$$?; \
			[ "$$status" -ne 0 ] || status=$$complete_status; \
		}; \
	fi; \
	for receipt in "$(PROJECT_ROOT)"/.reports/gates/*/check/*/*/*.raw.log; do \
		[ -f "$$receipt" ] || continue; \
		printf '\nNative check receipt: %s\n' "$$receipt"; \
		cat "$$receipt" || { \
			receipt_status=$$?; \
			[ "$$status" -ne 0 ] || status=$$receipt_status; \
		}; \
	done; \
	exit "$$status"
