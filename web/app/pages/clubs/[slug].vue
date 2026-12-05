<script setup lang="ts">
import type { Club, EventPage } from '~/types/api'

const route = useRoute()
const slug = route.params.slug as string
const requestUrl = useRequestURL()

const { data: club, error } = await useFetch<Club>(`/api/clubs/slug/${slug}`)

if (error.value || !club.value) {
  throw createError({
    statusCode: 404,
    statusMessage: 'Клуб не найден',
    fatal: true,
  })
}

const { data: eventsPage } = await useFetch<EventPage>('/api/events', {
  query: { club_id: club.value.id },
})

const events = computed(() => eventsPage.value?.items ?? [])

const siteUrl = requestUrl.origin
const pageUrl = `${siteUrl}/clubs/${slug}`
const ogImageUrl = `${siteUrl}/favicon.ico`

useSeoMeta({
  title: () => `${club.value?.name} — Клуб`,
  description: () => club.value?.description || `Мероприятия клуба ${club.value?.name}`,
  ogTitle: () => `${club.value?.name} — Клуб`,
  ogDescription: () => club.value?.description || `Мероприятия клуба ${club.value?.name}`,
  ogUrl: () => pageUrl,
  ogImage: () => ogImageUrl,
})
</script>

<template>
  <main v-if="club" class="club-page">
    <header class="club-header">
      <h1 class="club-title">{{ club.name }}</h1>
      <p v-if="club.description" class="club-description">
        {{ club.description }}
      </p>
    </header>

    <section class="club-events">
      <h2>Мероприятия</h2>

      <div v-if="events.length > 0" class="events-grid">
        <EventCard
          v-for="event in events"
          :key="event.id"
          :event="event"
        />
      </div>

      <p v-else class="empty-state">
        У клуба пока нет мероприятий
      </p>
    </section>
  </main>
</template>

<style scoped>
.club-page {
  max-width: 900px;
  margin: 0 auto;
  padding: 2rem 1rem;
}

.club-header {
  margin-bottom: 2.5rem;
}

.club-title {
  font-size: 2rem;
  font-weight: 700;
  margin-bottom: 0.75rem;
}

.club-description {
  font-size: 1.125rem;
  color: var(--color-text-muted, #4b5563);
  line-height: 1.6;
  white-space: pre-line;
}

.club-events h2 {
  font-size: 1.5rem;
  font-weight: 600;
  margin-bottom: 1.25rem;
}

.events-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 1.25rem;
}

.empty-state {
  color: var(--color-text-muted, #6b7280);
  font-style: italic;
  padding: 1.5rem 0;
}
</style>
