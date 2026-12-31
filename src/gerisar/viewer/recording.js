/** Kayıt üzerinde sorular: o adımda ne vardı, bu değer ne zaman ve hangi satırda değişti? */

export const GONE = -1;
export const RESULT = '=';

/** `steps` içinde `step`ten büyük olmayan son öğenin sırası, yoksa -1. */
export function last(steps, step) {
  let low = 0;
  let high = steps.length;
  while (low < high) {
    const middle = (low + high) >> 1;
    if (steps[middle] <= step) low = middle + 1;
    else high = middle;
  }
  return low - 1;
}

function accumulate(steps) {
  let sum = 0;
  return steps.map((each) => (sum += each));
}

export class Recording {
  constructor(data) {
    Object.assign(this, { program: data.program, python: data.python, error: data.error, first: data.first, partial: data.partial });
    this.files = data.files;
    this.codes = data.codes.map(([name, file, line]) => ({ name, file, line }));
    this.calls = data.calls.map(([code, scope, module, thread]) => ({ code: this.codes[code], scope, module, thread, steps: [], entries: [] }));
    this.texts = data.texts;
    this.scopes = data.scopes.map((scope) => new Map(scope.map(([name, steps, values]) => [name, { steps: accumulate(steps), values }])));
    this.heap = data.heap.map(([type, kind, steps, changes]) => ({ type, kind, steps: accumulate(steps), changes }));
    this.output = data.output;
    this.call = data.step.call;
    this.line = data.step.line;
    this.kind = data.step.kind;
    this.length = this.line.length;
    this.threads = 1 + Math.max(0, ...this.calls.map(({ thread }) => thread));

    this.call.forEach((call, step) => this.calls[call].steps.push(step));
    this.depth = new Uint16Array(this.length);
    const now = new Uint16Array(this.calls.length);
    let next = 0;
    for (let step = 0; step < this.length; step++) {
      for (; next < data.entries.length && data.entries[next][0] <= step; next++) {
        const [at, call, parent] = data.entries[next];
        this.calls[call].entries.push([at, parent]);
        now[call] = parent < 0 ? 0 : now[parent] + 1;
      }
      this.depth[step] = now[this.call[step]];
    }
    this.contents = new Map();
  }

  // Yer

  file(step) {
    return this.calls[this.call[step]].code.file;
  }

  /** İçten dışa: çağrı ve o çağrının en son bulunduğu adım. */
  stack(step) {
    const found = [];
    let call = this.call[step];
    while (call >= 0 && found.length < 1000) {
      const { steps, entries } = this.calls[call];
      const at = last(steps, step);
      found.push({ call, step: at < 0 ? null : steps[at] });
      const entry = last(entries.map(([start]) => start), step);
      call = entry < 0 ? -1 : entries[entry][1];
    }
    return found;
  }

  /** Aynı iş parçacığındaki önceki adım. */
  before(step) {
    const { thread } = this.calls[this.call[step]];
    let at = step - 1;
    while (at >= 0 && this.calls[this.call[at]].thread !== thread) at--;
    return at;
  }

  /** `step`te görülen değişikliği yapan adım. */
  writer(step) {
    const before = this.before(step);
    if (before < 0 || this.kind[before] === 's' || this.kind[before] === 'h') return before;
    // Çağrı bitti, satırın kalanını çağıran çalıştırdı.
    const { steps } = this.calls[this.call[step]];
    let at = last(steps, step) - 1;
    while (at >= 0 && this.kind[steps[at]] !== 's') at--;
    return at < 0 ? before : steps[at];
  }

  /** Çağrılan işlevlere girmeden sonraki (`by` = 1) ya da önceki (-1) adım. */
  over(step, by) {
    const { thread } = this.calls[this.call[step]];
    for (let at = step + by; at >= 0 && at < this.length; at += by) {
      if (this.calls[this.call[at]].thread === thread && this.depth[at] <= this.depth[step]) return at;
    }
    return by > 0 ? this.length - 1 : 0;
  }

  /** Bu çağrıyı yapan adım. */
  caller(step) {
    const parent = this.stack(step)[1];
    return parent?.step ?? step;
  }

  /** Son istisnanın ilk ortaya çıktığı adım. */
  failure() {
    let at = this.kind.lastIndexOf('h');
    while (at > 0 && this.kind[at - 1] === 'h') at--;
    return at;
  }

  /** Bir dosyada hangi satır hangi adımlarda çalıştı. */
  hits(file) {
    this.hitsByFile ??= [];
    if (!this.hitsByFile[file]) {
      const lines = (this.hitsByFile[file] = new Map());
      for (let step = 0; step < this.length; step++) {
        if (this.kind[step] !== 's' || this.file(step) !== file) continue;
        const line = this.line[step];
        if (lines.has(line)) lines.get(line).push(step);
        else lines.set(line, [step]);
      }
    }
    return this.hitsByFile[file];
  }

