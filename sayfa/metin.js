// Sayfanın İngilizce yazıları. Anahtar, yazının Türkçesidir; yeni yazı eklenince buraya da eklenir.
(() => {
  const KEY = 'python-rewind:language';
  const EN = {
    "Python programını satır satır kaydeder, sonra ileri geri sardırır. Bir değişkene tıkla, onu değiştiren satırlar sıralansın.": "Record Python execution line by line and step backward or forward. Click a variable to see which lines changed it.",
    "Örnek": "Example",
    "Kasa neden eksiye düştü?": "Why did the balance go negative?",
    "Notlar neden karışıyor?": "Why are grades mixed up?",
    "Kabarcık sıralaması": "Bubble sort",
    "Labirentte arama": "Maze search",
    "Kodu değiştir": "Edit code",
    "Kaydı indir": "Download recording",
    "VS Code ve Visual Studio’da kullan": "Use with VS Code and Visual Studio",
    "Güvendiğin .py dosyasını aç. Program bilgisayarında çalışır, kayıt tarayıcıda açılır. Node.js 24+ ve Python 3.12+ gerekir.": "Open a trusted .py file. It runs locally and the recording opens in your browser. Requires Node.js 24+ and Python 3.12+.",
    "VS Code’da sağ tıkla ve “GeriSar: Python dosyasını çalıştır ve kaydı aç” komutunu seç. Visual Studio’da Araçlar → Harici Araçlar menüsüne GeriSar komutunu ekle.": "Right-click in VS Code and select “GeriSar: Python dosyasını çalıştır ve kaydı aç”. In Visual Studio, add GeriSar under Tools → External Tools.",
    "Kurulum": "Installation",
    "Python kodu": "Python code",
    "Girdi": "Input",
    "Çalıştır": "Run",
    "Geri dön": "Back",
    "Bağlantıyı kopyala": "Copy link",
    "Kod tarayıcında çalışır, hiçbir yere gönderilmez. İlk çalıştırmada 13 MB Python iner.": "Code runs locally in your browser. The first run downloads 13 MB of Python.",
    "Programın kaydı": "Program recording",
    "Çalıştırınca kaydı açılır.": "Run the program to view its recording.",
    "kayit": "recording",
    "Senin yazdığın": "Your code",
    "Kopyalandı": "Copied",
    "Adresi elle kopyala": "Copy from the address bar",
    "Paylaşılan program": "Shared program",
    "Son yazdığın": "Last edited",
    "Çalışıyor.": "Running.",
    "Kod durmadı, çalışması kesildi.": "Execution timed out.",
    "Python yüklenemedi. Bağlantını denetleyip yeniden çalıştır.": "Could not load Python. Check your connection and try again.",
    "Python iniyor.": "Downloading Python.",
    "Tarayıcı kaydedemedi. Dosya olarak indirebilirsin.": "Your browser could not save this item. You can download it as a file.",
    "Kaydedildi": "Saved",
    "Kaydet": "Save",
    "Bu adda bir kayıt var, onun yerine geçer.": "Saving will overwrite the existing item with this name.",
    "Adı ": "Name ",
    "Vazgeç": "Cancel",
    "Dosya olarak indir": "Download as a file",
    "Bu tarayıcıda saklanır, hiçbir yere gönderilmez.": "Saved in this browser only. Nothing is uploaded.",
    "Yazdığını kaydedelim mi?": "Save changes?",
    "Kaydetmezsen geri gelmez.": "Unsaved changes will be lost.",
    "Kaydetme": "Discard changes",
    "Sil": "Delete",
    "Silinsin mi?": "Confirm deletion",
    "Aç": "Open",
    "Daha kaydettiğin bir şey yok. “Kaydet” ile sakladıkların burada durur.": "No saved items yet. Select Save to keep your work here.",
    "Bilgisayardan dosya aç": "Open a local file",
    "Kapat": "Close",
    "gerisar": "Python Rewind",
    "gerisar: Python programını geriye sar": "Python Rewind",
    "Python programını satır satır kaydeder, çalışmasını ileri geri sardırır. Bir değişkeni hangi satırın ne zaman değiştirdiğini gösterir.": "Records a Python program line by line and lets you step backward and forward. Shows which line changed a variable and when.",
    "satır satır buradan okur)": "reads one line at a time)",
    "Tek HTML dosyası, sayfa olmadan da açılır": "A single HTML file that opens without this page",
    "programım": "my-program",
  };
  // Bağlantıdaki ?lang, sonra kullanıcının seçimi, o da yoksa İngilizce. Sayfa çizilmeden uygulanır.
  let lang = new URL(location.href).searchParams.get('lang');
  try {
    if (lang === 'tr' || lang === 'en') localStorage.setItem(KEY, lang);
    else lang = localStorage.getItem(KEY);
  } catch {}
  lang = lang === 'tr' ? 'tr' : 'en';
  document.documentElement.lang = lang;

  const t = (tr, ...args) => {
    const found = lang === 'en' && Object.hasOwn(EN, tr) ? EN[tr] : tr;
    return typeof found === 'function' ? found(...args) : found.replace(/\{(\d)\}/g, (_, at) => args[at]);
  };
  globalThis.t = t;
  globalThis.metin = { lang, EN };

  if (lang === 'en') {
    const translate = (value) => {
      const text = value.trim();
      return Object.hasOwn(EN, text) ? value.replace(text, () => EN[text]) : value;
    };
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      const node = walker.currentNode;
      if (!node.parentElement.closest('script,style,pre,code,textarea,[contenteditable]')) node.data = translate(node.data);
    }
    for (const name of ['aria-label', 'title', 'placeholder']) {
      for (const element of document.querySelectorAll(`[${name}]`)) element.setAttribute(name, translate(element.getAttribute(name)));
    }
    document.title = translate(document.title);
    const description = document.querySelector('meta[name=description]');
    if (description) description.content = translate(description.content);
  }

  const theme = document.querySelector('#tema');
  if (!theme) return;
  const button = document.createElement('button');
  button.type = 'button';
  button.className = theme.classList.contains('plain') ? 'plain' : 'language-switch';
  button.textContent = lang === 'en' ? 'Türkçe' : 'English';
  button.lang = lang === 'en' ? 'tr' : 'en';
  button.onclick = () => {
    const url = new URL(location.href);
    url.searchParams.set('lang', button.lang);
    // Sayfa, kaybolmaması gereken işi bu olayda saklar.
    dispatchEvent(new Event('dil'));
    location.assign(url.href);
  };
  theme.before(button);
})();
