export function json(method: 'POST' | 'PUT', body: unknown): RequestInit {
  return { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }
}

const keyName = 'breachlab-key'

export function launchKey(): string {
  if (location.hash.startsWith('#start=')) {
    const ticket = location.hash.slice(7)
    history.replaceState(null, '', location.pathname)
    return 'start:' + ticket
  }
  if (location.hash.startsWith('#key=')) {
    const key = location.hash.slice(5)
    history.replaceState(null, '', location.pathname)
    return key
  }
  return sessionStorage.getItem(keyName) ?? ''
}

export function hasKey() {
  return Boolean(sessionStorage.getItem(keyName))
}

export function setKey(key: string) {
  if (key) sessionStorage.setItem(keyName, key)
  else sessionStorage.removeItem(keyName)
}

export class ApiError extends Error {
  status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

export async function request<T>(path: string, options: RequestInit = {}, key = sessionStorage.getItem(keyName)): Promise<T> {
  const headers = new Headers(options.headers)
  headers.set('Authorization', 'Bearer ' + key)
  let response: Response
  try {
    response = await fetch('/api/' + path, { ...options, headers, redirect: 'error', credentials: 'omit' })
  } catch {
    throw new ApiError(0, 'Cannot reach the local server. Check the terminal and try again.')
  }
  const data = await response.json().catch(() => null)
  if (!response.ok || !data) {
    if (response.status === 401) window.dispatchEvent(new Event('session-expired'))
    throw new ApiError(response.status, data?.detail ?? 'Unexpected server response. Check the local server.')
  }
  return data as T
}
