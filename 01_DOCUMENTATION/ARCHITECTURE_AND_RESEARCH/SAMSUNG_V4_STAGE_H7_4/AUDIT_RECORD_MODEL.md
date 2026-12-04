# SAMSUNG V4 — STAGE H.7.4 (PHASE 1.1: ARCHITECTURE CORRECTIONS)
# AUDIT_RECORD_MODEL — МОДЕЛЬ AUDITRECORD (КОНКРЕТИЗАЦИЯ DC-9)

**Дата:** 2026-12-04. ARCHITECTURE ONLY / DOCUMENTATION ONLY.
**PHASE 1.1:** документ исправлен по замечаниям проверки PHASE 1 —
№1 (processing_timestamp/детерминизм identity-хешей: правило P-ID,
§3, примеры §10), №3 (H6 DecisionJournal — внешний digest-only
источник, §7), №4 (LEDGER-операции: отдельная идемпотентность,
§6/OD-15).
**База:** `1af7d383c5fd1c0409d4e93ef463a38ee505ef94` (HEAD main;
= пакет PHASE 1 интегрирован владельцем; дерево КОДА идентично
`9659dec…` — diff базы содержит ТОЛЬКО добавление каталога
SAMSUNG_V4_STAGE_H7_4/).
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
| `record_sha256` | str hex64 \| None | identity-хеш записи слоя [ФАКТ: все четыре принятых журнала несут record_sha256]; VERBATIM из записи слоя; None — ТОЛЬКО для layer=LEDGER (собственные служебные записи Ledger'а; их целостность якорится audit_sha256 цепочки, а идентификация операций — `ledger_operation_id` в payload, §6 — [ПРЕДЛОЖЕНИЕ OD-3/OD-15]). record_sha256=None НИКОГДА не участвует в дедуп-реестре слой-записей и не заменяется фиктивным значением (IDEMPOTENCY §1.1/§1.2) | DC-9 [ФАКТ]; journal.py precedents |
| `decision_sha256` | str hex64 \| None | извлечённый якорь решения (первичный ключ идемпотентности downstream N-4 [ФАКТ]); извлечение — ЗАКРЫТАЯ per-kind таблица §5; не извлекается → None (никакой подмены) | DC-9 [ФАКТ] |
| `runtime_instance_id` | str \| None | VERBATIM из записи слоя; None = событие без экземпляра (безынстансные дефекты сборки/глобальные события Ledger) — семантика None СОХРАНЯЕТСЯ, фиктивные значения запрещены [ФАКТ-прецедент journal.py; H7.3.1 None-правило] | DC-9 [ФАКТ] |
| `event_id` | str \| None | извлечённый якорь исходного события (§5); не извлекается → None | DC-9 [ФАКТ] |
| `stream_epoch` | int \| None | извлечённая эпоха (§5; для RESET-записей — stream_epoch_after [ФАКТ notices.py:110]); не извлекается → None | DC-9 [ФАКТ]; N-14 |
| `payload` | Mapping (frozen) | VERBATIM ПОЛНАЯ запись слоя, как возвращена публичным all_records() слоя (deep-frozen копия, jsonable_copy) — без отбора/переупаковки полей | DC-9 [ФАКТ] |
| `run_identity` | Mapping (frozen) | идентичность прогона (контракт RunIdentity — DATA_CONTRACTS §3): execution_run_id + run_spec-хеши [ФАКТ run_registry.py:109-127]; одинаков во ВСЕХ записях chain (конструируется один раз, верифицируется при recovery бит-в-бит) | DC-9 [ФАКТ] |
| `event_time` | str \| None | VERBATIM: event_time записи слоя, ЕСЛИ журнал слоя имеет это поле (ReaderJournal/PositionJournal [ФАКТ]); иначе None (SignalJournal/RiskJournal поля не имеют [ФАКТ]); СОДЕРЖИМОЕ ДАННЫХ: входит в identity-представление AuditRecord (правило P-ID §3 — «остальные поля не исключаются автоматически», корректировка PHASE 1.1 №1); replay-стабильно (данные события, не системное время); идентичность СОБЫТИЯ при этом остаётся в слой-хешах (decision_sha256/record_sha256 — вне пересмотра V-9=B) | V-9=B [ПРИНЯТО]; P-ID §3 |
| `processing_timestamp` | str \| None | метка владельца на границе наблюдения (V-9=B); Ledger НЕ вычисляет метки самостоятельно; НЕ входит в identity-представление НИ НА ОДНОМ уровне вложенности — исключение РЕКУРСИВНОЕ, правило P-ID §3 (корректировка PHASE 1.1 №1); исходные значения СОХРАНЯЮТСЯ в доказательном payload | V-9=B [ПРИНЯТО]; P-ID §3 |
| `prev_audit_sha256` | str hex64 | hash-chain связь: audit_sha256 ПРЕДЫДУЩЕЙ записи chain; для первой записи chain — genesis-значение (HASH_CHAIN §2) | DC-9 [ФАКТ] («prev_audit_sha256 — цепочка хешей») |
| `audit_sha256` | str hex64 | identity-хеш САМОЙ AuditRecord: canonical_sha256(project_identity(identity-payload всех полей, КРОМЕ самого audit_sha256)) — правило P-ID §3: processing_timestamp исключается РЕКУРСИВНО на всех уровнях вложенности перед канонизацией | [ПРЕДЛОЖЕНИЕ OD-1 + правило P-ID (закреплено корректировкой PHASE 1.1 №1)] |

Состав ЗАКРЫТ: добавление/удаление поля — отдельное решение владельца
(расширение словарей/контрактов — конвенция N-20).

## 3. Доказательный payload, identity projection (правило P-ID) и канонизация

**Корректировка PHASE 1.1 №1:** исходные данные и идентичность
разделены ЯВНО. Одно и то же событие, обработанное в разное время,
обязано давать одинаковый audit_sha256 и одинаковую hash chain.

### 3.1. Доказательный payload (сохраняется без потери данных)

* `payload` AuditRecord = ПОЛНАЯ запись слоя, как возвращена публичным
  all_records() слоя, VERBATIM (deep-frozen jsonable_copy): все
  исходные значения `processing_timestamp` СОХРАНЯЮТСЯ на всех
  уровнях вложенности — ничего не удаляется и не переписывается
  [ФАКТ-глубины: layer=POSITION несёт метки на ТРЁХ уровнях —
  payload["processing_timestamp"] (уровень записи журнала слоя)
  и payload["payload"]["processing_timestamp"] (уровень перехода
  [ФАКТ virtual_position/model.py as_dict: payload включает
  processing_timestamp]) плюс собственное поле AuditRecord].
* Исходные записи не редактируются (append-only, HASH_CHAIN §5).

### 3.2. Identity projection — единое правило P-ID

```
project_identity(v):
    v — Mapping: {k: project_identity(x) для (k, x) в v.items(),
                  если k != "processing_timestamp"}
    v — list:    [project_identity(x) для x в v]
    иначе:       v
```

* Исключается РОВНО ключ с именем "processing_timestamp" —
  РЕКУРСИВНО, на КАЖДОМ уровне вложенности (в отображениях
  непосредственно и в отображениях внутри списков).
* Остальные поля НЕ исключаются автоматически (event_time,
  record_sha256, transition_sha256, record_index и т.д. —
  сохраняются в identity-представлении; закреплено корректировкой
  PHASE 1.1 №1).
* Проекция — чистая детерминированная функция содержимого; вход —
  jsonable_copy (deep-frozen → чистые JSON-структуры, кортежи →
  списки [ФАКТ validators/immutability.py]).

### 3.3. audit_sha256 и применение правила

* `identity_payload` = ВСЕ поля §2, кроме самого `audit_sha256`.
* `audit_sha256 = canonical_sha256(project_identity(identity_payload))`.
* Порядок: identity_payload → jsonable_copy → project_identity →
  canonical_json H.2 (sort_keys, separators (",",":"),
  ensure_ascii=True, allow_nan=False [ФАКТ validators/canonical.py])
  → SHA-256.
* Правило P-ID применяется ОДИНАКОВО при: создании AuditRecord
  (observe), восстановлении (recover/verify_chain — пересчёт по
  ХРАНИМОЙ записи даёт РОВНО то же значение), replay (N-23) и
  reconciliation. Одно правило — всюду; иных вариантов расчёта
  identity-хешей Ledger'а не существует.
* Универсальность: P-ID управляет ВСЕМИ identity-хешами Ledger'а —
  audit_sha256 AuditRecord, record_sha256 записи AuditJournal
  (payload которой — полная AuditRecord с вложенными метками),
  digest()/digest_for()/audit_digest()/audit_digest_for()
  (DATA_CONTRACTS §4). ВЛОЖЕННАЯ метка исключается на каждом
  уровне — в т.ч. внутри payload nesting глубины 2+.
* Строгая развязка семейств хешей: P-ID — ТОЛЬКО для identity-хешей
  Ledger'а. Слой-хеши (record_sha256 записи слоя при верификации §4
  п.2; ожидаемые digest слоя при reconcile — HASH_CHAIN §6.1)
  вычисляются РОВНО по контрактным композициям ИСТОЧНИКОВ, БЕЗ
  применения P-ID (случайное применение проекции к слой-проверке
  запрещено — см. §4 п.2).
