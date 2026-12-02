import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';

// Run the production worker handler against the built WebAssembly files.
const realFetch = globalThis.fetch;
globalThis.fetch = async (input, ...options) => {
  if (input instanceof URL && input.protocol === 'file:' && input.pathname.endsWith('/engine.py')) {
    return new Response(await readFile(input));
  }
  return realFetch(input, ...options);
};
let packet;
globalThis.self = { postMessage: (value) => { packet = value; } };
await import('../dist/worker.js');

const scenario = JSON.parse(await readFile(new URL('../dist/demo.json', import.meta.url), 'utf8'));
await self.onmessage({ data: { id: 1, scenario, seed: 7, budget: 3000 } });
assert.equal(packet.id, 1);
assert.ok(packet.report, packet.error);
assert.deepEqual(Object.values(packet.report.results).map((result) => result.score.soft), [5, 4, 1]);
const original = packet.report.results.annealing.schedule;

const blocked = [7, 'Laboratorio'];
await self.onmessage({ data: { id: 2, scenario: { ...scenario, blocked: [blocked] }, seed: 7, budget: 3000 } });
assert.equal(packet.id, 2);
assert.ok(packet.report, packet.error);
const result = packet.report.results.annealing;
assert.equal(result.feasible, true);
assert.notDeepEqual(result.schedule, original);
assert.ok(!result.schedule.some((position) => position?.[0] === blocked[0] && position[1] === blocked[1]));
console.log('El worker inicia el motor y recalcula un horario factible con el bloqueo.');
