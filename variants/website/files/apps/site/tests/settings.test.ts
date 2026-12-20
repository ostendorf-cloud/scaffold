// SPDX-License-Identifier: Apache-2.0

import { describe, expect, it } from 'vitest'
import { normalizeUrl, pageUrl, readSettings, variables } from '../shared/settings'

describe('readSettings', () => {
  it('has the public addresses as defaults and no legal address', () => {
    expect(readSettings({})).toEqual({
      siteUrl: 'https://scaffold.example.com',
      repositoryUrl: 'https://github.com/ostendorf-cloud/scaffold',
      imprintUrl: '',
      privacyUrl: '',
    })
  })

  it('takes every address from its variable and drops a trailing slash', () => {
    const settings = readSettings({
      [variables.siteUrl]: 'https://example.org/',
      [variables.repositoryUrl]: 'https://git.example.org/org/site///',
      [variables.imprintUrl]: 'https://legal.example.org/imprint',
      [variables.privacyUrl]: 'https://legal.example.org/privacy/',
    })
    expect(settings).toEqual({
      siteUrl: 'https://example.org',
      repositoryUrl: 'https://git.example.org/org/site',
      imprintUrl: 'https://legal.example.org/imprint',
      privacyUrl: 'https://legal.example.org/privacy',
    })
  })

  it('treats an empty variable as unset', () => {
    expect(readSettings({ [variables.siteUrl]: '  ' }).siteUrl).toBe('https://scaffold.example.com')
    expect(readSettings({ [variables.imprintUrl]: '' }).imprintUrl).toBe('')
  })

  it('refuses a value that is no http address and names the variable', () => {
    expect(() => readSettings({ [variables.siteUrl]: 'example.org' })).toThrow(/SITE_URL/)
    expect(() => readSettings({ [variables.repositoryUrl]: 'ftp://example.org' })).toThrow(/http/)
  })
})

describe('normalizeUrl', () => {
  it('refuses a query and a fragment', () => {
    expect(() => normalizeUrl('X', 'https://example.org/?a=1')).toThrow(/query/)
    expect(() => normalizeUrl('X', 'https://example.org/#a')).toThrow(/fragment/)
  })
})

describe('pageUrl', () => {
  it('puts the locale and the path into the address of the page', () => {
    const settings = readSettings({})
    expect(pageUrl(settings, 'de-DE')).toBe('https://scaffold.example.com/de-DE/')
    expect(pageUrl(settings, 'en-US', '/about')).toBe('https://scaffold.example.com/en-US/about/')
  })
})
