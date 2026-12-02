import json
from pathlib import Path
from random import Random
import unittest

from web.engine import Problem, score_schedule, validate_schedule
from web.guided import Budget, ConstraintIndex, GREEDIES, construct_guided

DEMO = Path(__file__).parents[1] / "web" / "demo.json"


class GuidedTests(unittest.TestCase):
    def test_forward_checking_respects_every_hard_rule(self):
        data = json.loads(DEMO.read_text())
        data["blocked"] = [[7, "Laboratorio"]]
        problem = Problem.from_dict(data)
        for method in GREEDIES:
            for seed in range(5):
                with self.subTest(method=method, seed=seed):
                    result = construct_guided(problem, method, seed, 3000)
                    score = result.score
                    self.assertEqual(score.hard, score.pending)
                    self.assertNotIn((7, "Laboratorio"), result.schedule)
                    self.assertEqual(validate_schedule(problem, result.schedule), score.hard == 0)

    def test_forward_checking_matches_objective_for_all_two_session_choices(self):
        problem = Problem.from_dict(json.loads(DEMO.read_text()))
        index = ConstraintIndex(problem)
        for i, options in enumerate(index.domains):
            for option, position in enumerate(options):
                masks = index.propagate(dict(enumerate(index.full)), i, option)
                for j, others in enumerate(index.domains):
                    if i == j:
                        continue
                    for value, other in enumerate(others):
                        schedule = [None] * len(index.domains)
                        schedule[i], schedule[j] = position, other
                        score = score_schedule(problem, schedule)
                        self.assertEqual(bool(masks[j] & (1 << value)), score.hard == score.pending)

    def test_small_budget_can_return_partial_schedule(self):
        p = Problem.from_dict(json.loads(DEMO.read_text()))
        index = ConstraintIndex(p)
        budget = Budget(1)
        values = index.construct("dominio mínimo", Random(0), budget)
        self.assertEqual(budget.used, 1)
        self.assertEqual(sum(value is not None for value in values), 1)
