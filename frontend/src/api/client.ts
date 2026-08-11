import axios, { type AxiosError, type InternalAxiosRequestConfig } from 'axios'

const defaultApiHost = window.location.hostname || 'localhost'
const apiBaseUrl = import.meta.env.VITE_API_BASE_URL || `http://${defaultApiHost}:8000/api/v1`

const ACCESS_TOKEN_KEY = 'lab-equipment.access-token'
const REFRESH_TOKEN_KEY = 'lab-equipment.refresh-token'

export const tokenStorage = {
  getAccess: () => localStorage.getItem(ACCESS_TOKEN_KEY),
  getRefresh: () => localStorage.getItem(REFRESH_TOKEN_KEY),
  set: (access: string, refresh?: string) => {
    localStorage.setItem(ACCESS_TOKEN_KEY, access)
    if (refresh) localStorage.setItem(REFRESH_TOKEN_KEY, refresh)
  },
  clear: () => {
    localStorage.removeItem(ACCESS_TOKEN_KEY)
    localStorage.removeItem(REFRESH_TOKEN_KEY)
  },
}

export const apiClient = axios.create({
  baseURL: apiBaseUrl,
  timeout: 20_000,
  headers: { 'Content-Type': 'application/json' },
})

apiClient.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const accessToken = tokenStorage.getAccess()
  if (accessToken) config.headers.Authorization = `Bearer ${accessToken}`
  return config
})

interface RetryableRequest extends InternalAxiosRequestConfig {
  _retry?: boolean
}

let refreshPromise: Promise<string> | null = null

apiClient.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const originalRequest = error.config as RetryableRequest | undefined
    const refreshToken = tokenStorage.getRefresh()
    if (error.response?.status !== 401 || !originalRequest || originalRequest._retry || !refreshToken) {
      return Promise.reject(error)
    }

    originalRequest._retry = true
    refreshPromise ??= axios
      .post<{ access: string; refresh?: string }>(`${apiBaseUrl}/auth/token/refresh/`, {
        refresh: refreshToken,
      })
      .then(({ data }) => {
        tokenStorage.set(data.access, data.refresh)
        return data.access
      })
      .catch((refreshError: unknown) => {
        tokenStorage.clear()
        window.dispatchEvent(new Event('auth:expired'))
        throw refreshError
      })
      .finally(() => {
        refreshPromise = null
      })

    const accessToken = await refreshPromise
    originalRequest.headers.Authorization = `Bearer ${accessToken}`
    return apiClient(originalRequest)
  },
)

export interface PaginatedResponse<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

export async function fetchAll<T>(path: string, params?: Record<string, unknown>): Promise<T[]> {
  const firstResponse = await apiClient.get<PaginatedResponse<T> | T[]>(path, { params })
  if (Array.isArray(firstResponse.data)) return firstResponse.data

  const items = [...firstResponse.data.results]
  let nextUrl = firstResponse.data.next
  while (nextUrl) {
    const response = await apiClient.get<PaginatedResponse<T>>(nextUrl)
    items.push(...response.data.results)
    nextUrl = response.data.next
  }
  return items
}

export function getApiErrorMessage(error: unknown): string {
  if (!axios.isAxiosError(error)) return 'An unexpected error occurred.'
  const data = error.response?.data
  if (typeof data === 'string') return data
  if (data && typeof data === 'object') {
    const detail = (data as { detail?: unknown }).detail
    if (typeof detail === 'string') return detail
    const firstValue = Object.values(data)[0]
    if (Array.isArray(firstValue) && firstValue.length > 0) return String(firstValue[0])
  }
  return error.message || 'The server could not complete the request.'
}
