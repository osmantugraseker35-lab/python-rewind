import { GONE, RESULT, Recording, filter, highlight, last } from './recording.js';

const find = (id) => document.getElementById(id);
// Kayıt iki dillidir, dili belgenin `lang` değeri seçer.
const english = document.documentElement.lang === 'en';
const say = (tr, en) => (english ? en : tr);
const count = (number) => number.toLocaleString(say('tr', 'en'));
/** "3. satır" ya da "line 3". */
const lineName = (line) => say(`${line}. satır`, `line ${line}`);
/** Kaydın içinde yazılı gelen Türkçe birimler. */
const worded = (text) => (english ? text.replace(/(-?)(\d+) bitlik sayı/g, '$1$2-bit number').replace(/\((\d+) bayt\)/g, '($1 bytes)') : text);

function make(tag, className = '', ...children) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  element.append(...children);
  return element;
}

function button(className, text, action) {
  const element = make('button', className, text);
  element.type = 'button';
  element.addEventListener('click', action);
  return element;
}

const packed = Uint8Array.from(atob(find('veri').textContent), (letter) => letter.charCodeAt(0));
const recording = new Recording(await new Response(new Blob([packed]).stream().pipeThrough(new DecompressionStream('deflate'))).json());

let step = 0;
/** İzlenen ad ya da satır. */
let subject = null;
let query = '';
let view = [0, Math.max(recording.length, 2)];
const opened = new Set();

// Gezinme

function go(to) {
  step = Math.max(0, Math.min(recording.length - 1, to));
  const width = view[1] - view[0];
  if (step < view[0] || step >= view[1]) view = clamp(step - width / 2, width);
  render();
}

function clamp(start, width) {
  const from = Math.max(0, Math.min(start, recording.length - width));
  return [from, from + width];
}

function zoom(by, around = step) {
  const width = Math.max(20, Math.min(Math.max(recording.length, 2), (view[1] - view[0]) * by));
  view = clamp(around - ((around - view[0]) / (view[1] - view[0])) * width, width);
  drawStrip();
}

/** İzlenen adın ya da satırın önceki veya sonraki anı. */
function jump(by) {
  if (!subject) return;
  const { steps } = subject;
  const at = last(steps, step);
  const to = by < 0 ? (steps[at] === step ? at - 1 : at) : at + 1;
  if (to >= 0 && to < steps.length) go(steps[to]);
}

const ACTIONS = {
  basa: () => go(0), sona: () => go(recording.length - 1), geri: () => go(step - 1), ileri: () => go(step + 1),
  'geri-ustunden': () => go(recording.over(step, -1)), 'ileri-ustunden': () => go(recording.over(step, 1)),
};
for (const [id, action] of Object.entries(ACTIONS)) find(id).addEventListener('click', action);

addEventListener('keydown', (event) => {
  if (event.target.closest('input') || event.ctrlKey || event.metaKey || event.altKey) return;
  const action = {
    ArrowLeft: event.shiftKey ? ACTIONS['geri-ustunden'] : ACTIONS.geri, ArrowRight: event.shiftKey ? ACTIONS['ileri-ustunden'] : ACTIONS.ileri,
    Home: ACTIONS.basa, End: ACTIONS.sona, ',': () => jump(-1), '.': () => jump(1), '+': () => zoom(0.5), '-': () => zoom(2),
    ArrowUp: event.target === strip ? () => go(recording.caller(step)) : null,
  }[event.key];
  if (!action) return;
  event.preventDefault();
  action();
});

// İzleme

function follow(kind, details) {
  query = '';
  subject = { kind, ...details };
  refresh();
  render();
}

function followName(scope, name, path, label) {
  let events = recording.history(scope, name);
  for (const key of path) events = recording.child(events, key);
  follow('ad', { id: [scope, name, ...path].join('/'), label, events: recording.mutations(events), all: null });
}

