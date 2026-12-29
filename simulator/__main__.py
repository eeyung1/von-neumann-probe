"""Run the study with a versioned JSON configuration."""
import argparse
import json
import sys
from pathlib import Path
from math import isfinite
from . import faults, recovery, tree

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "configs/reference.json"


def validate(c):
    known = {"seed", "tree_trials", "importance_samples", "calibration_runs",
             "component_fault", "copy_probabilities", "outage_per_generation", "stress_cases"}
    if not isinstance(c, dict) or set(c) != known:
        raise ValueError("Expected the fields in configs/reference.json")
    if type(c["seed"]) is not int:
        raise ValueError("Use an integer seed")
    for k in ("tree_trials", "importance_samples", "calibration_runs"):
        if type(c[k]) is not int or c[k] < 2:
            raise ValueError(f"{k} must be an integer of at least two")
    def probability(x):
        return type(x) in (int, float) and isfinite(x) and 0 <= x <= 1
    rhos = c["copy_probabilities"]
    if not isinstance(rhos, list) or not rhos or not all(map(probability, rhos)):
        raise ValueError("Supply a nonempty list of copy probabilities")
    p = c["component_fault"]
    if not probability(p) or not 1e-6 <= p <= .5 or not probability(c["outage_per_generation"]):
        raise ValueError("Check outage and fault probabilities (fault range 0.000001 to 0.5)")
    cases = c["stress_cases"]
    if (not isinstance(cases, dict) or set(cases) != set(recovery.STRATA)
            or any(type(n) is not int or n < 1 for n in cases.values())):
        raise ValueError("Supply positive counts for each stress stratum")


def run(c):
    validate(c)
    p, rhos = c["component_fault"], c["copy_probabilities"]
    n, runs, seed = c["importance_samples"], c["calibration_runs"], c["seed"]
    estimates = faults.sample(p, rhos, n, seed)
    repeated = faults.calibration(p, rhos, n, runs, seed)
    return {
        "inputs": c,
        "missions": {k: tree.mission(v, c["outage_per_generation"])
                     for k, v in tree.PROFILES.items()},
        "hybrid_mc": tree.hybrid_mc(c["tree_trials"], seed),
        "faults": [dict(**faults.enumerate_model(p, r), sample=s, calibration=t)
                   for r, s, t in zip(rhos, estimates, repeated)],
        "architectures": {k: recovery.budget(v) for k, v in recovery.MASSES.items()},
        "stress_controls": recovery.stress(c["stress_cases"], p, seed),
        "iid_split_test": {str(k): recovery.split_tail(k) for k in (40, 41)}
    }


def report(d):
    h = d["missions"]["hybrid"]
    print("V4  |  six generations  |  simulation only")
    print(f"Hybrid P(K >= 50), no outages    {h['at_least_50']:.6%}")
    print(f"Independent count simulation    {d['hybrid_mc']['estimate']:.6%}")
    print(f"Conditional defect bound result {h['conditional_lower']:.6%}")
    print(f"Marginal defect bound result    {h['unconditional_lower']:.6%}")
    print("rho          exact both     weighted      rel. bias     CI coverage")
    for row in d["faults"]:
        t = row["calibration"]
        print(f"{row['rho']:<10g} {row['both']:.6e}   {row['sample']['estimate']:.6e}"
              f"    {t['relative_bias']:+.5%}     {t['coverage']:.2%}")
    for k, b in d["architectures"].items():
        print(f"{k}    {b['mass_kg']:5.2f} kg   {b['cycles']} cycles   "
              f"{b['remaining_kwh']:6.2f} kWh / {b['remaining_hours']:5.1f} h left")
    print("Stress controls exercise decisions only. Hardware yield remains unknown.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=CONFIG)
    parser.add_argument("--quick", action="store_true", help="smaller illustrative run")
    parser.add_argument("--json", action="store_true", help="write JSON to standard output")
    args = parser.parse_args()
    if sys.version_info < (3, 12):
        parser.error("Use Python 3.12+ for random.binomialvariate")
    try:
        config = json.loads(args.config.read_text(encoding="utf-8"))
        validate(config)
        if args.quick:
            for k, limit in (("tree_trials", 10000), ("importance_samples", 5000), ("calibration_runs", 100)):
                config[k] = min(config[k], limit)
        data = run(config)
    except (ValueError, OSError) as e:
        parser.error(str(e))
    if args.json:
        print(json.dumps(data, indent=2, sort_keys=True, allow_nan=False))
    else:
        report(data)


if __name__ == "__main__":
    main()
