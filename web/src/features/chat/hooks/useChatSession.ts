import { useCallback, useEffect, useRef, useState } from 'react'
import { chatApi } from '../api/chatApi'
import type { ChatMessage, ChatSession, ChatSessionSummary } from '../types/chat'

function createMessageId(prefix: string): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return `${prefix}-${crypto.randomUUID()}`
  }
  return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2)}`
}

export function useChatSession() {
  const [sessions, setSessions] = useState<ChatSessionSummary[]>([])
  const [session, setSession] = useState<ChatSession | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [streamingMessageId, setStreamingMessageId] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const abortRef = useRef<AbortController | null>(null)

  useEffect(() => {
    let isMounted = true
    const initialize = async () => {
      try {
        const availableSessions = await chatApi.listSessions()
        if (!isMounted) return
        setSessions(availableSessions)
        if (availableSessions.length > 0) {
          setSession(await chatApi.getSession(availableSessions[0].id))
        } else {
          setSession(await chatApi.createSession())
        }
      } catch (caught) {
        if (isMounted) {
          setError(caught instanceof Error ? caught.message : 'Erreur inconnue')
        }
      } finally {
        if (isMounted) setIsLoading(false)
      }
    }
    void initialize()
    return () => {
      isMounted = false
      abortRef.current?.abort()
    }
  }, [])

  const refreshSessions = useCallback(async () => {
    const availableSessions = await chatApi.listSessions()
    setSessions(availableSessions)
  }, [])

  const selectSession = useCallback(async (sessionId: string) => {
    setIsLoading(true)
    try {
      setSession(await chatApi.getSession(sessionId))
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Erreur inconnue')
    } finally {
      setIsLoading(false)
    }
  }, [])

  const createSession = useCallback(async () => {
    setIsLoading(true)
    setError(null)
    try {
      const created = await chatApi.createSession()
      setSession(created)
      await refreshSessions()
    } catch (caught) {
      const message = caught instanceof Error ? caught.message : 'Erreur inconnue'
      setError(message)
    } finally {
      setIsLoading(false)
    }
  }, [refreshSessions])

  const deleteSession = useCallback(async (sessionId: string) => {
    try {
      await chatApi.deleteSession(sessionId)
      setSession((current) => current?.id === sessionId ? null : current)
      await refreshSessions()
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Erreur inconnue')
    }
  }, [refreshSessions])

  const forkSession = useCallback(async (sessionId: string, messageId: string) => {
    const forked = await chatApi.forkSession(sessionId, messageId, 'Branche conversation')
    setSession(forked)
    await refreshSessions()
  }, [refreshSessions])

  const sendMessage = useCallback(async (content: string, checkpointId?: string) => {
    setIsLoading(true)
    setError(null)
    const abortController = new AbortController()
    abortRef.current?.abort()
    abortRef.current = abortController
    try {
      const activeSession = session ?? await chatApi.createSession()
      const userMessage: ChatMessage = {
        id: createMessageId('user'),
        role: 'user',
        content,
        timestamp: new Date().toISOString(),
      }
      const assistantId = createMessageId('assistant')
      const assistantMessage: ChatMessage = {
        id: assistantId,
        role: 'assistant',
        content: '',
        timestamp: new Date().toISOString(),
      }
      setSession((current) => {
        const base = current && current.id === activeSession.id ? current : activeSession
        return {
          ...base,
          messages: [...base.messages, userMessage, assistantMessage],
        }
      })
      setStreamingMessageId(assistantId)
      await chatApi.sendMessageStream(activeSession.id, content, {
        checkpointId,
        signal: abortController.signal,
        onToken: (token) => {
          setSession((current) => {
            if (!current || current.id !== activeSession.id) return current
            return {
              ...current,
              messages: current.messages.map((message) =>
                message.id === assistantId
                  ? { ...message, content: message.content + token }
                  : message
              ),
            }
          })
        },
      })
      try {
        const updated = await chatApi.getSession(activeSession.id)
        setSession(updated)
        await refreshSessions()
      } catch (caught) {
        setError(caught instanceof Error ? caught.message : 'Erreur inconnue')
      }
    } catch (caught) {
      setSession((current) => {
        if (!current) return current
        return {
          ...current,
          messages: current.messages.filter(
            (message) => !(message.role === 'assistant' && message.content === ''),
          ),
        }
      })
      const message = caught instanceof Error ? caught.message : 'Erreur inconnue'
      setError(message)
      throw caught
    } finally {
      setStreamingMessageId(null)
      setIsLoading(false)
      if (abortRef.current === abortController) {
        abortRef.current = null
      }
    }
  }, [refreshSessions, session])

  return {
    session,
    sessions,
    isLoading,
    streamingMessageId,
    error,
    selectSession,
    createSession,
    deleteSession,
    forkSession,
    sendMessage,
  }
}
