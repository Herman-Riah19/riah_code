import { useCallback, useEffect, useState } from 'react'
import { chatApi } from '../api/chatApi'
import type { ChatSession, ChatSessionSummary } from '../types/chat'

export function useChatSession() {
  const [sessions, setSessions] = useState<ChatSessionSummary[]>([])
  const [session, setSession] = useState<ChatSession | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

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
    try {
      const activeSession = session ?? await chatApi.createSession()
      setSession(activeSession)
      const updated = await chatApi.sendMessage(activeSession.id, content, checkpointId)
      setSession(updated)
      try {
        await refreshSessions()
      } catch (caught) {
        setError(caught instanceof Error ? caught.message : 'Erreur inconnue')
      }
    } catch (caught) {
      const message = caught instanceof Error ? caught.message : 'Erreur inconnue'
      setError(message)
      throw caught
    } finally {
      setIsLoading(false)
    }
  }, [refreshSessions, session])

  return {
    session,
    sessions,
    isLoading,
    error,
    selectSession,
    createSession,
    deleteSession,
    forkSession,
    sendMessage,
  }
}
