"""Offline calibration intake. Only assignment metadata is expected for holdouts."""
import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
from io import StringIO
import json
from math import isfinite
from pathlib import Path

from . import core
from .policies import POLICY_IDS, HARDWARE_DESIGNS

TEMPLATES = Path(__file__).resolve().parents[2] / "research/v5/intake"
FIRST = {"released", "refused", "failed", "late", "missing"}
RECOVERY = {"none", "declined", "failed", "released", "late", "unknown"}
MEASURES = ("first_hours", "first_kg", "first_kwh", "first_peak_kw", "failure_hour",
            "delay_hours", "final_hours", "extra_kg", "extra_kwh", "extra_peak_kw",
            "reserve_effort")


def rows(raw, kind):
    header = (TEMPLATES / f"{kind}.csv").read_text().strip().split(",")
    reader = csv.DictReader(StringIO(raw.decode("utf-8-sig")), strict=True)
    if reader.fieldnames != header:
        raise ValueError(f"{kind}: expected exact template header")
    for item in reader:
        if None in item or any(v is None or not v.strip() or v != v.strip()
                               for v in item.values()):
            raise ValueError(f"{kind} row {reader.line_num}: missing or malformed field")
        yield item


def assignments(raw, split_by):
    if split_by not in ("site", "batch"):
        raise ValueError("choose site or batch before calibration")
    plan, partitions = {}, {}
    for r in rows(raw, "assignment"):
        key = r["opportunity"]
        if key in plan or "?" in r.values():
            raise ValueError("duplicate opportunity or incomplete assignment")
        if r["split"] not in ("calibration", "evaluation"):
            raise ValueError("invalid split")
        # Batch and common-cause block IDs are globally unique identifiers.
        for field in {"block", "batch", split_by}:
            prior = partitions.setdefault((field, r[field]), r["split"])
            if prior != r["split"]:
                raise ValueError(f"{field} crosses data splits")
        if r["hardware"] not in HARDWARE_DESIGNS or r["policy"] not in POLICY_IDS:
            raise ValueError("unknown hardware or policy")
        core.generation(int(r["slot"]))
        plan[key] = r
    if {r["split"] for r in plan.values()} != {"evaluation", "calibration"}:
        raise ValueError("both calibration and evaluation assignments required")
    return plan


def validate(r):
    if r["first"] not in FIRST or r["recovery"] not in RECOVERY:
        raise ValueError("unknown disposition")
    if r["truth"] not in {"good", "bad", "unknown"}:
        raise ValueError("unknown verification label")
    if r["truth"] != "unknown" and r["truth_source"] == "?":
        raise ValueError("label requires a truth source")
    if r["first"] == "released" and r["recovery"] != "none":
        raise ValueError("duplicate release path")
    for k in MEASURES:
        if r[k] != "?":
            x = float(r[k])
            if not isfinite(x) or x < 0:
                raise ValueError(f"invalid measurement {k}")
    if r["restored_cap"] not in ("?", "0", "2", "4", "8", "16"):
        raise ValueError("invalid restored capacity")
    if r["recovery"] != "released" and r["restored_cap"] not in ("0", "?"):
        raise ValueError("capacity without recovery release")
    if r["reserve_effort"] != "?" and float(r["reserve_effort"]) > 0 and (
            r["reserve_source"] == "?"):
        raise ValueError("reserve lacks a funding source")
    if r["failure_hour"] != "?" and r["first_hours"] != "?":
        delay = 0 if r["delay_hours"] == "?" else float(r["delay_hours"])
        if float(r["failure_hour"]) + delay > float(r["first_hours"]) + 1e-9:
            raise ValueError("triggering fault detected after first disposition")
    if r["first_hours"] != "?" and r["final_hours"] != "?" and (
            float(r["final_hours"]) < float(r["first_hours"])):
        raise ValueError("final observation precedes first disposition")
    for outcome, time in (("first", "first_hours"), ("recovery", "final_hours")):
        if r[outcome] == "released" and (r[time] == "?" or float(r[time]) > core.WINDOW_HOURS):
            raise ValueError("on-time release requires a time within the window")
        if r[outcome] == "late" and r[time] != "?" and float(r[time]) <= core.WINDOW_HOURS:
            raise ValueError("late disposition within the window")


def summarize(assignment, calibration, split_by):
    """Validate matched IDs and report descriptive counts without fitting a model."""
    plan = assignments(assignment, split_by)
    expected = {k for k, r in plan.items() if r["split"] == "calibration"}
    seen = set()
    groups = defaultdict(Counter)
    for r in rows(calibration, "calibration"):
        key = r["opportunity"]
        if key not in expected:
            raise ValueError("unassigned or holdout opportunity in calibration input")
        if key in seen:
            raise ValueError("duplicate calibration opportunity")
        seen.add(key)
        validate(r)
        p = plan[key]
        group = (p["site"], p["batch"], p["process"], p["hardware"],
                 p["policy"], core.generation(int(p["slot"])))
        c = groups[group]
        c["eligible"] += 1
        c["first_" + r["first"]] += 1
        c["recovery_" + r["recovery"]] += 1
        if r["first"] == "released" or r["recovery"] == "released":
            c["released_truth_" + r["truth"]] += 1
        for k in MEASURES:
            if r[k] == "?":
                c["unknown_" + k] += 1
        for unit, bound in (("kg", 100), ("kwh", 20000)):
            known = [float(r[k]) for k in ("first_"+unit, "extra_"+unit) if r[k] != "?"]
            if sum(known) > bound:
                c["over_" + unit] += 1
        if any(r[k] != "?" and float(r[k]) > 25 for k in ("first_peak_kw", "extra_peak_kw")):
            c["over_kw"] += 1
    if seen != expected:
        raise ValueError(f"{len(expected-seen)} missing calibration rows, record missing explicitly")
    strata = []
    for key, counts in sorted(groups.items()):
        n = counts["eligible"]
        successes = counts["first_released"]
        strata.append(dict(site=key[0], batch=key[1], process=key[2], hardware=key[3],
                           policy=key[4], generation=key[5], counts=dict(counts),
                           first_release_range=[successes/n, (successes+counts["first_missing"])/n]))
    return dict(status="descriptive_only", split_by=split_by,
                assignment_sha256=sha256(assignment).hexdigest(),
                calibration_sha256=sha256(calibration).hexdigest(),
                eligible=len(expected), held_out_assignments=len(plan)-len(expected), strata=strata)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assignment", type=Path)
    parser.add_argument("calibration", type=Path)
    parser.add_argument("--split-by", choices=["site", "batch"], required=True)
    args = parser.parse_args()
    try:
        audit = summarize(args.assignment.read_bytes(), args.calibration.read_bytes(), args.split_by)
    except (ValueError, OSError, csv.Error) as exc:
        parser.error(str(exc))
    print(json.dumps(audit, indent=2))
