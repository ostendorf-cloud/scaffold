<div align="center">

<h1>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/assets/wordmark-dark.svg">
    <img src=".github/assets/wordmark.svg" alt="scaffold" height="48">
  </picture>
</h1>

**The template a new repository of ostendorf-cloud starts from**

[![License](https://img.shields.io/badge/license-Apache--2.0-00656e?style=flat-square&labelColor=24292f)](LICENSE)
[![CI](https://img.shields.io/github/actions/workflow/status/ostendorf-cloud/scaffold/check.yaml?label=CI&style=flat-square&labelColor=24292f)](https://github.com/ostendorf-cloud/scaffold/actions/workflows/check.yaml)
[![Scorecard](https://img.shields.io/ossf-scorecard/github.com/ostendorf-cloud/scaffold?label=scorecard&style=flat-square&labelColor=24292f&color=00656e)](https://scorecard.dev/viewer/?uri=github.com/ostendorf-cloud/scaffold)

**[🤝 Contributing](CONTRIBUTING.md)** · **[🔒 Security](SECURITY.md)**

</div>

---

## ✨ What it is

scaffold is a GitHub template with one generic base, without a language or framework. A repository made from it passes `task check` on its first commit. It has the checks, the commit hook, the workflows, the release setup and the link to the two skills plugins that every repository of ostendorf-cloud shares.

## 🚀 Quick start

1. Press "Use this template" on GitHub, clone the new repository and run `task setup`.
2. Run `python scripts/new_repo.py --name my-repo`. The options are `--owner` (default `ostendorf-cloud`), `--license apache-2.0|elastic-2.0|none` (default `apache-2.0`) and `--visibility public|private` (default `public`).
3. Commit, then run `task check`.
4. Fill in `CONCEPT.md`.
5. Make the changes in `infrastructure` that the script prints.
6. Add what your kind of repository needs, by the skills.

Step 2 is required. The copy starts with the documents, the name and the unit tests of the template, and the script replaces or removes them.

## 🔒 Security

Report a vulnerability as described in [SECURITY.md](SECURITY.md).

## 📄 License

[Apache-2.0](LICENSE)
