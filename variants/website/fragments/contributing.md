## The site

The site is a pnpm workspace with one app, `apps/site`, with exact versions. `task install:site` installs them from `pnpm-lock.yaml`.

| Path | What it holds |
|---|---|
| `apps/site/app` | Pages, layout and components. A page is thin and sets its head with `usePageHead`. |
| `apps/site/i18n/locales` | One message file per language, `en-US.json` is the source. |
| `apps/site/shared` | Plain functions that tests read: the settings, the pages, the head, the sitemaps and the links. |
| `apps/site/server/routes` | The root page, `robots.txt` and the sitemap index, which the build writes as files. No server runs. |
| `build/site` | The `Containerfile`, the `build.env` and the `static-server.yaml` of the image. |
| `privacy.yaml` | The privacy report that the central privacy page reads. |

- A new page is a file in `app/pages`, an entry in `shared/pages.ts` and the messages `meta.<page>.title` and `meta.<page>.description` in both languages. The sitemaps list the pages of `shared/pages.ts`.
- A change to a text changes both files in `i18n/locales`. The check `site-i18n` fails on a missing key, an unused key and fixed text in a template.
- `SITE_URL` in `build/site/build.env` is the public address. The build writes it into canonical links, alternate links, sitemaps and `robots.txt`. The links to the repository, the imprint and the privacy page are run-time settings of static-server: `STATIC_SERVER_VAR_REPOSITORY_URL`, `STATIC_SERVER_VAR_IMPRINT_URL` and `STATIC_SERVER_VAR_PRIVACY_URL`. A link without an address is removed from the page.
- Colors are tokens in `apps/site/app/assets/css/site.css`. Components name a role and never a color.
- `privacy.yaml` changes in the same pull request as the processing it describes. The check `privacy` fails on a cookie or `localStorage` key that the site writes and the file does not list.
- `task fmt:site` formats the site. The check `site-format` fails on a file that it would change.
- `task og-image:site` draws `apps/site/public/og/og.png` again. Run it after the mark changed.
- Browser tests are not part of this repository. The check `site-seo` reads the built files instead: robots, sitemaps, title, description, canonical and alternate links of every page, the preview picture and the internal links.