  // Değer

  /** [ad, değer, değiştiği adım] */
  variables(scope, step) {
    const found = [];
    for (const [name, { steps, values }] of this.scopes[scope]) {
      const at = last(steps, step);
      if (at >= 0 && values[at] !== GONE && name !== RESULT) found.push([name, values[at], steps[at]]);
    }
    return found;
  }

  target(value) {
    const text = value >= 0 ? this.texts[value] : '';
    return text[0] === '@' ? Number(text.slice(1)) : null;
  }

  content(object, version) {
    const key = `${object}:${version}`;
    let content = this.contents.get(key);
    if (!content) {
      const { changes } = this.heap[object];
      let full = version;
      while (changes[full][0] >= 0) full--;
      content = changes[full].slice(2);
      for (const [start, removed, ...items] of changes.slice(full + 1, version + 1)) content.splice(start, removed, ...items);
      if (this.contents.size > 5000) this.contents.clear();
      this.contents.set(key, content);
    }
    return content;
  }

  /** Nesnenin o adımdaki öğeleri: [anahtar, değer]. Dizide anahtar sıra sayısı, ötekilerde metin sırası. */
  items(object, step) {
    const { kind, steps, changes } = this.heap[object];
    const version = last(steps, step);
    if (version < 0) return { items: [], omitted: 0 };
    const content = this.content(object, version);
    let full = version;
    while (changes[full][0] >= 0) full--;
    const omitted = changes[full][1];
    if (kind === 'k' || kind === 'n') {
      return { omitted, items: Array.from({ length: content.length / 2 }, (_, i) => [content[2 * i], content[2 * i + 1]]) };
    }
    const half = content.length / 2;
    return { omitted, items: content.map((value, i) => [omitted && i >= half ? i + omitted : i, value]) };
  }

  // Geçmiş: [{ step, value }]

  history(scope, name) {
    const found = this.scopes[scope].get(name);
    return found ? found.steps.map((step, i) => ({ step, value: found.values[i] })) : [];
  }

  /** Değer bir nesneyken içeriğinin değiştiği adımlar da eklenir. */
  mutations(events) {
    return this.spread(events, (object, version, value) => ({ step: this.heap[object].steps[version], value }));
  }

  /** `events` nesneleri gösterirken `key` öğesinin geçmişi. */
  child(events, key) {
    const found = [];
    for (const event of this.spread(events, (object, version) => ({ step: this.heap[object].steps[version], value: this.lookup(object, version, key) }))) {
      const value = event.own ? GONE : event.value;
      if (value !== (found.at(-1)?.value ?? GONE)) found.push({ step: event.step, value });
    }
    return found;
  }

  spread(events, make) {
    const found = [];
    events.forEach(({ step, value }, i) => {
      const object = this.target(value);
      if (object === null) {
        found.push({ step, value, own: true });
        return;
      }
      const { steps } = this.heap[object];
      const end = events[i + 1]?.step ?? Infinity;
      const start = Math.max(last(steps, step), 0);
      for (let version = start; version < steps.length && (steps[version] < end || version === start); version++) {
        const made = make(object, version, value);
        found.push({ ...made, step: Math.max(made.step, step) });
      }
    });
    return found;
  }

  lookup(object, version, key) {
    const { kind, steps } = this.heap[object];
    if (kind !== 'k' && kind !== 'n') return this.items(object, steps[version]).items.find(([at]) => at === key)?.[1] ?? GONE;
    const content = this.content(object, version);
    for (let i = 0; i < content.length; i += 2) if (content[i] === key) return content[i + 1];
    return GONE;
  }

  /** `at` adımında değerin içinde değişenler: [ad, yazım]. Çok şey değiştiyse değerin tamamı. */
  differences(value, name, at, seen = new Set(), depth = 0) {
    const object = this.target(value);
    if (object === null || depth > 3 || seen.has(object)) return [];
    seen.add(object);
    const { kind, steps } = this.heap[object];
    const version = last(steps, at);
    if (version < 0) return [];
    const { items } = this.items(object, at);
    const path = (key) => (kind === 'n' ? `${name}.${this.texts[key].slice(1)}` : `${name}[${kind === 'k' ? this.show(key, at, 30) : key}]`);
    if (steps[version] !== at || version === 0) return items.slice(0, 50).flatMap(([key, item]) => this.differences(item, path(key), at, seen, depth + 1)).slice(0, 4);
    const before = new Map(this.items(object, at - 1).items);
    const found = items.filter(([key, item]) => before.get(key) !== item).map(([key, item]) => [path(key), this.show(item, at, 40)]);
    const gone = [...before.keys()].filter((key) => !items.some(([each]) => each === key));
    if (kind === 's' || found.length > 3 || (gone.length && typeof items[0]?.[0] === 'number' && found.length)) return [[name, this.show(value, at, 48)]];
    return [...found, ...gone.slice(0, 3).map((key) => [path(key), 'silindi'])];
  }

