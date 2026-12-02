# SAMSUNG V4 — STAGE H.7.2
# DATA_CONTRACTS_H7_2 — КОНТРАКТЫ ДАННЫХ RISK GATE (ПРЕДЛОЖЕНИЕ)

**Дата:** 2026-12-02. **Статус:** все контракты этого документа —
**[ПРЕДЛОЖЕНИЕ]**; поля, словари и правила утверждаются владельцем
до реализации H.7.2 (прецедент: контракты DC-1…DC-5 утверждались в
ТЗ соответствующих стадий — DATA_CONTRACTS.md H.6.2, шапка).
Имена `risk_gate/`, `RiskGate`, словарь `signal_kind` УТВЕРЖДЕНЫ
(V-11=ACCEPT, H.6.2.1) и не пересматриваются. Всё, что помечено
[ФАКТ], подтверждено фактическим кодом принятых стадий.

---

## 1. Общие конвенции (наследуются без изменений)

| Конвенция | Источник | Статус |
|---|---|---|
| Глубокая иммутабельность (frozen dataclass + deep-freeze) | H.2 `validators/immutability.py` [ФАКТ, immutability.py:161-177]; DC-5 [ФАКТ] | [ПРИНЯТО] |
| `canonical_sha256` (sort_keys, allow_nan=False) для identity | H.2 `validators/canonical.py:75-93` [ФАКТ] | [ПРИНЯТО] |
| Значения — безопасный JSON (NaN/Infinity запрещены) | `validate_json_value` [ФАКТ] | [ПРИНЯТО] |
| Закрытые словари значений/причин (никакого свободного текста в машиночитаемых полях) | H.5 REASON_CODES; H.6 DECISION_REASON_CODES [ФАКТ] | [ПРИНЯТО] |
| Identity без системного времени/случайности/счётчиков | decision_sha256 [ФАКТ, decision_model.py:488-490]; V-9=B | [ПРИНЯТО ВЛАДЕЛЬЦЕМ] |
| processing_timestamp — отдельное НЕ-identity поле границы журнала | V-9=B; прецедент SignalJournal [ФАКТ, signal_interpretation/journal.py] | [ПРИНЯТО ВЛАДЕЛЬЦЕМ] |
| Полная родословная «вердикт → сигнал → решение → событие» (N-15/S-4) | SAFETY_AND_STATE_MODEL.md H.6.2 §S-4 [ФАКТ документа] | [ПРИНЯТО] |
| Ноль I/O/сети/времени/случайности в вычислительном ядре | AST-гейты H.5/H.6/H.7.x [ФАКТ] | [ПРИНЯТО] |

## 2. DC-6 — RiskVerdict (выходной контракт Risk Gate)

| Атрибут | Значение |
|---|---|
| Источник | Risk Gate (H.7.2); входы DC-5 + `RiskProfile` + `RiskContext` |
| Потребитель | Virtual Position Manager (H.7.3, будущее); Audit Ledger (H.7.4, будущее) |
| Формат | frozen dataclass + `as_dict()` (JSON-безопасный), самоверификация identity в конструкторе (прецедент DC-5 [ФАКТ, signal_interpretation/model.py:238-246]) |

### 2.1. Поля (identity — входят в `verdict_sha256`)