* NaN/±Infinity в payload запрещены структурно (canonical_json
  fail-closed) [ФАКТ конвенций].
* deep-freeze: запись AuditRecord иммутабельна после создания;
  изменение/удаление ранее записанных записей невозможно
  (AuditJournal append-only; HASH_CHAIN §5).
* Интерпретация V-9=B (зафиксирована): ratified-решение V-9=B
  («event time и processing timestamp — отдельные поля, не
  участвующие в идентичности СОБЫТИЯ») выполняется полностью:
  идентичность события остаётся в слой-хешах (decision_sha256,
  signal_sha256, verdict_sha256, transition_sha256, layer
  record_sha256 — Ledger их не пересчитывает); processing_timestamp
  вне identity-хешей Ledger'а РЕКУРСИВНО; event_time — verbatim-
  содержимое данных события, входящее в identity-представление
  AuditRecord по прямому указанию корректировки PHASE 1.1 №1
  («остальные поля не исключаются автоматически») и по прецеденту
  принятого кода журналов Reader/Position (event_time входит в их
  контрактные композиции [ФАКТ journal.py]).
  Подтверждение интерпретации владельцем — открытый вопрос №4
  (OWNER_DECISION_MATRIX §3).

## 4. Слой-запись и её верификация при наблюдении

Ledger не доверяет доставленной записи слепо:

