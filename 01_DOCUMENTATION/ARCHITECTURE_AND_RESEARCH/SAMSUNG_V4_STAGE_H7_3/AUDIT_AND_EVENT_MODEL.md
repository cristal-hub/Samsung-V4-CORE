# SAMSUNG V4 — STAGE H.7.3.4
# AUDIT_AND_EVENT_MODEL — МОДЕЛЬ СОБЫТИЙ И АУДИТА ПОЗИЦИЙ

**Дата:** 2026-12-02 (редакция H.7.3.4 — RESET / Snapshot-Restore / VPM
Recovery Consistency; DOCUMENTATION ONLY).
**База:** `b8d7314d3ba01ba9b75c13edab6058009bc73b7f` (H.7.3.3).
**Статус:** реализует РЕШЁННЫЕ решения владельца PD-11/PD-13/PD-17/
PD-19/PD-20 с коррекциями H.7.3.2. Словарь исходов — `transition_kind`
DC-7 [ФАКТ DATA_CONTRACTS.md §9 H.6.2]; журнальная модель — зеркало
ReaderJournal [ФАКТ decision_stream/journal.py] и Risk Journal
H.7.2.3.

---

## 1. Событие жизненного цикла = PositionTransition

Каждое событие — frozen `PositionTransition` (DATA_CONTRACTS §4) с
закрытым словарём `POSITION_TRANSITION_KINDS` (8 значений v1.2).
Соответствие примерам-именам задачи H.7.3.0 §11 (только для
сопоставления; НЕ имена контракта):

| Пример | Контрактный kind |
|---|---|
| POSITION_CREATED / POSITION_ACTIVATED | `OPENED` (DIRECT v1: атомарно; отдельная активация — только FILL-режим H.7.5) |
| POSITION_UPDATED | UNSUPPORTED_IN_V1 (PD-2/PD-5) → `UNSUPPORTED_OPERATION` при попытке |
| POSITION_PARTIALLY_CLOSED | UNSUPPORTED_IN_V1 (PD-5) → `UNSUPPORTED_OPERATION` |
| POSITION_CLOSED | `CLOSED` (обычная сделка; обе комиссии в realized; fees_paid_total == entry+exit сохраняет обе — CORRECTION-3) |
| сброшенная RESET'ом позиция | `RESET_CLEARING` → статус CLEARED (PD-11; НЕ «обычная закрытая») |
| POSITION_OPERATION_REJECTED | `ENTRY_IGNORED_POSITION_OPEN` / `EXIT_IGNORED_NO_POSITION` / `EXECUTION_PRICE_REJECTED` / `POSITION_DATA_UNAVAILABLE` / `UNSUPPORTED_OPERATION` (диагностические) |
| POSITION_STATE_ERROR | `PositionStateError` (исключение) + журнальная запись `protocol_violation` (PD-20) |
| RESET/lifecycle control | `RESET_CLEARING` + `position_reset_observation` |

## 2. Journal-модель (VP-3)

PositionJournal — append-only, deep-frozen записи; НЕ смешивает
мутабельные снимки с иммутабельной историей.

| Поле записи | Содержание |
|---|---|
| `record_index` | монотонный сквозной int (порядок обработки T-1) |
| `kind` | закрытый словарь `POSITION_JOURNAL_KINDS`: `transition` \| `position_data_violation` \| `position_evaluation_error` \| `position_reset_observation` \| `protocol_violation` \| `position_recovery_completed` |
| `source` | SIGNAL \| RESET \| EVALUATION \| PROTOCOL \| RECOVERY |
| `runtime_instance_id` | str \| None (безынстансные дефекты сборки — None [ФАКТ-прецедент]) |
| `event_time` | verbatim из данных (V-9=B) |
| `payload` | полный as_dict() перехода/диагностики (frozen) |
| `record_sha256` | canonical_sha256 {record_index, kind, source, runtime_instance_id, event_time, payload} [ФАКТ-прецедент journal.py:121-129] |
| `processing_timestamp` | НЕ-identity (V-9=B; PD-19) |

API (прецеденты [ФАКТ]): append (только внутреннее), all_records(),
journal_for(rid), count(), count_for(rid), digest(), digest_for(rid).

## 3. Обязательные атрибуты каждого события (PD-19)

| Атрибут | Реализация | Scope/состав |
|---|---|---|
| identity | `transition_sha256` | canonical payload минус сам хеш минус processing_timestamp; scope — переход вхождения внутри (rid, epoch) |
| source | `source` записи | SIGNAL / RESET / EVALUATION / PROTOCOL / RECOVERY |
| causal ancestry | `decision_sha256` → `signal_sha256` → `verdict_sha256` + event-блок + `execution_price_sha256` (с price_source_policy в объекте) + `position_config_sha256` | N-15; для RESET — якорь ResetNotice (state_version_after) |
| sequence | `position_seq` (вхождение) + `record_index` (журнал) + `sequence_number` (исходное событие) | три уровня, монотонны в своих scope |
| position reference | slot-поля + `position_id` (+seq); slot-level диагностик — `position_key_sha256` | §3/§4 DATA_CONTRACTS |
| before/after state | `before_state`/`after_state` {status, remaining_qty, avg_entry_price, **accrued_entry_fee**, **fees_paid_total**, realized_pnl} | None-правила §4.2 DATA_CONTRACTS (CORRECTION-3) |
| deterministic payload | закрытые словари; без свободного текста; NaN/±Infinity запрещены; canonical_json | [ФАКТ конвенций] |
| integrity/hash | `transition_sha256` + `record_sha256`; digest()/digest_for(rid) — сверка Ledger (DC-9 [ФАКТ]) | §6 |
| replay behavior | append-only; повтор прогона воспроизводит журнал бит-в-бит (N-23); recovery — PD-13 | §4 IDEMPOTENCY |

