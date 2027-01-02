"""Accounting audit only: does not certify physical isolation."""
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from simulator.v6.phase8.emergency import provision, E
from simulator.v6.design import LIMIT_KG, LIMIT_KWH, LIMIT_KW

def main():
    _, base = provision(2)
    mass = base["kg"] + .05
    assert mass <= LIMIT_KG + 1e-9
    assert base["kwh"] <= LIMIT_KWH
    assert 2*E["startup_kw"] <= LIMIT_KW
    print(json.dumps(dict(reservation=base, isolated_mass_kg=mass,
        remaining_energy_kwh=LIMIT_KWH-base["kwh"],
        combined_startup_kw=2*E["startup_kw"],
        isolation_energy_allowance_kwh=LIMIT_KWH-base["kwh"],
        physical_calibration=False),indent=2))
if __name__=="__main__":
    main()