1. **Структурная валидация per-layer (класс A):** обязательные поля
   записи слоя присутствуют и типизированы ([ФАКТ-формы §5];
   отсутствие → AuditInputError, НОЛЬ эффектов).
2. **Пересчёт record_sha256 записи слоя** — РОВНО по контрактной
   identity-композиции ИСТОЧНИКА [ФАКТ]; применение к этой проверке
   проекции P-ID §3 ЗАПРЕЩЕНО (проверка обязана соответствовать
   контракту источника, а не использовать преобразованный payload —
   корректировка PHASE 1.1 №1 п.4):
   * ReaderJournal/PositionJournal — canonical_sha256({record_index,
     kind, source, runtime_instance_id, event_time, payload})
     [ФАКТ decision_stream/journal.py:121-129 (base-состав append);
     virtual_position/journal.py:40-53,114-115]; состав строится из
     полей ДОСТАВЛЕННОЙ записи; поле payload берётся VERBATIM
     (доказательная форма, включая вложенную метку
     processing_timestamp уровня перехода [ФАКТ model.py as_dict]);
     поля record_sha256 и processing_timestamp самой записи в состав
     НЕ входят (исключены ЯВНЫМ перечислением состава, а не
     проекцией); дальнейшие ключи записи (если появятся у слоя) не
     входят — Ledger не «догадывается», а берёт РОВНО контрактный
     состав источника.
   * SignalJournal/RiskJournal — canonical_sha256({record_index,
     kind, runtime_instance_id, payload}) [ФАКТ
     signal_interpretation/journal.py и risk_gate/journal.py: base
     4 полей, БЕЗ source/event_time].
   Несовпадение → запись ДЕФЕКТНА: в chain НЕ попадает;
   фиксируется incident-запись LEDGER (`ledger_integrity_violation`,
   payload содержит ТОЛЬКО заявленный/пересчитанный хеш и причину —
   БЕЗ внедрения дефектного payload в аудит, FAILURE AL-TF-14);
   идемпотентность инцидента — IDEMPOTENCY §1.2 (op_scope §6).
   Точные композиции digest() источников для reconcile — таблица
   HASH_CHAIN §6.1 (Reader/Signal/Risk — «вся запись минус
   processing_timestamp», ВКЛЮЧАЯ record_sha256; Position —
   6-полевая identity-форма, БЕЗ record_sha256 [ФАКТ
   record_identity_payload соответствующих журналов]).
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
— [ФАКТ] актуальных as_dict()/payload форм базы 1af7d383 (дерево
кода идентично 9659dec).

