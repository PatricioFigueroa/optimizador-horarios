"""Paired benchmark on synthetic problems with known planted schedules."""
import argparse
import csv
import json
from pathlib import Path
from random import Random
from statistics import mean

from benchmarks.reference import exact_solution
from web.engine import Problem, compare, validate_schedule

ROOT = Path(__file__).resolve().parents[1]
METHOD_LABELS = {"greedy": "Constructivo", "first": "Primera mejora", "annealing": "Recocido simulado"}
SIZES = {"pequeña": 12, "mediana": 24, "saturada": 36}


def instance(family, seed):
    rng = Random(7219 + seed)
    slots = [0, 1, 2, 3, 5, 6, 7, 8, 10, 11, 12, 13]
    teams = ["A", "B", "C", "D", "E", "F"]
    rooms = ["Laboratorio", "Multiuso", "Biblioteca"]
    placed = [(slot, room) for slot in slots for room in rooms]
    rng.shuffle(placed)
    sessions, planted = [], []
    for i, (slot, room) in enumerate(placed[:SIZES[family]]):
        room_index = rooms.index(room)
        width = 3 if family == "saturada" else 6
        pool = [s for s in slots if s != slot]
        allowed = sorted([slot, *rng.sample(pool, width - 1)])
        preferred = rng.sample(allowed, 2)
        sessions.append({"id": f"s{i}", "title": f"Taller {i + 1}",
                         "teacher": teams[(slot + room_index) % len(teams)],
                         "group": teams[(2 * slot + room_index) % len(teams)], "rooms": [room],
                         "allowed": allowed, "preferred": preferred})
        planted.append((slot, room))
    edges = [(sessions[i]["id"], sessions[j]["id"]) for i in range(len(sessions))
             for j in range(i) if planted[i][0] != planted[j][0] and rng.random() < 0.035]
    data = {"days": ["Lunes", "Martes", "Miércoles"], "periods": ["1", "2", "3", "4", "5"],
            "rooms": rooms, "sessions": sessions, "conflicts": edges}
    if not validate_schedule(Problem.from_dict(data), tuple(planted)):
        raise RuntimeError("La instancia generada debe tener una solución factible.")
    return data


def mean_or_dash(values):
    return f"{mean(values):.2f}" if values else "—"


def run(trials, budget, output):
    rows = []
    scenarios = [(family, seed, instance(family, seed)) for family in SIZES for seed in range(trials)]
    demo = json.loads((ROOT / "web/demo.json").read_text(encoding="utf-8"))
    scenarios.append(("demo", 7, demo))
    scenarios.append(("demo con bloqueo", 7, {**demo, "blocked": [[7, "Laboratorio"]]}))
    for family, seed, data in scenarios:
        problem = Problem.from_dict(data)
        reference = (exact_solution(problem) if family not in {"mediana", "saturada"}
                     else {"status": "", "objective": None})
        for method, result in compare(data, seed, budget, include_hybrid=False)["results"].items():
            score = result["score"]
            optimum = reference["objective"] if reference["status"] == "OPTIMAL" else None
            gap = score["soft"] - optimum if result["feasible"] and optimum is not None else None
            if gap is not None and gap < 0:
                raise RuntimeError("La heurística no puede mejorar un óptimo certificado.")
            rows.append({"instance": family, "seed": seed, "sessions": len(problem.sessions),
                         "method": method, "budget": budget, "evaluations": result["evaluations"],
                         "feasible": result["feasible"], "hard_cost": score["hard"],
                         "soft_cost": score["soft"], "gaps": score["gaps"],
                         "preferences": score["preferences"], "total_ms": result["total_ms"],
                         "first_feasible_ms": result["first_feasible_ms"], "cp_sat": reference["status"],
                         "optimum": optimum, "gap": gap})
    output.mkdir(parents=True, exist_ok=True)
    with (output / "results.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    markdown = ["# Resultados del benchmark", "",
                f"{trials} semillas por familia y {budget:,} evaluaciones como máximo por búsqueda.",
                "Las instancias se generan con un horario factible conocido. Ambas búsquedas comparten",
                "el horario inicial. Los tiempos incluyen la construcción y dependen de la máquina.",
                "El costo blando se promedia solo entre horarios factibles. Para comparar calidad en",
                "las mismas instancias, la última columna usa únicamente los casos donde los tres métodos",
                "encontraron un horario factible. Una brecha de 0 indica que se igualó el óptimo de CP-SAT.",
                "", "| Instancia | Método | Factibles | Costo blando medio | Primer factible (ms) | Brecha media | Costo en casos comunes |",
                "| --- | --- | ---: | ---: | ---: | ---: | ---: |"]
    for family in (*SIZES, "demo", "demo con bloqueo"):
        common = [seed for seed in sorted({row["seed"] for row in rows if row["instance"] == family}) if sum(
            row["instance"] == family and row["seed"] == seed and row["feasible"] for row in rows
        ) == len(METHOD_LABELS)]
        for method, label in METHOD_LABELS.items():
            selected = [row for row in rows if row["instance"] == family and row["method"] == method]
            feasible = [row for row in selected if row["feasible"]]
            soft = mean_or_dash([row["soft_cost"] for row in feasible])
            ms = mean_or_dash([row["first_feasible_ms"] for row in feasible])
            gap = mean_or_dash([row["gap"] for row in feasible if row["gap"] is not None])
            comparison = mean_or_dash([row["soft_cost"] for row in feasible if row["seed"] in common])
            markdown.append(f"| {family} | {label} | {len(feasible)}/{len(selected)} | {soft} | {ms} | {gap} | {comparison} |")
    difference = next((row for row in rows if row["method"] == "first" and not row["feasible"] and any(
        other["instance"] == row["instance"] and other["seed"] == row["seed"]
        and other["method"] == "annealing" and other["feasible"] for other in rows)), None)
    if difference:
        markdown += ["", f"En la instancia {difference['instance']} (semilla {difference['seed']}), "
                     "el recocido encontró un horario factible y primera mejora se detuvo con "
                     f"{difference['hard_cost']} infracción pendiente." if difference["hard_cost"] == 1
                     else f"Primera mejora conservó {difference['hard_cost']} infracciones en la instancia {difference['instance']} (semilla {difference['seed']})."]
    (output / "results.md").write_text("\n".join(markdown) + "\n", encoding="utf-8")
    print("\n".join(markdown))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--trials", type=int, default=12)
    parser.add_argument("--budget", type=int, default=3000)
    parser.add_argument("--output", type=Path, default=ROOT / "benchmarks")
    args = parser.parse_args()
    if args.trials <= 0 or args.budget < 0:
        parser.error("Usa al menos una instancia y un presupuesto no negativo.")
    run(args.trials, args.budget, args.output)
