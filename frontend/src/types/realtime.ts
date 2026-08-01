export interface RealtimeEvent {
  event: string
  entity_type: string
  entity_id: string
  changes: Record<string, unknown>
  occurred_at?: string
}

export type RealtimeConnectionStatus = 'connecting' | 'connected' | 'disconnected'

export interface NotificationRecord {
  id: string
  level: 'info' | 'success' | 'warning' | 'error'
  title: string
  message: string
  link: string
  source_type: string
  source_id: string
  read_at: string | null
  is_read: boolean
  created_at: string
}

export interface NotificationStatistics {
  unread_count: number
  total_count: number
}
