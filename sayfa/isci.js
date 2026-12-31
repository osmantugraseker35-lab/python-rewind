import { loadPyodide } from './pyodide/pyodide.mjs';

const loading = load();
loading.catch(() => {});

async function load() {
  const here = new URL('.', import.meta.url).href;
  const [python, archive, script] = await Promise.all([
    loadPyodide({ indexURL: `${here}pyodide/` }),
    fetch('gerisar.zip').then((answer) => answer.arrayBuffer()),
    fetch('calistir.py').then((answer) => answer.text()),
  ]);
  python.unpackArchive(archive, 'zip', { extractDir: '/kutu' });
  python.runPython(script);
  return python;
}

addEventListener('message', async ({ data }) => {
  let python;
  try {
    python = await loading;
  } catch (error) {
    // Sayfa bunu `error` olayı olarak görsün.
    setTimeout(() => { throw error; });
    return;
  }
  postMessage({ ready: true });
  const [page, error] = python.globals.get('calistir')(data.source, data.input, data.lang).toJs();
  postMessage({ page, error });
});
