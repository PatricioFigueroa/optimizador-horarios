"""School workshop scheduling and reproducible local search."""
from collections import Counter
from dataclasses import asdict, dataclass
from math import exp
from random import Random
from time import perf_counter

Position = tuple[int, str]
Schedule = tuple[Position | None, ...]
GAP_COST = 2
PREFERENCE_COST = 1


def read_array(value, name):
    if not isinstance(value, (list, tuple)):
        raise ValueError(f"{name} debe ser una lista.")
    return value


def read_text(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} debe ser un texto no vacío.")
    return value


def read_slots(value, name, slots):
    values = read_array(value, name)
    if any(type(slot) is not int or slot not in slots for slot in values):
        raise ValueError(f"{name} debe contener índices enteros de bloques desde cero.")
    return frozenset(values)


def read_pair(value, name):
    pair = read_array(value, name)
    if len(pair) != 2:
        raise ValueError(f"{name} debe contener dos elementos.")
    return pair


@dataclass(frozen=True)
class Session:
    id: str
    title: str
    teacher: str
    group: str
    rooms: tuple[str, ...]
    allowed: frozenset[int]
    preferred: frozenset[int]


@dataclass(frozen=True)
class Problem:
    days: tuple[str, ...]
    periods: tuple[str, ...]
    rooms: tuple[str, ...]
    sessions: tuple[Session, ...]
    conflicts: tuple[tuple[int, int], ...] = ()
    blocked: frozenset[Position] = frozenset()

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict):
            raise ValueError("El escenario debe ser un objeto JSON.")
        days, periods, rooms = (tuple(read_text(v, key) for v in read_array(data.get(key), key))
                                for key in ("days", "periods", "rooms"))
        if any(not values or len(set(values)) != len(values) for values in (days, periods, rooms)):
            raise ValueError("Días, bloques y salas deben ser listas no vacías y sin duplicados.")
        slots = range(len(days) * len(periods))
        default_slots = frozenset(slots)
        sessions = []
        for offset, item in enumerate(read_array(data.get("sessions"), "sessions")):
            if not isinstance(item, dict):
                raise ValueError(f"sessions[{offset}] debe ser un objeto.")
            sid = read_text(item.get("id"), f"sessions[{offset}].id")
            title, teacher, group = (read_text(item.get(key), f"Sesión {sid}: {key}")
                                     for key in ("title", "teacher", "group"))
            room_options = tuple(read_text(room, f"Sesión {sid}: rooms")
                                 for room in read_array(item.get("rooms"), f"Sesión {sid}: rooms"))
            allowed = read_slots(item["allowed"], f"Sesión {sid}: allowed", slots) if "allowed" in item else default_slots
            preferred = read_slots(item.get("preferred", []), f"Sesión {sid}: preferred", slots)
            if (not room_options or len(set(room_options)) != len(room_options) or not set(room_options) <= set(rooms)
                    or not preferred <= allowed):
                raise ValueError(f"Bloques o salas inválidos en la sesión {sid}.")
            sessions.append(Session(sid, title, teacher, group, room_options, allowed, preferred))
        indices = {s.id: i for i, s in enumerate(sessions)}
        if not sessions or len(indices) != len(sessions):
            raise ValueError("Debe haber sesiones con identificadores únicos.")
        edges = set()
        for edge in read_array(data.get("conflicts", []), "conflicts"):
            left, right = read_pair(edge, "Una incompatibilidad")
            if not all(isinstance(sid, str) and sid in indices for sid in (left, right)) or left == right:
                raise ValueError("Cada incompatibilidad debe conectar dos sesiones distintas.")
            edges.add(tuple(sorted((indices[left], indices[right]))))
        blocked = set()
        for position in read_array(data.get("blocked", []), "blocked"):
            slot, room = read_pair(position, "Un bloqueo")
            if type(slot) is not int or slot not in slots or room not in rooms:
                raise ValueError("Hay un bloqueo fuera del calendario.")
            blocked.add((slot, room))
        return cls(days, periods, rooms, tuple(sessions), tuple(sorted(edges)), frozenset(blocked))

    def domains(self):
        return tuple(tuple(
            (slot, room) for slot in sorted(s.allowed) for room in s.rooms
            if (slot, room) not in self.blocked
        ) for s in self.sessions)

    @property
    def hard_weight(self):
        teachers = len({s.teacher for s in self.sessions})
        maximum_gaps = teachers * len(self.days) * max(0, len(self.periods) - 2)
        return 1 + GAP_COST * maximum_gaps + PREFERENCE_COST * len(self.sessions)


