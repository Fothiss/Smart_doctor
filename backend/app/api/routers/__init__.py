"""HTTP-слой: роутеры по фичам."""

from app.api.routers import chunks, guidelines, health

__all__ = ["chunks", "guidelines", "health"]