| Поле | Тип | Примечание |
|---|---|---|
| `verdict_sha256` | str hex64 | `canonical_sha256(identity payload)` — все поля §2.1, кроме самого sha; вычисляется конструктором и верифицируется (fail-closed) |
| `signal_sha256` | str hex64 | родословная: проверяемый сигнал (ключ идемпотентности DC-6 [ФАКТ DATA_CONTRACTS §12]) |
| `decision_sha256` | str hex64 | родословная: исходное решение (N-15) |
| `decision_config_sha256` | str hex64 | родословная: конфигурация решений |
| `runtime_instance_id` | str | изоляция состояния (S-5); verbatim из DC-5 |
| `execution_run_id` | str | verbatim из DC-5 |
| `instrument_id` | str | verbatim из DC-5 |
| `event_id` | str | родословная до исходного события (S-4) |
| `event_type` | str | родословная до исходного события (S-4) |
| `sequence_number` | int ≥ 1 | родословная до исходного события (S-4) |
| `stream_epoch` | int ≥ 1 | родословная до исходного события (S-4) |
| `state_version_after` | int | родословная до исходного события (S-4) |
| `risk_policy_version` | str \| None | версия применённой политики; None ТОЛЬКО в ситуации RISK_POLICY_ABSENT (§5.2 ARCHITECTURE_H7_2.md) |
| `risk_policy_sha256` | str hex64 \| None | identity применённого `RiskProfile`; None ТОЛЬКО при RISK_POLICY_ABSENT |
| `risk_context_sha256` | str hex64 | identity использованного `RiskContext` (§3) |
| `verdict_status` | str | ЗАКРЫТЫЙ словарь `VERDICT_STATUS_VALUES`: `PERMITTED` \| `BLOCKED` \| `INDETERMINATE` \| `ERROR` |
| `allowed` | bool | `allowed=True` ⇔ `verdict_status=PERMITTED` (инвариант проверяется конструктором; преемственность DC-6 H.6.2) |
| `reason_code` | str | ЗАКРЫТЫЙ словарь `RISK_REASON_CODES` (§4.2) — первичная причина |
| `triggered_constraints` | tuple[Mapping] | структурированные сработавшие ограничения: `{group_code, observed, limit}`; порядок — lex по `group_code`; пусто, если лимиты не срабатывали; только числа и коды закрытого реестра |
| `not_evaluated_groups` | tuple[str] | коды групп, которые невозможно было достоверно проверить (недостающие данные контекста); порядок — lex; только коды закрытого реестра |
| `not_applicable_groups` | tuple[str] | коды групп, НЕ подлежавших оценке (EXIT pass-through; группы, отключённые владельцем в профиле); порядок — lex |
| `evaluation_complete` | bool | признак полноты проверки: True ⇔ все подлежавшие оценке группы оценены достоверно (False — при INDETERMINATE/ERROR/RISK_POLICY_ABSENT) |

### 2.2. Не-identity метаданные

Поле `processing_timestamp` в `RiskVerdict` НЕ существует (V-9=B,
прецедент DC-5 [ФАКТ]). Опциональная метка владельца хранится только
в записи Risk Journal как не-identity поле записи и исключается из
`record_sha256` и digest'ов.

### 2.3. Правила согласованности (fail-closed, конструктор)

1. `allowed` ⇔ `verdict_status=PERMITTED`.
2. `verdict_status=PERMITTED` ⇒ `reason_code=RISK_ALLOWED`.
3. `verdict_status=BLOCKED` ⇒ `reason_code ∈ {RISK_POLICY_ABSENT,
   RISK_POLICY_DENIED, RISK_LIMIT_EXCEEDED}`.
4. `verdict_status=INDETERMINATE` ⇒ `reason_code=RISK_STATE_UNAVAILABLE`
   и `not_evaluated_groups` непуст и `evaluation_complete=False`.
5. `verdict_status=ERROR` ⇒ `reason_code=RISK_INTEGRITY_VIOLATION` и
   `evaluation_complete=False`.
6. `reason_code=RISK_POLICY_ABSENT` ⇒ `risk_policy_version is None` и
   `risk_policy_sha256 is None`.
7. `triggered_constraints` непуст ⇒ `verdict_status=BLOCKED`.
8. Группа не может одновременно находиться в `triggered_constraints`,
   `not_evaluated_groups` и `not_applicable_groups` (пересечения
   запрещены).
9. `EXIT_SIGNAL` ⇒ группы входа отсутствуют в
   `triggered_constraints` (pass-through — ARCHITECTURE §6).

Нарушение любого правила → `RiskGateEvaluationError` (дефект сборки
одного элемента; вердикт не существует).

### 2.4. Отличия от предложения DC-6 (H.6.2 DATA_CONTRACTS §8)

