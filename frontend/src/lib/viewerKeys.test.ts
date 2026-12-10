// @vitest-environment jsdom
import { describe, expect, it } from 'vitest'

import { isTextFieldTarget, resolveViewerKey } from './viewerKeys'

const VIEWER = { inTextField: false, hasQuote: true }

describe('resolveViewerKey', () => {
  it('листает страницы стрелками и PageUp/PageDown', () => {
    expect(resolveViewerKey('ArrowRight', VIEWER)).toBe('next-page')
    expect(resolveViewerKey('ArrowDown', VIEWER)).toBe('next-page')
    expect(resolveViewerKey('PageDown', VIEWER)).toBe('next-page')
    expect(resolveViewerKey('ArrowLeft', VIEWER)).toBe('prev-page')
    expect(resolveViewerKey('ArrowUp', VIEWER)).toBe('prev-page')
    expect(resolveViewerKey('PageUp', VIEWER)).toBe('prev-page')
  })

  it('меняет масштаб плюсом и минусом', () => {
    expect(resolveViewerKey('+', VIEWER)).toBe('zoom-in')
    expect(resolveViewerKey('=', VIEWER)).toBe('zoom-in')
    expect(resolveViewerKey('-', VIEWER)).toBe('zoom-out')
    expect(resolveViewerKey('_', VIEWER)).toBe('zoom-out')
  })

  it('Home возвращает к цитате только когда она есть', () => {
    expect(resolveViewerKey('Home', VIEWER)).toBe('back-to-quote')
    expect(resolveViewerKey('Home', { ...VIEWER, hasQuote: false })).toBe('none')
  })

  it('в поле ввода сокращения молчат', () => {
    expect(resolveViewerKey('ArrowRight', { ...VIEWER, inTextField: true })).toBe('none')
    expect(resolveViewerKey('Home', { ...VIEWER, inTextField: true })).toBe('none')
  })

  it('неизвестная клавиша ничего не делает', () => {
    expect(resolveViewerKey('a', VIEWER)).toBe('none')
    expect(resolveViewerKey('Escape', VIEWER)).toBe('none')
  })
})

describe('isTextFieldTarget', () => {
  it('распознаёт поля ввода', () => {
    expect(isTextFieldTarget(document.createElement('input'))).toBe(true)
    expect(isTextFieldTarget(document.createElement('textarea'))).toBe(true)
    expect(isTextFieldTarget(document.createElement('select'))).toBe(true)
  })

  it('обычный элемент и отсутствующая цель — не поле', () => {
    expect(isTextFieldTarget(document.createElement('div'))).toBe(false)
    expect(isTextFieldTarget(null)).toBe(false)
  })

  it('редактируемый элемент считается полем', () => {
    const editable = document.createElement('div')
    editable.setAttribute('contenteditable', 'true')

    expect(isTextFieldTarget(editable)).toBe(true)
    expect(
      isTextFieldTarget(Object.assign(document.createElement('div'), { isContentEditable: true })),
    ).toBe(true)
  })
})
