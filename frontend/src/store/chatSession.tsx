/**
 * Сессия чата: лента в памяти приложения плюс восстановление треда с сервера.
 *
 * Лента переживает переходы между разделами без перезагрузки, а после перезагрузки
 * восстанавливается из сервера по идентификатору треда. Поэтому состояние поднято выше
 * маршрутов: экран чата размонтируется, а провайдер остаётся.
 */

import {
  type ReactNode,
  createContext,
  useCallback,
  useContext,
  useMemo,
  useState,
} from 'react'

import type { ChatEntry } from './chat'

export type ChatSession = {
  entries: ChatEntry[]
  /** Черновик вопроса: переход в библиотеку не должен стирать набранное. */
  draft: string
  append: (entry: ChatEntry) => void
  /** Заменить ленту восстановленными ходами треда. */
  replace: (entries: ChatEntry[]) => void
  setDraft: (value: string) => void
  reset: () => void
}

const ChatSessionContext = createContext<ChatSession | null>(null)

export function ChatSessionProvider({ children }: { children: ReactNode }) {
  const [entries, setEntries] = useState<ChatEntry[]>([])
  const [draft, setDraft] = useState('')

  const append = useCallback((entry: ChatEntry) => {
    setEntries((current) => [...current, entry])
  }, [])

  const replace = useCallback((next: ChatEntry[]) => {
    setEntries(next)
  }, [])

  const reset = useCallback(() => {
    setEntries([])
    setDraft('')
  }, [])

  const value = useMemo<ChatSession>(
    () => ({ entries, draft, append, replace, setDraft, reset }),
    [entries, draft, append, replace, reset],
  )

  return <ChatSessionContext.Provider value={value}>{children}</ChatSessionContext.Provider>
}

/** Доступ к сессии чата; вне провайдера — ошибка конфигурации, а не пустой чат. */
export function useChatSession(): ChatSession {
  const session = useContext(ChatSessionContext)
  if (session === null) {
    throw new Error('useChatSession must be used inside ChatSessionProvider')
  }
  return session
}
