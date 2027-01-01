import { inLanguage, pack, unpack } from './gecis.js';
import { keeper } from './kayitlar.js';

const find = (id) => document.getElementById(id);
const [form, code, input, status, example, write, run, share] =
  ['yazim', 'kod', 'girdi', 'durum', 'ornek', 'yaz', 'calistir', 'paylas'].map(find);
const DRAFT = 'gerisar-son';
/** Kodun kendi süre sınırı 10 saniye. Buna uymazsa işçi kapatılır. */
const PATIENCE = 20_000;

let frame = find('kayit');
let worker = null;
let timer = 0;
let running = false;
let recording = '';

function show(writing) {
  form.hidden = !writing;
  frame.hidden = writing;
  write.hidden = writing;
}

/** Çerçeve her kayıtta yenilenir, yoksa her kayıt geri tuşuna bir durak ekler. */
function open(page) {
  recording = page;
  const made = frame.cloneNode();
  made.srcdoc = page;
  made.addEventListener('load', sendTheme);
  frame.replaceWith(made);
  frame = made;
}

/** Kayıt kendi belgesinde çizilir, seçilen temayı ona ayrıca bildirmek gerekir. */
function sendTheme() {
  const { tema } = document.documentElement.dataset;
  if (tema) frame.contentWindow.postMessage({ tema }, '*');
}
addEventListener('tema', sendTheme);

function say(text, failed = false) {
  status.textContent = text;
  status.classList.toggle('hata', failed);
}

/** Seçim kutusu ekrandaki kodu gösterir. Örnek değilse adı en üstte yazar. */
let shown = example.value;

function title(name) {
  example.querySelector('option:disabled')?.remove();
  const own = new Option(name, '', true, true);
  own.disabled = true;
  example.add(own, 0);
  shown = '';
}

async function choose(chosen) {
  shown = example.value = chosen;
  const english = document.documentElement.lang === 'en';
  const [page, source] = await Promise.all([`${chosen}${english ? '.en' : ''}.html`, `ornekler/${english ? 'en/' : ''}${chosen}.py`].map(async (path) => (await fetch(path)).text()));
  if (chosen !== example.value) return;
  open(page);
  code.value = source;
  input.value = '';
  kept.forget();
}

function edit(program) {
  code.value = program.source;
  input.value = program.input;
  show(true);
  code.focus();
  code.setSelectionRange(0, 0);
  code.scrollTop = 0;
}

const written = () => ({ source: code.value, input: input.value });

const kept = keeper({
  key: 'gerisar',
  extension: '.py',
  accept: '.py,.kdv,.txt,text/plain',
  suggest: t('programım'),
  current: written,
  open: (program, name) => {
    stop();
    title(name);
    edit(program);
    say(t('Çalıştırınca kaydı açılır.'));
  },
  toFile: (program) => program.source,
  fromFile: (text) => ({ source: text, input: '' }),
});
find('indir').after(...kept.buttons);

example.addEventListener('change', () => {
  const wanted = example.value;
  example.value = shown;
  kept.leave(() => {
    stop();
    say('');
    forgetDraft();
    choose(wanted);
  });
});

write.addEventListener('click', () => edit(written()));

find('indir').addEventListener('click', () => {
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob([recording], { type: 'text/html' }));
  link.download = `${shown || t('kayit')}.html`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
});

function forgetDraft() {
  try {
    localStorage.removeItem(DRAFT);
  } catch {
    // Depolama kapalı.
  }
}

form.addEventListener('input', () => {
  if (shown) title(t('Senin yazdığın'));
  if (location.hash) history.replaceState(null, '', location.pathname);
  try {
    localStorage.setItem(DRAFT, JSON.stringify(written()));
  } catch {
    // Depolama kapalıysa taslak saklanmaz.
  }
});

async function squeeze(stream, bytes) {
  return new Uint8Array(await new Response(new Blob([bytes]).stream().pipeThrough(stream)).arrayBuffer());
}

async function toHash(program) {
  const bytes = await squeeze(new CompressionStream('deflate-raw'), new TextEncoder().encode(JSON.stringify(program)));
  return `#kod=${btoa(Array.from(bytes, (byte) => String.fromCharCode(byte)).join('')).replaceAll('+', '-').replaceAll('/', '_').replaceAll('=', '')}`;
}

async function fromHash(hash) {
  if (!hash.startsWith('#kod=')) return null;
  try {
    const packed = atob(hash.slice(5).replaceAll('-', '+').replaceAll('_', '/'));
    const bytes = await squeeze(new DecompressionStream('deflate-raw'), Uint8Array.from(packed, (char) => char.charCodeAt(0)));
    return checked(new TextDecoder().decode(bytes));
  } catch {
    return null;
  }
}

function checked(text) {
  const program = JSON.parse(text);
  return typeof program?.source === 'string' && typeof program.input === 'string' ? program : null;
}

function draft() {
  try {
    return checked(localStorage.getItem(DRAFT));
  } catch {
    return null;
  }
}

share.addEventListener('click', async () => {
  history.replaceState(null, '', await toHash(written()));
  let copied = true;
  try {
    await navigator.clipboard.writeText(location.href);
  } catch {
    copied = false;
  }
  share.textContent = copied ? t('Kopyalandı') : t('Adresi elle kopyala');
  setTimeout(() => (share.textContent = t('Bağlantıyı kopyala')), 2000);
});

addEventListener('dil', () => pack(sessionStorage, { shown, writing: !form.hidden, recording, ...written() }));
const carried = unpack(sessionStorage);
const shared = carried ? null : await fromHash(location.hash);
const last = carried ? null : draft();
await choose(carried?.shown || example.value);
if (carried && !carried.shown) {
  title(t('Senin yazdığın'));
  edit(carried);
  if (!carried.writing && carried.recording) {
    show(false);
    open(inLanguage(carried.recording, document.documentElement.lang));
  } else if (!carried.writing) {
    say(t('Çalıştırınca kaydı açılır.'));
  }
} else if (carried?.writing) {
  edit(written());
} else if (shared ?? last) {
  title(shared ? t('Paylaşılan program') : t('Son yazdığın'));
  edit(shared ?? last);
  say(t('Çalıştırınca kaydı açılır.'));
}

find('don').addEventListener('click', () => {
  stop();
  show(false);
});

function stop() {
  if (!running) return;
  worker.terminate();
  worker = null;
  finish();
}

function finish() {
  clearTimeout(timer);
  running = false;
  run.disabled = false;
}

function start() {
  const made = new Worker('isci.js', { type: 'module' });
  made.addEventListener('message', ({ data }) => {
    if (data.ready) {
      say(t('Çalışıyor.'));
      timer = setTimeout(() => {
        stop();
        say(t('Kod durmadı, çalışması kesildi.'), true);
      }, PATIENCE);
      return;
    }
    finish();
    say(data.error ?? '', Boolean(data.error));
    if (!data.page) return;
    show(false);
    open(data.page);
    frame.focus();
  });
  made.addEventListener('error', (event) => {
    event.preventDefault();
    stop();
    say(t('Python yüklenemedi. Bağlantını denetleyip yeniden çalıştır.'), true);
  });
  return made;
}

form.addEventListener('submit', (event) => {
  event.preventDefault();
  run.disabled = running = true;
  say(worker ? t('Çalışıyor.') : t('Python iniyor.'));
  worker ??= start();
  worker.postMessage({ ...written(), lang: document.documentElement.lang });
});

form.addEventListener('keydown', (event) => {
  if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) form.requestSubmit();
});
