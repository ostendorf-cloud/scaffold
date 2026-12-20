<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
const { t } = useI18n()
usePageHead('about')
</script>

<template>
  <section class="mx-auto max-w-4xl px-4 py-16 sm:px-6 sm:py-24">
    <h1 class="text-4xl font-semibold tracking-tight sm:text-5xl">{{ t('about.title') }}</h1>
    <p class="mt-4 max-w-2xl text-lg text-muted-foreground">{{ t('about.lead') }}</p>
    <h2 class="mt-12 text-2xl font-semibold tracking-tight">{{ t('about.edit.title') }}</h2>
    <p class="mt-3 max-w-2xl text-muted-foreground">{{ t('about.edit.text') }}</p>
  </section>
</template>
