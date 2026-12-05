<script setup lang="ts">
import type { EventItem } from '~/types/api'

type Participant = {
  user_id: number
  full_name: string
  created_at: string
}

const route = useRoute()
const config = useRuntimeConfig()
const user = useUser()

const { data: event, error, refresh: refreshEvent } = await useFetch<EventItem>(() => `/api/events/${route.params.id}`)

if (error.value) {
  const notFound = error.value.status === 404 || error.value.status === 422
  throw createError({
    status: notFound ? 404 : 502,
    statusText: notFound ? 'Not Found' : 'Bad Gateway',
    message: notFound ? 'Такого мероприятия нет' : 'Не удалось загрузить мероприятие',
    fatal: true,
  })
}

// Проверка прав: администратор или организатор клуба этого мероприятия
const canManage = computed(() => {
  if (!user.value || !event.value) return false
  if (user.value.role === 'admin') return true
  if (user.value.role === 'organizer') {
    const eventClubId = event.value.club?.id ?? event.value.club_id
    return user.value.clubs?.some(c => c.id === eventClubId)
  }
  return false
})

// Запрос участников только в браузере (server: false), чтобы список не попадал в серверный HTML
const { data: participants, status: participantsStatus, refresh: refreshParticipants } = await useFetch<Participant[]>(
  () => `/bff/events/${route.params.id}/participants`,
  {
    server: false,
    immediate: Boolean(canManage.value),
    watch: [canManage],
  },
)

async function onRegistrationChanged() {
  await refreshEvent()
  if (canManage.value) {
    await refreshParticipants()
  }
}

// Форматирование времени записи по часовому поясу Томска
function formatRegisteredAt(iso: string) {
  return new Intl.DateTimeFormat('ru-RU', {
    timeZone: 'Asia/Tomsk',
    day: 'numeric',
    month: 'long',
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(iso))
}

const STATUS: Record<string, string> = {
  pending: 'На модерации',
  rejected: 'Отклонено',
  cancelled: 'Отменено',
}

const when = computed(() =>
  event.value ? `${formatDate(event.value.starts_at)}, ${formatTimeRange(event.value.starts_at, event.value.ends_at)}` : '',
)

const description = computed(() =>
  event.value ? `${when.value}, ${event.value.room.name}. ${event.value.description}` : '',
)

useSeoMeta({
  title: () => event.value?.title,
  description,
  ogTitle: () => event.value?.title,
  ogDescription: description,
  ogImage: `${config.public.siteUrl}/og-default.png`,
  ogImageWidth: 1200,
  ogImageHeight: 630,
  ogUrl: () => `${config.public.siteUrl}/events/${route.params.id}`,
  ogType: 'website',
  ogSiteName: 'WEB-ОИС',
  ogLocale: 'ru_RU',
  twitterCard: 'summary_large_image',
})
</script>

<template>
  <article v-if="event" class="event">
    <div class="event__top">
      <NuxtLink to="/" class="back">← Вся афиша</NuxtLink>
      <NuxtLink v-if="canManage" :to="`/events/${event.id}/edit`" class="button button--secondary">
        Изменить
      </NuxtLink>
    </div>

    <p class="card__club">{{ event.club?.name }}</p>
    <h1>{{ event.title }}</h1>

    <dl class="facts">
      <dt>Когда</dt>
      <dd>{{ when }}</dd>
      <dt>Где</dt>
      <dd>{{ event.room?.name }}, {{ event.room?.building }}</dd>
      <dt>Места</dt>
      <dd class="seats" :class="{ 'seats--none': event.free_seats <= 0 }">
        {{ seatsLabel(event.free_seats) }} из {{ event.capacity }}
      </dd>
    </dl>

    <p class="event__description">{{ event.description }}</p>

    <RegisterButton v-if="event.status === 'published'" :event="event" @changed="onRegistrationChanged" />

        <!-- Блок «Участники» только для организатора клуба и администратора -->
    <section v-if="canManage" class="participants">
      <h2>Участники ({{ participants?.length ?? 0 }})</h2>
      <p v-if="participantsStatus !== 'success'" class="muted">Загрузка списка участников…</p>
      <p v-else-if="!participants || participants.length === 0" class="muted">На это мероприятие пока никто не записался.</p>
      <ul v-else class="participants__list">
        <li v-for="p in participants" :key="p.user_id" class="participants__item">
          <span class="participants__name">{{ p.full_name }}</span>
          <span class="participants__time">{{ formatRegisteredAt(p.created_at) }}</span>
        </li>
      </ul>
    </section>
  </article>
</template>

<style scoped>
.event__top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 1rem;
}

.participants {
  margin-top: 2.5rem;
  padding-top: 1.5rem;
  border-top: 1px solid var(--pico-muted-border-color, #e2e8f0);
}

.participants h2 {
  font-size: 1.25rem;
  margin-bottom: 1rem;
}

.participants__list {
  list-style: none;
  padding: 0;
  margin: 0;
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.participants__item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0.6rem 0.85rem;
  background-color: var(--pico-card-background-color, #f8fafc);
  border-radius: 0.375rem;
  border: 1px solid var(--pico-muted-border-color, #e2e8f0);
}

.participants__name {
  font-weight: 500;
}

.participants__time {
  font-size: 0.875rem;
  color: var(--pico-muted-color, #64748b);
}

.muted {
  color: var(--pico-muted-color, #64748b);
}
</style>