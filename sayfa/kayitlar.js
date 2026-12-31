/** Adıyla kaydetme, listeden ve dosyadan açma. Kayıtlar tarayıcıda durur. */

function button(text, run, className = '') {
  const element = document.createElement('button');
  element.type = 'button';
  element.textContent = text;
  element.className = className;
  element.addEventListener('click', run);
  return element;
}

function make(tag, ...children) {
  const element = document.createElement(tag);
  element.append(...children);
  return element;
}

const row = (...children) => {
  const element = make('div', ...children);
  element.className = 'kayit-dugmeleri';
  return element;
};

export function keeper({ key, extension, accept, suggest, current, open, toFile, fromFile }) {
  const english = document.documentElement.lang === 'en';
  const prefix = `${key}-kayit:`;
  let name = null;
  /** Açılan ya da kaydedilen son hâl. Ekrandaki bundan farklıysa kaydedilmemiştir. */
  let settled = null;
  const now = () => JSON.stringify(current());

  const list = () => {
    const found = [];
    try {
      for (const entry of Object.keys(localStorage).filter((item) => item.startsWith(prefix))) {
        const { time, value } = JSON.parse(localStorage.getItem(entry));
        found.push({ name: entry.slice(prefix.length), time, value });
      }
    } catch {
      // Depolama kapalıysa liste boş kalır, dosyalar yine açılır.
    }
    return found.sort((a, b) => b.time - a.time);
  };
  const put = (as) => {
    try {
      localStorage.setItem(prefix + as, JSON.stringify({ time: Date.now(), value: current() }));
    } catch {
      throw new Error((english ? 'Your browser could not save this item. You can download it as a file.' : 'Tarayıcı kaydedemedi. Dosya olarak indirebilirsin.'));
    }
    name = as;
    settled = now();
    saveButton.textContent = (english ? 'Saved' : 'Kaydedildi');
    setTimeout(() => (saveButton.textContent = (english ? 'Save' : 'Kaydet')), 1500);
  };
  const free = () => {
    const taken = new Set(list().map((item) => item.name));
    let result = suggest;
    for (let at = 2; taken.has(result); at++) result = `${suggest} ${at}`;
    return result;
  };

  const show = (title, ...children) => {
    document.querySelector('dialog.kayitlar')?.remove();
    const dialog = make('dialog', make('h2', title), ...children);
    dialog.className = 'kayitlar';
    dialog.addEventListener('close', () => dialog.remove());
    document.body.append(dialog);
    dialog.showModal();
    return () => dialog.close();
  };
  const download = () => {
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([toFile(current())], { type: 'text/plain' }));
    link.download = `${(name ?? suggest).replaceAll(/[\\/:*?"<>|]/g, '-')}${extension}`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  };

  const askName = (after) => {
    const input = make('input');
    input.value = name ?? free();
    input.required = true;
    input.maxLength = 80;
    const problem = make('p');
    problem.setAttribute('role', 'alert');
    const submit = button((english ? 'Save' : 'Kaydet'), () => {}, 'asil');
    submit.type = 'submit';
    const taken = new Set(list().map((item) => item.name));
    const look = () => {
      problem.textContent = taken.has(input.value.trim()) && input.value.trim() !== name ? (english ? 'Saving will overwrite the existing item with this name.' : 'Bu adda bir kayıt var, onun yerine geçer.') : '';
    };
    input.addEventListener('input', look);
    const form = make('form', make('label', (english ? 'Name ' : 'Adı '), input), problem, row(submit, button((english ? 'Cancel' : 'Vazgeç'), () => close()), button((english ? 'Download as a file' : 'Dosya olarak indir'), download)));
    form.addEventListener('submit', (event) => {
      event.preventDefault();
      if (!input.value.trim()) return;
      try {
        put(input.value.trim());
        close();
        after?.();
      } catch (error) {
        problem.textContent = (error).message;
      }
    });
    const close = show((english ? 'Save' : 'Kaydet'), form, make('p', (english ? 'Saved in this browser only. Nothing is uploaded.' : 'Bu tarayıcıda saklanır, hiçbir yere gönderilmez.')));
    input.select();
  };
  const save = (after) => {
    if (name === null) return askName(after);
    try {
      put(name);
      after?.();
    } catch {
      askName(after);
    }
  };

  const leave = (next) => {
    if (now() === settled) return next();
    const close = show(
      (english ? 'Save changes?' : 'Yazdığını kaydedelim mi?'),
      make('p', (english ? 'Unsaved changes will be lost.' : 'Kaydetmezsen geri gelmez.')),
      row(
        button((english ? 'Save' : 'Kaydet'), () => (close(), save(next)), 'asil'),
        button((english ? 'Discard changes' : 'Kaydetme'), () => (close(), next())),
        button((english ? 'Cancel' : 'Vazgeç'), () => close()),
      ),
    );
  };
  const settle = (as) => {
    name = as;
    settled = now();
  };

  const picker = make('input');
  picker.type = 'file';
  picker.accept = accept;
  picker.hidden = true;
  const openFile = async (file) => {
    if (!file) return;
    const text = await file.text();
    leave(() => {
      open(fromFile(text), file.name);
      settle(null);
    });
  };
  picker.addEventListener('change', () => {
    void openFile(picker.files?.[0]);
    picker.value = '';
  });
  document.body.append(picker);
  document.addEventListener('dragover', (event) => event.dataTransfer?.types.includes('Files') && event.preventDefault());
  document.addEventListener('drop', (event) => {
    if (!event.dataTransfer?.files.length) return;
    event.preventDefault();
    void openFile(event.dataTransfer.files[0]);
  });

  const askOpen = () => {
    const items = list();
    const lines = items.map((item) => {
      const when = new Date(item.time).toLocaleString(english ? 'en' : 'tr', { dateStyle: 'medium', timeStyle: 'short', ...(english ? {} : { timeZone: 'Europe/Istanbul' }) });
      const remove = button((english ? 'Delete' : 'Sil'), () => {
        if (remove.textContent === (english ? 'Delete' : 'Sil')) {
          remove.textContent = (english ? 'Confirm deletion' : 'Silinsin mi?');
          return;
        }
        localStorage.removeItem(prefix + item.name);
        if (item.name === name) name = null;
        close();
        askOpen();
      });
      const choose = button((english ? 'Open' : 'Aç'), () => {
        close();
        leave(() => {
          open(item.value, item.name);
          settle(item.name);
        });
      }, 'asil');
      return make('li', make('span', make('b', item.name), make('small', when)), row(choose, remove));
    });
    const close = show(
      (english ? 'Open' : 'Aç'),
      lines.length > 0 ? make('ul', ...lines) : make('p', (english ? 'No saved items yet. Select Save to keep your work here.' : 'Daha kaydettiğin bir şey yok. “Kaydet” ile sakladıkların burada durur.')),
      row(
        button((english ? 'Open a local file' : 'Bilgisayardan dosya aç'), () => (close(), picker.click())),
        button((english ? 'Close' : 'Kapat'), () => close()),
      ),
    );
  };

  const saveButton = button((english ? 'Save' : 'Kaydet'), () => save());
  saveButton.title = 'Ctrl+S';
  document.addEventListener('keydown', (event) => {
    if (!(event.ctrlKey || event.metaKey) || event.altKey || event.key.toLowerCase() !== 's') return;
    event.preventDefault();
    if (!document.querySelector('dialog[open]')) save();
  });
  return { buttons: [saveButton, button((english ? 'Open' : 'Aç'), askOpen)], leave, forget: () => settle(null) };
}