function followLine(file, line) {
  follow('satır', { id: `${file}:${line}`, label: lineName(line), events: (recording.hits(file).get(line) ?? []).map((at) => ({ step: at, value: GONE })) });
}

function refresh() {
  subject.shown = subject.kind === 'ad' ? filter(recording, subject.events, query) : subject.events;
  subject.steps = subject.shown.map((event) => event.step);
}

// Kod

const code = find('kod');
let shownFile = -1;

function showFile(file) {
  shownFile = file;
  const { name, source } = recording.files[file];
  find('dosya').textContent = name;
  find('dosya').classList.toggle('gizli', recording.files.length === 1);
  const hits = recording.hits(file);
  code.replaceChildren(...highlight(source).map((parts, i) => {
    const line = i + 1;
    const times = hits.get(line)?.length ?? 0;
    const number = times ? button('no', String(line), () => followLine(file, line)) : make('span', 'no', String(line));
    if (times) number.title = say(`${count(times)} kez çalıştı`, `ran ${count(times)} ${times === 1 ? 'time' : 'times'}`);
    return make('div', times ? 'satir' : 'satir calismadi', number, make('code', '', ...parts.map(([kind, text]) => (kind ? make('span', kind, text) : text))), make('span', 'notlar'));
  }));
}

function renderCode() {
  const file = recording.file(step);
  if (file !== shownFile) showFile(file);
  for (const line of code.querySelectorAll('.siradaki, .biten')) {
    line.classList.remove('siradaki', 'biten', 'hatali');
    line.lastChild.replaceChildren();
  }
  const now = code.children[recording.line[step] - 1];
  const kind = recording.kind[step];
  const before = recording.writer(step);
  const changed = changes(step);
  if (before >= 0 && recording.file(before) === file && changed.length) {
    const done = code.children[recording.line[before] - 1];
    done?.classList.add('biten');
    done?.lastChild.append(...changed.slice(0, 4).map(([name, text]) => make('span', '', `${name} = ${worded(text)}`)));
  }
  if (!now) return;
  now.classList.add('siradaki');
  now.classList.toggle('hatali', kind === 'h');
  const result = kind === 's' ? null : resultAt(step);
  if (result !== null) now.lastChild.append(make('span', 'sonuc', `${say({ d: 'döndü', v: 'verdi', h: 'hata' }, { d: 'returned', v: 'yielded', h: 'raised' })[kind]}: ${worded(recording.show(result, step, 90))}`));
  const box = code.getBoundingClientRect();
  const place = now.getBoundingClientRect();
  if (place.top < box.top + 40 || place.bottom > box.bottom - 60) code.scrollTop += place.top - box.top - box.height / 3;
}

function resultAt(at) {
  const { scope } = recording.calls[recording.call[at]];
  const event = recording.scopes[scope].get(RESULT);
  const found = event ? last(event.steps, at) : -1;
  return found >= 0 && event.steps[found] === at ? event.values[found] : null;
}

/** Bu adımda yeni görülen değişiklikler: [ad, yazım]. */
function changes(at) {
  const { scope, module } = recording.calls[recording.call[at]];
  const found = [];
  // Aynı nesneye iki addan bakılıyorsa değişikliği bir kez yazılır.
  const seen = new Set();
  for (const each of new Set([scope, module])) {
    for (const [name, value, since] of recording.variables(each, at)) {
      if (recording.texts[value][0] === 'd') continue;
      if (since === at) found.push([name, recording.show(value, at, 48)]);
      else found.push(...recording.differences(value, name, at, seen));
    }
  }
  return found;
}

// Değerler