| Аспект | H.6.2 §8 [ФАКТ документа] | H.7.2 [ПРЕДЛОЖЕНИЕ] | Обоснование |
|---|---|---|---|
| имя | `RiskVerdict` (DC-6) | сохранено | преемственность |
| `allowed` | bool | сохранено с инвариантом ⇔ PERMITTED | преемственность |
| `reason_code` | начальный набор из 5 кодов {RISK_POLICY_ABSENT, RISK_POLICY_DENIED, RISK_LIMIT_EXCEEDED, RISK_STATE_UNAVAILABLE, RISK_ALLOWED}, состав [ОТКРЫТО V-5] | сохранены все 5; добавлены `RISK_INTEGRITY_VIOLATION`, `RISK_INTERNAL_ERROR` | ТЗ §7 требует разделять целостность данных и внутренние ошибки; расширение закрытого набора требует решения владельца (RQ-10 контекст, V-5) |
| `details` | Mapping без свободного текста | заменён структурой: `triggered_constraints` / `not_evaluated_groups` / `not_applicable_groups` + `evaluation_complete` | ТЗ §8 требует структурированный список сработавших ограничений и признак полноты; закрытая структура точнее открытого Mapping |
| родословная | signal/decision/config sha | + полный блок события (event_id/event_type/sequence_number/stream_epoch/state_version_after) | S-4 — полная родословная до исходного события |
| статус проверки | отсутствовал (только allowed) | `verdict_status` {PERMITTED, BLOCKED, INDETERMINATE, ERROR} | ТЗ §7: разделять отказ-по-лимиту, неопределимость и техническую ошибку |
| связь с контекстом | отсутствовала | `risk_context_sha256` | ТЗ §8: хеш использованного RiskContext |
| идемпотентность | повторная проверка того же signal_sha256 → тот же вердикт (детерминизм) | + реестр обработанных signal_sha256 (второго вердикта не существует; повтор — RiskGateStateError) | защита глубины S-1; прецедент H.7.1 |

## 3. RiskProfile — контракт политики риска

| Атрибут | Значение |
|---|---|
| Источник | владелец (данные владельца; Risk Gate не генерирует и не оптимизирует) |
| Потребитель | Risk Gate (регистрация до проверок); Audit (через вердикт) |
| Формат | frozen dataclass + `as_dict()`; самоверификация identity |

### 3.1. Поля (identity — входят в `risk_policy_sha256`)

| Поле | Тип | Примечание |
|---|---|---|
| `risk_policy_sha256` | str hex64 | `canonical_sha256(identity payload)` — все поля §3.1, кроме самого sha; fail-closed верификация |
| `profile_id` | str (непустой) | идентификатор профиля (метка владельца) |
| `risk_policy_version` | str (непустой) | версия политики владельца (например `risk_policy_v1` — значение задаёт владелец; Risk Gate значение не придумывает); входит в `verdict_sha256` через вердикт — дрейф политики невозможен без смены identity (R-22) |
| `constraints` | Mapping[group_code → ConstraintSpec] | ЯВНО заданные ограничения; ключи — ТОЛЬКО коды закрытого реестра `RISK_CONSTRAINT_GROUPS` (§4.1); отсутствующая группа = ограничения НЕ существует (никаких умолчаний) |

`ConstraintSpec` (frozen Mapping, состав):

| Поле | Тип | Примечание |
|---|---|---|
| `enabled` | bool (строго) | включение/отключение отдельной проверки (§4.2 ТЗ); отключённая группа — в `not_applicable_groups` вердикта |
| `limit` | int \| float (конечное, без NaN/Infinity) | численный порог владельца; единицы измерения декларируются владельцем (Risk Gate их не интерпретирует); сравнение — «наблюдаемое значение контекста против лимита» без вычислений сверх сравнения |

### 3.2. Правила валидации (нарушение → `RiskGateConfigError` при регистрации)

1. `profile_id`, `risk_policy_version` — непустые строки.
2. Ключи `constraints` ⊆ `RISK_CONSTRAINT_GROUPS`; неизвестный код —
   ConfigError.
3. `enabled` — строго bool; `limit` — строго конечное число
   (bool запрещён; NaN/±Infinity запрещены).
4. Для счётных групп (`MAX_ACTIVE_POSITIONS`,
   `MAX_POSITIONS_PER_INSTRUMENT`, `MAX_CONSECUTIVE_LOSSES`) limit —
   int ≥ 0; для экспозиций (`MAX_INSTRUMENT_EXPOSURE`,
   `MAX_TOTAL_EXPOSURE`) limit — конечное число ≥ 0;
   для `MIN_PERIOD_PNL` limit — любое конечное число (пол PnL может
   быть отрицательным).
5. Семантика сравнения (единственная, фиксированная): ENTRY
   запрещён, если наблюдаемое значение ≥ limit для групп MAX_* и
   < limit для MIN_PERIOD_PNL (сравнение, не вычисление; наблюдаемое
   значение берётся ТОЛЬКО из RiskContext §3.2 ниже).
