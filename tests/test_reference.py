import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from benchmarks.reference import exact_solution
from scripts.case import read_baseline, read_inputs
from web.engine import Problem


def graph_problem(n, slots):
    rooms = [f"R{i}" for i in range(n)]
    return Problem.from_dict({
        "days": ["Lunes"], "periods": [str(i + 1) for i in range(slots)], "rooms": rooms,
        "sessions": [{"id": str(i), "title": str(i), "teacher": str(i), "group": str(i),
                      "rooms": [rooms[i]], "preferred": [0]} for i in range(n)],
        "conflicts": [[str(i), str(j)] for i in range(n) for j in range(i)],
    })


class ExactReferenceTests(unittest.TestCase):
    def test_triangle_feasible_with_three_blocks(self):
        result = exact_solution(graph_problem(3, 3))
        self.assertEqual((result["status"], result["objective"]), ("OPTIMAL", 2))

    def test_triangle_infeasible_with_two_blocks(self):
        self.assertEqual(exact_solution(graph_problem(3, 2))["status"], "INFEASIBLE")

    def test_preserving_assignments_has_priority_over_preferences(self):
        p = Problem.from_dict({
            "days": ["Lunes"], "periods": ["1", "2", "3"], "rooms": ["R"],
            "sessions": [
                {"id": "A", "title": "A", "teacher": "P", "group": "G", "rooms": ["R"], "preferred": [1]},
                {"id": "B", "title": "B", "teacher": "P", "group": "G", "rooms": ["R"], "preferred": [2]},
            ],
            "blocked": [[0, "R"]],
        })
        previous = ((0, "R"), (1, "R"))
        optimum = exact_solution(p)
        preserved = exact_solution(p, baseline=previous)
        self.assertEqual((optimum["status"], optimum["objective"]), ("OPTIMAL", 0))
        self.assertEqual((preserved["status"], preserved["moved"], preserved["objective"]), ("OPTIMAL", 1, 2))
        self.assertEqual(preserved["schedule"], ((2, "R"), (1, "R")))

    def test_filling_a_previously_pending_session_does_not_count_as_a_move(self):
        p = graph_problem(3, 3)
        result = exact_solution(p, baseline=((0, "R0"), None, (2, "R2")))
        self.assertEqual((result["status"], result["moved"]), ("OPTIMAL", 0))
        self.assertEqual(result["schedule"][1], (1, "R1"))

    def test_infeasible_replan_has_no_movement_count(self):
        p = graph_problem(3, 2)
        result = exact_solution(p, baseline=((0, "R0"), None, (1, "R2")))
        self.assertEqual((result["status"], result["moved"]), ("INFEASIBLE", None))

    def test_partial_replan_minimizes_pending_before_movement(self):
        p = graph_problem(3, 2)
        result = exact_solution(p, baseline=((0, "R0"), None, None), allow_partial=True)
        self.assertEqual((result["status"], result["pending"], result["moved"]), ("OPTIMAL", 1, 0))
        self.assertEqual(result["schedule"][0], (0, "R0"))

    def test_partial_replan_fills_every_session_when_possible(self):
        p = Problem.from_dict({
            "days": ["Lunes"], "periods": ["1", "2"], "rooms": ["R"],
            "sessions": [
                {"id": "A", "title": "A", "teacher": "P", "group": "G", "rooms": ["R"]},
                {"id": "B", "title": "B", "teacher": "P", "group": "G", "rooms": ["R"], "allowed": [0]},
            ],
        })
        result = exact_solution(p, baseline=((0, "R"), None), allow_partial=True)
        self.assertEqual((result["status"], result["pending"], result["moved"]), ("OPTIMAL", 0, 1))
        self.assertEqual(result["schedule"], ((1, "R"), (0, "R")))

    def test_baseline_matches_sessions_by_id(self):
        p = graph_problem(2, 2)
        placed = {"session_id": "0", "block": 0, "room": "R0"}
        pending = {"session_id": "1", "block": None, "room": None}
        self.assertEqual(read_baseline({"schedule": [pending, placed]}, p), ((0, "R0"), None))
        with self.assertRaisesRegex(ValueError, "deben coincidir"):
            read_baseline({"schedule": [pending]}, p)

    def test_exported_solution_supplies_its_own_scenario(self):
        embedded = {"days": ["Lunes"], "blocked": [[0, "R0"]]}
        with TemporaryDirectory() as directory:
            solution, other = Path(directory) / "solucion.json", Path(directory) / "escenario.json"
            other.write_text(json.dumps({"days": ["Martes"]}), encoding="utf-8")
            solution.write_text(json.dumps({"scenario": embedded, "schedule": []}), encoding="utf-8")
            self.assertEqual(read_inputs(None, solution)[0], embedded)
            with self.assertRaisesRegex(ValueError, "ya incluye su escenario"):
                read_inputs(other, solution)
            solution.write_text(json.dumps({"schedule": []}), encoding="utf-8")
            self.assertEqual(read_inputs(other, solution)[0], {"days": ["Martes"]})
