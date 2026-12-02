# SAMSUNG V4 — STAGE H.7.3.0
# AUDIT_AND_EVENT_MODEL — МОДЕЛЬ СОБЫТИЙ И АУДИТА ПОЗИЦИЙ (ПРЕДЛОЖЕНИЕ)

**Дата:** 2026-12-02 (стадия H.7.3.0 — Architecture Discovery & Design).
**База:** `b5463a92d3b50c8c38d1e6d19ecf79c6c3864d5e` (H.7.2.3).
**Статус:** [ПРЕДЛОЖЕНИЕ]. Отвечает на §11 задачи. Именование
сверено с upstream: словарь исходов жизни позиции — `transition_kind`
DC-7 [ФАКТ DATA_CONTRACTS.md §9 H.6.2], а не свободные имена вида
POSITION_CREATED (задача §11 прямо требует проверку консистентности
имён); журнальная модель — зеркало принятых ReaderJournal
[ФАКТ decision_stream/journal.py] и Risk Journal H.7.2.

---

## 1. Событие жизненного цикла = PositionTransition

Каждое событие жизненного цикла — frozen `PositionTransition`
(DATA_CONTRACTS_H7_3 §4) с закрытым словарём `transition_kind`.
Соответствие примерам-именам задачи §11 (только для сопоставления,
НЕ имена контракта):

| Пример задачи §11 | Контрактный kind | Примечание |
|---|---|---|
| POSITION_CREATED | `OPENED` | создание = открытие вхождения (activation в v1 — немедленна) |
| POSITION_ACTIVATED | (нет отдельного) | DIRECT-режим: открытие и активация атомарны; отдельная активация появляется только в FILL-режиме H.7.5 (порядок «заказ → fill» [ФАКТ DC-8]) |
| POSITION_UPDATED | `INCREASED` / `DECREASED` | два различных kind вместо одного «updated» — учётные различия (avg-entry vs realized) |
| POSITION_PARTIALLY_CLOSED | `DECREASED` | частичное закрытие (PD-5) |
| POSITION_CLOSED | `CLOSED` | полное закрытие |
| POSITION_OPERATION_REJECTED | `REJECTED_SIGNAL_WITHOUT_POSITION` / `REJECTED_ENTRY_OPEN_POSITION` / `POSITION_DATA_UNAVAILABLE` | диагностические kinds (состав — PD-2/PD-15/PD-17) |
| POSITION_STATE_ERROR | `PositionStateError` (исключение) + audit-only журнал при применимости | протокольные нарушения — исключения, не транзишны (§9 ARCHITECTURE) |
| RESET/lifecycle control | `RESET_CLEARING` + journal kind `position_reset_observation` | DC-7 [ФАКТ] |

Обоснование отказа от «POSITION_*»-имен: DC-7 уже фиксирует
transition_kind как закрытый словарь [ОТКРЫТО V-6 — состав],
`transition_sha256` как identity и модель «transitions journal»
[ФАКТ DC-7: «frozen dataclass + append-only журнал транзишнов»];
введение параллельного именования создало бы второй словарь для тех
же фактов (нарушение принципа закрытых словарей и прецедентов
H.6.2).

## 2. Journal-модель (VP-3)

PositionJournal — append-only, deep-frozen записи; НЕ смешивает
мутабельные снимки с иммутабельной историей (снимки возможны только
внутри payload транзишна как before/after ДАННЫЕ события).

| Поле записи | Содержание |
|---|---|
| `record_index` | монотонный сквозной int (порядок = порядок обработки потока T-1) |
| `kind` | закрытый словарь `POSITION_JOURNAL_KINDS`: `transition` \| `position_data_violation` \| `position_evaluation_error` \| `position_reset_observation` |
| `source` | `SIGNAL` \| `RESET` \| `EVALUATION` \| `DUPLICATE_OBSERVATION` |
| `runtime_instance_id` | str \| None (ошибки сборки могут быть без rid — mirror ReaderJournal nullable) |
| `event_time` | verbatim из данных события (V-9=B; replay-path — None [ФАКТ-прецедент ReaderJournal]) |
| `payload` | полный as_dict() транзишна/диагностики (frozen) |
| `record_sha256` | canonical_sha256 {record_index, kind, source, runtime_instance_id, event_time, payload} [ФАКТ-прецедент journal.py:121-129] |
| `processing_timestamp` | НЕ-identity (V-9=B [ПРИНЯТО]; из хешей исключён) |

API (прецеденты [ФАКТ DecisionJournal/ReaderJournal]): `append`
(только внутренне), `all_records()`, `journal_for(rid)`, `count()`,
`count_for(rid)`, `digest()`, `digest_for(rid)` — digest по identity-
полям без processing_timestamp.

## 3. Обязательные атрибуты каждого события (проверка задачи §11)

