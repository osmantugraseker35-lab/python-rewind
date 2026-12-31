"""Programı satır satır izler, her adımda yalnızca değişeni yazar."""

import ast
import itertools
import linecache
import re
import sys
import threading
import types
from bisect import bisect_right
from collections import defaultdict
from collections.abc import Callable, Iterable
from dis import get_instructions
from enum import Enum
from itertools import chain, compress, count, islice
from operator import is_, is_not, ne
from typing import Any

from .values import (
    ATOMIC,
    DEFINITION,
    DEFINITIONS,
    HALF,
    INSTANCE,
    LIMIT,
    MAPPING,
    OPAQUE,
    TUPLE,
    atom,
    attributes,
    base_of,
    definition,
    ends,
    exception,
    has_dict,
    opaque,
    slots,
)

LINE, RETURN, YIELD, RAISE = "s", "d", "v", "h"
# Dönen değer de bir değişken gibi saklanır, adı hiçbir değişkenle çakışmaz.
RESULT = "="

# Çağrının ilk adımında argümanların bu kadar derinine bakılır, sonrakilerde satırın erişebildiği kadarına (bkz. reach).
DEPTH = 4
BUDGET = 2000
# Bu kadar farktan sonra içerik baştan yazılır, izleyici uzun zincir çözmez.
CHAIN = 32

SECRET = (
    r"(^|_)(password|passwd|passphrase|parola|şifre|sifre|secret|api_?key|private_key|(access|auth|refresh)_token)($|_)"
)

MISSING, HIDDEN, LOOK = object(), object(), object()
GONE = -1

monitoring = sys.monitoring
events = monitoring.events


class Entry:
    """İzlenen bir liste, sözlük ya da nesne."""

    __slots__ = ("changes", "encoded", "index", "kind", "last", "obj", "omitted", "since", "steps", "type", "uid")

    def __init__(self, obj: Any, uid: int, index: int, kind: str, name: str) -> None:
        self.obj = obj
        self.uid = uid
        self.index = index
        self.kind = kind
        self.type = name
        # İçinde başka nesne yoksa içeriğin kopyası. Karşılaştırması çok daha hızlı.
        self.last: Any = None
        self.encoded: list[int] | None = None
        self.omitted = 0
        self.steps: list[int] = []
        self.changes: list[list[int]] = []
        self.since = 0


ALONE = sys.getrefcount(Entry([], 0, 0, "", "").obj)
_probe = Entry([], 0, 0, "", "")
ALONE = sys.getrefcount(_probe.obj)
del _probe


class Scope:
    """Bir çağrının yerelleri ya da bir modülün adları."""

    __slots__ = ("history", "last", "now", "uid")

    def __init__(self, uid: int) -> None:
        self.uid = uid
        self.last: dict[str, Any] = {}
        self.now: dict[str, int] = {}
        self.history: dict[str, tuple[list[int], list[int]]] = {}


class Call:
    __slots__ = ("code", "depth", "globals", "module", "reached", "scope", "thread", "uid")

    def __init__(self, uid: int, code: int, scope: Scope, module: Scope, names: tuple[str, ...], thread: int) -> None:
        self.depth = DEPTH
        self.uid = uid
        self.code = code
        self.scope = scope
        self.module = module
        self.globals = names
        self.thread = thread
        self.reached: dict[int, Any] = {}


