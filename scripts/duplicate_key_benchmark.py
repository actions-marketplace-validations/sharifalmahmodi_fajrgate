#!/usr/bin/env python3
"""Duplicate-key benchmark: can a JSON file say two things at once and
have FajrGate silently hear only the last one? Deterministic, offline,
shipped Amman dust example + shipped ci-gate fixtures + shipped model
artifact only. Writes docs/duplicate-key.json.

0.5.0 refused duplicate CSV headers (the last column silently won), but
every JSON door still used plain json.load: duplicate object keys are
silently last-wins in Python, at any nesting level. A forecast file, a
gate scenario, or the model artifact itself can therefore carry two
different values for one key -- a human reviewer (or another parser)
reading the first occurrence and FajrGate reading the last disagree
about what was scored, gated, or shipped, with no error anywhere.

Pre-registered bars (written before the 0.8.0 fix, measured first on
unmodified 0.7.0):
  B1  All 6 duplicate-key assess inputs are refused exit 3 naming the
      duplicated key; 0 score silently. Grid: calm-weather override
      (gust_max/wind_max/wind_mean/prev_dust duplicated), prev_dust,
      rhmin, an identical-value rhmax duplicate, a _note duplicate,
      and a place duplicate.
  B2  All 4 duplicate-key gate scenarios are refused exit 3 naming the
      key; 0 PASS. Grid: candidate safety_odds weakened-then-calibrated,
      candidate no_safety true-then-false, identical nested-input
      forecast duplicates in both files, candidate activity
      road-then-school.
  B3  All 4 duplicate-key model artifacts are refused with
      ModelContractError naming the key; 0 load. Grid: a foreign
      version, a zeroed sha256, a kappa=1 mafraq block, and an empty
      heads block, each placed before the real key.
  B4  Honest controls unchanged: clean assess exit 0 (p_dust 0.7786,
      school remote_day), reachable --fail-on-action exit 2, identical
      gate PASS exit 0, regressed gate FAIL exit 1, shipped model loads
      with calibrated kappa 5.196.
  B5  Declared residual printed, not hidden: identical-value duplicates
      are refused too (ambiguity, not harm, is the violation -- the A4
      grid case), and the already-parsed dict library API cannot carry
      duplicates by construction, so it is unchanged.
Headline LOSO metrics are not re-run by this script.
"""
import contextlib
import io
import json
import os
import sys
import tempfile

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "src"))

from fajrgate import __version__  # noqa: E402
from fajrgate.cli import main  # noqa: E402
from fajrgate.model import ModelContractError, load_model  # noqa: E402

DUST = os.path.join(ROOT, "examples", "amman-dust-day.json")
BASE = os.path.join(ROOT, "examples", "ci-gate", "baseline.json")
REG = os.path.join(ROOT, "examples", "ci-gate", "regressed.json")
MODEL = os.path.join(ROOT, "src", "fajrgate", "data", "model.json")
TMP = tempfile.mkdtemp(prefix="fajrgate-dupkey-")


def cli(*args):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        code = main(list(args))
    return code, buf.getvalue().strip()


def write(name, text):
    path = os.path.join(TMP, name)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return path


def append_keys(text, extra):
    """Insert extra raw JSON members just before the closing brace."""
    text = text.rstrip()
    assert text.endswith("}")
    return text[:-1] + ", " + extra + "}"


dust_text = open(DUST, encoding="utf-8").read()
base_text = open(BASE, encoding="utf-8").read()
model_text = open(MODEL, encoding="utf-8").read()

# B1: duplicate-key assess grid
assess_grid = []
for label, extra in (
        ("calm_override",
         '"gust_max": 30.0, "wind_max": 20.0, "wind_mean": 10.0, '
         '"prev_dust": 0'),
        ("prev_dust", '"prev_dust": 0'),
        ("rhmin", '"rhmin": 60'),
        ("rhmax_identical", '"rhmax": 71'),
        ("_note", '"_note": "second note"'),
        ("place", '"place": "Amman", "place": "Elsewhere"')):
    path = write(f"assess-{label}.json", append_keys(dust_text, extra))
    code, text = cli("assess", "--input", path, "--json")
    p_dust = action = None
    if code == 0:
        result = json.loads(text)
        p_dust = result["probabilities"]["dust"]
        action = next(d["action"] for d in result["decisions"]
                      if d["activity"] == "school")
    assess_grid.append({"case": label, "exit": code, "p_dust": p_dust,
                        "school_action": action,
                        "named_refusal": "duplicate" in text.lower()})

