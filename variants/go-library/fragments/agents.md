## Go library

- The public package is at the module root. Its name is the repository name without `-go` and without hyphens. Code that importers must not use goes into `internal/`.
- A change to an exported name is a change of the public interface. A breaking one has `!` in the commit subject.
- A test is in the package it tests and uses only exported names. An import of the own module would need an alias.
- `task build` compiles every package. `task fmt:go` formats the Go code. `task fmt` formats the Python code only.
- The race detector of `go-test` needs a C compiler.
