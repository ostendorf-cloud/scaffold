# Contributing

## Set up

```sh
task setup
```

`task setup` installs the tools that `mise.toml` pins and sets `core.hooksPath` to `hooks/git`. The commit hook needs `python3` on the path. Turn on commit signing with `git config commit.gpgsign true`: the check `commit-signatures` fails for a commit that GitHub does not report as verified.

## Checks

```sh
task check
```

`task --list` names every check. CI runs one job per check, named like the check, and each job runs the task of that name. A job is skipped when no changed file can affect it: the map is in `.github/affected-checks*.json`. Every check runs when the job `affected` fails.

| Check                                                    | Fails when                                                                |
| -------------------------------------------------------- | ------------------------------------------------------------------------- |
| `actions-lint`                                           | A workflow is invalid for actionlint, or a `run` block for shellcheck     |
| `agents-md`                                              | An `AGENTS.md` or `CLAUDE.md` is missing, misplaced or too long           |
| `commit-subjects`, `commit-signoff`, `commit-signatures` | A commit has no Conventional Commit subject, no sign-off or no signature  |
| `license-headers`, `license-spdx`                        | A source file has no SPDX line, or one that is not the license in LICENSE |
| `spelling`, `wording`                                    | Text uses British spelling or a pattern of generated prose                |
| `gitignore`                                              | The managed region of the `.gitignore` is out of date                     |
| `scripts-lint`, `scripts-test`                           | Ruff or a unit test of the Python code fails                              |
| `renovate-config`                                        | `renovate.json` is not valid JSON or has a pattern that does not compile  |
| `variant-collection`, `variant-go-cli`, `variant-go-library`, `variant-go-service`, `variant-website` | A repository made from that variant does not pass its own `task check` |

## Commits and pull requests

The rules are the skills `commit` and `pull-request`: Conventional Commit, signed, signed off, squash merge.

## Create a repository

1. Press "Use this template" on GitHub and clone the new repository, or copy this repository. Run `task setup` first: the scripts need the Python that `mise.toml` pins.
2. Run `python scripts/new_repo.py --name my-repo --variant collection`. The options are `--owner`, `--domain`, `--license apache-2.0|elastic-2.0|none`, `--visibility public|private`, `--homebrew yes|no` and `--target <dir>`. With `--target` the script copies the template there and leaves this checkout alone.

   `--homebrew yes` (default `no`) adds the job that writes the Homebrew formula. The script exits with 2 when it comes with a variant other than `go-cli`, with `--visibility private` or with `--license none`. `go-cli` also refuses `--visibility private` on its own, because the keyless signature of a release writes the repository name to a public log. `go-library` refuses a name that gives a Go keyword or `main` as the package name, such as `type-go`.
3. Commit, then run `task setup` again to set the hook path of the new repository, and `task check`. The check of the commit rules needs a commit.
4. Make the changes in `infrastructure` that the script prints: the required status checks of the new repository, the runner group entry of a private repository, and removing `empty` from a repository that starts without a commit.
5. Fill in `CONCEPT.md`, as the script prints: replace the text under each heading with the concept of the new repository and delete the instruction below the title.

The script exits with 1 and names `file:line` when a file still holds the name of the template or a marker.

## Change the base

A change of the template reaches the repositories that you create after it. No script copies it into an existing repository. To bring a change there, file a windkraft task over those repositories.

## Add a variant

1. Add `variants/<name>/files/` with the files that the variant adds, `variants/<name>/stacks` with the `gitignore-sync` stacks, and `variants/<name>/README.md` with one line about its use.
2. Add fragments in `variants/<name>/fragments/`: `tools.toml`, `tasks.yaml`, `check-deps.yaml`, `jobs.yaml`, `codeql.yaml`, and `agents.md`, `readme.md` or `contributing.md` to append to a document. Each is inserted at the marker comment with the same name. A document names the template with `@TEMPLATE@`. A job in `jobs.yaml` has the same `needs` and `if` as the existing ones. `codeql.yaml` holds one matrix entry with `language` and `build-mode` for each language the variant adds, `autobuild` for a compiled language and `none` for the others. Lines between the comments `scaffold:homebrew begin` and `scaffold:homebrew end` stay only with `--homebrew yes`, in a file and in a fragment. The value `scaffoldpkg` becomes the Go package name: the repository name without `-go` and without hyphens.
3. Add `.github/affected-checks.<name>.json` to the overlay so the new jobs know which files affect them. `scripts-test` fails when a job of the fragments has no key in that file.
4. Add the name to `VARIANTS` in `scripts/new_repo.py`, a task `check:variant-<name>` in `Taskfile.yaml`, a job `variant-<name>` in `.github/workflows/check.yaml` and an entry in `.github/affected-checks.template.json`.
5. Run `task check:variant-<name>`.