## 6. LEDGER_RECORD_KINDS (собственные служебные записи Ledger'а)

Закрытый словарь (v1 — 5 значений; [ПРЕДЛОЖЕНИЕ OD-7]). Каждая
LEDGER-запись несёт в payload детерминированный
`ledger_operation_id` (формула и op_scope — §6.1; идемпотентность —
IDEMPOTENCY §1.2 [ПРЕДЛОЖЕНИЕ OD-15]):

| kind | Смысл и payload (закрытая форма v1) | Когда создаётся |
|---|---|---|
| `ledger_reconciliation` | факт выполнения сверки источника; payload: {layer \| source_id, runtime_instance_id, status, expected_digest, actual_digest, observed_count (None для digest-only), source_count, checked_at_audit_index, ledger_operation_id} | каждое выполнение reconcile()/reconcile_digest_only(); РОВНО идентичный повтор результата — no-op (OD-15) |
| `ledger_digest_mismatch` | аудит-инцидент: digest источника ≠ digest наблюдённого набора [ФАКТ DC-9 «расхождение — аудит-инцидент»]; payload — та же закрытая форма, что у породившей сверки | reconcile со статусом MISMATCH_DIGEST; НИКАКОГО «тихого исправления» |
| `ledger_completeness_violation` | источник содержит записи, не отражённые в chain (или счётчики разошлись); payload — та же закрытая форма | reconcile со статусом MISMATCH_COUNT |
| `ledger_integrity_violation` | дефект доставленной записи слоя (пересчёт record_sha256 не сошёлся) или дефект собственного журнала при recovery; payload: {reason_code, subject_layer, subject_record_sha256, recomputed_record_sha256, runtime_instance_id, detected_at_audit_index, ledger_operation_id} | наблюдение §4 п.2; recovery (RESET_AND_RECOVERY §3); РОВНО идентичный повтор того же дефекта — no-op (OD-15) |
| `ledger_chain_checkpoint` | внешний якорь chain; payload: {audit_index, audit_digest, ledger_operation_id} | явный вызов checkpoint() владельцем ([ПРЕДЛОЖЕНИЕ OD-11]); повтор при неизменной chain — no-op (OD-15) |

### 6.1. ledger_operation_id — идемпотентность собственных операций

[ПРЕДЛОЖЕНИЕ OD-15; проблема PHASE 1.1 №4: единый ключ
(layer, record_sha256) при record_sha256=None дал бы ложный
универсальный ключ (LEDGER, None).]

```
ledger_operation_id = canonical_sha256({
    "ledger_operation": "AUDIT_LEDGER_OPERATION",   # константа-маркер
    "op_kind": <значение LEDGER_RECORD_KINDS>,
    "op_scope": {<закрытая per-kind форма §6.2>},
})
```

* ledger_operation_id — ОБЯЗАТЕЛЬНЫЙ ключ payload КАЖДОЙ LEDGER-
  записи; вычисляется при создании, сохраняется в chain,
  восстанавливается при recover() (IDEMPOTENCY §1.2/§4).
* record_sha256 при этом остаётся None (OD-3) — ФИКТИВНОЕ значение
  НЕ создаётся (корректировка PHASE 1.1 №4).

### 6.2. Закрытые per-kind op_scope формы (v1)

| op_kind | op_scope (закрытое подмножество полей payload) | Вне scope (доказательные поля payload) |
|---|---|---|
| ledger_reconciliation / ledger_digest_mismatch / ledger_completeness_violation | {layer ИЛИ source_id, runtime_instance_id, status, expected_digest, actual_digest, observed_count, source_count} | checked_at_audit_index |
| ledger_integrity_violation | {reason_code, subject_layer, subject_record_sha256, recomputed_record_sha256, runtime_instance_id} | detected_at_audit_index |
| ledger_chain_checkpoint | {audit_index, audit_digest} | — |

