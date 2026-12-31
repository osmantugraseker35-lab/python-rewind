// Sayfanın Python tarafını, yayımlanacak dosyalarla Node'da çalıştırır: node sayfa/dene.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { inflateSync } from 'node:zlib';
import { loadPyodide } from './node_modules/pyodide/pyodide.mjs';

const built = (name) => readFileSync(new URL(`../dist-sayfa/${name}`, import.meta.url));
const python = await loadPyodide({ stdout: () => {}, stderr: () => {} });
python.unpackArchive(new Uint8Array(built('gerisar.zip')), 'zip', { extractDir: '/kutu' });
python.runPython(built('calistir.py').toString());

function run(source, input = '') {
  const [page, error] = python.globals.get('calistir')(source, input).toJs();
  if (!page) return { failed: error };
  const [, packed] = page.match(/id="veri">([^<]+)</);
  return JSON.parse(inflateSync(Buffer.from(packed, 'base64')));
}

const sum = run('def f(n):\n    return n if n < 2 else f(n - 1) + f(n - 2)\nprint(f(9))\n');
assert.deepEqual([sum.error, sum.output.map(([, , text]) => text)], [null, ['34\n']]);
assert.equal(sum.calls.length, 110);

assert.match(run('x = 1\nif x\n    y = 2').failed, /line 2[^]*SyntaxError/);
assert.equal(run('# boş').error, null);
assert.equal(run('import sys\nsys.exit(3)').error, null);
assert.deepEqual(run('a = int(input())\nprint(a * 2)', '21\n').output.map(([, , text]) => text), ['42\n']);
assert.match(run('input()').error, /EOFError/);
assert.equal(run('n = 1 / 0').error, "ZeroDivisionError('division by zero')");

const endless = run('n = 0\nwhile True:\n    n += 1\n');
assert.equal(endless.error, '10 saniye sınırı');
assert.ok(endless.first > 0 && endless.step.line.length >= 50_000);
assert.equal(run('print(1)').error, null);
console.log('tamam');
process.exit(0);