function renderValues() {
  const stack = recording.stack(step);
  const shown = stack.length > 9 ? [...stack.slice(0, 6), null, ...stack.slice(-2)] : stack;
  find('degerler').replaceChildren(...shown.map((frame, i) => {
    if (!frame) return make('p', 'atlanan', say(`… ${count(stack.length - 8)} çağrı daha`, `… ${count(stack.length - 8)} more calls`));
    const { code: called, scope, module } = recording.calls[frame.call];
    const at = frame.step ?? step;
    const name = called.name === '<module>' ? recording.files[called.file].name : called.name;
    const title = i === 0 ? make('span', '', name) : button('cagri', name, () => go(at));
    const rows = recording.variables(scope, step).filter(([, value]) => recording.texts[value][0] !== 'd').map(([each, value]) => row(scope, each, [], value, each));
    if (i === 0) {
      const result = resultAt(step);
      if (result !== null) rows.push(make('div', 'deger donen', make('span', 'ad', say({ d: 'dönen değer', v: 'verilen değer', h: 'istisna' }, { d: 'return value', v: 'yielded value', h: 'exception' })[recording.kind[step]]), make('span', 'yazi', worded(recording.show(result, step, 200)))));
      if (scope !== module) {
        const globals = recording.variables(module, step).filter(([, , since]) => since === step);
        rows.push(...globals.filter(([, value]) => recording.texts[value][0] !== 'd').map(([each, value]) => row(module, each, [], value, each)));
      }
    }
    const heading = make('h2', '', title, make('span', 'yer', lineName(recording.line[at])));
    return make('div', i === 0 ? 'cerceve ustteki' : 'cerceve', heading, ...(rows.length ? rows : [make('p', 'bos', say('Değişken yok.', 'No variables.'))]));
  }));
}

function row(scope, name, path, value, label, full = label) {
  const id = [scope, name, ...path].join('/');
  const object = recording.target(value);
  const line = make('div', 'deger');
  const { items, omitted } = object === null ? { items: [], omitted: 0 } : recording.items(object, step);
  if (items.length) {
    const toggle = button('ac', opened.has(id) ? '▾' : '▸', () => {
      if (!opened.delete(id)) opened.add(id);
      renderValues();
    });
    toggle.setAttribute('aria-label', say(`${full} içeriği`, `Contents of ${full}`));
    toggle.setAttribute('aria-expanded', String(opened.has(id)));
    line.append(toggle);
  }
  const title = button('ad', label, () => followName(scope, name, path, full));
  title.setAttribute('aria-pressed', String(subject?.id === id));
  const text = worded(recording.show(value, step));
  const wide = items.length > 0 && opened.has(id);
  line.append(title, make('span', wide ? 'yazi yer' : 'yazi', wide ? `${recording.heap[object].type}, ${count(items.length + omitted)} ${say('öğe', 'items')}` : text));
  const old = step > 0 ? previous(scope, name, path) : null;
  if (old !== null && worded(old) !== text && !wide) {
    line.classList.add('degisti');
    if (object === null || old.length < 40) line.append(make('span', 'eski', say(`${old} idi`, `was ${worded(old)}`)));
  }
  if (!wide) return line;
  const { kind } = recording.heap[object];
  const inner = items.slice(0, 100).map(([key, item]) => {
    const short = kind === 'k' ? recording.show(key, step, 30) : kind === 'n' ? recording.texts[key].slice(1) : String(key);
    return row(scope, name, [...path, key], item, short, kind === 'n' ? `${full}.${short}` : `${full}[${short}]`);
  });
  if (items.length + omitted > inner.length) inner.push(make('p', 'atlanan', say(`… ${count(items.length + omitted - inner.length)} öğe daha`, `… ${count(items.length + omitted - inner.length)} more items`)));
  return make('div', 'acik', line, make('div', 'icerik', ...inner));
}

/** Bir adım önceki yazımı, yoksa `null`. */
function previous(scope, name, path) {
  const { steps, values } = recording.scopes[scope].get(name);
  const at = last(steps, step - 1);
  if (at < 0) return null;
  let value = values[at];
  for (const key of path) {
    const object = recording.target(value);
    if (object === null || last(recording.heap[object].steps, step - 1) < 0) return null;
    value = recording.items(object, step - 1).items.find(([each]) => each === key)?.[1] ?? GONE;
  }
  if (value === GONE) return null;
  const object = recording.target(value);
  return object !== null && last(recording.heap[object].steps, step - 1) < 0 ? null : recording.show(value, step - 1);
}

