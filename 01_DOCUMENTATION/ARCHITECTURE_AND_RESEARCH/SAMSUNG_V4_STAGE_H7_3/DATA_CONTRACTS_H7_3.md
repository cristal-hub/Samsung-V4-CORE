# SAMSUNG V4 — STAGE H.7.3.0
# DATA_CONTRACTS_H7_3 — КОНТРАКТЫ ДАННЫХ VIRTUAL POSITION MANAGER (ПРЕДЛОЖЕНИЕ)

**Дата:** 2026-12-02 (стадия H.7.3.0 — Architecture Discovery &
Design; DOCUMENTATION ONLY / RESEARCH ONLY — только документы; ноль
кода, ноль тестов).
**База:** `b5463a92d3b50c8c38d1e6d19ecf79c6c3864d5e` (H.7.2.3).
**Статус:** все контракты этого документа — **[ПРЕДЛОЖЕНИЕ]**;
детализация DC-7 (`DATA_CONTRACTS.md` §9 H.6.2 [ФАКТ документа]) и
подготовка решений V-1/V-2/V-3/V-4/V-6 (H.6.2, ОТКРЫТЫ — не
переоткрываются) и PD-1…PD-20 (`OWNER_DECISION_MATRIX.md` H.7.3).
Поля и правила утверждаются владельцем до реализации H.7.3
(прецедент: контракты DC-5/DC-6 утверждались в ТЗ H.7.1/H.7.2).
Конвенции наследуются от принятых этапов (§1 DATA_CONTRACTS.md
H.6.2 [ФАКТ документа]): deep-frozen объекты; canonical_json/
canonical_sha256 (sort_keys, allow_nan=False); JSON-безопасные
значения (NaN/Infinity запрещены); закрытые словари; время — только
из данных события (`event_time`, ISO-8601 UTC); processing timestamp
— отдельное НЕ-identity поле (V-9=B [ПРИНЯТО ВЛАДЕЛЬЦЕМ]);
`<layer>_config_sha256` для identity конфигурации слоя (N-22).

---

## 1. Сводка контрактов H.7.3

| ID | Объект | Источник → Потребитель | Ключ идемпотентности | RESET |
|---|---|---|---|---|
| DC-7/V | `VirtualPosition` | VPM → glue, Ledger H.7.4, адаптер RiskContext | position_id (производный) | закрытие RESET_CLEARING, аудит сохраняется |
| DC-7/T | `PositionTransition` | VPM → glue, Ledger H.7.4 | decision_sha256 (реестр применённых; PD-17) | RESET_CLEARING — служебный транзишн |
| DC-7/D | диагностическая транзишн-запись | VPM → журнал, Ledger H.7.4 | реестр НЕ занимает (PD-17) | аудит сохраняется |
| VP-1 | `MarketDataView` | glue → VPM | связка (stream_epoch, state_version) — mirror F-1 | валиден только в своей эпохе |
| VP-2 | `PositionOperationPolicy` | владелец → VPM | position_config_sha256 | смена — правило PD-17 |
| VP-3 | записи `PositionJournal` | VPM → Ledger H.7.4 | record_sha256 | журнал НЕ очищается [ФАКТ DC-2(б)] |
| VP-4 | `PositionView` / `PortfolioView` | VPM → glue/адаптер | производные снимки, без identity-хешей (read-only) | перегенерируются |

Неизменяемые upstream-контракты, потребляемые VPM (без переопределения):
DC-5 SignalRecord [ФАКТ H.7.1], DC-6 RiskVerdict [ФАКТ H.7.2 §2.1],
DC-2 ResetNotice [ФАКТ H.7.0 notices.py:108-115]. VPM НЕ создаёт
объектов DC-1/DC-3/DC-4/DC-8/DC-9.

## 2. Родословная (N-15) — обязательная цепочка

Каждый транзишн несёт полную цепочку:

```
transition_sha256 → verdict_sha256 → signal_sha256 → decision_sha256
     (+ event_id/event_type/sequence_number/stream_epoch/state_version_after
      + position_config_sha256)
```

