"""Pages of long lists, the same everywhere."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Query


class Page:
    def __init__(
        self,
        limit: Annotated[int, Query(ge=1, le=200)] = 50,
        offset: Annotated[int, Query(ge=0, le=10_000_000)] = 0,
    ) -> None:
        self.limit, self.offset = limit, offset


Paging = Annotated[Page, Depends()]


def contains(text: str) -> str:
    """A LIKE pattern for a search field, where % and _ mean themselves."""
    escaped = text.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"
