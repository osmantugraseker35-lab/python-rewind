"""Kabarcık sıralaması. `j` ya da `sayilar` adına tıkla, şeritte nasıl ilerlediğini gör."""

import random


def sirala(sayilar):
    son = len(sayilar) - 1
    while son > 0:
        degisen = 0
        for j in range(son):
            if sayilar[j] > sayilar[j + 1]:
                sayilar[j], sayilar[j + 1] = sayilar[j + 1], sayilar[j]
                degisen = j
        son = degisen
    return sayilar


random.seed(4)
karisik = [random.randrange(100) for _ in range(24)]
print(sirala(karisik))
