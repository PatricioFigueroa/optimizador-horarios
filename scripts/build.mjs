import { cpSync, mkdirSync, rmSync } from 'node:fs';

rmSync('dist', { recursive: true, force: true });
cpSync('web', 'dist', {
  recursive: true,
  filter: (source) => !source.includes('__pycache__'),
});
mkdirSync('dist/runtime');
for (const name of [
  'pyodide.mjs', 'pyodide.asm.js', 'pyodide.asm.wasm', 'python_stdlib.zip', 'pyodide-lock.json', 'package.json',
]) {
  cpSync('node_modules/pyodide/' + name, 'dist/runtime/' + name);
}
