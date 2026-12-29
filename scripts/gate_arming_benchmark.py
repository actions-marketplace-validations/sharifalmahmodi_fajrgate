#!/usr/bin/env python3
"""Gate-arming benchmark: can the CI gate be silently disarmed by its own
parameters? Deterministic, offline, shipped Amman dust example + shipped
ci-gate fixtures only. Writes docs/gate-arming.json.

Pre-registered bars (written before the 0.7.0 fix, measured first on
unmodified 0.6.0):
  B1  Every activity x foreign-action --fail-on-action pair (12: an action
      the selected activity can never choose, e.g. school + hold_travel,
      or road + the composite Action's default remote_day) is refused
      exit 3 by name; 0 silently exit 0 on a remote_day dust day.
  B2  Every invalid gate threshold in the 12-case library grid
      (max_dust_state_drop_pp in {nan, inf, -inf, -1, True, "2"};
       max_action_drop in {-1, nan, inf, 0.5, True, "0"}) is refused by
      name; 0 pass the regressed candidate, 0 crash. The 4 CLI spellings
      (nan / inf / -1 pp, -1 action drop) exit 3.
  B3  Honest controls unchanged: reachable --fail-on-action still exits 2
      (school/remote_day, road/hold_travel, outdoor_work/stop_outdoor,
      default-activities/hold_travel on the dust day); identical gate
      PASS exit 0; regressed gate FAIL exit 1; clean p_dust 0.7786.
  B4  Declared residual printed, not hidden: large *finite* thresholds
      with --allow-protective-change still pass the regressed candidate
      (an explicit operator choice to disable those checks), and a
      reachable --fail-on-action normal is still allowed.
Headline LOSO metrics are not re-run by this script.
"""
import contextlib
import io
import json
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "src"))

from fajrgate import __version__  # noqa: E402
from fajrgate.cli import main  # noqa: E402
from fajrgate.features import InputContractError  # noqa: E402
from fajrgate.gate import compare_scenarios, load_scenario  # noqa: E402
from fajrgate.triage import COSTS  # noqa: E402

DUST = os.path.join(ROOT, "examples", "amman-dust-day.json")
BASE = os.path.join(ROOT, "examples", "ci-gate", "baseline.json")
REG = os.path.join(ROOT, "examples", "ci-gate", "regressed.json")
ALL_ACTIONS = sorted({a for m in COSTS.values() for a in m})


def cli(*args):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        code = main(list(args))
    return code, buf.getvalue().strip()


def assess(activity, fail_action):
    args = ["assess", "--input", DUST, "--json", "--fail-on-action", fail_action]
    if activity:
        args += ["--activity", activity]
    return cli(*args)


# B1: unreachable fail-on-action grid
unreachable = []
for activity in sorted(COSTS):
    for action in ALL_ACTIONS:
        if action in COSTS[activity]:
            continue
        code, text = assess(activity, action)
        unreachable.append({"activity": activity, "fail_on_action": action,
                            "exit": code,
                            "named_refusal": "can never" in text})

# B2: invalid threshold grid (library), regressed candidate, protective
# change allowed so only the threshold under test can stop the regression.
base, reg = load_scenario(BASE), load_scenario(REG)
invalid = []
for label, kwargs in (
        [("pp=%r" % v, {"max_dust_state_drop_pp": v})
         for v in (float("nan"), float("inf"), float("-inf"), -1, True, "2")]
        + [("drop=%r" % v, {"max_action_drop": v, "max_dust_state_drop_pp": 100.0})
           for v in (-1, float("nan"), float("inf"), 0.5, True, "0")]):
    try:
        r = compare_scenarios(base, reg, allow_protective_change=True, **kwargs)
        outcome = "passed" if r["passed"] else "judged_fail"
        detail = "; ".join(r["violations"])
    except InputContractError as exc:
        outcome, detail = "refused", str(exc)
    except Exception as exc:  # noqa: BLE001 - crash is a measured outcome
        outcome, detail = "crash", f"{type(exc).__name__}: {exc}"
    invalid.append({"case": label, "outcome": outcome, "detail": detail})

cli_thresholds = []
for label, extra in (("pp=nan", ["--max-dust-state-drop-pp", "nan"]),
                     ("pp=inf", ["--max-dust-state-drop-pp", "inf"]),
                     ("pp=-1", ["--max-dust-state-drop-pp", "-1"]),
                     ("drop=-1", ["--max-action-drop", "-1"])):
    code, text = cli("gate", "--baseline", BASE, "--candidate", REG,
                     "--allow-protective-change", *extra)
    cli_thresholds.append({"case": label, "exit": code})

# B3/B4 controls
reachable = {}
for activity, action in (("school", "remote_day"), ("road", "hold_travel"),
                         ("outdoor_work", "stop_outdoor"), (None, "hold_travel")):
    code, _ = assess(activity, action)
    reachable[f"{activity or 'default'}/{action}"] = code
identical = cli("gate", "--baseline", BASE, "--candidate", BASE)[0]
regressed = cli("gate", "--baseline", BASE, "--candidate", REG)[0]
explicit_disable = compare_scenarios(
    base, reg, allow_protective_change=True,
    max_action_drop=99, max_dust_state_drop_pp=1000.0)["passed"]
clean_code, clean_text = cli("assess", "--input", DUST, "--json")
clean_p_dust = json.loads(clean_text)["probabilities"]["dust"]

# Measured on unmodified 0.6.0 before the fix (same script, same grid).
LEGACY_0_6_0 = {
    "unreachable_exit_0_silent": "12/12",
    "invalid_thresholds": {"passed_regressed": 6, "judged_fail": 4,
                           "refused_by_name": 0, "crashed": 2},
    "invalid_thresholds_cli_exits": {"pp=nan": 0, "pp=inf": 0,
                                     "pp=-1": 1, "drop=-1": 1},
    "controls": {"reachable_fail_on_action_exits": "all 2",
                 "identical_gate_exit": 0, "regressed_gate_exit": 1,
                 "clean_p_dust": 0.7786},
}
out = {
    "legacy_0.6.0_measured_first": LEGACY_0_6_0,
    "version_measured": __version__,
    "unreachable_fail_on_action": {
        "cases": len(unreachable),
        "exit_0_silent": sum(c["exit"] == 0 for c in unreachable),
        "exit_3_refused": sum(c["exit"] == 3 for c in unreachable),
        "grid": unreachable,
    },
    "invalid_thresholds_library": {
        "cases": len(invalid),
        "passed_regressed": sum(c["outcome"] == "passed" for c in invalid),
        "judged_fail": sum(c["outcome"] == "judged_fail" for c in invalid),
        "refused_by_name": sum(c["outcome"] == "refused" for c in invalid),
        "crashed": sum(c["outcome"] == "crash" for c in invalid),
        "grid": invalid,
    },
    "invalid_thresholds_cli": cli_thresholds,
    "controls": {
        "reachable_fail_on_action_exits": reachable,
        "identical_gate_exit": identical,
        "regressed_gate_exit": regressed,
        "clean_p_dust": clean_p_dust,
    },
    "declared_residual": {
        "large_finite_thresholds_pass_regressed": explicit_disable,
    },
}
with open(os.path.join(ROOT, "docs", "gate-arming.json"), "w", encoding="utf-8") as fh:
    json.dump(out, fh, indent=2, ensure_ascii=False)
print(json.dumps(out, indent=2, ensure_ascii=False))
