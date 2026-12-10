"""Извлечение текста и геометрии страниц PDF."""

from collections.abc import Iterator, Sequence
from pathlib import Path

import pdfplumber

from app.domain.chunk import BBox
from app.domain.errors import MissingTextLayerError, PdfTextError
from app.domain.pdf import Line, PageText

MIN_AVG_CHARS_PER_PAGE = 40


def _dominant(chars: Sequence[dict]) -> tuple[float, str]:
    """Размер и гарнитура, которыми набрана большая часть строки."""
    if not chars:
        return 0.0, ""
    sizes: dict[float, int] = {}
    fonts: dict[str, int] = {}
    for char in chars:
        size = round(float(char.get("size", 0.0)), 1)
        sizes[size] = sizes.get(size, 0) + 1
        font = str(char.get("fontname", ""))
        fonts[font] = fonts.get(font, 0) + 1
    size = max(sizes.items(), key=lambda item: item[1])[0]
    font = max(fonts.items(), key=lambda item: item[1])[0]
    return size, font


def _unrotated_box(
    rotation: int,
    x0: float,
    x1: float,
    top: float,
    bottom: float,
    width: float,
    height: float,
) -> BBox:
    """Привести прямоугольник строки к системе координат неразвёрнутой страницы."""
    if rotation == 90:
        return (top, x0, bottom, x1)
    if rotation == 180:
        return (width - x1, height - bottom, width - x0, height - top)
    if rotation == 270:
        return (width - bottom, height - x1, width - top, height - x0)
    return (x0, height - bottom, x1, height - top)


def _lines_from_page(page: pdfplumber.page.Page, number: int) -> Iterator[Line]:
    """Разложить страницу на строки, приводя координаты к системе PDF."""
    rotation = int(page.rotation or 0) % 360
    width = float(page.width)
    height = float(page.height)
    if rotation in (90, 270):
        width, height = height, width

    for raw in page.extract_text_lines(return_chars=True):
        text = str(raw.get("text", "")).strip()
        if not text:
            continue
        size, font = _dominant(raw.get("chars") or [])
        bbox = _unrotated_box(
            rotation,
            float(raw["x0"]),
            float(raw["x1"]),
            float(raw["top"]),
            float(raw["bottom"]),
            width,
            height,
        )
        yield Line(
            text=text,
            page=number,
            x0=bbox[0],
            x1=bbox[2],
            bottom=bbox[1],
            top=bbox[3],
            size=size,
            font=font,
        )


def iter_pages(path: Path) -> Iterator[PageText]:
    """Прочитать PDF постранично, закрывая страницу сразу после обработки."""
    try:
        with pdfplumber.open(path) as pdf:
            for number, page in enumerate(pdf.pages, start=1):
                try:
                    rotation = int(page.rotation or 0) % 360
                    width = float(page.width)
                    height = float(page.height)
                    if rotation in (90, 270):
                        width, height = height, width
                    lines = tuple(_lines_from_page(page, number))
                    yield PageText(
                        number=number,
                        width=width,
                        height=height,
                        lines=lines,
                        rotation=rotation,
                    )
                finally:
                    page.close()
    except PdfTextError:
        raise
    except Exception as exc:
        raise PdfTextError(f"failed to read PDF: {exc}") from exc


def read_pages(path: Path) -> list[PageText]:
    """Прочитать все страницы PDF."""
    return list(iter_pages(path))


def ensure_text_layer(pages: Sequence[PageText]) -> None:
    """Проверить, что в PDF есть текстовый слой."""
    if not pages:
        raise MissingTextLayerError("PDF has no pages")
    total = sum(page.chars for page in pages)
    if total < MIN_AVG_CHARS_PER_PAGE * len(pages):
        raise MissingTextLayerError(
            "PDF has no text layer: scanning requires OCR, which is not supported"
        )


class PdfplumberReader:
    """Адаптер pdfplumber под порт PdfReader."""

    def read_pages(self, path: Path) -> list[PageText]:
        """Прочитать все страницы PDF."""
        return read_pages(path)

    def ensure_text_layer(self, pages: Sequence[PageText]) -> None:
        """Проверить, что в PDF есть текстовый слой."""
        ensure_text_layer(pages)
