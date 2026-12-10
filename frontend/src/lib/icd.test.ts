import { describe, expect, it } from 'vitest'

import type { Guideline } from '../api/guidelines'
import { icdMatches, normalizeIcd, parseIcdInput, sortByIcdMatch } from './icd'

function guideline(id: string, codes: string[]): Guideline {
  return {
    guideline_id: id,
    version: 1,
    title: id,
    filename: `${id}.pdf`,
    size_bytes: 1,
    sha256: '0'.repeat(64),
    status: 'ready',
    created_at: '2026-10-08T15:54:15Z',
    error: null,
    icd_codes: codes,
  }
}

describe('normalizeIcd', () => {
  it('поднимает регистр и обрезает края', () => {
    expect(normalizeIcd(' i10 ')).toBe('I10')
    expect(normalizeIcd('i10.1')).toBe('I10.1')
  })

  it('отвергает строки вне формата', () => {
    expect(normalizeIcd('')).toBeNull()
    expect(normalizeIcd('I1')).toBeNull()
    expect(normalizeIcd('10')).toBeNull()
    expect(normalizeIcd('гипертензия')).toBeNull()
    expect(normalizeIcd('I100')).toBeNull()
    expect(normalizeIcd('I10.123')).toBeNull()
  })
})

describe('icdMatches', () => {
  it('учитывает уточнение кода в обе стороны', () => {
    expect(icdMatches('I10', 'I10.1')).toBe(true)
    expect(icdMatches('I10.1', 'I10')).toBe(true)
    expect(icdMatches('I10', 'I10')).toBe(true)
  })

  it('не считает префикс совпадением', () => {
    expect(icdMatches('I10', 'I1')).toBe(false)
    expect(icdMatches('I10', 'I15')).toBe(false)
  })
})

describe('parseIcdInput', () => {
  it('разбирает несколько кодов через запятую и убирает повторы', () => {
    expect(parseIcdInput('i10, I15, I10')).toEqual({ codes: ['I10', 'I15'], invalid: [] })
  })

  it('пустой ввод не даёт ни кодов, ни ошибок', () => {
    expect(parseIcdInput('')).toEqual({ codes: [], invalid: [] })
    expect(parseIcdInput(' , ')).toEqual({ codes: [], invalid: [] })
  })

  it('собирает нераспознанные фрагменты, не теряя корректные', () => {
    expect(parseIcdInput('I10,, гипертензия')).toEqual({
      codes: ['I10'],
      invalid: ['гипертензия'],
    })
  })
})

describe('sortByIcdMatch', () => {
  const items = [guideline('a', ['I15']), guideline('b', ['I10.1']), guideline('c', ['I10'])]

  it('поднимает совпадающие по коду, сохраняя порядок остальных', () => {
    expect(sortByIcdMatch(items, 'i10').map((item) => item.guideline_id)).toEqual(['b', 'c', 'a'])
  })

  it('без кода порядок не меняется', () => {
    expect(sortByIcdMatch(items, '').map((item) => item.guideline_id)).toEqual(['a', 'b', 'c'])
    expect(sortByIcdMatch(items, 'мусор').map((item) => item.guideline_id)).toEqual(['a', 'b', 'c'])
  })

  it('не мутирует исходный список', () => {
    const source = [...items]

    sortByIcdMatch(items, 'I10')

    expect(items.map((item) => item.guideline_id)).toEqual(source.map((item) => item.guideline_id))
  })
})
