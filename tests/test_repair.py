import json
from pathlib import Path
from random import Random
import unittest

from web.engine import Problem, validate_schedule
from web.guided import Budget, ConstraintIndex
from web.repair import METHODS, Incumbent, optimize_guided, repair_neighborhood

DEMO = Path(__file__).parents[1] / "web" / "demo.json"


def chain():
    return Problem.from_dict({
        "days": ["Lunes"], "periods": ["0", "1", "2"], "rooms": ["A"],
        "sessions": [{"id": key, "title": key, "teacher": key, "group": key,
                      "rooms": ["A"], "allowed": slots}
                     for key, slots in (("X", [0, 1]), ("Y", [1, 2]), ("Z", [0]))],
    })


class RepairTests(unittest.TestCase):
    def test_repair_can_move_two_placed_sessions_to_insert_one(self):
        p = chain()
        idx = ConstraintIndex(p)
        budget = Budget(30)
        best = Incumbent(idx, budget)
        best.consider([0, 0, None])
        repair_neighborhood(idx, best.values, {0, 1, 2}, best, Random(3), 30, stop_on_feasible=True)
        schedule = ((1, "A"), (2, "A"), (0, "A"))
        self.assertEqual(best.result(0).schedule, schedule)
        self.assertTrue(validate_schedule(p, schedule))

    def test_bounded_repair_keeps_assignments_outside_the_neighborhood(self):
        p = chain()
        idx = ConstraintIndex(p)
        best = Incumbent(idx, Budget(45))
        best.consider([0, 0, None])
        repair_neighborhood(idx, best.values, {1, 2}, best, Random(3), 45)
        self.assertEqual(best.values[0], 0)
        self.assertIsNone(best.first_feasible_ms)

    def test_repair_improves_other_sessions_when_one_has_no_domain(self):
        base = chain()
        extra = Problem.from_dict({
            "days": ["Lunes"], "periods": ["0", "1", "2"], "rooms": ["A"],
            "sessions": [{"id": "W", "title": "W", "teacher": "W", "group": "W",
                          "rooms": ["A"], "allowed": []}],
        }).sessions[0]
        p = Problem(base.days, base.periods, base.rooms, (*base.sessions, extra))
        idx = ConstraintIndex(p)
        best = Incumbent(idx, Budget(30))
        best.consider([0, 0, None, None])
        repair_neighborhood(idx, best.values, {0, 1, 2, 3}, best, Random(3), 30, stop_on_feasible=True)
        result = best.result(0)
        self.assertEqual(result.schedule, ((1, "A"), (2, "A"), (0, "A"), None))
        self.assertEqual(result.score.hard, 1)
        self.assertIsNone(result.first_feasible_ms)

    def test_reports_partial_for_impossible_problem(self):
        p = Problem.from_dict({
            "days": ["Lunes"], "periods": ["0"], "rooms": ["A"], "blocked": [[0, "A"]],
            "sessions": [{"id": "X", "title": "X", "teacher": "X", "group": "X", "rooms": ["A"]}],
        })
        result = optimize_guided(p, "híbrido", 9, 50)
        self.assertEqual(result.schedule, (None,))
        self.assertEqual(result.score.hard, 1)
        self.assertFalse(result.export(p)["feasible"])
        self.assertIsNone(result.first_feasible_ms)

    def test_budget_and_repeatability(self):
        data = json.loads(DEMO.read_text())
        data["blocked"] = [[7, "Laboratorio"]]
        p = Problem.from_dict(data)
        for method in METHODS:
            with self.subTest(method=method):
                a, b = (optimize_guided(p, method, 7, 300) for _ in range(2))
                self.assertLessEqual(a.evaluations, 300)
                self.assertEqual(a.schedule, b.schedule)
                self.assertEqual(a.trace, b.trace)
                self.assertEqual(a.trace[-1]["evaluations"], a.evaluations)
                self.assertEqual(a.score.hard, a.score.pending)
                a.export(p)
