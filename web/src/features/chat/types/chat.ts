export type ChatRole = 'system' | 'user' | 'assistant'

export interface ChatMessage {
  id: string
  role: ChatRole
  content: string
  timestamp: string
  tokens?: number | null
  checkpointId?: string | null
}

export interface ChatSession {
  id: string
  userId: string
  title: string
  systemPrompt: string
  messages: ChatMessage[]
  currentBranch: string
  branches: Record<string, ChatMessage[]>
  createdAt: string
  updatedAt: string
  metadata: Record<string, unknown>
}

export interface ChatSessionSummary {
  id: string
  title: string
  currentBranch: string
  messageCount: number
  createdAt: string
  updatedAt: string
}

export interface GenerationOptions {
  maxTokens: number
  temperature: number
  topK: number | null
  topP: number
  repetitionPenalty: number
  stopSequences: string[]
  seed: number | null
  stream: boolean
}
