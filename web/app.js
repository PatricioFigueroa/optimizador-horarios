const $ = (id) => document.getElementById(id);
const methodButtons = [...document.querySelectorAll('[data-method]')];
const methods = {
  greedy: { title: 'Constructivo', detail: 'Asigna las sesiones en orden aleatorio. Elige la mejor ubicación disponible para cada una.' },
  first: { title: 'Primera mejora', detail: 'Acepta el primer vecino que reduce el costo y repite hasta agotar las mejoras o el presupuesto.' },
  hybrid: { title: 'Búsqueda híbrida', detail: 'Combina tres criterios de construcción, retroceso acotado y reparaciones que reasignan varias sesiones juntas.' },
  annealing: { title: 'Recocido simulado', detail: 'Puede aceptar un costo mayor al comienzo para explorar otras asignaciones. Conserva el mejor horario que encuentra.' },
};
const seed = 7;
const budget = 3000;
const narrowScreen = matchMedia('(max-width: 700px)');
const number = new Intl.NumberFormat('es-CL', { maximumFractionDigits: 1 });
let scenario, scenarios, report, original, activeBlock, worker, requestedBlock, pendingImport;
let selectedMethod = 'hybrid';
let busy = true;
let requestId = 0;

function node(tag, cls, value) {
  const element = document.createElement(tag);
  if (cls) element.className = cls;
  if (value !== undefined) element.textContent = value;
  return element;
}

function option(value, text) {
  const element = node('option', '', text);
  element.value = value;
  return element;
}

function locationLabel(slot) {
  const periods = scenario.periods.length;
  return scenario.days[Math.floor(slot / periods)] + ' · ' + scenario.periods[slot % periods];
}

function setBusy(value) {
  busy = value;
  $('apply').disabled = value || !report;
  $('reset').disabled = value;
  $('scenario').disabled = value || !scenarios;
  $('scenario-file').disabled = value || !scenarios;
  $('export').disabled = value || !report;
  $('cancel').hidden = !value || !worker;
  $('calendar').setAttribute('aria-busy', String(value));
  if (value) {
    $('status').className = 'status';
    $('status').textContent = report ? 'Recalculando…' : 'Cargando motor…';
  }
}

function showError(message, retry = true) {
  setBusy(false);
  if (report) render();
  else $('status').textContent = 'Motor sin iniciar';
  $('error-message').textContent = message;
  $('retry').hidden = !retry;
  $('fatal').hidden = false;
}

function startWorker() {
  const instance = new Worker(new URL('./worker.js', import.meta.url), { type: 'module' });
  worker = instance;
  instance.onmessage = ({ data }) => {
    if (worker !== instance || data.id !== requestId) return;
    if (data.error) {
      if (!data.validation) {
        worker.terminate();
        worker = null;
      }
      const wasImporting = Boolean(pendingImport);
      pendingImport = null;
      showError(data.error, !wasImporting);
      return;
    }
    if (pendingImport) {
      scenario = pendingImport;
      pendingImport = null;
      scenarios.custom = scenario;
      let customOption = [...$('scenario').options].find((item) => item.value === 'custom');
      if (!customOption) {
        customOption = option('custom', scenario.name || 'Escenario importado');
        $('scenario').append(customOption);
      } else customOption.textContent = scenario.name || 'Escenario importado';
      $('scenario').value = 'custom';
      activeBlock = requestedBlock = null;
      configureScenario();
    }
    report = data.report;
    activeBlock = requestedBlock;
    renderBlock();
    if (!activeBlock) original = report;
    setBusy(false);
    render();
  };
  instance.onerror = () => {
    if (worker !== instance) return;
    worker.terminate();
    worker = null;
    pendingImport = null;
    showError('No fue posible cargar el motor. Vuelve a intentar el cálculo.');
  };
}

function renderBlock() {
  $('active-block').hidden = !activeBlock;
  $('reset').hidden = !activeBlock;
  if (activeBlock) {
    $('active-block').textContent = activeBlock[1] + ' · ' + locationLabel(activeBlock[0]);
    $('day-view').value = String(Math.floor(activeBlock[0] / scenario.periods.length));
  }
}

function run(block) {
  requestedBlock = block;
  submitScenario(scenario, block);
}

function submitScenario(source, block, id = ++requestId) {
  if (!worker) startWorker();
  $('fatal').hidden = true;
  setBusy(true);
  const input = block ? { ...source, blocked: [...(source.blocked ?? []), block] } : source;
  worker.postMessage({ id, scenario: input, seed, budget });
}

