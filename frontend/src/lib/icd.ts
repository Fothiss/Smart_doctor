/**
 * Правила кодов МКБ-10 на клиенте.
 *
 * Повторяют серверные (`backend/app/services/icd.py`): опечатку нужно отклонить до отправки,
 * поэтому интерфейс не ждёт ответа сервера.
 */

import type { Guideline } from '../api/guidelines'

const ICD_CODE = /^[A-Z]\d{2}(\.\d{1,2})?$/

/** Подсказка формата рядом с полем ввода кода. */
export const ICD_FORMAT_HINT =
  'Код МКБ-10: заглавная латинская буква и две цифры, уточнение через точку — например I10 или I10.1'

/** Разобранный ввод: корректные коды по порядку и фрагменты, не похожие на код. */
export type ParsedIcd = {
  codes: string[]
  invalid: string[]
}

/** Привести код к каноническому виду; `null` — строка не является кодом МКБ-10. */
export function normalizeIcd(raw: string): string | null {
  const code = raw.trim().toUpperCase()
  return ICD_CODE.test(code) ? code : null
}

/**
 * Разобрать ввод с несколькими кодами.
 *
 * Пустые куски пропускаются: лишняя запятая не повод отказать. Дубликаты убираются с сохранением
 * порядка, а нераспознанные фрагменты попадают в `invalid`, не блокируя остальные.
 */
export function parseIcdInput(raw: string): ParsedIcd {
  const codes: string[] = []
  const invalid: string[] = []
  for (const part of raw.split(',')) {
    const candidate = part.trim()
    if (candidate === '') {
      continue
    }
    const code = normalizeIcd(candidate)
    if (code === null) {
      invalid.push(candidate)
    } else if (!codes.includes(code)) {
      codes.push(code)
    }
  }
  return { codes, invalid }
}

/** Совпадают ли коды с учётом уточнения: `I10` покрывает `I10.1` и наоборот, но не `I1`. */
export function icdMatches(stored: string, query: string): boolean {
  return (
    stored === query || stored.startsWith(`${query}.`) || query.startsWith(`${stored}.`)
  )
}

/** Поднять совпадающие по коду клинреки наверх, сохранив порядок остальных. */
export function sortByIcdMatch(items: readonly Guideline[], rawCode: string): Guideline[] {
  const query = normalizeIcd(rawCode)
  if (query === null) {
    return [...items]
  }
  const matched: Guideline[] = []
  const rest: Guideline[] = []
  for (const item of items) {
    const matches = (item.icd_codes ?? []).some((code) => icdMatches(code, query))
    if (matches) {
      matched.push(item)
    } else {
      rest.push(item)
    }
  }
  return [...matched, ...rest]
}
