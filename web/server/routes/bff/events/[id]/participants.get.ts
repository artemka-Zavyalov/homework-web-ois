type ApiParticipant = {
  user_id: number
  full_name: string
  email: string
  created_at: string
}

export default defineEventHandler(async (event) => {
  const id = idParam(event)

  const res = await callApi<ApiParticipant[]>(event, `/api/events/${id}/registrations`, {
    method: 'GET',
  })

  if (res.status !== 200 || !Array.isArray(res.data)) {
    setResponseStatus(event, res.status)
    return res.data ?? null
  }

  // Email участников BFF не передаёт в браузер: на странице он не нужен (BR-10)
  return res.data.map(p => ({
    user_id: p.user_id,
    full_name: p.full_name,
    created_at: p.created_at,
  }))
})