function render() {
  if (!report) return;
  const result = report.results[selectedMethod];
  const baseline = activeBlock && original
    ? original.results[selectedMethod].schedule : report.results.greedy.schedule;
  const { score, schedule, feasible } = result;
  for (const button of methodButtons) {
    const method = button.dataset.method;
    const row = report.results[method];
    const label = button.querySelector('.method-result');
    label.textContent = row.feasible ? 'Costo ' + row.score.soft : row.score.hard + ' infrac.';
    label.classList.toggle('is-warning', !row.feasible);
    button.setAttribute('aria-pressed', String(method === selectedMethod));
  }
  $('schedule-method').textContent = methods[selectedMethod].title;
  if (!busy) {
    $('status').className = 'status ' + (feasible ? 'success' : 'warn');
    $('status').textContent = feasible ? 'Horario factible' : 'Sin horario factible encontrado';
  }
  $('metric-cost').textContent = number.format(score.soft);
  $('metric-gaps').textContent = number.format(score.gaps);
  $('metric-preferences').textContent = number.format(score.preferences);
  $('move-label').textContent = activeBlock
    ? 'Cambio respecto al horario sin bloqueo' : 'Cambio respecto al horario inicial';

  const pending = scenario.sessions.filter((_, i) => schedule[i] === null).map((session) => session.title);
  const pendingBox = $('pending');
  pendingBox.hidden = feasible;
  pendingBox.replaceChildren();
  if (!feasible) {
    const breakdown = [
      [score.teacher_clashes, 'topes de docente'], [score.group_clashes, 'topes de curso'],
      [score.room_clashes, 'topes de sala'], [score.explicit_clashes, 'incompatibilidades'],
      [score.unavailable, 'asignaciones no disponibles'],
    ].filter(([count]) => count);
    pendingBox.append(node('strong', '', score.hard + ' infracciones'));
    if (pending.length) pendingBox.append(node('span', '', 'Sin asignar: ' + pending.join(', ')));
    if (breakdown.length) {
      pendingBox.append(node('span', '', breakdown.map(([count, text]) => count + ' ' + text).join(' · ')));
    }
  }
  $('method-detail').textContent = methods[selectedMethod].detail;
  const changes = schedule.filter((position, i) => !samePosition(position, baseline[i])).length;
  const attempts = selectedMethod === 'hybrid' ? ' intentos de asignación' : ' vecinos evaluados';
  $('execution-detail').textContent = number.format(result.evaluations) + attempts + ' · ' +
    number.format(result.total_ms) + ' ms · Semilla ' + seed +
    (changes ? ' · ' + changes + (changes === 1 ? ' sesión cambió' : ' sesiones cambiaron') : '');
  renderCalendar(schedule, baseline);
}

function samePosition(a, b) {
  return a === b || (a !== null && b !== null && a[0] === b[0] && a[1] === b[1]);
}

function renderCalendar(schedule, baseline) {
  const roomStyles = new Map(scenario.rooms.map((room, i) => [room, 'room-' + (i % 3)]));
  const bySlot = new Map();
  const unavailable = new Map();
  const closures = activeBlock ? [...(scenario.blocked ?? []), activeBlock] : (scenario.blocked ?? []);
  for (const [slot, room] of closures) {
    if (!unavailable.has(slot)) unavailable.set(slot, new Set());
    unavailable.get(slot).add(room);
  }
  const periodCount = scenario.periods.length;
  schedule.forEach((position, i) => {
    if (!position) return;
    const list = bySlot.get(position[0]) || [];
    list.push({ ...scenario.sessions[i], room: position[1], moved: !samePosition(position, baseline[i]) });
    bySlot.set(position[0], list);
  });

  const visibleDays = narrowScreen.matches ? [Number($('day-view').value)] : scenario.days.map((_, i) => i);
  const table = node('table', 'week');
  const head = node('thead');
  const header = node('tr');
  const timeTitle = node('th', 'time-column', 'Bloque');
  timeTitle.scope = 'col';
  header.append(timeTitle);
  for (const day of visibleDays) {
    const label = node('th', '', scenario.days[day]);
    label.scope = 'col';
    header.append(label);
  }
  head.append(header);
  table.append(head);

  const body = node('tbody');
  for (const [period, time] of scenario.periods.entries()) {
    const row = node('tr');
    const timeCell = node('th', 'time-column', time);
    timeCell.scope = 'row';
    row.append(timeCell);
    for (const day of visibleDays) {
      const slot = day * periodCount + period;
      const cell = node('td');
      for (const room of unavailable.get(slot) ?? []) {
        cell.append(node('span', 'closure', room + ' no disponible'));
      }
      for (const item of bySlot.get(slot) || []) {
        const session = node('div', 'session ' + roomStyles.get(item.room));
        session.classList.toggle('moved', item.moved);
        session.append(node('strong', '', item.title), node('span', '', item.group + ' · ' + item.teacher),
          node('small', '', item.room));
        if (item.moved) session.append(node('span', 'sr-only', 'Sesión movida'));
        cell.append(session);
      }
      row.append(cell);
    }
    body.append(row);
  }
  table.append(body);
  $('calendar').replaceChildren(table);
}

