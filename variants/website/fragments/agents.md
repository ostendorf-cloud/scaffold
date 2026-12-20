## Site

- One static Nuxt site in `apps/site`, a pnpm workspace. `task dev:site`, `task build:site`, `task image:site`, `task fmt:site`.
- Skills `website`, `nuxt`, `seo`, `i18n`, `theming`, `ui-components`, `ui-text`, `web-app` and `web-design` apply. The look comes from the tokens in `apps/site/app/assets/css/site.css`.
- Every text is a message key in both files of `apps/site/i18n/locales`. A new page also goes into `apps/site/shared/pages.ts`.
- The footer links to the imprint and privacy page of the central legal site through the run-time settings `imprint_url` and `privacy_url`. No legal text and no name of the legal site is in the repository.
- `privacy.yaml` changes with the processing it describes. No tracking, no embed from another origin without an entry in it.
- Checks: `site-lint`, `site-format`, `site-typecheck`, `site-test`, `site-i18n`, `site-build`, `site-seo` and `privacy`.
