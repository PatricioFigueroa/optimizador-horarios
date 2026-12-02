"""Run a reproducible comparison from the terminal."""
import argparse
import json
from pathlib import Path

from web.engine import compare

DEMO = Path(__file__).resolve().parents[1] / "web" / "demo.json"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("instance", nargs="?", type=Path, default=DEMO)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--budget", type=int, default=3000)
    parser.add_argument("--block", nargs=2, metavar=("SLOT", "ROOM"))
    args = parser.parse_args()
    if args.budget < 0:
        parser.error("El presupuesto debe ser no negativo.")
    data = json.loads(args.instance.read_text(encoding="utf-8"))
    if args.block:
        slot, room = args.block
        try:
            data.setdefault("blocked", []).append([int(slot), room])
        except ValueError:
            parser.error("SLOT debe ser un índice entero de bloque.")
    print(json.dumps(compare(data, args.seed, args.budget), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