methodButtons.forEach((button) => button.addEventListener('click', () => {
  selectedMethod = button.dataset.method;
  render();
}));
$('day-view').addEventListener('change', render);
narrowScreen.addEventListener('change', render);
$('block-form').addEventListener('submit', (event) => {
  event.preventDefault();
  if (!busy && scenario) run([Number($('period').value), $('room').value]);
});
$('reset').addEventListener('click', () => {
  if (!busy) run(null);
});

$('retry').addEventListener('click', () => {
  if (scenario) run(requestedBlock);
  else start();
});

$('cancel').addEventListener('click', () => {
  if (!busy || !worker) return;
  requestId++;
  worker.terminate();
  worker = pendingImport = null;
  requestedBlock = activeBlock;
  showError('Cálculo cancelado.', !report);
});

$('scenario').addEventListener('change', () => {
  openScenario($('scenario').value);
});

$('scenario-file').addEventListener('change', async (event) => {
  const file = event.target.files?.[0];
  event.target.value = '';
  if (!file || busy) return;
  const fileRequestId = ++requestId;
  setBusy(true);
  // Reading a local file is quick; cancelling here would only discard the loaded engine.
  $('cancel').hidden = true;
  try {
    const contents = await file.text();
    if (requestId !== fileRequestId) return;
    const data = JSON.parse(contents);
    const imported = data && !Object.hasOwn(data, 'sessions') ? data.scenario : data;
    if (!imported || Array.isArray(imported) || typeof imported !== 'object') {
      throw new Error('El archivo debe contener un objeto de escenario en formato JSON.');
    }
    if (Object.hasOwn(imported, 'name') && typeof imported.name !== 'string') {
      throw new Error('El nombre del escenario debe ser texto.');
    }
    pendingImport = imported;
    submitScenario(imported, null, fileRequestId);
  } catch (error) {
    if (requestId !== fileRequestId) return;
    pendingImport = null;
    showError(error instanceof SyntaxError ? 'El archivo no contiene JSON válido.' : error.message, false);
  }
});

$('export').addEventListener('click', () => {
  if (!report || !scenario || busy) return;
  const result = report.results[selectedMethod];
  const schedule = result.schedule.map((position, i) => ({
    session_id: scenario.sessions[i].id,
    title: scenario.sessions[i].title,
    day: position ? scenario.days[Math.floor(position[0] / scenario.periods.length)] : null,
    period: position ? scenario.periods[position[0] % scenario.periods.length] : null,
    block: position?.[0] ?? null,
    room: position?.[1] ?? null,
  }));
  const contents = JSON.stringify({
    scenario: { ...scenario, blocked: activeBlock ? [...(scenario.blocked || []), activeBlock] : (scenario.blocked || []) },
    method: selectedMethod,
    feasible: result.feasible,
    score: result.score,
    schedule,
  }, null, 2);
  const url = URL.createObjectURL(new Blob([contents], { type: 'application/json' }));
  const link = node('a');
  link.href = url;
  const fileName = (scenario.name || '').normalize('NFKD').replace(/[\u0300-\u036f]/g, '')
    .replace(/[^a-zA-Z0-9_-]+/g, '-').replace(/^-|-$/g, '');
  link.download = (fileName || 'horario') + '-solucion.json';
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});

function openScenario(key) {
  scenario = scenarios[key];
  report = original = activeBlock = null;
  configureScenario();
  run(null);
}

function configureScenario() {
  renderBlock();
  $('calendar').replaceChildren();
  $('pending').hidden = true;
  $('execution-detail').textContent = '';
  $('method-detail').textContent = methods[selectedMethod].detail;
  for (const button of methodButtons) button.querySelector('.method-result').textContent = '';
  for (const id of ['metric-cost', 'metric-gaps', 'metric-preferences']) $(id).textContent = '—';
  $('scenario-summary').textContent = scenario.sessions.length + ' sesiones · ' +
    scenario.rooms.length + ' salas · ' + new Set(scenario.sessions.map((s) => s.teacher)).size + ' docentes';
  $('room').replaceChildren(...scenario.rooms.map((room) => option(room, room)));
  const totalSlots = scenario.days.length * scenario.periods.length;
  $('period').replaceChildren(...Array.from({ length: totalSlots }, (_, slot) => option(slot, locationLabel(slot))));
  $('period').value = String(Math.min(totalSlots - 1, scenario.periods.length + 1));
  $('day-view').replaceChildren(...scenario.days.map((day, i) => option(i, day)));
}

async function loadScenario(file) {
  const response = await fetch(new URL(file, import.meta.url));
  if (!response.ok) throw new Error('No se pudieron cargar los escenarios.');
  return response.json();
}

async function start() {
  setBusy(true);
  $('fatal').hidden = true;
  try {
    const [demo, saturated] = await Promise.all([loadScenario('demo.json'), loadScenario('demo-saturated.json')]);
    scenarios = { demo, saturated };
    openScenario($('scenario').value);
  } catch (error) {
    showError(error.message);
  }
}
start();
