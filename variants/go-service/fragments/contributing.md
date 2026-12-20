## Frontend

The sites are a pnpm workspace with exact versions, installed by `task install:web` from `pnpm-lock.yaml`.

| Path | What it holds |
|---|---|
| `apps/web` | The web app. Nuxt 4 without server rendering, on the shared UI library. It loads `/config.json` at start and calls the API through `packages/api-client`. |
| `apps/landing` | The landing page, rendered to HTML at build time. Its addresses are build-time settings in `apps/landing/shared/settings.ts`, written as placeholders by `build/landing/build.env`. |
| `apps/docs` | The documentation site on the duxt layer. It reads `docs/` and `api/openapi.yaml`. |
| `packages/api-client` | The client that `task generate:web-client` writes to `src/schema.d.ts`. The check `web-generate` fails when the file is stale. |
| `docs/` | The pages in English, and in `docs/de/` in German with the same names. |
| `build/web`, `build/landing`, `build/docs` | The `Containerfile`, the `build.env` with the placeholders and the `static-server.yaml` of each image. |

- A change to a text of the web app or the landing page changes both files in `i18n/locales`. The checks `web-i18n` and `landing-i18n` fail on a missing key, an unused key and fixed text in a template.
- A change to what a user sees or sets changes `docs/` and `docs/de/`. The checks `docs-i18n` and `docs-links` fail on a missing page or a broken link.
- Colors are tokens in `apps/web/app/assets/css/app.css`, `apps/landing/app/assets/css/landing.css` and `apps/docs/app/assets/css/main.css`. They hold the same values. Components name a role and never a color.
- `task fmt:web` formats the workspace. The check `web-format` fails on a file that it would change.
- The API address of the web app is set at run time: `STATIC_SERVER_VAR_API_URL` in the container, `apps/web/public/config.json` in development.
- Browser tests, screenshots and pictures for link previews are not part of this repository yet.
