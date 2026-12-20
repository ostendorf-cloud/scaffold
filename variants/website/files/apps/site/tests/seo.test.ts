// SPDX-License-Identifier: Apache-2.0

import { describe, expect, it } from 'vitest'
import { pages } from '../shared/pages'
import { rootPage } from '../shared/root-page'
import { buildHead, robotsTxt, sitemapIndexXml, sitemapXml, structuredData } from '../shared/seo'
import { readSettings } from '../shared/settings'

const settings = readSettings({})
const input = {
  settings,
  locale: 'de-DE',
  page: 'about' as const,
  siteName: 'site',
  title: 'Titel',
  description: 'Beschreibung',
}

describe('buildHead', () => {
  it('names the canonical address of the page in its locale', () => {
    const { link } = buildHead(input)
    expect(link).toContainEqual({ rel: 'canonical', href: 'https://scaffold.example.com/de-DE/about/' })
  })

  it('lists every language and a default as alternates, the page itself included', () => {
    const { link } = buildHead(input)
    expect(link.filter((item) => item.rel === 'alternate')).toEqual([
      { rel: 'alternate', hreflang: 'en-US', href: 'https://scaffold.example.com/en-US/about/' },
      { rel: 'alternate', hreflang: 'de-DE', href: 'https://scaffold.example.com/de-DE/about/' },
      { rel: 'alternate', hreflang: 'x-default', href: 'https://scaffold.example.com/en-US/about/' },
    ])
  })

  it('sets the language, the title and the Open Graph tags', () => {
    const head = buildHead(input)
    expect(head.htmlAttrs).toEqual({ lang: 'de-DE' })
    expect(head.title).toBe('Titel')
    expect(head.meta).toContainEqual({ name: 'description', content: 'Beschreibung' })
    expect(head.meta).toContainEqual({ property: 'og:locale', content: 'de_DE' })
    expect(head.meta).toContainEqual({ property: 'og:locale:alternate', content: 'en_US' })
    expect(head.meta).toContainEqual({
      property: 'og:url',
      content: 'https://scaffold.example.com/de-DE/about/',
    })
  })

  it('adds the picture of the preview only when there is one', () => {
    expect(buildHead(input).meta.some((item) => 'property' in item && item.property === 'og:image')).toBe(
      false,
    )
    const withImage = buildHead({
      ...input,
      image: { url: 'https://scaffold.example.com/og/og.png', width: 1200, height: 630, alt: 'Alt' },
    })
    expect(withImage.meta).toContainEqual({
      property: 'og:image',
      content: 'https://scaffold.example.com/og/og.png',
    })
    expect(withImage.meta).toContainEqual({ name: 'twitter:card', content: 'summary_large_image' })
  })

  it('has structured data on the home page only', () => {
    expect(buildHead(input).script).toHaveLength(0)
    expect(buildHead({ ...input, page: 'home' }).script).toHaveLength(1)
  })
})

describe('structuredData', () => {
  it('is the site with its name, address and language', () => {
    const data = JSON.parse(structuredData({ ...input, page: 'home' }))
    expect(data['@context']).toBe('https://schema.org')
    expect(data['@graph']).toEqual([
      {
        '@type': 'WebSite',
        '@id': 'https://scaffold.example.com/de-DE/#website',
        name: 'site',
        description: 'Beschreibung',
        url: 'https://scaffold.example.com/de-DE/',
        inLanguage: 'de-DE',
      },
    ])
  })

  it('cannot end the script element', () => {
    const text = structuredData({ ...input, description: 'a </script><b>' })
    expect(text).not.toContain('<')
    expect(JSON.parse(text)['@graph'][0].description).toBe('a </script><b>')
  })
})

describe('robots.txt and the sitemaps', () => {
  it('allows everything and names the sitemap index', () => {
    const text = robotsTxt(settings)
    expect(text).toContain('Sitemap: https://scaffold.example.com/sitemap.xml')
    expect(text).not.toContain('Disallow')
  })

  it('has an index with one sitemap for each locale', () => {
    const xml = sitemapIndexXml(settings)
    expect(xml).toContain('<loc>https://scaffold.example.com/sitemap-en-US.xml</loc>')
    expect(xml).toContain('<loc>https://scaffold.example.com/sitemap-de-DE.xml</loc>')
  })

  it('lists each page of the locale once with the alternates', () => {
    const xml = sitemapXml(settings, 'de-DE')
    expect(xml.split('<url>')).toHaveLength(pages.length + 1)
    expect(xml).toContain('<loc>https://scaffold.example.com/de-DE/</loc>')
    expect(xml).toContain('<loc>https://scaffold.example.com/de-DE/about/</loc>')
    expect(xml).toContain('hreflang="x-default" href="https://scaffold.example.com/en-US/about/"')
    expect(xml).not.toContain('<loc>https://scaffold.example.com/en-US/')
  })

  it('follows another address of the site', () => {
    const other = readSettings({ SITE_URL: 'https://example.org' })
    expect(sitemapXml(other, 'en-US')).toContain('<loc>https://example.org/en-US/</loc>')
    expect(robotsTxt(other)).toContain('Sitemap: https://example.org/sitemap.xml')
  })
})

describe('rootPage', () => {
  it('links both languages, loads its script from a file and is not indexed', () => {
    const page = rootPage(settings, 'site')
    expect(page).toContain('href="/en-US/"')
    expect(page).toContain('href="/de-DE/"')
    expect(page).toContain('<script src="/choose-language.js"></script>')
    expect(page).toContain('noindex')
  })
})
