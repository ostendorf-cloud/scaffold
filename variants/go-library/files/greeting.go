// SPDX-License-Identifier: Apache-2.0

package scaffoldpkg

// Greeting returns a greeting for name, or for the world when name is empty. It is an example:
// replace it.
func Greeting(name string) string {
	if name == "" {
		name = "world"
	}
	return "Hello, " + name
}
