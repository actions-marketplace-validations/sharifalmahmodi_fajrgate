#!/usr/bin/env python3
"""CI dawn-triage gate benchmark (0.6.0). Legacy measured live on 0.5.0
2026-12-27: `gate` invalid choice exit 2; Amman dust assess exit 0 both
calibrated (dust_state 0.9195) and --no-safety (0.7786). Fixed column
verified here via shipped CLI. Writes docs/ci-gate.json."""
import json, os, subprocess, sys
ROOT=os.path.join(os.path.dirname(os.path.abspath(__file__)),"..")
env={**os.environ,"PYTHONPATH":os.path.join(ROOT,"src")}
def run(*a):
    r=subprocess.run([sys.executable,"-m","fajrgate",*a],capture_output=True,text=True,env=env,cwd=ROOT)
    return r.returncode,(r.stdout+r.stderr).strip()
base="examples/ci-gate/baseline.json"; reg="examples/ci-gate/regressed.json"
out={"legacy_0.5.0":{"gate_exit":2,"assess_calibrated_exit":0,"assess_no_safety_exit":0,
 "dust_state_calibrated":0.9195,"dust_state_no_safety":0.7786},
 "fixed_0.6.0":{}}
for name,args in [("identical",["gate","--baseline",base,"--candidate",base]),
 ("regressed",["gate","--baseline",base,"--candidate",reg]),
 ("missing_file",["gate","--baseline",base,"--candidate","examples/ci-gate/nope.json"])]:
    code,text=run(*args); out["fixed_0.6.0"][name]={"exit":code,"output":text}
json.dump(out,open(os.path.join(ROOT,"docs/ci-gate.json"),"w"),indent=2)
print(json.dumps(out,indent=2))
