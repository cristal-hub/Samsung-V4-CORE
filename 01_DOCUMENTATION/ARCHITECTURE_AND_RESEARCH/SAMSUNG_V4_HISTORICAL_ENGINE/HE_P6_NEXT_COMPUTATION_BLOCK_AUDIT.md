# HE-P6-AUDIT — NEXT COMPUTATION BLOCK AFTER CANDLE_BODY

# READ-ONLY ARCHITECTURE AND CONTRACT RESEARCH — NO IMPLEMENTATION

# SAMSUNG V4 CORE — HISTORICAL ENGINE — TASK HE-P6-AUDIT

Repository: `cristal-hub/Samsung-V4-CORE`, branch `main`.
Baseline: `dd666435caa5e28f6de5aa6bfd30998346f0b7cc`.
Verified at research start: `git rev-parse HEAD` =
`dd666435caa5e28f6de5aa6bfd30998346f0b7cc`; working tree clean
(`git status --porcelain` — zero entries outside caches). Final HEAD is
the same commit — this audit performs no git operations (§9).

Mode: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY / NO LIVE
ORDERS / NO REAL MONEY / NO BROKER EXECUTION / NO AUTOMATIC EXECUTION
ACTIVATION. `execution_enabled=False` (HE-3) remains unchanged.

This audit is independent of the daytime HE-P5 implementation. At this
baseline `historical_engine/production_blocks/` contains exactly
`__init__.py`, `bar_range.py` (HE-P3, accepted), `registration.py`
(HE-P1) — no `candle_body.py` exists. CANDLE_BODY is treated as its
ACCEPTED SPECIFICATION from the accepted HE-P4 audit (§2.10 of this
document), not as an implementation.

Independence note: the primary candidate of the task (VOLUME_VALUE) was
not assumed best. Every candidate was re-analyzed against the current
source; the ranking (§5) and the single recommendation (§6) follow from
the verified facts only. No owner decision is silently assumed: the
decisions that remain open are listed explicitly (§6.3, §8).

---

## 1. Executive conclusion

1. **Recommendation: the next production computation block after
   CANDLE_BODY is `VOLUME_VALUE`** — `volume_value = float(bar["volume"])`,
   stateless, no parameters, no state, no history. It is the only
   remaining candidate with zero open owner decisions, a closed numeric
   proof (§4), and a real, non-duplicating role: DecisionEngine
   conditions can address ONLY block outputs
   (`decision_engine/condition_evaluator.py:209-215`), and NO accepted
   catalog entry exposes raw per-bar volume — the volume family
   contains only `relative_volume`, `obv`, `turnover`
   (`block_catalog_initial_v1.json`, 31 entries, all SPECIFIED), each
   with series-window semantics incompatible with the streaming runtime
   (§3.4-3.6). Without a volume block, `bar.volume` is unreachable by
   any future condition binding.
2. `CANDLE_DIRECTION` is the viable runner-up (§5): stateless, trivial,
   but it requires two owner-level wording decisions (neutral/doji
   class semantics documentation and family choice) — both resolvable,
   neither blocking VOLUME_VALUE.
3. `CLOSE_POSITION` remains blocked: `high == low` (a legal bar) makes
   the formula 0/0; the choice among (a) `None` output on degenerate
   bars — the option RECOMMENDED by the accepted HE-P4 audit, (b) a
   fixed numeric convention (e.g. 0.5), and (c) fail-closed rejection
   belongs to the owner BEFORE implementation. No convention is assumed
   here.
4. `SMA`/`ATR` remain blocked by the EXISTING H.2 catalog entries
   `sma@1.0.0` and `atr@1.0.0`: `stateful=false`, serial input
   semantics (`"candles_ohlcv_closed"`), `required_history_hint=1`,
   `param_specs.period` with `minimum=1` and `maximum=null`
   (unbounded). A stateful executor cannot be registered under them
   (`blocks.py:170-175`), and `promote()` requires a bitwise-identical
   contract (`registry.py:76`) — so any streaming-stateful SMA/ATR
   requires an owner decision: a NEW version with a stateful contract
   and bounded `period`, or a new block_id, or rejection (§3.4-3.5).
5. No protected contract change is required by any candidate. All five
   are implementable purely through existing public APIs — but only
   VOLUME_VALUE (and CANDLE_DIRECTION) can be implemented WITHOUT new
   owner decisions first.

---

## 2. Reverified source/API map (exact current references)

All references re-verified by reading the source at
`dd666435`. Files not touched since the previous audits
(`git diff --stat d818314..dd666435`: only the HE-P4 audit document,
PRODUCTION_BLOCK_CATALOG.md, HE-P3 reports/code/tests changed) were
re-checked by direct inspection anyway; line numbers below are CURRENT.

### 2.1 HE-1 data layer — `historical_engine/data_source.py`

| Contract | Lines | Verified fact |
|---|---|---|
| CSV V1 required/optional columns | :31-38 | required `time,open,high,low,close,volume`; optional `is_complete`; unknown columns — fail-closed |
| Time model | :40-49 | ISO-8601 UTC; strict monotonicity per instrument; duplicates/backsteps — refusal (no gaps can exist downstream) |
| `is_complete` semantics | :69-74 | closed set `"true"/"false"`; `false` = typed row error; only complete candles emitted; absence → metadata `completeness_field_status` |
| `OPTIONAL_COLUMNS` | :141 | `("is_complete",)` |
| `HistoricalBar` (frozen dataclass) | :293-326 | fields `figi, ticker, uid, event_time, open, high, low, close, volume, is_complete_provided, source_name, line_number, raw_event_time`; `is_complete_provided: bool` at :323 — there is NO `is_complete` VALUE field on the bar |
| `to_bar_entry()` | :328-346 | exactly `{"event_time", "bar": {open, high, low, close, volume}}` |
| `_parse_number` | :474-528 | strict finite decimal; NaN/Inf/empty/bool/underscore/comma/`+` rejected; no rounding or scaling; overflow → refusal; HE-1-A underflow: nonzero source decimal → float 0.0 = typed refusal `float_underflow` |

