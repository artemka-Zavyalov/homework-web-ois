import type { SeatsUpdate } from '~/types/api'

export default defineNuxtPlugin(() => {
  const live = useLiveSeats()
  const statuses = useLiveStatuses()
  const connectionStatus = useLiveConnectionStatus()

  onNuxtReady(() => {
    let source: EventSource | null = null
    let hideTimer: ReturnType<typeof setTimeout> | null = null

    function connect() {
      if (source) {
        source.close()
      }

      connectionStatus.value = 'reconnecting'
      source = new EventSource('/api/live/seats')

      // Обработка открытия соединения
      source.onopen = () => {
        if (source?.readyState === EventSource.OPEN) {
          connectionStatus.value = 'connected'
        }
      }

      // Обработка ошибки / переподключения
      source.onerror = () => {
        if (source?.readyState !== EventSource.OPEN) {
          connectionStatus.value = 'reconnecting'
        }
      }

      // Получение полного снимка мест при подключении
      source.addEventListener('snapshot', (message) => {
        const items: SeatsUpdate[] = JSON.parse(message.data)
        live.value = Object.fromEntries(items.map(item => [item.event_id, item.free_seats]))
      })

      // Получение отдельных изменений мест/статусов
      source.addEventListener('seats', (message) => {
        const data: SeatsUpdate = JSON.parse(message.data)
        live.value[data.event_id] = data.free_seats
        if (data.status) {
          statuses.value[data.event_id] = data.status
        }
      })
    }

    function disconnect() {
      if (source) {
        source.close()
        source = null
      }
      connectionStatus.value = 'reconnecting'
    }

    // Первоначальное подключение
    connect()

    // Page Visibility API: если вкладка скрыта больше 1 минуты — закрываем поток
    const SLEEP_TIMEOUT = 60_000 // 60 секунд

    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState === 'hidden') {
        hideTimer = setTimeout(() => {
          disconnect()
        }, SLEEP_TIMEOUT)
      } else {
        if (hideTimer) {
          clearTimeout(hideTimer)
          hideTimer = null
        }
        // Если поток был закрыт во время сна — открываем заново (придет свежий snapshot)
        if (!source) {
          connect()
        }
      }
    })
  })
})
