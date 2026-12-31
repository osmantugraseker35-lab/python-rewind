import builtins
import linecache
from typing import Any

import pytest
from programs import program
from replay import Replay, watch

from gerisar.recorder import Recorder
from gerisar.report import export

NAME = "<deneme>"


def record(source: str, limit: int = 200_000) -> dict[str, Any]:
    linecache.cache[NAME] = len(source), None, source.splitlines(True), NAME
    recorder = Recorder(lambda path: path == NAME, limit)
    code = compile(source, NAME, "exec")
    recorder.start()
    try:
        exec(code, {"__name__": "__main__", "__builtins__": builtins})
    except Exception:
        pass
    finally:
        recorder.stop()
    assert recorder.failure is None, recorder.failure
    return export(recorder, NAME)


def is_loop(data: dict[str, Any], line: int) -> bool:
    return data["files"][0]["source"].splitlines()[line - 1].lstrip().startswith("for z")


def line_steps(data: dict[str, Any]) -> list[int]:
    """İstisna adımları ve aynı satırın art arda ikinci kez görünmesi dışında kalanlar."""
    call, line, kind = (data["step"][name] for name in ("call", "line", "kind"))
    current: dict[int, int] = {}
    kept = []
    for step in range(len(line)):
        repeated = current.get(call[step]) == line[step] and not is_loop(data, line[step])
        if kind[step] == "h" or (kind[step] == "s" and repeated):
            continue
        current[call[step]] = line[step] if kind[step] == "s" else -1
        kept.append(step)
    return kept


def compare(source: str, limit: int = 200_000) -> dict[str, Any]:
    linecache.cache[NAME] = len(source), None, source.splitlines(True), NAME
    expected = watch(compile(source, NAME, "exec"), {"__name__": "__main__", "__builtins__": builtins}, NAME)
    data = record(source, limit)
    replay = Replay(data)
    steps = line_steps(data)
    if limit < len(expected):
        # Pencerenin ilk adımı, saf izleyicinin saymadığı bir adım olabilir.
        steps = steps[1:]
        expected = expected[-len(steps) :]
    events = [("s" if data["step"]["kind"][step] == "s" else "d", data["step"]["line"][step]) for step in steps]
    assert events == [each[:2] for each in expected]
    for step, (_, line, shown) in zip(steps, expected):
        assert replay.locals(step) == shown, f"adım {step}, satır {line}: {source.splitlines()[line - 1]}"
    return data


@pytest.mark.parametrize("seed", range(200))
def test_random_programs_replay_like_a_naive_tracer(seed: int) -> None:
    compare(program(seed))


@pytest.mark.parametrize("seed", range(200, 240))
def test_only_the_end_is_kept_when_the_program_is_long(seed: int) -> None:
    data = compare(program(seed), limit=40)
    assert len(data["step"]["line"]) <= 80
    assert data["first"] % 40 == 0
    assert all(step >= 0 for scope in data["scopes"] for _, steps, _ in scope for step in steps)


def last(data: dict[str, Any], name: str) -> str:
    """Modüldeki adın son değeri."""
    scope = data["calls"][0][2]
    values = next(values for each, _, values in data["scopes"][scope] if each == name)
    return data["texts"][values[-1]] if values[-1] >= 0 else "yok"


def test_user_code_is_never_called() -> None:
    record("""
class Patlar(list):
    def __iter__(self): raise SystemExit
    def __len__(self): raise SystemExit
    def __eq__(self, other): raise SystemExit
    def __repr__(self): raise SystemExit
    def __getattribute__(self, name): raise SystemExit
    __hash__ = None
class Sozluk(dict):
    items = values = keys = __iter__ = __len__ = __getitem__ = None
class Nesne:
    def __getattr__(self, name): raise SystemExit
    def __bool__(self): raise SystemExit
    __class__ = property(lambda self: 1 / 0)
a = Patlar([1, 2])
b = Sozluk(x=1)
c = Nesne()
d = [a, b, c]
e = ValueError(a)
f = 1
""")