* `decision_sha256` — ключ идемпотентности слоя [ФАКТ DC-7: «ровно
  один раз на decision_sha256»]; `event_id` — только provenance
  (один event → максимум одно решение; NO_SIGNAL/ERROR_SIGNAL
  вердиктов не создают и в VPM не попадают — §13 H.7.2).
* Хеши upstream-объектов VPM НЕ пересчитывает ради замены: он
  ВЕРИФИЦИРУЕТ self-hash DC-5 (`signal_sha256`) и DC-6
  (`verdict_sha256`) от canonical payload — защита глубины (прецедент:
  Reader перекрёстно проверяет конверт и result [ФАКТ events.py:149-176]).
* `transition_sha256 = canonical_sha256(identity_payload)` — payload
  всех полей транзишна, кроме самого `transition_sha256` и
  `processing_timestamp` (V-9=B; прецедент decision_sha256 [ФАКТ
  decision_model.py:481-490]).

## 3. VirtualPosition — модель вхождения (occurrence)

Frozen dataclass; снимок состояния вхождения на момент события.
Полное обоснование каждого поля — `VIRTUAL_POSITION_MODEL.md`.

| Поле | Тип | Примечание |
|---|---|---|
| `position_id` | str (производный identity) | `canonical_sha256` от {position_key-поля, stream_epoch, position_seq}; финальная форма — PD-1 (V-1) |
| `runtime_instance_id` | str | scope экземпляра (slot) |
| `execution_run_id` | str | позиция scoped на прогон [ФАКТ manager.py:194-195] |
| `instrument_id` | str | инструмент [ФАКТ identity.py:59-64 — snake_case идентификатор, не figi/ticker] |
| `definition_sha256` | str hex64 | identity стратегии [ФАКТ: `definition.definition_sha256()` → H.3 `definition_hash`, manager.py:188] |
| `profile_hash` | str hex64 | identity профиля [ФАКТ manager.py:188/195] |
| `stream_epoch` | int ≥ 1 | эпоха вхождения (структурная недостижимость старых эпох — N-14) |
| `position_seq` | int ≥ 1 | номер вхождения в slot внутри (rid, stream_epoch); инкремент на каждом OPENED |
| `direction` | str, закрытый словарь | `LONG` / `SHORT`; источник — политика (PD-3); словарь утверждает владелец |
| `opened_qty` | число (float; bool запрещён) | начальное количество; единицы — метка владельца [PD-4/V-2] |
| `remaining_qty` | число ≥ 0 | остаток после частичных закрытий |
| `avg_entry_price` | float > 0 | средневзвешенная цена входа (INCREASED пересчитывает; DECREASED не меняет — метод average-cost, PD-5) |
| `realized_pnl` | float \| 0 | реализованный результат вхождений (кумулятивно; единицы — метка владельца) |
| `fees_paid` | float ≥ 0 | кумулятивная комиссия (явные данные политики V-4; PD-8) |
| `status` | str, закрытый словарь | `OPEN` / `CLOSED` (§5 lifecycle) |
| `closed_by` | str \| None | `SIGNAL` / `RESET_CLEARING` |
| `opened_event_anchor` | Mapping | {event_id, event_type, sequence_number, stream_epoch, state_version_after, event_time} |
| `closed_event_anchor` | Mapping \| None | якорь закрывающего события (None для OPEN) |
| `opened_signal_sha256` | str hex64 | родословная открытия |
| `closed_signal_sha256` | str hex64 \| None | родословная закрытия |
| `opened_verdict_sha256` / `closed_verdict_sha256` | str hex64 \| None | родословная вердиктов |
| `last_decision_sha256` | str hex64 | последнее применившее решение |
| `position_config_sha256` | str hex64 | identity политики слоя (N-22) |
| `pnl_unresolved` | bool | True — закрытие без надёжной оценки (RESET_CLEARING без оценки; PD-11): результат НЕ подменён нулём |

