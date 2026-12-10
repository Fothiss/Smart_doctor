from dataclasses import dataclass

from app.domain.chunk import BBox

MIN_PAGE_CHARS = 40


@dataclass(frozen=True)
class Line:
    """Строка страницы: текст, прямоугольник в системе PDF, размер и гарнитура шрифта."""

    text: str
    page: int
    x0: float
    x1: float
    bottom: float
    top: float
    size: float
    font: str

    @property
    def bbox(self) -> BBox:
        """Прямоугольник строки в системе координат страницы."""
        return (self.x0, self.bottom, self.x1, self.top)

    @property
    def height(self) -> float:
        """Высота строки: по ней различаются межстрочный и межабзацный интервалы."""
        return self.top - self.bottom


@dataclass(frozen=True)
class PageText:
    """Текст одной страницы PDF."""

    number: int
    width: float
    height: float
    lines: tuple[Line, ...]
    rotation: int = 0

    @property
    def chars(self) -> int:
        """Сколько символов текста на странице."""
        return sum(len(line.text) for line in self.lines)