@dataclass(frozen=True)
class Score:
    pending: int
    teacher_clashes: int
    group_clashes: int
    room_clashes: int
    explicit_clashes: int
    unavailable: int
    gaps: int
    preferences: int

    @property
    def hard(self):
        return (self.pending + self.teacher_clashes + self.group_clashes + self.room_clashes
                + self.explicit_clashes + self.unavailable)

    @property
    def soft(self):
        return GAP_COST * self.gaps + PREFERENCE_COST * self.preferences


def score_schedule(problem: Problem, schedule: Schedule) -> Score:
    if len(schedule) != len(problem.sessions):
        raise ValueError("El horario debe tener una posición por sesión.")
    teachers, groups, rooms = Counter(), Counter(), Counter()
    teacher_days = {}
    pending = unavailable = preferences = 0
    periods = len(problem.periods)
    for session, assignment in zip(problem.sessions, schedule):
        if assignment is None:
            pending += 1
            continue
        slot, room = assignment
        if slot not in session.allowed or room not in session.rooms or assignment in problem.blocked:
            unavailable += 1
        if session.preferred and slot not in session.preferred:
            preferences += 1
        teachers[session.teacher, slot] += 1
        groups[session.group, slot] += 1
        rooms[room, slot] += 1
        day, period = divmod(slot, periods)
        teacher_days.setdefault((session.teacher, day), set()).add(period)

    gaps = sum(max(used) - min(used) + 1 - len(used) for used in teacher_days.values())
    explicit = sum(
        schedule[i] is not None and schedule[j] is not None and schedule[i][0] == schedule[j][0]
        for i, j in problem.conflicts
    )
    clashes = [sum(count * (count - 1) // 2 for count in counts.values())
               for counts in (teachers, groups, rooms)]
    return Score(pending, *clashes, explicit, unavailable, gaps, preferences)


def validate_schedule(problem: Problem, schedule: Schedule) -> bool:
    """Verify the hard rules without depending on the numerical objective."""
    if len(schedule) != len(problem.sessions) or any(item is None for item in schedule):
        return False
    for options, assignment in zip(problem.domains(), schedule):
        if assignment not in options:
            return False
    for i, (slot, room) in enumerate(schedule):
        session = problem.sessions[i]
        for j in range(i):
            other_slot, other_room = schedule[j]
            if slot != other_slot:
                continue
            other = problem.sessions[j]
            if (room == other_room or session.teacher == other.teacher or session.group == other.group
                    or (j, i) in problem.conflicts):
                return False
    return True


def cost(score: Score, hard_weight: int):
    return score.hard * hard_weight + score.soft


def construct(problem: Problem, seed: int) -> Schedule:
    """Greedy with randomized order and ties. Keep a session pending if every move adds a clash."""
    rng = Random(seed)
    domains = problem.domains()
    weight = problem.hard_weight
    schedule = (None,) * len(domains)
    indices = list(range(len(domains)))
    rng.shuffle(indices)
    for i in indices:
        options = list(domains[i])
        rng.shuffle(options)
        # The shuffled order breaks equal-cost ties. A placement must improve over leaving it pending.
        best_cost = cost(score_schedule(problem, schedule), weight)
        best = schedule
        for assignment in options:
            neighbor = replace(schedule, i, assignment)
            candidate_cost = cost(score_schedule(problem, neighbor), weight)
            if candidate_cost < best_cost:
                best, best_cost = neighbor, candidate_cost
        schedule = best
    return schedule


def replace(schedule, index, assignment):
    return (*schedule[:index], assignment, *schedule[index + 1:])


def swap(schedule, i, j):
    updated = list(schedule)
    updated[i], updated[j] = updated[j], updated[i]
    return tuple(updated)


def can_swap(schedule, domains, i, j):
    first, second = schedule[i], schedule[j]
    return (first != second and (first is None or first in domains[j])
            and (second is None or second in domains[i]))


def neighbors(schedule, domains, rng):
    order = list(range(len(schedule)))
    rng.shuffle(order)
    for i in order:
        options = [*domains[i], None]
        rng.shuffle(options)
        for assignment in options:
            if assignment != schedule[i]:
                yield replace(schedule, i, assignment)
    for offset, i in enumerate(order):
        for j in order[offset + 1:]:
            if can_swap(schedule, domains, i, j):
                yield swap(schedule, i, j)


def random_neighbor(schedule, domains, rng):
    size = len(schedule)
    for _ in range(8):
        i = rng.randrange(size)
        if size > 1 and rng.random() < 0.30:
            j = (i + rng.randrange(1, size)) % size
            if can_swap(schedule, domains, i, j):
                return swap(schedule, i, j)
        else:
            assignment = rng.choice((*domains[i], None))
            if assignment != schedule[i]:
                return replace(schedule, i, assignment)
    return next(neighbors(schedule, domains, rng), None)


@dataclass
class Result:
    schedule: Schedule
    score: Score
    evaluations: int
    elapsed_ms: float
    first_feasible_ms: float | None
    trace: list[dict]

    def export(self, problem):
        feasible = validate_schedule(problem, self.schedule)
        if feasible != (self.score.hard == 0):
            raise RuntimeError("La función objetivo y el validador discrepan.")
        return {
            "schedule": self.schedule,
            "score": {**asdict(self.score), "hard": self.score.hard, "soft": self.score.soft},
            "feasible": feasible,
            "evaluations": self.evaluations,
            "elapsed_ms": round(self.elapsed_ms, 2),
            "first_feasible_ms": self.first_feasible_ms,
            "trace": self.trace,
        }


def optimize(problem: Problem, initial: Schedule, method: str, seed: int, budget: int) -> Result:
    if method not in {"greedy", "first", "annealing"} or budget < 0:
        raise ValueError("Método o presupuesto inválido.")
    rng = Random(seed)
    domains = problem.domains()
    weight = problem.hard_weight
    current = best = initial
    best_score = score_schedule(problem, initial)
    current_cost = best_cost = cost(best_score, weight)
    count = 0
    started = perf_counter()
    first_feasible = 0.0 if best_score.hard == 0 else None
    trace = [{"evaluations": 0, "hard": best_score.hard, "soft": best_score.soft}]
    candidates = iter(neighbors(current, domains, rng))
    start_temperature = max(3, weight * 0.35)
    final_temperature = 0.18
    while method != "greedy" and count < budget:
        candidate = (next(candidates, None) if method == "first"
                     else random_neighbor(current, domains, rng))
        if candidate is None:
            break
        count += 1
        candidate_score = score_schedule(problem, candidate)
        candidate_cost = cost(candidate_score, weight)
        if candidate_score.hard == 0 and first_feasible is None:
            first_feasible = round((perf_counter() - started) * 1000, 3)

        delta = candidate_cost - current_cost
        if method == "first":
            if delta < 0:
                current, current_cost = candidate, candidate_cost
                candidates = iter(neighbors(current, domains, rng))
        else:
            temperature = start_temperature * (final_temperature / start_temperature) ** (
                (count - 1) / max(1, budget - 1))
            if delta <= 0 or rng.random() < exp(-delta / temperature):
                current, current_cost = candidate, candidate_cost

        if candidate_cost < best_cost:
            best, best_score, best_cost = candidate, candidate_score, candidate_cost
            trace.append({"evaluations": count, "hard": best_score.hard, "soft": best_score.soft})
    if trace[-1]["evaluations"] != count:
        trace.append({"evaluations": count, "hard": best_score.hard, "soft": best_score.soft})
    return Result(best, best_score, count, (perf_counter() - started) * 1000, first_feasible, trace)


def compare(data, seed=12, budget=4500, *, include_hybrid=True):
    problem = Problem.from_dict(data)
    started = perf_counter()
    initial = construct(problem, seed)
    construction_ms = (perf_counter() - started) * 1000
    results = {}
    for method in ("greedy", "first", "annealing"):
        report = optimize(problem, initial, method, seed, budget).export(problem)
        report["total_ms"] = round(construction_ms + report["elapsed_ms"], 2)
        if report["first_feasible_ms"] is not None:
            report["first_feasible_ms"] = round(construction_ms + report["first_feasible_ms"], 2)
        results[method] = report
    if include_hybrid:
        from .repair import optimize_guided

        hybrid = optimize_guided(problem, "híbrido", seed, budget).export(problem)
        hybrid["total_ms"] = hybrid["elapsed_ms"]
        results["hybrid"] = hybrid
    return {"seed": seed, "budget": budget, "hard_weight": problem.hard_weight, "results": results}