Правила валидации: идентификаторы непустые строки; hex64 — regex;
`remaining_qty ≥ 0`; `opened_qty > 0`; NaN/±Infinity запрещены
везде; `status=CLOSED` ⇒ `closed_event_anchor`/`closed_signal_sha256`
не None (кроме... нет — и для RESET_CLEARING якорь есть: ResetNotice
несёт event_id/sequence_number); `direction` из закрытого словаря;
consistency: `remaining_qty ≤ opened_qty` для LONG-модели v1 (без
перекрытий). Объект deep-frozen; повторное использование безопасно
(READ ONLY DATA — прецедент RiskContext H.7.2).

## 4. PositionTransition — транзишн (DC-7 детализация)

Frozen dataclass; запись жизненного цикла. `transition_sha256` —
identity; полнота родословной — §2.

### 4.1. Закрытый словарь `POSITION_TRANSITION_KINDS` (v1 — предложение
к открытому составу DC-7 [ОТКРЫТО V-6; уточнение PD-2/PD-17])

| kind | Изменяет состояние? | Занимает реестр? | Смысл |
|---|---|---|---|
| `OPENED` | ДА | ДА | открытие вхождения (ENTRY при FLAT) |
| `INCREASED` | ДА | ДА | увеличение qty (pyramid — только если PD-2 разрешит; v1 недостижим при IGNORE) |
| `DECREASED` | ДА | ДА | частичное закрытие (PD-5); realized PnL на закрытую часть |
| `CLOSED` | ДА | ДА | полное закрытие вхождения |
| `RESET_CLEARING` | ДА | ДА | служебное закрытие по ResetNotice [ФАКТ DC-7] |
| `REJECTED_SIGNAL_WITHOUT_POSITION` | НЕТ | НЕТ | EXIT-кандидат при отсутствии позиции — диагностическая категория [ФАКТ DC-7: «не ошибка, а фиксируемая диагностическая категория»] |
| `REJECTED_ENTRY_OPEN_POSITION` | НЕТ | НЕТ | ENTRY при открытой позиции (diagnostic-ignore, рекомендация v1 PD-2) — уточнение состава DC-7 |
| `POSITION_DATA_UNAVAILABLE` | НЕТ | НЕТ | обязательные данные владельца (цена/qty/направление) недоступны — транзишн не применяется, ноль НЕ подставляется (PD-15) |

Примечания: (1) состав DC-7 помечен [ОТКРЫТО V-6] — настоящая
редакция предлагает v1-состав и НЕ меняет принятые документы;
окончательное утверждение — владелец (PD-2/PD-17). (2) `REJECTED_DUPLICATE`
из перечня DC-7 в v1-словарь НЕ включён: повтор применённого
decision_sha256 — протокольное нарушение → `PositionStateError`
(зеркало RiskGateStateError/InterpreterStateError; PD-17 фиксирует
альтернативу «тихая диагностика» для решения владельца).

### 4.2. Поля транзишна

| Поле | Тип | Примечание |
|---|---|---|
| `transition_sha256` | str hex64 | identity (§2) |
| `transition_kind` | str, §4.1 | закрытый словарь |
| `runtime_instance_id`, `execution_run_id`, `instrument_id` | str | slot/scope |
| `definition_sha256`, `profile_hash` | str hex64 | position_key [ФАКТ manager.py:194-195] |
| `position_id` | str | производный (§3); для диагностических записей без вхождения — slot-level идентификатор `position_key_sha256` |
| `position_seq` | int \| None | None для записей без вхождения |
| `decision_sha256`, `signal_sha256`, `verdict_sha256` | str hex64 | родословная N-15 |
| `event_id`, `event_type`, `sequence_number`, `stream_epoch`, `state_version_after` | как в DC-5 | привязка к исходному событию |
| `before_state` / `after_state` | Mapping \| None | детерминированные снимки {status, remaining_qty, avg_entry_price, realized_pnl, fees_paid}; None только для OPENED.before |
| `qty_delta` | float \| None | Δ количества (signed; None для диагностических) |
| `price` | float > 0 \| None | цена применения (из MarketDataView по политике; None для диагностических) |
| `price_basis` | str \| None | закрытый словарь {CURRENT_BAR_CLOSE, LAST_PRICE, OWNER_EXPLICIT} (PD-6) |
| `fees_amount` | float ≥ 0 \| None | комиссия применения (политика V-4; явный ноль разрешён) |
| `realized_pnl_delta` | float \| None | Δ реализованного PnL этого транзишна (DECREASED/CLOSED) |
| `pnl_unresolved` | bool | оценка отсутствовала (PD-11/PD-15) |
| `position_policy_version` | str | метка владельца |
| `position_config_sha256` | str hex64 | identity политики (N-22) |
| `data_unavailable_reason` | str \| None | закрытый словарь {PRICE_UNAVAILABLE, QUANTITY_UNAVAILABLE, DIRECTION_UNAVAILABLE, MARK_UNAVAILABLE} — только для POSITION_DATA_UNAVAILABLE |

