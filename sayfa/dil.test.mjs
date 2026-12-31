// Çevirisi unutulan yazıyı yakalar.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const root = new URL('.', import.meta.url);
const read = (name) => readFileSync(new URL(name, root), 'utf8');
const PAGE = '.';
const SOURCES = ['sayfa.js', 'kayitlar.js'];
/** İki dilde aynı kalanlar. */
const SAME = new Set(['GitHub', 'VS Code (.vsix)', 'Visual Studio (.zip)', 'input()', '(']);

function dictionary() {
  const none = () => null;
  const document = { documentElement: {}, body: {}, querySelector: none, querySelectorAll: () => [], createTreeWalker: () => ({ nextNode: () => false }), title: '' };
  const scope = {};
  new Function('document', 'location', 'localStorage', 'NodeFilter', 'globalThis', read(`${PAGE}/metin.js`))(document, { href: 'http://x/' }, {}, {}, scope);
  return scope.metin.EN;
}

const unquote = (literal) => literal.slice(1, -1).replace(/\\(.)/g, (_, next) => (next === 'n' ? '\n' : next));

test("koddaki her yazının İngilizcesi var", () => {
  const english = dictionary();
  const asked = SOURCES.flatMap((name) => [...read(name).matchAll(/(?<![\w.])t\(\s*('(?:[^'\\\n]|\\.)*'|"(?:[^"\\\n]|\\.)*")/g)].map(([, literal]) => unquote(literal)));
  assert.ok(asked.length > 0);
  assert.deepEqual(asked.filter((tr) => !Object.hasOwn(english, tr)), []);
});

test("sayfadaki her yazının İngilizcesi var", () => {
  const english = dictionary();
  const html = read(`${PAGE}/index.html`).replace(/<!--[^]*?-->|<(script|style|code|pre|textarea)\b[^]*?<\/\1>/g, '<x>');
  const shown = [
    ...[...html.matchAll(/>([^<>]+)</g)].map(([, text]) => text),
    ...[...html.matchAll(/\s(?:aria-label|title|placeholder)="([^"]*)"/g)].map(([, text]) => text),
  ].map((text) => text.trim()).filter((text) => /\p{L}/u.test(text));
  assert.deepEqual(shown.filter((text) => !SAME.has(text) && !Object.hasOwn(english, text)), []);
});
