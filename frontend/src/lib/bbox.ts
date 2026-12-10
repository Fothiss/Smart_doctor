/** Прямоугольники подсветки: координаты PDF → координаты области просмотра. */

import type { PageViewport } from 'pdfjs-dist'

/** Прямоугольник в координатах PDF-страницы: левый, нижний, правый, верхний. */
export type BBox = readonly [number, number, number, number]

/** Прямоугольник в пикселях контейнера — в таком виде его ждёт `style`. */
export type ViewportRect = {
  left: number
  top: number
  width: number
  height: number
}

/**
 * Перевести прямоугольники PDF в координаты области просмотра.
 *
 * Начало координат страницы — внизу слева, у контейнера — сверху, а страница может быть ещё и
 * повёрнута. Оба угла переводит viewport: собственная арифметика ломалась бы на повёрнутых
 * страницах.
 */
export function bboxesToRects(
  bboxes: readonly BBox[],
  viewport: Pick<PageViewport, 'convertToViewportPoint'>,
): ViewportRect[] {
  return bboxes.map((bbox) => {
    const [x0, y0, x1, y1] = bbox
    const start = viewport.convertToViewportPoint(x0, y0) as [number, number]
    const end = viewport.convertToViewportPoint(x1, y1) as [number, number]
    return {
      left: Math.min(start[0], end[0]),
      top: Math.min(start[1], end[1]),
      width: Math.abs(end[0] - start[0]),
      height: Math.abs(end[1] - start[1]),
    }
  })
}
