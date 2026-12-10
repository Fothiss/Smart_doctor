/** Клавиатура просмотрщика PDF: какая клавиша какое действие означает. */

export type ViewerAction =
  | 'next-page'
  | 'prev-page'
  | 'zoom-in'
  | 'zoom-out'
  | 'back-to-quote'
  | 'none'

/**
 * Стоит ли фокус в поле ввода.
 *
 * Пока фокус в поле номера страницы, сокращения молчат: иначе стрелки не работали бы в поле.
 */
export function isTextFieldTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) {
    return false
  }
  if (target.isContentEditable) {
    return true
  }
  // jsdom не всегда выставляет `isContentEditable`, поэтому смотрим и на атрибут
  const editable = target.getAttribute('contenteditable')
  if (editable !== null && editable.toLowerCase() !== 'false') {
    return true
  }
  return target.tagName === 'INPUT' || target.tagName === 'TEXTAREA' || target.tagName === 'SELECT'
}

/** Действие для нажатой клавиши с учётом фокуса и наличия цитаты. */
export function resolveViewerKey(
  key: string,
  options: { inTextField: boolean; hasQuote: boolean },
): ViewerAction {
  if (options.inTextField) {
    return 'none'
  }
  switch (key) {
    case 'ArrowRight':
    case 'ArrowDown':
    case 'PageDown':
      return 'next-page'
    case 'ArrowLeft':
    case 'ArrowUp':
    case 'PageUp':
      return 'prev-page'
    case '+':
    case '=':
      return 'zoom-in'
    case '-':
    case '_':
      return 'zoom-out'
    case 'Home':
      return options.hasQuote ? 'back-to-quote' : 'none'
    default:
      return 'none'
  }
}
