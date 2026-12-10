import { describe, expect, it } from 'vitest'

import { formatDateTime, formatProgress, formatSize } from './format'

describe('formatSize', () => {
  it('показывает размер в бинарных единицах с запятой', () => {
    expect(formatSize(3_202_485)).toBe('3,1 МБ')
    expect(formatSize(2048)).toBe('2,0 КБ')
    expect(formatSize(1024 ** 3)).toBe('1,0 ГБ')
  })

  it('байты идут без дроби', () => {
    expect(formatSize(900)).toBe('900 Б')
    expect(formatSize(0)).toBe('0 Б')
  })

  it('отрицательный и нечисловой размер не превращаются в число с минусом', () => {
    expect(formatSize(-1)).toBe('—')
    expect(formatSize(Number.NaN)).toBe('—')
  })
})

describe('formatDateTime', () => {
  it('выдаёт дату и время в формате ДД.ММ.ГГГГ', () => {
    expect(formatDateTime('2026-10-08T15:54:15.575244Z')).toMatch(
      /^\d{2}\.\d{2}\.\d{4}, \d{2}:\d{2}$/,
    )
  })

  it('битую дату возвращает как есть', () => {
    expect(formatDateTime('не дата')).toBe('не дата')
  })
})

describe('formatProgress', () => {
  it('переводит долю в проценты', () => {
    expect(formatProgress(0)).toBe('0 %')
    expect(formatProgress(0.42)).toBe('42 %')
    expect(formatProgress(1)).toBe('100 %')
  })

  it('зажимает значение в границы', () => {
    expect(formatProgress(1.5)).toBe('100 %')
    expect(formatProgress(-0.2)).toBe('0 %')
  })
})
