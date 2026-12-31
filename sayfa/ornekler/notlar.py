"""İki öğrencinin notları neden birbirine karışıyor?"""


class Ogrenci:
    def __init__(self, ad, notlar=[]):
        self.ad = ad
        self.notlar = notlar

    def not_ver(self, puan):
        self.notlar.append(puan)

    def ortalama(self):
        return sum(self.notlar) / len(self.notlar)


deniz = Ogrenci("Deniz")
evren = Ogrenci("Evren")

for puan in (90, 95, 100):
    deniz.not_ver(puan)

for puan in (40, 55):
    evren.not_ver(puan)

for ogrenci in (deniz, evren):
    print(ogrenci.ad, ogrenci.ortalama())
