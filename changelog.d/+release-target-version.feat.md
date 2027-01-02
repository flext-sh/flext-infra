`make release-plan` and `make release-version` take `TARGET_VERSION=X.Y.Z[.devN|rcN]`
to ask for a development line, a release candidate or a final version. The open release
pull request keeps that version until it lands or another one is asked for. A `.devN`
line keeps the pending notes and is never tagged.
