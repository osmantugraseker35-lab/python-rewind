"""Kasa raporu: indirimli satışların toplamını bulur."""


class Sepet:
    def __init__(self, musteri):
        self.musteri = musteri
        self.urunler = []

    def ekle(self, ad, fiyat, adet=1):
        self.urunler.append((ad, fiyat, adet))

    def toplam(self):
        return sum(fiyat * adet for _, fiyat, adet in self.urunler)


def indirim(toplam, oran):
    return toplam - toplam * oran // 100


def rapor(sepetler, oranlar):
    kasa = {}
    for sepet in sepetler:
        oran = oranlar.get(sepet.musteri, 0)
        odenen = indirim(sepet.toplam(), oran)
        kasa[sepet.musteri] = odenen
        print(sepet.musteri, odenen)
        if odenen < 0:
            raise ValueError("kasa eksiye düştü")
    return sum(kasa.values())


oranlar = {"Ada": 10, "Can": 20}
oranlar["Efe"] = oranlar["Can"] * 7

sepetler = []
for musteri in ("Ada", "Can", "Efe"):
    sepet = Sepet(musteri)
    for no in range(1, 5):
        sepet.ekle(f"ürün {no}", 25 * no)
    sepetler.append(sepet)

print(rapor(sepetler, oranlar))
