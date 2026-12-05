<script setup lang="ts">
import type { User } from '~/types/api'

const route = useRoute()
const user = useUser()

const fullName = ref('')
const email = ref('')
const password = ref('')

const errors = ref<{
  full_name?: string
  email?: string
  password?: string
  general?: string
}>({})

const pending = ref(false)

const next = computed(() => {
  const value = String(route.query.next ?? '/')
  return value.startsWith('/') && !value.startsWith('//') && !value.startsWith('/\\') ? value : '/'
})

const loginLink = computed(() => {
  return {
    path: '/login',
    query: route.query.next ? { next: route.query.next } : {},
  }
})

async function submit() {
  errors.value = {}
  pending.value = true

  try {
    user.value = await $fetch<User>('/bff/register', {
      method: 'POST',
      body: {
        full_name: fullName.value,
        email: email.value,
        password: password.value,
      },
    })
    await navigateTo(next.value)
  }
  catch (e: any) {
    const status = e.status || e.statusCode || e.response?.status
    const data = e.data || e.response?._data

    if (status === 409) {
      errors.value.email = 'Этот email уже зарегистрирован'
    }
    else if (status === 422 && Array.isArray(data?.detail)) {
      for (const err of data.detail) {
        const loc = Array.isArray(err.loc) ? err.loc : []
        const field = String(loc[loc.length - 1] ?? '')

        if (field === 'password') {
          errors.value.password = 'Пароль — не короче 15 символов'
        }
        else if (field === 'email') {
          errors.value.email = 'Проверьте адрес почты'
        }
        else if (field === 'full_name') {
          errors.value.full_name = 'Укажите имя'
        }
        else {
          errors.value.general = apiErrorMessage(e)
        }
      }
    }
    else {
      errors.value.general = apiErrorMessage(e)
    }
  }
  finally {
    pending.value = false
  }
}

useSeoMeta({ title: 'Регистрация', robots: 'noindex' })
</script>

<template>
  <form class="form" @submit.prevent="submit">
    <h1>Регистрация</h1>

    <label class="field">
      <span>Имя и фамилия</span>
      <input
        v-model="fullName"
        type="text"
        autocomplete="name"
        required
        :aria-invalid="errors.full_name ? 'true' : undefined"
      >
      <small v-if="errors.full_name" class="field__error" role="alert">{{ errors.full_name }}</small>
    </label>

    <label class="field">
      <span>Email</span>
      <input
        v-model="email"
        type="email"
        autocomplete="email"
        required
        :aria-invalid="errors.email ? 'true' : undefined"
      >
      <small v-if="errors.email" class="field__error" role="alert">{{ errors.email }}</small>
    </label>

    <label class="field">
      <span>Пароль</span>
      <input
        v-model="password"
        type="password"
        autocomplete="new-password"
        minlength="15"
        required
        :aria-invalid="errors.password ? 'true' : undefined"
      >
      <small v-if="errors.password" class="field__error" role="alert">{{ errors.password }}</small>
    </label>

    <p v-if="errors.general" class="form__error" role="alert">{{ errors.general }}</p>

    <button class="button" :disabled="pending">
      {{ pending ? 'Регистрируем…' : 'Зарегистрироваться' }}
    </button>

    <p class="form__sub">
      Уже есть аккаунт?
      <NuxtLink :to="loginLink">Войти</NuxtLink>
    </p>
  </form>
</template>

<style scoped>
.field__error {
  color: var(--pico-del-color, #c52f2f);
  display: block;
  margin-top: 0.25rem;
}

.form__sub {
  margin-top: 1rem;
  font-size: 0.9rem;
  text-align: center;
}
</style>