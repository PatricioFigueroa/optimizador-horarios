"""Benchmark the original methods and the new strategies under a shared work limit."""
import argparse
import csv
from pathlib import Path
from random import Random
from statistics import mean, median
from time import perf_counter

from benchmarks.reference import exact_solution
from benchmarks.run import ROOT, SIZES, instance
from web.engine import Problem, construct, optimize, validate_schedule
from web.guided import GREEDIES, construct_guided
from web.repair import METHODS, optimize_guided

FAMILIES = {**SIZES, "mixta": 48}
VARIANTS = (
    "constructivo original", "primera mejora", "recocido original", "recocido con reinicios",
    *GREEDIES, *METHODS,
)


def mixed_instance(seed):
    """Plant a valid solution before adding alternatives and room outages."""
    rng = Random(32081 + seed)
    slots = [0, 2, 3, 6, 8, 9, 12, 13, 15, 18, 20, 22]
    alternatives = [1, 7, 14, 19]
    rooms = ["Laboratorio A", "Laboratorio B", "Sala multiuso", "Biblioteca"]
    closed = [(slot, room) for slot in alternatives for room in rng.sample(rooms, 2)]
    placements = [(slot, room_id) for slot in slots for room_id in range(len(rooms))]
    rng.shuffle(placements)
    sessions, planted = [], []
    for i, (slot, room_id) in enumerate(placements):
        allowed = sorted([slot, *rng.sample([x for x in slots + alternatives if x != slot], 2 + i % 2)])
        compatible = [rooms[room_id]]
        if i % 3 == 0:
            compatible.append(rng.choice([room for room in rooms if room != rooms[room_id]]))
        sessions.append({"id": f"m{i}", "title": f"Taller {i + 1}",
                         "teacher": str((slot + room_id) % 8), "group": str((slot * 2 + room_id) % 9),
                         "rooms": compatible, "allowed": allowed,
                         "preferred": rng.sample(allowed, 1 + i % 2)})
        planted.append((slot, rooms[room_id]))
    edges = [(sessions[i]["id"], sessions[j]["id"]) for i in range(len(sessions))
             for j in range(i) if planted[i][0] != planted[j][0] and rng.random() < 0.045]
    data = {"days": ["Lunes", "Martes", "Miércoles", "Jueves"],
            "periods": ["1", "2", "3", "4", "5", "6"],
            "rooms": rooms, "sessions": sessions, "conflicts": edges, "blocked": closed}
    if not validate_schedule(Problem.from_dict(data), tuple(planted)):
        raise RuntimeError("No se preservó la solución usada para generar la instancia mixta.")
    return data


def original(problem, variant, seed, budget):
    started = perf_counter()
    construction = sum(len(domain) + 1 for domain in problem.domains())
    visited = 0
    first_feasible_ms = None
    best = None
    runs = 4 if variant == "recocido con reinicios" else 1
    choices = {"constructivo original": "greedy", "primera mejora": "first"}
    for restart in range(runs):
        chunk = (budget - visited) // (runs - restart)
        if chunk < construction:
            break
        run_seed = seed if not restart else seed + 737 * restart
        initial = construct(problem, run_seed)
        elapsed_before = (perf_counter() - started) * 1000
        result = optimize(problem, initial, choices.get(variant, "annealing"), run_seed, chunk - construction)
        visited += construction + result.evaluations
        if result.first_feasible_ms is not None and first_feasible_ms is None:
            first_feasible_ms = elapsed_before + result.first_feasible_ms
        if best is None or (result.score.hard, result.score.soft) < (best.score.hard, best.score.soft):
            best = result
    if best is None:
        best = optimize(problem, (None,) * len(problem.sessions), "greedy", seed, 0)
    best.evaluations = visited
    best.elapsed_ms = (perf_counter() - started) * 1000
    best.first_feasible_ms = first_feasible_ms
    return best


def evaluate(families, start, trials, budget, references):
    for family in families:
        for offset in range(trials):
            seed = start + offset
            data = mixed_instance(seed) if family == "mixta" else instance(family, seed)
            problem = Problem.from_dict(data)
            reference = (exact_solution(problem, time_limit=2) if offset < references
                         else {"status": "", "objective": None})
            optimal = reference["objective"] if reference["status"] == "OPTIMAL" else None
            for variant in VARIANTS:
                if variant in GREEDIES:
                    result = construct_guided(problem, variant, seed, budget)
                elif variant in METHODS:
                    result = optimize_guided(problem, variant, seed, budget)
                else:
                    result = original(problem, variant, seed, budget)
                verified = result.export(problem)["feasible"]
                if result.evaluations > budget or (verified and optimal is not None and result.score.soft < optimal):
                    raise RuntimeError("La ejecución excedió el presupuesto o contradijo el óptimo verificado.")
                yield {"family": family, "sessions": len(problem.sessions), "seed": seed, "variant": variant,
                       "budget": budget, "attempts": result.evaluations, "feasible": verified,
                       "hard": result.score.hard, "soft": result.score.soft, "gaps": result.score.gaps,
                       "preferences": result.score.preferences, "ms": round(result.elapsed_ms, 3),
                       "first_feasible_ms": (round(result.first_feasible_ms, 3)
                                             if result.first_feasible_ms is not None else None),
                       "cp_sat": reference["status"], "optimum": optimal,
                       "gap": result.score.soft - optimal if verified and optimal is not None else None}


