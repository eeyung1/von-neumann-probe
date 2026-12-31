"""Print a fresh run or check the full reference without modifying it."""
import argparse
import json

from benchmarks.__main__ import compare
from .design import ROOT
from .study import run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare to pilot.json")
    args = parser.parse_args()
    result = run()
    if args.check:
        compare(result, json.loads((ROOT / "pilot.json").read_text()))
        print("PASS  V6 pilot reproduced.")
    else:
        print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
