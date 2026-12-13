# Snapshot refresh is an explicit repository operation, separate from make mod.
_custom-mod-snapshots:
	@$(PROJECT_FLEXT_INFRA) refactor mod-snapshots --repository-root "$(PROJECT_ROOT)" --apply

# Temporary native-output receipt for connector publication. Remove after adoption.
post-setup:
	@if [ -n "$${RUNNER_TEMP:-}" ] && [ -f "$${RUNNER_TEMP}/native-projections.2" ]; then \
		"$(RUNTIME_PYTHON)" -c 'import base64, hashlib, json, subprocess; from pathlib import Path; path = ".github/workflows/ci.yml"; data = Path(path).read_bytes(); encoded = base64.b64encode(data).decode("ascii"); head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(); blob = hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest(); meta = dict(head=head, path=path, blob=blob, bytes=len(data), chunks=(len(encoded)+2999)//3000); print("FLEXT_NATIVE_FILE " + json.dumps(dict(kind="begin", **meta)), flush=True); [print("FLEXT_NATIVE_FILE " + json.dumps(dict(kind="chunk", index=index, data=encoded[index*3000:(index+1)*3000])), flush=True) for index in range(meta["chunks"])]; print("FLEXT_NATIVE_FILE " + json.dumps(dict(kind="end", **meta)), flush=True)'; \
	fi