### 2.2 HE-2 event driver — `historical_engine/event_driver.py`

| Contract | Lines | Verified fact |
|---|---|---|
| No mutation/resort of bars | :384-386 | per-instrument stream = HE-1 file chronology |
| Global delivery order | :432-462 | `(parse_event_time(event_time), figi)`; monotonicity verified BEFORE delivery; tie-breaker is verified FIGI only |
| Per-instrument stream | :472-489 | verbatim `InMemoryBarSource.load_bars(to_bar_entry())`; `open_session=False, close_session=False` → the HE stream contains ONLY `BAR_CLOSED` events |
| `_ordering_rule` | :715-724 | singleton batches; no dictionary/file-order dependence |

### 2.3 H.3 runtime events — `Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/events.py`

| Contract | Lines | Verified fact |
|---|---|---|
| BAR_CLOSED payload keys | :88 | `frozenset({"bar"})` |
| `BAR_KEYS` | :92 | `{open, high, low, close, volume}` — closed set; unknown keys rejected :148-152 |
| `_validate_price` | :118-130 | number (bool banned), finite, strictly `> 0.0` |
| volume validation | :160-168 | int|float (bool banned) :160-164; `math.isfinite(float(volume))` and `float(volume) < 0.0` rejected :165-168 → volume may be any finite `>= 0.0`, INCLUDING `0.0` and `-0.0` (`-0.0 < 0.0` is False — see §4.2) |
| OHLC geometry | :169-174 | `high >= max(open,close)`, `low <= min(open,close)`, `high >= low` |
| `RuntimeEvent` (frozen) | :182-219 | envelope fields; payload deep-frozen |

### 2.4 H.3 executor contracts — `.../strategy_runtime/blocks.py`

| Contract | Lines | Verified fact |
|---|---|---|
| Executor purity contract | :27-39 | no time/randomness/network/FS/broker; inputs immutable |
| `BlockExecutionContext` (frozen) | :61-69 | `(block_instance, role, params, event, state)` — the ONLY executor input |
| `BlockExecutionResult` (frozen) | :72-82 | `outputs` + optional `next_state`; state applied only after ALL blocks of the event succeed |
| `BlockExecutor` (frozen) | :85-100 | `block_id, block_version, outputs, param_names, stateful, execute, initial_state?, description` |
| `make_initial_state()` | :102-116 | stateful requires JSON-safe factory; dry-run at registration :196 |
| `ExecutiveBlockRegistry.register` | :130-198 | fail-closed chain; `stateful` mismatch with spec rejected :170-175; duplicate rejected :190-195 |

### 2.5 H.3 instance — `.../strategy_runtime/instance.py`

| Contract | Lines | Verified fact |
|---|---|---|
| Fail-closed semantics | :43-51 | `BlockExecutionError` → event rejected WHOLE, state unchanged, instance ACTIVE, redelivery allowed; `StateIntegrityError` → FAILED |
| Parameter resolution | :177-198 | profile keys `'<instance_id>.<param>'`; definition-level params NOT passed to blocks; deep-frozen |
| Param coverage | :258-283 (`:271-278`) | `executor.param_names` must be covered by the profile → `DefinitionProfileMismatch` |
| `_execute_blocks` | :601-670 | outputs STRICT equality with declared keys :635-641; outputs JSON-safe :642-648; stateful `next_state` mandatory Mapping + JSON :649-662; stateless `next_state` forbidden :663-668 |
| `last_bar` | :497-507 | runtime-internal field of `RuntimeState`; NOT exposed to executors |
| Reset | :310-318, :377-382 | `block_states` rebuilt from `initial_state` factories; `stream_epoch+1` |

`RuntimeState` (frozen; `state.py:124-138`): `state_version,
events_processed, last_event, session_open, last_price, last_bar,
block_states, event_stream_epoch`.

### 2.6 H.2 catalog — `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/block_registry/model.py`, `registry.py`, `data/block_catalog_initial_v1.json`

