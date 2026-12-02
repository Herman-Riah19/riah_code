import type { ChatSession, ChatSessionSummary } from '../types/chat'

const API_ROOT = '/api/chat'
const AUTH_TOKEN = 'dev-token'

async function request<T>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  const response = await fetch(`${API_ROOT}${path}`, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${AUTH_TOKEN}`,
      ...init.headers,
    },
  })
  if (!response.ok) {
    let message = response.statusText || 'Erreur de communication avec le serveur'
    try {
      const payload: unknown = await response.json()
      if (
        typeof payload === 'object'
        && payload !== null
        && 'error' in payload
        && typeof payload.error === 'object'
        && payload.error !== null
        && 'message' in payload.error
        && typeof payload.error.message === 'string'
      ) {
        message = payload.error.message
      }
    } catch {
      // The gateway may return a non-JSON error page.
    }
    throw new Error(`Erreur chat (${response.status}): ${message}`)
  }
  if (response.status === 204) {
    return undefined as T
  }
  return await response.json() as T
}

export const chatApi = {
  listSessions: (limit = 50) =>
    request<ChatSessionSummary[]>(`/sessions?limit=${limit}`),
  createSession: (title?: string, systemPrompt?: string) =>
    request<ChatSession>('/sessions', {
      method: 'POST',
      body: JSON.stringify({ title, systemPrompt }),
    }),
  getSession: (sessionId: string) =>
    request<ChatSession>(`/sessions/${sessionId}`),
  deleteSession: (sessionId: string) =>
    request<void>(`/sessions/${sessionId}`, { method: 'DELETE' }),
  renameSession: (sessionId: string, title: string) =>
    request<ChatSession>(`/sessions/${sessionId}`, {
      method: 'PATCH',
      body: JSON.stringify({ title }),
    }),
  forkSession: (sessionId: string, messageId: string, title: string) =>
    request<ChatSession>(`/sessions/${sessionId}/fork`, {
      method: 'POST',
      body: JSON.stringify({ messageId, title }),
    }),
  sendMessage: (sessionId: string, content: string, checkpointId?: string) =>
    request<ChatSession>(
      `/sessions/${sessionId}/messages`,
      {
        method: 'POST',
        body: JSON.stringify({
          content,
          checkpointId,
          stream: false,
        }),
      },
    ),
}
