# Python Rewind

Records a Python program line by line and lets you step backward and forward. Click a variable to list every line that changed it, click a line number to list every time it ran.

**[Try it in the browser](https://osmantugraseker35-lab.github.io/python-rewind/)** · [Türkçe](#gerisar)

Windows: [download python-rewind.exe](https://github.com/osmantugraseker35-lab/python-rewind/releases/latest/download/python-rewind.exe). No installer, works offline, needs WebView2 (included in Windows 11). The file is unsigned, so Windows warns on first run. It checks GitHub for a new version at startup and updates itself.

If you have an older `gerisar.exe`, download `python-rewind.exe` once by hand: the old file cannot update itself. Your saved work is kept.

The interface opens in English; the button next to the theme button switches to Turkish. Command line (Python 3.12+, no dependencies): `gerisar program.py`, or `pytest --gerisar` for a recording of each failing test. Its output is in Turkish.

---

# gerisar

Python programını satır satır kaydeder, sonra tarayıcıda ileri geri sardırır. "Bu değer nerede bozuldu?" sorusunun yanıtı için kesme noktası koyup programı baştan çalıştırmak gerekmez: değişkene tıklarsın, onu değiştiren bütün satırlar sıralanır, istediğin ana gidersin.

**[Tarayıcıda dene](https://osmantugraseker35-lab.github.io/python-rewind/)**

![Kabarcık sıralamasının kaydı: üstte çağrı derinliği ve j değişkeninin çizimi, altta kod, değerler ve j'nin geçmişi](docs/siralama.png)

## İndir

Windows için [python-rewind.exe](https://github.com/osmantugraseker35-lab/python-rewind/releases/latest/download/python-rewind.exe): indirip çift tıkla, kurulum istemez, internetsiz çalışır. Dosya imzalı olmadığı için Windows ilk açılışta uyarır; "Ek bilgi", sonra "Yine de çalıştır" de. Microsoft Edge WebView2 gerekir, Windows 11'de hazır gelir. Program her açılışta yeni sürüm var mı diye GitHub'a bakar ve kendini günceller.

Eski `gerisar.exe` sende duruyorsa `python-rewind.exe` dosyasını bir kez elle indir; eskisi kendini güncelleyemez. Kayıtların durur.

## VS Code ve Visual Studio

Güvendiğin .py dosyasını aç. Program bilgisayarında çalışır, kayıt tarayıcıda açılır. Node.js 24+ ve Python 3.12+ gerekir.

- **VS Code** için [VSIX paketini indir](https://github.com/osmantugraseker35-lab/editor-araclari/releases/latest/download/Editor-Araclari.vsix). Eklentiler menüsünde **Install from VSIX** ile kur. Dosyada sağ tıkla ve **GeriSar: Python dosyasını çalıştır ve kaydı aç** komutunu seç.
- **Visual Studio 2022 veya 2026** için [ZIP paketini indir](https://github.com/osmantugraseker35-lab/editor-araclari/releases/latest/download/VisualStudio.zip) ve sabit bir klasöre çıkar. **Araçlar → Harici Araçlar** altında GeriSar komutunu [kurulum kılavuzundaki](https://github.com/osmantugraseker35-lab/editor-araclari#readme) ayarlarla ekle. Dosyayı kaydedip **Araçlar → GeriSar** ile çalıştır.

## Kullanım

Python 3.12 ya da üstü gerekir, başka bağımlılığı yoktur.

```sh
uv tool install git+https://github.com/osmantugraseker35-lab/gerisar

gerisar program.py arg1 arg2     # program.gerisar.html yazar
gerisar --ac program.py          # bitince tarayıcıda açar
gerisar -m paket.modul
```

Program her zamanki gibi çalışır: argümanları, çıktısı, hata dökümü ve çıkış kodu değişmez. Çıkan HTML tek dosyadır, sunucu istemez, birine gönderebilirsin.

| Seçenek | |
| --- | --- |
| `-c`, `--cikti DOSYA` | kaydın yazılacağı dosya |
| `--adim SAYI` | tutulacak son adım sayısı, varsayılan 200.000 |
| `--dahil KLASÖR` | bulunduğun klasör dışında izlenecek kod |
| `--gizle DESEN` | değeri yazılmayacak değişken adları |

Kalan testlerin kaydını almak için:

```sh
pytest --gerisar                 # gerisar-kayit/ klasörüne, her kalan test için bir dosya
```

Programın yalnızca bir parçası için:

```python
from gerisar import kaydet

with kaydet("siparis.html"):
    siparisi_isle(no)
```

## İzleyici

Üstteki şerit programın çağrı derinliğidir, kırmızı çarpılar istisnalar. Şeride tıklayıp sürükleyerek gezilir, tekerlekle yakınlaşılır. Bir değişken seçince değeri sayıysa altına çizilir.

| Tuş | |
| --- | --- |
| `←` `→` | bir adım |
| `Shift` + `←` `→` | çağrının içine girmeden bir adım |
| `,` `.` | seçili değişkenin önceki, sonraki değişimi |
| `Home` `End` | baş, son |

Satır numarasına tıklayınca o satırın her çalışması gelir. Geçmişteki süzgeç `< 0`, `== None` ya da düz metin alır. Listelerin, sözlüklerin ve nesnelerin içindeki her öğenin de ayrı geçmişi vardır: `sepet.urunler[2]` gibi.

## Nasıl çalışıyor

Kayıt `sys.monitoring` ile alınır ([PEP 669](https://peps.python.org/pep-0669/)). Her satırdan sonra o satırın dokunabileceği değerlere bakılır ve yalnızca değişenler yazılır, o yüzden 180 bin adımlık bir kayıt 1 MB'ın altında kalır. Nesneler kimlikleriyle izlenir: aynı listeye iki addan bakılıyorsa kayıtta da tek liste vardır, biri üzerinden yapılan değişiklik ötekinde görünür.

Değerler okunurken programın kendi kodu (`__repr__`, `__getattr__`, `__eq__`, özellikler) çağrılmaz, yani kayıt programın davranışını değiştirmez.

Testler rastgele üretilen 240 programı kaydedip sonucu, `sys.settrace` ile her satırda her şeyin kopyasını alan ayrı bir izleyiciyle karşılaştırır.

## Hız

Kayıt pahalıdır, adım başına 15-20 mikrosaniye tutar. Uzun süren programda `kaydet` bloğuyla yalnızca ilgilendiğin yeri kaydetmek daha iyidir.

| Program | Kayıtsız | Kayıtlı | Adım | Dosya |
| --- | --- | --- | --- | --- |
| özyinelemeli `fib(20)` | 2 ms | 1,3 s | 66 bin | 535 KB |
| 200 sayıyı kabarcık sıralaması | 8 ms | 0,8 s | 50 bin | 124 KB |
| 20 bin rastgele sözcük sayma | 31 ms | 3,8 s | 180 bin | 953 KB |

Süreler Python'un açılışını ve dosyanın yazılmasını içerir (kayıtlı), Windows 11, Python 3.14.

## Sınırlar

- **Kayıt dosyası programın değerlerini içerir.** Adı `parola`, `password`, `api_key`, `access_token` gibi olan değişkenler yazılmaz ama başka adla duran gizli bilgi yazılır. Paylaşmadan önce buna göre düşün.
- Yalnızca kendi kodun kaydedilir, standart kütüphane ve kurulu paketler tek adımda geçilir. Bir paketin arka planda değiştirdiği nesne, kendi kodun o nesneye yeniden baktığında güncellenir.
- 1000 öğeden uzun listelerin ilk ve son 500 öğesi tutulur.
- Bir satırda birden çok iş varsa adım yine o satırdır, ara değerler ayrı görünmez.
- Alt süreçler kaydedilmez.

## Geliştirme

```sh
uv sync
uv run pytest -n auto            # izleyici testleri için node gerekir
npm ci --prefix sayfa && uv run python sayfa/kur.py   # deneme sayfası, dist-sayfa/
```

Deneme sayfası Python'u [Pyodide](https://pyodide.org) (MPL-2.0) ile tarayıcıda çalıştırır.

## Lisans

MIT

## İzleme dışında bırakma

`gerisar --haric uretilen --haric yardimci.py ana.py` seçilen dosya ve klasörlerin adımlarını atlar. Yollar çalışma klasörüne göredir. Hariç tutma `--dahil` seçeneğine üstün gelir. Kod çalışır, çıktısı ve diğer dosyalara döndürdüğü değerler kayda girebilir.

## Sorumluluk reddi

Yazılım ve belgeler hata içerebilir. Önemli işlemlerden önce sonuçları doğrulayın ve verilerinizi yedekleyin. Hatalı hesaplama, eksik veya yanlış sonuç, veri kaybı, kullanım hatası ya da bu içeriklerin kullanımından doğabilecek diğer zararlar için yürürlükteki hukukun izin verdiği ölçüde hiçbir sorumluluk kabul etmiyorum.
