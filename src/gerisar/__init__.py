"""Python programını kaydeder, tarayıcıda ileri geri sardırır."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from .session import Session


@contextmanager
def kaydet(dosya: str | Path = "gerisar.html", *, adim: int = 200_000, gizle: str | None = None) -> Iterator[None]:
    """Bloğun içinde çalışan kendi kodunu ``dosya``ya kaydeder, blok hata verse de."""
    session = Session([Path.cwd()], adim, gizle)
    try:
        with session:
            yield
    finally:
        if len(session):
            session.save(Path(dosya), Path(dosya).stem)


__all__ = ["kaydet"]