Правила: диагностические kinds — `before_state == after_state` и
`qty_delta is None`; `CLOSED` ⇒ `after_state.status == CLOSED` и
`after_state.remaining_qty == 0`; `OPENED` ⇒ `before_state is None`;
`INCREASED`/`DECREASED` ⇒ оба состояния не None. Нарушение —
`PositionEvaluationError` (дефект сборки одного элемента; зеркала
RiskGateEvaluationError).

## 5. MarketDataView (VP-1) — данные владельца на версию состояния

Frozen dataclass; собирается glue из `RuntimeInstance.state_payload()`
[ФАКТ instance.py:790-794] на состояние проверяемого сигнала.

| Поле | Тип | Источник/правило |
|---|---|---|
| `stream_epoch` | int ≥ 1 | `RuntimeState.event_stream_epoch` [ФАКТ state.py payload] |
| `state_version` | int | `RuntimeState.state_version` [ФАКТ] |
| `last_price` | float > 0 \| None | payload [ФАКТ state.py:137]; None в бар-прогонах [ФАКТ] |
| `last_bar` | Mapping \| None | payload [ФАКТ state.py:138]; ключи ровно {open, high, low, close, volume} [ФАКТ BAR_KEYS] |
| `source` | str | метка владельца (не-identity) |

Связка (обязательство glue, проверка VPM — mirror класс B H.7.2.3):
`stream_epoch == signal.stream_epoch` И `state_version ==
signal.state_version_after`. Нарушение: транзишна нет, реестр не
занимается, audit-only запись kind=`position_data_violation`; повтор
после исправления view допустим. MarketDataView НЕ содержит
синтетических цен; недоступные поля = None (никогда не 0).

## 6. PositionOperationPolicy (VP-2) — frozen-данные владельца

| Поле | Тип | Смысл / открытое решение |
|---|---|---|
| `position_policy_version` | str (непустой) | метка владельца (прецедент risk_policy_version/interpretation_policy_version) |
| `direction_policy` | Mapping | источник стороны: `mode` ∈ {LONG_ONLY, OWNER_MAPPING} + значения (PD-3) |
| `quantity_policy` | Mapping | источник qty: `mode` ∈ {OWNER_FIXED_VALUE, OWNER_MAPPING} + значения/правила (V-2, PD-4); «константа только в fixture» |
| `price_basis` | str | {CURRENT_BAR_CLOSE, LAST_PRICE, OWNER_EXPLICIT} (V-3, PD-6) |
| `fees_policy` | Mapping | модель комиссии/проскальзывания; `fee_policy_version`; явный ноль разрешён (V-4, PD-8) |
| `partial_close_policy` | Mapping | {enabled: bool, source: OWNER_VALUE} (PD-5) |
| `open_position_policy` | str | {DIAGNOSTIC_IGNORE, PYRAMID, DIAGNOSTIC_REJECT} при ENTRY при OPEN (V-6, PD-2) |
| `reset_clearing_policy` | Mapping | оценка при RESET: {WITHOUT_REALIZATION} (v1) / {MARK_REALIZATION} (PD-11) |
| `valuation_policy` | Mapping | экспозиция: {MARK_NOTIONAL} / {ENTRY_NOTIONAL} (PD-10); период cumulative: {STREAM_EPOCH} / иной (PD-14) |
| `precision_policy` | Mapping | округление/квантование: {NONE} (v1) / правила (PD-7) |
| `position_config_sha256` | str hex64 | computed canonical_sha256(payload без самого поля); верифицируется при конструировании (fail-closed; прецедент DC-5/RiskProfile) |