Расширение форм — решение владельца (N-20). Смысл границы:
scope покрывает СОДЕРЖИМОЕ результата операции (идентичность
«что именно сверялось/проверялось и что вышло»); позиция chain на
момент операции — доказательное поле записи, не идентичность
операции (повтор РОВНО того же результата в изменившейся chain не
создаёт дубликата факта — IDEMPOTENCY §1.2/§3).

LEDGER-записи входят в ЕДИНУЮ chain (layer=LEDGER — полноценный участник
последовательности; само-аудит не выделен в отдельный поток).

## 7. Классификация AuditRecord по слою-источнику (сводка)

| layer | Источник записей (публичный API) | record_sha256 | comment |
|---|---|---|---|
| DECISION_STREAM | ReaderJournal.all_records() [ФАКТ decision_stream/journal.py] | есть | слой H.7.0 (Decision Stream Reader); DC-1…DC-4 + audit-only kinds |
| SIGNAL | SignalJournal.all_records() [ФАКТ signal_interpretation/journal.py] | есть | слой H.7.1; DC-5 SignalRecord в payload signal-записей |
| RISK | RiskJournal.all_records() [ФАКТ risk_gate/journal.py] | есть | слой H.7.2(.5); DC-6 RiskVerdict в payload verdict-записей |
| POSITION | PositionJournal.all_records() [ФАКТ virtual_position/journal.py] | есть | слой H.7.3(.1); DC-7 transitions/advance_confirmation/диагностики |
| EXECUTION | — (H.7.5) | — | резерв DC-9 [ФАКТ]; v1 fail-closed |
| LEDGER | собственные операции Ledger'а | None | само-аудит; идентификация операций — ledger_operation_id (§6.1, OD-15); chain — единственный якорь целостности |

**Корректировка PHASE 1.1 №3 — три РАЗЛИЧНЫЕ сущности (не
смешивать):**

