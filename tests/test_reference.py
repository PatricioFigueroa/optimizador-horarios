import unittest

from benchmarks.reference import exact_solution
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
