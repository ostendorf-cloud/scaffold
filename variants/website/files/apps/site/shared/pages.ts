// SPDX-License-Identifier: Apache-2.0

// The indexable pages of the site, below the locale. The sitemaps list exactly these pages in every
// locale. The root page and the page for an unknown address are not here: they are not indexed.
export const pages = [
  { name: 'home', path: '' },
  { name: 'about', path: '/about' },
] as const

export type PageName = (typeof pages)[number]['name']

export function pagePath(name: PageName): string {
  return pages.find((page) => page.name === name)?.path ?? ''
}
