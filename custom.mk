# Snapshot refresh is an explicit repository operation, separate from make mod.
_custom-mod-snapshots:
	@$(PROJECT_FLEXT_INFRA) refactor mod-snapshots --repository-root "$(PROJECT_ROOT)" --apply

_custom-tests:
	+@tests_status=0; \
	FLEXT_INFRA_PROFILE=true $(SELF_MAKE) _builtin-tests PYTEST_REPORTS_DIR=.reports/gates/tests || tests_status=$$?; \
	diagnostic_status=0; diagnostic_runs=0; \
	for context in "$(PROJECT_ROOT)"/.reports/gates/tests/*/run-context.json; do \
		[ -f "$$context" ] || continue; \
		diagnostic_runs=$$((diagnostic_runs + 1)); \
		run_dir=$${context%/run-context.json}; \
		profile=; \
		for captured in "$$run_dir"/*.pstats; do \
			[ -f "$$captured" ] || continue; \
			profile=$$captured; break; \
		done; \
		if [ -z "$$profile" ]; then \
			printf 'Native cProfile artifact absent: %s\n' "$$run_dir" >&2; \
			if [ "$$diagnostic_status" -eq 0 ]; then diagnostic_status=1; fi; \
			continue; \
		fi; \
		report="$$run_dir/cprofile-summary.txt"; \
		report_status=0; \
		if FLEXT_INFRA_PROFILE=false $(PROJECT_FLEXT_INFRA) validate cprofile-report \
			--repository-root "$(PROJECT_ROOT)" --profile "$$profile" \
			--run-receipt "$$profile.json" --output "$$report" \
			--sort "$(PYTEST_PROFILE_SORT)" --limit 1000; then \
			sed -n \
				-e '/^Profile:/p' -e '/^Profile SHA-256 at report:/p' \
				-e '/^Repository source functions:/p' \
				-e '/^ *ncalls .*filename:lineno/,/^$$/p' \
				"$$report" || report_status=$$?; \
		else \
			report_status=$$?; \
		fi; \
		if [ "$$diagnostic_status" -eq 0 ]; then diagnostic_status=$$report_status; fi; \
	done; \
	if [ "$$diagnostic_runs" -eq 0 ]; then \
		printf 'Native pytest run context absent under .reports/gates/tests\n' >&2; \
		if [ "$$diagnostic_status" -eq 0 ]; then diagnostic_status=1; fi; \
	fi; \
	if [ "$$tests_status" -ne 0 ]; then exit "$$tests_status"; fi; \
	exit "$$diagnostic_status"
