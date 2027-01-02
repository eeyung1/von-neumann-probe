"""Print a selection or confirmation report, or replay both frozen references."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json

from benchmarks.__main__ import compare
from .study import LOCK, RESULTS, select, validate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("select", "validate", "check"))
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()

    def run(execute):
        if args.action == "select":
            return select(execute)
        lock = json.loads(LOCK.read_text())
        if args.action == "validate":
            return validate(lock, execute)
        compare(select(execute), lock)
        compare(validate(lock, execute), json.loads(RESULTS.read_text()))
        print("PASS  Phase 8 selection, direct trials and continuous stress results reproduced.")

    if args.workers == 1:
        result = run(map)
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            result = run(pool.map)
    if result is not None:
        print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
