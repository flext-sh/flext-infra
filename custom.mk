# Snapshot refresh is an explicit repository operation, separate from make mod.
_custom-mod-snapshots:
	@$(PROJECT_FLEXT_INFRA) refactor mod-snapshots --repository-root "$(PROJECT_ROOT)" --apply

_custom-tests:
	+@status=0; \
	FLEXT_INFRA_PROFILE=true $(SELF_MAKE) _builtin-tests PYTEST_REPORTS_DIR=.reports/gates/tests || status=$$?; \
	for profile in "$(PROJECT_ROOT)"/.reports/gates/tests/*/testmon-selection.pstats; do \
		[ -f "$$profile" ] || continue; \
		report="$${profile%.pstats}.summary.txt"; \
		if $(PROJECT_FLEXT_INFRA) validate cprofile-report --repository-root "$(PROJECT_ROOT)" --profile "$$profile" --run-receipt "$$profile.json" --output "$$report" --sort cumulative --limit 50; then \
			cat "$$report"; \
		else \
			report_status=$$?; \
			[ "$$status" -ne 0 ] || status=$$report_status; \
		fi; \
	done; \
	exit "$$status"