Правила: неполная/некорректная политика → `PositionConfigError` при
конструировании (fail-closed; Q-1 [ФАКТ]); политика frozen; смена
policy_sha256 при непустом реестре эпохи — правило владельца (PD-17,
зеркало RQ-9 H.7.2).

## 7. PositionView / PortfolioView (VP-4) — снимки для поставщика контекста

Frozen Mapping-объекты (read-only; без identity-хешей — производные).

### 7.1. PositionView (одно вхождение)

`position_id`, `direction`, `status`, `opened_qty`, `remaining_qty`,
`avg_entry_price`, `realized_pnl`, `fees_paid`, `opened_event_anchor`,
`stream_epoch`, `last_transition_anchor` {event_id, state_version_after,
transition_kind}, `pnl_unresolved`.

### 7.2. PortfolioView (экземпляр; вход для RiskContext-адаптера)

| Поле | Тип | Раздел RISK_CONTEXT_SECTIONS [ФАКТ] | Открытое решение |
|---|---|---|---|
| `active_positions_count` | int | PORTFOLIO_POSITIONS | — (v1: 0 или 1 — PD-2) |
| `instrument_positions_count` | int | PORTFOLIO_POSITIONS | scope экземпляра; кросс-экземпляр — V-10/PD-10 |
| `instrument_exposure` | float \| None | INSTRUMENT_EXPOSURE | None — оценка недоступна (mark не передан/нет данных) |
| `total_exposure` | float \| None | TOTAL_EXPOSURE | в scope экземпляра v1 = сумма позиций экземпляра; портфель прогонов — V-10 (PD-10) |
| `period_pnl` | float \| None | CUMULATIVE_RESULT | realized за период по политике (PD-14); None при pnl_unresolved в истории периода |
| `consecutive_losses` | int \| None | CONSECUTIVE_LOSSES | определение исхода — PD-14 |
| `unrealized_pnl` | float \| None | — (диагностика; в DC-6 H.7.2 раздела нет) | mark-dependent; PD-9 |
| `freshness` | Mapping | — | {stream_epoch, state_version watermark, reset_seen: bool} — обязательные якоря для F-1-проверки адаптера (§ RCP) |
| `completeness` | Mapping | — | какие значения вычислены, какие None и почему (закрытый словарь причин) |

Инварианты: каждое значение либо надёжно вычислено, либо None с
причиной из закрытого словаря; подстановка нуля ЗАПРЕЩЕНА (задача §8;
None ≠ 0 — семантика H.7.2 класса C); PortfolioView не содержит
полей, которых нет в RISK_CONTEXT_SECTIONS, как «готовых» разделов —
разделы собирает адаптер (RQ-4 A).

## 8. PositionJournal — записи (VP-3)

Mirror ReaderJournal/DecisionJournal [ФАКТ] и Risk Journal H.7.2:

| Поле | Тип | Примечание |
|---|---|---|
| `record_index` | int | монотонный, сквозной |
| `kind` | str, закрытый словарь | `transition` / `position_data_violation` / `position_evaluation_error` / `position_reset_observation` (детали — AUDIT_AND_EVENT_MODEL.md) |
| `source` | str | `SIGNAL` / `RESET` / `EVALUATION` / `DUPLICATE_OBSERVATION` |
| `runtime_instance_id` | str \| None | reset-наблюдения — всегда с rid; evaluation-дефекты могут быть без rid |
| `event_time` | str \| None | из данных события (verbatim; V-9=B) |
| `payload` | Mapping (frozen) | полный `as_dict()` транзишна/диагностики |
| `record_sha256` | str hex64 | canonical identity {record_index, kind, source, runtime_instance_id, event_time, payload} [ФАКТ-прецедент ReaderJournal journal.py:121-129] |
| `processing_timestamp` | str \| None | НЕ-identity (V-9=B); из identity-хешей исключён |