def test_objects_die_when_the_program_drops_them() -> None:
    data = record("""
log = []
class Gider:
    def __init__(self, ad): self.ad = ad
    def __del__(self): log.append(self.ad)
def f():
    x = Gider("yerel")
    y = [x]
f()
bitti = list(log)
z = Gider("silinen")
del z
silindi = list(log)
k = [Gider(i) for i in range(3)]
k.pop()
k[0] = None
kalan = list(log)
""")
    replay = Replay(data)
    shown = {
        name: value[2]
        for name, value in replay.locals(len(data["step"]["line"]) - 1).items()
        if name in ("bitti", "silindi", "kalan")
    }
    assert shown == {
        "bitti": ["syerel"],
        "silindi": ["syerel", "ssilinen"],
        "kalan": ["syerel", "ssilinen", "i2", "i0"],
    }


def test_secrets_are_not_written() -> None:
    data = record("""
class Ayar:
    def __init__(self, sifre): self.api_key = sifre
password = "gizli-1"
ayar = Ayar("gizli-2")
baslik = {"access_token": "gizli-3", "dil": "tr"}
baslik["access_token"] = "gizli-4"
token = "açık"
""")
    assert not [text for text in data["texts"] if "gizli" in text]
    assert last(data, "password") == "x"
    assert last(data, "token") == "saçık"


def test_long_containers_keep_both_ends() -> None:
    data = record("""
a = list(range(5000))
a[2] = 'x'
a[-1] = 'y'
b = {i: i for i in range(3000)}
b[0] = 'z'
b['yeni'] = 1
c = 1
""")
    replay = Replay(data)
    step = len(data["step"]["line"]) - 1
    texts = [[data["texts"][index] for index in replay.content(uid, step)] for uid in range(2)]
    assert sorted(len(each) for each in texts) == [1000, 2000]
    a, b = sorted(texts, key=len)
    assert (a[2], a[499], a[500], a[-1]) == ("sx", "i499", "i4500", "sy")
    assert (b[1], b[-2], b[-1]) == ("sz", "syeni", "i1")


def test_exception_travels_up_the_calls() -> None:
    data = record("""
def ic(x):
    return 1 / x
def dis():
    try:
        ic(0)
    finally:
        a = 1
dis()
""")
    raised = [
        (data["codes"][data["calls"][call][0]][0], line)
        for call, line, kind in zip(*map(data["step"].get, ("call", "line", "kind")))
        if kind == "h"
    ]
    assert raised[:2] == [("ic", 3), ("dis", 6)]
    assert raised[-1] == ("<module>", 9)


def test_async_and_threads_keep_their_own_callers() -> None:
    data = record("""
import asyncio, threading
async def bekle(n):
    await asyncio.sleep(0)
    return n * 2
async def ana():
    return await asyncio.gather(bekle(1), bekle(2))
sonuc = asyncio.run(ana())
def isle(ad):
    for i in range(50):
        yerel = [ad, i]
isler = [threading.Thread(target=isle, args=(ad,)) for ad in "xyz"]
for each in isler:
    each.start()
for each in isler:
    each.join()
""")
    names = [data["codes"][call[0]][0] for call in data["calls"]]
    replay = Replay(data)
    assert replay.locals(len(data["step"]["line"]) - 1)["sonuc"] == ("list", "l", ["i2", "i4"])
    workers = [number for number, name in enumerate(names) if name == "isle"]
    assert len({data["calls"][number][3] for number in workers}) == 3
    assert all(parent == -1 for _, call, parent in data["entries"] if call in workers)
    for number in workers:
        assert sum(call == number for call in data["step"]["call"]) == 102


def test_same_program_output_with_and_without_recording(capsys: pytest.CaptureFixture[str]) -> None:
    source = """
import sys
try:
    exit(3)
except SystemExit as e:
    print(e.code)
print(sys.gettrace(), len(list(locals())) > 0)
"""
    exec(compile(source, NAME, "exec"), {"__name__": "__main__"})
    plain = capsys.readouterr().out
    record(source)
    assert capsys.readouterr().out == plain
