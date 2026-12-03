# SAMSUNG V4 — STAGE H.7.2 (РЕДАКЦИЯ H.7.2.4.2)
# DATA_CONTRACTS_H7_2 — КОНТРАКТЫ ДАННЫХ RISK GATE
# (КОНТРАКТЫ DC-1…DC-6 УТВЕРЖДЕНЫ ВЛАДЕЛЬЦЕМ — H.7.2.4; РЕАЛИЗАЦИЯ НЕ ВЫПОЛНЕНА)

**Дата:** 2026-12-03 (редакция H.7.2.4.2 — актуализация статуса:
контракты DC-1…DC-6 УТВЕРЖДЕНЫ владельцем (H.7.2.4, протокол —
`OWNER_DECISIONS_RATIFICATION_H7_2_4.md`); текст контрактов,
словари и nullable-семантика НЕ изменялись; реализация Risk Gate
ЕЩЁ НЕ ВЫПОЛНЕНА). Редакция H.7.2.3 (2026-12-02) — синхронизация канонического
порядка оценки: §5.2/§5.3 приведены к шагам конвейера
`ARCHITECTURE_H7_2.md` §4 / `H7_2_3_CANONICAL_EVALUATION_PRECEDENCE.md`
§2 (класс A — шаг 4, класс B — шаг 5, до развилки по signal_kind и
до проверки наличия профиля); определения полей DC-5/DC-6, словари и
nullable-семантика НЕ менялись; перечень — `CHANGE_REPORT.md` §10.
Редакция H.7.2.2 — разведение границы
валидации RiskContext: структурная некорректность объекта — класс A,
§5.2; несвязка/несвежесть с сигналом — класс B, §5.3; перечень —
`CHANGE_REPORT.md` §8. Редакция H.7.2.1 — адресные корректировки
EXIT-семантики, свежести контекста и идемпотентности; перечень
изменений — `CHANGE_REPORT.md` §2). **Статус:** контракты этого
документа — **УТВЕРЖДЕНЫ ВЛАДЕЛЬЦЕМ** (H.7.2.4, 2026-12-03;
реализация — отдельное ТЗ владельца; прецедент: контракты DC-1…DC-5
утверждались в ТЗ соответствующих стадий — DATA_CONTRACTS.md H.6.2,
шапка). Решения RQ-1…RQ-12, от которых зависят правила этого
документа, консолидированы в `OWNER_DECISION_MATRIX.md` и имеют
статус APPROVED (ратифицированы владельцем, H.7.2.4).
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
| `signal_kind` | str | ЗАКРЫТЫЙ словарь `signal_kind` DC-5 [ФАКТ, V-11=ACCEPT]; verbatim из проверяемого SignalRecord; добавлен редакцией H.7.2.1: вердикт самодостаточен для аудита и маршрутизации H.7.3 (ENTRY/EXIT) без повторного чтения DC-5; основа инвариантов §2.3 (правила 10–12) |
| `risk_policy_version` | str \| None | версия политики, действовавшей на момент проверки (зарегистрированный профиль). None ⇔ профиль НЕ зарегистрирован. Для EXIT профиль к оценке НЕ применяется, но identity действовавшей политики фиксируется для аудита; для ENTRY — применённая политика. Пара (version, sha) согласована: оба None или оба не-None (правило §2.3.7) |
| `risk_policy_sha256` | str hex64 \| None | identity `RiskProfile`, действовавшего на момент проверки; None ⇔ профиль не зарегистрирован (в т.ч. ENTRY-путь RISK_POLICY_ABSENT — правило §2.3.6) |
| `risk_context_sha256` | str hex64 \| None | identity `RiskContext`, ПЕРЕДАННОГО в `check()`; None ⇔ контекст не был передан/не использовался. Фиктивный SHA-256 для отсутствующего контекста ЗАПРЕЩЁН (редакция H.7.2.1; правомерно: EXIT без контекста, ENTRY без контекста → INDETERMINATE) |
| `verdict_status` | str | ЗАКРЫТЫЙ словарь `VERDICT_STATUS_VALUES`: `PERMITTED` \| `BLOCKED` \| `INDETERMINATE` \| `ERROR` |
| `allowed` | bool | `allowed=True` ⇔ `verdict_status=PERMITTED` (инвариант проверяется конструктором; преемственность DC-6 H.6.2) |
| `reason_code` | str | ЗАКРЫТЫЙ словарь `RISK_REASON_CODES` (§4.2) — первичная причина |
| `triggered_constraints` | tuple[Mapping] | структурированные сработавшие ограничения: `{group_code, observed, limit}`; порядок — lex по `group_code`; пусто, если лимиты не срабатывали; только числа и коды закрытого реестра |
| `not_evaluated_groups` | tuple[str] | коды групп, ПОДЛЕЖАВШИХ оценке (включены владельцем в профиле, для ENTRY), но не проверенных достоверно (недостающие данные контекста); порядок — lex; только коды закрытого реестра; НЕПУСТ ⇒ вердикт INDETERMINATE |
| `not_applicable_groups` | tuple[str] | коды групп, НЕ ПОДЛЕЖАВШИХ оценке: EXIT pass-through — ВСЕ шесть групп реестра; ENTRY — группы, отсутствующие в профиле или явно отключённые владельцем (`enabled=False`); порядок — lex. Отличие от `not_evaluated_groups`: not_applicable — «проверка не требовалась», not_evaluated — «проверка требовалась, но не состоялась» (определения — FAIL_CLOSED_AND_STATE_MODEL.md §2.1) |
| `evaluation_complete` | bool | признак полноты проверки: True ⇔ все ПРИМЕНИМЫЕ для данного (signal_kind, профиль, контекст) проверки выполнены достоверно. PERMITTED ⇒ True (инвариант §2.3.2). False — при INDETERMINATE/ERROR/BLOCKED·RISK_POLICY_ABSENT. Для EXIT pass-through — True: отсутствие применимых риск-групп НЕ делает проверку незавершённой (редакция H.7.2.1) |

