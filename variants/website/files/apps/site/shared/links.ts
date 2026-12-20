// SPDX-License-Identifier: Apache-2.0

import type { Settings } from './settings'

/**
 * The links of the header and the footer. A link is null when its address is not set, and the
 * component then renders nothing. The imprint and the privacy page have no default: no address, no link.
 */
export function siteLinks(settings: Settings) {
  const repository = settings.repositoryUrl || null
  return {
    repository,
    license: repository ? `${repository}/blob/main/LICENSE` : null,
    imprint: settings.imprintUrl || null,
    privacy: settings.privacyUrl || null,
  }
}
