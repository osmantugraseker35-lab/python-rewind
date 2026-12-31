"""Labirentte derinlemesine arama: çıkmaza girince geri döner, şeritte derinlik iner çıkar."""

LABIRENT = [
    "#########",
    "#G..#...#",
    "#.#.#.#.#",
    "#.#...#.#",
    "#.#####.#",
    "#...#..C#",
    "#########",
]


def bul(harf):
    for y, satir in enumerate(LABIRENT):
        if harf in satir:
            return y, satir.index(harf)


def ara(y, x, yol):
    if LABIRENT[y][x] == "#" or (y, x) in yol:
        return None
    yol.append((y, x))
    if LABIRENT[y][x] == "C":
        return yol
    for dy, dx in ((1, 0), (0, 1), (-1, 0), (0, -1)):
        if ara(y + dy, x + dx, yol):
            return yol
    yol.pop()
    return None


yol = ara(*bul("G"), [])
print(len(yol), "adımda çıkıldı")
