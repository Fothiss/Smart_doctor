import { describe, expect, it } from 'vitest'

import { DEFAULT_SCALE, MAX_SCALE, MIN_SCALE, fitScale, zoomIn, zoomOut } from './zoom'

describe('zoomIn / zoomOut', () => {
  it('меняют масштаб шагом 1,25', () => {
    expect(zoomIn(1)).toBe(1.25)
    expect(zoomOut(1.25)).toBe(1)
  })

  it('не выходят за границы', () => {
    expect(zoomIn(MAX_SCALE)).toBe(MAX_SCALE)
    expect(zoomOut(MIN_SCALE)).toBe(MIN_SCALE)
    expect(zoomIn(2.8)).toBe(MAX_SCALE)
    expect(zoomOut(0.6)).toBe(MIN_SCALE)
  })

  it('доходят до верхней границы и остаются на ней', () => {
    let scale = DEFAULT_SCALE
    for (let step = 0; step < 20; step += 1) {
      scale = zoomIn(scale)
    }

    expect(scale).toBe(MAX_SCALE)
    expect(zoomIn(scale)).toBe(MAX_SCALE)
  })
})

describe('fitScale', () => {
  it('считает масштаб по доступной ширине', () => {
    expect(fitScale(800, 640)).toBe(1.25)
    expect(fitScale(400, 800)).toBe(MIN_SCALE)
  })

  it('без ширины области или страницы отдаёт масштаб по умолчанию', () => {
    expect(fitScale(0, 640)).toBe(DEFAULT_SCALE)
    expect(fitScale(800, 0)).toBe(DEFAULT_SCALE)
  })
})
