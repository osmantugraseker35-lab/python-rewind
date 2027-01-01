import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

import { keeper } from './kayitlar.js';

/** Kaydediciye yetecek kadar sayfa: düğmeler, dosya seçici, indirme bağlantısı. */
function page() {
  const made = [];
  const element = (tag) => {
    const heard = {};
    const one = {
      tag,
      children: [],
      append: (...children) => one.children.push(...children),
      addEventListener: (name, run) => (heard[name] = run),
      fire: (name, event = { preventDefault() {} }) => heard[name]?.(event),
      remove: () => {},
      click: () => one.fire('click'),
      select: () => {},
      showModal: () => {},
      close: () => {},
      setAttribute: () => {},
    };
    made.push(one);
    return one;
  };
  const listeners = {};
  globalThis.document = {
    documentElement: { lang: 'en' },
    body: element('body'),
    createElement: element,
    querySelector: () => null,
    addEventListener: (name, run) => (listeners[name] = run),
  };
  globalThis.localStorage = {};
  globalThis.t = (text) => text;
  return { made, listeners };
}

/** Dosyayı sürükleyip bırakır, sonra "Kaydet > Dosya olarak indir" ile inen adı döndürür. */
async function downloaded(...opened) {
  const { made, listeners } = page();
  let source = '';
  const kept = keeper({
    key: 'deneme',
    extension: '.py',
    accept: '.py',
    suggest: 'my-program',
    current: () => ({ source }),
    open: (program) => (source = program.source),
    toFile: (program) => program.source,
    fromFile: (text) => ({ source: text }),
  });
  kept.forget();
  for (const name of opened) {
    listeners.drop({ preventDefault() {}, dataTransfer: { files: [{ name, text: async () => source }] } });
    await new Promise((done) => setImmediate(done));
  }
  kept.buttons[0].click();
  made.findLast((item) => item.textContent === 'Download as a file' || item.textContent === 'Dosya olarak indir').click();
  return made.findLast((item) => item.tag === 'a').download;
}

test('açılan .kdv dosyası yine .kdv olarak iner', async () => {
  assert.equal(await downloaded('bölme programı.kdv'), 'my-program.kdv');
  assert.equal(await downloaded('BÖLME.KDV'), 'my-program.kdv');
});

test('öteki dosyalar eskisi gibi .py iner', async () => {
  assert.equal(await downloaded(), 'my-program.py');
  assert.equal(await downloaded('a.py'), 'my-program.py');
  assert.equal(await downloaded('notlar.txt'), 'my-program.py');
  assert.equal(await downloaded('a.kdv', 'b.py'), 'my-program.py');
});

test('dosya seçici .kdv gösterir', () => {
  const source = readFileSync(new URL('./sayfa.js', import.meta.url), 'utf8');
  assert.match(source, /accept: '\.py,\.kdv,/);
});
