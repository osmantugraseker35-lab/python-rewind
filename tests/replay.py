"""Kaydı geri okur ve aynı programı ``sys.settrace`` ile, her adımda her şeyi baştan yazarak izler. İkisi aynı
şeyi göstermeli. Bu dosya kaydediciden hiçbir şey almaz."""

import collections
import linecache
import sys
from bisect import bisect_right
from itertools import accumulate
from typing import Any

BASES = ((list, "l"), (collections.deque, "l"), (tuple, "t"), (set, "s"), (frozenset, "s"), (dict, "k"))


class Replay:
    def __init__(self, data: dict[str, Any]) -> None:
        self.data = data
        self.scopes = [
            {name: (list(accumulate(steps)), values) for name, steps, values in scope} for scope in data["scopes"]
        ]
        self.heap = [(name, kind, list(accumulate(steps)), changes) for name, kind, steps, changes in data["heap"]]

    def variables(self, scope: int, step: int) -> dict[str, int]:
        found = {}
        for name, (steps, values) in self.scopes[scope].items():
            at = bisect_right(steps, step) - 1
            if at >= 0 and values[at] >= 0 and name != "=":
                found[name] = values[at]
        return found

    def content(self, uid: int, step: int) -> list[int]:
        _, _, steps, changes = self.heap[uid]
        at = full = bisect_right(steps, step) - 1
        while changes[full][0] >= 0:
            full -= 1
        content = changes[full][2:]
        for start, removed, *items in changes[full + 1 : at + 1]:
            content[start : start + removed] = items
        return content

    def locals(self, step: int) -> dict[str, Any]:
        call = self.data["calls"][self.data["step"]["call"][step]]
        seen: dict[int, int] = {}
        return {name: self.shape(index, step, seen) for name, index in sorted(self.variables(call[1], step).items())}

    def shape(self, index: int, step: int, seen: dict[int, int]) -> Any:
        text = self.data["texts"][index]
        if text[0] != "@":
            return text
        uid = int(text[1:])
        if uid in seen:
            return ("aynı", seen[uid])
        seen[uid] = len(seen)
        name, kind, _, _ = self.heap[uid]
        items = [self.shape(each, step, seen) for each in self.content(uid, step)]
        return (name, kind, items)


def shape(value: Any, seen: dict[int, int]) -> Any:
    cls = type(value)
    if cls is bool:
        return f"b{int(value)}"
    if value is None:
        return "z"
    if cls in (int, float, str):
        return f"{cls.__name__[0]}{value}"
    if isinstance(value, BaseException):
        return f"o{cls.__name__}({', '.join(repr(arg) if type(arg) in (int, str) else '…' for arg in value.args)})"
    if callable(value) and hasattr(value, "__qualname__"):
        return f"d{value.__qualname__}"
    kind = next((kind for base, kind in BASES if isinstance(value, base)), None)
    slots = [name for name in getattr(cls, "__slots__", ()) if hasattr(value, name)]
    if kind is None and not hasattr(value, "__dict__") and not hasattr(cls, "__slots__"):
        return "o" + (f"<{value.__qualname__}>" if hasattr(value, "gi_frame") else f"<{cls.__name__}>")
    if id(value) in seen:
        return ("aynı", seen[id(value)])
    seen[id(value)] = len(seen)
    pairs = (
        value.items()
        if kind == "k"
        else [(name, getattr(value, name)) for name in slots] or getattr(value, "__dict__", {}).items()
        if kind is None
        else None
    )
    items = [each for pair in pairs for each in pair] if pairs is not None else value
    return (cls.__qualname__, kind or "n", [shape(each, seen) for each in items])


def watch(code: Any, names: dict[str, Any], filename: str) -> list[tuple[str, int, dict[str, Any]]]:
    """Saf izleyici: (olay, satır, yereller)."""
    log: list[tuple[str, int, dict[str, Any]]] = []
    failing: set[int] = set()
    current: dict[int, int] = {}

    def note(event: str, frame: Any) -> None:
        shown = {
            name: value
            for name, value in sorted(frame.f_locals.items())
            if name[0] != "." and not name.startswith("__")
        }
        seen: dict[int, int] = {}
        log.append((event, frame.f_lineno, {name: shape(value, seen) for name, value in shown.items()}))

    def trace(frame: Any, event: str, _value: Any) -> Any:
        if frame.f_code.co_filename != filename:
            return None
        if event == "exception":
            failing.add(id(frame))
        elif event == "line":
            failing.discard(id(frame))
            # Liste üretecinin her turu settrace'te yeni satır sayılır, sys.monitoring'de sayılmaz.
            loop = linecache.getline(filename, frame.f_lineno).lstrip().startswith("for z")
            if loop or current.get(id(frame)) != frame.f_lineno:
                note("s", frame)
            current[id(frame)] = frame.f_lineno
        elif event == "return":
            current.pop(id(frame), None)
            if id(frame) not in failing:
                note("d", frame)
            failing.discard(id(frame))
        return trace

    sys.settrace(trace)
    try:
        exec(code, names)
    except Exception:
        pass
    finally:
        sys.settrace(None)
    return log
