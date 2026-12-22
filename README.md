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

scaffold is one repository with a working base at its root and one overlay per kind of repository in `variants/`. A repository made from it passes `task check` on its first commit. It has the checks, the commit hook, the workflows, the release setup and the link to the skills plugin that every repository of ostendorf-cloud shares.

| Variant      | For                                                                           |
| ------------ | ----------------------------------------------------------------------------- |
| `collection` | A repository of files and scripts, such as skills or documentation            |
| `go-cli`     | A Go command line tool with release archives and an optional Homebrew formula |
| `go-library` | A Go module that other programs import                                        |
| `go-service` | A Go API with a Nuxt app, a landing page, docs, a chart and images            |
| `website`    | One static Nuxt site with the legal pages of the organization                 |

## 🚀 Quick start

1. Press "Use this template" on GitHub, or copy this repository, and clone the new repository. Run `task setup`.
2. Run `python scripts/new_repo.py --name my-repo --variant collection`.
3. Commit, then run `task check`.

The copy starts with the `README.md` and the `CONCEPT.md` of the template. Step 2 replaces both, and you then fill in the new `CONCEPT.md`. If you do not run the script, replace `CONCEPT.md` with `templates/CONCEPT.md`, write the name of your repository for `@NAME@` and fill in each section.

## 🔒 Security

Report a vulnerability as described in [SECURITY.md](SECURITY.md).

## 📄 License

[Apache-2.0](LICENSE)