class Recorder:
    def __init__(self, wanted: Callable[[str], bool], limit: int = 200_000, secret: str = SECRET) -> None:
        self.wanted = wanted
        self.limit = limit
        self.secret = re.compile(secret, re.IGNORECASE)
        self.lock = threading.Lock()
        self.local = threading.local()
        self.threads = itertools.count()
        self.failure: BaseException | None = None

        self.first = 0
        self.step_call: list[int] = []
        self.step_line: list[int] = []
        self.step_kind: list[str] = []
        self.partial = 0

        self.files: dict[str, bool] = {}
        self.loops: dict[str, set[int]] = {}
        # Kod nesneleri tutulur ki numaraları başkasına geçmesin.
        self.codes: dict[int, tuple[types.CodeType, int]] = {}
        self.code_list: list[types.CodeType] = []
        self.stored: list[tuple[str, ...]] = []
        self.reaches: list[dict[int, int]] = []

        self.calls: list[Call] = []
        self.entries: list[tuple[int, int, int]] = []
        self.active: dict[int, Call] = {}
        self.modules: dict[int, tuple[dict[str, Any], Scope]] = {}
        self.scopes: list[Scope] = []

        self.texts: list[str] = []
        self.text_index: dict[str, int] = {}
        self.kinds: dict[type, tuple[str, Any]] = {}
        self.known: dict[int, Entry] = {}
        self.loose: dict[int, Any] = {}
        self.heap: list[Entry] = []
        self.sweep_at = 1000
        self.output: list[tuple[int, str, str]] = []
        self.masked = self.text("x")

    # Açıp kapama

    def start(self) -> None:
        monitoring.use_tool_id(monitoring.DEBUGGER_ID, "gerisar")
        callbacks: dict[int, Callable[..., object]] = {
            events.LINE: self.on_line,
            events.JUMP: self.on_jump,
            events.PY_START: self.on_start,
            events.PY_RESUME: self.on_start,
            events.PY_THROW: self.on_throw,
            events.PY_RETURN: self.on_return,
            events.PY_YIELD: self.on_yield,
            events.RAISE: self.on_raise,
            events.PY_UNWIND: self.on_unwind,
        }
        chosen = 0
        for event, callback in callbacks.items():
            monitoring.register_callback(monitoring.DEBUGGER_ID, event, callback)
            chosen |= event
        # Önceki kayıtta kapatılan yerler yeniden sorulsun.
        monitoring.restart_events()
        monitoring.set_events(monitoring.DEBUGGER_ID, chosen)

    def stop(self) -> None:
        if monitoring.get_tool(monitoring.DEBUGGER_ID) == "gerisar":
            monitoring.set_events(monitoring.DEBUGGER_ID, 0)
            monitoring.free_tool_id(monitoring.DEBUGGER_ID)

    # Olaylar

    def code_of(self, code: types.CodeType) -> int:
        """Kodun sırası, izlenmiyorsa -1."""
        known = self.codes.get(id(code))
        if known is not None:
            return known[1]
        name = code.co_filename
        wanted = self.files.get(name)
        if wanted is None:
            wanted = self.files[name] = self.wanted(name)
        number = -1
        if wanted:
            number = len(self.code_list)
            self.code_list.append(code)
            self.stored.append(tuple({each.argval for each in get_instructions(code) if each.opname == "STORE_GLOBAL"}))
            self.reaches.append(reach(code))
        self.codes[id(code)] = code, number
        return number

    def on_line(self, code: types.CodeType, line: int) -> object:
        number = self.code_of(code)
        if number < 0:
            return monitoring.DISABLE
        with self.lock:
            try:
                frame = sys._getframe(1)
                call = self.active.get(id(frame)) or self.enter(frame, number)
                self.look(call, frame, self.add(call, line, LINE), ())
                call.depth = self.reaches[number][line]
            except Exception as error:
                self.give_up(error)
        return None

    def thread(self) -> int:
        """`get_ident` biten iş parçacığının numarasını yenisine verebiliyor."""
        found: int | None = getattr(self.local, "number", None)
        if found is None:
            found = self.local.number = next(self.threads)
        return found

    def on_jump(self, code: types.CodeType, start: int, end: int) -> object:
        """Gövdesi başlığıyla aynı satırdaki döngünün turları satır olayı üretmez."""
        number = self.code_of(code)
        if number < 0 or end > start:
            return monitoring.DISABLE
        line = next(line for first, last, line in code.co_lines() if first <= end < last)
        if line not in self.short_loops(code.co_filename):
            return monitoring.DISABLE
        with self.lock:
            try:
                frame = sys._getframe(1)
                call = self.active.get(id(frame)) or self.enter(frame, number)
                self.look(call, frame, self.add(call, line, LINE), ())
            except Exception as error:
                self.give_up(error)
        return None

    def short_loops(self, name: str) -> set[int]:
        found = self.loops.get(name)
        if found is None:
            try:
                tree = ast.parse("".join(linecache.getlines(name)))
            except SyntaxError:
                tree = ast.Module([], [])
            found = self.loops[name] = {
                node.lineno
                for node in ast.walk(tree)
                if isinstance(node, (ast.For, ast.AsyncFor, ast.While)) and node.body[0].lineno == node.lineno
            }
        return found

    def on_start(self, code: types.CodeType, _offset: int) -> object:
        number = self.code_of(code)
        if number < 0:
            return monitoring.DISABLE
        with self.lock:
            try:
                self.enter(sys._getframe(1), number)
            except Exception as error:
                self.give_up(error)
        return None

    def on_throw(self, code: types.CodeType, _offset: int, _error: BaseException) -> None:
        if self.code_of(code) >= 0:
            with self.lock:
                self.enter(sys._getframe(1), self.code_of(code))

    def on_return(self, code: types.CodeType, _offset: int, value: object) -> object:
        return self.leave(code, sys._getframe(1), RETURN, value)

    def on_yield(self, code: types.CodeType, _offset: int, value: object) -> object:
        return self.leave(code, sys._getframe(1), YIELD, value)

    def leave(self, code: types.CodeType, frame: types.FrameType, kind: str, value: object) -> object:
        number = self.code_of(code)
        if number < 0:
            return monitoring.DISABLE
        with self.lock:
            try:
                call = self.active.get(id(frame)) or self.enter(frame, number)
                step = self.add(call, frame.f_lineno, kind)
                self.look(call, frame, step, ((RESULT, value),))
                if kind == RETURN:
                    self.exit(frame)
            except Exception as error:
                self.give_up(error)
        return None

    def on_raise(self, code: types.CodeType, _offset: int, error: BaseException) -> None:
        number = self.code_of(code)
        if number < 0:
            return
        with self.lock:
            try:
                frame = sys._getframe(1)
                call = self.active.get(id(frame)) or self.enter(frame, number)
                step = self.add(call, frame.f_lineno, RAISE)
                self.look(call, frame, step, ())
                self.write(call.scope, RESULT, self.text("o" + exception(error)), step)
            except Exception as failure:
                self.give_up(failure)

    def on_unwind(self, code: types.CodeType, _offset: int, _error: BaseException) -> None:
        if self.code_of(code) >= 0:
            with self.lock:
                self.exit(sys._getframe(1))

    def give_up(self, error: Exception) -> None:
        """Kaydedicideki hata programa sızmasın."""
        self.failure = error
        monitoring.set_events(monitoring.DEBUGGER_ID, 0)

    # Çağrılar

    def enter(self, frame: types.FrameType, number: int) -> Call:
        call = self.active.get(id(frame))
        if call is None:
            names = frame.f_globals
            held = self.modules.get(id(names))
            if held is None:
                held = self.modules[id(names)] = names, self.scope()
            module = held[1]
            code = frame.f_code
            if frame.f_locals is names:
                call = Call(len(self.calls), number, module, module, (), self.thread())
            else:
                used = {name for name in code.co_names if name in names and not isinstance(names[name], DEFINITIONS)}
                call = Call(len(self.calls), number, self.scope(), module, (*used, *self.stored[number]), self.thread())
            self.calls.append(call)
            self.active[id(frame)] = call
        parent = frame.f_back
        while parent is not None and id(parent) not in self.active:
            parent = parent.f_back
        self.entries.append((self.now(), call.uid, self.active[id(parent)].uid if parent is not None else -1))
        return call

    def exit(self, frame: types.FrameType) -> None:
        call = self.active.pop(id(frame), None)
        if call is None:
            return
        if call.scope is not call.module:
            call.scope.last.clear()
        # Çağrı daha kapanmadı, yerellerini hâlâ tutuyor. Bırakma işi sonraki adıma kalır.
        self.loose.update(call.reached)
        call.reached = {}

    def scope(self) -> Scope:
        scope = Scope(len(self.scopes))
        self.scopes.append(scope)
        return scope

    def now(self) -> int:
        return self.first + len(self.step_line)

    def add(self, call: Call, line: int, kind: str) -> int:
        if len(self.step_line) >= 2 * self.limit:
            self.trim(self.now() - self.limit)
        step = self.first + len(self.step_line)
        self.step_call.append(call.uid)
        self.step_line.append(line)
        self.step_kind.append(kind)
        return step

    # Değerler

    def text(self, text: str) -> int:
        index = self.text_index.get(text)
        if index is None:
            index = self.text_index[text] = len(self.texts)
            self.texts.append(text)
        return index

    def write(self, scope: Scope, name: str, index: int, step: int) -> None:
        scope.now[name] = index
        history = scope.history.get(name)
        if history is None:
            history = scope.history[name] = ([], [])
        if history[0] and history[0][-1] == step:
            history[1][-1] = index
        else:
            history[0].append(step)
            history[1].append(index)

    def look(self, call: Call, frame: types.FrameType, step: int, extra: Iterable[tuple[str, object]]) -> None:
        queue: list[tuple[Any, str, Any, int]] = []
        names = frame.f_locals
        self.scan(call.scope, names.items(), step, queue)
        if len(call.scope.last) > len(names):
            for name in call.scope.last.keys() - names.keys():
                if call.scope.last.pop(name) is not HIDDEN:
                    self.write(call.scope, name, GONE, step)
        if call.globals:
            names = frame.f_globals
            self.scan(call.module, [(name, names[name]) for name in call.globals if name in names], step, queue)
        for name, value in extra:
            cls = type(value)
            self.write(
                call.scope,
                name,
                self.text(atom(cls, value)) if cls in ATOMIC else self.refer(value, cls, queue, 0),
                step,
            )
        if self.loose:
            loose, self.loose = self.loose, {}
            self.release(loose)
        old = call.reached
        if not queue and not old:
            return
        reached: dict[int, Any] = {}
        call.reached = reached
        self.visit(queue, reached, step, call.depth)
        queue.clear()
        if old.keys() != reached.keys():
            for key in reached.keys() & old.keys():
                del old[key]
            self.release(old)

    def scan(self, scope: Scope, items: Iterable[tuple[str, Any]], step: int, queue: list[Any]) -> None:
        last, now = scope.last, scope.now
        for name, value in items:
            old = last.get(name, MISSING)
            if old is value or old is HIDDEN:
                continue
            cls = type(value)
            if old is MISSING and self.hidden(name, scope, step):
                last[name] = HIDDEN
                continue
            if cls in ATOMIC:
                last[name] = value
                index = self.text(atom(cls, value))
            else:
                index = self.refer(value, cls, queue, 0)
                last[name] = value if self.kinds[cls][0] is DEFINITION else LOOK
            if now.get(name) != index:
                self.write(scope, name, index, step)

    def hidden(self, name: str, scope: Scope, step: int) -> bool:
        if self.secret.search(name):
            self.write(scope, name, self.masked, step)
            return True
        # Yorumlayıcının ve pytest'in kendi adları.
        return name[0] in ".@" or (name.startswith("__") and name.endswith("__"))

    def classify(self, cls: type) -> tuple[str, Any]:
        found: tuple[str, Any]
        if issubclass(cls, DEFINITIONS):
            found = DEFINITION, None
        elif base := base_of(cls):
            found = base[1], base[0]
        elif self.is_own(cls):
            found = INSTANCE, (has_dict(cls), slots(cls))
        else:
            found = OPAQUE, None
        self.kinds[cls] = found
        return found

    def is_own(self, cls: type) -> bool:
        """Sınıf izlenen dosyalardan birinde mi tanımlı?"""
        if issubclass(cls, (Enum, BaseException, int, float, str, bytes, complex)) or cls.__module__ in (
            "builtins",
            "typing",
        ):
            return False
        if cls.__module__ == "__main__" or cls.__module__ == "types":
            return True
        path = getattr(sys.modules.get(cls.__module__), "__file__", None)
        return path is not None and self.wanted(path)

    def refer(self, value: Any, cls: type, queue: list[Any], depth: int) -> int:
        """Değerin metin sırası. İçi olan nesneyse bakılacaklara eklenir."""
        kind, how = self.kinds.get(cls) or self.classify(cls)
        if kind is OPAQUE:
            return self.text(opaque(value))
        if kind is DEFINITION:
            return self.text(definition(value))
        entry = self.known.get(id(value))
        if entry is None:
            uid = len(self.heap)
            entry = Entry(value, uid, self.text(f"@{uid}"), kind, cls.__qualname__)
            self.known[id(value)] = entry
            self.heap.append(entry)
            if len(self.known) > self.sweep_at:
                self.sweep()
        queue.append((value, kind, how, depth))
        return entry.index

    def visit(self, queue: list[tuple[Any, str, Any, int]], reached: dict[int, Any], step: int, deepest: int) -> None:
        for value, kind, how, depth in queue:
            key = id(value)
            if key in reached:
                continue
            if len(reached) >= BUDGET:
                self.partial += 1
                break
            entry = self.known[key]
            if depth > deepest and entry.encoded is not None:
                continue
            reached[key] = value
            if entry.last is not None and self.simple(entry, value, kind, how, step):
                continue
            omitted, content = self.content(entry, value, kind, how, queue, depth + 1)
            if entry.encoded != content or entry.omitted != omitted:
                self.store(entry, content, omitted, step)

    def simple(self, entry: Entry, value: Any, kind: str, how: Any, step: int) -> bool:
        """İçinde nesne olmayan kaplarda yalnızca değişen aralığa bakar. Kap artık yalın değilse ``False``."""
        old = entry.last
        if kind is TUPLE:
            return True
        size, before = how.__len__(value), len(old)
        if size > LIMIT or size < before:
            return False
        if kind is MAPPING:
            if not all(map(is_, old, dict.__iter__(value))):
                return False
            changed = list(compress(count(), map(is_not, old.values(), dict.values(value))))
            if not changed and size == before:
                return True
            start = changed[0] if changed else before
            stop = changed[-1] + 1 if size == before else size
            names = list(islice(dict.__iter__(value), start, stop))
            items = list(islice(dict.values(value), start, stop))
            if not ATOMIC.issuperset(map(type, items)) or not ATOMIC.issuperset(map(type, names)):
                return False
            old.update(zip(names, items))
            fresh = [index for pair in zip(names, items) for index in self.pair(*pair)]
            self.splice(entry, 2 * start, 2 * min(stop, before), fresh, step)
            return True
        if size == before:
            changed = list(compress(count(), map(is_not, old, how.__iter__(value))))
            if not changed:
                return True
            start, end = changed[0], size - changed[-1] - 1
        else:
            start, end = differ(old, list(how.__iter__(value)), is_not)
        items = list(islice(how.__iter__(value), start, size - end))
        if not ATOMIC.issuperset(map(type, items)):
            return False
        old[start : before - end] = items
        self.splice(entry, start, before - end, [self.text(atom(type(item), item)) for item in items], step)
        return True

    def pair(self, name: Any, item: Any) -> tuple[int, int]:
        cls = type(name)
        secret = cls is str and self.secret.search(name)
        return self.text(atom(cls, name)), self.masked if secret else self.text(atom(type(item), item))

    def content(
        self, entry: Entry, value: Any, kind: str, how: Any, queue: list[Any], depth: int
    ) -> tuple[int, list[int]]:
        """Kabın bütün içeriği. İçindeki nesneler de bakılacaklara eklenir."""
        entry.last = None
        omitted = 0
        if kind is INSTANCE or kind is MAPPING:
            if kind is INSTANCE:
                pairs = attributes(value, *how)
            elif (size := dict.__len__(value)) > LIMIT:
                omitted = size - LIMIT
                tail = list(islice(reversed(dict.items(value)), HALF))
                pairs = [*islice(dict.items(value), HALF), *reversed(tail)]
            else:
                pairs = list(dict.items(value))
                if ATOMIC.issuperset(map(type, chain.from_iterable(pairs))):
                    entry.last = dict(pairs)
            content = []
            for name, item in pairs:
                cls = type(name)
                content.append(self.text(atom(cls, name)) if cls in ATOMIC else self.refer(name, cls, queue, depth))
                if cls is str and self.secret.search(name):
                    content.append(self.masked)
                    continue
                cls = type(item)
                content.append(self.text(atom(cls, item)) if cls in ATOMIC else self.refer(item, cls, queue, depth))
            return omitted, content
        size = how.__len__(value)
        if size > LIMIT:
            omitted = size - LIMIT
            items = list(ends(how, value, size))
        else:
            items = list(how.__iter__(value))
            if ATOMIC.issuperset(map(type, items)):
                entry.last = items
        content = []
        for item in items:
            cls = type(item)
            content.append(self.text(atom(cls, item)) if cls in ATOMIC else self.refer(item, cls, queue, depth))
        return omitted, content

    def store(self, entry: Entry, now: list[int], omitted: int, step: int) -> None:
        old = entry.encoded
        if old is not None and entry.omitted == omitted:
            start, end = differ(old, now, ne)
            self.splice(entry, start, len(old) - end, now[start : len(now) - end], step)
            return
        entry.encoded, entry.omitted, entry.since = now, omitted, 0
        entry.steps.append(step)
        entry.changes.append([-1, omitted, *now])

    def splice(self, entry: Entry, start: int, stop: int, fresh: list[int], step: int) -> None:
        """İçeriğin ``start:stop`` aralığı yerine ``fresh`` geldi."""
        content = entry.encoded
        assert content is not None
        content[start:stop] = fresh
        entry.steps.append(step)
        if entry.since < CHAIN and 2 * len(fresh) <= len(content):
            entry.since += 1
            entry.changes.append([start, stop - start, *fresh])
        else:
            entry.since = 0
            entry.changes.append([-1, entry.omitted, *content])

    # Bellek

    def release(self, reached: dict[int, Any]) -> None:
        """Artık ulaşılmayan nesneleri bırakır. Yalnızca biz tutuyorsak program onu silmiştir."""
        keys = [key for key in reached if key in self.known]
        reached.clear()
        while True:
            left = []
            for key in keys:
                entry = self.known[key]
                if sys.getrefcount(entry.obj) <= ALONE:
                    del self.known[key]
                    entry.obj = entry.last = None
                else:
                    left.append(key)
            # Bırakılan liste, içindekinin son sahibi olabilir.
            if len(left) == len(keys):
                return
            keys = left

    def sweep(self) -> None:
        self.release(dict.fromkeys(self.known))
        self.sweep_at = max(1000, 2 * len(self.known))

    def trim(self, cut: int) -> None:
        """``cut`` adımından öncesini atar. O andaki durum ilk adımın durumu olur."""
        drop = cut - self.first
        del self.step_call[:drop], self.step_line[:drop], self.step_kind[:drop]
        self.first = cut
        alive = {call.scope.uid for call in self.active.values()} | {
            self.calls[uid].scope.uid for uid in self.step_call
        }
        alive |= {scope.uid for _, scope in self.modules.values()}
        for scope in self.scopes:
            if scope.uid not in alive:
                scope.history.clear()
                continue
            for name, (steps, values) in list(scope.history.items()):
                at = bisect_right(steps, cut) - 1
                if at > 0:
                    del steps[:at], values[:at]
                if steps[0] < cut:
                    steps[0] = cut
                    if values == [GONE]:
                        del scope.history[name]
        for entry in self.heap:
            at = bisect_right(entry.steps, cut) - 1
            if at >= 0:
                omitted, content = content_at(entry.changes, at)
                entry.steps[: at + 1] = [cut]
                entry.changes[: at + 1] = [[-1, omitted, *content]]
        self.output = [each for each in self.output if each[0] >= cut]


