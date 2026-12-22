// SPDX-License-Identifier: Apache-2.0

package cli_test

import (
	"bytes"
	"strings"
	"testing"

	"github.com/ostendorf-cloud/scaffold/internal/cli"
)

var build = cli.Build{Version: "1.2.3", Revision: "abc1234"}

func run(args ...string) (code int, stdout, stderr string) {
	var out, errs bytes.Buffer
	code = cli.Run(args, build, &out, &errs)
	return code, out.String(), errs.String()
}

func TestVersionAndTheVersionFlagPrintTheSameLine(t *testing.T) {
	t.Parallel()
	const want = "scaffold 1.2.3 (abc1234)\n"
	for _, argument := range []string{"version", "--version"} {
		t.Run(argument, func(t *testing.T) {
			t.Parallel()
			code, stdout, stderr := run(argument)
			if code != 0 || stdout != want || stderr != "" {
				t.Errorf("run(%q) = %d, %q, %q, want 0, %q, empty", argument, code, stdout, stderr, want)
			}
		})
	}
}

func TestNoArgumentPrintsTheHelp(t *testing.T) {
	t.Parallel()
	code, stdout, _ := run()
	if code != 0 || !strings.Contains(stdout, "version") {
		t.Errorf("run() = %d, %q, want 0 and the help", code, stdout)
	}
}

func TestAWrongCallFails(t *testing.T) {
	t.Parallel()
	for name, args := range map[string][]string{
		"unknown command": {"nope"},
		"unknown flag":    {"--nope"},
		"extra argument":  {"version", "nope"},
	} {
		t.Run(name, func(t *testing.T) {
			t.Parallel()
			code, stdout, stderr := run(args...)
			if code != 1 || stdout != "" || !strings.Contains(stderr, "nope") {
				t.Errorf("run(%q) = %d, %q, %q, want 1 and an error that names nope", args, code, stdout, stderr)
			}
		})
	}
}
