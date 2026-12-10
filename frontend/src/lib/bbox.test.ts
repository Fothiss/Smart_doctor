import { describe, expect, it } from 'vitest'

import { type BBox, bboxesToRects } from './bbox'

/**
 * Подмена viewport: переводит точки PDF в пиксели так же, как pdf.js, — с переворотом оси Y.
 * Множитель 2 проверяет, что модуль делает именно перевод, а не подстановку координат.
 */
const VIEWPORT = {
  convertToViewportPoint(x: number, y: number): number[] {
    return [x * 2, (500 - y) * 2]
  },
}

describe('bboxesToRects', () => {
  it('переводит прямоугольник в левый верхний угол и размеры', () => {
    const bbox: BBox = [10, 100, 60, 120]

    expect(bboxesToRects([bbox], VIEWPORT)).toEqual([
      { left: 20, top: 760, width: 100, height: 40 },
    ])
  })

  it('не зависит от порядка углов в прямоугольнике', () => {
    const flipped: BBox = [60, 120, 10, 100]

    expect(bboxesToRects([flipped], VIEWPORT)).toEqual([
      { left: 20, top: 760, width: 100, height: 40 },
    ])
  })

  it('на пустом списке отдаёт пустой список', () => {
    expect(bboxesToRects([], VIEWPORT)).toEqual([])
  })
})
