import { createContext } from 'react'

import type { RealtimeConnectionStatus, RealtimeEvent } from '../types/realtime'

export interface RealtimeContextValue {
  status: RealtimeConnectionStatus
  lastEvent: RealtimeEvent | null
}

export const RealtimeContext = createContext<RealtimeContextValue | null>(null)
