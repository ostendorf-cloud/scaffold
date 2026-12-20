// SPDX-License-Identifier: Apache-2.0

// `task og-image:site`: makes the picture for link previews, 1200 by 630 pixels, saved as PNG.
//
// The picture shows the mark of the site on a plain background and no text, so it holds for both
// languages and for any name. It is drawn as SVG. The file is committed: a build needs no font.
// Run the script again after the mark changed.
import { mkdir } from 'node:fs/promises'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import sharp from 'sharp'
import { ogHeight, ogPath, ogWidth } from '../shared/og.ts'

const publicDir = fileURLToPath(new URL('../public', import.meta.url))

// The colors of the light theme of the site. This script is the only place besides the token file.
const background = '#ffffff'
const accent = '#b61537'

const scale = 14
const size = 32 * scale
const x = (ogWidth - size) / 2
const y = (ogHeight - size) / 2

const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${ogWidth}" height="${ogHeight}" viewBox="0 0 ${ogWidth} ${ogHeight}">
<rect width="${ogWidth}" height="${ogHeight}" fill="${background}"/>
<g transform="translate(${x} ${y}) scale(${scale})" fill="none" stroke="${accent}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M9 4h10l6 6v16a2 2 0 0 1-2 2H9a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z"/><path d="M19 4v6h6"/><path d="M11.5 22h9"/><path d="M11.5 17h9"/></g>
</svg>`

const target = join(publicDir, ogPath)
await mkdir(join(target, '..'), { recursive: true })
await sharp(Buffer.from(svg)).png({ compressionLevel: 9 }).toFile(target)
console.log(`og-image: ${target}`)
