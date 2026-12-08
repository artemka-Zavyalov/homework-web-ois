import type { MaybeRefOrGetter } from 'vue'
import type { EventItem } from '~/types/api'

export const useLiveSeats = () => useState<Record<number, number>>('live-seats', () => ({}))
export const useLiveStatuses = () => useState<Record<number, string>>('live-statuses', () => ({}))

export function useFreeSeats(event: MaybeRefOrGetter<Pick<EventItem, 'id' | 'free_seats'>>) {
  const live = useLiveSeats()
  return computed(() => {
    const item = toValue(event)
    if (!item) return 0
    return live.value[item.id] ?? item.free_seats
  })
}

export function useEventStatus(event: MaybeRefOrGetter<Pick<EventItem, 'id' | 'status'>>) {
  const statuses = useLiveStatuses()
  return computed(() => {
    const item = toValue(event)
    if (!item) return ''
    return statuses.value[item.id] ?? item.status
  })
}

export type LiveConnectionState = 'connected' | 'reconnecting'
export const useLiveConnectionStatus = () => useState<LiveConnectionState>('live-connection-status', () => 'reconnecting')