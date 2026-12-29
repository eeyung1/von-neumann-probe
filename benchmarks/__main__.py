"""Recompute, then compare the complete study without overwriting the baseline."""
import json
from math import isclose
from pathlib import Path

from simulator.__main__ import CONFIG, report, run


def compare(got, expected, path="result"):
    if type(got) is not type(expected):
        raise ValueError(f"{path} has changed type")
    if isinstance(got, dict):
        if got.keys() != expected.keys():
            raise ValueError(f"{path} fields changed")
        for k in expected:
            compare(got[k], expected[k], f"{path}.{k}")
    elif isinstance(got, list):
        if len(got) != len(expected):
            raise ValueError(f"{path} length changed")
        for i, item in enumerate(expected):
            compare(got[i], item, f"{path}[{i}]")
    elif isinstance(got, float):
        if not isclose(got, expected, rel_tol=1e-10, abs_tol=1e-16):
            raise ValueError(f"{path} expected {expected}, got {got}")
    elif got != expected:
        raise ValueError(f"{path} expected {expected}, got {got}")


if __name__ == "__main__":
    data = run(json.loads(CONFIG.read_text(encoding="utf-8")))
    report(data)
    path = Path(__file__).with_name("reference.json")
    try:
        compare(data, json.loads(path.read_text(encoding="utf-8")))
    except ValueError as exc:
        raise SystemExit(f"Reference mismatch. {exc}") from exc
    print("PASS  All reference fields reproduced.")
