<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
// Sets data-theme-preference on the html element from the stored choice, before the first paint:
// the color mode control shows the right icon in the prerendered page. It is a file of its own,
// so the page needs no inline script for it.
useHead({
  script: [{ src: '/theme-preference.js' }],
  link: [{ rel: 'icon', type: 'image/svg+xml', href: '/favicon.svg' }],
})
</script>

<template>
  <NuxtRouteAnnouncer />
  <NuxtLayout>
    <NuxtPage />
  </NuxtLayout>
</template>
