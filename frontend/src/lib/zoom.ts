/** Масштаб просмотрщика PDF: границы, шаг и подгонка по ширине. */

export const MIN_SCALE = 0.5
export const MAX_SCALE = 3
export const DEFAULT_SCALE = 1

const STEP = 1.25

/** Округление до сотых убирает накопление погрешности при многократном «плюсе». */
function clamp(scale: number): number {
  const rounded = Math.round(scale * 100) / 100
  return Math.min(Math.max(rounded, MIN_SCALE), MAX_SCALE)
}

export function zoomIn(scale: number): number {
  return clamp(scale * STEP)
}

export function zoomOut(scale: number): number {
  return clamp(scale / STEP)
}

/** Масштаб, при котором страница шириной `pageWidth` занимает `availableWidth`. */
export function fitScale(availableWidth: number, pageWidth: number): number {
  if (pageWidth <= 0 || availableWidth <= 0) {
    return DEFAULT_SCALE
  }
  return clamp(availableWidth / pageWidth)
}
