export default defineEventHandler(async (event) => {
  const body = await readBody(event)

  // 1. Регистрация нового пользователя
  const reg = await callApi(event, '/api/auth/register', {
    method: 'POST',
    body: {
      email: body.email,
      full_name: body.full_name,
      password: body.password,
    },
  })

  // Если регистрация завершилась ошибкой (409, 422 и т.д.) — возвращаем её статус и тело
  if (reg.status >= 400) {
    setResponseStatus(event, reg.status)
    return reg.data ?? null
  }

  // 2. Автоматический вход (callApi сам перенесёт заголовок set-cookie в ответ браузеру)
  const login = await callApi(event, '/api/auth/login', {
    method: 'POST',
    body: {
      email: body.email,
      password: body.password,
    },
  })

  setResponseStatus(event, login.status)
  return login.data ?? null
})