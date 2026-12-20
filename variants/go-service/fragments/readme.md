## 🖥️ Web app, landing page and documentation

The frontends are a pnpm workspace. `apps/web` is the web app, `apps/landing` the landing page and `apps/docs` the documentation site, which builds the Markdown in `docs/` in English and German.

```sh
task dev:web      # the web app on http://localhost:3000
task dev:landing  # the landing page on http://localhost:3200
task dev:docs     # the documentation on http://localhost:3100
```

`task generate:web-client` writes the TypeScript client in `packages/api-client` from `api/openapi.yaml`. Each site has an image: `task image:web`, `task image:landing` and `task image:docs`.
