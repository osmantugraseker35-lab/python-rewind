import assert from 'node:assert/strict';
import test from 'node:test';

import { inLanguage, pack, unpack } from './gecis.js';

const storage = (room = Infinity) => {
  const map = new Map();
  return {
    getItem: (key) => map.get(key) ?? null,
    removeItem: (key) => map.delete(key),
    setItem(key, value) {
      if (value.length > room) throw new Error('dolu');
      map.set(key, value);
    },
  };
};
const state = { shown: '', writing: false, recording: '<html lang="en">kayıt</html>', source: 'print(1)', input: '' };

test('kullanıcının kaydı taşınır, bir kez okunur', () => {
  const kept = storage();
  pack(kept, state);
  assert.deepEqual(unpack(kept), state);
  assert.equal(unpack(kept), null);
});

test('örneğin kaydı taşınmaz, sığmayan kayıt bırakılır', () => {
  const kept = storage();
  pack(kept, { ...state, shown: 'kasa' });
  assert.equal(unpack(kept).recording, '');
  const small = storage(90);
  pack(small, { ...state, recording: 'x'.repeat(200) });
  assert.deepEqual(unpack(small), { ...state, recording: '' });
});

test('kayıt yeni dille açılır', () => {
  assert.equal(inLanguage(state.recording, 'tr'), '<html lang="tr">kayıt</html>');
});
