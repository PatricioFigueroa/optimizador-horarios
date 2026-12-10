import { loadPyodide } from './runtime/pyodide.mjs';

async function initialize() {
  const files = ['engine.py', 'guided.py', 'repair.py'];
  const [runtime, sources] = await Promise.all([
    loadPyodide(),
    Promise.all(files.map(async (name) => {
      const response = await fetch(new URL(name, import.meta.url));
      if (!response.ok) throw new Error('No fue posible abrir el motor de horarios.');
      return response.text();
    })),
  ]);
  runtime.FS.mkdir('web');
  files.forEach((name, i) => runtime.FS.writeFile('web/' + name, sources[i]));
  return runtime;
}

const ready = initialize();
self.onmessage = async ({ data }) => {
  try {
    const python = await ready;
    python.globals.set('request_json', JSON.stringify(data));
    const serialized = await python.runPythonAsync(`
import json
from web.engine import compare
request = json.loads(request_json)
try:
    report = compare(request["scenario"], request["seed"], request["budget"])
except ValueError as error:
    response = {"error": str(error), "validation": True}
else:
    response = {"report": report}
json.dumps(response)
`);
    self.postMessage({ id: data.id, ...JSON.parse(serialized) });
  } catch (error) {
    console.error(error);
    self.postMessage({ id: data.id, error: 'No se pudo ejecutar el motor. Intenta recalcular.' });
  }
};