| Contract | Lines | Verified fact |
|---|---|---|
| `BlockFamily` — exactly 8 | :58-67 | `trend, momentum, volatility, breakout_price_structure, volume, entry_confirmation, position_management_exit, risk_declaration` |
| `BlockStatus` order | :71-77 | `SPECIFIED → REGISTERED → IMPLEMENTED → TESTED → ENGINE_SUPPORTED` |
| `_ENTRY_KEYS` — 16 keys | :88-96 | closed set incl. `param_specs, required_history_hint, stateful, implementation_ref` |
| `from_mapping` | :200-216 | unknown keys rejected :203-204; 15 keys required |
| `param_specs` validation | :236-252 | each spec must be a Mapping with a unique `name` (`require_block_param_name`); `param_type/minimum/maximum` are NOT validated by H.2 itself — they are declarative record metadata enforced LATER via the Stage A bridge at profile validation (§2.7) |
| `required_history_hint` | :256-258 | `require_int(..., minimum=0)` — catalog metadata only; grep across `strategy_runtime/`, `historical_engine/`, `decision_engine/` finds NO reader (history mechanism does not exist) |
| `stateful` / `state_requirements` consistency | :259-272 | stateful=true requires non-empty requirements; stateful=false with non-empty → rejected |
| `contract_version` | :297-303 | only `block_contract_v1` accepted |
| `implementation_ref` rule | :320-325 | mandatory for IMPLEMENTED/TESTED/ENGINE_SUPPORTED |
| `BlockRegistry` | `registry.py:39, :46-61` | `allow_fixtures=False` default; fixture entry in working registry rejected :50-55; duplicate (block_id, version) rejected :55-61 |
| `promote()` | `registry.py:70+` | record contract must match BITWISE (except status) — `:76`; contract mutation = new version, owner decision |
| Initial catalog | `data/block_catalog_initial_v1.json` | 31 entries, all SPECIFIED. Volume family: `relative_volume@1.0.0` (params `window`, `spike_factor`), `obv@1.0.0`, `turnover@1.0.0` (`window`) — NO raw volume passthrough block exists. `sma@1.0.0` / `atr@1.0.0`: `stateful=false`, `state_requirements=[]`, `required_history_hint=1`, `inputs=["candles_ohlcv_closed"]`, `param_specs=[{name:"period", param_type:"int", minimum:1, maximum:null, required:true}]` |

### 2.7 Parameter bound enforcement — `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/parameter_profiles/validate.py`

Profile validation enforces binding coverage 1:1 (:85-107), then
bridges the referenced block param specs into Stage A:
`stage_a_bridge.param_specs_from_dicts(specs)` → `validate_params` /
`normalize_params` (:109-117). Therefore `param_type`, `minimum`,
`maximum` of a catalog record ARE enforced at profile-validation time
through Stage A — for `sma/atr` today: int ≥ 1 with NO upper bound.

### 2.8 Consumers and wiring

| Contract | Lines | Verified fact |
|---|---|---|
| `DecisionInput.block_outputs` | `decision_engine/decision_input.py:84-96` | block outputs of the CURRENT event, deep-frozen |
| `StateView._read_value` | `decision_engine/condition_evaluator.py:209-215` | conditions read ONLY `block_outputs[instance_id][output_name]`; missing → `INDETERMINATE(VALUE_MISSING)` — raw payload/OHLC/volume are unreachable without a block |
| `VirtualRunConfig` registries | `historical_engine/virtual_integration.py:264-268` | `specification_registry` / `executive_registry` — existing injection points |
| HE-P1 helper | `historical_engine/production_blocks/registration.py:73` | `register_production_executors(executors, *, executive_registry, specification_registry)` — delegates ALL compatibility checks to the core |
| HE-4 limitations | `historical_engine/results.py:291, :340-353` | `MetricValue` (measured/unavailable/not_applicable/not_collected); run-level taxonomies + `result_sha256`; raw block outputs are NOT collected (accepted HE-P2-A1 §8.4) |

### 2.9 HE-P3 accepted implementation (precedent) — `historical_engine/production_blocks/bar_range.py`, `historical_engine/tests/test_hep3_bar_range.py`

`bar_range.py` (110 lines): module-header contract block (:14-26);
single formula `float(bar["high"]) - float(bar["low"])` (:94);
single defensive guard `not math.isfinite(value) or value < 0.0 →
BlockExecutionError` (:95-97); frozen `BlockExecutor` instance
`BAR_RANGE_EXECUTOR` (:101-110); NO registration at import (§ of header
:59-65). Test module: 33 tests `test_hep3_01..32` (:360-1018) covering
formula/edges (doji, 1 ULP, subnormal, int payload, 1e308), guard
branches, contract (single output, float, stateless), registration and
registry negative branches, `implementation_ref` resolution, profile
coverage, HE-3 smoke, double-run digest identity, AST boundaries.
Reports: `historical_engine/HE_P3_IMPLEMENTATION_REPORT.md`,
`historical_engine/tests/HE_P3_A1_CORRECTION_REPORT.md` (structural
rules: package file inventory, import allowlist, module-level
declarations, no module globals beyond the frozen executor instance).

### 2.10 Accepted HE-P4 audit (normative for CANDLE_BODY)

`01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/
HE_P4_NEXT_COMPUTATION_BLOCKS_AUDIT.md` (accepted edition, 872 lines):
CANDLE_BODY recommendation §8; CANDLE_BODY spec draft §10 (identity,
output, executor, numeric semantics, fail-closed levels, registration,
H.2 JSON draft, test matrix, dependencies); forbidden list §9;
VOLUME_VALUE analysis §4.4 (`volume_value = float(bar["volume"])`,
family `volume`, zero valid, int-payload → float fixation);
CLOSE_POSITION owner decision requirement §4.3 (RECOMMENDED option:
`None` output on `high == low`; precedent `technical.py:106-138`);
SMA/ATR blocked-path analysis §4.5-§4.6.

---

## 3. Candidate-by-candidate analysis

Common verified ground for all candidates: input = `payload["bar"]` of
the current BAR_CLOSED (HE stream is BAR_CLOSED-only, §2.2); outputs
JSON-safe (`canonical.py:34-47` — finite floats, incl. subnormals and
-0.0, pass); registration via the existing chain (§2.6, §2.8); no
protected contract change required by any candidate.

### 3.1 VOLUME_VALUE

