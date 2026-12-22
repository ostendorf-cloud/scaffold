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

## Take template changes

Run `python scripts/sync_template.py` in a generated repository. It shows the difference to the newest tag. `--tag vX.Y.Z` picks a tag and `--apply` writes the changes. `.scaffold.json` holds a hash of every managed file. A file that you changed since is reported with its diff and kept.

The script does not edit a file that the repository owns. It prints each edit that is left as `edit by hand: <file>: <what>` with the text to use: a task or a `check` dependency in `Taskfile.yaml`, a key in `.github/affected-checks*.json`, a missing test, a wrong template or manifest name in `AGENTS.md` or `CONTRIBUTING.md`. It exits with 1 while an edit is left, also with `--apply`. When `--apply` replaces `scripts/sync_template.py`, run it a second time, because the first run was the old copy.

The script also does not list template changes to files that the repository owns, such as the chart, the Go code and the docs. Take them by hand:

1. In a checkout of the template at the wanted tag, run `python scripts/new_repo.py --target <empty dir>` with the other parameters from the `.scaffold.json` of the repository.
2. Compare `charts/`, `internal/`, `cmd/`, `go.mod`, `docs/` and `scripts/image_run.py` with the repository and take over what you want.

### Drop the privacy report of the variant website

A repository of the variant `website` that has `privacy.yaml` drops the report and the check `privacy` with these steps. The footer link to the privacy page stays.

1. Run `python scripts/sync_template.py --apply` with a tag that has this change. It removes the job `privacy` from `.github/workflows/check.yaml` if you have not changed that file. Otherwise delete the job by hand.
2. Delete `privacy.yaml`, `scripts/check_privacy.py` and `tests/test_check_privacy.py`.
3. In `Taskfile.yaml`, delete the task `check:privacy` and its entry in the `deps` of the task `check`. In `.github/affected-checks.website.json`, delete the key `privacy`.
4. Delete the lines about `privacy.yaml` and the check `privacy` in `AGENTS.md`, `CONTRIBUTING.md` and `README.md`.
5. In `.scaffold.json`, delete the entry `scripts/check_privacy.py` under `files`. If it stays, the script keeps printing `no longer in the template, kept: scripts/check_privacy.py` and exits with 1 without `--apply`.
6. If `privacy` is a required status check of the repository, remove that requirement in `infrastructure` before you merge. A required check without its job blocks the merge.

### OpenTelemetry and the standard chart values of `go-service`

The chart and the telemetry are independent: take them over separately if you want. With the telemetry, take `internal/telemetry`, `internal/httpserver`, `cmd/`, `go.mod`, `go.sum`, `scripts/image_run.py` and `tests/test_image_run.py` together. Move dashboards and alerts to the new metric names before the rollout:

| Old | New |
|---|---|
| `http_requests_total` | `http_server_request_duration_seconds_count` |
| `http_request_duration_seconds` | `http_server_request_duration_seconds` |
| label `method` | `http_request_method`, an unknown method is `_OTHER` |
| label `status` | `http_response_status_code` |
| label `route`, such as `GET /api/v1/hello` | `http_route`, such as `/api/v1/hello` |
| label value `route="unmatched"` | no `http_route` |
| `go_goroutines` | `go_goroutine_count` |
| other `go_*` | other names that start with `go_`, read them from `/metrics` |
| `process_*` | gone, take CPU and memory of the container from the cluster |

## Add a variant

1. Add `variants/<name>/files/` with the files that the variant adds, `variants/<name>/stacks` with the `gitignore-sync` stacks, and `variants/<name>/README.md` with one line about its use.
2. Add fragments in `variants/<name>/fragments/`: `tools.toml`, `tasks.yaml`, `check-deps.yaml`, `jobs.yaml`, `codeql.yaml`, and `agents.md`, `readme.md` or `contributing.md` to append to a document. Each is inserted at the marker comment with the same name. A document names the template with `@TEMPLATE@` and the manifest with `@MANIFEST@`. A job in `jobs.yaml` has the same `needs` and `if` as the existing ones. `codeql.yaml` holds one matrix entry with `language` and `build-mode` for each language the variant adds, `autobuild` for a compiled language and `none` for the others. Lines between the comments `scaffold:homebrew begin` and `scaffold:homebrew end` stay only with `--homebrew yes`, in a file and in a fragment. The value `scaffoldpkg` becomes the Go package name: the repository name without `-go` and without hyphens.
3. Add `.github/affected-checks.<name>.json` to the overlay so the new jobs know which files affect them. `scripts-test` fails when a job of the fragments has no key in that file.
4. Add the name to `VARIANTS` in `scripts/new_repo.py`, a task `check:variant-<name>` in `Taskfile.yaml`, a job `variant-<name>` in `.github/workflows/check.yaml` and an entry in `.github/affected-checks.template.json`.
5. Run `task check:variant-<name>`.
