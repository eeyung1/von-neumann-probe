"""Print or verify the reproducible exploratory study."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json

from benchmarks.__main__ import compare
from .study import RESULTS, run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "check"))
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    if args.workers == 1:
        result = run()
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            result = run(pool.map)
    if args.action == "check":
        compare(result, json.loads(RESULTS.read_text()))
        print("PASS  Phase 11 stochastic workshop missions and original control reproduced.")
    else:
        print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