def reach(code: types.CodeType) -> dict[int, int]:
    """Satır, yerel adlardan başlayıp en çok kaç adım ötedeki nesneyi değiştirebilir?"""
    depths: dict[int, int] = defaultdict(int)
    calls = set()
    for each in get_instructions(code):
        line = each.positions.lineno if each.positions else None
        if line is None:
            continue
        name = each.opname
        if "ATTR" in name or "SUBSCR" in name or "SLICE" in name or each.argrepr == "[]":
            depths[line] += 1
        elif "CALL" in name or name in ("FOR_ITER", "YIELD_VALUE", "SEND"):
            calls.add(line)
    for line in calls:
        # Çağrılan kitaplık kodu izlenmez, verilen nesnenin biraz içine de bakılır.
        depths[line] += 2
    return depths


def differ(old: list[Any], now: list[Any], different: Callable[[Any, Any], bool]) -> tuple[int, int]:
    """Baştan ve sondan ortak öğe sayısı."""
    size = min(len(old), len(now))
    start = next(compress(count(), map(different, old, now)), size)
    end = next(compress(count(), map(different, reversed(old), reversed(now))), size)
    return start, min(end, size - start)


def content_at(changes: list[list[int]], at: int) -> tuple[int, list[int]]:
    full = at
    while changes[full][0] >= 0:
        full -= 1
    omitted, content = changes[full][1], changes[full][2:]
    for start, removed, *added in changes[full + 1 : at + 1]:
        content[start : start + removed] = added
    return omitted, content
