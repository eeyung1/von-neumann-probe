"""Retained workshops, delayed commissioning and finite capacity deadlines."""
import argparse
from collections import defaultdict
from functools import lru_cache
import json
from math import comb, fsum, sqrt
from pathlib import Path

from benchmarks.__main__ import compare
from ..verify_evidence import require
from .accounting import schedule

RESULT = Path(__file__).with_name("stochastic.json")


def probabilities(*values):
    require(all(0 <= x <= 1 for x in values), "invalid probability")


def branching(retain, success, late=0.):
    """Uncapped binary production. Late additions survive their pending period."""
    probabilities(retain, success, late)
    mean = retain+success
    if retain == 1 or success == 1:
        extinction = 0.
    elif mean <= 1:
        extinction = 1.
    else:
        extinction = (1-retain)*(1-success)/(retain*success)
    immediate = retain+success*(1-late)
    root = (immediate+sqrt(immediate**2+4*success*late))/2
    return dict(mean_offspring=mean, lineage_extinction=extinction,
                active_growth_factor=root)


@lru_cache(maxsize=512)
def binomial(n, p):
    if p == 0 or p == 1:
        return ((n if p else 0, 1.),)
    return tuple((i, comb(n, i)*p**i*(1-p)**(n-i)) for i in range(n+1))


def additions(n, success, late, batch):
    # Commissioning success may be common to the whole generation.
    # Given success, timing is always independent across proposed lines.
    outcomes = ((0, 1-success), (n, success)) if batch else binomial(n, success)
    return [(k-j, j, p*q) for k, p in outcomes if p
            for j, q in binomial(k, late)]


def capacity(rows, seeds, *, retain=1., success=1., late=0., fatal=0., batch=False):
    """Probability of meeting every parent count through each row, no resampling."""
    probabilities(retain, success, late, fatal)
    require(type(seeds) is int and seeds >= 0, "invalid initial lines")
    states = {(seeds, 0): 1.} if seeds >= rows[0]["lanes"] else {}
    path = [fsum(states.values())]
    built = 0
    for row, following in zip(rows, rows[1:]):
        # Every two scheduled builds fund one attempt. Carry one spare
        # contribution forward if the cumulative number of builds is odd.
        proposals = (built+row["builds"])//2-built//2
        built += row["builds"]
        events = additions(proposals, success, late, batch)
        nxt = defaultdict(float)
        for (active, pending), weight in states.items():
            for kept, p in binomial(active, retain):
                for new, delayed, q in events:
                    available = kept+pending+new
                    if available >= following["lanes"]:
                        nxt[available, delayed] += weight*(1-fatal)*p*q
        states = nxt
        path.append(min(1., fsum(states.values())))
    return path


def study(binary):
    rows = schedule(binary)["generations"]
    initial = 1 if binary else 2
    cases = dict(independent={}, shared_batch=dict(batch=True),
                 retention_loss=dict(retain=.99),
                 occasional_delay=dict(late=.1),
                 combined=dict(retain=.99, late=.1, fatal=.001))
    results = {}
    for name, params in cases.items():
        args = dict(success=.99, **params)
        path = capacity(rows, initial, **args)
        for n in range(initial, 33):
            chance = capacity(rows, n, **args)[-1]
            if chance >= .95:
                break
        require(chance >= .95, "no seed count found within search range")
        results[name] = dict(parameters=args, initial_lines=initial, through_generation=path,
                             two_seed_probability=capacity(rows, 2, **args)[-1],
                             minimum_initial_lines_for_95=n, probability_at_minimum=chance)
    return results


def report():
    return dict(measured=False, binary=study(True), flexible=study(False),
                unrestricted_examples=dict(permanent=branching(1., .99),
                                           lossy=branching(.99, .99),
                                           delayed=branching(1., 1., 1.)),
                binary_single_seed_required_on_time=.95**(1/31))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    if parser.parse_args().check:
        compare(report(), json.loads(RESULT.read_text()))
        print("PASS  Retention, stochastic commissioning and capacity deadlines.")
    else:
        print(json.dumps(report(), indent=2, allow_nan=False))