API журнала: `append(...)`, `all_records()`, `journal_for(rid)`,
`count()`, `count_for(rid)`, `digest()`, `digest_for(rid)` —
прецеденты [ФАКТ DecisionJournal/ReaderJournal]. RESET журнал НЕ
очищает [ФАКТ DC-2(б)].

## 9. Словари H.7.3 (закрытые, все — [ПРЕДЛОЖЕНИЕ] до утверждения)

* `POSITION_TRANSITION_KINDS` — §4.1 (7 значений v1).
* `POSITION_STATUS_VALUES` — {`FLAT`, `OPEN`, `CLOSED`} (FLAT —
  состояние slot без вхождения; OPEN/CLOSED — состояния вхождения).
* `POSITION_DIRECTION_VALUES` — {`LONG`, `SHORT`} (наполнение
  источником — PD-3).
* `PRICE_BASIS_VALUES` — {`CURRENT_BAR_CLOSE`, `LAST_PRICE`,
  `OWNER_EXPLICIT`}.
* `POSITION_DATA_UNAVAILABLE_REASONS` — {PRICE_UNAVAILABLE,
  QUANTITY_UNAVAILABLE, DIRECTION_UNAVAILABLE, MARK_UNAVAILABLE}.
* `PORTFOLIO_VIEW_COMPLETENESS_REASONS` — {NO_OPEN_POSITION,
  MARK_NOT_PROVIDED, MARK_NOT_AVAILABLE, PNL_UNRESOLVED,
  PERIOD_POLICY_UNDEFINED}.
* `POSITION_JOURNAL_KINDS` — §8.

Расширение любого словаря — отдельное решение владельца (прецедент
закрытых словарей H.5/H.6/H.7.2; никакого свободного текста в
машиночитаемых полях).

## 10. Отличия от предложения DC-7 (H.6.2 DATA_CONTRACTS §9)

| Аспект | H.6.2 §9 [ФАКТ документа] | H.7.3 [ПРЕДЛОЖЕНИЕ] | Обоснование |
|---|---|---|---|
| identity | `position_key` = 4-составный ключ; имя position_id — [ОТКРЫТО V-1] | slot-ключ сохранён; добавлены `position_seq` (вхождение) и производный `position_id` | slot многоразовый: FLAT→OPEN→CLOSED→OPEN… — без occurrence-номера вхождения неразличимы (PD-1) |
| transition_kind | {OPENED, INCREASED, DECREASED, CLOSED, REJECTED_SIGNAL_WITHOUT_POSITION, REJECTED_DUPLICATE} [ОТКРЫТО V-6] | + RESET_CLEARING, REJECTED_ENTRY_OPEN_POSITION, POSITION_DATA_UNAVAILABLE; REJECTED_DUPLICATE исключён из v1 (StateError вместо тихой записи) | RESET_CLEARING упомянут DC-7 в тексте RESET-правил; диагностические категории задачи §5 требуют явных kind; дубликаты — громкий отказ (прецедент P-19/RiskGateStateError); всё — к решению владельца (PD-2/PD-15/PD-17) |
| количественные поля | nullable до политики [V-2/V-3/V-4] | Channel определён: MarketDataView + PositionOperationPolicy | «заполняются только из данных владельца» требует явного канала данных (§6) |
| RESET | «позиция закрывается RESET_CLEARING, состояние FLAT» | + судьба PnL при RESET_CLEARING (PD-11), режим реестров (PD-17) | «не удалять историю» и «не подменять нулём» требуют явной политики оценки при сбросе |
| fills | — | FILL-режим (DC-8) — за границей v1; шов задокументирован (DOWNSTREAM_INTEGRATION.md §4) | N-12: ордероподобные объекты создаёт только H.7.5; VPM v1 — DIRECT-режим |
