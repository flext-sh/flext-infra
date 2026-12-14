# Snapshot refresh is an explicit repository operation, separate from make mod.
_custom-mod-snapshots:
	@$(PROJECT_FLEXT_INFRA) refactor mod-snapshots --repository-root "$(PROJECT_ROOT)" --apply

pre-check:
	@COLUMNS=120 LINES=25 TERM=dumb NO_COLOR=1 $(UV_RUN) env -u RUNTIME_ROOT python scripts/generate_cli_help.py $(if $(filter Y C,$(CI)),,--apply)
