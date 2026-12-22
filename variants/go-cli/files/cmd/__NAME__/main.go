// SPDX-License-Identifier: Apache-2.0

// Command scaffold is a command line tool. This file only wires, the commands are in internal/cli.
package main

import (
	"os"

	"github.com/ostendorf-cloud/scaffold/internal/cli"
)

// Set by the linker: -X main.version=... -X main.revision=...
var (
	version  = "dev"
	revision = "unknown"
)

func main() {
	build := cli.Build{Version: version, Revision: revision}
	os.Exit(cli.Run(os.Args[1:], build, os.Stdout, os.Stderr))
}
