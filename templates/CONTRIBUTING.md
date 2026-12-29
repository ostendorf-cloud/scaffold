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

`task --list` names every check. CI runs one job per check, named like the check, and each job runs the task of that name. The `commit-signatures` job runs independently on every workflow run. The `affected` job selects the other checks by matching changed paths against `.github/affected-checks.json`. On pushes to `main` and release pull requests from `release-me/main` in this repository, `affected` selects all mapped checks. If `affected` fails, jobs ignore the path filter. Event conditions still apply. The `commit-signoff` and `commit-subjects` jobs run only on pull requests.

Local checks work offline after setup. The subject and sign-off checks use `origin/main..HEAD` or all reachable commits if `origin/main` is absent. Set `BASE` and `HEAD` to check a different range. Both explicit refs must exist.

On pull requests, `commit-signatures` uses the step's `GITHUB_TOKEN` with read access to contents and pull requests. It asks GitHub to verify every commit, including merges. Missing or stale evidence fails the check. Other events skip verification.

`checks.toml` excludes German docs under `docs/de/`, German app locales and the root `CHANGELOG.md` from spelling. Wording has no path exclusions. For a single exception, add `spelling-ok:` or `wording-ok:` and a reason on that line.

# @TEMPLATE@:license begin
The license checks have no path exclusions. Only `task fix:license-headers` adds missing SPDX lines.

# @TEMPLATE@:license end

Review each Renovate update of `oc-checks`. Follow the [release verification steps](https://github.com/ostendorf-cloud/scripts#-install) for the new version. Verify the signed manifest with cosign, check the archive and verify its GitHub attestation. Reject a pin without a lock update or any archive checksum that differs from the signed SHA-256.

For each platform in the `github:ostendorf-cloud/scripts` section of `mise.lock`, check that the URL points to `oc-checks.tar.gz` for the pinned version. Reject the update if any platform loses `provenance = "github-attestations"`.

## Commits and pull requests

The rules are the skills `commit` and `pull-request`: Conventional Commit, signed, signed off, squash merge. The checks `commit-subjects`, `commit-signoff` and `commit-signatures` enforce the first three.
