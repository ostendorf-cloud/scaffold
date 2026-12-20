<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
// The page is thin: it sets the head and shows its text.
const { t } = useI18n()
const localePath = useLocalePath()
usePageHead('home')
</script>

<template>
  <section class="mx-auto max-w-4xl px-4 py-16 sm:px-6 sm:py-24">
    <h1 class="text-4xl font-semibold tracking-tight sm:text-5xl">{{ t('home.title') }}</h1>
    <p class="mt-4 max-w-2xl text-lg text-muted-foreground">{{ t('home.lead') }}</p>
    <div class="mt-8">
      <UiButton as-child>
        <NuxtLink :to="localePath('/about')">{{ t('home.more') }}</NuxtLink>
      </UiButton>
    </div>
  </section>
</template>
