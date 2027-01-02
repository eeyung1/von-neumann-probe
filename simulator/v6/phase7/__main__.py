"""Emit a manifest, evaluate a frozen policy or reproduce the saved report."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json

from benchmarks.__main__ import compare
from .study import REFERENCE, freeze, run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["freeze", "validate", "check"])
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    if args.action == "freeze":
        result = freeze()
    elif args.workers == 1:
        result = run()
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            result = run(pool.map)
    if args.action == "check":
        compare(result, json.loads(REFERENCE.read_text()))
        print("PASS  Phase 7 direct and continuous stress checks reproduced.")
    else:
        print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
