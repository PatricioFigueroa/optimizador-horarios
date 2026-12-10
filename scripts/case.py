"""Run a reproducible comparison from the terminal."""
import argparse
import json
from math import isfinite
from pathlib import Path

from web.engine import Problem, compare, score_schedule

DEMO = Path(__file__).resolve().parents[1] / "web" / "demo.json"


def read_inputs(instance, baseline):
    """Return the scenario and the exported solution. A solution's own scenario keeps the closures it was built with."""
    solution = json.loads(baseline.read_text(encoding="utf-8")) if baseline else None
    embedded = solution.get("scenario") if isinstance(solution, dict) else None
    if embedded is None:
        return json.loads((instance or DEMO).read_text(encoding="utf-8")), solution
    if instance:
        raise ValueError("La solución ya incluye su escenario: no indiques otro archivo de escenario.")
    return embedded, solution


def read_baseline(data, problem):
    rows = data.get("schedule") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        raise ValueError("El archivo de referencia debe contener la lista schedule exportada por la demo.")
    assignments = {}
    for row in rows:
        sid = row.get("session_id") if isinstance(row, dict) else None
        if not isinstance(sid, str) or sid in assignments:
            raise ValueError("Cada asignación de referencia debe tener un session_id único.")
        slot, room = row.get("block"), row.get("room")
        if slot is None and room is None and "block" in row and "room" in row:
            assignments[sid] = None
        elif type(slot) is int and isinstance(room, str):
            assignments[sid] = (slot, room)
        else:
            raise ValueError(f"Bloque o sala inválidos en la asignación de referencia {sid}.")
    if assignments.keys() != {session.id for session in problem.sessions}:
        raise ValueError("Las sesiones del horario de referencia deben coincidir con las del escenario.")
    return tuple(assignments[session.id] for session in problem.sessions)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("instance", nargs="?", type=Path)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--budget", type=int, default=3000)
    parser.add_argument("--block", nargs=2, metavar=("SLOT", "ROOM"))
    parser.add_argument("--preserve-existing", action="store_true",
                        help="Con CP-SAT, minimiza los cambios al horario previo al bloqueo.")
    parser.add_argument("--baseline", type=Path,
                        help="Solución JSON exportada por la demo; usa el escenario guardado en ella. "
                             "Si se omite, calcula el horario híbrido previo.")
    parser.add_argument("--allow-partial", action="store_true",
                        help="Conserva la mayor cantidad de sesiones posibles si falta capacidad.")
    parser.add_argument("--time-limit", type=float, default=5.0, help="Segundos máximos de búsqueda de CP-SAT.")
    args = parser.parse_args()
    if args.budget < 0:
        parser.error("El presupuesto debe ser no negativo.")
    if args.preserve_existing and not args.block:
        parser.error("--preserve-existing requiere --block.")
    if args.baseline and not args.preserve_existing:
        parser.error("--baseline requiere --preserve-existing.")
    if args.allow_partial and not args.preserve_existing:
        parser.error("--allow-partial requiere --preserve-existing.")
    if not isfinite(args.time_limit) or args.time_limit <= 0:
        parser.error("--time-limit debe ser positivo y finito.")
    try:
        data, solution = read_inputs(args.instance, args.baseline)
        initial = Problem.from_dict(data)
        if args.block:
            slot, room = args.block
            try:
                block = [int(slot), room]
            except ValueError:
                parser.error("SLOT debe ser un índice entero de bloque.")
            data = {**data, "blocked": [*data.get("blocked", []), block]}
        if args.preserve_existing:
            try:
                from benchmarks.reference import exact_solution
            except ModuleNotFoundError as error:
                if error.name != "ortools":
                    raise
                parser.error("Instala requirements-benchmark.txt para usar --preserve-existing.")
            from web.repair import optimize_guided

            problem = Problem.from_dict(data)
            schedule = (read_baseline(solution, initial) if args.baseline
                        else optimize_guided(initial, "híbrido", args.seed, args.budget).schedule)
            score = score_schedule(initial, schedule)
            if score.hard != score.pending:
                raise ValueError("El horario de referencia contiene asignaciones incompatibles con el escenario original.")
            report = {"block": block, "baseline": {"schedule": schedule, "feasible": score.hard == 0},
                      "replan": exact_solution(problem, args.time_limit, baseline=schedule,
                                               allow_partial=args.allow_partial)}
        else:
            report = compare(data, args.seed, args.budget)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