| Сущность | Статус относительно AUDIT_LAYERS | Записи в глобальной chain |
|---|---|---|
| H.6 DecisionJournal | ВНЕШНИЙ digest-only источник (вне AUDIT_LAYERS; идентификация в отчётах — source_id="DECISION_JOURNAL", закрытый словарь DIGEST_ONLY_SOURCES — DATA_CONTRACTS §8) | НЕТ (записи не ингестируются — не несут per-record record_sha256 [ФАКТ]) |
| H.7.0 Decision Stream Reader | ПОЛНОЦЕННЫЙ слой AUDIT_LAYERS под именем DECISION_STREAM (kind'ы ReaderJournal [ФАКТ]) | ДА — записи ингестируются verbatim как слой-записи |
| H.7.4 Audit Ledger | владелец chain; layer=LEDGER — собственные операции | ДА — единственный писатель (AL-1) |

Digest-only источник (H.6 DecisionJournal; публичный API [ФАКТ
decision_journal.py]: all_records/journal_for/count/count_for/digest/
digest_for — записи НЕ несут per-record record_sha256; digest()
= canonical_sha256 всех записей целиком) допускает ТОЛЬКО
digest-сверку reconcile_digest_only с контрактом результата
HASH_CHAIN §6.2 — [ПРЕДЛОЖЕНИЕ OD-10]. Имя слоя DECISION_STREAM
относится ИСКЛЮЧИТЕЛЬНО к H.7.0 ReaderJournal; H.6 в AUDIT_LAYERS
НЕ представлен и слоя из DC-9 не добавляет (расширение словаря —
решение владельца, N-20).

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
* Никакой пересборки/фильтрации payload слоя (только verbatim;
  доказательный payload §3.1).
* Никакого удаления processing_timestamp из ХРАНИМОГО payload —
  проекция P-ID применяется ТОЛЬКО при расчёте identity-хешей
  (корректировка PHASE 1.1 №1: исходные значения сохраняются).
* Никаких системных часов/случайности в identity-путях (V-9=B/PD-19;
  AST-гейт реализации).
* Никакого свободного текста в новых полях (закрытые словари причин).
* Никаких брокерских/сетевых/исполнительских семантик (N-9/N-12: Ledger
  ничего не исполняет и не решает).
* Ledger не мутирует доставленные слой-записи и не мутирует
  layer-журналы (READ ONLY к слоям; единственный писатель — chain).
* Никакого фиктивного record_sha256 для LEDGER-записей (None по
  OD-3; идентификация — ledger_operation_id §6.1, OD-15) и никакого
  помещения LEDGER-записей в дедуп-реестр слой-записей
  (IDEMPOTENCY §1.1/§1.2).

## 10. Документальные примеры детерминизма (корректировка PHASE 1.1 №1)

Все значения ниже вычислены РОВНО по конвенции H.2
canonical_json (sort_keys=True, separators=(",",":"),
ensure_ascii=True, allow_nan=False; SHA-256 от UTF-8 текста
[ФАКТ validators/canonical.py]) и правилу P-ID §3.2. Фиксированные
якоря примера (все — hex64):

```
decision_sha256 = 5a51836d2195a6ad164536c364272483badaa7020b983e654703967a354c7457
signal_sha256   = fd5a32a8da5153808d725f6185905968cfafe2ff55181f1761b17351c96de7f2
verdict_sha256  = 6825790d485f05d89d1e7c8ac416986aa832531f0a19834c49a98a5a6a2441f7
transition_sha256 = 5b0ec2c3e3957bf388fc1a21152973645111513044a4e997aad405cb78fef3b6
run_identity_sha256 = 9a3b155c98982980fc192fe369043c83c7e9a11a2c27445dd91f5ab200a039ca
prev_audit_sha256 (запись №11) = 6140aebd0097de85f77995d70b55e9ff0549fb6274021f092dbf7aa855757be3
run_identity (сокращённая форма для примера; полный состав — DATA_CONTRACTS §3):
  {"execution_run_id": "run_h74_demo", "run_identity_sha256": run_identity_sha256}
genesis_sha256 (OD-2) = f0ba1fef25c9a02525b75cd21b9a856476e553ae0e6927ec366202cba7385da8
```

Общая для примеров A/B/C слой-запись POSITION (форма [ФАКТ
virtual_position/journal.py]): record_index=7, kind="transition",
source="VPM", runtime_instance_id="rti_demo_a",
event_time="2026-12-04T10:00:00Z", payload = as_dict() перехода
(включает decision/signal/verdict/transition_sha256, event_id,
stream_epoch=3, qty_delta=1.0, price=101.5, realized_pnl_delta=None,
fees_amount=None И метку processing_timestamp уровня перехода
"2026-12-04T10:00:03Z" [ФАКТ model.py as_dict]); метка уровня записи
журнала слоя payload-верхнего уровня задана в каждом примере.
Слой-хеш записи (контракт ИСТОЧНИКА, не P-ID — §4 п.2):
record_sha256(R) = 0c94ef8115172a5fa5f0d1b080d33e6fa69d2d09b3fe211298dad41a5ebaaa94.

### Пример A — одинаковые идентификационные поля, разные processing_timestamp

Сценарий: ОДНА И ТА ЖЕ слой-запись R (бит-в-бит, включая её
record_sha256) доставлена Ledger'у дважды в НЕЗАВИСИМЫХ прогонах
наблюдения (исходный прогон и replay-прогон N-23); метки уровня
Ledger (observe processing_timestamp) различны:

| Параметр | Прогон 1 | Прогон 2 (replay) |
|---|---|---|
| AuditRecord.processing_timestamp | "2026-12-04T10:00:06Z" | "2026-12-05T09:30:00Z" |
| layer record R | бит-в-бит та же | бит-в-бит та же |

Преобразования: identity_payload (13 полей без audit_sha256) →
jsonable_copy → project_identity (P-ID удаляет метку уровня
AuditRecord; вложенных меток в R при неизменном R не меняется) →
canonical_json → SHA-256.

Результат (проверяемо):

```
audit_sha256 (прогон 1) = b6cf55d4406390b54c16903a698b86a264105b0154e406154a7bb2c40e3a91c9
audit_sha256 (прогон 2) = b6cf55d4406390b54c16903a698b86a264105b0154e406154a7bb2c40e3a91c9
```

Идентификационный хеш ОДИНАКОВ → обе chain (исходная и replay)
побитно совпадают: те же audit_sha256 на всех позициях, те же
prev-сцепки, тот же genesis. Разные timestamps сохранены в
доказательных payload (исходные данные не потеряны), но не входят в
identity. Повторная доставка той же слой-записи ВНУТРИ одного
прогона подавляется дедуп-реестром (IDEMPOTENCY §1.1: ключ
(POSITION, record_sha256(R)) уже занят) — сравнение хешей здесь
относится к двум независимым построениям chain.

### Пример B — метки на нескольких уровнях вложенности

Берётся запись R' — та же слой-запись R, но с ДРУГИМИ значениями
меток на двух уровнях, НЕ входящих в слой-контрактный состав
record_sha256: AuditRecord.processing_timestamp =
"2026-12-06T08:00:00Z" (уровень Ledger) и
payload["processing_timestamp"] = "2026-12-04T11:59:59Z" (уровень
записи журнала слоя; в состав record_sha256 слоя не входит [ФАКТ
journal.py:121-129]). Метка третьего уровня
payload["payload"]["processing_timestamp"] (уровень перехода)
оставлена неизменной, поскольку она входит в payload, покрытый
контрактной композицией record_sha256 СЛОЯ [ФАКТ model.py as_dict]:
её изменение сделало бы РАЗНОЙ саму слой-запись (иной layer
record_sha256 → иной AuditRecord.record_sha256 → иная запись chain —
это механизм примера C, а не утечка метки в проекцию).

Преобразования: project_identity удаляет метки РЕКУРСИВНО — на
уровне AuditRecord и на уровне payload; в каноническом тексте
проекции подстрока "processing_timestamp" НЕ ВСТРЕЧАЕТСЯ НИ РАЗУ
(0 вхождений при 3 вхождениях в доказательной записи).

Результат (проверяемо):

```
layer record_sha256(R') == record_sha256(R)  : True (метка уровня журнала слоя вне слой-состава)
identity projection(R') == identity projection(R) : True
audit_sha256(R') = b6cf55d4406390b54c16903a698b86a264105b0154e406154a7bb2c40e3a91c9 = audit_sha256(R)
```

Различия меток на уровнях Ledger/журнала слоя НЕ изменяют
идентичность события: тот же identity-хеш, та же позиция в chain,
та же hash chain. Граница правила задокументирована честно: метка
уровня ПЕРЕХОДА (POSITION) покрыта слой-хешем; P-ID не создаёт для
неё отдельной «второй идентичности» — её защита остаётся за
контрактом источника (PD-19).

### Пример C — изменено настоящее идентификационное поле

Сценарий: в слой-записи изменено НАСТОЯЩЕЕ идентификационное поле
payload: event_id "evt-2026-12-04-0007" → "evt-2026-12-04-9999"
(метки всех уровней — как в R). Пересчёт по контракту ИСТОЧНИКА
(§4 п.2, без P-ID):

```
record_sha256(R'') = 433ec0645f4c02de30c4e3dd68df876ddd043ca07b20e6ec13f53482f112c662  (≠ R)
```

Дальше по правилам Ledger: AuditRecord.record_sha256 (verbatim из
слоя) различен → identity projection различен →

```
audit_sha256(R'') = c38c76a3bea3e4a83b77f374c086c5476c5d32fe9033ec5c0e4578f52a5d9b9b  (≠ audit_sha256(R))
```

hash chain отражает изменение: если подменная запись R'' вставлена
на позицию записи R (audit_index=12), то следующая запись chain
(audit_index=13) несёт prev_audit_sha256 = audit_sha256(R) =
b6cf55d4…91c9, а сцепка с подменой требовала бы c38c76a3…9b9b →
PREV_LINK_MISMATCH на позиции 13 (verify_chain, HASH_CHAIN §4);
если подменяющий пересчитал и prev, все последующие audit_sha256
разойдутся с внешним якорем checkpoint (HASH_CHAIN §8) — изменение
неизбежно проявляется. Та же логика для ЛЮБОГО настоящего
идентификационного поля (decision_sha256, qty_delta, event_time и
прочие непроектируемые поля).