6. `risk_policy_sha256` обязан совпадать с canonical payload
   (fail-closed; профиль с произвольным sha не существует).
7. Дубликаты/синонимы групп невозможны по построению (ключи Mapping).

Детализация модели, обоснование реестра групп и опция «обязательный
набор групп v1» — `RISK_POLICY_MODEL.md` (вопрос RQ-2).

## 4. Закрытые словари H.7.2

### 4.1. Реестр групп ограничений `RISK_CONSTRAINT_GROUPS` (v1)

| Код группы | Требуемый раздел RiskContext | Семантика (без придуманных значений) |
|---|---|---|
| `MAX_ACTIVE_POSITIONS` | `PORTFOLIO_POSITIONS` | максимальное количество активных виртуальных позиций |
| `MAX_POSITIONS_PER_INSTRUMENT` | `PORTFOLIO_POSITIONS` | максимальное количество позиций по одному инструменту |
| `MAX_INSTRUMENT_EXPOSURE` | `INSTRUMENT_EXPOSURE` | максимальная экспозиция одного инструмента |
| `MAX_TOTAL_EXPOSURE` | `TOTAL_EXPOSURE` | максимальная суммарная экспозиция |
| `MIN_PERIOD_PNL` | `CUMULATIVE_RESULT` | пол накопленного результата за заданный владельцем период (запрет новых входов после достижения) |
| `MAX_CONSECUTIVE_LOSSES` | `CONSECUTIVE_LOSSES` | лимит последовательных убыточных результатов |

Реестр ЗАКРЫТ для v1: добавление новых групп — только новая версия
реестра в будущей версии политики (вопрос RQ-2). Данные для
`PORTFOLIO_POSITIONS`/экспозиций до H.7.3 в системе отсутствуют
[ФАКТ] — регистр зависимостей: `RISK_CONTEXT_MODEL.md` §6 (RQ-12).

### 4.2. Словарь причин `RISK_REASON_CODES` (v1)

| Код | Статус вердикта | Смысл |
|---|---|---|
| `RISK_ALLOWED` | PERMITTED | политика разрешила дальнейшую передачу кандидата |
| `RISK_POLICY_ABSENT` | BLOCKED | политика не зарегистрирована (fail-closed; преемственность DC-6 H.6.2) |
| `RISK_POLICY_DENIED` | BLOCKED | РЕЗЕРВ v1: отказ по нечисловому правилу политики (для будущих расширений; в v1 не порождается) |
| `RISK_LIMIT_EXCEEDED` | BLOCKED | сработал численный лимит группы (запись в `triggered_constraints`) |
| `RISK_STATE_UNAVAILABLE` | INDETERMINATE | обязательная проверка невыполнима: данных контекста нет |
| `RISK_INTEGRITY_VIOLATION` | ERROR | нарушение целостности: чужой/устаревший контекст, расхождение идентификаторов, противоречивые разделы |
| `RISK_INTERNAL_ERROR` | — (только диагностика журнала) | внутренний дефект оценки одного элемента (`RiskGateEvaluationError`; вердикт не существует) |

### 4.3. Словарь статусов `VERDICT_STATUS_VALUES` (v1)

`PERMITTED` / `BLOCKED` / `INDETERMINATE` / `ERROR` — закрытый набор
из четырёх значений; семантика и разведение —
`FAIL_CLOSED_AND_STATE_MODEL.md` §2.

## 5. RiskContext — контракт контекста риска

| Атрибут | Значение |
|---|---|
| Источник | владелец/поставщик контекста (извне; Risk Gate ничего не добывает сам) |
| Потребитель | Risk Gate (передаётся при каждом `check()`) |
| Формат | frozen dataclass + `as_dict()`; самоверификация identity |

### 5.1. Поля (identity — входят в `risk_context_sha256`)

