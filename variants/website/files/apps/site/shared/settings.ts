// SPDX-License-Identifier: Apache-2.0

// The build-time settings of the site, in one place. The pages, the sitemaps and the canonical links
// read the addresses from here, and nothing else holds an address.
//
// SITE_URL is the public address of the site. It is written into the files at build time: canonical
// links, alternate links, og:image, the sitemaps and robots.txt carry it. The links to the source and
// to the imprint and privacy pages are run-time settings. The image build sets them to placeholders
// of static-server (build/site/build.env), and static-server writes the real value into the files
// when the container starts. A build for development or for the tests takes the defaults below.

export const locales = ['en-US', 'de-DE'] as const
export type LocaleCode = (typeof locales)[number]
export const defaultLocale: LocaleCode = 'en-US'

export interface Settings {
  /** The public address of the site, with its path. */
  siteUrl: string
  /** The source repository. Empty means no link. */
  repositoryUrl: string
  /** The imprint and the privacy policy, hosted on the central legal site. Empty means no link. */
  imprintUrl: string
  privacyUrl: string
}

const defaults: Settings = {
  siteUrl: 'https://scaffold.example.com',
  repositoryUrl: 'https://github.com/ostendorf-cloud/scaffold',
  imprintUrl: '',
  privacyUrl: '',
}

// The environment variable of each setting.
export const variables: Record<keyof Settings, string> = {
  siteUrl: 'SITE_URL',
  repositoryUrl: 'REPOSITORY_URL',
  imprintUrl: 'IMPRINT_URL',
  privacyUrl: 'PRIVACY_URL',
}

const optional: (keyof Settings)[] = ['imprintUrl', 'privacyUrl']

/** Checks that a value is an http or https address and returns it without a trailing slash. */
export function normalizeUrl(name: string, value: string): string {
  let url: URL
  try {
    url = new URL(value)
  } catch {
    throw new Error(`${name} is not an address: ${value}`)
  }
  if (url.protocol !== 'http:' && url.protocol !== 'https:') {
    throw new Error(`${name} must start with http:// or https://: ${value}`)
  }
  if (url.search !== '' || url.hash !== '') {
    throw new Error(`${name} must have no query and no fragment: ${value}`)
  }
  return value.replace(/\/+$/, '')
}

/** Reads the settings from the environment of the build. An empty variable counts as unset. */
export function readSettings(env: Record<string, string | undefined>): Settings {
  const result = { ...defaults }
  for (const key of Object.keys(variables) as (keyof Settings)[]) {
    const name = variables[key]
    const value = env[name]?.trim()
    if (!value && optional.includes(key)) {
      result[key] = defaults[key]
    } else {
      result[key] = normalizeUrl(name, value || defaults[key])
    }
  }
  return result
}

/**
 * The address of a page of this site in one locale. The path is '' for the home page. It ends in a
 * slash: static-server answers an address without it with a redirect to this one, and a canonical
 * link must not redirect.
 */
export function pageUrl(settings: Settings, locale: string, path = ''): string {
  return `${settings.siteUrl}/${locale}${path}/`
}