def summary(rows, start, trials, budget):
    out = [
        "# Comparación de estrategias para horarios escolares",
        "",
        f"Semillas {start}–{start + trials - 1}. Hasta {budget:,} intentos por ejecución.",
        "",
        "Las instancias medianas y saturadas usan el generador original. La familia mixta",
        "tiene 48 sesiones, salas alternativas e indisponibilidades. Cada caso fue generado",
        "a partir de un horario factible, que los algoritmos no reciben.",
        "",
        "El presupuesto cuenta evaluaciones del objetivo de los métodos originales y",
        "asignaciones tentativas de los guiados. Incluye la construcción y los reinicios.",
        "Estas operaciones tienen costos diferentes. Los tiempos incluyen preparación",
        "y búsqueda y se muestran en milisegundos de la máquina de prueba.",
        "",
        "CP-SAT comprueba una muestra de casos con 2 s por instancia. La brecha se calcula",
        "solamente cuando certifica el óptimo y el método obtiene un horario factible.",
        "",
        "| Familia | Método | Factibles | Infracciones medias | Costo factible medio | Tiempo mediano (ms) | Mediana primer factible (ms) | Brecha media al óptimo |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for family in dict.fromkeys(row["family"] for row in rows):
        selected = [row for row in rows if row["family"] == family]
        for variant in VARIANTS:
            runs = [row for row in selected if row["variant"] == variant]
            successes = [row for row in runs if row["feasible"]]
            gaps = [row["gap"] for row in successes if row["gap"] is not None]
            soft = f"{mean(row['soft'] for row in successes):.2f}" if successes else "—"
            first = f"{median(row['first_feasible_ms'] for row in successes):.2f}" if successes else "—"
            gap = f"{mean(gaps):.2f} (n={len(gaps)})" if gaps else "—"
            out.append(f"| {family} | {variant} | {len(successes)}/{len(runs)} | "
                       f"{mean(row['hard'] for row in runs):.2f} | {soft} | "
                       f"{median(row['ms'] for row in runs):.2f} | {first} | {gap} |")
    out += ["", "## Comparaciones sobre las mismas instancias", "",
            "La diferencia de costo es el costo del híbrido menos el de la referencia.",
            "Cada media usa solo instancias que ambos métodos resolvieron.", "",
            "| Familia | Referencia | Casos comunes | Diferencia media de costo | Mejor / igual / peor |",
            "| --- | --- | ---: | ---: | ---: |"]
    for family in dict.fromkeys(row["family"] for row in rows):
        selected = [row for row in rows if row["family"] == family and row["feasible"]]
        hybrid = {row["seed"]: row["soft"] for row in selected if row["variant"] == "híbrido"}
        for name in ("primera mejora", "recocido original", "recocido con reinicios", "retroceso"):
            deltas = [hybrid[row["seed"]] - row["soft"] for row in selected
                      if row["variant"] == name and row["seed"] in hybrid]
            if deltas:
                outcomes = " / ".join(str(sum(test(delta) for delta in deltas))
                                      for test in (lambda n: n < 0, lambda n: n == 0, lambda n: n > 0))
                out.append(f"| {family} | {name} | {len(deltas)} | {mean(deltas):+.2f} | {outcomes} |")
    return "\n".join(out) + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed-start", type=int, default=100)
    parser.add_argument("--trials", type=int, default=24)
    parser.add_argument("--budget", type=int, default=3000)
    parser.add_argument("--references", type=int, default=4)
    parser.add_argument("--families", nargs="+", choices=FAMILIES, default=list(FAMILIES))
    parser.add_argument("--output", type=Path, default=ROOT / "benchmarks")
    args = parser.parse_args()
    if args.trials <= 0 or args.budget < 0 or args.references < 0:
        parser.error("Usa una cantidad positiva de instancias y presupuestos no negativos.")
    rows = list(evaluate(args.families, args.seed_start, args.trials, args.budget, args.references))
    args.output.mkdir(parents=True, exist_ok=True)
    with (args.output / "search_results.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    report = summary(rows, args.seed_start, args.trials, args.budget)
    (args.output / "search_results.md").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