| Поле | Тип | Обоснование / источник |
|---|---|---|
| `risk_context_sha256` | str hex64 | canonical_sha256(identity payload); fail-closed верификация |
| `risk_context_version` | str (непустой) | версия семантики контекста (метка владельца); единицы измерений декларирует владелец |
| `context_id` | str (непустой) | уникальный идентификатор экземпляра контекста (метка владельца; формат не навязывается) |
| `runtime_instance_id` | str | связка с проверяемым сигналом (§4.4 ТЗ) |
| `execution_run_id` | str | связка с проверяемым сигналом (§4.4 ТЗ) |
| `instrument_id` | str | связка с проверяемым сигналом (§4.4 ТЗ) |
| `stream_epoch` | int ≥ 1 | версия потока состояния, из которого собран контекст; источник: H.3 `RuntimeState.event_stream_epoch` [ФАКТ, state.py payload] / будущий снимок H.7.3 |
| `state_version` | int | версия состояния источника; источник: H.3 `RuntimeState.state_version` [ФАКТ] / будущий снимок H.7.3 |
| `state_sha256` | str hex64 \| None | digest состояния источника (integrity-якорь); источник: H.3 `RuntimeInstance.state_sha256()` [ФАКТ, instance.py:796-800]; nullable — не все источники его дают |
| `provided_sections` | tuple[str] | ЗАКРЫТЫЙ реестр `RISK_CONTEXT_SECTIONS`; ЯВНОЕ объявление полноты (отсутствие ≠ ноль); порядок lex, без дубликатов |
| `active_positions_count` | int \| None | `PORTFOLIO_POSITIONS`; число активных виртуальных позиций; источник: будущий H.7.3 (сейчас в системе данных НЕТ — [ФАКТ]) |
| `instrument_positions_count` | int \| None | `PORTFOLIO_POSITIONS`; число позиций по instrument_id; источник: будущий H.7.3 |
| `instrument_exposure` | float \| None | `INSTRUMENT_EXPOSURE`; экспозиция инструмента (единицы — метка владельца); источник: будущий H.7.3 |
| `total_exposure` | float \| None | `TOTAL_EXPOSURE`; суммарная экспозиция; источник: будущий H.7.3 |
| `period_pnl` | float \| None | `CUMULATIVE_RESULT`; накопленный результат за период, определённый владельцем (без системных часов); источник: учёт владельца/будущие слои |
| `consecutive_losses` | int \| None | `CONSECUTIVE_LOSSES`; счётчик последовательных убытков; источник: учёт владельца/будущие слои |

Системное время в контексте отсутствует (V-9=B; момент состояния
выражается парой stream_epoch/state_version и якорем state_sha256 —
§4.4 ТЗ). Обоснование каждой группы полей и полный регистр
зависимостей — `RISK_CONTEXT_MODEL.md`.

### 5.2. Правила валидации (нарушение → `RiskGateInputError` при конструировании)

1. Идентификаторы — непустые строки; `state_sha256` при наличии —
   hex64.
2. `stream_epoch`/`state_version` — int (bool запрещён);
   `stream_epoch ≥ 1`.
3. Счётчики — int ≥ 0; экспозиции — конечные числа ≥ 0;
   `period_pnl` — конечное число; NaN/±Infinity запрещены везде.
4. Двусторонняя согласованность разделов: каждый код из
   `provided_sections` обязан иметь значение ≠ None; каждое
   значение ≠ None обязано быть объявлено своим разделом; код вне
   реестра — InputError (fail-closed, §6.4 ТЗ — противоречивые
   показатели).
5. `risk_context_sha256` обязан совпадать с canonical payload.
6. Объект deep-frozen; повторное использование безопасно (READ ONLY
   DATA).

### 5.3. Связь контекста с сигналом (проверка Risk Gate, шаг 6 конвейера)

* связка: `runtime_instance_id`, `execution_run_id`,
  `instrument_id` контекста == соответствующим полям DC-5;
* свежесть (без системных часов; РЕКОМЕНДАЦИЯ — предикат F-1,
  решение владельца RQ-5):
  `context.stream_epoch == signal.stream_epoch` И
  `context.state_version >= signal.state_version_after`;
* нарушение связки/свежести → ERROR-вердикт
  `RISK_INTEGRITY_VIOLATION` (отказ; запись в журнале; реестр
  идемпотентности не изменяется).

## 6. Risk Journal — записи журнала Risk Gate

| Атрибут | Значение |
|---|---|
| Источник | RiskGate (единственный писатель) |
| Потребитель | владелец/аудит; будущая сверка digest'ов (DC-9 [ПРЕДЛОЖЕНИЕ]) |
| Формат | append-only Mapping-записи, deep-freeze, детерминированный порядок |

### 6.1. Структура записи (прецедент SignalJournal [ФАКТ])

