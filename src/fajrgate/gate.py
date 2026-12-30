"""CI dawn-triage gate (0.6.0; gate-arming contract 0.7.0): baseline vs candidate scenario.

`assess --fail-on-action` cannot see a *config* regression: dropping the
calibrated MAFRAQ safety odds (kappa 5.196 -> 1, --no-safety) on the real
Amman dust day cuts the dust state probability 0.9195 -> 0.7786 while
assess still exits 0 (measured on 0.5.0, where `gate` was an invalid
choice). The gate assesses both scenarios on the identical forecast,
place, date and activity and fails by name when protection weakens or
the action / dust state regresses beyond thresholds.
"""
from __future__ import annotations
import json, math
from .features import DuplicateJsonKeyError, InputContractError, loads_json_strict
from .model import load_model, predict_causes
from .triage import COSTS, mafraq_decide

_KEYS={"place","date","activity","input","safety_odds","no_safety"}
_RANK={"school":{"normal":0,"delay_2h":1,"remote_day":2},
"road":{"normal":0,"slow_convoy":1,"hold_travel":2},
"outdoor_work":{"normal":0,"respirators":1,"stop_outdoor":2}}

def load_scenario(path):
    try:
        with open(path,encoding="utf-8") as fh: data=loads_json_strict(fh.read())
    except DuplicateJsonKeyError as e: raise InputContractError(f"scenario {path}: {e}") from None
    except FileNotFoundError: raise InputContractError(f"scenario file not found: {path}") from None
    except json.JSONDecodeError as e: raise InputContractError(f"scenario {path}: invalid JSON ({e})") from None
    except OSError as e: raise InputContractError(f"scenario {path}: cannot read ({e.strerror or e})") from None
    if not isinstance(data,dict) or set(data)-_KEYS:
        raise InputContractError(f"scenario {path}: expected object with only {sorted(_KEYS)}")
    if "input" not in data or not isinstance(data["input"],dict):
        raise InputContractError(f"scenario {path}: 'input' forecast object is required")
    sc={"place":"Place","date":"","activity":"school","safety_odds":None,"no_safety":False,**data}
    if not isinstance(sc["place"],str) or not sc["place"].strip():
        raise InputContractError(f"scenario {path}: place must be a non-empty string")
    if not isinstance(sc["date"],str):
        raise InputContractError(f"scenario {path}: date must be a string")
    if sc["activity"] not in COSTS:
        raise InputContractError(f"scenario {path}: unknown activity {sc['activity']!r} (known: {sorted(COSTS)})")
    if not isinstance(sc["no_safety"],bool):
        raise InputContractError(f"scenario {path}: no_safety must be true/false")
    if sc["no_safety"] and sc["safety_odds"] is not None:
        raise InputContractError(f"scenario {path}: safety_odds and no_safety conflict; pass only one")
    if sc["safety_odds"] is not None:
        v=sc["safety_odds"]
        if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or v<1:
            raise InputContractError(f"scenario {path}: safety_odds={v!r} must be a finite number >= 1")
        sc["safety_odds"]=float(v)
    return sc

def _kappa(sc,model):
    if sc["no_safety"]: return 1.0
    if sc["safety_odds"] is not None: return sc["safety_odds"]
    return float(model.get("mafraq",{}).get("safety_odds",1.0))

def _run(sc,model):
    probs,filled=predict_causes(sc["input"],model)
    kappa=_kappa(sc,model)
    d=mafraq_decide(probs,sc["activity"],safety_odds=kappa)
    return {"activity":sc["activity"],"action":d["action"],
      "probabilities":{k:round(v,4) for k,v in probs.items()},
      "dust_state":d["state_probabilities"]["dust"],
      "safety_odds":kappa,"filled_inputs":filled}

def _check_thresholds(max_action_drop,max_dust_state_drop_pp,allow_protective_change):
    # 0.7.0 gate-arming contract: a NaN/inf threshold compares False
    # against every regression, so the gate passed a weakened candidate
    # silently (measured on 0.6.0, scripts/gate_arming_benchmark.py);
    # negative thresholds invented violations (a same-action
    # "downgrade"), bools/strings were judged or crashed, and a truthy
    # non-bool allow_protective_change (e.g. "false") waived the
    # protective-change check. Large *finite* thresholds remain an
    # explicit operator choice and are still honoured.
    if isinstance(max_action_drop,bool) or not isinstance(max_action_drop,int) or max_action_drop<0:
        raise InputContractError(f"max_action_drop={max_action_drop!r} must be an integer >= 0")
    v=max_dust_state_drop_pp
    if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or v<0:
        raise InputContractError(f"max_dust_state_drop_pp={v!r} must be a finite number >= 0")
    if not isinstance(allow_protective_change,bool):
        raise InputContractError(f"allow_protective_change={allow_protective_change!r} must be true/false")

def compare_scenarios(base,cand,*,max_action_drop=0,max_dust_state_drop_pp=2.0,allow_protective_change=False):
    _check_thresholds(max_action_drop,max_dust_state_drop_pp,allow_protective_change)
    for f in ("place","date","activity","input"):
        if base[f]!=cand[f]:
            raise InputContractError(f"baseline and candidate {f} differ; the gate compares safety configurations on the identical forecast, place, date and activity only")
    model=load_model(); b,c=_run(base,model),_run(cand,model); violations=[]
    if not allow_protective_change and c["safety_odds"]<b["safety_odds"]:
        violations.append(f"protective change: safety_odds lowered {b['safety_odds']:g}->{c['safety_odds']:g} (MAFRAQ dust safety inflation weakened)")
    drop=_RANK[b["activity"]][b["action"]]-_RANK[c["activity"]][c["action"]]
    if drop>max_action_drop:
        violations.append(f"action downgrade {b['action']}->{c['action']} for {b['activity']} on the identical forecast (drop {drop} > {max_action_drop})")
    pp=(b["dust_state"]-c["dust_state"])*100.0
    if pp>max_dust_state_drop_pp:
        violations.append(f"dust state probability {b['dust_state']}->{c['dust_state']} (-{pp:.2f}pp > {max_dust_state_drop_pp}pp)")
    return {"passed":not violations,"violations":violations,"baseline":b,"candidate":c}
