"""Kaydı, izleyicinin okuduğu tek parça veriye çevirir."""

import base64
import html
import json
import linecache
import platform
import re
import zlib
from bisect import bisect_right
from importlib.resources import files as package_files
from itertools import pairwise
from pathlib import Path
from typing import Any

from .recorder import Recorder


def export(recorder: Recorder, program: str, error: str | None = None) -> dict[str, Any]:
    first = recorder.first
    # Atılan adımlarla birlikte gösterilmeyen çağrılar, nesneler ve metinler de çıkarılır.
    kept = sorted(set(recorder.step_call) | {parent for parent in parents(recorder) if parent >= 0})
    call_number = {uid: number for number, uid in enumerate(kept)}
    scope_ids = sorted(
        {uid for call in kept for uid in (recorder.calls[call].scope.uid, recorder.calls[call].module.uid)}
    )
    scope_number = {uid: number for number, uid in enumerate(scope_ids)}

    text_number: dict[int, int] = {-1: -1}
    texts: list[str] = []
    heap_number: dict[int, int] = {}
    waiting: list[int] = []

    def number(index: int) -> int:
        found = text_number.get(index)
        if found is None:
            text = recorder.texts[index]
            found = text_number[index] = len(texts)
            if text[0] == "@":
                uid = int(text[1:])
                text = f"@{heap_number.setdefault(uid, len(heap_number))}"
                waiting.append(uid)
            texts.append(text)
        return found

    scopes: list[list[tuple[str, list[int], list[int]]]] = [
        [
            (name, steps_apart(steps), [number(each) for each in values])
            for name, (steps, values) in recorder.scopes[uid].history.items()
        ]
        for uid in scope_ids
    ]
    heap: dict[int, tuple[str, str, list[int], list[list[int]]]] = {}
    while waiting:
        uid = waiting.pop()
        entry = recorder.heap[uid]
        changes = [[start, removed, *map(number, items)] for start, removed, *items in entry.changes]
        heap[heap_number[uid]] = entry.type, entry.kind, steps_apart(entry.steps), changes

    files: list[str] = []
    codes: list[list[Any]] = []
    code_number: dict[int, int] = {}
    for uid in kept:
        code = recorder.calls[uid].code
        if code not in code_number:
            code_number[code] = len(codes)
            made = recorder.code_list[code]
            if made.co_filename not in files:
                files.append(made.co_filename)
            codes.append([made.co_qualname, files.index(made.co_filename), made.co_firstlineno])
    threads = {thread: number for number, thread in enumerate(dict.fromkeys(call.thread for call in recorder.calls))}

    return {
        "program": program,
        "python": platform.python_version(),
        "error": error,
        "first": first,
        "partial": recorder.partial,
        "files": [{"name": shorter(name), "source": source_of(name)} for name in files],
        "codes": codes,
        "calls": [
            [code_number[call.code], scope_number[call.scope.uid], scope_number[call.module.uid], threads[call.thread]]
            for call in map(recorder.calls.__getitem__, kept)
        ],
        "entries": [
            [max(step - first, 0), call_number[call], call_number.get(parent, -1)]
            for step, call, parent in entries(recorder)
            if call in call_number
        ],
        "step": {
            "call": [call_number[each] for each in recorder.step_call],
            "line": recorder.step_line,
            "kind": "".join(recorder.step_kind),
        },
        "scopes": [[[name, moved(steps, first), values] for name, steps, values in scope] for scope in scopes],
        "heap": [
            [name, kind, moved(steps, first), changes] for _, (name, kind, steps, changes) in sorted(heap.items())
        ],
        "texts": texts,
        "output": [[max(step - first, 0), stream, text] for step, stream, text in recorder.output],
    }


def entries(recorder: Recorder) -> list[tuple[int, int, int]]:
    """Pencereden önce girilmiş çağrıların yalnızca son girişi kalır."""
    at = bisect_right(recorder.entries, recorder.first, key=lambda each: each[0])
    before = {call: (step, call, parent) for step, call, parent in recorder.entries[:at]}
    return [*sorted(before.values()), *recorder.entries[at:]]


def parents(recorder: Recorder) -> set[int]:
    inside = set(recorder.step_call)
    above: dict[int, set[int]] = {}
    for _, call, parent in entries(recorder):
        above.setdefault(call, set()).add(parent)
    found: set[int] = set()
    waiting = list(inside)
    while waiting:
        for parent in above.get(waiting.pop(), ()):
            if parent not in found:
                found.add(parent)
                waiting.append(parent)
    return found


def steps_apart(steps: list[int]) -> list[int]:
    """Adımların kendisi yerine aralarındaki fark, sıkışınca çok daha küçük."""
    return [*steps[:1], *(after - before for before, after in pairwise(steps))]


def moved(steps: list[int], first: int) -> list[int]:
    return [steps[0] - first, *steps[1:]] if steps else steps


def shorter(name: str) -> str:
    path = Path(name)
    try:
        return path.resolve().relative_to(Path.cwd()).as_posix()
    except (ValueError, OSError):
        return path.name


def source_of(name: str) -> str:
    return "".join(linecache.getlines(name))


def page(data: dict[str, Any], lang: str = "en") -> str:
    """Sunucusuz açılan tek HTML dosyası."""
    viewer = package_files("gerisar") / "viewer"
    scripts = [(viewer / name).read_text(encoding="utf-8") for name in ("recording.js", "viewer.js")]
    # Tek dosyada modül aktarımı yok, ikisi arka arkaya yazılır.
    joined = re.sub(r"^import .*\n|^export ", "", "\n".join(scripts), flags=re.MULTILINE)
    text = json.dumps(data, separators=(",", ":"))
    parts = {
        "title": html.escape(f"{data['program']}: {'gerisar kaydı' if lang == 'tr' else 'recording'}"),
        "style": (viewer / "style.css").read_text(encoding="utf-8"),
        "script": joined,
        "data": base64.b64encode(zlib.compress(text.encode(), 9)).decode(),
    }
    made = (viewer / "index.html").read_text(encoding="utf-8")
    made = made.replace('<html lang="tr">', f'<html lang="{lang}">', 1)
    for name, part in parts.items():
        made = made.replace(f"{{{{{name}}}}}", part, 1)
    return made