// Geçmiş

const trail = find('iz');
const search = make('input');
Object.assign(search, { type: 'search', placeholder: say('< 0, == None ya da metin', '< 0, == None or text') });
search.setAttribute('aria-label', say('Geçmişi süz', 'Filter history'));
search.addEventListener('input', () => {
  query = search.value;
  refresh();
  renderTrail();
  drawStrip();
});

function renderTrail() {
  if (!subject) {
    trail.replaceChildren(make('h2', '', say('Geçmiş', 'History')), make('p', '', say('Bir değişkene tıkla, bütün değerleri ve onları yazan satırlar burada sıralansın. Satır numarasına tıklarsan o satırın her çalışması gelir.', 'Click a variable to list all its values and the lines that wrote them. Click a line number to list every time that line ran.')));
    return;
  }
  const { shown, steps, label, kind, events } = subject;
  const at = last(steps, step);
  const from = Math.max(0, Math.min(at - 20, shown.length - 60));
  const total = kind === 'ad' ? say(`${count(events.length)} değer`, `${count(events.length)} values`) : say(`${count(events.length)} kez çalıştı`, `ran ${count(events.length)} times`);
  const rows = shown.slice(from, from + 60).map((event, i) => {
    const line = recording.writer(event.step);
    const text = kind === 'ad' ? worded(recording.show(event.value, event.step, 60)) : recording.calls[recording.call[event.step]].code.name;
    const place = kind === 'ad' && line >= 0 ? lineName(recording.line[line]) : say(`adım ${count(event.step + 1)}`, `step ${count(event.step + 1)}`);
    const entry = button('an', '', () => go(event.step));
    entry.append(make('span', 'yer', place), make('span', 'yazi', text));
    if (from + i === at) entry.setAttribute('aria-current', 'true');
    return make('li', '', entry);
  });
  const list = make('ol', '', ...rows);
  if (from > 0) list.prepend(make('li', 'atlanan', say(`… önce ${count(from)} tane daha`, `… ${count(from)} more before`)));
  if (shown.length > from + 60) list.append(make('li', 'atlanan', say(`… sonra ${count(shown.length - from - 60)} tane daha`, `… ${count(shown.length - from - 60)} more after`)));
  const back = button('', say('Önceki', 'Previous'), () => jump(-1));
  const forward = button('', say('Sonraki', 'Next'), () => jump(1));
  back.title = say('Virgül', 'Comma');
  forward.title = say('Nokta', 'Period');
  back.disabled = !(at > 0 || (at === 0 && steps[0] !== step));
  forward.disabled = at + 1 >= steps.length;
  const head = make('h2', '', make('span', '', label), make('span', 'yer', query ? `${count(shown.length)} / ${total}` : total));
  const focused = document.activeElement === search;
  const controls = make('div', 'gezin', back, forward, ...(kind === 'ad' ? [search] : []));
  trail.replaceChildren(make('div', 'ust', head, controls), shown.length ? list : make('p', '', say('Uyan değer yok.', 'No matching values.')));
  if (search.value !== query) search.value = query;
  if (focused) search.focus();
  const current = list.querySelector('[aria-current]');
  if (current && trail.scrollHeight > trail.clientHeight) trail.scrollTop = current.offsetTop - trail.offsetTop - trail.clientHeight / 3;
}

// Çıktı

const output = find('cikti');
if (recording.output.length) {
  find('cikti-bolumu').hidden = false;
  output.append(...recording.output.map(([at, stream, text]) => {
    const part = make('span', stream === 'e' ? 'hata' : '', text);
    part.addEventListener('click', () => go(at));
    return part;
  }));
}

