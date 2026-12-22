## Go command line tool

- `cmd/<name>/main.go` only wires. The commands are in `internal/cli`. `version` and the streams are passed in, so a test runs a command without a process.
- `version` and `--version` print the same line, `<name> <version> (<commit>)`.
- `task build` writes the binary into `.tmp/bin/`. `task fmt:go` formats the Go code. `task fmt` formats the Python code only.
- A release is a draft until `release.yaml` attached the archives of `.goreleaser.yaml`, the checksums file and its signature. `scripts/publish_release_assets.py` attaches and publishes.
- `release.yaml` is a managed file of the template. Settings of this repository belong in `Taskfile.yaml` or `.goreleaser.yaml`.
- The check `release-build` builds all six archives into `dist/`. The race detector of `go-test` needs a C compiler.
# scaffold:homebrew begin
- `task release:formula` writes the formula into `ostendorf-cloud/homebrew-tap`. It takes `DESCRIPTION` and `DEPENDS_ON` from its variables in `Taskfile.yaml`. An empty description publishes nothing.
# scaffold:homebrew end
