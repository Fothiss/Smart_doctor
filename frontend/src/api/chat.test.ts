import { afterEach, describe, expect, it, vi } from 'vitest'

import { askChat, fetchThread } from './chat'
import { ApiError } from './client'

const GUIDELINE_ID = '7434ecc7-58ec-4925-9b93-cb4d507646ca'
const THREAD_ID = '1c9c1f3e-0f0c-4c1a-9f43-7d6b70a0b6aa'

afterEach(() => {
  vi.unstubAllGlobals()
})

function stubFetch(response: { status: number; body: string }) {
  const fetchMock = vi.fn(async () => new Response(response.body, { status: response.status }))
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

describe('askChat', () => {
  it('отправляет вопрос на сервер и возвращает разобранный ответ', async () => {
    const fetchMock = stubFetch({
      status: 200,
      body: JSON.stringify({
        status: 'answered',
        answer: 'ответ [1]',
        citations: [],
        search: { expression: 'тезис', rewritten: true, constraints_lost: 0 },
        searched_guidelines: [],
      }),
    })

    const answer = await askChat({ guideline_ids: [GUIDELINE_ID], question: 'вопрос' })

    expect(answer.status).toBe('answered')
    expect(fetchMock).toHaveBeenCalledTimes(1)
    const [path, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit]
    expect(path).toBe('/api/chat/ask')
    expect(JSON.parse(String(init.body))).toMatchObject({ question: 'вопрос' })
  })

  it('отказ модели превращается в читаемую ошибку', async () => {
    stubFetch({ status: 502, body: JSON.stringify({ detail: 'GigaChat request failed' }) })

    await expect(askChat({ guideline_ids: [GUIDELINE_ID], question: 'вопрос' })).rejects.toThrow(
      new ApiError(502, 'GigaChat request failed'),
    )
  })
})

describe('fetchThread', () => {
  it('читает ленту треда по идентификатору', async () => {
    const fetchMock = stubFetch({
      status: 200,
      body: JSON.stringify({ thread_id: THREAD_ID, turns: [] }),
    })

    const thread = await fetchThread(THREAD_ID)

    expect(thread.thread_id).toBe(THREAD_ID)
    const [path] = fetchMock.mock.calls[0] as unknown as [string]
    expect(path).toBe(`/api/chat/threads/${THREAD_ID}`)
  })

  it('неизвестный тред приходит как 404', async () => {
    stubFetch({ status: 404, body: JSON.stringify({ detail: 'chat thread not found' }) })

    await expect(fetchThread(THREAD_ID)).rejects.toMatchObject({ status: 404 })
  })
})