function renderOutput() {
  recording.output.forEach(([at], i) => output.children[i].classList.toggle('henuz', at >= step && step < recording.length - 1));
  const next = output.querySelector('.henuz');
  output.scrollTop = next ? next.offsetTop - output.offsetTop - output.clientHeight + 24 : output.scrollHeight;
}

// Şerit

const strip = find('serit');
const LANE = 88;
const PLOT = 52;

function drawStrip() {
  const lanes = Math.min(recording.threads, 4);
  const plot = subject?.kind === 'ad' ? numbers(subject.shown) : null;
  const height = lanes * LANE + (subject ? (plot ? PLOT : 14) : 0);
  const width = strip.clientWidth;
  const ratio = devicePixelRatio || 1;
  strip.style.height = `${height}px`;
  strip.width = width * ratio;
  strip.height = height * ratio;
  const pen = strip.getContext('2d');
  pen.scale(ratio, ratio);
  const style = getComputedStyle(strip);
  // light-dark() değişkende çözülmeden durur, ancak bir özelliğe yazılınca renge dönüşür.
  const color = (name) => {
    strip.style.color = `var(${name})`;
    return style.color;
  };
  const x = (at) => ((at - view[0]) / (view[1] - view[0])) * width;

  for (const [gap, name] of [[8, '--ince'], [40, '--kalin']]) {
    pen.beginPath();
    for (let at = 0.5; at < width; at += gap) pen.rect(at, 0, 0.5, height);
    for (let at = 0.5; at < height; at += gap) pen.rect(0, at, width, 0.5);
    pen.fillStyle = color(name);
    pen.fill();
  }

  const deepest = recording.depth.reduce((most, each) => Math.max(most, each), 0);
  const y = (depth, lane) => (lane + 1) * LANE - 14 - (depth / Math.max(deepest, 3)) * (LANE - 34);
  const from = Math.floor(view[0]);
  const to = Math.min(Math.ceil(view[1]), recording.length);
  const thread = (at) => Math.min(recording.calls[recording.call[at]].thread, lanes - 1);

  pen.lineWidth = 1.6;
  pen.lineJoin = 'round';
  pen.strokeStyle = color('--murekkep');
  for (let lane = 0; lane < lanes; lane++) {
    if ((to - from) / width > 3) {
      drawEnvelope(pen, lane, { from, to, x, y, width, thread });
      continue;
    }
    pen.beginPath();
    let depth = null;
    let end = from;
    for (let at = from; at < to; at++) {
      if (lanes > 1 && thread(at) !== lane) continue;
      const now = recording.depth[at];
      if (depth === null) pen.moveTo(x(at), y(now, lane));
      else if (now !== depth) {
        pen.lineTo(x(at), y(depth, lane));
        pen.lineTo(x(at), y(now, lane));
      }
      depth = now;
      end = at + 1;
    }
    if (depth !== null) pen.lineTo(x(end), y(depth, lane));
    pen.stroke();
  }

  pen.font = `12px ${style.fontFamily}`;
  pen.fillStyle = color('--murekkep');
  // Yazının altında kareli kâğıt boş kalır. Ad, çizginin altına yazılır, orada başka iz yoktur.
  pen.strokeStyle = color('--kagit');
  pen.lineWidth = 4;
  const written = [];
  for (const { code: called, steps, thread: own, entries } of recording.calls) {
    if (!steps.length || entries.length > 1) continue;
    const start = Math.max(x(steps[0]), 0);
    const end = Math.min(x(steps.at(-1) + 1), width);
    const name = called.name === '<module>' ? '' : called.name.split('.').at(-1);
    if (!name || end - start < 30) continue;
    const size = pen.measureText(name).width;
    const place = { left: start + 4, right: start + 12 + size, line: y(recording.depth[steps[0]], Math.min(own, lanes - 1)) + 13 };
    if (size > end - start - 8) continue;
    if (written.some((each) => place.left < each.right && each.left < place.right && Math.abs(each.line - place.line) < 13)) continue;
    pen.strokeText(name, place.left, place.line);
    pen.fillText(name, place.left, place.line);
    written.push(place);
  }

  pen.strokeStyle = color('--alarm');
  pen.lineWidth = 2;
  pen.beginPath();
  for (let at = from, seen = -9; at < to; at++) {
    if (recording.kind[at] !== 'h' || x(at) - seen < 6) continue;
    seen = x(at);
    const middle = y(recording.depth[at], thread(at));
    pen.moveTo(seen - 4, middle - 4);
    pen.lineTo(seen + 4, middle + 4);
    pen.moveTo(seen + 4, middle - 4);
    pen.lineTo(seen - 4, middle + 4);
  }
  pen.stroke();

  if (subject) {
    const top = lanes * LANE;
    pen.fillStyle = pen.strokeStyle = color('--kalem');
    if (plot) {
      const [low, high] = plot;
      const place = (value) => top + PLOT - 8 - ((value - low) / (high - low || 1)) * (PLOT - 16);
      pen.lineWidth = 1.6;
      pen.beginPath();
      let level = null;
      for (const event of subject.shown) {
        const value = recording.number(event.value);
        if (Number.isNaN(value)) continue;
        if (level === null) pen.moveTo(x(event.step), place(value));
        else pen.lineTo(x(event.step), place(level));
        pen.lineTo(x(event.step), place(value));
        level = value;
      }
      pen.lineTo(x(recording.length), place(level));
      pen.stroke();
      pen.strokeStyle = color('--kagit');
      pen.lineWidth = 4;
      for (const [value, line] of high === low ? [[high, 12]] : [[high, 12], [low, PLOT - 3]]) {
        pen.strokeText(short(value), 4, top + line);
        pen.fillText(short(value), 4, top + line);
      }
    } else {
      let seen = -9;
      for (const at of subject.steps) {
        if (x(at) - seen < 1 || x(at) < 0 || x(at) > width) continue;
        seen = x(at);
        pen.fillRect(seen - 1, top, 2, 10);
      }
    }
  }

  const now = x(step);
  pen.fillStyle = color('--murekkep');
  pen.fillRect(now - 1, 0, 2, height);
  pen.beginPath();
  pen.moveTo(now - 6, 0);
  pen.lineTo(now + 6, 0);
  pen.lineTo(now, 9);
  pen.fill();

  strip.setAttribute('aria-valuemin', '1');
  strip.setAttribute('aria-valuemax', String(recording.length));
  strip.setAttribute('aria-valuenow', String(step + 1));
  strip.setAttribute('aria-valuetext', `${say('Adım', 'Step')} ${step + 1}, ${recording.calls[recording.call[step]].code.name}, ${lineName(recording.line[step])}`);
}