| Aspect | Analysis |
|---|---|
| Formula | exactly one: `volume_value = float(bar["volume"])` |
| Inputs availability | `bar.volume` — always present in BAR_CLOSED (`BAR_KEYS`, `events.py:92`); validated finite `>= 0.0` (`events.py:160-168`) |
| Stateless/stateful | stateless; `next_state` forbidden by core (`instance.py:663-668`) |
| Parameters / H.2 compatibility | none (`param_names=()`, `param_specs=[]`); family `volume` exists (:58-67); block_id `volume_value` — verified FREE against all 31 accepted entries (no raw-volume block exists) |
| Edge cases | full enumeration in §4 (zero, -0.0, subnormal, huge, int payload) |
| Failure behavior | no reachable failure; single defensive guard recommended (§7.6); any exception → `BlockExecutionError` → event rejected whole, transactional (`instance.py:43-51, 621-629`) |
| Determinism | identity function of a validated float — bitwise identical across reruns (HE-P3 T31 precedent) |
| Look-ahead | impossible by construction (current event only) |
| Test complexity | minimal; full matrix mirrors test_hep3 pattern (~25 cases, §7.11) |
| Owner decisions needed | NONE (naming fixed by convention `volume_value`; family `volume` unambiguous; semantics raw passthrough) |
| Public-API implementability | YES, no protected runtime modification |

### 3.2 CANDLE_DIRECTION

| Aspect | Analysis |
|---|---|
| Formula | `+1.0` if `close > open`; `0.0` if `close == open`; `-1.0` if `close < open` (exact double comparison; NO tolerance — any epsilon would be a threshold, forbidden) |
| Neutral/doji representation | `close == open` is exact and reachable (doji) → class `0.0` ("neutral geometry"); must be documented as a GEOMETRIC class, not a trading abstention |
| Inputs / state / params | `bar.close, bar.open`; stateless; none |
| H.2 compatibility | family choice OPEN: accepted HE-P4 proposes `momentum` (alternative `trend`) — OWNER DECISION; `candle_direction` free in catalog |
| Edge cases | none beyond the three classes; NaN impossible; output constants literal |
| Failure behavior | defensive guard only; transactional otherwise |
| Determinism / look-ahead | ideal by construction |
| Test complexity | minimal (three classes + exact-equality documentation test) |
| Owner decisions needed | YES: (1) family; (2) explicit neutral-class wording in purpose/usage_constraints to prevent BUY/SELL reading |
| Public-API implementability | YES |

### 3.3 CLOSE_POSITION

| Aspect | Analysis |
|---|---|
| Formula | `(close - low) / (high - low)` for `high > low`; at `high == low` UNDEFINED (0/0) |
| `high == low` investigation | geometry forces `open == close == high == low`; `float/0.0` → `ZeroDivisionError` → `BlockExecutionError` → event rejected WHOLE; a degenerate bar is LEGAL data (`events.py:169-174` permits equality), so fail-closed would halt runs on ordinary data — unacceptable as a silent default. Options: (a) `None` output on degenerate bar (JSON null; same key set — core exact-key check `instance.py:635-641` still satisfied; consumers must handle `None` — precedent `technical.py:106-138`; RECOMMENDED by accepted HE-P4 §4.3); (b) fixed convention (0.5) — arbitrary, needs owner decision + documentation; (c) fail-closed — legal-data halt. THE CHOICE IS THE OWNER'S; none is assumed here |
| Numerics for `high > low` | denominator ≥ 2^-1074 (distinct doubles), numerator ∈ [0, high-low]; quotient ∈ [0,1] exact-bounded; 0.0 and 1.0 reachable; subnormal-safe |
| State/params/history | none |
| H.2 compatibility | `close_position` free; family proposal `volatility` (or `momentum` per existing `stochastic`) — minor owner choice, secondary to the degenerate-bar decision |
| Test complexity | moderate (degenerate branch, boundaries 0/1, subnormal denominator) |
| Owner decisions needed | YES — blocking (degenerate-bar behavior) |
| Public-API implementability | YES once the owner decision exists |

### 3.4 SMA

| Aspect | Analysis |
|---|---|
| Formula | `sma_value = (Σ last N closes) / K`, `K = min(N, count)` (warm-up convention open: expanding window vs `None`); summation order MUST be fixed (oldest→newest recompute recommended vs incremental running sum — different bit sequences) |
| Existing H.2 record | `sma@1.0.0`: SPECIFIED, `stateful=false`, `state_requirements=[]`, `required_history_hint=1`, `inputs=["candles_ohlcv_closed"]` (serial semantics), `param_specs.period`: `param_type=int, minimum=1, maximum=null, required=true` |
| Compatibility verdict | a stateful executor under this record is IMPOSSIBLE (`blocks.py:170-175`); `promote()` requires bitwise-identical contract (`registry.py:76`) — stateful/inputs/period-bounds changes CANNOT be promoted; serial `candles_ohlcv_closed` semantics has no streaming equivalent in runtime (no history mechanism exists — `required_history_hint` unread, §2.6) |
| Enforced bounds today | Stage A bridge enforces `int ≥ 1` with NO upper bound (`maximum=null`, §2.7) → unbounded state size (memory) and theoretical sum overflow at extreme periods — a contract gap that a NEW version must close |
| State requirement | mandatory rolling buffer of closes + count; JSON-safe; O(period) deep-freeze per event |
| Determinism | achievable ONLY after fixing: window semantics, warm-up convention, summation algorithm, reset behavior (state rebuilt from factory, `instance.py:310-318`) |
| Owner decisions needed | YES — blocking: (1) path (new version `sma@2.0.0` vs new block_id vs reject); (2) stateful contract + `state_requirements`; (3) `period` upper bound; (4) warm-up convention; (5) summation algorithm |
| Public-API implementability | the runtime mechanisms EXIST (state, params, dry-run), but implementation is impossible until the owner decisions above; no protected runtime change needed either way |

