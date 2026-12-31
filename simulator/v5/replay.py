"""Verify the published synthetic run and the failure challenges, offline."""
import argparse
import json
import platform

from benchmarks.__main__ import compare
from . import challenges, paired
from .mission import Case, Failure, Mission

RESULTS = challenges.ROOT / "research/v5/results"


def trace_excerpt():
    r = Mission("P6", "C", Case(name="transfer", failures={4: Failure()})).run()
    r["events"] = [e for e in r["events"] if e["slot"] == 4]
    r["truth"] = [e for e in r["truth"] if e["slot"] == 4]
    return r


def run(workers):
    print("Python", platform.python_version())
    for key, value in (("challenges", challenges.report()), ("transfer", trace_excerpt())):
        expected = json.loads((RESULTS / f"{key}.json").read_text())
        compare(json.loads(json.dumps(value, default=str)), expected)
        print("PASS", key)
    expected = json.loads((RESULTS / "paired.json").read_text())
    compare(paired.benchmark(workers=workers), expected)
    print("PASS paired development scenario, 21 cells")
    print("Confirmatory study unresolved. No evaluation draws used.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=1)
    run(parser.parse_args().workers)