/** Bir pikselde çok adım varken en sığ ve en derin çağrının arası taranır, üst kenarı çizilir. */
function drawEnvelope(pen, lane, { from, to, x, y, width, thread }) {
  const low = new Float32Array(Math.ceil(width) + 1).fill(Infinity);
  const high = new Float32Array(low.length).fill(-1);
  for (let at = from; at < to; at++) {
    if (thread(at) !== lane) continue;
    const pixel = Math.max(0, Math.floor(x(at)));
    low[pixel] = Math.min(low[pixel], recording.depth[at]);
    high[pixel] = Math.max(high[pixel], recording.depth[at]);
  }
  pen.fillStyle = pen.strokeStyle;
  pen.globalAlpha = 0.22;
  low.forEach((depth, pixel) => high[pixel] > depth && pen.fillRect(pixel, y(high[pixel], lane), 1, y(depth, lane) - y(high[pixel], lane)));
  pen.globalAlpha = 1;
  pen.beginPath();
  let level = null;
  high.forEach((depth, pixel) => {
    if (depth < 0) return;
    if (level === null) pen.moveTo(pixel, y(depth, lane));
    else pen.lineTo(pixel, y(level, lane));
    pen.lineTo(pixel, y(depth, lane));
    level = depth;
  });
  pen.stroke();
}