| Поле | Тип | Identity? |
|---|---|---|
| `record_index` | int (монотонный в экземпляре журнала) | да |
| `kind` | str — закрытый набор | да |
| `runtime_instance_id` | str \| None | да |
| `payload` | Mapping (deep-frozen) | да |
| `record_sha256` | str hex64 | вычисляется от identity-части |
| `processing_timestamp` | str \| None | НЕТ (V-9=B; исключён из record_sha256 и digest) |

### 6.2. Закрытые kind записей

| kind | Несёт | Назначение |
|---|---|---|
| `verdict` | полный `RiskVerdict.as_dict()` | фактическая выдача вердикта (единственный не-audit-only kind) |
| `reset` | DC-2 ResetNotice.as_dict() + `cleared_signals` | применение RESET экземпляру |
| `reset_repeat` | DC-2 + `observation="repeat_noop"` | идемпотентный повтор RESET (прецедент H.7.1 [ФАКТ]) |
| `risk_gate_evaluation_error` | диагностика дефекта оценки одного элемента | audit-only изоляция (прецедент DECISION_ERROR/P-24 [ФАКТ]) |

`AUDIT_ONLY_RECORD_KINDS` = {reset, reset_repeat,
risk_gate_evaluation_error}; управляющие записи НЕ являются
вердиктами, не передаются downstream и не смешиваются со словарём
`verdict_status`/`signal_kind` (прецедент разделения словарей H.6
[ФАКТ]).

### 6.3. Правила журнала

1. Append-only; ранее записанные записи никогда не изменяются и не
   удаляются (в т.ч. при RESET — S-11).
2. `all_records()` / `journal_for(rid)` / `count()` /
   `count_for(rid)` / `digest()` / `digest_for(rid)` — API зеркала
   SignalJournal [ФАКТ].
3. digest — canonical_sha256 identity-частей записей (без
   processing_timestamp — V-9=B; прецедент K-07/L-04 H.6 [ФАКТ
   документа]).
4. Записи Risk Gate НЕ смешиваются с DC-5 SignalRecord (§10 ТЗ) и с
   записями журналов других слоёв: сверка digest'ов — задача
   будущего Audit Ledger (DC-9) по публичным digest API.
5. Дедуп на уровне RiskGate: журнал фиксирует только фактические
   выдачи вердиктов и управляющие факты; повторная обработка не
   создаёт дубликатов (прецедент H.7.1 [ФАКТ]).

## 7. Идемпотентность, RESET, родословная — сводка

| Правило | Значение |
|---|---|
| Ключ идемпотентности | `signal_sha256` в пределах (runtime_instance_id, текущая эпоха) [ФАКТ DATA_CONTRACTS §12: DC-6 signal_sha256] |
| Повтор | RiskGateStateError; ранее созданный вердикт не изменяется; дубликата в журнале нет |
| RESET (DC-2) | очистка реестра идемпотентности и floor ТОЛЬКО указанного rid; журнал и история сохраняются; repeat-RESET — no-op + audit-запись |
| Старая эпоха | signal.stream_epoch < floor → RiskGateStateError (S-3/N-14; прецедент H.7.1 [ФАКТ]) |
| Родословная (S-4/N-15) | verdict_sha256 → signal_sha256 → decision_sha256 → (event_id, sequence_number, stream_epoch, state_version_after) → (execution_run_id, instrument_id, config-хеши) — восстановима из любой записи |
| Isolation | реестры keyed по runtime_instance_id; кросс-экземплярных чтений нет (S-5) |

## 8. Сводная таблица контрактов H.7.2

| Объект | Источник → Потребитель | Ключ идемпотентности | RESET |
|---|---|---|---|
| DC-5 SignalRecord (вход) | H.7.1 → Risk Gate | decision_sha256 (на стороне H.7.1) | очистка реестра сигналов H.7.1 |
| DC-6 RiskVerdict | Risk Gate → H.7.3/Ledger | signal_sha256 | очистка реестра/счётчиков экземпляра Risk Gate |
| RiskProfile | владелец → Risk Gate | risk_policy_sha256 (identity, не идемпотентность) | сохраняется (данные владельца; вопрос RQ-9) |
| RiskContext | поставщик → Risk Gate | risk_context_sha256 (identity, не идемпотентность) | не хранится Risk Gate'ом (потребляется в момент проверки) |
| Запись Risk Journal | Risk Gate → аудит | (record_index, identity-часть) | не очищается (append-only) |
