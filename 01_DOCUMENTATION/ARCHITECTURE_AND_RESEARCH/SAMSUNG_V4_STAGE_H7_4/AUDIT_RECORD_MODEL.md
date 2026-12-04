# SAMSUNG V4 — STAGE H.7.4 (PHASE 1: ARCHITECTURE)
# AUDIT_RECORD_MODEL — МОДЕЛЬ AUDITRECORD (КОНКРЕТИЗАЦИЯ DC-9)

**Дата:** 2026-12-04. ARCHITECTURE ONLY / DOCUMENTATION ONLY.
**База:** `9659deccef9ae173b68a3744070da09b42f1443d` (фактический HEAD
main Samsung-V4-CORE; = H7.3.1 Test Coverage Fix интегрирован
владельцем побайтно).
**Статус:** DC-9 AuditRecord определён upstream как [ПРЕДЛОЖЕНИЕ]
(`SAMSUNG_V4_STAGE_H6_2_ARCHITECTURE/DATA_CONTRACTS.md` §11: «поля и
правила утверждаются в ТЗ соответствующих стадий»); настоящий документ
— ТЗ-конкретизация DC-9 для стадии H.7.4. РАТИФИЦИРОВАННЫЕ
ограничения (не пересматриваются): единый писатель аудита — только
Audit Ledger (DC-9/N-10 [ФАКТ]); append-only; audit НЕ очищается
RESET'ом; расхождение digest — аудит-инцидент, не молчаливая поправка;
V-9=B (event time и processing timestamp — отдельные не-identity
поля); N-15 (родословная); N-20/N-21/N-22/N-23 (конвенции).

---

## 1. AuditRecord — назначение

AuditRecord (DC-9) — единый аудит-конверт: frozen Mapping, append-only,
фиксирует факт появления записи слоя (слой-журнал) в глобальной
audit-chain. AuditRecord НЕ является решением/сигналом/вердиктом/переходом
и не заменяет слой-запись: слой-запись переносится VERBATIM в `payload`
(полная запись слоя), а AuditRecord добавляет только сквозные
аудит-атрибуты (порядок, слой, chain-связь, извлечённые якоря).

Инвариант единственного писателя: AuditRecord создаётся ТОЛЬКО
AuditLedger (H.7.4). Ни один другой компонент (включая VPM) не
конструирует объекты DC-9 [ФАКТ DATA_CONTRACTS_H7_3 §1;
ARCHITECTURE_H7_3_SUPPLEMENT: «VPM не пишет DC-9»].

## 2. Поля AuditRecord (закрытый состав v1)

