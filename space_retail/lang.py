"""Language of every text the app shows. English unless the user picks French."""
from __future__ import annotations

from contextvars import ContextVar

LANGUAGES = {"en": "English", "fr": "Français"}
_current: ContextVar[str] = ContextVar("lang", default="en")  # one value per browser session


def set_lang(lang: str) -> None:
    _current.set(lang if lang in LANGUAGES else "en")


def get_lang() -> str:
    return _current.get()


def tr(en: str, fr: str) -> str:
    return fr if get_lang() == "fr" else en


def pct(x: float) -> str:
    return tr(f"{x * 100:.0f}%", f"{x * 100:.0f} %")


def points(x: float) -> str:
    """A difference between two shares, always signed: +5, −12 or 0."""
    n = round(x * 100)
    return f"+{n}" if n > 0 else f"−{-n}" if n else "0"


def decimal(x: float) -> str:
    return tr(f"{x:.1f}", f"{x:.1f}".replace(".", ","))


def secs(x: float) -> str:
    return f"{x:.0f} s" if x < 90 else f"{decimal(x / 60)} min"