function numbers(events) {
  let [low, high, seen] = [Infinity, -Infinity, 0];
  for (const { value } of events) {
    if (value === GONE) continue;
    const number = recording.number(value);
    if (!Number.isFinite(number)) return null;
    low = Math.min(low, number);
    high = Math.max(high, number);
    seen++;
  }
  return seen > 1 ? [low, high] : null;
}

function short(number) {
  return number.toLocaleString(say('tr', 'en'), { maximumSignificantDigits: 6 });
}

const under = (event) => {
  const box = strip.getBoundingClientRect();
  return view[0] + ((event.clientX - box.left) / box.width) * (view[1] - view[0]);
};
strip.addEventListener('pointerdown', (event) => {
  strip.setPointerCapture(event.pointerId);
  go(Math.floor(under(event)));
});
strip.addEventListener('pointermove', (event) => {
  if (event.buttons) go(Math.floor(under(event)));
});
strip.addEventListener('wheel', (event) => {
  event.preventDefault();
  zoom(event.deltaY > 0 ? 1.25 : 0.8, under(event));
}, { passive: false });
strip.addEventListener('dblclick', () => zoom(Infinity));
new ResizeObserver(drawStrip).observe(strip);
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', drawStrip);
// Kayıt bir sayfanın içinde açıldığında seçilen temayı o sayfa bildirir.
addEventListener('message', ({ source, data }) => {
  if (source !== window.parent || typeof data?.tema !== 'string') return;
  document.documentElement.dataset.tema = data.tema;
  drawStrip();
});

let waiting = false;
function render() {
  if (waiting) return;
  waiting = true;
  requestAnimationFrame(() => {
    waiting = false;
    find('adim').textContent = `${count(step + 1)} / ${count(recording.length)}`;
    find('basa').disabled = find('geri').disabled = find('geri-ustunden').disabled = step === 0;
    find('sona').disabled = find('ileri').disabled = find('ileri-ustunden').disabled = step === recording.length - 1;
    renderCode();
    renderValues();
    renderTrail();
    renderOutput();
    drawStrip();
  });
}

// Şablondaki yazılar Türkçe.
if (english) {
  document.title = `${recording.program}: Python Rewind recording`;
  const words = { basa: 'Start', 'geri-ustunden': 'Back over', geri: 'Back', ileri: 'Forward', 'ileri-ustunden': 'Forward over', sona: 'End' };
  for (const [id, word] of Object.entries(words)) find(id).textContent = word;
  document.querySelector('nav').setAttribute('aria-label', 'Steps');
  strip.setAttribute('aria-label', 'Timeline');
  find('degerler').setAttribute('aria-label', 'Values');
  trail.setAttribute('aria-label', 'History');
  find('cikti-bolumu').querySelector('h2').textContent = 'Output';
}
find('program').textContent = recording.program;
const notes = [recording.error ? say(`${recording.error} ile bitti.`, `Ended with ${recording.error}.`) : say('Hatasız bitti.', 'Finished without errors.')];
if (recording.first) notes.push(say(`Yalnızca son ${count(recording.length)} adım tutuldu, önceki ${count(recording.first)} adım atıldı.`, `Only the last ${count(recording.length)} steps were kept; ${count(recording.first)} earlier steps were dropped.`));
if (recording.partial) notes.push(say(`${count(recording.partial)} adımda bütün nesnelere bakılamadı.`, `Not every object could be inspected in ${count(recording.partial)} steps.`));
find('sonuc').textContent = notes.join(' ');
find('sonuc').classList.toggle('hata', Boolean(recording.error));
go(recording.error && recording.failure() >= 0 ? recording.failure() : recording.length - 1);
