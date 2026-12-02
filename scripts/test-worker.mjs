import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';

// Run the production worker handler against the built WebAssembly files.
const realFetch = globalThis.fetch;
globalThis.fetch = async (input, ...options) => {
  if (input instanceof URL && input.protocol === 'file:' && input.pathname.endsWith('.py')) {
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
assert.deepEqual(['greedy', 'first', 'annealing'].map((method) => packet.report.results[method].score.soft), [5, 4, 1]);
assert.equal(packet.report.results.hybrid.feasible, true);
const original = packet.report.results.hybrid.schedule;

const blocked = [7, 'Laboratorio'];
await self.onmessage({ data: { id: 2, scenario: { ...scenario, blocked: [blocked] }, seed: 7, budget: 3000 } });
assert.equal(packet.id, 2);
assert.ok(packet.report, packet.error);
const result = packet.report.results.hybrid;
assert.equal(result.feasible, true);
assert.notDeepEqual(result.schedule, original);
assert.ok(!result.schedule.some((position) => position?.[0] === blocked[0] && position[1] === blocked[1]));
console.log('El worker inicia el motor y recalcula un horario factible con el bloqueo.');

const saturated = JSON.parse(await readFile(new URL('../dist/demo-saturated.json', import.meta.url), 'utf8'));
await self.onmessage({ data: { id: 3, scenario: saturated, seed: 7, budget: 3000 } });
assert.equal(packet.id, 3);
assert.ok(packet.report, packet.error);
assert.equal(packet.report.results.greedy.feasible, false);
assert.equal(packet.report.results.hybrid.feasible, true);
assert.equal(packet.report.results.hybrid.schedule.filter(Boolean).length, 36);
assert.ok(packet.report.results.hybrid.evaluations <= 3000);
console.log('La búsqueda híbrida completa las 36 sesiones del caso saturado.');

const saturatedBlock = [6, 'Laboratorio'];
await self.onmessage({
  data: { id: 4, scenario: { ...saturated, blocked: [saturatedBlock] }, seed: 7, budget: 3000 },
});
assert.equal(packet.id, 4);
assert.ok(packet.report, packet.error);
const partial = packet.report.results.hybrid;
assert.equal(partial.feasible, false);
assert.equal(partial.score.hard, partial.score.pending);
assert.ok(!partial.schedule.some((position) =>
  position?.[0] === saturatedBlock[0] && position[1] === saturatedBlock[1]
));
console.log('Con capacidad insuficiente, el motor distingue un horario parcial.');
