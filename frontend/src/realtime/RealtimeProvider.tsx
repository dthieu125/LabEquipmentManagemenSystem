import { type ReactNode, useEffect, useMemo, useState } from 'react'

import { tokenStorage } from '../api/client'
import type { RealtimeConnectionStatus, RealtimeEvent } from '../types/realtime'
import { RealtimeContext } from './context'

interface RealtimeProviderProps {
  children: ReactNode
}

const defaultWebSocketHost = window.location.hostname || 'localhost'
const configuredBaseUrl = import.meta.env.VITE_WS_BASE_URL || `ws://${defaultWebSocketHost}:8000/ws`

function eventsUrl(accessToken: string): string {
  const baseUrl = configuredBaseUrl.replace(/\/$/, '').replace(/\/ws$/, '')
  return `${baseUrl}/ws/events/?token=${encodeURIComponent(accessToken)}`
}

export function RealtimeProvider({ children }: RealtimeProviderProps) {
  const [status, setStatus] = useState<RealtimeConnectionStatus>('connecting')
  const [lastEvent, setLastEvent] = useState<RealtimeEvent | null>(null)

  useEffect(() => {
    let socket: WebSocket | null = null
    let retryTimer: number | undefined
    let stopped = false
    let retryDelay = 1000

    const connect = () => {
      const token = tokenStorage.getAccess()
      if (!token || stopped) {
        setStatus('disconnected')
        return
      }
      setStatus('connecting')
      socket = new WebSocket(eventsUrl(token))
      socket.onopen = () => {
        retryDelay = 1000
        setStatus('connected')
      }
      socket.onmessage = (message) => {
        try {
          setLastEvent(JSON.parse(message.data) as RealtimeEvent)
        } catch {
          // Ignore malformed server frames; valid domain events remain unaffected.
        }
      }
      socket.onerror = () => socket?.close()
      socket.onclose = () => {
        if (stopped) return
        setStatus('disconnected')
        retryTimer = window.setTimeout(connect, retryDelay)
        retryDelay = Math.min(retryDelay * 2, 15_000)
      }
    }

    connect()
    return () => {
      stopped = true
      if (retryTimer) window.clearTimeout(retryTimer)
      socket?.close()
    }
  }, [])

  const value = useMemo(() => ({ status, lastEvent }), [lastEvent, status])
  return <RealtimeContext.Provider value={value}>{children}</RealtimeContext.Provider>
}