**Ancestry-проверка (PD-19):** полная цепочка
`transition_sha256 → verdict_sha256 → signal_sha256 →
decision_sha256`; каждый хеш — чёткий scope и состав полей
(decision_sha256 [ФАКТ H.6]; signal_sha256 [ФАКТ H7.1];
verdict_sha256 [ФАКТ H7.2.3]; transition_sha256 — DATA_CONTRACTS §2;
record_sha256 — §2 настоящего; execution_price_sha256 —
provenance-контракт §2.3). Processing timestamp НЕ входит ни в один
identity-хеш (V-9=B; PD-19).

## 4. Служебные записи и реакции

* **RESET при OPEN:** `transition` (kind=RESET_CLEARING;
  pnl_unresolved=True; price/fees/delta=None; pre-reset снимок с
  accrued_entry_fee И fees_paid_total — СОХРАНЕНЫ без реанимации
  (CORRECTION-3)) + `position_reset_observation`
  (trigger, stream_epoch_after, state_version_after — ЯКОРЬ A новой
  эпохи: первое обычное событие == A+2 ТОЛЬКО в сценарии A
  (CORRECTION-1; сценарий B — K+1 от восстановленного watermark,
  H.7.3.4); event_id nullable при trigger="api" [ФАКТ
  notices.py:134-143]).
* **RESET при FLAT:** только `position_reset_observation`.
* **Повтор RESET (защита глубины):** `position_reset_observation`
  (audit-only; no-op).
* **`position_data_violation`** (класс B-аналог): невязки
  view↔signal-якорей; payload: ожидаемые/фактические якоря,
  signal_sha256; без количественных подмен.
* **`position_evaluation_error`:** дефект сборки ОДНОГО элемента;
  изолируется; причина из закрытого словаря.
* **`protocol_violation`** (PD-20; словарь причин H.7.3.2,
  расширенный H.7.3.4): GAP_DETECTED / OUT_OF_ORDER / EPOCH_MISMATCH /
  **BASELINE_UNRESOLVED** / PREFIX_NOT_CONFIRMED /
  WATERMARK_INCONSISTENT / **CONFLICTING_RESET** (повторный notice
  той же эпохи с другим якорем — F-11/R13) /
  **RECOVERY_CONSISTENCY_UNPROVEN** (гейт согласованности
  восстановления не пройден/невыполним — F-12/R14) — фиксируются при
  PositionStateError-отказах протокола
  (advance/apply/on_reset/recovery gate).
* **`position_recovery_completed`** (PD-13): фиксирует успешный
  recover() с digest-якорем журнала (восстановлены состояния,
  агрегаты, реестры, ОБА watermark'а НЕЗАВИСИМО и reset_version_anchor
  всех эпох; подтверждённые OPENED/CLOSED/RESET_CLEARING повторно не
  применяются). Возобновление доставки после восстановления — только
  после RECOVERY_CONSISTENCY gate (H7_3_4_CROSS_RECOVERY_CONSISTENCY_
  PROTOCOL §2); несоответствие → recovery-наблюдение/protocol_violation.

## 5. Audit Ledger (H.7.4) — граница (не реализуется)

DC-9/N-10 [ФАКТ]: единый аудит-конверт пишет ТОЛЬКО Audit Ledger.
VPM: не пишет DC-9; предоставляет записи PositionJournal
(layer=POSITION), transition_sha256/record_sha256 и digest()/
digest_for(rid) для сверки [ФАКТ DC-9]; расхождение digest —
аудит-инцидент, не молчаливая поправка.

## 6. Хеши и тампер-эвидентность (PD-19)

* VPM использует СОБСТВЕННЫЕ детерминированные хеши
  (transition_sha256, record_sha256, execution_price_sha256,
  position_id) и append-only журнал — БЕЗ конкурирующих глобальных
  audit hash chains (PD-19).
* Единая глобальная цепочка (prev_audit_sha256) — будущий Ledger
  stage (DC-9 [ФАКТ]); VPM её НЕ создаёт.
* Внутрислойная целостность: плоские record_sha256 + digest
  (прецедент ReaderJournal/DecisionJournal [ФАКТ]); тампер-эвидентность
  всего конвейера — в Ledger.

## 7. Экспорт/инспекция

Чтение — только публичные методы (all_records/journal_for/digest);
приватные структуры — вне контракта (S-12 [ФАКТ]). Экспорт файлов —
H.7.6 (PD-13; не в v1).
