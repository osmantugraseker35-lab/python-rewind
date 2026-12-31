"""Rastgele ama hep aynı sonucu veren küçük programlar."""

import random

HEADER = """\
from collections import deque
class Kutu:
    def __init__(self, deger, ic=None):
        self.deger = deger
        self.ic = ic
    def koy(self, x):
        self.ic = x
        return self
class Yuva:
    __slots__ = ("x", "y")
    def __init__(self, x):
        self.x = x
def uret(n, kap):
    for i in range(n):
        kap.append(i)
        gelen = yield i
def degistir(kap, x):
    kap.append(x)
    if len(kap) > 3:
        kap.pop(0)
        kap = [kap, x]
        kap[0].insert(1, x)
    return kap
def genel(x):
    global g
    g = [x, g] if len(str(x)) < 40 else 0
    return g
def derin(n, kap):
    if n == 0:
        kap[-1:] = [kap[-1:], n]
        return kap
    yerel = [kap]
    derin(n - 1, yerel[0])
    return yerel
g = 0
"""
NAMES = "abcdef"
STARTS = ["[1, 2, 3]", "Kutu([1], Kutu(2))", "{1: [2]}", "[[1], [2, 3]]", "deque([1, 2])", "{1, 2}", "5"]


class Writer:
    def __init__(self, seed: int) -> None:
        self.random = random.Random(seed)
        self.lines = HEADER.splitlines()

    def name(self) -> str:
        return self.random.choice(NAMES)

    def atom(self) -> str:
        return self.random.choice(
            ["0", "1", "7", "-3", "2.5", "True", "None", "'x'", "'uzun metin'", "10**20", self.name()]
        )

    def value(self, depth: int = 0) -> str:
        if depth > 2 or self.random.random() < 0.3:
            return self.atom()
        inner = [self.value(depth + 1) for _ in range(self.random.randrange(4))]
        kind = self.random.randrange(9)
        if kind == 0:
            return "{" + ", ".join(f"{self.random.randrange(5)}: {each}" for each in inner) + "}"
        if kind == 1:
            return f"({', '.join(inner)}{',' if len(inner) == 1 else ''})"
        if kind == 2:
            return f"Kutu({', '.join(inner[:2]) or 0})"
        if kind == 3:
            return f"deque([{', '.join(inner)}], maxlen=3)"
        if kind == 4:
            return "{" + ", ".join(str(self.random.randrange(9)) for _ in range(3)) + "}"
        if kind == 5:
            return f"[{self.atom()} for {self.name()}{self.name()} in range({self.random.randrange(4)})]"
        return f"[{', '.join(inner)}]"

    def simple(self) -> str:
        a, b, n = self.name(), self.name(), self.random.randrange(-2, 4)
        return self.random.choice(
            [
                f"{a} = {self.value()}",
                f"{a} = {self.value()}",
                f"{a} = {b}",
                f"{a} = [{b}, {b}]",
                f"{a}.append({self.value(1)})",
                f"{a}[{n}] = {self.value(1)}",
                f"{a}[{n}][{abs(n)}] = {b}",
                f"{a}[1:2] = [{self.value(1)}]",
                f"del {a}[{n}]",
                f"{a}.pop()",
                f"{a}[{n}].append({b})",
                f"{a}.deger = {self.value(1)}",
                f"{a}.ic.deger = {b}",
                f"{a}.ic = {b}",
                f"{a}.koy({b}).deger = 5",
                f"{a}.add({n})",
                f"{a}.discard({n})",
                f"{a} |= {{{n}}}",
                f"{a} += [{b}]",
                f"{a} += 1; {a} += 1",
                f"{a}.clear()",
                f"{a}.reverse()",
                f"{a}.update({{{n}: {b}}})",
                f"{a} = degistir({b}, {self.atom()})",
                f"{a} = genel({b})",
                f"{a} = derin({abs(n)}, {b})",
                f"{a} = list(uret({abs(n)}, [{b}]))",
                f"{a} = uret(3, {b})",
                f"next({a})",
                f"del {a}",
                f"{a}, {b} = {b}, {a}",
                f"{a}[0].ic[0].append({n})",
                f"list(map(list.clear, {a}))",
                f"{a} = Yuva({b})",
                f"{a}.x = {self.value(1)}",
                f"{a}.extend(range({abs(n)}))",
                f"{a}.sort()",
                f"{a}.setdefault({n}, []).append({b})",
                f"raise ValueError({n})",
                f"for z in range({abs(n)}): {a}.append(z); {b} = [z, {b}]",
                f"{a}.rotate(1)",
                f"{a} = [{b}[0], {b}][::-1]",
            ]
        )

    def block(self, indent: str, count: int, depth: int = 0) -> None:
        for _ in range(count):
            roll = self.random.random()
            if roll < 0.12 and depth < 2:
                self.lines.append(f"{indent}for i{depth} in range({self.random.randrange(1, 4)}):")
                self.block(indent + "    ", 3, depth + 1)
            elif roll < 0.2 and depth < 2:
                self.lines.append(f"{indent}if {self.name()}:")
                self.block(indent + "    ", 2, depth + 1)
                self.lines.append(f"{indent}else:")
                self.block(indent + "    ", 2, depth + 1)
            else:
                # Komutların yarısı yanlış türe denk gelir, program yine sürer.
                self.lines += [
                    f"{indent}try:",
                    f"{indent}    {self.simple()}",
                    f"{indent}except Exception as hata:",
                    f"{indent}    pass",
                ]


def program(seed: int) -> str:
    writer = Writer(seed)
    inside = seed % 2 == 0
    if inside:
        writer.lines.append("def ana():")
    indent = "    " if inside else ""
    for name in NAMES:
        writer.lines.append(f"{indent}{name} = {writer.random.choice(STARTS)}")
    writer.block(indent, 25)
    if inside:
        writer.lines.append("ana()")
    return "\n".join(writer.lines) + "\n"
