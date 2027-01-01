// Dil değişince sayfa yeniden yüklenir; burada saklananlar geri konur.
const KEY = 'gerisar-gecis';

/** Örneğin kaydı yeni dilde yeniden açılır, kullanıcının kaydı taşınır. */
export function pack(storage, { shown, writing, recording, source, input }) {
  const kept = { shown, writing, recording: shown ? '' : recording, source, input };
  try {
    storage.setItem(KEY, JSON.stringify(kept));
  } catch {
    // Kayıt sığmazsa yalnız yazılan kalır.
    storage.setItem(KEY, JSON.stringify({ ...kept, recording: '' }));
  }
}

export function unpack(storage) {
  try {
    const kept = JSON.parse(storage.getItem(KEY));
    storage.removeItem(KEY);
    return kept;
  } catch {
    return null;
  }
}

export const inLanguage = (page, lang) => page.replace(/<html lang="\w+">/, `<html lang="${lang}">`);
