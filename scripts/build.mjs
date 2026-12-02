import { createHash } from 'node:crypto';
import { cpSync, mkdirSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';

const files = readdirSync('web', { withFileTypes: true })
  .filter((entry) => entry.isFile())
  .map((entry) => entry.name)
  .sort();
const hash = createHash('sha256').update(readFileSync('package-lock.json'));
for (const file of files) hash.update(file).update(readFileSync('web/' + file));
const release = 'assets/' + hash.digest('hex').slice(0, 16);
const target = 'dist/' + release;

rmSync('dist', { recursive: true, force: true });
mkdirSync(target + '/runtime', { recursive: true });
for (const file of files) {
  if (file !== 'index.html') cpSync('web/' + file, target + '/' + file);
}
cpSync('web/licenses', 'dist/licenses', { recursive: true });
for (const name of [
  'pyodide.mjs', 'pyodide.asm.js', 'pyodide.asm.wasm', 'python_stdlib.zip', 'pyodide-lock.json', 'package.json',
]) {
  cpSync('node_modules/pyodide/' + name, target + '/runtime/' + name);
}

const html = readFileSync('web/index.html', 'utf8')
  .replace('./styles.css', './' + release + '/styles.css')
  .replace('./app.js', './' + release + '/app.js');
writeFileSync('dist/index.html', html);
