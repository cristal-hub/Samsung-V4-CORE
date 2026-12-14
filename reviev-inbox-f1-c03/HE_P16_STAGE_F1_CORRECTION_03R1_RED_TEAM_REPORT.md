# HE-P16 STAGE F1 — CORRECTION 03R.1 — RED TEAM REPORT
## Adversarial набор 03R (57) + новые кейсы 03R.1 (8) = 65 кейсов

Дата генерации: 2026-12-14T17:12:47Z. Отчёт СГЕНЕРИРОВАН из фактического
JSON-вывода исполняемого red-team скрипта (не входит в поставку);
результаты не редактировались вручную. Все атаки фактически
исполнены против review-копии с исправлением 03R.1. Кейсы
RT-58…RT-64 — атаки на не-барную связку пяти полей witness'а;
RT-65 — повторное наблюдение (replay). RT-26 — честная граница
(содержимо-идентичный перенос между прогонами; DOCUMENTED).

## Итог

| Вердикт | Значение | Количество |
|---|---|---|
| DETECTED | атака отказана/обнаружена | 56 |
| CONTROL_OK | позитивный контроль | 8 |
| DOCUMENTED | задокументированная граница | 1 |
| BYPASS | необъявленный эффект | 0 |
| **Всего** | | **65** |

Exit code скрипта: 0 (BYPASS/HARNESS отсутствуют).

## По-кейсовый журнал

