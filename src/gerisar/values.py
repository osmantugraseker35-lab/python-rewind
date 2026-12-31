"""Bir değerin ne olarak gösterileceği. Kullanıcının yazdığı hiçbir kod (``__repr__``, ``__iter__``, özellikler)
çağrılmaz, yoksa izlemek programı değiştirirdi."""

import collections
import datetime
import decimal
import enum
import fractions
import pathlib
import re
import types
import uuid
from collections.abc import Iterable
from itertools import chain, islice
from typing import Any

ATOMIC = frozenset({int, float, bool, str, bytes, complex, type(None)})

SEQUENCE, SET, MAPPING, INSTANCE = "l", "s", "k", "n"
TUPLE = "t"
OPAQUE, DEFINITION = "o", "d"

DEFINITIONS = (
    type,
    types.ModuleType,
    types.FunctionType,
    types.BuiltinFunctionType,
    types.MethodType,
    types.MethodWrapperType,
    types.WrapperDescriptorType,
    types.MethodDescriptorType,
    staticmethod,
    classmethod,
    property,
    types.GenericAlias,
    types.UnionType,
)

# Bunların yazımı yalnızca kendi içindekine bakar.
READABLE = (
    range,
    bytearray,
    datetime.date,
    datetime.time,
    datetime.timedelta,
    datetime.tzinfo,
    decimal.Decimal,
    fractions.Fraction,
    pathlib.PurePath,
    uuid.UUID,
    re.Pattern,
    re.Match,
)
STANDARD = frozenset(base.__module__.split(".")[0] for base in READABLE)

BASES: tuple[tuple[type, str], ...] = (
    (list, SEQUENCE),
    (collections.deque, SEQUENCE),
    (tuple, TUPLE),
    (set, SET),
    (frozenset, SET),
    (dict, MAPPING),
)

LIMIT = 1000
HALF = LIMIT // 2
LONGEST = 2000


def base_of(cls: type) -> tuple[type, str] | None:
    return next(((base, kind) for base, kind in BASES if issubclass(cls, base)), None)


def atom(cls: type, value: Any) -> str:
    """Tek harflik tür işareti ve yazımı."""
    if cls is int:
        return f"i{value}" if -(1 << 64) < value < 1 << 64 else big(value)
    if cls is str:
        return f"s{value}" if len(value) <= LONGEST else f"S{len(value)}:{value[:LONGEST]}"
    if cls is float:
        return f"f{value!r}"
    if cls is bool:
        return "b1" if value else "b0"
    if value is None:
        return "z"
    if cls is bytes:
        return f"o{value!r}" if len(value) <= 200 else f"o{value[:200]!r}… ({len(value)} bayt)"
    return f"o{value!r}"


def big(value: int) -> str:
    # Çok uzun sayıyı onluk yazmak hem yavaş hem de Python'ın sınırına takılır.
    return f"i{value}" if value.bit_length() < 2000 else f"o{'-' if value < 0 else ''}{value.bit_length()} bitlik sayı"


def definition(value: Any) -> str:
    name = getattr(value, "__qualname__", None) if not isinstance(value, types.ModuleType) else value.__name__
    return f"d{name if type(name) is str else type(value).__name__}"


def opaque(value: Any) -> str:
    cls = type(value)
    if issubclass(cls, enum.Enum):
        return f"o{cls.__name__}.{value._name_}"
    if issubclass(cls, BaseException):
        return "o" + exception(value)
    if issubclass(cls, READABLE):
        # Alt sınıf kendi yazımını tanımlamış olabilir.
        return "o" + (shorten(repr(value)) if cls.__module__.split(".")[0] in STANDARD else f"<{cls.__qualname__}>")
    for base in (int, str, float, bytes, complex):
        if issubclass(cls, base):
            return f"o{cls.__name__}({shorten(base.__repr__(value))})"
    if cls.__name__ == "ndarray" and cls.__module__ == "numpy":
        few = value.size <= 50 and value.dtype.kind in "biufc"
        return "o" + (" ".join(repr(value).split()) if few else f"array(shape={value.shape}, dtype={value.dtype})")
    if issubclass(cls, (types.GeneratorType, types.CoroutineType, types.AsyncGeneratorType)):
        return f"o<{value.__qualname__}>"
    return f"o<{cls.__module__}.{cls.__qualname__}>" if cls.__module__ != "builtins" else f"o<{cls.__name__}>"


def exception(error: BaseException) -> str:
    args = error.args if type(error.args) is tuple else ()
    shown = ", ".join(shorten(repr(arg)) if type(arg) in ATOMIC else "…" for arg in args)
    return f"{type(error).__qualname__}({shown})"


def shorten(text: str) -> str:
    return text if len(text) <= 300 else f"{text[:300]}…"


def slots(cls: type) -> tuple[tuple[str, Any], ...]:
    return tuple(
        (name, member)
        for base in reversed(cls.__mro__)
        for name, member in vars(base).items()
        if type(member) is types.MemberDescriptorType
    )


def has_dict(cls: type) -> bool:
    return any("__dict__" in vars(base) for base in cls.__mro__)


def attributes(value: Any, with_dict: bool, members: tuple[tuple[str, Any], ...]) -> list[tuple[Any, Any]]:
    found: list[tuple[Any, Any]] = []
    for name, member in members:
        try:
            found.append((name, member.__get__(value)))
        except AttributeError:
            continue
    if with_dict:
        found.extend(object.__getattribute__(value, "__dict__").items())
    return found


def ends(base: Any, value: Any, size: int) -> Iterable[Any]:
    """Uzun kabın başı ve sonu. Kümenin sırası olmadığından yalnızca başı."""
    if base is list or base is tuple:
        return chain(base.__getitem__(value, slice(HALF)), base.__getitem__(value, slice(size - HALF, None)))
    if base is collections.deque:
        tail = list(islice(collections.deque.__reversed__(value), HALF))
        return chain(islice(collections.deque.__iter__(value), HALF), reversed(tail))
    return islice(base.__iter__(value), LIMIT)
