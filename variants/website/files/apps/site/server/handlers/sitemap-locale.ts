// SPDX-License-Identifier: Apache-2.0

import { locales, type Settings } from '../../shared/settings'
import { sitemapXml } from '../../shared/seo'

// The sitemap of one locale, at /sitemap-<locale>.xml. nuxt.config.ts registers this handler once
// for each locale, because a route parameter cannot be part of a file name. Written once at build time.
export default defineEventHandler((event) => {
  const locale = /^\/sitemap-([^/]+)\.xml$/.exec(getRequestURL(event).pathname)?.[1] ?? ''
  if (!(locales as readonly string[]).includes(locale)) {
    throw createError({ statusCode: 404 })
  }
  setHeader(event, 'Content-Type', 'application/xml; charset=utf-8')
  return sitemapXml(useRuntimeConfig(event).public as unknown as Settings, locale)
})
