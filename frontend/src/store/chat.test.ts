// @vitest-environment jsdom
import { afterEach, describe, expect, it } from 'vitest'

import {
  askRequest,
  canAsk,
  citationHref,
  citationIndex,
  clearThreadId,
  isAnswered,
  readSelectedDocs,
  readThreadId,
  writeSelectedDocs,
  writeThreadId,
} from './chat'
import type { ChatAnswer } from '../api/chat'

const GUIDELINE_ID = '7434ecc7-58ec-4925-9b93-cb4d507646ca'
const CHUNK_ID = '4f1d6e2a-1111-4222-8333-944455556666'
const THREAD_ID = '1c9c1f3e-0f0c-4c1a-9f43-7d6b70a0b6aa'

afterEach(() => {
  window.localStorage.clear()
})

function answer(overrides: Partial<ChatAnswer> = {}): ChatAnswer {
  return {
    status: 'answered',
    answer: 'Снижать до 140/90 [1].',
    citations: [
      {
        n: 1,
        chunk_id: CHUNK_ID,
        guideline_id: GUIDELINE_ID,
        guideline_version: 1,
        guideline_title: 'Гипертензия',
        section: '3.2. Целевые уровни',
        page: 9,
        quote: 'ниже 140/90 мм рт. ст.',
      },
    ],
    search: { expression: 'целевой уровень АД', rewritten: true, constraints_lost: 0 },
    searched_guidelines: [{ guideline_id: GUIDELINE_ID, title: 'Гипертензия', version: 1 }],
    thread_id: THREAD_ID,
    ...overrides,
  }
}

describe('выбранные документы в адресе', () => {
  it('читает список и отбрасывает пустые значения', () => {
    expect(readSelectedDocs(new URLSearchParams(`docs=${GUIDELINE_ID},,`))).toEqual([GUIDELINE_ID])
  })

  it('пустой параметр означает пустой выбор', () => {
    expect(readSelectedDocs(new URLSearchParams(''))).toEqual([])
  })

  it('снимает повторы: дважды выбранный документ не удваивается', () => {
    expect(readSelectedDocs(new URLSearchParams(`docs=${GUIDELINE_ID},${GUIDELINE_ID}`))).toEqual([
      GUIDELINE_ID,
    ])
  })

  it('записывает выбор и убирает параметр при пустом списке', () => {
    const written = writeSelectedDocs(new URLSearchParams('status=ready'), [GUIDELINE_ID])

    expect(written.get('docs')).toBe(GUIDELINE_ID)
    expect(written.get('status')).toBe('ready')
    expect(writeSelectedDocs(written, []).get('docs')).toBeNull()
  })
})

describe('готовность вопроса', () => {
  it('без документов спрашивать нельзя', () => {
    expect(canAsk('вопрос', [])).toBe(false)
  })

  it('с документом и текстом можно', () => {
    expect(canAsk('вопрос', [GUIDELINE_ID])).toBe(true)
  })

  it('пробелы вместо вопроса не считаются вопросом', () => {
    expect(canAsk('   ', [GUIDELINE_ID])).toBe(false)
  })
})

describe('тред диалога', () => {
  it('запоминает и забывает идентификатор треда', () => {
    expect(readThreadId()).toBeNull()

    writeThreadId(THREAD_ID)

    expect(readThreadId()).toBe(THREAD_ID)

    clearThreadId()

    expect(readThreadId()).toBeNull()
  })

  it('в запрос уходят выбранные документы, текст вопроса и тред', () => {
    const request = askRequest([GUIDELINE_ID], '  вопрос  ', THREAD_ID)

    expect(request.guideline_ids).toEqual([GUIDELINE_ID])
    expect(request.question).toBe('вопрос')
    expect(request.thread_id).toBe(THREAD_ID)
  })

  it('без треда запрос просит сервер начать новый', () => {
    expect(askRequest([GUIDELINE_ID], 'вопрос').thread_id).toBeUndefined()
  })
})

describe('ссылка на фрагмент', () => {
  it('ведёт в просмотрщик с идентификатором фрагмента', () => {
    expect(citationHref(GUIDELINE_ID, CHUNK_ID)).toBe(
      `/library/${GUIDELINE_ID}/view?chunk=${CHUNK_ID}`,
    )
  })
})

describe('номера источников', () => {
  it('собирает карту «номер → адрес фрагмента»', () => {
    const index = citationIndex(answer())

    expect(index.get(1)).toEqual({ guideline_id: GUIDELINE_ID, chunk_id: CHUNK_ID })
    expect(index.get(2)).toBeUndefined()
  })

  it('отказ не считается ответом', () => {
    expect(isAnswered(answer({ status: 'not_found', answer: null, citations: [] }))).toBe(false)
    expect(isAnswered(answer())).toBe(true)
  })
})