### 3.5 ATR

| Aspect | Analysis |
|---|---|
| Formula | `TR[i] = max(high-low, |high-prev_close|, |low-prev_close|)`; aggregate over window: simple mean vs Wilder recursion `ATR[i] = (ATR[i-1]*(N-1) + TR[i])/N` — DIFFERENT value sequences; choice open |
| Existing H.2 record | `atr@1.0.0`: identical blocker set as SMA (§3.4): SPECIFIED, `stateful=false`, serial inputs, `period` int ≥ 1 unbounded |
| Additional conventions | (1) first-bar TR (no prev_close): `TR₀ = high - low` OR undefined; (2) aggregation form; (3) warm-up; (4) prev_close state shape |
| State | mandatory: prev_close + TR window (or prev_atr for Wilder) |
| Owner decisions needed | YES — blocking (superset of SMA's) |
| Public-API implementability | same as SMA |

---

## 4. Deep VOLUME_VALUE semantics (task §4C)

### 4.1 Type, finiteness, range — verified chain

1. HE-1: every CSV numeric passes `_parse_number` (`data_source.py:474-528`):
   strict finite decimal → `float(raw)`; NaN/Inf rejected; no rounding,
   no scaling; overflow → refusal; nonzero-source → 0.0 underflow →
   typed refusal. Result: `volume` reaches the runtime as an
   IEEE-754 double, verbatim from the file.
2. Runtime schema: `volume` may be int|float, bool banned
   (`events.py:160-164`); must satisfy `math.isfinite(float(volume))`
   and `float(volume) >= 0.0` (`events.py:165-168`).
3. Therefore the EXECUTOR receives a finite `float >= 0.0` (or an int
   that `float()` converts — §4.4). The conversion `float(...)`
   creates NO new values for the HE flow (identity) and is the SAME
   float-fixation pattern accepted for `bar_range`
   (`bar_range.py:94`) and specified for `candle_body` (HE-P4 §10.7).

### 4.2 Is zero valid? YES — and so is `-0.0`

- `0.0` is valid (`events.py:165-168`: `< 0.0` rejected, `0.0` is not);
  zero-volume bars are legal data.
- `-0.0` is ALSO valid end-to-end, verified: `_parse_number("-0.0")` →
  `-0.0` with NO underflow refusal (the HE-1-A check fires only for a
  NONZERO source decimal, `data_source.py:517-523`); runtime check
  `float(volume) < 0.0` is False for `-0.0`; `math.isfinite(-0.0)` is
  True; `validate_json_value` accepts any finite float
  (`canonical.py:46-47`). Consequence for the contract: the raw
  passthrough PRESERVES `-0.0` bit-exactly; the defensive guard
  `value < 0.0` does NOT reject it (correct — it is zero). This is
  documented behavior, NOT a defect; introducing a `-0.0 → +0.0`
  normalization would be a semantic change and is NOT proposed.
- JSON: `json.dumps(-0.0) == "-0.0"` — JSON-safe.

### 4.3 Direct float conversion — losslessness

- HE flow: `volume` is already `float` → `float(volume)` is identity —
  LOSSLESS by construction.
- Synthetic/schematic payloads may carry int (`events.py:160-164`).
  `float(v)` is exact for `|v| <= 2**53`; beyond, rounding occurs —
  verified: `float(2**53) == 2**53`, `float(2**53+1) != 2**53+1`.
  The float-fixation contract makes the output type uniform (always
  float); for the historical engine the int case never arises from
  HE-1 data (CSV → float). This is a documented conversion rule, not a
  data-loss risk in scope.

### 4.4 Large and subnormal values

- Large: any finite double up to ~1.797e308 passes validation and the
  identity passthrough; the block performs NO arithmetic → no overflow
  surface at all (unlike SMA/ATR sums).
- Subnormal: `5e-324` is finite, nonzero → passes HE-1 (underflow
  refusal fires only when the RESULT is 0.0 from a nonzero source) and
  the runtime checks; JSON-safe (`canonical.py:46-47`). Passthrough
  preserves subnormals bit-exactly.

### 4.5 Raw vs normalized/relative volume

- `volume_value` is the RAW reported volume: no scaling, no
  percentages, no log, no relation to any average or window.
- Normalized/relative volume is a DIFFERENT computation requiring
  history (a base window) and therefore state; the accepted catalog
  already RESERVES that space: `relative_volume@1.0.0` (params
  `window`, `spike_factor`), `obv@1.0.0`, `turnover@1.0.0` — all
  SPECIFIED with serial semantics and blocked for streaming
  implementation for the same reasons as sma/atr (§3.4). Implementing
  a relative-volume computation inside `volume_value` would
  (a) duplicate a SPECIFIED contract and (b) require blocked state —
  forbidden. `volume_value` must remain raw; the distinction is fixed
  in purpose and usage_constraints (§7.10).

### 4.6 Units, scaling, market-specific interpretation

- NO units semantics exists anywhere in the verified chain: the CSV
  column `volume` has no declared meaning (HE-1 §3.2 format only);
  `HistoricalBar` carries no lot/share/contract metadata; the runtime
  schema is unit-free. Any "lots", "shares", "contracts", currency or
  lot-size interpretation would be INVENTED semantics not guaranteed
  by the source data — explicitly avoided. Fixed by usage constraint
  `NO_UNITS_INTERPRETATION` and purpose wording (§7.10).

### 4.7 Addressability — why this block exists at all

DecisionEngine conditions bind to block OUTPUT keys only
(`condition_evaluator.py:209-215`; `decision_input.py:84-96`); raw
payload fields are unreachable. No accepted entry outputs raw per-bar
volume (§2.6). Hence `volume_value` is the SOLE pathway that makes
`bar.volume` usable by future definitions — its value is
addressability + explicit type fixation, not transformation. This is
also exactly the role described by the accepted HE-P4 §4.4.

---

## 5. Ranking table with rationale

Criteria per task §4D (1-5 each; max 35). "Blocked" candidates are
scored as-if their owner decisions existed, then flagged.

| # | Candidate | Practical value | Contract simplicity | No look-ahead | Determinism | Testability | H2/H3 compatibility | Protected-arch risk | Σ | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | **VOLUME_VALUE** | 4 | 5 | 5 | 5 | 5 | 5 | 5 | **34** | READY — no owner decisions |
| 2 | CANDLE_DIRECTION | 4 | 4 | 5 | 5 | 5 | 5 | 5 | 33 | READY after 2 wording decisions (family, neutral-class) |
| 3 | CLOSE_POSITION | 5 | 2 | 5 | 5 | 4 | 5 | 5 | 31 | BLOCKED — degenerate-bar owner decision |
| 4 | SMA | 5 | 1 | 5 | 4 | 3 | 2 | 3 | 23 | BLOCKED — new H.2 version/path decisions |
| 5 | ATR | 4 | 1 | 5 | 4 | 3 | 2 | 3 | 22 | BLOCKED — superset of SMA decisions |

Rationale for non-obvious scores:
- **VOLUME_VALUE practical value 4 (not 5)**: the value is
  addressability and type fixation (§4.7), not transformation;
  conditions CAN be written without volume today, but volume-based
  research cannot proceed at all without it — hence still the highest
  readiness×value product.
- **CANDLE_DIRECTION simplicity 4**: the formula is trivial, but a
  discrete directional value demands explicit neutral-class and
  NOT_BUY_OR_SELL documentation, and the family is an open owner
  choice (§3.2).
- **CLOSE_POSITION**: highest analytical value (normalized [0,1])
  but its contract is undefined until the degenerate-bar decision
  exists — simplicity 2, and the decision MUST NOT be silently assumed.
- **SMA/ATR compatibility 2, risk 3**: the runtime mechanisms exist,
  but implementation requires NEW H.2 record versions (stateful
  contract, bounded period, conventions) — a materially larger
  decision surface touching catalog semantics; risk to PROTECTED
  architecture remains zero, but the decision risk is real, hence not
  5.

---

## 6. Recommendation — exactly one

**The next production computation block after CANDLE_BODY is
`VOLUME_VALUE`.**

Why (criteria-linked):
1. It is the ONLY candidate whose contract is fully closed today:
   one formula, one input, zero parameters, zero state, zero history,
   zero conventions — no owner decision is required before
   implementation (§3.1, §4).
2. Its numeric surface is provably closed (§4): identity on a
   validated finite `>= 0.0` double; no arithmetic → no overflow/NaN/
   underflow surface; `-0.0`/subnormal/large behavior fixed and
   documented.
3. Its role is unique and non-duplicating: the only route by which
   any future condition can use `bar.volume` (§4.7); the volume-family
   SPECIFIED entries are not raw-volume blocks and are blocked anyway.
4. Testability and delivery risk mirror the ACCEPTED HE-P3 precedent
   almost 1:1 (§2.9, §7.11) — the lowest-risk possible next step while
   HE-P5 (CANDLE_BODY) is in flight elsewhere.
5. It keeps the stateful machinery untouched: SMA/ATR (and the wider
   family of 14 SPECIFIED serial blocks named by accepted HE-P4 §9)
   stay reserved for their dedicated contract-decision tasks.

Why not the others (once more, explicitly):
- CANDLE_DIRECTION — implementable, but consumes two owner wording
  decisions that VOLUME_VALUE does not need; queued next.
- CLOSE_POSITION — blocked by a required owner decision; the audit
  does NOT assume the `None` option even though HE-P4 recommends it.
- SMA/ATR — blocked by existing SPECIFIED records and missing
  contract decisions; implementing them now would either fail core
  registration or require contract mutation that `promote()` forbids.

### 6.3 Open owner decisions that this audit does NOT assume

1. CLOSE_POSITION behavior at `high == low` (None vs fixed value vs
   fail-closed).
2. SMA/ATR path: new versions (stateful contract, bounded `period`,
   warm-up, summation/aggregation conventions) vs new block_ids vs
   rejection.
3. CANDLE_DIRECTION family (`momentum` proposed) and final
   neutral-class wording.
None of these blocks VOLUME_VALUE; all are listed for the owner.

---

## 7. Implementation-ready contract — HE-P7 draft for `volume_value`

**Status: specification DRAFT (not code). The file
`historical_engine/production_blocks/volume_value.py` does NOT exist
at this baseline and is NOT created by this task.**

### 7.1 Identity

| Field | Value | Basis |
|---|---|---|
| block_id | `volume_value` | free in the accepted catalog (verified against all 31 entries) |
| block_version | `1.0.0` | `require_semver` |
| contract_version | `block_contract_v1` | only accepted value (`model.py:297-303`) |
| family | `volume` | exists (`model.py:58-67`); unambiguous for raw volume |

### 7.2 Output

| Field | Value |
|---|---|
| output key (exactly one) | `volume_value` |
| value type | `float` (IEEE-754 double), always — int payloads converted by fixation |
| allowed range | `[0.0, +inf)` mathematically; observed: `[0.0, finite]` — any finite `>= 0.0` double incl. `0.0`, `-0.0`, subnormals |

### 7.3 Executor fields

| Field | Value |
|---|---|
| `outputs` | `("volume_value",)` |
| `param_names` | `()` |
| `stateful` | `False`; no `initial_state` |
| `execute` | pure function of `context.event.payload["bar"]` |
| `description` | "volume_value = float(volume) (raw reported volume as a deterministic computed variable; NOT trading logic)" |

### 7.4 Parameters / state / history

None. `param_specs=[]`; `state_requirements=[]` (consistent with
`stateful=false`, `model.py:265-272`); `required_history_hint=0`
(`model.py:256-258`). The block is fully defined by the current bar.

### 7.5 Formula (exactly one)

```
value = float(context.event.payload["bar"]["volume"])
```

No rounding, no scaling, no percentages, no units, no comparison, no
normalization of any kind (§4.5-§4.6).

### 7.6 Event and result guards (defensive, unreachable in HE flow)

1. Event-type guard (pattern of accepted HE-P4 §10.6): event type
   other than `BAR_CLOSED` → `BlockExecutionError` with a typed
   message (fail-closed at the contract boundary).
2. Result guard (pattern of `bar_range.py:95-97`):
   `not math.isfinite(value) or value < 0.0` → `BlockExecutionError`.
   NOTE (verified, §4.2): `-0.0` passes `value < 0.0` (False) — the
   passthrough preserves it bit-exactly; this is FIXED, documented
   behavior, not an omission.
3. No other failure surface exists; any exception is wrapped by the
   core into `BlockExecutionError` (`instance.py:621-629`) and the
   event is rejected whole, transactionally (`instance.py:43-51`).

### 7.7 Edge cases (exhaustive, verified)

| Case | Input | Output | Basis |
|---|---|---|---|
| Zero volume | `0.0` | `0.0` float | `events.py:165-168` |
| Negative zero | `-0.0` | `-0.0` (preserved) | §4.2 |
| Subnormal | `5e-324` | `5e-324` (preserved) | §4.4 |
| Huge | `1e308` | `1e308` (preserved) | §4.4 |
| Int payload (synthetic) | `170` | `170.0` float | §4.3; `events.py:160-164` |
| Int ≥ 2^53 (synthetic only) | `2**53+1` | float, ROUNDED — documented conversion rule | §4.3 |
| Bool volume | — | rejected UPSTREAM (`events.py:160-164`); never reaches executor | — |
| NaN/Inf | — | rejected UPSTREAM; never reaches executor | `events.py:165-168` |
| Non-BAR_CLOSED event | — | `BlockExecutionError` (guard §7.6.1) | §7.6 |

### 7.8 Fail-closed levels (unchanged from accepted HE-P2/P4 §10.8)

(1) payload validated twice before the executor (HE-1 + `events.py`);
(2) core JSON-validates outputs (`instance.py:642-648`); (3) any
exception → `BlockExecutionError` → whole-event transactional refusal.
No additional handling may be added.

### 7.9 Registration and wiring (existing public APIs only)

1. Owner registers the H.2 record (§7.10) in the REAL
   `BlockRegistry(allow_fixtures=False)` (`registry.py:39-61`).
2. `register_production_executors((VOLUME_VALUE_EXECUTOR,), ...)` —
   HE-P1 helper (`registration.py:73`), which delegates every
   compatibility check to `ExecutiveBlockRegistry.register`
   (`blocks.py:130-198`).
3. Wire via `VirtualRunConfig.specification_registry /
   executive_registry` (`virtual_integration.py:264-268`); run on a
   real HE-1 dataset as a separate integration task (HE-P3 T29-T31
   pattern).
4. Structural rules of HE-P1/HE-P3 apply to the future module:
   package file inventory, import allowlist (`strategy_runtime.blocks`
   + stdlib `math`), module-level declarations, no module globals
   beyond the frozen executor instance, no registration at import.

### 7.10 H.2 record draft (format `block_catalog_v1`, 16 keys)

```json
{
  "block_id": "volume_value",
  "block_version": "1.0.0",
  "contract_version": "block_contract_v1",
  "family": "volume",
  "purpose": "Computational production block of the historical engine: deterministic RAW reported volume of the validated BAR_CLOSED payload, volume_value = float(volume). Addressability-only variable for future DecisionDefinition condition bindings (raw payload is unreachable by conditions). NOT normalized, NOT relative, NOT a threshold, NOT trading logic, NOT a signal, NOT BUY/SELL; no units semantics; no comparison to any average or window (relative_volume/turnover/obv remain separate SPECIFIED contracts).",
  "inputs": ["BAR_CLOSED"],
  "outputs": ["volume_value"],
  "param_specs": [],
  "required_history_hint": 0,
  "stateful": false,
  "state_requirements": [],
  "historical_engine_compatibility": {
    "supported": false,
    "engines": [],
    "notes": "Implemented via Stage H.3 BlockExecutor (ExecutiveBlockRegistry); engine support is claimed only after the owner's acceptance audit (status promote is a separate decision)."
  },
  "usage_constraints": [
    "COMPUTATION_ONLY",
    "NOT_TRADING_LOGIC",
    "NOT_A_SIGNAL",
    "NOT_BUY_OR_SELL_DECISION",
    "NO_THRESHOLD_IN_BLOCK",
    "NO_PARAMETER_OPTIMIZATION",
    "RAW_VOLUME_NO_SCALING",
    "NO_UNITS_INTERPRETATION",
    "NO_RELATIVE_OR_WINDOW_SEMANTICS",
    "PRESERVES_NEGATIVE_ZERO_BIT_EXACT"
  ],
  "status": "IMPLEMENTED",
  "fixture": false,
  "implementation_ref": "historical_engine/production_blocks/volume_value.py::VOLUME_VALUE_EXECUTOR"
}
```

`implementation_ref` is an AGREED PLANNED path (semantics accepted
HE-P2-A1/HE-P4 §10.10); the file does not exist at this baseline.

### 7.11 Negative and positive test matrix draft (HE-P3 pattern)

1. Formula: typical positive volume; zero volume → `0.0`; int payload
   → float result; identity vs payload byte-exact.
2. `-0.0` end-to-end → output `-0.0` preserved (bit-exact; guard does
   not reject).
3. Subnormal volume → preserved; JSON-safe.
4. Large magnitude (`1e308`) → finite, preserved, no overflow.
5. Result contract: exactly one key `{"volume_value"}`; type float;
   JSON-safe.
6. Stateless: any `next_state` → core rejection (`instance.py:663-668`).
7. Params: extra/missing profile params → `DefinitionProfileMismatch`
   (empty contract passes — HE-P3 T27/T28 pattern).
8. Determinism: repeated computation identical (HE-P3 T13); two full
   HE-3 runs → identical digests (HE-P3 T31 pattern).
9. Transactionality: injected executor failure → event rejected whole,
   state/journal unchanged, redelivery allowed (HE-P3 T17 pattern).
10. Registration negative branches: unknown block_id, version
    mismatch, SPECIFIED status, fixture in working registry, duplicate
    registration, wrong outputs, stateful mismatch (HE-P3 T14/T18-T25
    patterns).
11. `implementation_ref` resolves to the real frozen instance
    (HE-P3 T26 pattern).
12. Event guard: non-BAR_CLOSED → `BlockExecutionError` (§7.6.1).
13. AST/structural boundaries of the module (HE-P3 T32 + HE-P3-A1
    rules): only allowed imports; no random/uuid/secrets/time/network/
    FS/subprocess; no module globals beyond the executor instance.
14. HE-4 reflection of the run per the accepted HE-P2 §8.4 pattern
    (taxonomies + `result_sha256`; raw outputs NOT collected).

### 7.12 Catalog update requirements (owner-only)

The catalog change is a separate OWNER step after implementation
acceptance (HE-P3 workflow §§4.1-4.5 of PRODUCTION_BLOCK_CATALOG.md):
add the §7.10 record, set status `IMPLEMENTED` with the real
`implementation_ref`, record owner metadata and test evidence in §5 of
the catalog document. This audit creates NO catalog entries.

### 7.13 Explicitly out of scope for the future implementation

Thresholds, comparisons to averages/windows, any scaling or units,
relative/normalized volume, any state, any parameters, any trading
semantics, changes to HE-1-HE-5, HE-P1-HE-P5, H2-H7.6, strategies,
DecisionEngine, SignalInterpreter, RiskGate.

---

## 8. Protected-surface and safety statement

- No code, tests, catalog entries, or runtime behavior are created,
  modified, or deleted by this audit. The single new file is this
  document. `git status --porcelain` at delivery shows exactly one
  untracked file and zero modifications (verified, §9).
- No protected surface is touched: H2-H7.5, H7.6/R2-R8, HE-1-HE-5,
  HE-P1-HE-P5, strategies, DecisionEngine, SignalInterpreter,
  RiskGate, thresholds/filters — untouched; no history mechanism, no
  payload schema extension (BAR_KEYS stays closed), no catalog record
  mutation (bitwise promote rule respected).
- Execution stays disabled: `execution_enabled=False` (HE-3);
  no VirtualOrder/VirtualFill; no live/broker path; no profitability
  computation, optimization, thresholds, BUY/SELL rules, or filters.
- No owner decision is silently assumed: §6.3 lists all open decisions
  (CLOSE_POSITION degenerate-bar behavior incl. the `None` option that
  HE-P4 merely RECOMMENDS; SMA/ATR versioning paths; CANDLE_DIRECTION
  family/wording). VOLUME_VALUE requires none of them.
- No candidate is declared implemented or registered; the §7 contract
  is a draft for a separate implementation task.

## 9. Baseline / final HEAD and SHA-256

- Baseline (task §1): `dd666435caa5e28f6de5aa6bfd30998346f0b7cc`.
- Final HEAD: `dd666435caa5e28f6de5aa6bfd30998346f0b7cc` (unchanged —
  no git operations were performed).
- Delivery verification: exactly one new Markdown file (this
  document); no modified/deleted files; no code or test changes; no
  generated artifacts inside the repository.
- SHA-256 of the delivered document: recorded in the delivery report
  accompanying this file (a file cannot contain its own hash); it is
  computed over the exact bytes of
  `HE_P6_NEXT_COMPUTATION_BLOCK_AUDIT.md` as shipped inside
  `HE_P6_NEXT_COMPUTATION_BLOCK_AUDIT.zip`.
- All claims are verified against the sources at the baseline with the
  exact references of §2; negative claims ("not used", "does not
  exist", "free block_id") are verified by search (grep) across the
  corresponding packages and the accepted 31-entry catalog.
