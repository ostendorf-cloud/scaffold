# Concept of scaffold

This file describes the template itself. A new repository gets its own `CONCEPT.md` from `templates/CONCEPT.md` and fills it in.

## Purpose

Every repository of ostendorf-cloud needs the same base: checks, a commit hook, workflows, the release setup and the link to the two skills plugins. Set up by hand, a new repository misses parts of it or gets an old copy. scaffold is the template that a new repository starts from. The new repository passes `task check` on its first commit.

## Users

- People and agents who start a repository of ostendorf-cloud.
- Contributors who change the shared base.

## What it does

- `scripts/new_repo.py` turns a copy of the template into a repository. It sets the name, the owner, the license and the visibility, and deletes what belongs only to the template.
- It writes the README, CONTRIBUTING, AGENTS and CONCEPT files of the new repository from `templates/`. The new `CONCEPT.md` says for each section what to write there, and the new repository replaces that text with its own.
- It exits with 1 and names the line when a file still holds the name of the template or a marker.
- CI checks both sides: this repository itself, and a public and a private repository made from it.

## What it does not do

- It does not keep existing repositories equal. A later change of the base reaches them through a windkraft task over several repositories.
- It does not turn an existing repository into one from the template. `new_repo.py` writes whole files and starts from a fresh copy or an empty directory.
- It does not create a repository on GitHub or change its settings. `new_repo.py` writes files and prints the steps that are left, because settings are not files of the repository.
- It does not hold the conventions. They live in the two skills plugins, so there is one copy for all repositories.
- It has no product code. What a product does belongs in its own repository.
- It has no variants, because GitHub copies a template as it is. What a Go service or a website needs is in the skills.

## Basics

- The root is a working repository. The base that every new repository gets is the one this repository runs on.
- A file at the root describes or runs the template. A file in `templates/` is the source of the document with the same name in a new repository.
- The template is proven by use: `scripts/prove_template.py` creates repositories from a copy of it and runs `task check` there.
