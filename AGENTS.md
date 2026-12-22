# scaffold

The skills apply and are not repeated here.

Ask the user by the skill `ask-user`: through the question tool, not as text at the end of a message. A run without a person returns the question and does not guess.

The template a new repository of ostendorf-cloud starts from. `CONCEPT.md` says what the template does and what it leaves out. A new repository gets `templates/CONCEPT.md` instead.

## Layout

- The root is a working repository of the variant `collection`. It passes `task check` itself.
- `variants/<name>/files/`: files that a variant adds over the base.
- `variants/<name>/fragments/`: text that `scripts/new_repo.py` inserts at a marker comment: `tools.toml`, `tasks.yaml`, `check-deps.yaml`, `jobs.yaml`, `codeql.yaml` and `agents.md`.
- `variants/<name>/stacks`: the `gitignore-sync` stacks to add, one line, comma separated.
- `templates/`: the license texts and the README, CONTRIBUTING, AGENTS and CONCEPT files of a generated repository.
- `scripts/new_repo.py` turns the template into a repository. `scripts/sync_template.py` takes later template changes into one. `scripts/test_variant.py` proves a variant.
- Markers are comments that start with `scaffold:`: `tools`, `tasks`, `check-deps`, `jobs` and `codeql` for fragments, `license begin` and `end`, `template begin` and `end`, `homebrew begin` and `end` for blocks that `new_repo.py` removes.

## Commands

- `task setup`: install the pinned tools and switch on the git hooks.
- `task check`: every check, in parallel. `task --list` names them.
- `task check:variant-<name>`: creates that variant in a temporary directory and runs its `task check`.
- `python scripts/new_repo.py --name demo --variant go-service --target /tmp/demo`: try a variant by hand.

## Rules

- Every script is Python, standard library only, with a test in `tests/`.
- The template name `scaffold` appears only where `new_repo.py` replaces it. The table of values is in `scripts/new_repo.py`. A document in `templates/` writes `@TEMPLATE@` for the template and `@MANIFEST@` for its manifest.
- Shared scripts stay the same as in `skills`, `windkraft`, `release-me` and `static-server`. A fix goes to the newest copy first.
- A new variant brings a `check:variant-<name>` task and job. See CONTRIBUTING.md.
- No `CHANGELOG.md`: release-me writes it.
- CI of this repository runs on `ubuntu-latest`, because the repository is public. The label of a generated repository is set by `new_repo.py`.
