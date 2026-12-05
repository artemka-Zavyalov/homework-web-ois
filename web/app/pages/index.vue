<script setup lang="ts">
import type { Club, EventPage } from '~/types/api'

const PAGE_SIZE = 6

const route = useRoute()
const config = useRuntimeConfig()

const clubId = computed(() => Number(route.query.club) || undefined)
const page = computed(() => Math.max(1, Number(route.query.page) || 1))
const isNext7Days = computed(() => route.query.days === '7')

function getTomskDate(date: Date) {
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Tomsk' }).format(date)
}

const dateFrom = computed(() => {
  if (!isNext7Days.value) return undefined
  return getTomskDate(new Date())
})

const dateTo = computed(() => {
  if (!isNext7Days.value) return undefined
  return getTomskDate(new Date(Date.now() + 7 * 24 * 60 * 60 * 1000))
})

const { data: clubs } = await useFetch<Club[]>('/api/clubs')

const { data: afisha, error } = await useFetch<EventPage>('/api/events', {
  query: {
    club_id: clubId,
    page,
    size: PAGE_SIZE,
    date_from: dateFrom,
    date_to: dateTo,
  },
})

if (error.value) {
  throw createError({ status: 502, statusText: 'Bad Gateway', message: 'Не удалось загрузить афишу', fatal: true })
}

const pages = computed(() => Math.ceil((afisha.value?.total ?? 0) / PAGE_SIZE))

function afishaLink(options: { club?: number | null; days?: string | null; page?: number } = {}) {
  const query: Record<string, string> = {}

  const c = options.club !== undefined ? options.club : clubId.value
  if (c) query.club = String(c)

  const d = options.days !== undefined ? options.days : (isNext7Days.value ? '7' : undefined)
  if (d) query.days = String(d)

  const p = options.page !== undefined ? options.page : 1
  if (p > 1) query.page = String(p)

  return { path: '/', query }
}

const description = 'Лекции, турниры, кино и мастер-классы студенческих клубов. Записаться можно онлайн.'
useSeoMeta({
  title: 'Афиша',
  description,
  ogTitle: 'Афиша студенческих клубов · WEB-ОИС',
  ogDescription: description,
  ogImage: `${config.public.siteUrl}/og-default.png`,
  ogUrl: config.public.siteUrl,
  ogType: 'website',
  ogLocale: 'ru_RU',
  twitterCard: 'summary_large_image',
})
</script>

<template>
  <div>
    <h1>Афиша</h1>

    <nav class="filters" aria-label="Клубы">
      <NuxtLink :to="afishaLink({ club: null, page: 1 })" class="chip" :class="{ 'chip--active': !clubId }">
        Все
      </NuxtLink>
      <NuxtLink
        v-for="club in clubs"
        :key="club.id"
        :to="afishaLink({ club: club.id, page: 1 })"
        class="chip"
        :class="{ 'chip--active': club.id === clubId }"
      >
        {{ club.name }}
      </NuxtLink>
    </nav>

    <nav class="filters" aria-label="Даты" style="margin-top: 0.5rem;">
      <NuxtLink :to="afishaLink({ days: null, page: 1 })" class="chip" :class="{ 'chip--active': !isNext7Days }">
        Все даты
      </NuxtLink>
      <NuxtLink :to="afishaLink({ days: '7', page: 1 })" class="chip" :class="{ 'chip--active': isNext7Days }">
        Ближайшие 7 дней
      </NuxtLink>
    </nav>

    <p v-if="!afisha?.items.length" class="empty">Здесь пока пусто — загляните позже.</p>

    <div v-else class="grid">
      <EventCard v-for="event in afisha.items" :key="event.id" :event="event" />
    </div>

    <nav v-if="pages > 1" class="pager" aria-label="Страницы">
      <NuxtLink v-if="page > 1" :to="afishaLink({ page: page - 1 })">← Раньше</NuxtLink>
      <span>Страница {{ page }} из {{ pages }}</span>
      <NuxtLink v-if="page < pages" :to="afishaLink({ page: page + 1 })">Позже →</NuxtLink>
    </nav>
  </div>
</template>