### 2.2. Не-identity метаданные

Поле `processing_timestamp` в `RiskVerdict` НЕ существует (V-9=B,
прецедент DC-5 [ФАКТ]). Опциональная метка владельца хранится только
в записи Risk Journal как не-identity поле записи и исключается из
`record_sha256` и digest'ов.

### 2.3. Правила согласованности (fail-closed, конструктор; редакция H.7.2.1)

1. `allowed` ⇔ `verdict_status=PERMITTED` — согласованность
   allowed/verdict_status едина для ENTRY и EXIT.
2. `verdict_status=PERMITTED` ⇒ `reason_code=RISK_ALLOWED` И
   `evaluation_complete=True`. Для EXIT PERMITTED означает ТОЛЬКО:
   «EXIT-кандидат прошёл применимые (целостностные) проверки и может
   быть передан следующему инфраструктурному слою» — НЕ создание
   позиции, НЕ команда закрытия, НЕ исполнение (§2 ТЗ H.7.2.1;
   преемственность §5.1 ТЗ H.7.2).
3. `verdict_status=BLOCKED` ⇒ `reason_code ∈ {RISK_POLICY_ABSENT,
   RISK_POLICY_DENIED, RISK_LIMIT_EXCEEDED}`; RISK_POLICY_ABSENT
   возникает ТОЛЬКО для ENTRY (EXIT без профиля — pass-through,
   вопрос RQ-1).
4. `verdict_status=INDETERMINATE` ⇒ `reason_code=RISK_STATE_UNAVAILABLE`
   и `not_evaluated_groups` непуст и `evaluation_complete=False`;
   возможен ТОЛЬКО для ENTRY (для EXIT применимых групп нет).
5. `verdict_status=ERROR` ⇒ `reason_code=RISK_INTEGRITY_VIOLATION` и
   `evaluation_complete=False`; ERROR-исход — диагностический,
   НЕ финальный и возникает ТОЛЬКО у структурно валидного контекста,
   не прошедшего связку/свежесть (класс B — FAIL_CLOSED §3.2;
   структурно некорректный RiskContext — класс A — вердикта не
   создаёт: `RiskGateInputError`, §5.2): реестр идемпотентности не
   занимает, в журнал пишется kind=`risk_gate_integrity_violation`
   (§6.2), повторная проверка того же signal_sha256 после устранения
   причины ДОПУСТИМА (§7).
