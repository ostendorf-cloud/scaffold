# @NAME@

Fill in one sentence about the repository. The conventions come from the skills plugin `ostendorf-cloud-skills`, which `.claude/settings.json` enables. This file holds only what is specific to this repository.

## Commands

- `task setup`: install the pinned tools and switch on the git hooks.
- `task check`: every check, in parallel. `task --list` names them, one `check:<name>` each.
- `task fmt`: format the Python code.
- `task gitignore:sync`: render the managed region of the `.gitignore` again.

## Rules

- The repository was made from the variant `@VARIANT@` of the template `scaffold`. `.scaffold.json` records the tag and a hash of every file that the template keeps up to date.
- `python scripts/sync_template.py` shows what a newer tag of the template changes. `--apply` writes it. A managed file that you changed is reported and kept.
- Every script is Python, standard library only, with a test in `tests/`.
- CI runs one job per check on `@RUNNER@`. A new check is a task, a job and an entry in `.github/affected-checks.json`.
- No `CHANGELOG.md`: release-me writes it.
