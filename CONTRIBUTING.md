# Contributing

## Set up

```sh
task setup
```

Review `mise.toml` and `mise.lock` before setup. Run `task setup` in each trusted checkout. It installs the locked tools and sets `core.hooksPath` to `hooks/git`. Git needs `python3` and `mise` on PATH. The hook runs `oc-checks commit-msg` through mise without shell activation. Enable signing with `git config commit.gpgsign true` and commit with `git commit -s -S`.

## Checks

```sh
task check
```

`task --list` names every check. CI runs one job per check, named like the check, and each job runs the task of that name. The `commit-signatures` job runs independently on every workflow run. The `affected` job selects the other checks by matching changed paths against `.github/affected-checks*.json`. On pushes to `main` and release pull requests from `release-me/main` in this repository, `affected` selects all mapped checks. If `affected` fails, jobs ignore the path filter. Event conditions still apply. The `commit-signoff` and `commit-subjects` jobs run only on pull requests.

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
| `new-repo` | A repository made from the template does not pass its own `task check` |

Local checks work offline after setup. The subject and sign-off checks use `origin/main..HEAD` or all reachable commits if `origin/main` is absent. Set `BASE` and `HEAD` to check a different range. Both explicit refs must exist.

On pull requests, `commit-signatures` uses the step's `GITHUB_TOKEN` with read access to contents and pull requests. It asks GitHub to verify every commit, including merges. Missing or stale evidence fails the check. Other events skip verification.

`checks.toml` excludes German docs under `docs/de/`, German app locales and the root `CHANGELOG.md` from spelling. Wording has no path exclusions. For a single exception, add `spelling-ok:` or `wording-ok:` and a reason on that line.

The license checks have no path exclusions. Only `task fix:license-headers` adds missing SPDX lines.

Review each Renovate update of `oc-checks`. Follow the [release verification steps](https://github.com/ostendorf-cloud/scripts#-install) for the new version. Verify the signed manifest with cosign, check the archive and verify its GitHub attestation. Reject a pin without a lock update or any archive checksum that differs from the signed SHA-256.

For each platform in the `github:ostendorf-cloud/scripts` section of `mise.lock`, check that the URL points to `oc-checks.tar.gz` for the pinned version. Reject the update if any platform loses `provenance = "github-attestations"`.

## Commits and pull requests

The rules are the skills `commit` and `pull-request`: Conventional Commit, signed, signed off, squash merge.

## Create a repository

1. Press "Use this template" on GitHub and clone the new repository, or copy this repository. Run `task setup` first: the scripts need the Python that `mise.toml` pins.
2. Run `python scripts/new_repo.py --name my-repo`. The options are `--owner`, `--license apache-2.0|elastic-2.0|none`, `--visibility public|private` and `--target <dir>`. With `--target` the script copies the template there and leaves this checkout alone.
3. Commit, then run `task setup` again to set the hook path of the new repository, and `task check`. The check of the commit rules needs a commit.
4. Make the changes in `infrastructure` that the script prints: the required status checks of the new repository, the runner group entry of a private repository, and removing `empty` from a repository that starts without a commit.
5. Fill in `CONCEPT.md`, as the script prints: replace the text under each heading with the concept of the new repository and delete the instruction below the title.
6. Add what this kind of repository needs, by the skills (for example `go`, `nuxt`, `container-images`, `helm-chart`), and the matching stacks with `gitignore-sync add`.

The script exits with 1 and names `file:line` when a file still holds the name of the template or a marker.

## Change the base

A change of the template reaches the repositories that you create after it. No script copies it into an existing repository. To bring a change there, file a windkraft task over those repositories.