6. `reason_code=RISK_POLICY_ABSENT` ⇒ `risk_policy_version is None` и
   `risk_policy_sha256 is None`.
7. `risk_policy_version is None` ⇔ `risk_policy_sha256 is None`
   (пара согласована: оба None или оба не-None); None означает
   «профиль не зарегистрирован на момент проверки».
8. `risk_context_sha256 is None` ⇔ RiskContext не был передан в
   `check()`/не использовался; фиктивный хеш для отсутствующего
   контекста запрещён.
9. `triggered_constraints` непуст ⇒ `verdict_status=BLOCKED`
   (RISK_LIMIT_EXCEEDED).
10. Группа не может одновременно находиться в `triggered_constraints`,
    `not_evaluated_groups` и `not_applicable_groups` (пересечения
    запрещены); `not_evaluated_groups` и `not_applicable_groups`
    взаимно исключаются для одной группы («не состоялась» vs «не
    требовалась»).
11. `signal_kind=EXIT_SIGNAL` ⇒ `not_applicable_groups` = ПОЛНЫЙ
    реестр шести групп; `not_evaluated_groups` пуст;
    `triggered_constraints` пуст; `verdict_status ∈ {PERMITTED,
    ERROR}` — EXIT никогда не блокируется и не делается
    неопределимым риск-ограничениями (pass-through — ARCHITECTURE §6).
12. `signal_kind=ENTRY_SIGNAL` ⇒ ни одна ВКЛЮЧЁННАЯ группа профиля
    не входит в `not_applicable_groups` (включённая группа либо
    оценена, либо в `not_evaluated_groups`).
13. `signal_kind` совпадает с `signal_kind` проверяемого DC-5
    (verbatim; иное — дефект сборки).

Нарушение любого правила → `RiskGateEvaluationError` (дефект сборки
одного элемента; вердикт не существует).

### 2.4. Отличия от предложения DC-6 (H.6.2 DATA_CONTRACTS §8)

