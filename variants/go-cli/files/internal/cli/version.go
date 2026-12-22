// SPDX-License-Identifier: Apache-2.0

package cli

import (
	"fmt"

	"github.com/spf13/cobra"
)

// Build says which build of the program runs.
type Build struct {
	Version  string
	Revision string
}

// line is what `version` and `--version` print.
func (b Build) line() string {
	return fmt.Sprintf("%s %s (%s)", program, b.Version, b.Revision)
}

func newVersion(build Build) *cobra.Command {
	return &cobra.Command{
		Use:   "version",
		Short: "Print the version and the commit",
		Args:  cobra.NoArgs,
		RunE: func(cmd *cobra.Command, _ []string) error {
			_, err := fmt.Fprintln(cmd.OutOrStdout(), build.line())
			return err
		},
	}
}
