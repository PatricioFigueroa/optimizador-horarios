import { spawn } from 'node:child_process';
import './build.mjs';

const args = process.argv.slice(2);
const port = args[args.indexOf('--port') + 1] || '4173';
const child = spawn('python', ['-m', 'http.server', port, '--bind', '127.0.0.1', '--directory', 'dist'], {
  stdio: 'inherit',
});
for (const signal of ['SIGINT', 'SIGTERM']) {
  process.on(signal, () => child.kill(signal));
}
child.on('exit', (code) => process.exit(code ?? 0));