| ID | Семейство | Слой | Действие атакующего | Ожидаемый результат | Фактический результат | Reason code | Вердикт |
|---|---|---|---|---|---|---|---|
| RT-01 | B-5 witness | 1 | genuine observe after real processing (control) | certificate returned, journal 1:1 | certificate event_id=bar_closed-000003-466046accc477c7f | - | **CONTROL_OK** |
| RT-02 | B-5 witness | 2 | observe forged payload with same trace identity + real outcome (PoC-5a) | PARITY_RUNTIME_WITNESS_MISMATCH, journal unchanged | CarrierIntegrationError/PARITY_RUNTIME_WITNESS_MISMATCH | PARITY_RUNTIME_WITNESS_MISMATCH | **DETECTED** |
| RT-03 | B-5 witness | 2 | observe forged with ONLY volume different | PARITY_RUNTIME_WITNESS_MISMATCH | CarrierIntegrationError/PARITY_RUNTIME_WITNESS_MISMATCH | CarrierIntegrationError/PARITY_RUNTIME_WITNESS_MISMATCH | **DETECTED** |
| RT-04 | B-5 witness | 2 | observe event N after instance committed N+1 (stale witness) | PARITY_RUNTIME_WITNESS_MISMATCH | CarrierIntegrationError/PARITY_RUNTIME_WITNESS_MISMATCH | CarrierIntegrationError/PARITY_RUNTIME_WITNESS_MISMATCH | **DETECTED** |
| RT-05 | B-5 witness | 2 | observe via certification-passing trace after instance reset (no committed state) | PARITY_RUNTIME_WITNESS_MISMATCH | CarrierIntegrationError/PARITY_RUNTIME_WITNESS_MISMATCH | CarrierIntegrationError/PARITY_RUNTIME_WITNESS_MISMATCH | **DETECTED** |
| RT-06 | B-5 witness | 2 | observe never-processed event with fabricated outcome | TRACE_RECORD_NOT_FOUND (certification layer first) | EventCertificationError/TRACE_RECORD_NOT_FOUND | EventCertificationError/TRACE_RECORD_NOT_FOUND | **DETECTED** |
| RT-07 | B-5 witness (self-review extension) | 2 | non-bar event substitution (same seq, different event_id) | PARITY_RUNTIME_WITNESS_MISMATCH | CarrierIntegrationError/PARITY_RUNTIME_WITNESS_MISMATCH | CarrierIntegrationError/PARITY_RUNTIME_WITNESS_MISMATCH | **DETECTED** |
| RT-08 | T5.6 outcome type | 2 | observe with SimpleNamespace outcome | SINK_OUTCOME_SHAPE_INVALID | CarrierIntegrationError/SINK_OUTCOME_SHAPE_INVALID | CarrierIntegrationError/SINK_OUTCOME_SHAPE_INVALID | **DETECTED** |
| RT-09 | crash-window OPTION A | 1 | manual window completion with REAL outcome (OD-F1-C01-01) | certificate returned; no auto-repair | ok=True | - | **CONTROL_OK** |
| RT-10 | B-5/B-6 correlation witness | 2 | correlate while live instance is ahead of the tape (window) | CORRELATION_LAST_BAR_WITNESS_MISMATCH | CorrelationMismatchError/CORRELATION_LAST_BAR_WITNESS_MISMATCH | CORRELATION_LAST_BAR_WITNESS_MISMATCH | **DETECTED** |
| RT-11 | B-1 construction | 2 | AcceptedBarParity(...) without trust token | TypeError (missing required arg) | TypeError/- | TypeError/- | **DETECTED** |
| RT-12 | B-1 construction | 2 | ctor with wrong/fresh token instances (4 variants) | PARITY_TRUST_TOKEN_INVALID on all | CarrierIntegrationError/PARITY_TRUST_TOKEN_INVALID; CarrierIntegrationError/PARITY_TRUST_TOKEN_INVALID; CarrierIntegrationError/PARITY_TRUST_TOKEN_INVALID; Carr | PARITY_TRUST_TOKEN_INVALID | **DETECTED** |
| RT-13 | B-1 inheritance | 2 | subclass with shadowed property, slots filled layer-3 | PARITY_OBSERVATION_UNTRUSTED (exact-type check) | CorrelationMismatchError/PARITY_OBSERVATION_UNTRUSTED | CorrelationMismatchError/PARITY_OBSERVATION_UNTRUSTED | **DETECTED** |
| RT-14 | B-1 construction | 2 | object.__new__ empty instance into tape | typed refusal (closed dict), NOT raw AttributeError | CorrelationMismatchError/CORRELATION_PARITY_COVERAGE_MISMATCH | CORRELATION_PARITY_COVERAGE_MISMATCH | **DETECTED** |
| RT-15 | B-2/B-4 layer-3 | 3 | private-token self-consistent forgery of tail position | refused by ANY defense layer (payload compare / journal tail / witness) | CorrelationMismatchError/CORRELATION_PAYLOAD_MISMATCH | CORRELATION_PAYLOAD_MISMATCH | **DETECTED** |
| RT-16 | B-2 mutation | 1 | obs._open = x and obs.open = x | AttributeError both; observation bitwise unchanged | _open:AttributeError/-; open:AttributeError/- | AttributeError | **DETECTED** |
| RT-17 | B-2 mutation | 2 | object.__setattr__ silent write, then correlation | write possible (documented), correlation refuses PARITY_INTEGRITY_MISMATCH | write=True; correlate=CorrelationMismatchError/PARITY_INTEGRITY_MISMATCH | PARITY_INTEGRITY_MISMATCH | **DETECTED** |
| RT-18 | B-2 mutation (slot descriptor) | 2 | type(obs)._close.__set__(obs, v) — bypass of __setattr__ | correlation refuses PARITY_INTEGRITY_MISMATCH | CorrelationMismatchError/PARITY_INTEGRITY_MISMATCH | PARITY_INTEGRITY_MISMATCH | **DETECTED** |
| RT-19 | B-2/B-3 TOCTOU | 2 | verify VERIFIED, then mutate, then verify again | first VERIFIED; second refuses PARITY_INTEGRITY_MISMATCH | first=VERIFIED; second=CorrelationMismatchError/PARITY_INTEGRITY_MISMATCH | PARITY_INTEGRITY_MISMATCH | **DETECTED** |
| RT-20 | B-3 live journal | 2 | mutate element INSIDE live journal, correlate(None) | PARITY_INTEGRITY_MISMATCH | CorrelationMismatchError/PARITY_INTEGRITY_MISMATCH | PARITY_INTEGRITY_MISMATCH | **DETECTED** |
| RT-21 | B-4 layer-3 journal swap | 3 | object.__setattr__(carrier, '_parity', foreign genuine tape) | journal correspondence / witness refuses | swap=True; correlate=CorrelationMismatchError/CORRELATION_LAST_BAR_WITNESS_MISMATCH | CORRELATION_LAST_BAR_WITNESS_MISMATCH | **DETECTED** |
| RT-22 | B-4 layer-3 reorder | 3 | live journal swapped with self (reversed order) | CORRELATION_PARITY_COVERAGE_MISMATCH | CorrelationMismatchError/CORRELATION_PARITY_COVERAGE_MISMATCH | CORRELATION_PARITY_COVERAGE_MISMATCH | **DETECTED** |
| RT-23 | B-4 carrier guard | 1 | plain assignment to ALL 11 protected attrs | AttributeError on each; state bitwise unchanged | _parity=ok; _certificates=ok; _state=ok; _document=ok; _instance=ok; _runtime_instance_id=ok; _execution_run_id=ok; _instrument_id=ok; _stream_epoch=ok; _anchor | AttributeError | **DETECTED** |
| RT-24 | B-4/B-6 external tape | 2 | run-A certs+tape+report against run-B carrier (same identity strings, different data) | CORRELATION_PARITY_JOURNAL_MISMATCH / CORRELATION_LAST_BAR_WITNESS_MISMATCH | CorrelationMismatchError/CORRELATION_PARITY_JOURNAL_MISMATCH | CORRELATION_PARITY_JOURNAL_MISMATCH | **DETECTED** |
| RT-25 | B-6 fresh contour | 2 | run-A artifacts against a contour that never ran | progression/witness refuses | CorrelationMismatchError/CORRELATION_PROGRESSION_MISMATCH | CORRELATION_PROGRESSION_MISMATCH | **DETECTED** |
| RT-26 | B-6 identical-data reuse | 2 | run-A tape against run-B correlation (identical data, same identity strings) | DOCUMENTED: passes iff content-identical with the live journal; divergent data refused (see RT-24) | correlated=True | - | **DOCUMENTED** |
| RT-27 | B-4 external element | 2 | one foreign-contour genuine observation inside the tape | CORRELATION_PARITY_COVERAGE_MISMATCH (provenance) | CorrelationMismatchError/CORRELATION_PARITY_COVERAGE_MISMATCH | CORRELATION_PARITY_COVERAGE_MISMATCH | **DETECTED** |
| RT-28 | B-4 empty tape | 2 | parity_records=() with non-empty certificates | CORRELATION_PARITY_COVERAGE_MISMATCH | CorrelationMismatchError/CORRELATION_PARITY_COVERAGE_MISMATCH | CORRELATION_PARITY_COVERAGE_MISMATCH | **DETECTED** |
| RT-29 | B-7 whole log | 2 | certificates of foreign contour (PoC-4b) | CORRELATION_CERTIFICATE_CARRIER_MISMATCH | CorrelationMismatchError/CORRELATION_CERTIFICATE_CARRIER_MISMATCH | CORRELATION_CERTIFICATE_CARRIER_MISMATCH | **DETECTED** |
| RT-30 | B-7 single | 2 | ONE foreign certificate at position 2 | CORRELATION_CERTIFICATE_CARRIER_MISMATCH | CorrelationMismatchError/CORRELATION_CERTIFICATE_CARRIER_MISMATCH | CORRELATION_CERTIFICATE_CARRIER_MISMATCH | **DETECTED** |
| RT-31 | B-7 mixed | 2 | mixed log (foreign at positions 1 and 3) | CORRELATION_CERTIFICATE_CARRIER_MISMATCH | CorrelationMismatchError/CORRELATION_CERTIFICATE_CARRIER_MISMATCH | CORRELATION_CERTIFICATE_CARRIER_MISMATCH | **DETECTED** |
| RT-32 | B-7 all-foreign | 2 | foreign certs + foreign tape + foreign report vs this carrier | CORRELATION_CERTIFICATE_CARRIER_MISMATCH | CorrelationMismatchError/CORRELATION_CERTIFICATE_CARRIER_MISMATCH | CORRELATION_CERTIFICATE_CARRIER_MISMATCH | **DETECTED** |
| RT-33 | B-8 zero comparisons | 2 | empty DELIVERED report + fresh contour (PoC-6b) | CORRELATION_NO_PARITY_COMPARISON | CarrierIntegrationError/CORRELATION_NO_PARITY_COMPARISON | CORRELATION_NO_PARITY_COMPARISON | **DETECTED** |
| RT-34 | B-8 zero comparisons | 2 | report with ONLY non-BAR records for the instrument | CORRELATION_NO_PARITY_COMPARISON | CarrierIntegrationError/CORRELATION_NO_PARITY_COMPARISON | CORRELATION_NO_PARITY_COMPARISON | **DETECTED** |
| RT-35 | multi-segment control | 1 | genuine restart + concatenation (OPTION A) | CORRELATED/VERIFIED with runtime witness | ok=True | - | **CONTROL_OK** |
| RT-36 | multi-segment head mutation | 2 | in-place mutation of HISTORICAL head observation | PARITY_INTEGRITY_MISMATCH (digest) | CorrelationMismatchError/PARITY_INTEGRITY_MISMATCH | PARITY_INTEGRITY_MISMATCH | **DETECTED** |
| RT-37 | multi-segment swap | 2 | segment tapes concatenated in wrong order | CORRELATION_PARITY_COVERAGE_MISMATCH (binding) | CorrelationMismatchError/CORRELATION_PARITY_COVERAGE_MISMATCH | CORRELATION_PARITY_COVERAGE_MISMATCH | **DETECTED** |
| RT-38 | multi-segment duplicate | 2 | segment 1 tape duplicated instead of segment 2 | coverage/journal refusal | CorrelationMismatchError/CORRELATION_PARITY_COVERAGE_MISMATCH | CORRELATION_PARITY_COVERAGE_MISMATCH | **DETECTED** |
| RT-39 | multi-segment delete | 2 | segment 1 tape removed (short concat) | CORRELATION_PARITY_COVERAGE_MISMATCH (length) | CorrelationMismatchError/CORRELATION_PARITY_COVERAGE_MISMATCH | CORRELATION_PARITY_COVERAGE_MISMATCH | **DETECTED** |
| RT-40 | multi-segment foreign head | 2 | foreign genuine tape as historical head | refusal (provenance/binding) | CorrelationMismatchError/CORRELATION_PARITY_COVERAGE_MISMATCH | CORRELATION_PARITY_COVERAGE_MISMATCH | **DETECTED** |
| RT-41 | restore order | 2 | carrier restore against instance at DIFFERENT cursor | CONTOUR_RESTORE_CURSOR_MISMATCH | CarrierIntegrationError/CONTOUR_RESTORE_CURSOR_MISMATCH | CarrierIntegrationError/CONTOUR_RESTORE_CURSOR_MISMATCH | **DETECTED** |
| RT-42 | restore repeat | 2 | two consecutive restore attempts on mismatched pair | CONTOUR_RESTORE_CURSOR_MISMATCH both; state stable | CarrierIntegrationError/CONTOUR_RESTORE_CURSOR_MISMATCH; CarrierIntegrationError/CONTOUR_RESTORE_CURSOR_MISMATCH | CONTOUR_RESTORE_CURSOR_MISMATCH | **DETECTED** |
| RT-43 | serialization tamper | 2 | as_dict() form with one replaced field | PARITY_RESTORE_INTEGRITY_MISMATCH | CarrierIntegrationError/PARITY_RESTORE_INTEGRITY_MISMATCH | CarrierIntegrationError/PARITY_RESTORE_INTEGRITY_MISMATCH | **DETECTED** |
| RT-44 | serialization shape | 2 | 5 malformed serialized forms (schema/keys/digest/NaN) | PARITY_RESTORE_SHAPE_INVALID on all | CarrierIntegrationError/PARITY_RESTORE_SHAPE_INVALID; CarrierIntegrationError/PARITY_RESTORE_SHAPE_INVALID; CarrierIntegrationError/PARITY_RESTORE_SHAPE_INVALID | PARITY_RESTORE_SHAPE_INVALID | **DETECTED** |
| RT-45 | serialization control | 1 | genuine as_dict() -> restore_trusted_parity -> correlate | VERIFIED (legitimate restart path) | ok=True | - | **CONTROL_OK** |
| RT-46 | layer-3 class patch | 3 | AcceptedBarParity.open property monkeypatched | refusal (documented actual behavior, not claimed protection) | CorrelationMismatchError/PARITY_INTEGRITY_MISMATCH | PARITY_INTEGRITY_MISMATCH | **DETECTED** |
| RT-47 | layer-3 module swap | 3 | module attribute AcceptedBarParity replaced | fail-closed refusal (documented actual behavior) | CorrelationMismatchError/CORRELATION_PARITY_COVERAGE_MISMATCH | CORRELATION_PARITY_COVERAGE_MISMATCH | **DETECTED** |
| RT-48 | serialization bypass | 2 | pickle round-trip and deepcopy of observation | both refuse (setattr-guarded reconstruction impossible) | pickle=AttributeError/-; deepcopy=AttributeError/- | AttributeError | **DETECTED** |
| RT-49 | malformed report | 2 | non-DeliveryReport object and non-DELIVERED status | CORRELATION_REPORT_NOT_DELIVERED both | CarrierIntegrationError/CORRELATION_REPORT_NOT_DELIVERED; CarrierIntegrationError/CORRELATION_REPORT_NOT_DELIVERED | CORRELATION_REPORT_NOT_DELIVERED | **DETECTED** |
| RT-50 | determinism control | 1 | two identical correlations | bitwise-identical VERIFIED summaries | - | - | **CONTROL_OK** |
| RT-51 | factory guards (03R) | 2 | private factory with synthetic payload carrier / outcome | SINK_EVENT_NOT_RUNTIME_EVENT / SINK_OUTCOME_SHAPE_INVALID | CarrierIntegrationError/SINK_EVENT_NOT_RUNTIME_EVENT; CarrierIntegrationError/SINK_OUTCOME_SHAPE_INVALID | - | **DETECTED** |
| RT-52 | fail-closed state | 2 | repeated substituted observes | state bitwise identical after each refusal | stable | - | **DETECTED** |
| RT-53 | cross-epoch substitution | 2 | epoch-2 genuine tape into epoch-1 correlation | CORRELATION_PARITY_COVERAGE_MISMATCH | CorrelationMismatchError/CORRELATION_PARITY_COVERAGE_MISMATCH | CORRELATION_PARITY_COVERAGE_MISMATCH | **DETECTED** |
| RT-54 | cross-instrument tape | 2 | instrument-B observation at position 0 of contour A | CORRELATION_PARITY_COVERAGE_MISMATCH | CorrelationMismatchError/CORRELATION_PARITY_COVERAGE_MISMATCH | CORRELATION_PARITY_COVERAGE_MISMATCH | **DETECTED** |
| RT-55 | B-3 swap | 2 | two genuine observations swapped | CORRELATION_PARITY_COVERAGE_MISMATCH (binding) | CorrelationMismatchError/CORRELATION_PARITY_COVERAGE_MISMATCH | CORRELATION_PARITY_COVERAGE_MISMATCH | **DETECTED** |
| RT-56 | provenance control | 1 | all six provenance fields per position (genuine run) | observation == certificate == carrier | - | - | **CONTROL_OK** |
| RT-57 | witness control | 1 | last observation == instance committed last_bar | all five fields equal | - | - | **CONTROL_OK** |
| RT-58 | 03R.1 non-bar 5-field bind | 2 | non-bar substitution of event_type with real outcome | PARITY_RUNTIME_WITNESS_MISMATCH | CarrierIntegrationError/PARITY_RUNTIME_WITNESS_MISMATCH | PARITY_RUNTIME_WITNESS_MISMATCH | **DETECTED** |
| RT-59 | 03R.1 non-bar 5-field bind | 2 | non-bar substitution of event_time with real outcome | PARITY_RUNTIME_WITNESS_MISMATCH | CarrierIntegrationError/PARITY_RUNTIME_WITNESS_MISMATCH | PARITY_RUNTIME_WITNESS_MISMATCH | **DETECTED** |
| RT-60 | 03R.1 non-bar 5-field bind | 2 | non-bar substitution of source with real outcome | PARITY_RUNTIME_WITNESS_MISMATCH | CarrierIntegrationError/PARITY_RUNTIME_WITNESS_MISMATCH | PARITY_RUNTIME_WITNESS_MISMATCH | **DETECTED** |
| RT-61 | 03R.1 non-bar control | 1 | genuine non-bar observe with real outcome | None returned; contour commits | ok=True | - | **CONTROL_OK** |
| RT-62 | 03R.1 non-bar 5-field bind | 2 | non-bar substitution of event_id with real outcome | PARITY_RUNTIME_WITNESS_MISMATCH | CarrierIntegrationError/PARITY_RUNTIME_WITNESS_MISMATCH | PARITY_RUNTIME_WITNESS_MISMATCH | **DETECTED** |
| RT-63 | 03R.1 missing last_event | 2 | observe after instance reset (no last_event) | PARITY_RUNTIME_WITNESS_MISMATCH | CarrierIntegrationError/PARITY_RUNTIME_WITNESS_MISMATCH | PARITY_RUNTIME_WITNESS_MISMATCH | **DETECTED** |
| RT-64 | 03R.1 sequence bind | 2 | same identity, sequence+1, after legit commit | PARITY_RUNTIME_WITNESS_MISMATCH | CarrierIntegrationError/PARITY_RUNTIME_WITNESS_MISMATCH | PARITY_RUNTIME_WITNESS_MISMATCH | **DETECTED** |
| RT-65 | 03R.1 re-observe replay | 2 | identical identity re-observe at same cursor | CONTOUR_SEQUENCE_CONTINUITY_MISMATCH | CarrierIntegrationError/CONTOUR_SEQUENCE_CONTINUITY_MISMATCH | CONTOUR_SEQUENCE_CONTINUITY_MISMATCH | **DETECTED** |

## B-1…B-8 (повторная проверка 03R.1)

Все 8 семейств остаются DETECTED (см. кейсы RT-11…RT-34);
multi-segment/persistence/restore — RT-35…RT-45; layer-3 —
RT-15/21/22/46/47/48. Кейсы 03R.1: RT-58 (event_type), RT-59
(event_time), RT-60 (source), RT-61 (positive control), RT-62
(event_id), RT-63 (missing last_event), RT-64 (sequence bind),
RT-65 (replay).

## Ограничение

Внутренний red-team выполнен тем же исполнителем, что писал
код; независимая сертификация НЕ заявляется. Решение о приёмке
принимает владелец.

