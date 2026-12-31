"""Depth-first search in a maze: it backs out of dead ends, so the depth goes up and down."""

MAZE = [
    "#########",
    "#S..#...#",
    "#.#.#.#.#",
    "#.#...#.#",
    "#.#####.#",
    "#...#..E#",
    "#########",
]


def find(letter):
    for y, row in enumerate(MAZE):
        if letter in row:
            return y, row.index(letter)


def search(y, x, path):
    if MAZE[y][x] == "#" or (y, x) in path:
        return None
    path.append((y, x))
    if MAZE[y][x] == "E":
        return path
    for dy, dx in ((1, 0), (0, 1), (-1, 0), (0, -1)):
        if search(y + dy, x + dx, path):
            return path
    path.pop()
    return None


path = search(*find("S"), [])
print("out in", len(path), "steps")
