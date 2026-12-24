# scaffold

The skills apply and are not repeated here.

Ask the user by the skill `ask-user`: through the question tool, not as text at the end of a message. A run without a person returns the question and does not guess.

The template a new repository of ostendorf-cloud starts from. `CONCEPT.md` says what the template does and what it leaves out. A new repository gets `templates/CONCEPT.md` instead.

## Layout

- The root is the one generic base, without a language or framework. A repository made from the template gets it, and it passes `task check` itself.
- `templates/`: the license texts and the README, CONTRIBUTING, AGENTS and CONCEPT files of a generated repository.
- `scripts/new_repo.py` turns the template into a repository. `scripts/prove_template.py` proves that.
- Markers are comments that start with `scaffold:`: `license begin` and `end`, `template begin` and `end`, for blocks that `new_repo.py` removes.

## Commands

- `task setup`: install the pinned tools and switch on the git hooks.
- `task check`: every check, in parallel. `task --list` names them.
- `task check:new-repo`: makes a public and a private repository from a copy and runs their `task check`.
- `python scripts/new_repo.py --name demo --target /tmp/demo`: try the script by hand.

## Rules

- `.claude/settings.json` enables two plugins: `ostendorf-cloud-skills` holds the general rules, `skills-ostendorf-cloud` the rules that need the owner's own tools and files.
- Every script is Python, standard library only, with a test in `tests/`.
- The template name `scaffold` appears only where `new_repo.py` replaces it. The table of values is in `scripts/new_repo.py`. A document in `templates/` writes `@TEMPLATE@` for the template.
- Shared scripts stay the same as in `skills`, `windkraft`, `release-me` and `static-server`. A fix goes to the newest copy first.
- No `CHANGELOG.md`: release-me writes it.
- CI of this repository runs on `ubuntu-latest`, because the repository is public. The label of a generated repository is set by `new_repo.py`.
