import json
from pathlib import Path
import unittest

from web.engine import Problem, compare, construct, cost, optimize, score_schedule, validate_schedule


def session(id_, teacher=None, group=None, room="R", allowed=None, preferred=()):
    return {"id": id_, "title": id_, "teacher": teacher or id_, "group": group or id_,
            "rooms": [room], "allowed": [0, 1, 2] if allowed is None else allowed,
            "preferred": list(preferred)}


def problem(sessions, *, conflicts=(), blocked=()):
    return Problem.from_dict({"days": ["Lunes"], "periods": ["08:30", "09:20", "10:30"],
                              "rooms": ["R", "S", "T"], "sessions": sessions,
                              "conflicts": conflicts, "blocked": blocked})


class SchedulingTests(unittest.TestCase):
    def test_checks_every_hard_constraint(self):
        p = problem([session("a", "P", "G", "R"), session("b", "P", "G", "R"),
                     session("c", "Q", "H", "S"), session("d")],
                    conflicts=[("b", "a")], blocked=[(0, "S")])
        score = score_schedule(p, ((0, "R"), (0, "R"), (0, "S"), None))
        self.assertEqual((score.pending, score.teacher_clashes, score.group_clashes,
                          score.room_clashes, score.explicit_clashes, score.unavailable), (1, 1, 1, 1, 1, 1))
        self.assertFalse(validate_schedule(p, ((0, "R"), (0, "R"), (0, "S"), None)))
        good = ((0, "R"), (1, "R"), (1, "S"), (2, "R"))
        self.assertTrue(validate_schedule(p, good))
        self.assertEqual(score_schedule(p, good).hard, 0)

    def test_hard_priority_and_soft_breakdown(self):
        p = problem([session("a", "P", "A", "R", preferred=[1]),
                     session("b", "P", "B", "S", preferred=[2])])
        score = score_schedule(p, ((0, "R"), (2, "S")))
        self.assertEqual((score.gaps, score.preferences, score.soft), (1, 1, 3))
        self.assertLess(cost(score, p.hard_weight),
                        cost(score_schedule(p, (None, (2, "S"))), p.hard_weight))

    def test_first_improvement_can_repair_pending_session(self):
        p = problem([session("a", allowed=[0, 1], preferred=[1]), session("b", allowed=[0])])
        initial = ((0, "R"), None)
        answer = optimize(p, initial, "first", 2, 20)
        self.assertEqual(answer.schedule, ((1, "R"), (0, "R")))
        self.assertTrue(answer.export(p)["feasible"])

    def test_annealing_can_cross_neutral_plateau(self):
        p = problem([session("a", allowed=[0, 1]), session("b", allowed=[0])])
        initial = ((0, "R"), None)
        self.assertFalse(optimize(p, initial, "first", 2, 100).export(p)["feasible"])
        self.assertTrue(optimize(p, initial, "annealing", 2, 100).export(p)["feasible"])

    def test_infeasible_blocking_is_reported(self):
        p = problem([session("a", allowed=[0])], blocked=[(0, "R")])
        result = optimize(p, construct(p, 1), "annealing", 1, 50).export(p)
        self.assertEqual(result["score"]["pending"], 1)
        self.assertFalse(result["feasible"])
        self.assertIsNone(result["first_feasible_ms"])

    def test_empty_instance_is_rejected(self):
        with self.assertRaises(ValueError):
            problem([])

    def test_rejects_malformed_scenarios(self):
        base = {"days": ["Lunes"], "periods": ["08:30"], "rooms": ["R"],
                "sessions": [session("A", allowed=[0])]}
        cases = [
            ([], "objeto JSON"),
            ({**base, "days": "Lunes"}, "days"),
            ({**base, "sessions": [None]}, r"sessions\[0\]"),
            ({**base, "sessions": [{"id": "A"}]}, "title"),
            ({**base, "sessions": [session("A", allowed=[True])]}, "allowed"),
            ({**base, "sessions": [session("A", allowed=[0], preferred=[0.0])]}, "preferred"),
            ({**base, "sessions": [session("A", allowed=[0], room="X")]}, "salas"),
            ({**base, "blocked": [[False, "R"]]}, "bloqueo"),
            ({**base, "conflicts": [["A"]]}, "dos elementos"),
            ({**base, "conflicts": [["A", {"id": "B"}]]}, "sesiones distintas"),
        ]
        for data, message in cases:
            with self.subTest(data=data), self.assertRaisesRegex(ValueError, message):
                Problem.from_dict(data)

    def test_optional_fields_default_to_full_availability(self):
        p = Problem.from_dict({"days": ["Lunes"], "periods": ["1", "2"], "rooms": ["R"],
                               "sessions": [{"id": "A", "title": "A", "teacher": "P", "group": "G",
                                             "rooms": ["R"]}]})
        self.assertEqual(p.domains(), (((0, "R"), (1, "R")),))
        self.assertFalse(p.sessions[0].preferred)

    def test_all_rooms_blocked_leaves_sessions_pending(self):
        p = problem([session("a"), session("b", room="S")],
                    blocked=[(slot, room) for slot in range(3) for room in "RST"])
        schedule = construct(p, 1)
        self.assertEqual(schedule, (None, None))
        for method in ("first", "annealing"):
            with self.subTest(method=method):
                result = optimize(p, schedule, method, 1, 50).export(p)
                self.assertEqual(result["score"]["pending"], 2)
                self.assertFalse(result["feasible"])

    def test_validator_rejects_unassigned_sessions(self):
        p = problem([session("a"), session("b")])
        self.assertFalse(validate_schedule(p, ((0, "R"), None)))
        self.assertTrue(validate_schedule(p, ((0, "R"), (1, "R"))))

    def test_seed_and_budget(self):
        raw = json.loads((Path(__file__).parents[1] / "web/demo.json").read_text())
        a, b = (compare(raw, 7, 350)["results"] for _ in range(2))
        for method, result in a.items():
            with self.subTest(method=method):
                self.assertEqual(result["schedule"], b[method]["schedule"])
                self.assertLessEqual(result["evaluations"], 350)
                self.assertEqual(result["trace"], b[method]["trace"])
                self.assertEqual(result["trace"][-1]["evaluations"], result["evaluations"])
                self.assertLessEqual((result["score"]["hard"], result["score"]["soft"]),
                                     (a["greedy"]["score"]["hard"], a["greedy"]["score"]["soft"]))


if __name__ == "__main__":
    unittest.main()