  // Yazım

  number(value) {
    const text = value >= 0 ? this.texts[value] : '';
    return 'ifb'.includes(text[0] || '-') ? Number(text.slice(1).replace('inf', 'Infinity')) : NaN;
  }

  /** Değerin Python'daki yazımı, uzunsa kısaltılmış. */
  show(value, step, room = 72, depth = 0) {
    if (value === GONE) return 'silindi';
    const text = this.texts[value];
    const rest = text.slice(1);
    switch (text[0]) {
      case 'z': return 'None';
      case 'b': return rest === '1' ? 'True' : 'False';
      case 'x': return '••••';
      case 's': return quote(rest, room);
      case 'S': return quote(rest.slice(rest.indexOf(':') + 1), Math.min(room, 60));
      case '@': return this.showObject(Number(rest), step, room, depth);
      default: return rest.length > room ? `${rest.slice(0, room - 1)}…` : rest;
    }
  }

  showObject(object, step, room, depth) {
    const { type, kind } = this.heap[object];
    const { items, omitted } = this.items(object, step);
    const plain = { list: ['[', ']'], tuple: ['(', ')'], set: ['{', '}'], dict: ['{', '}'] }[type];
    const [open, close] = plain ?? [`${type}(`, ')'];
    if (depth > 3) return items.length ? `${open}…${close}` : `${open}${close}`;
    let text = open;
    for (const [i, [key, item]] of items.entries()) {
      const label = kind === 'k' ? `${this.show(key, step, 20, 3)}: ` : kind === 'n' ? `${this.texts[key].slice(1)}=` : '';
      const left = room - text.length - label.length;
      const part = `${i ? ', ' : ''}${label}${this.show(item, step, Math.max(14, i + 1 < items.length ? left * 0.7 : left - 2), depth + 1)}`;
      const end = i + 1 < items.length || omitted ? 8 : 1;
      if (i > 0 && text.length + part.length + end > room) return `${text}, … +${items.length + omitted - i}${close}`;
      text += part;
    }
    return type === 'tuple' && items.length === 1 ? `${text},)` : text + close;
  }
}

function quote(text, room) {
  const short = text.length > room ? `${text.slice(0, room - 1)}…` : text;
  const mark = short.includes("'") && !short.includes('"') ? '"' : "'";
  return mark + short.replaceAll('\\', '\\\\').replaceAll('\n', '\\n').replaceAll('\t', '\\t').replaceAll('\r', '\\r').replaceAll(mark, `\\${mark}`) + mark;
}

/** Geçmişi süzer: `< 5`, `== None`, `!= 'x'` ya da yazımında aranan bir parça. */
export function filter(recording, events, query) {
  const text = query.trim();
  const found = /^(==|!=|<=|>=|<|>|=)\s*(.+)$/.exec(text);
  if (!text || (!found && /^[=!<>]+$/.test(text))) return events;
  if (!found) return events.filter(({ step, value }) => recording.show(value, step, 400).toLocaleLowerCase('tr').includes(text.toLocaleLowerCase('tr')));
  const [, sign, wanted] = found;
  const number = Number(wanted);
  return events.filter(({ step, value }) => {
    if (value === GONE) return false;
    const own = recording.number(value);
    const same = Number.isNaN(number) || Number.isNaN(own) ? recording.show(value, step, 400).replaceAll('"', "'") === wanted.replaceAll('"', "'") : own === number;
    if (sign === '==' || sign === '=') return same;
    if (sign === '!=') return !same;
    if (Number.isNaN(own) || Number.isNaN(number)) return false;
    return { '<': own < number, '<=': own <= number, '>': own > number, '>=': own >= number }[sign];
  });
}

/** Kodun boyanacak parçaları, satır satır: [[tür, metin]]. */
export function highlight(source) {
  const token = /(#[^\n]*)|([rbfuRBFU]{0,2}(?:"""[^]*?(?:"""|$)|'''[^]*?(?:'''|$)|"(?:\\.|[^"\\\n])*"?|'(?:\\.|[^'\\\n])*'?))|\b(and|as|assert|async|await|break|class|continue|def|del|elif|else|except|finally|for|from|global|if|import|in|is|lambda|nonlocal|not|or|pass|raise|return|try|while|with|yield|None|True|False)\b/g;
  const lines = [[]];
  const push = (kind, text) => {
    text.split('\n').forEach((part, i) => {
      if (i) lines.push([]);
      if (part) lines.at(-1).push([kind, part]);
    });
  };
  let end = 0;
  for (const found of source.matchAll(token)) {
    push('', source.slice(end, found.index));
    push(found[1] ? 'aciklama' : found[2] ? 'metin' : 'sozcuk', found[0]);
    end = found.index + found[0].length;
  }
  push('', source.slice(end));
  return lines;
}