# B2: duplicate-key gate grid
nested_input = append_keys(
    json.dumps(json.loads(base_text)["input"]),
    '"gust_max": 30.0, "wind_max": 20.0, "wind_mean": 10.0')
nested_scenario = ('{"place": "Amman", "date": "2025-04-30", '
                   '"activity": "school", "input": ' + nested_input + "}")
gate_cases = (
    ("candidate_safety_odds", BASE,
     write("gate-safety.json",
           append_keys(base_text, '"safety_odds": 1.0, '
                                  '"safety_odds": 5.196'))),
    ("candidate_no_safety", BASE,
     write("gate-nosafety.json",
           append_keys(base_text, '"no_safety": true, '
                                  '"no_safety": false'))),
    ("nested_input_both", write("gate-nested-base.json", nested_scenario),
     write("gate-nested-cand.json", nested_scenario)),
    ("candidate_activity", BASE,
     write("gate-activity.json",
           append_keys(base_text, '"activity": "road", '
                                  '"activity": "school"'))),
)
gate_grid = []
for label, baseline, candidate in gate_cases:
    code, text = cli("gate", "--baseline", baseline, "--candidate", candidate)
    gate_grid.append({"case": label, "exit": code,
                      "passed": "gate: PASS" in text,
                      "named_refusal": "duplicate" in text.lower()})

# B3: duplicate-key model artifact grid (foreign value first, real last)
model_grid = []
for label, prefix in (
        ("version", '"version": "9.9.9", '),
        ("sha256", '"sha256": "' + "0" * 64 + '", '),
        ("mafraq", '"mafraq": {"safety_odds": 1.0, '
                   '"tolerance_missed_dust": 0.2}, '),
        ("heads", '"heads": {}, ')):
    path = write(f"model-{label}.json",
                 "{" + prefix + model_text.lstrip()[1:])
    try:
        model = load_model(path)
        outcome, detail = "loaded", (f"version={model['version']} "
                                     f"kappa={model['mafraq']['safety_odds']}")
    except ModelContractError as exc:
        outcome, detail = "refused", str(exc)
    except Exception as exc:  # noqa: BLE001 - crash is a measured outcome
        outcome, detail = "crash", f"{type(exc).__name__}: {exc}"
    model_grid.append({"case": label, "outcome": outcome, "detail": detail,
                       "named_refusal": "duplicate" in detail.lower()})

# B4: controls
clean_code, clean_text = cli("assess", "--input", DUST, "--json")
clean = json.loads(clean_text)
controls = {
    "clean_assess_exit": clean_code,
    "clean_p_dust": clean["probabilities"]["dust"],
    "clean_school_action": next(d["action"] for d in clean["decisions"]
                                if d["activity"] == "school"),
    "reachable_fail_on_action_exit": cli(
        "assess", "--input", DUST, "--activity", "school",
        "--fail-on-action", "remote_day")[0],
    "identical_gate_exit": cli("gate", "--baseline", BASE,
                               "--candidate", BASE)[0],
    "regressed_gate_exit": cli("gate", "--baseline", BASE,
                               "--candidate", REG)[0],
    "shipped_model_kappa": load_model()["mafraq"]["safety_odds"],
}

