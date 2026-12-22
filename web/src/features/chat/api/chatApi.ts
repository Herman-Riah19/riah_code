import type { ChatSession, ChatSessionSummary } from '../types/chat'

const API_ROOT = '/api/chat'
const AUTH_TOKEN = 'dev-token'

async function readErrorMessage(response: Response): Promise<string> {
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
  return message
}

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
    const message = await readErrorMessage(response)
    throw new Error(`Erreur chat (${response.status}): ${message}`)
  }
  if (response.status === 204) {
    return undefined as T
  }
  return await response.json() as T
}

export interface ChatStreamOptions {
  checkpointId?: string
  signal?: AbortSignal
  onToken: (token: string) => void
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
  async sendMessageStream(
    sessionId: string,
    content: string,
    options: ChatStreamOptions,
  ): Promise<void> {
    const response = await fetch(`${API_ROOT}/sessions/${sessionId}/messages`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${AUTH_TOKEN}`,
      },
      body: JSON.stringify({
        content,
        checkpointId: options.checkpointId,
        stream: true,
      }),
      signal: options.signal,
    })
    if (!response.ok) {
      const message = await readErrorMessage(response)
      throw new Error(`Erreur chat (${response.status}): ${message}`)
    }
    if (!response.body) {
      throw new Error('Le navigateur ne permet pas de lire le flux du chat')
    }

    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    const dispatchFrames = () => {
      let separator = /\r?\n\r?\n/.exec(buffer)
      while (separator) {
        const frame = buffer.slice(0, separator.index)
        buffer = buffer.slice(separator.index + separator[0].length)
        const data = frame
          .split(/\r?\n/)
          .filter((line) => line.startsWith('data:'))
          .map((line) => line.slice(5).trimStart())
          .join('\n')
        if (data) {
          if (data === '[DONE]') return
          let payload: unknown
          try {
            payload = JSON.parse(data) as unknown
          } catch {
            separator = /\r?\n\r?\n/.exec(buffer)
            continue
          }
          if (typeof payload === 'object' && payload !== null) {
            if ('type' in payload && payload.type === 'error' && 'message' in payload) {
              throw new Error(String(payload.message))
            }
            if (
              'type' in payload
              && payload.type === 'token'
              && 'content' in payload
              && typeof payload.content === 'string'
            ) {
              options.onToken(payload.content)
            }
          }
        }
        separator = /\r?\n\r?\n/.exec(buffer)
      }
    }

    try {
      while (!options.signal?.aborted) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        dispatchFrames()
      }
      buffer += decoder.decode()
      dispatchFrames()
    } finally {
      reader.releaseLock()
    }
  },
}
