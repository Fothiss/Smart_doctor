/**
 * Форматирование значений для интерфейса.
 *
 * Локаль одна — русская: десятичный разделитель запятая, дата идёт от дня к году.
 */

const SIZE_UNITS = ['Б', 'КБ', 'МБ', 'ГБ'] as const

/** Размер файла в бинарных единицах: `3,1 МБ`. */
export function formatSize(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes < 0) {
    return '—'
  }
  let value = bytes
  let unit = 0
  while (value >= 1024 && unit < SIZE_UNITS.length - 1) {
    value /= 1024
    unit += 1
  }
  const digits = unit === 0 ? 0 : 1
  const formatted = value.toLocaleString('ru-RU', {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  })
  return `${formatted} ${SIZE_UNITS[unit]}`
}

/** Дата и время в локальном поясе: `08.10.2026, 20:54`. Битую дату возвращает как есть. */
export function formatDateTime(iso: string): string {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) {
    return iso
  }
  return new Intl.DateTimeFormat('ru-RU', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date)
}

/** Передача файла в процентах: доля 0…1 округляется и зажимается в границы. */
export function formatProgress(fraction: number): string {
  const clamped = Number.isFinite(fraction) ? Math.min(Math.max(fraction, 0), 1) : 0
  return `${Math.round(clamped * 100)} %`
}
