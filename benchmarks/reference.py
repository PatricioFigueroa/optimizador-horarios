"""Independent CP-SAT formulation for the feasible scheduling problem."""
from collections import defaultdict

from ortools.sat.python import cp_model

from web.engine import GAP_COST, PREFERENCE_COST, score_schedule, validate_schedule


def exact_solution(problem, time_limit=5, *, baseline=None):
    """Minimize soft cost, optionally prioritizing preservation of assigned sessions."""
    if baseline is not None and len(baseline) != len(problem.sessions):
        raise ValueError("El horario de referencia debe tener una posición por sesión.")
    model = cp_model.CpModel()
    assignments = []
    teacher_slots, group_slots, room_slots = defaultdict(list), defaultdict(list), defaultdict(list)
    teacher_periods = len(problem.periods)
    slot_count = teacher_periods * len(problem.days)
    preferences = []
    for i, (session, domain) in enumerate(zip(problem.sessions, problem.domains())):
        choices = {}
        for slot, room in domain:
            chosen = model.new_bool_var(f"x_{i}_{slot}_{room}")
            choices[slot, room] = chosen
            teacher_slots[session.teacher, slot].append(chosen)
            group_slots[session.group, slot].append(chosen)
            room_slots[room, slot].append(chosen)
            if session.preferred and slot not in session.preferred:
                preferences.append(chosen)
        model.add_exactly_one(choices.values())
        assignments.append(choices)

    for items in (teacher_slots, group_slots, room_slots):
        for values in items.values():
            if len(values) > 1:
                model.add_at_most_one(values)
    for i, j in problem.conflicts:
        for slot in range(slot_count):
            variables = [x for (k, _), x in assignments[i].items() if k == slot]
            variables += [x for (k, _), x in assignments[j].items() if k == slot]
            if len(variables) > 1:
                model.add_at_most_one(variables)

    gaps = []
    for teacher in sorted({s.teacher for s in problem.sessions}):
        for day in range(len(problem.days)):
            busy = [model.new_bool_var(f"busy_{teacher}_{day}_{period}")
                    for period in range(teacher_periods)]
            for period, active in enumerate(busy):
                model.add(active == sum(teacher_slots[teacher, day * teacher_periods + period]))
            for period in range(1, teacher_periods - 1):
                left = model.new_bool_var(f"left_{teacher}_{day}_{period}")
                right = model.new_bool_var(f"right_{teacher}_{day}_{period}")
                gap = model.new_bool_var(f"gap_{teacher}_{day}_{period}")
                model.add_max_equality(left, busy[:period])
                model.add_max_equality(right, busy[period + 1:])
                model.add(gap <= left)
                model.add(gap <= right)
                model.add(gap + busy[period] <= 1)
                model.add(gap >= left + right - busy[period] - 1)
                gaps.append(gap)
    soft_cost = GAP_COST * sum(gaps) + PREFERENCE_COST * sum(preferences)
    movement_cost = 0
    if baseline is not None:
        movement_cost = sum(1 - choices.get(previous, 0) for choices, previous in zip(assignments, baseline)
                            if previous is not None)
    model.minimize(problem.hard_weight * movement_cost + soft_cost if baseline is not None else soft_cost)

    solver = cp_model.CpSolver()
    solver.parameters.num_search_workers = 1
    solver.parameters.random_seed = 0
    solver.parameters.max_time_in_seconds = time_limit
    status = solver.solve(model)
    result = {"status": solver.status_name(status), "objective": None, "schedule": None}
    if baseline is not None:
        result["moved"] = None
    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        schedule = tuple(next(position for position, variable in choices.items() if solver.value(variable))
                         for choices in assignments)
        score = score_schedule(problem, schedule)
        value = score.soft
        if baseline is not None:
            moved = sum(previous is not None and previous != current for previous, current in zip(baseline, schedule))
            result["moved"] = moved
            value += problem.hard_weight * moved
        if not validate_schedule(problem, schedule) or value != round(solver.objective_value):
            raise RuntimeError("La solución de referencia no coincide con las reglas del motor.")
        result.update(objective=score.soft, schedule=schedule)
    return result