| Атрибут | Реализация |
|---|---|
| identity | `transition_sha256` (canonical payload минус сам хеш минус processing_timestamp; §2 DATA_CONTRACTS_H7_3) |
| source | `source` журнальной записи: SIGNAL (решение), RESET (ResetNotice), EVALUATION (дефект сборки), DUPLICATE_OBSERVATION |
| causal ancestry | decision_sha256 → signal_sha256 → verdict_sha256 + event_id/event_type/sequence_number/stream_epoch/state_version_after (N-15); для RESET-исходов — якорь ResetNotice (trigger, stream_epoch_after) |
| sequence | position_seq (вхождение) + record_index (журнал) + sequence_number (исходное событие) |
| position reference | position_key-поля + position_id (+ position_seq); slot-level диагностик — position_key_sha256 |
| before/after state | `before_state`/`after_state` (детерминированные снимки полей {status, remaining_qty, avg_entry_price, realized_pnl, fees_paid}); None-правила §4.2 DATA_CONTRACTS_H7_3 |
| deterministic payload | закрытые словари; без свободного текста в машиночитаемых полях; NaN/±Infinity запрещены; canonical_json |
| integrity/hash | transition_sha256 + record_sha256; digest()/digest_for(rid) — сверка Ledger'ом (DC-9) |
| replay behavior | append-only; повтор прогона воспроизводит журнал бит-в-бит (N-23); записи не «переигрываются» наружу дважды — восстановление состояния использует их детерминированно (IDEMPOTENCY §4) |

## 4. Реакции на ResetNotice и служебные записи

* RESET при OPEN: журнал получает `transition`
  (kind=RESET_CLEARING, closed_by=RESET_CLEARING, pnl_unresolved —
  PD-11) + `position_reset_observation` (факт ResetNotice: trigger,
  stream_epoch_after, event_id nullable при trigger="api" [ФАКТ
  notices.py:134-143]).
* RESET при FLAT: только `position_reset_observation`.
* Повтор RESET (защита глубины): `position_reset_observation`
  (audit-only).
* `position_data_violation`: невязка view↔signal (класс B-аналог) —
  payload: ожидаемые/фактические (stream_epoch, state_version),
  signal_sha256; БЕЗ количественных данных (не «чиним», не
  «подменяем»).
* `position_evaluation_error`: payload — kind/фаза сборки + причина
  из закрытого словаря; изолирует дефект ОДНОГО элемента (mirror
  reader_evaluation_error/DECISION_ERROR семантика [ФАКТ]).

## 5. Audit Ledger (H.7.4) — граница (не реализуется в H.7.3.0)

**Отдельная стадия аудита НЕ «требуется» как новый компонент — она
уже запроектирована upstream**: DC-9 AuditRecord [ФАКТ
DATA_CONTRACTS §11 H.6.2]: единый аудит-конверт пишет ТОЛЬКО
Audit & Accounting Ledger (N-10, пакет `audit_ledger/`, имя
утверждено V-11) — «единственный записывающий в общий аудит»
[ФАКТ DC-9]. VPM:

* НЕ пишет DC-9 и не создает audit-конвертов;
* предоставляет Ledger'у: записи PositionJournal (payload-источник
  layer=POSITION), transition_sha256 (record_kind identity) и
  digest()/digest_for(rid) для периодической сверки [ФАКТ DC-9:
  «сверка с digest'ами журналов слоёв»];
* поддерживает поля, которые DC-9 ожидает: layer=POSITION,
  record_sha256, decision_sha256 (если применимо), rid, event_id/
  stream_epoch, payload, time_policy (V-9=B).

Сверка digest — периодическая и по требованию; расхождение digest —
аудит-инцидент, не молчаливая поправка [ФАКТ DC-9]. Требования к
Ledger-интеграции (без реализации) — DOWNSTREAM_INTEGRATION.md §3.

## 6. Хеши и тампер-эвидентность

Внутрислойная цепочка не хешируется prev-ссылкой (прецедент
ReaderJournal/DecisionJournal — плоские record_sha256 + digest);
тампер-эвидентность ВЕСЬ конвейер получает в Audit Ledger:
`prev_audit_sha256` цепочка DC-9 [ФАКТ]. VPM не дублирует эту
механику (одна цепочка на аудит — иначе две расходящиеся цепочки;
задача §11 «Analyze whether a separate audit ledger stage is
required» — ответ: да, DC-9/N-10 уже определяет её; в H.7.3.0 не
реализуется).

## 7. Экспорт/инспекция

Чтение журнала — публичные методы only (all_records/journal_for/
digest); приватные структуры (_records и пр.) — вне публичного
контракта (запрет приватного доступа downstream — §13/§16 ТЗ
прецедентов; S-12). Экспорт файлов — задача будущей стадии
персистентности H.7.6 (V-7 ОТКРЫТО; PD-13).
