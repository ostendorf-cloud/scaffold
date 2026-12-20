// SPDX-License-Identifier: Apache-2.0

import { ogHeight, ogPath, ogWidth } from '../../shared/og'
import type { PageName } from '../../shared/pages'
import { buildHead } from '../../shared/seo'

// The head of an indexable page: title and description from the messages `meta.<page>.*`, the
// canonical link, the alternate links, Open Graph and Twitter card data.
export function usePageHead(page: PageName) {
  const { t, locale } = useI18n()
  const settings = useSiteSettings()

  useHead(() =>
    buildHead({
      settings,
      locale: locale.value,
      page,
      siteName: t('app.name'),
      title: t(`meta.${page}.title`),
      description: t(`meta.${page}.description`),
      image: {
        url: `${settings.siteUrl}${ogPath}`,
        width: ogWidth,
        height: ogHeight,
        alt: t('meta.imageAlt'),
      },
    }),
  )
}
