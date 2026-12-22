## Layout

| Path | What it holds |
|---|---|
| `doc.go` | The documentation of the package |
| `greeting.go` | An example function, to be replaced |
| `internal/` | Code that importers cannot use, once there is some |

## Releases

The merge of the release pull request of release-me tags the commit and creates the release. Importers get the tag with `go get`, so there is nothing to build or upload. Below 1.0.0 a breaking change raises the minor version.
