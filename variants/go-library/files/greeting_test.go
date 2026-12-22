// SPDX-License-Identifier: Apache-2.0

// The test is in the package and uses only its exported names. A test of its own package would
// import the module path, whose last element differs from the package name.
package scaffoldpkg

import "testing"

func TestGreeting(t *testing.T) {
	t.Parallel()
	for name, test := range map[string]struct{ argument, want string }{
		"a name":  {argument: "Ada", want: "Hello, Ada"},
		"no name": {want: "Hello, world"},
	} {
		t.Run(name, func(t *testing.T) {
			t.Parallel()
			if got := Greeting(test.argument); got != test.want {
				t.Errorf("Greeting(%q) = %q, want %q", test.argument, got, test.want)
			}
		})
	}
}
