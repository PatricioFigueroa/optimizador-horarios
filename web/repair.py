"""Bounded search and neighborhood repairs on feasible partial assignments."""
from random import Random
from time import perf_counter

from .engine import Result, score_schedule
from .guided import Budget, ConstraintIndex, GREEDIES

METHODS = ("cartera", "retroceso", "reparación", "híbrido")


class Incumbent:
    def __init__(self, index, budget):
        self.index = index
        self.budget = budget
        self.started = perf_counter()
        self.values = [None] * len(index.domains)
        self.score = score_schedule(index.problem, index.schedule(self.values))
        self.first_feasible_ms = None
        self.trace = []
        self.record()

    def record(self):
        self.trace.append({"evaluations": self.budget.used, "hard": self.score.hard, "soft": self.score.soft})

    def consider(self, values):
        score = score_schedule(self.index.problem, self.index.schedule(values))
        if (score.hard, score.soft) < (self.score.hard, self.score.soft):
            self.values = values.copy()
            self.score = score
            if score.hard == 0 and self.first_feasible_ms is None:
                self.first_feasible_ms = (perf_counter() - self.started) * 1000
            self.record()

    def result(self, setup_ms):
        if self.trace[-1]["evaluations"] != self.budget.used:
            self.record()
        elapsed = (perf_counter() - self.started) * 1000 + setup_ms
        first = None if self.first_feasible_ms is None else self.first_feasible_ms + setup_ms
        return Result(self.index.schedule(self.values), self.score, self.budget.used, elapsed, first, self.trace)


def repair_neighborhood(index, source, released, incumbent, rng, cap, *, style="preferencias", stop_on_feasible=False):
    """Freeze the exterior and search inside a subset using forward checking."""
    budget = incumbent.budget
    end = min(budget.limit, budget.used + cap)
    values = source.copy()
    masks = dict(enumerate(index.full))
    for i, option in enumerate(source):
        if i in released or option is None:
            values[i] = None
        else:
            masks = index.propagate(masks, i, option)

    order = index.session_order(rng)
    assigned = len(values) - len(masks)
    paid = sum(index.pref[i][option] for i, option in enumerate(values) if option is not None)
    # When no full schedule is possible, spend the budget improving the remaining sessions.
    allow_partial = 0 in index.full

    def visit(remaining, count, paid_cost):
        if not remaining:
            incumbent.consider(values)
            return incumbent.score.hard == 0 and (stop_on_feasible or incumbent.score.soft == 0)
        if budget.used >= end:
            return True
        if any(not mask for mask in remaining.values()):
            if not allow_partial:
                if count >= len(values) - incumbent.score.hard:
                    incumbent.consider(values)
                return False
            remaining = {i: mask for i, mask in remaining.items() if mask}
            if len(values) - count - len(remaining) > incumbent.score.hard:
                return False
            if not remaining:
                incumbent.consider(values)
                return False
        if incumbent.score.hard == 0:
            # Hours spent idle in a partial schedule may decrease. The preference bound is safe.
            unavoidable = sum(not (mask & index.preferred_options[i]) for i, mask in remaining.items())
            if paid_cost + unavoidable >= incumbent.score.soft:
                return False
        i = index.choose_session(remaining, style, order)
        for option in index.rank_options(remaining, values, i, style, rng):
            if budget.used >= end:
                break
            budget.claim()
            values[i] = option
            reduced = index.propagate(remaining, i, option)
            done = visit(reduced, count + 1, paid_cost + index.pref[i][option])
            values[i] = None
            if done:
                return True
        return False

    visit(masks, assigned, paid)


def select_released(index, values, rng, size):
    pending = [i for i, option in enumerate(values) if option is None]
    poor = [i for i, option in enumerate(values) if option is not None and index.pref[i][option]]
    scheduled = [i for i, option in enumerate(values) if option is not None]
    if not scheduled:
        return set(pending)
    anchor = rng.choice(pending or poor or scheduled)
    released = {*pending, anchor}

    # Favor the actual blockers of options for the anchor, then other related sessions.
    blockers = []
    for option, rules in enumerate(index.blocked_by[anchor]):
        if not pending and poor and index.pref[anchor][option]:
            continue
        blockers.extend(j for j, mask in rules if values[j] is not None and mask & (1 << values[j]))
    candidates = list(dict.fromkeys(blockers))
    rng.shuffle(candidates)
    related = sorted(index.concurrent[anchor])
    rng.shuffle(related)
    rng.shuffle(scheduled)
    for i in (*candidates, *related, *scheduled):
        if len(released) >= size:
            break
        released.add(i)
    return released


def optimize_guided(problem, method, seed, budget):
    if method not in METHODS or budget < 0:
        raise ValueError("Método o presupuesto inválido.")
    started = perf_counter()
    index = ConstraintIndex(problem)
    setup_ms = (perf_counter() - started) * 1000
    counter = Budget(budget)
    incumbent = Incumbent(index, counter)
    rng = Random(seed)

    # The portfolio cycles distinct orderings and reuses the same placement budget.
    for i in range(6):
        if not counter.remaining or (incumbent.score.hard == 0 and incumbent.score.soft == 0):
            break
        before = counter.used
        incumbent.consider(index.construct(GREEDIES[i % len(GREEDIES)], rng, counter))
        if counter.used == before:
            return incumbent.result(setup_ms)
    if method == "cartera":
        return incumbent.result(setup_ms)

    if method in {"retroceso", "híbrido"} and counter.remaining and incumbent.score.hard:
        attempts = 3 if method == "híbrido" else 1
        for attempt in range(attempts):
            allocation = counter.remaining if method == "retroceso" else max(1, counter.remaining // 3)
            repair_neighborhood(index, incumbent.values, set(range(len(index.domains))), incumbent,
                                rng, allocation, style=GREEDIES[attempt], stop_on_feasible=True)
            if not incumbent.score.hard or not counter.remaining:
                break
    if method == "retroceso":
        return incumbent.result(setup_ms)

    stagnation = 0
    # Small neighborhoods improve quickly. Larger ones can break interacting assignments.
    sizes = (21, 6, 9, 14)
    for attempt in range(budget):
        if not counter.remaining or (incumbent.score.hard == 0 and incumbent.score.soft == 0):
            break
        before = counter.used
        previous = incumbent.score
        target_size = min(len(index.domains), sizes[attempt % len(sizes)] + stagnation % 4)
        released = select_released(index, incumbent.values, rng, target_size)
        limit = 85 + 25 * (stagnation % 6)
        repair_neighborhood(index, incumbent.values, released, incumbent, rng, limit,
                            stop_on_feasible=bool(previous.hard))
        stagnation = stagnation + 1 if incumbent.score == previous else 0
        if counter.used == before and stagnation >= 12:
            break
    return incumbent.result(setup_ms)
