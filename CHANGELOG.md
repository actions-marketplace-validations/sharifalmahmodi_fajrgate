# Changelog

## 0.8.0 - 2026-12-30
- Duplicate-key contract: every JSON door (assess input, gate scenario
  including nested forecast objects, model artifact) now refuses
  duplicate object keys by name instead of silently keeping the last
  value (CLI exit 3; ModelContractError for the artifact). Identical-
  value duplicates are refused too. A corrupt shipped artifact at CLI
  start is now a named exit 3, not a traceback.
- Measured first on unmodified 0.7.0, bars B1-B5 pre-registered in
  scripts/duplicate_key_benchmark.py (docs/duplicate-key.json): 6/6
  duplicate-key assess inputs scored silently (appended calm-weather
  duplicates cut p_dust 0.7786 -> 0.0612), 4/4 duplicate-key gate
  scenarios PASSed (candidate safety_odds 1.0-then-5.196 hid the
  weakening), 4/4 duplicate-key artifacts loaded (foreign sha256 /
  kappa=1 mafraq placed before the real key). After: 6/6, 4/4 and 4/4
  refused by name; controls unchanged (clean p_dust 0.7786
  remote_day, reachable fail-on-action exit 2, identical gate PASS,
  regressed FAIL, kappa 5.196).
- Declared breaking/residual: files that relied on last-wins duplicate
  keys now fail loudly; the already-parsed dict library API cannot
  carry duplicates and is unchanged. Headline LOSO metrics unchanged,
  not re-run; model artifact unchanged.
- 51 tests (4 new).

## 0.7.0 - 2026-12-29
- Gate-arming contract: `assess --fail-on-action` naming a known action
  of another activity (unreachable for the selected activities, e.g.
  school + hold_travel, road + the Action default remote_day) is now
  refused before scoring (exit 3, reachable actions named) instead of
  silently never tripping. `gate` thresholds are validated:
  max_action_drop must be an integer >= 0, max_dust_state_drop_pp a
  finite number >= 0, allow_protective_change a bool; violations are
  refused by name (exit 3).
- Measured first on unmodified 0.6.0, bars B1-B4 pre-registered in
  scripts/gate_arming_benchmark.py (docs/gate-arming.json): 12/12
  unreachable activity x foreign-action pairs exited 0 on the Amman
  dust day; of 12 invalid-threshold cases 6 passed the regressed
  candidate (CLI nan/inf pp exited 0), 4 were judged, 2 crashed, 0
  refused. After: 12/12 and 12/12 refused by name, CLI 4/4 exit 3;
  controls unchanged (reachable fail-on-action exit 2 4/4, identical
  PASS, regressed FAIL, clean p_dust 0.7786).
- Declared breaking/residual: never-tripping gate configs and
  NaN/inf/negative thresholds now fail loudly; large finite thresholds
  remain an explicit operator disable and still pass. Headline LOSO
  metrics unchanged, not re-run; model artifact unchanged.
- 47 tests (3 new).

## 0.6.0 - 2026-12-27
- CI dawn-triage gate: `fajrgate gate --baseline --candidate
  [--max-action-drop 0] [--max-dust-state-drop-pp 2]
  [--allow-protective-change] [--format text|json]` assesses both
  scenarios on the identical forecast/place/date/activity (differences
  refused by name, exit 3) and exits 1 naming protective weakenings
  (safety_odds lowered), action downgrades and dust-state regressions.
  Composite action gains baseline/candidate gate mode; assess mode
  unchanged. Fixtures from the real Amman dust example.
- Measured live on 0.5.0 (docs/ci-gate.json): `gate` was an invalid
  choice (exit 2) and dropping calibrated kappa 5.196 -> 1 cut the dust
  state 0.9195 -> 0.7786 while assess exited 0. 0.6.0: identical PASS
  exit 0, regressed FAIL exit 1 (both violations named), missing file
  exit 3. Declared residual: policy gate over one forecast scenario,
  thresholds are operator choice. Headline LOSO metrics unchanged,
  not re-run; model artifact unchanged.
- 44 tests (2 new).

## 0.5.0 - 2026-12-26
- Input-door contract: unknown JSON keys / CSV columns are refused by
  name (`place`/`date` and `_`-prefixed metadata allowed), so a typo'd
  `rhmx` can no longer silently median-fill `rhmax`. Batch additionally
  refuses duplicate headers, extra/short row fields, empty/header-only
  files and non-YYYY-MM-DD dates (row named), reports
  `filled_count`/`filled_inputs` per row, and neutralises
  spreadsheet-formula place/date cells. Assess refuses a non-date
  `--date`, empty `--place`, and conflicting `--safety-odds` +
  `--no-safety`; unreadable/invalid input files are named errors
  (exit 3), not tracebacks.