| Аспект | H.6.2 §8 [ФАКТ документа] | H.7.2 [УТВЕРЖДЕНО ВЛАДЕЛЬЦЕМ — H.7.2.4] | Обоснование |
|---|---|---|---|
| имя | `RiskVerdict` (DC-6) | сохранено | преемственность |
| `allowed` | bool | сохранено с инвариантом ⇔ PERMITTED | преемственность |
| `reason_code` | начальный набор из 5 кодов {RISK_POLICY_ABSENT, RISK_POLICY_DENIED, RISK_LIMIT_EXCEEDED, RISK_STATE_UNAVAILABLE, RISK_ALLOWED}, состав [ОТКРЫТО V-5] | сохранены все 5; добавлены `RISK_INTEGRITY_VIOLATION`, `RISK_INTERNAL_ERROR` | ТЗ §7 требует разделять целостность данных и внутренние ошибки; расширение закрытого набора требует решения владельца (V-5; `OWNER_DECISION_MATRIX.md`) |
| `details` | Mapping без свободного текста | заменён структурой: `triggered_constraints` / `not_evaluated_groups` / `not_applicable_groups` + `evaluation_complete` | ТЗ §8 требует структурированный список сработавших ограничений и признак полноты; закрытая структура точнее открытого Mapping |
| родословная | signal/decision/config sha | + полный блок события (event_id/event_type/sequence_number/stream_epoch/state_version_after) | S-4 — полная родословная до исходного события |
| статус проверки | отсутствовал (только allowed) | `verdict_status` {PERMITTED, BLOCKED, INDETERMINATE, ERROR} | ТЗ §7: разделять отказ-по-лимиту, неопределимость и техническую ошибку |
| связь с контекстом | отсутствовала | `risk_context_sha256` (nullable: None ⇔ контекст не передавался; фиктивный хеш запрещён — редакция H.7.2.1) | ТЗ §8: хеш использованного RiskContext |
| signal_kind | отсутствовал | `signal_kind` verbatim из DC-5 (редакция H.7.2.1) | самодостаточность аудита; инварианты EXIT/ENTRY §2.3.11–12; маршрутизация H.7.3 |
| идемпотентность | повторная проверка того же signal_sha256 → тот же вердикт (детерминизм) | + реестр ФИНАЛЬНЫХ вердиктов по signal_sha256 (второго финального вердикта не существует; повтор — RiskGateStateError); ERROR-исходы финальными не являются и реестр не занимают (редакция H.7.2.1) | защита глубины S-1; прецедент H.7.1; §7 ниже |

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
| `RISK_ALLOWED` | PERMITTED | применимые проверки пройдены: для ENTRY — политика разрешила дальнейшую передачу кандидата; для EXIT — integrity-only pass-through (целостность подтверждена, применимых групп риска нет; вопрос RQ-1). В обоих случаях вердикт — ТОЛЬКО разрешение передачи кандидата дальше, не позиция/сделка/ордер (§2 ТЗ H.7.2.1) |
| `RISK_POLICY_ABSENT` | BLOCKED | политика не зарегистрирована — только для ENTRY (fail-closed; преемственность DC-6 H.6.2); для EXIT отсутствие профиля не порождает этот код (RQ-1: integrity-only pass-through) |
| `RISK_POLICY_DENIED` | BLOCKED | РЕЗЕРВ v1: отказ по нечисловому правилу политики (будущее назначение кода — результаты нечисловых правил политики риска, если владелец введёт их в будущей версии политики; в v1 механизм нечисловых правил НЕ существует и код не порождается) |
| `RISK_LIMIT_EXCEEDED` | BLOCKED | сработал численный лимит группы (запись в `triggered_constraints`) |
| `RISK_STATE_UNAVAILABLE` | INDETERMINATE | обязательная проверка невыполнима: данных контекста нет (только для ENTRY; судьба реестра — регистрируется, RQ-6) |
| `RISK_INTEGRITY_VIOLATION` | ERROR | нарушение целостности СТРУКТУРНО ВАЛИДНОГО переданного контекста: чужой/устаревший/опережающий контекст, расхождение идентификаторов или свежести с сигналом (класс B — FAIL_CLOSED §3.2, редакция H.7.2.2); структурно некорректный контекст (класс A) этим кодом не классифицируется — `RiskGateInputError` без вердикта (§5.2); исход НЕ финальный (реестр не занимает; повтор после исправления возможен) |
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

### 5.2. Правила структурной (внутренней) валидации — класс A
(нарушение → `RiskGateInputError`; редакция H.7.2.2)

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

Момент валидации (класс A — решение владельца, редакция H.7.2.2):
структурная валидация выполняется при КОНСТРУИРОВАНИИ/ДЕСЕРИАЛИЗАЦИИ
RiskContext или на границе валидации входа Risk Gate — по
документированному API (внутри конвейера check() — канонический
шаг 4, после guard-ов состояния; редакция H.7.2.3). Нарушение любого правила выше →
`RiskGateInputError` (СУЩЕСТВУЮЩИЙ класс исключений; новый класс НЕ
вводится): RiskVerdict НЕ создаётся, запись журнала НЕ пишется,
состояние идемпотентности НЕ регистрируется и НЕ мутирует. Это
ошибка входных данных — НЕ ERROR/RISK_INTEGRITY_VIOLATION и НЕ
INDETERMINATE (валидный объект, не прошедший связку/свежесть,
оценивается отдельно — класс B, §5.3; отсутствующие данные оценки —
класс C — не есть дефектный объект).

### 5.3. Связь контекста с сигналом (проверка Risk Gate, шаг 5 конвейера)
— класс B (редакция H.7.2.2; шаг канонического порядка — редакция
H.7.2.3)

