const find = (id) => document.getElementById(id);
const [form, code, status, example, write, run] = ['yazim', 'kod', 'durum', 'ornek', 'yaz', 'calistir'].map(find);
/** Kodun kendi süre sınırı 10 saniye. Buna uymazsa işçi kapatılır. */
const PATIENCE = 20_000;

let frame = find('kayit');
let worker = null;
let timer = 0;
let running = false;
let loaded = '';

function show(writing) {
  form.hidden = !writing;
  frame.hidden = writing;
  write.hidden = writing;
}

/** Çerçeve her kayıtta yenilenir, yoksa her kayıt geri tuşuna bir durak ekler. */
function open(page) {
  const made = frame.cloneNode();
  made.srcdoc = page;
  frame.replaceWith(made);
  frame = made;
}

function say(text, failed = false) {
  status.textContent = text;
  status.classList.toggle('hata', failed);
}

async function choose() {
  const chosen = example.value;
  const page = await (await fetch(`${chosen}.html`)).text();
  if (chosen === example.value) open(page);
}

example.addEventListener('change', async () => {
  await choose();
  if (!form.hidden) await load();
});
choose();

async function load() {
  loaded = example.value;
  code.value = await (await fetch(`ornekler/${loaded}.py`)).text();
}

write.addEventListener('click', async () => {
  if (loaded !== example.value) await load();
  show(true);
  code.focus();
  code.setSelectionRange(0, 0);
  code.scrollTop = 0;
});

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
      say('Çalışıyor.');
      timer = setTimeout(() => {
        stop();
        say('Kod durmadı, çalışması kesildi.', true);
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
    say('Python yüklenemedi. Bağlantını denetleyip yeniden çalıştır.', true);
  });
  return made;
}

form.addEventListener('submit', (event) => {
  event.preventDefault();
  run.disabled = running = true;
  say(worker ? 'Çalışıyor.' : 'Python iniyor.');
  worker ??= start();
  worker.postMessage(code.value);
});

code.addEventListener('keydown', (event) => {
  if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) form.requestSubmit();
});
