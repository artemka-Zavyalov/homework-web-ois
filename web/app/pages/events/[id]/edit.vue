<script setup lang="ts">
import type { EventItem } from '~/types/api'

const route = useRoute()
const user = useUser()

const { data: event, error } = await useFetch<EventItem>(() => `/api/events/${route.params.id}`)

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

if (!canManage.value) {
  throw createError({
    status: 403,
    statusText: 'Forbidden',
    message: 'Редактировать мероприятие могут администратор и организаторы клуба',
    fatal: true,
  })
}

useSeoMeta({ title: () => `Изменение: ${event.value?.title}`, robots: 'noindex' })
</script>

<template>
  <EventForm v-if="event" :event="event" />
</template>