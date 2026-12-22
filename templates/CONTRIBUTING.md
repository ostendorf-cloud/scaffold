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

`task --list` names every check. CI runs one job per check, named like the check, and each job runs the task of that name. A job is skipped when no changed file can affect it: the map is in `.github/affected-checks.json`. Every check runs when the job `affected` fails.

## Commits and pull requests

The rules are the skills `commit` and `pull-request`: Conventional Commit, signed, signed off, squash merge. The checks `commit-subjects`, `commit-signoff` and `commit-signatures` enforce the first three.

## Take template changes

```sh
python scripts/sync_template.py            # show what a newer tag changes
python scripts/sync_template.py --apply    # write it
```

The script replaces a managed file only while it still has the hash that `@MANIFEST@` records. A file that you changed is reported and kept. Make each edit that the script prints as `edit by hand` yourself, and run it a second time when it replaced itself.

The script does not list template changes to files that the repository owns. The `CONTRIBUTING.md` of the template `@TEMPLATE@` says how to take them over by hand.