Граница класса B применяется ТОЛЬКО к контексту, прошедшему
структурную валидацию (§5.2, класс A): связка/свежесть сравнивают
ВАЛИДНЫЕ поля объекта с проверяемым сигналом — это сравнение двух
валидных объектов, а не проверка формы. Порядок для любого
signal_kind (ENTRY и EXIT одинаково): сначала §5.2 (класс A →
`RiskGateInputError` без вердикта и записей), затем настоящий §5.3
(класс B → ERROR-исход). Каноническая последовательность целиком —
`H7_2_3_CANONICAL_EVALUATION_PRECEDENCE.md` §2: класс A (шаг 4) →
класс B (шаг 5) → развилка по signal_kind (шаг 6) → проверка
наличия RiskProfile для ENTRY (шаг 7) → оценка включённых групп
(шаг 8). Класс B выполняется ДО проверки наличия RiskProfile: его
ERROR-исход возможен и при отсутствующем профиле —
`RISK_POLICY_ABSENT` не предшествует и не подменяет проверку
целостности переданного контекста (редакция H.7.2.3).

* связка: `runtime_instance_id`, `execution_run_id`,
  `instrument_id` контекста == соответствующим полям DC-5;
* свежесть (без системных часов; РЕКОМЕНДАЦИЯ редакции H.7.2.1 —
  предикат F-1 со СТРОГИМ РАВЕНСТВОМ, решение владельца RQ-5,
  анализ вариантов — `OWNER_DECISION_MATRIX.md` RQ-5):
  `context.stream_epoch == signal.stream_epoch` И
  `context.state_version == signal.state_version_after`
  (строгое равенство исключает look-ahead: контекст не может быть
  новее состояния проверяемого сигнала; следствие для glue —
  контекст строится под КАЖДЫЙ сигнал из версии состояния этого
  сигнала);
* нарушение связки/свежести → ERROR-исход
  `RISK_INTEGRITY_VIOLATION` (отказ; НЕ финальный вердикт: реестр
  идемпотентности не изменяется — повтор после исправления контекста
  возможен; запись журнала kind=`risk_gate_integrity_violation`);
* контекст обязателен тогда, когда он требуется проверкой: ENTRY с
  включёнными группами — обязателен (отсутствие контекста/разделов
  → INDETERMINATE, RQ-3/RQ-6; класс C — отсутствие обязательных
  данных оценки НЕ превращается в RiskGateInputError и НЕ
  классифицируется как ERROR; подстановка нуля/пустых значений
  запрещена); EXIT — НЕ обязателен (класс D: если не передан —
  integrity-only pass-through, вопрос RQ-1; если передан —
  EXIT-исключение из ENTRY-риск-групп НЕ освобождает объект от
  собственного структурного контракта: класс A →
  `RiskGateInputError`, класс B (связка/свежесть) → ERROR,
  валидный и корректно связанный → действующий EXIT-контракт);
  решающая таблица классов A/B/C/D —
  `FAIL_CLOSED_AND_STATE_MODEL.md` §3.2, матрица применимости —
  §3.1.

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
| `verdict` | полный `RiskVerdict.as_dict()` | фактическая выдача ФИНАЛЬНОГО вердикта (PERMITTED/BLOCKED/INDETERMINATE; единственный не-audit-only kind; не более одной записи на signal_sha256 в пределах (rid, эпоха) — §7) |
| `risk_gate_integrity_violation` | полный `RiskVerdict.as_dict()` (verdict_status=ERROR) + причина нарушения | диагностическая запись ERROR-исхода (чужой/несвежий СТРУКТУРНО ВАЛИДНЫЙ контекст — класс B, FAIL_CLOSED §3.2); структурно некорректный контекст (класс A) записи не порождает — `RiskGateInputError` до всякого исхода (редакция H.7.2.2); НЕ финальный вердикт: реестр не занимает, повторная проверка допустима (редакция H.7.2.1) |
| `reset` | DC-2 ResetNotice.as_dict() + `cleared_signals` | применение RESET экземпляру |
| `reset_repeat` | DC-2 + `observation="repeat_noop"` | идемпотентный повтор RESET (прецедент H.7.1 [ФАКТ]) |
| `risk_gate_evaluation_error` | диагностика дефекта оценки одного элемента | audit-only изоляция (прецедент DECISION_ERROR/P-24 [ФАКТ]) |

