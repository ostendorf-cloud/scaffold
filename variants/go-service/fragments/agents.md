## Go service

- `api/openapi.yaml` is the source of the API. `task generate` writes `internal/api/gen/api.gen.go`, the README of the chart and the TypeScript client. Never edit a generated file. The check `generate` fails when it is stale.
- `cmd/<name>/main.go` only wires. The code lives in `internal/`: `config` (environment, prefix `API_`), `httpserver` (router, middleware, probes, metrics, shutdown), `hello` (the example operation, replace it) and `api/gen`.
- `task fmt:go` formats the Go code with gofumpt and goimports. `task fmt` formats the Python code only. The check `go-lint` fails on a Go file that `fmt:go` would change.
- `task dev` runs the API on the host with reload. `task up` builds the image and runs it through Compose. Ports are `8080` for the API and `9090` for `/metrics`, both on `127.0.0.1`.
- `build/api/Containerfile` builds the image on `scratch`. `charts/<name>/` is the Helm chart. `release-me` rewrites `version` and `appVersion` in its `Chart.yaml`.
- The checks `chart-install`, `image-build` and `image-run` need a container engine. `task check:chart-install` also needs a machine that may run a privileged container.
- The race detector needs a C compiler: `go test -race` fails without `gcc`.
- Publishing the image and the chart is not wired yet: no release job pushes to `ghcr.io`.