| Поле | Тип | Правило | Происхождение |
|---|---|---|---|
| `audit_index` | int ≥ 0 | монотонный сквозной НОМЕР В ГЛОБАЛЬНОЙ audit-chain прогона; непрерывность 0..n−1 обязательна (проверка recovery/verify_chain; дыра → fail-closed) | [ПРЕДЛОЖЕНИЕ OD-5: 0-based — зеркало record_index всех принятых журналов (journal.py precedents)] |
| `layer` | str, закрытый словарь `AUDIT_LAYERS` | {DECISION_STREAM, SIGNAL, RISK, POSITION, EXECUTION, LEDGER} — РОВНО набор DC-9 [ФАКТ H6_2 `DATA_CONTRACTS.md` §11]; расширение — отдельное решение владельца | DC-9 [ФАКТ] |
| `record_kind` | str | VERBATIM kind записи слоя (закрытые словари слоёв [ФАКТ]: ReaderJournal — 7 kinds; SignalJournal — 4; RiskJournal — 5; PositionJournal H7.3.1 — 7 вкл. advance_confirmation) ИЛИ kind из `LEDGER_RECORD_KINDS` для layer=LEDGER | DC-9 [ФАКТ] + [ФАКТ journals] |
| `record_sha256` | str hex64 \| None | identity-хеш записи слоя [ФАКТ: все четыре принятых журнала несут record_sha256]; VERBATIM из записи слоя; None — ТОЛЬКО для layer=LEDGER (собственные служебные записи Ledger'а; их целостность якорится audit_sha256 цепочки — [ПРЕДЛОЖЕНИЕ OD-3]) | DC-9 [ФАКТ]; journal.py precedents |
| `decision_sha256` | str hex64 \| None | извлечённый якорь решения (первичный ключ идемпотентности downstream N-4 [ФАКТ]); извлечение — ЗАКРЫТАЯ per-kind таблица §5; не извлекается → None (никакой подмены) | DC-9 [ФАКТ] |
| `runtime_instance_id` | str \| None | VERBATIM из записи слоя; None = событие без экземпляра (безынстансные дефекты сборки/глобальные события Ledger) — семантика None СОХРАНЯЕТСЯ, фиктивные значения запрещены [ФАКТ-прецедент journal.py; H7.3.1 None-правило] | DC-9 [ФАКТ] |
| `event_id` | str \| None | извлечённый якорь исходного события (§5); не извлекается → None | DC-9 [ФАКТ] |
| `stream_epoch` | int \| None | извлечённая эпоха (§5; для RESET-записей — stream_epoch_after [ФАКТ notices.py:110]); не извлекается → None | DC-9 [ФАКТ]; N-14 |
| `payload` | Mapping (frozen) | VERBATIM ПОЛНАЯ запись слоя, как возвращена публичным all_records() слоя (deep-frozen копия, jsonable_copy) — без отбора/переупаковки полей | DC-9 [ФАКТ] |
| `run_identity` | Mapping (frozen) | идентичность прогона (контракт RunIdentity — DATA_CONTRACTS §3): execution_run_id + run_spec-хеши [ФАКТ run_registry.py:109-127]; одинаков во ВСЕХ записях chain (конструируется один раз, верифицируется при recovery бит-в-бит) | DC-9 [ФАКТ] |
| `event_time` | str \| None | VERBATIM: event_time записи слоя, ЕСЛИ журнал слоя имеет это поле (ReaderJournal/PositionJournal [ФАКТ]); иначе None (SignalJournal/RiskJournal поля не имеют [ФАКТ]); НЕ входит в identity-хеши | V-9=B [ПРИНЯТО]; DC-9 time_policy |
| `processing_timestamp` | str \| None | метка владельца на границе наблюдения (V-9=B); Ledger НЕ вычисляет метки самостоятельно; НЕ входит в identity-хеши | V-9=B [ПРИНЯТО]; DC-9 time_policy |
| `prev_audit_sha256` | str hex64 | hash-chain связь: audit_sha256 ПРЕДЫДУЩЕЙ записи chain; для первой записи chain — genesis-значение (HASH_CHAIN §2) | DC-9 [ФАКТ] («prev_audit_sha256 — цепочка хешей») |
| `audit_sha256` | str hex64 | identity-хеш САМОЙ AuditRecord: canonical_sha256(identity-payload всех полей, КРОМЕ самого audit_sha256 и processing_timestamp) | [ПРЕДЛОЖЕНИЕ OD-1: достройка DC-9 — chain невозможна без per-record хеша; семантика DC-9 не меняется] |

Состав ЗАКРЫТ: добавление/удаление поля — отдельное решение владельца
(расширение словарей/контрактов — конвенция N-20).

## 3. Identity-payload и канонизация

* `audit_sha256 = canonical_sha256(jsonable_copy(identity_payload))`,
  где identity_payload = ВСЕ поля §2, кроме `audit_sha256` и
  `processing_timestamp` (прецедент record_identity_payload всех
  принятых журналов [ФАКТ journal.py precedents]).
* Канонизация — `canonical_sha256`/`canonical_json` H.2
  (sort_keys, allow_nan=False) [ФАКТ validators/canonical.py].
* NaN/±Infinity в payload запрещены структурно (canonical_json
  fail-closed) [ФАКТ конвенций].
* deep-freeze: запись AuditRecord иммутабельна после создания;
  изменение/удаление ранее записанных записей невозможно
  (AuditJournal append-only; HASH_CHAIN §5).

## 4. Слой-запись и её верификация при наблюдении

Ledger не доверяет доставленной записи слепо:

1. **Структурная валидация per-layer (класс A):** обязательные поля
   записи слоя присутствуют и типизированы ([ФАКТ-формы §5];
   отсутствие → AuditInputError, НОЛЬ эффектов).
2. **Пересчёт record_sha256 записи слоя** по документированной
   identity-композиции соответствующего журнала [ФАКТ]:
   ReaderJournal/PositionJournal — canonical_sha256({record_index,
   kind, source, runtime_instance_id, event_time, payload});
   SignalJournal/RiskJournal — canonical_sha256({record_index, kind,
   runtime_instance_id, payload}); processing_timestamp — вне хеша
   (V-9=B). Несовпадение → запись ДЕФЕКТНА: в chain НЕ попадает;
   фиксируется incident-запись LEDGER (`ledger_integrity_violation`,
   payload содержит ТОЛЬКО заявленный/пересчитанный хеш и причину —
   БЕЗ внедрения дефектного payload в аудит, FAILURE §TF-14).
3. **Извлечение якорей** (§5) по закрытой per-kind таблице;
   отсутствие якоря в payload → None (никогда 0/фиктивное значение —
   инвариант «None ≠ 0» [ФАКТ конвенция H.7.2/H.7.3]).

## 5. Закрытая per-kind таблица извлечения якорей

Правило: извлекаются ТОЛЬКО документированные поля payload [ФАКТ
as_dict() соответствующих контрактов]; поле отсутствует → None.
`stream_epoch` RESET-записей = `stream_epoch_after` (новая эпоха,
[ФАКТ notices.py:110]).

| layer | record_kind | decision_sha256 | event_id | stream_epoch |
|---|---|---|---|---|
| DECISION_STREAM | decision | payload.decision_sha256 [ФАКТ events.py] | payload.event_id | payload.stream_epoch |
| DECISION_STREAM | reset | None | payload.event_id (nullable при trigger="api" [ФАКТ notices.py:134-143]) | payload.stream_epoch_after |
| DECISION_STREAM | suspension / delivery_failure | None | payload.event_id | payload.stream_epoch |
| DECISION_STREAM | cadence_not_selected | None | payload.event_id (если поле присутствует [ФАКТ]; иначе None) | payload.stream_epoch (аналогично) |
| DECISION_STREAM | suspension_observation / reader_evaluation_error | None | None (якорей в payload нет [ФАКТ reader.py:464-467]) | None |
| SIGNAL | signal | payload.decision_sha256 [ФАКТ H7.1 model.py] | payload.event_id | payload.stream_epoch |
| SIGNAL | reset / reset_repeat | None | payload.event_id (nullable) | payload.stream_epoch_after |
| SIGNAL | interpreter_evaluation_error | None | None | None |
| RISK | verdict | payload.decision_sha256 [ФАКТ DATA_CONTRACTS_H7_2 §2.1] | payload.event_id | payload.stream_epoch |
| RISK | reset / reset_repeat | None | payload.event_id (nullable) | payload.stream_epoch_after |
| RISK | risk_gate_integrity_violation / risk_gate_evaluation_error | None | None | None |
| POSITION | transition | payload.decision_sha256 [ФАКТ model.py TRANSITION_IDENTITY_FIELDS] | payload.event_id | payload.stream_epoch |
| POSITION | advance_confirmation | None | None | payload.stream_epoch [ФАКТ manager.py payload {stream_epoch, state_version, watermark_after}] |
| POSITION | position_reset_observation | None | payload.event_id (nullable при trigger="api") | payload.stream_epoch_after |
| POSITION | protocol_violation / position_data_violation / position_evaluation_error / position_recovery_completed | None (если якорь не входит в closed payload данного вида; расширение таблицы — решение владельца вместе с расширением payload-контракта) | по закрытой per-kind таблице реализации (поле присутствует → извлечь; нет → None) | аналогично |
| EXECUTION | — | — | — | ЗАРЕЗЕРВИРОВАНО: layer=EXECUTION в v1 НЕ принимается (AuditInputError; слой создаёт записи только с приёмкой H.7.5 — DOWNSTREAM_INTEGRATION §4) |
| LEDGER | ledger_reconciliation / ledger_digest_mismatch / ledger_completeness_violation / ledger_integrity_violation / ledger_chain_checkpoint | None | None | None (subject-instance — в поле runtime_instance_id) |

Таблица ЗАКРЫТА; расширение (новый kind слоя или новая позиция
извлечения) — отдельное решение владельца (N-20). Все ссылки на поля
— [ФАКТ] актуальных as_dict()/payload форм базы 9659dec.

## 6. LEDGER_RECORD_KINDS (собственные служебные записи Ledger'а)

Закрытый словарь (v1 — 5 значений; [ПРЕДЛОЖЕНИЕ OD-7]):

| kind | Смысл | Когда создаётся |
|---|---|---|
| `ledger_reconciliation` | факт выполнения сверки digest источника; payload: {layer, runtime_instance_id, status, expected_digest, actual_digest, observed_count, source_count} | каждое выполнение reconcile() (успешное или нет) |
| `ledger_digest_mismatch` | аудит-инцидент: digest источника ≠ digest наблюдённого набора [ФАКТ DC-9 «расхождение — аудит-инцидент»] | reconcile() со статусом MISMATCH_*; НИКАКОГО «тихого исправления» |
| `ledger_completeness_violation` | источник содержит записи, не отражённые в chain (или счётчики разошлись) | reconcile() со статусом MISMATCH_COUNT |
| `ledger_integrity_violation` | дефект доставленной записи слоя (пересчёт record_sha256 не сошёлся) или дефект собственного журнала при recovery | наблюдение AUDIT_RECORD_MODEL §4 п.2; recovery (RESET_AND_RECOVERY §3) |
| `ledger_chain_checkpoint` | внешний якорь chain: {audit_index, audit_digest} — позволяет владельцу верифицировать chain без полного replay | явный вызов checkpoint() владельцем ([ПРЕДЛОЖЕНИЕ OD-11]) |

LEDGER-записи входят в ЕДИНУЮ chain (layer=LEDGER — полноценный участник
последовательности; само-аудит не выделен в отдельный поток).

## 7. Классификация AuditRecord по слою-источнику (сводка)

| layer | Источник записей (публичный API) | record_sha256 | comment |
|---|---|---|---|
| DECISION_STREAM | ReaderJournal.all_records() [ФАКТ decision_stream/journal.py] | есть | слой H.7.0; DC-1…DC-4 + audit-only kinds |
| SIGNAL | SignalJournal.all_records() [ФАКТ signal_interpretation/journal.py] | есть | слой H.7.1; DC-5 SignalRecord в payload signal-записей |
| RISK | RiskJournal.all_records() [ФАКТ risk_gate/journal.py] | есть | слой H.7.2(.5); DC-6 RiskVerdict в payload verdict-записей |
| POSITION | PositionJournal.all_records() [ФАКТ virtual_position/journal.py] | есть | слой H.7.3(.1); DC-7 transitions/advance_confirmation/диагностики |
| EXECUTION | — (H.7.5) | — | резерв DC-9 [ФАКТ]; v1 fail-closed |
| LEDGER | собственные операции Ledger'а | None | само-аудит; chain — единственный якорь целостности |

Digest-only источник (H.6 DecisionJournal [ФАКТ
decision_journal.py:199-205]) НЕ ингестируется как слой-записи
(записи не несут per-record record_sha256 [ФАКТ]); допускается только
digest-сверка (reconcile_digest_only) — [ПРЕДЛОЖЕНИЕ OD-10].

## 8. Связь с родословной N-15

AuditRecord СОХРАНЯЕТ линейную родословную слоя, ничего не пересчитывая:
`payload.transition_sha256 → payload.verdict_sha256 →
payload.signal_sha256 → payload.decision_sha256` (POSITION), либо
`payload.signal_sha256 → payload.decision_sha256` (SIGNAL/RISK), либо
`payload.decision_sha256` (DECISION_STREAM decision). Дополнительно
AuditRecord связывает запись слоя с глобальным порядком (audit_index) и
run_identity. Ledger НЕ пересчитывает и НЕ заменяет layer-хеши —
только переносит их verbatim и добавляет собственную chain-связь
(PD-19: слойные хеши остаются собственностью слоёв; глобальная цепочка
— собственность Ledger'а [ФАКТ AUDIT_AND_EVENT_MODEL §6]).

## 9. Запреты (инварианты модели)

* Никакой подмены отсутствия данных нулём/фиктивным значением
  (None-семантика verbatim).
* Никакой пересборки/фильтрации payload слоя (только verbatim).
* Никаких системных часов/случайности в identity-путях (V-9=B/PD-19;
  AST-гейт реализации).
* Никакого свободного текста в новых полях (закрытые словари причин).
* Никаких брокерских/сетевых/исполнительских семантик (N-9/N-12: Ledger
  ничего не исполняет и не решает).
* Ledger не мутирует доставленные слой-записи и не мутирует
  layer-журналы (READ ONLY к слоям; единственный писатель — chain).
