// SPDX-License-Identifier: Apache-2.0

import { describe, expect, it } from 'vitest'
import { siteLinks } from '../shared/links'
import { readSettings } from '../shared/settings'

describe('siteLinks', () => {
  it('has no legal link without an address', () => {
    const links = siteLinks(readSettings({}))
    expect(links.imprint).toBeNull()
    expect(links.privacy).toBeNull()
  })

  it('has the legal links the settings name', () => {
    const links = siteLinks(
      readSettings({
        IMPRINT_URL: 'https://legal.example.org/imprint',
        PRIVACY_URL: 'https://legal.example.org/privacy',
      }),
    )
    expect(links.imprint).toBe('https://legal.example.org/imprint')
    expect(links.privacy).toBe('https://legal.example.org/privacy')
  })

  it('has one legal link when only one address is set', () => {
    const links = siteLinks(readSettings({ PRIVACY_URL: 'https://legal.example.org/privacy' }))
    expect(links.imprint).toBeNull()
    expect(links.privacy).toBe('https://legal.example.org/privacy')
  })

  it('derives the license link from the repository and drops both without one', () => {
    expect(siteLinks(readSettings({})).license).toBe(
      'https://github.com/ostendorf-cloud/scaffold/blob/main/LICENSE',
    )
    const none = siteLinks({ ...readSettings({}), repositoryUrl: '' })
    expect(none.repository).toBeNull()
    expect(none.license).toBeNull()
  })
})
