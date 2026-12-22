// SPDX-License-Identifier: Apache-2.0

// Package cli holds the commands of the program. The build and the streams are passed in, so a
// test runs a command without a process.
package cli

import (
	"io"

	"github.com/spf13/cobra"
)

const program = "scaffold"

// Run runs the command that the arguments name and returns the exit code: 0 on success and 1
// on an error, which goes to stderr.
func Run(args []string, build Build, stdout, stderr io.Writer) int {
	root := newRoot(build)
	// With nil, cobra reads the arguments of the process.
	root.SetArgs(append([]string{}, args...))
	root.SetOut(stdout)
	root.SetErr(stderr)
	if err := root.Execute(); err != nil {
		return 1
	}
	return 0
}

func newRoot(build Build) *cobra.Command {
	root := &cobra.Command{
		Use:          program,
		Short:        "Say here what " + program + " does",
		Version:      build.line(),
		SilenceUsage: true,
	}
	// The default text of cobra differs from the one of the command `version`.
	root.SetVersionTemplate("{{.Version}}\n")
	root.AddCommand(newVersion(build))
	return root
}
