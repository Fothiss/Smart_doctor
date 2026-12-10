import { describe, expect, it } from 'vitest'

import type { Guideline } from '../api/guidelines'
import { matchesGuidelineQuery } from './guidelineSearch'

const GUIDELINE: Guideline = {
  guideline_id: '5fc51635-7cdf-4efe-99dd-fa7028434376',
  version: 1,
  title: 'Артериальная гипертензия у взрослых',
  filename: 'КР62_3.pdf',
  size_bytes: 1024,
  sha256: '0'.repeat(64),
  status: 'ready',
  created_at: '2026-10-08T15:54:15Z',
  error: null,
  icd_codes: ['I10', 'I15'],
}

describe('matchesGuidelineQuery', () => {
  it('находит по названию без учёта регистра', () => {
    expect(matchesGuidelineQuery(GUIDELINE, 'гипертензия')).toBe(true)
    expect(matchesGuidelineQuery(GUIDELINE, 'ГИПЕРТЕНЗИЯ')).toBe(true)
  })

  it('находит по имени файла и коду МКБ', () => {
    expect(matchesGuidelineQuery(GUIDELINE, 'КР62')).toBe(true)
    expect(matchesGuidelineQuery(GUIDELINE, 'i15')).toBe(true)
  })

  it('требует все слова запроса, но в любом порядке', () => {
    expect(matchesGuidelineQuery(GUIDELINE, 'взрослых гипертензия')).toBe(true)
    expect(matchesGuidelineQuery(GUIDELINE, 'гипертензия диабет')).toBe(false)
  })

  it('пустой запрос совпадает со всем', () => {
    expect(matchesGuidelineQuery(GUIDELINE, '')).toBe(true)
    expect(matchesGuidelineQuery(GUIDELINE, '   ')).toBe(true)
  })

  it('клинрек без кодов МКБ ищется по названию', () => {
    expect(matchesGuidelineQuery({ ...GUIDELINE, icd_codes: [] }, 'гипертензия')).toBe(true)
    expect(matchesGuidelineQuery({ ...GUIDELINE, icd_codes: [] }, 'I10')).toBe(false)
  })
})
