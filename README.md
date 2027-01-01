# Python Rewind

Records a Python program line by line so you can step backward and forward through it.

**[Open in the browser](https://osmantugraseker35-lab.github.io/python-rewind/?lang=en)** · **[Download for Windows](https://github.com/osmantugraseker35-lab/python-rewind/releases/latest/download/python-rewind.exe)**

English · [Türkçe](#gerisar)

![Python Rewind](docs/screenshot-en.webp)

It records your Python program line by line and lets you wind it forward and backward in the browser. To answer "where did this value go wrong?" you do not need to set breakpoints and run the program again: click the variable, all the lines that changed it are listed, and you jump to the moment you want. In Turkish the app is called gerisar.

The interface opens in English; the button next to the theme button switches to Turkish. The command line writes in English; add `--lang tr` for Turkish.

## Download

For Windows: [python-rewind.exe](https://github.com/osmantugraseker35-lab/python-rewind/releases/latest/download/python-rewind.exe). Download and double-click; no installation, works offline. The file is unsigned, so Windows warns on first run: choose "More info", then "Run anyway". It needs Microsoft Edge WebView2, which Windows 11 includes. It checks GitHub for a new version at startup and updates itself.

If you still have `gerisar.exe`, download `python-rewind.exe` once by hand; the old file cannot update itself. Your saved work stays.

## VS Code and Visual Studio

Open a .py file you trust. The program runs on your computer and the recording opens in the browser. Needs Node.js 24+ and Python 3.12+.

- **VS Code**: [download the VSIX package](https://github.com/osmantugraseker35-lab/editor-tools/releases/latest/download/Editor-Araclari.vsix). Install it with **Install from VSIX** in the Extensions menu. Right-click in the file and choose **GeriSar: Python dosyasını çalıştır ve kaydı aç** (run the Python file and open the recording).
- **Visual Studio 2022 or 2026**: [download the ZIP package](https://github.com/osmantugraseker35-lab/editor-tools/releases/latest/download/VisualStudio.zip) and unpack it into a permanent folder. Add the GeriSar command under **Tools → External Tools** with the settings in the [setup guide](https://github.com/osmantugraseker35-lab/editor-tools#readme) (in Turkish). Save the file and run it with **Tools → GeriSar**.

## Usage

Needs Python 3.12 or newer, no other dependencies.

```sh
uv tool install git+https://github.com/osmantugraseker35-lab/python-rewind

gerisar program.py arg1 arg2     # writes program.gerisar.html
gerisar --open program.py          # opens it in the browser when done
gerisar -m package.module
```

`.kdv` files from [Kodevi](https://github.com/Umvtt/kodevi), a separate program that belongs to someone else, open and record like `.py` files. Recording a file runs it, so only do that with files you trust.

The program runs as usual: its arguments, output, traceback and exit code do not change. The HTML that comes out is a single file, needs no server, and you can send it to someone.

| Option | |
| --- | --- |
| `-c`, `--output FILE` | file to write the recording to |
| `--steps NUMBER` | number of last steps to keep, 200,000 by default |
| `--include FOLDER` | code outside the current folder to trace |
| `--hide PATTERN` | names of variables whose values are not written |
| `--lang en\|tr` | language of the messages and the recording, English by default |

The Turkish option names (`--cikti`, `--adim`, `--gizle` and the rest) still work.

To record failing tests:

```sh
pytest --gerisar                 # into gerisar-kayit/, one file per failing test
```

For only part of a program:

```python
from gerisar import kaydet

with kaydet("order.html"):
    process_order(no)
```

## The viewer

The strip at the top is the program's call depth; red crosses are exceptions. Click and drag on the strip to move, use the wheel to zoom. When you select a variable and its value is a number, it is plotted underneath.

| Key | |
| --- | --- |
| `←` `→` | one step |
| `Shift` + `←` `→` | one step without going into the call |
| `,` `.` | previous, next change of the selected variable |
| `Home` `End` | start, end |

Clicking a line number shows every time that line ran. The history filter takes `< 0`, `== None` or plain text. Every item inside lists, dictionaries and objects has its own history, such as `basket.items[2]`.

## How it works

The recording is made with `sys.monitoring` ([PEP 669](https://peps.python.org/pep-0669/)). After each line the values that line could have touched are looked at and only the changed ones are written, so a recording of 180 thousand steps stays under 1 MB. Objects are tracked by identity: if the same list is seen through two names, there is one list in the recording too, and a change through one shows in the other.

While reading values, the program's own code (`__repr__`, `__getattr__`, `__eq__`, properties) is not called, so recording does not change the program's behaviour.

The tests record 240 randomly generated programs and compare the result with a separate tracer that takes a copy of everything at every line with `sys.settrace`.

## Speed

Recording is expensive, 15-20 microseconds per step. In a long-running program it is better to record only the part you care about with a `kaydet` block.

| Program | Plain | Recorded | Steps | File |
| --- | --- | --- | --- | --- |
| recursive `fib(20)` | 2 ms | 1.3 s | 66 thousand | 535 KB |
| bubble sort of 200 numbers | 8 ms | 0.8 s | 50 thousand | 124 KB |
| counting 20 thousand random words | 31 ms | 3.8 s | 180 thousand | 953 KB |

The recorded times include Python startup and writing the file. Windows 11, Python 3.14.

## Limits

- **The recording file contains your program's values.** Variables named like `parola`, `password`, `api_key`, `access_token` are not written, but a secret held under another name is. Think about this before sharing.
- Only your own code is recorded; the standard library and installed packages are passed in one step. An object a package changes in the background is updated when your own code looks at it again.
- For lists longer than 1000 items the first and last 500 are kept.
- If one line does several things, the step is still that line; intermediate values are not shown separately.
- Child processes are not recorded.

## Development

```sh
uv sync
uv run pytest -n auto            # viewer tests need node
npm ci --prefix sayfa && uv run python sayfa/kur.py   # demo page, dist-sayfa/
```

The demo page runs Python in the browser with [Pyodide](https://pyodide.org) (MPL-2.0).

## License

MIT

## Leaving code out of the trace

`gerisar --haric generated --haric helper.py main.py` skips the steps of the chosen files and folders. Paths are relative to the working folder. Exclusion wins over `--dahil`. The code still runs; its output and the values it returns to other files can still enter the recording.

## Disclaimer

Software and documents may contain errors. Verify results and back up your data before important operations. To the extent permitted by applicable law, I accept no liability for wrong calculations, incomplete or incorrect results, data loss, user mistakes or other damage that may arise from using this material.

---

# gerisar

Python programını satır satır kaydedip ileri geri sardırır.

**[Tarayıcıda aç](https://osmantugraseker35-lab.github.io/python-rewind/?lang=tr)** · **[Windows için indir](https://github.com/osmantugraseker35-lab/python-rewind/releases/latest/download/python-rewind.exe)**

[English](#python-rewind) · Türkçe

![Python Rewind, Türkçe arayüz](docs/screenshot-tr.webp)

Python programını satır satır kaydeder, sonra tarayıcıda ileri geri sardırır. "Bu değer nerede bozuldu?" sorusunun yanıtı için kesme noktası koyup programı baştan çalıştırmak gerekmez: değişkene tıklarsın, onu değiştiren bütün satırlar sıralanır, istediğin ana gidersin.

## İndir

Windows için [python-rewind.exe](https://github.com/osmantugraseker35-lab/python-rewind/releases/latest/download/python-rewind.exe): indirip çift tıkla, kurulum istemez, internetsiz çalışır. Dosya imzalı olmadığı için Windows ilk açılışta uyarır; "Ek bilgi", sonra "Yine de çalıştır" de. Microsoft Edge WebView2 gerekir, Windows 11'de hazır gelir. Program her açılışta yeni sürüm var mı diye GitHub'a bakar ve kendini günceller.

Eski `gerisar.exe` sende duruyorsa `python-rewind.exe` dosyasını bir kez elle indir; eskisi kendini güncelleyemez. Kayıtların durur.

## VS Code ve Visual Studio

Güvendiğin .py dosyasını aç. Program bilgisayarında çalışır, kayıt tarayıcıda açılır. Node.js 24+ ve Python 3.12+ gerekir.

- **VS Code** için [VSIX paketini indir](https://github.com/osmantugraseker35-lab/editor-tools/releases/latest/download/Editor-Araclari.vsix). Eklentiler menüsünde **Install from VSIX** ile kur. Dosyada sağ tıkla ve **GeriSar: Python dosyasını çalıştır ve kaydı aç** komutunu seç.
- **Visual Studio 2022 veya 2026** için [ZIP paketini indir](https://github.com/osmantugraseker35-lab/editor-tools/releases/latest/download/VisualStudio.zip) ve sabit bir klasöre çıkar. **Araçlar → Harici Araçlar** altında GeriSar komutunu [kurulum kılavuzundaki](https://github.com/osmantugraseker35-lab/editor-tools#readme) ayarlarla ekle. Dosyayı kaydedip **Araçlar → GeriSar** ile çalıştır.

## Kullanım

Python 3.12 ya da üstü gerekir, başka bağımlılığı yoktur.

```sh
uv tool install git+https://github.com/osmantugraseker35-lab/python-rewind

gerisar program.py arg1 arg2     # program.gerisar.html yazar
gerisar --ac program.py          # bitince tarayıcıda açar
gerisar -m paket.modul
```

[Kodevi](https://github.com/Umvtt/kodevi) ayrı ve başkasına ait bir programdır; onun `.kdv` dosyaları da `.py` dosyaları gibi açılır ve kaydı alınır. Kayıt almak dosyayı çalıştırır, yalnızca güvendiğin dosyada kullan.

Program her zamanki gibi çalışır: argümanları, çıktısı, hata dökümü ve çıkış kodu değişmez. Çıkan HTML tek dosyadır, sunucu istemez, birine gönderebilirsin.

| Seçenek | |
| --- | --- |
| `-c`, `--cikti DOSYA` | kaydın yazılacağı dosya |
| `--adim SAYI` | tutulacak son adım sayısı, varsayılan 200.000 |
| `--dahil KLASÖR` | bulunduğun klasör dışında izlenecek kod |
| `--gizle DESEN` | değeri yazılmayacak değişken adları |
| `--lang en\|tr` | iletilerin ve kaydın dili, verilmezse İngilizce |

Seçeneklerin İngilizce adları da çalışır: `--output`, `--open`, `--steps`, `--include`, `--exclude`, `--hide`.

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
