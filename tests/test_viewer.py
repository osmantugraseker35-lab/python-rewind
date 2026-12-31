"""İzleyicinin veri katmanı, Python'daki okuyucuyla aynı şeyi göstermeli."""

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
from programs import program
from replay import Replay
from test_recorder import record

VIEWER = Path(__file__).parents[1] / "src" / "gerisar" / "viewer" / "recording.js"

SCRIPT = """
import { GONE, Recording, filter } from %s;
const input = JSON.parse(await new Response(process.stdin).text());
const answers = input.map(({ data, steps }) => {
  const recording = new Recording(data);
  const shape = (value, step, seen) => {
    const object = recording.target(value);
    if (object === null) return recording.texts[value];
    if (seen.has(object)) return ['aynı', seen.get(object)];
    seen.set(object, seen.size);
    const { type, kind } = recording.heap[object];
    const { items } = recording.items(object, step);
    const keyed = kind === 'k' || kind === 'n';
    return [type, kind, items.flatMap((pair) => (keyed ? pair : [pair[1]]).map((each) => shape(each, step, seen)))];
  };
  const compare = (a, b) => (a[0] < b[0] ? -1 : 1);
  return steps.map((step) => {
    const seen = new Map();
    const { scope } = recording.calls[recording.call[step]];
    const variables = recording.variables(scope, step).sort(compare);
    // Her değişkenin geçmişi de o adımda aynı değere varmalı.
    for (const [name, value] of variables) {
      const events = recording.history(scope, name).filter((event) => event.step <= step);
      if (events.at(-1).value !== value) throw new Error(`${name} geçmişi tutmuyor`);
      const object = recording.target(value);
      if (object === null) continue;
      const mutations = recording.mutations(recording.history(scope, name)).filter((event) => event.step <= step);
      const newest = Math.max(events.at(-1).step, recording.heap[object].steps.filter((at) => at <= step).at(-1));
      if (mutations.at(-1).step !== newest) throw new Error(`${name} içeriğinin son değişimi tutmuyor`);
      for (const [key, item] of recording.items(object, step).items) {
        const inside = recording.child(recording.history(scope, name), key).filter((event) => event.step <= step);
        if (inside.at(-1)?.value !== item) throw new Error(`${name} içindeki öğenin geçmişi tutmuyor`);
      }
    }
    return Object.fromEntries(variables.map(([name, value]) => [name, shape(value, step, seen)]));
  });
});
console.log(JSON.stringify(answers));
"""


def ask(script: str, given: Any) -> Any:
    done = subprocess.run(
        ["node", "--input-type=module", "-e", script % json.dumps(VIEWER.as_uri())],
        input=json.dumps(given),
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node yok")


def test_viewer_reads_the_same_values() -> None:
    given = []
    for seed in range(40):
        data = record(program(seed), limit=200_000 if seed % 2 else 60)
        steps = [step for step, kind in enumerate(data["step"]["kind"]) if kind != "h"][::7]
        given.append({"data": data, "steps": steps})
    answers = ask(SCRIPT, given)
    for each, answer in zip(given, answers):
        replay = Replay(each["data"])
        expected = [replay.locals(step) for step in each["steps"]]
        assert json.loads(json.dumps(expected)) == answer


TEXTS = """
import { Recording, filter } from %s;
const data = JSON.parse(await new Response(process.stdin).text());
const recording = new Recording(data);
const at = recording.length - 1;
const { scope } = recording.calls[recording.call[at]];
const values = Object.fromEntries(recording.variables(scope, at));
const shown = Object.fromEntries(Object.entries(values).map(([name, value]) => [name, recording.show(value, at, 40)]));
const events = recording.history(scope, 'n');
const find = (query) => filter(recording, events, query).map(({ value }) => recording.show(value, at));
const lines = events.map(({ step }) => recording.line[recording.writer(step)]);
const written = recording.history(scope, 'toplam').map(({ step }) => recording.line[recording.writer(step)]);
const edited = recording.differences(values.kutu, 'kutu', recording.length - 2);
const last = recording.stack(recording.kind.indexOf('d')).map(({ call }) => recording.calls[call].code.name);
const found = { small: find('< 2'), equal: find('== 3'), text: find('4') };
console.log(JSON.stringify({ shown, ...found, lines, written, edited, last }));
"""


def test_viewer_writes_python_and_finds_the_writing_line() -> None:
    data = record("""\
def topla(a, b):
    return a + b
for n in range(5):
    toplam = topla(
        n, 1)
metin = "satır\\n'tek'"
uzun = list(range(100))
ic = {"a": [1, (2,)], 3: None}
class Kutu: pass
kutu = Kutu()
kutu.x = {1: 2}
kutu.x[1] = "yeni"
bitti = True
""")
    answer = ask(TEXTS, data)
    assert answer["shown"]["metin"] == "\"satır\\n'tek'\""
    assert answer["shown"]["uzun"] == "[0, 1, 2, 3, 4, 5, 6, 7, 8, 9, … +90]"
    assert answer["shown"]["ic"] == "{'a': [1, (2,)], 3: None}"
    assert answer["small"] == ["0", "1"]
    assert answer["equal"] == ["3"]
    assert answer["text"] == ["4"]
    assert answer["lines"] == [3] * 5
    assert set(answer["written"]) <= {4, 5}
    assert answer["edited"] == [["kutu.x[1]", "'yeni'"]]
    assert answer["last"] == ["topla", "<module>"]
