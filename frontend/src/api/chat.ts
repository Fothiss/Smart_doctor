/** Клиент чата по клинрекам; типы берутся из сгенерированной схемы. */

import { getJson, postJson } from './client'
import type { components } from './schema'

export type ChatAskRequest = components['schemas']['ChatAskRequest']
export type ChatAnswer = components['schemas']['ChatAnswer']
export type ChatCitation = components['schemas']['Citation']
export type ChatGuidelineRef = components['schemas']['ChatGuidelineRef']
export type ChatStatus = components['schemas']['ChatStatus']
export type ChatThread = components['schemas']['ChatThread']
export type ChatTurn = components['schemas']['ChatTurn']

/** Адрес вопроса по выбранным клинрекам. */
export const CHAT_ASK_PATH = '/api/chat/ask'

/** База адреса ленты треда. */
export const CHAT_THREAD_PATH = '/api/chat/threads'

/**
 * Задать вопрос по выбранным клинрекам.
 *
 * Ответ приходит целиком: статус `answered` с подтверждёнными ссылками либо `not_found`.
 * Отказ по существу вопроса — не ошибка транспорта, поэтому разбирается вызывающим.
 */
export async function askChat(body: ChatAskRequest, init?: RequestInit): Promise<ChatAnswer> {
  return postJson<ChatAnswer>(CHAT_ASK_PATH, body, init)
}

/** Прочитать ленту треда: по ней восстанавливается разговор после перезагрузки. */
export async function fetchThread(threadId: string, init?: RequestInit): Promise<ChatThread> {
  return getJson<ChatThread>(`${CHAT_THREAD_PATH}/${encodeURIComponent(threadId)}`, init)
}
