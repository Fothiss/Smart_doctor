/** Поиск по клинрекам в выборе документов. */

import type { Guideline } from '../api/guidelines'

/**
 * Совпадает ли клинрек с поисковым запросом.
 *
 * Ищем по названию, имени файла и кодам МКБ: врач ищет документ любым из них. Запрос режется на
 * слова, и каждое должно найтись хотя бы в одном поле — порядок слов не важен. Пустой запрос
 * совпадает со всем: так ведёт себя комбобокс с очищенным поиском.
 */
export function matchesGuidelineQuery(guideline: Guideline, needle: string): boolean {
  const words = needle
    .toLowerCase()
    .split(/\s+/)
    .filter((word) => word !== '')
  if (words.length === 0) {
    return true
  }
  const haystack = [guideline.title, guideline.filename, ...(guideline.icd_codes ?? [])]
    .join(' ')
    .toLowerCase()
  return words.every((word) => haystack.includes(word))
}