- Measured live on unmodified 0.4.0 with the real Amman dust example
  (docs/input-door.json): a place/date-only batch CSV scored
  p_dust 0.0198 / `normal` from medians with no fill reported (clean:
  0.7786 / `remote_day`); typo header, duplicate header, extra/short
  rows, formula place, empty files, garbage date and the safety-flag
  conflict were all silently accepted. 0.5.0 refuses 11/11 door cases
  by name; clean probabilities/decisions identical (batch gains the
  two filled columns). Declared residual: a place/date-only row still
  scores from medians by design, now labelled filled_count=40.
  Headline LOSO metrics unchanged, not re-run; model artifact unchanged.
- 42 tests (4 new).

## 0.4.0 - 2026-12-25
- Artifact integrity: load_model/predict_causes now validate the whole
  model artifact (heads/stumps/Platt a>0/medians/physics/mafraq
  safety_odds>=1/provenance, no unknown keys) and verify an embedded
  sha256 over the canonical artifact; ModelContractError names the
  field, CLI exit 3. Model values unchanged (sha256 field added).
- Dawn sheet (text + HTML) carries model fingerprint and explicit
  valid-for date; undated sheets declare the date was not supplied.
- Measured on the real Amman dust example (docs/artifact-integrity.json):
  22/26 one-field mutations scored silently under 0.3.0, 5 harmful;
  schema refuses 22/26 and checksum the remaining 4 schema-valid cases.
  Clean probabilities identical; headline LOSO unchanged, not re-run.
- 38 tests (3 new).

## 0.3.0 - 2026-12-25
- Decision contract: MAFRAQ inputs are now validated like the forecast
  aggregates. Missing/typo'd/unknown causes, percent-scale, NaN/inf,
  negative, boolean or string probabilities, kappa < 1 or non-finite,
  delta_dust/conflict_margin outside [0, 1], unknown activity/action,
  and incomplete/NaN/negative custom cost matrices raise
  DecisionContractError naming the fields; CLI exit 3. Nothing is
  defaulted or reinterpreted (percent-scale is refused, not rescaled;
  kappa=1 remains the explicit cost-optimal mode).
- CLI: unknown --fail-on-action is refused before scoring (exit 3)
  instead of silently never tripping the CI gate; non-object assess
  JSON is refused with a named error instead of a traceback.
- Measured on 9,458 sampled real days (docs/decision-contract.json):
  dropped dust key flipped 30.8% of school actions (all dangerous
  downgrades), kappa=NaN 24.8% (all downgrades), percent-scale probs
  and NaN dust 72.4% each under 0.2.0; clean decisions unchanged (0),
  headline LOSO metrics unchanged, model artifact unchanged.
- 35 tests (5 new).

## 0.2.0 - 2026-12-24
- Input contract: physically impossible forecast aggregates (swapped
  max/min fields, out-of-range humidity/cloud/pressure/lat-lon,
  non-monotonic precip windows, non-unit sin/cos pairs, non-binary
  prev_* flags, non-numeric values) now raise InputContractError naming
  the fields; CLI `assess`/`batch` exit 3. Missing/NaN fields are still
  median-filled and reported; empty batch CSV cells count as missing.
- Zero is a measurement: derive() no longer replaces wind_max=0/rhmax=0
  with defaults in the fog index, and sector_dryness_memory treats
  gust_dir=0 (north) as a real sector.
- Measured on real rows (docs/input-contract.json): rhmax/rhmin swap
  flipped the school action on 18.9% of sampled days (18.5% less
  protective) under 0.1.0; all 94,579 clean real rows pass the contract
  and clean predictions are unchanged. Model artifact unchanged.
- 30 tests (4 new).

## 0.1.0 - 2026-12-20
- First release. Three cause heads (dust/fog/rain low-visibility) trained on
  94,579 station-days from 27 Arab/North-Africa stations (2016-2025), real
  METAR labels, ERA5 forecast-aggregate inputs.
- Adapted Gillette/Marticorena-Bergametti emission flux with
  humidity-modulated threshold (sector-dryness modulation measured and
  rejected, documented); MAFRAQ cause-conditional action routing with
  odds-space dust safety inflation calibrated on held-out stations
  (additive inflation measured as ablation).
- CLI (`assess`, `batch`, `model-info`), Arabic RTL dawn sheet, GitHub
  Action gate, zero runtime dependencies.
