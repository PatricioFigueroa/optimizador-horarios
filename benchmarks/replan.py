"""Measure the disruption caused by blocking each occupied room in the demo scenarios."""
import json
from collections import Counter
from pathlib import Path
from statistics import mean

from benchmarks.reference import exact_solution
from web.engine import Problem
from web.repair import optimize_guided

DEMO_DIR = Path(__file__).resolve().parents[1] / "web"


def compare_closures(data, seed=7, budget=3000, time_limit=1):
    initial = Problem.from_dict(data)
    baseline = optimize_guided(initial, "híbrido", seed, budget).schedule
    statuses = Counter()
    pairs = []
    for block in sorted(position for position in baseline if position is not None):
        problem = Problem.from_dict({**data, "blocked": [*data.get("blocked", []), block]})
        fresh = optimize_guided(problem, "híbrido", seed, budget)
        stable = exact_solution(problem, time_limit, baseline=baseline)
        statuses[stable["status"]] += 1
        if fresh.score.hard or stable["schedule"] is None:
            continue
        fresh_moved = sum(old is not None and old != new for old, new in zip(baseline, fresh.schedule))
        first = fresh_moved, fresh.score.soft
        second = stable["moved"], stable["objective"]
        if stable["status"] == "OPTIMAL" and second > first:
            raise RuntimeError(f"La replanificación contradice el óptimo certificado para {block}.")
        pairs.append((first, second))
    return {
        "closures": sum(statuses.values()),
        "status": dict(statuses),
        "paired": len(pairs),
        "means": {name: {"moved": mean(pair[i][0] for pair in pairs), "soft": mean(pair[i][1] for pair in pairs)}
                  for i, name in enumerate(("hybrid", "cp_sat"))} if pairs else {},
    }


def main():
    results = {}
    for name in ("demo", "demo-saturated"):
        data = json.loads((DEMO_DIR / f"{name}.json").read_text(encoding="utf-8"))
        results[name] = compare_closures(data)
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