`AUDIT_ONLY_RECORD_KINDS` = {risk_gate_integrity_violation, reset,
reset_repeat, risk_gate_evaluation_error}; управляющие и
диагностические записи НЕ являются финальными вердиктами, не
передаются downstream как разрешение и не смешиваются со словарём
`verdict_status`/`signal_kind` (прецедент разделения словарей H.6
[ФАКТ]). Запись kind=`verdict` для одного signal_sha256 — не более
одной в пределах (rid, эпоха); для ERROR-исходов допускается
несколько диагностических записей того же signal_sha256 (все попытки
аудируются).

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

## 7. Идемпотентность, RESET, родословная — сводка (редакция H.7.2.1)

| Правило | Значение |
|---|---|
| Ключ идемпотентности | `signal_sha256` в пределах (runtime_instance_id, текущая эпоха) [ФАКТ DATA_CONTRACTS §12: DC-6 signal_sha256] |
| Финальный вердикт | PERMITTED / BLOCKED / INDETERMINATE — регистрируется в реестре; «Каждый signal_sha256 порождает не более одной РЕЕСТРОВОЙ записи verdict» |
| ERROR-исход | НЕ финальный: реестр НЕ занимает; запись kind=`risk_gate_integrity_violation` (audit-only); повторная проверка того же signal_sha256 после исправления контекста ДОПУСТИМА и даёт ровно один финальный вердикт; два различных ФИНАЛЬНЫХ вердикта одного сигнала невозможны; PERMITTED после BLOCKED того же сигнала невозможен |
| Повтор финально обработанного сигнала | RiskGateStateError; ранее созданный вердикт не изменяется; дубликата kind=verdict в журнале нет |
| RESET (DC-2) | очистка реестра идемпотентности и floor ТОЛЬКО указанного rid; журнал и история сохраняются; repeat-RESET — no-op + audit-запись; сигналы старой эпохи после RESET не переиспользуются (floor) |
| Смена профиля | только при пустом реестре идемпотентности текущей эпохи (граница RESET / до первого сигнала эпохи); иное — RiskGateStateError (RQ-9; незаметный дрейф политики исключён) |
| Старая эпоха | signal.stream_epoch < floor → RiskGateStateError (S-3/N-14; прецедент H.7.1 [ФАКТ]) |
| Родословная (S-4/N-15) | verdict_sha256 → signal_sha256 → decision_sha256 → (event_id, sequence_number, stream_epoch, state_version_after) → (execution_run_id, instrument_id, config-хеши) — восстановима из любой записи |
| Isolation | реестры keyed по runtime_instance_id; кросс-экземплярных чтений нет (S-5) |

Полная таблица судьбы реестра и журнала для каждого исхода
(PERMITTED/BLOCKED/INDETERMINATE/ERROR/InputError/StateError/
ConfigError/EvaluationError) — `FAIL_CLOSED_AND_STATE_MODEL.md` §4.

## 8. Сводная таблица контрактов H.7.2

| Объект | Источник → Потребитель | Ключ идемпотентности | RESET |
|---|---|---|---|
| DC-5 SignalRecord (вход) | H.7.1 → Risk Gate | decision_sha256 (на стороне H.7.1) | очистка реестра сигналов H.7.1 |
| DC-6 RiskVerdict | Risk Gate → H.7.3/Ledger | signal_sha256 | очистка реестра/счётчиков экземпляра Risk Gate |
| RiskProfile | владелец → Risk Gate | risk_policy_sha256 (identity, не идемпотентность) | сохраняется (данные владельца); пустой `constraints` запрещён (RQ-2); смена — только при пустом реестре эпохи (RQ-9) |
| RiskContext | поставщик → Risk Gate | risk_context_sha256 (identity, не идемпотентность) | не хранится Risk Gate'ом (потребляется в момент проверки) |
| Запись Risk Journal | Risk Gate → аудит | (record_index, identity-часть) | не очищается (append-only) |
