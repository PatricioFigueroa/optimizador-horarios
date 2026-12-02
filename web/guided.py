"""Constructive heuristics with forward checking for school timetables."""
from dataclasses import dataclass
from random import Random
from time import perf_counter

from .engine import GAP_COST, PREFERENCE_COST, Problem, Result, score_schedule

GREEDIES = ("dominio mínimo", "grado", "preferencias")


def choices(mask):
    while mask:
        bit = mask & -mask
        yield bit.bit_length() - 1
        mask ^= bit


@dataclass
class Budget:
    limit: int
    used: int = 0

    @property
    def remaining(self):
        return self.limit - self.used

    def claim(self):
        if self.remaining == 0:
            return False
        self.used += 1
        return True


class ConstraintIndex:
    def __init__(self, problem: Problem):
        self.problem = problem
        self.domains = problem.domains()
        self.full = tuple((1 << len(domain)) - 1 for domain in self.domains)
        by_slot, by_position = [], []
        for domain in self.domains:
            slots = {}
            positions = {}
            for option, (slot, room) in enumerate(domain):
                bit = 1 << option
                slots[slot] = slots.get(slot, 0) | bit
                positions[slot, room] = bit
            by_slot.append(slots)
            by_position.append(positions)
        self.by_position = by_position

        explicit = set(problem.conflicts)
        sessions = problem.sessions
        self.concurrent = tuple(frozenset(
            j for j, other in enumerate(sessions)
            if i != j and (session.teacher == other.teacher or session.group == other.group
                           or (min(i, j), max(i, j)) in explicit)
        ) for i, session in enumerate(sessions))
        self.same_teacher = tuple(tuple(
            j for j in self.concurrent[i] if sessions[j].teacher == session.teacher
        ) for i, session in enumerate(sessions))
        self.blocked_by = tuple(tuple(
            tuple((j, forbidden) for j in range(len(sessions)) if i != j and (forbidden := (
                by_slot[j].get(slot, 0) if j in self.concurrent[i]
                else by_position[j].get((slot, room), 0))))
            for slot, room in domain
        ) for i, domain in enumerate(self.domains))
        self.degree = tuple(len({j for restrictions in options for j, _ in restrictions})
                            for options in self.blocked_by)
        self.pref = tuple(tuple(
            PREFERENCE_COST * bool(session.preferred and slot not in session.preferred)
            for slot, _ in self.domains[i]
        ) for i, session in enumerate(sessions))

    def schedule(self, values):
        return tuple(self.domains[i][option] if option is not None else None
                     for i, option in enumerate(values))

    def options_for(self, schedule):
        return [self.by_position[i][position].bit_length() - 1 if position is not None else None
                for i, position in enumerate(schedule)]

    def propagate(self, masks, i, option):
        remaining = masks.copy()
        del remaining[i]
        for j, blocked in self.blocked_by[i][option]:
            if j in remaining:
                remaining[j] &= ~blocked
        return remaining

    def choose_session(self, masks, style, order):
        if style == "grado":
            return min(masks, key=lambda i: (-self.degree[i], masks[i].bit_count(), order[i]))
        return min(masks, key=lambda i: (masks[i].bit_count(), -self.degree[i], order[i]))

    def rank_options(self, masks, values, session, style, rng):
        options = list(choices(masks[session]))
        rng.shuffle(options)

        def rank(option):
            wiped = removed = 0
            for j, blocked in self.blocked_by[session][option]:
                allowed = masks.get(j, 0)
                remaining = allowed & ~blocked
                wiped += bool(allowed and not remaining)
                removed += (allowed ^ remaining).bit_count()
            penalty = self.pref[session][option] + self.gap_delta(session, option, values)
            if style == "preferencias":
                return wiped, penalty, removed
            return wiped, removed, penalty

        return sorted(options, key=rank)

    def gap_delta(self, session, option, values):
        slot, _ = self.domains[session][option]
        periods = len(self.problem.periods)
        day, period = divmod(slot, periods)
        previous = []
        for i in self.same_teacher[session]:
            if values[i] is not None:
                other_day, other_period = divmod(self.domains[i][values[i]][0], periods)
                if other_day == day:
                    previous.append(other_period)
        if not previous:
            return 0
        return GAP_COST * (max(0, period - max(previous), min(previous) - period) - 1)

    def session_order(self, rng):
        order = list(range(len(self.domains)))
        rng.shuffle(order)
        return order

    def construct(self, style, rng, budget):
        if style not in GREEDIES:
            raise ValueError("Constructivo desconocido.")
        order = self.session_order(rng)
        values = [None] * len(self.domains)
        masks = dict(enumerate(self.full))
        while budget.remaining:
            available = {i: mask for i, mask in masks.items() if mask}
            if not available:
                break
            i = self.choose_session(available, style, order)
            option = self.rank_options(available, values, i, style, rng)[0]
            budget.claim()
            values[i] = option
            masks = self.propagate(available, i, option)
        return values


def construct_guided(problem, method, seed, budget):
    if budget < 0:
        raise ValueError("Presupuesto inválido.")
    started = perf_counter()
    index = ConstraintIndex(problem)
    visits = Budget(budget)
    values = index.construct(method, Random(seed), visits)
    schedule = index.schedule(values)
    score = score_schedule(problem, schedule)
    elapsed = (perf_counter() - started) * 1000
    return Result(schedule, score, visits.used, elapsed, elapsed if score.hard == 0 else None,
                  [{"evaluations": visits.used, "hard": score.hard, "soft": score.soft}])
