import { loadPyodide } from './runtime/pyodide.mjs';

async function initialize() {
  const [runtime, engine] = await Promise.all([
    loadPyodide({ indexURL: new URL('./runtime/', import.meta.url).href }),
    fetch(new URL('./engine.py', import.meta.url)),
  ]);
  if (!engine.ok) throw new Error('No fue posible abrir el motor de horarios.');
  runtime.FS.writeFile('engine.py', await engine.text());
  return runtime;
}

const ready = initialize();
self.onmessage = async ({ data }) => {
  try {
    const python = await ready;
    python.globals.set('request_json', JSON.stringify(data));
    const serialized = await python.runPythonAsync(`
import json
from engine import compare
request = json.loads(request_json)
json.dumps(compare(request["scenario"], request["seed"], request["budget"]))
`);
    self.postMessage({ id: data.id, report: JSON.parse(serialized) });
  } catch (error) {
    console.error(error);
    self.postMessage({ id: data.id, error: 'No se pudo ejecutar el motor. Intenta recalcular.' });
  }
};
