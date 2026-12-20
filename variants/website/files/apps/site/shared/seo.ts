// SPDX-License-Identifier: Apache-2.0

import { pages, type PageName, pagePath } from './pages'
import { defaultLocale, locales, pageUrl, type Settings } from './settings'

// The head of a page and the files for search engines. Pure functions, so tests can read them.

export interface HeadInput {
  settings: Settings
  locale: string
  page: PageName
  siteName: string
  title: string
  description: string
  /** The absolute address of the picture for link previews, with its size. */
  image?: { url: string; width: number; height: number; alt: string }
}

// The language of a locale in the form of Open Graph: en_US.
const ogLocale = (locale: string) => locale.replace('-', '_')

type LinkTag = { rel: 'canonical'; href: string } | { rel: 'alternate'; hreflang: string; href: string }

export function buildHead(input: HeadInput) {
  const { settings, locale, page, siteName, title, description, image } = input
  const path = pagePath(page)
  const canonical = pageUrl(settings, locale, path)
  const meta = [
    { name: 'description', content: description },
    { property: 'og:type', content: 'website' },
    { property: 'og:site_name', content: siteName },
    { property: 'og:title', content: title },
    { property: 'og:description', content: description },
    { property: 'og:url', content: canonical },
    { property: 'og:locale', content: ogLocale(locale) },
    ...locales
      .filter((other) => other !== locale)
      .map((other) => ({ property: 'og:locale:alternate', content: ogLocale(other) })),
    { name: 'twitter:card', content: image ? 'summary_large_image' : 'summary' },
    { name: 'twitter:title', content: title },
    { name: 'twitter:description', content: description },
  ]
  if (image) {
    meta.push(
      { property: 'og:image', content: image.url },
      { property: 'og:image:width', content: String(image.width) },
      { property: 'og:image:height', content: String(image.height) },
      { property: 'og:image:alt', content: image.alt },
      { name: 'twitter:image', content: image.url },
    )
  }
  const link: LinkTag[] = [
    { rel: 'canonical', href: canonical },
    ...locales.map((other) => ({
      rel: 'alternate' as const,
      hreflang: other,
      href: pageUrl(settings, other, path),
    })),
    { rel: 'alternate', hreflang: 'x-default', href: pageUrl(settings, defaultLocale, path) },
  ]
  const script =
    page === 'home' ? [{ type: 'application/ld+json' as const, innerHTML: structuredData(input) }] : []
  return { htmlAttrs: { lang: locale }, title, meta, link, script }
}

// A `<` in a string of the data would end the script element, so it is written as an escape.
const lessThan = '\\' + 'u003c'

/**
 * The structured data of the home page: the site, with its name, address and language. It holds
 * only what the page says. The data block is no script: the content security policy does not apply to it.
 */
export function structuredData(input: HeadInput): string {
  const { settings, locale, siteName, description } = input
  const url = pageUrl(settings, locale)
  const graph = [
    {
      '@type': 'WebSite',
      // One entity for each language: the address and the language differ, so the identifier does too.
      '@id': `${url}#website`,
      name: siteName,
      description,
      url,
      inLanguage: locale,
    },
  ]
  return JSON.stringify({ '@context': 'https://schema.org', '@graph': graph }).replaceAll('<', lessThan)
}

// robots.txt exists at the root of a host. It allows everything and names the sitemap index. The
// root page and the page for an unknown address carry a noindex meta tag, which a crawler reads
// only when robots.txt lets it fetch them.
export function robotsTxt(settings: Settings): string {
  return `User-agent: *\nAllow: /\n\nSitemap: ${settings.siteUrl}/sitemap.xml\n`
}

/** The sitemap index: one sitemap for each locale. */
export function sitemapIndexXml(settings: Settings): string {
  const entries = locales
    .map((locale) => `  <sitemap>\n    <loc>${settings.siteUrl}/sitemap-${locale}.xml</loc>\n  </sitemap>`)
    .join('\n')
  return (
    '<?xml version="1.0" encoding="UTF-8"?>\n' +
    `<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${entries}\n</sitemapindex>\n`
  )
}

/** The sitemap of one locale: every indexable page, each with its alternates. */
export function sitemapXml(settings: Settings, locale: string): string {
  const entries = pages
    .map((page) => {
      const alternates = [
        ...locales.map(
          (other) =>
            `    <xhtml:link rel="alternate" hreflang="${other}" href="${pageUrl(settings, other, page.path)}"/>`,
        ),
        `    <xhtml:link rel="alternate" hreflang="x-default" href="${pageUrl(settings, defaultLocale, page.path)}"/>`,
      ].join('\n')
      return `  <url>\n    <loc>${pageUrl(settings, locale, page.path)}</loc>\n${alternates}\n  </url>`
    })
    .join('\n')
  return (
    '<?xml version="1.0" encoding="UTF-8"?>\n' +
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n' +
    `${entries}\n</urlset>\n`
  )
}