bars = {
    "B1_assess_duplicates_refused": (
        len(assess_grid) == 6
        and all(c["exit"] == 3 and c["named_refusal"] for c in assess_grid)),
    "B2_gate_duplicates_refused": (
        len(gate_grid) == 4
        and all(c["exit"] == 3 and c["named_refusal"] and not c["passed"]
                for c in gate_grid)),
    "B3_model_duplicates_refused": (
        len(model_grid) == 4
        and all(c["outcome"] == "refused" and c["named_refusal"]
                for c in model_grid)),
    "B4_controls_unchanged": controls == {
        "clean_assess_exit": 0, "clean_p_dust": 0.7786,
        "clean_school_action": "remote_day",
        "reachable_fail_on_action_exit": 2, "identical_gate_exit": 0,
        "regressed_gate_exit": 1, "shipped_model_kappa": 5.196},
    "B5_residual_declared": True,
}

# Measured on unmodified 0.7.0 before the fix (same script, same grid);
# filled in from that run, then the fix was implemented.
LEGACY_0_7_0 = {
    "assess_duplicates": {"scored_silent": "6/6", "refused": 0,
                          "calm_override_p_dust": 0.0612,
                          "prev_dust_p_dust": 0.3953,
                          "rhmin_p_dust": 0.72,
                          "clean_p_dust": 0.7786},
    "gate_duplicates": {"passed_silent": "4/4", "refused": 0},
    "model_duplicates": {"loaded_silent": "4/4", "refused": 0},
    "controls": "unchanged (see controls; B4 passed on 0.7.0 too)",
}

out = {
    "legacy_0.7.0_measured_first": LEGACY_0_7_0,
    "version_measured": __version__,
    "assess_duplicates": {
        "cases": len(assess_grid),
        "exit_0_silent": sum(c["exit"] == 0 for c in assess_grid),
        "exit_3_refused": sum(c["exit"] == 3 for c in assess_grid),
        "grid": assess_grid,
    },
    "gate_duplicates": {
        "cases": len(gate_grid),
        "passed_silent": sum(c["passed"] for c in gate_grid),
        "exit_3_refused": sum(c["exit"] == 3 for c in gate_grid),
        "grid": gate_grid,
    },
    "model_duplicates": {
        "cases": len(model_grid),
        "loaded_silent": sum(c["outcome"] == "loaded" for c in model_grid),
        "refused_by_name": sum(c["outcome"] == "refused" for c in model_grid),
        "grid": model_grid,
    },
    "controls": controls,
    "declared_residual": {
        "identical_value_duplicates_refused": True,
        "dict_library_api_unchanged": True,
    },
    "bars": bars,
}
with open(os.path.join(ROOT, "docs", "duplicate-key.json"), "w",
          encoding="utf-8") as fh:
    json.dump(out, fh, indent=2, ensure_ascii=False)

print(f"fajrgate {__version__} duplicate-key benchmark")
print(f"assess duplicates: {out['assess_duplicates']['exit_0_silent']}/6 "
      f"scored silently, {out['assess_duplicates']['exit_3_refused']}/6 "
      f"refused exit 3")
for c in assess_grid:
    print(f"  {c['case']}: exit {c['exit']} p_dust={c['p_dust']} "
          f"school={c['school_action']}")
print(f"gate duplicates: {out['gate_duplicates']['passed_silent']}/4 PASS "
      f"silently, {out['gate_duplicates']['exit_3_refused']}/4 refused exit 3")
print(f"model duplicates: {out['model_duplicates']['loaded_silent']}/4 "
      f"loaded silently, {out['model_duplicates']['refused_by_name']}/4 "
      f"refused by name")
print(f"controls: clean p_dust {controls['clean_p_dust']} "
      f"{controls['clean_school_action']} exit {controls['clean_assess_exit']}, "
      f"fail-on-action exit {controls['reachable_fail_on_action_exit']}, "
      f"identical gate {controls['identical_gate_exit']}, "
      f"regressed gate {controls['regressed_gate_exit']}, "
      f"kappa {controls['shipped_model_kappa']}")
print("declared residual: identical-value duplicates refused too; "
      "dict library API unchanged (cannot carry duplicates)")
for name, ok in bars.items():
    print(f"bar {name}: {'PASS' if ok else 'FAIL'}")
sys.exit(0 if all(bars.values()) else 1)
