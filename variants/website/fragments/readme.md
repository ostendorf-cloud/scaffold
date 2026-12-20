## 🌐 The site

`apps/site` is one static site in English and German, built with Nuxt 4 on the shared UI library. Every page is rendered to HTML at build time and served by static-server.

```sh
task dev:site    # http://127.0.0.1:3000 with reload
task build:site  # static files in apps/site/.output/public
task image:site  # the image localhost/scaffold-site:dev
```

The pages are at `/en-US/` and `/de-DE/`. `privacy.yaml` lists what the site stores and which processors it uses.
