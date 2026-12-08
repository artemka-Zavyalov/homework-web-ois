<script setup lang="ts">
const user = useUser()
const connectionStatus = useLiveConnectionStatus()

async function logout() {
  await $fetch('/bff/logout', { method: 'POST' }).catch(() => {})
  user.value = null
  await navigateTo('/')
}
</script>

<template>
  <header class="header">
    <div class="container header__inner">
      <NuxtLink to="/" class="header__logo">WEB-ОИС</NuxtLink>
      <span class="header__tagline">студенческая афиша</span>
      <span
          class="header__status"
          :class="{ 'header__status--connected': connectionStatus === 'connected' }"
        >
          {{ connectionStatus === 'connected' ? '● на связи' : '○ переподключаемся…' }}
        </span>
      <nav class="header__nav">
        <template v-if="user">
          <NuxtLink v-if="user.role !== 'student'" to="/events/new">Создать</NuxtLink>
          <NuxtLink to="/me">Мои записи</NuxtLink>
          <span class="header__user">{{ user.full_name }}</span>
          <button class="header__logout" @click="logout">Выйти</button>
        </template>
        <NuxtLink v-else to="/login">Войти</NuxtLink>
      </nav>
    </div>
  </header>
</template>

<style scoped>
.header__status {
  font-size: 0.85rem;
  color: #fbbf24;
  margin-left: 1rem;
  user-select: none;
}
.header__status--connected {
  color: #4ade80;
}
</style>