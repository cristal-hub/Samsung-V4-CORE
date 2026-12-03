# SAMSUNG V4 — STAGE H.7.3.2
# VIRTUAL_EXECUTION_AND_PRICE_MODEL — ВИРТУАЛЬНОЕ ИСПОЛНЕНИЕ И МОДЕЛЬ ЦЕНЫ

**Дата:** 2026-12-02 (редакция H.7.3.2 — Critical Architecture
Corrections & Cross-Document Consistency Audit; DOCUMENTATION ONLY).
**База:** `5f91686a47f54b006c650aa6037394a83c6bfebe` (H.7.3.1).
**Статус:** модель реализует РЕШЁННЫЕ решения владельца PD-6/PD-7/
PD-8/PD-15 с коррекцией H.7.3.2 (Блокер №2 — циклическая зависимость
валидации цены устранена). Полный ценовой контракт —
`EXECUTION_PRICE_PROVENANCE_CONTRACT.md` (обязательное дополнение).
Критические принципы: без брокера; цена сигнала ≠ цена исполнения;
никаких молчаливых допущений; никаких выдуманных цен; VPM только
ПОТРЕБЛЯЕТ проверенную цену.

---

## 1. Кто владеет «исполнением»: разведение доменов (PD-6)

| Домен | Компонент | Статус |
|---|---|---|
| решение «передать кандидата дальше» | Risk Gate (H.7.2.3) — DC-6 | архитектура принята |
| решение «что делать с кандидатом» | VPM (H.7.3) — DC-7 детализация | эта стадия |
| предоставление проверенной execution price | доверенный orchestration/execution-price provider (glue-контур владельца) — OWNER_EXPLICIT | обязательство glue (PD-6) |
| выбор правила цены (next-bar-open/tick/…) | provider / будущий H.7.5 | вне VPM (PD-6) |
| объекты ордероподобной формы | только H.7.5 (DC-8, N-12 [ФАКТ]) | будущая стадия |
| источник рыночных данных | H.3 state_payload [ФАКТ instance.py:790-794] → glue → MarketDataView (справочный) | принятая архитектура |

**Режим v1 (PD-6):** DIRECT — немедленный детерминированный переход
от пары (SignalRecord, RiskVerdict) + обязательной валидированной
`ExecutionPrice` (OWNER_EXPLICIT) + политики владельца. VPM НЕ
выбирает цену, НЕ «дожидается» цены, НЕ создаёт pending-очередей и
fill engine.

## 2. Четыре типа цен — строгое разведение

| Тип | Существует в VPM? | Назначение | Статус |
|---|---|---|---|
| **SIGNAL_PRICE** | НЕТ (в DC-5/DC-6 поля цены нет [ФАКТ]) | цена, на которой стратегия сформировала сигнал | упоминание — только для запрета подмены |
| **EXECUTION_PRICE** | ДА — единственная цена переходов OPENED/CLOSED | виртуальное исполнение | `ExecutionPrice` (VP-5; с price_source_policy) |
| **MARK_PRICE** | ДА — только снимки (unrealized/exposure) | оценка текущей стоимости | `ReferencePrice` (VP-6); НИКОГДА не цена перехода |
| **REFERENCE/DIAGNOSTIC_PRICE** | ДА — справочный контекст | диагностика/снимки контекста | `MarketDataView` (VP-1); НЕ источник выбора цены |

Типы НЕ взаимозаменяемы; VPM не преобразует один тип в другой
(mark → execution запрещён явно — §4.4 ТЗ).

## 3. Источник виртуальной цены исполнения (PD-6 — RESOLVED)

**[ФАКТ] База:** DC-5/DC-6 не содержат цен; единственные публичные
ценовые источники — H.3 `state_payload().last_price/last_bar`
[ФАКТ]; `last_price` заполняется только MARKET_DATA_UPDATE — в
бар-прогонах None.

**Решение владельца (PD-6):** DIRECT + обязательная явно
подтверждённая execution price от доверенного provider. Объект
`ExecutionPrice` (поля — provenance-контракт §2): price,
price_basis (OWNER_EXPLICIT), source, price_time + time_policy,
stream_epoch, state_version, event_id, sequence_number,
signal_decision_sha256, **price_source_policy**
{SAME_EVENT_LATER_POINT | LATER_EVENT}, causality_token,
slippage/normalization provenance, execution_price_sha256.

**Запрещено в VPM** (`FORBIDDEN_PRICE_FALLBACKS`): LAST_KNOWN_PRICE,
PREVIOUS_CANDLE_CLOSE, CURRENT_CANDLE_CLOSE,
ARBITRARY_MARKET_DATA_VIEW, ZERO_PRICE, PREVIOUS_OPERATION_PRICE.

## 4. Причинная последовательность цены (H.7.3.2 — Блокер №2 устранён)

**Принцип:** валидация цены зависит ТОЛЬКО от публичных якорей
сигнала (DC-5 [ФАКТ model.py:173-177]) и самой цены. НИКАКОЙ
зависимости от confirmed/applied watermark'ов VPM. Четыре независимых
понятия (§4.2 ТЗ): A) подтверждение предшествующего префикса
(advance); B) происхождение/причинность цены (этот раздел); C)
подтверждение текущего сигнала (advance(S) до контекста); D)
подтверждение применения перехода (applied_watermark внутри apply()).
Никакой цикличности.

ExecutionPrice валидна для сигнала S ⇔ (provenance-контракт §3):

1. `stream_epoch == S.stream_epoch` (иначе PRICE_EPOCH_MISMATCH);
2. `signal_decision_sha256 == S.decision_sha256` (иначе
   PRICE_SIGNAL_MISMATCH);
3. `state_version ≥ S.state_version_after` — цена не раньше
   формирования сигнала (иначе PRICE_CAUSALITY_REJECTED); верхней
   границы НЕТ (легальная будущая цена — LATER_EVENT);
4. `price_source_policy`-согласованность с event-якорями:
   SAME_EVENT_LATER_POINT (те же event_id/sequence_number, что у
   сигнала) или LATER_EVENT (строго позже в той же эпохе); иное →
   PRICE_CAUSALITY_REJECTED.

Нарушение → `EXECUTION_PRICE_REJECTED` (диагностический отказ;
состояние не меняется; state-changing slot НЕ занимается; повтор
после получения корректной цены допустим). Структурно невалидный
объект → PositionInputError; семантически невалидный → диагностика.

**Look-ahead (§4.4 ТЗ):** запрещены CURRENT_CANDLE_CLOSE сигнальной
свечи как автоматическая цена; LAST_KNOWN_PRICE;
PREVIOUS_CANDLE_CLOSE как автоматическая цена; произвольный
MARK_PRICE как execution; цена без проверяемой причинной связи;
цена из будущего события, не разрешённого контрактом provider
(future-цена легальна ТОЛЬКО через LATER_EVENT с явной
причинностью). Допустимый будущий механизм: H.7.5/provider
предоставляет next-bar-open/next-tick с подтверждаемой причинностью;
H.7.3 такую цену НЕ выбирает самостоятельно.

## 5. Candle- и tick-режимы; порядок событий; stale/missing/gaps

* **Candle/tick:** VPM безразличен режим источника — цена приходит
  как готовый объект от provider'а; VPM не агрегирует тики и не
  интерпретирует OHLC.
* **Порядок событий:** VPM обрабатывает строго в порядке потока
  (T-1 [ФАКТ]); PD-20-протокол (advance-only; baseline-модель)
  гарантирует сплошной подтверждённый префикс (GAP при v >
  confirmed+1; повтор — идемпотентный no-op; после RESET отсчёт от
  epoch_baseline — Блокер №1).
* **Stale/missing цена:** «stale»-семантика H.7.3.1 (по watermark)
  удалена; причины отказа: PRICE_UNAVAILABLE (нет объекта),
  PRICE_CAUSALITY_REJECTED (нарушение §4), PRICE_EPOCH_MISMATCH,
  PRICE_SIGNAL_MISMATCH, PRICE_VALIDATION_FAILED,
  PRICE_PRECISION_MISMATCH. Переход отклонён; НИКОГДА не ноль и не
  «последняя известная» (PD-15).
* **Гэпы в событиях:** отбракованы upstream [ФАКТ]; гэпы ПОДТВЕРЖДЕНИЙ
  — GAP_DETECTED (fail-closed).
* **Недоступные рыночные данные:** детерминированная диагностика на
  каждую попытку; слой жив; изоляция экземпляров (P-24/S-6 [ФАКТ]).

## 6. Частичная симуляция исполнения — граница v1

Не существует: частичных филлов, распределения qty, задержек,
«ордера в рынке» (PD-5/PD-6). Полная симуляция — H.7.5 (DC-8
[ФАКТ]: fill применяется к позиции ровно один раз; цена филла — по
политике владельца, без них fill не собирается — fail-closed).
Активация FILL-режима — конфигурация прогона (N-12 [ФАКТ]); шов —
DOWNSTREAM_INTEGRATION §4.

## 7. Детерминированный повтор (replay)

Повтор прогона по тем же данным → побитово одинаковые переходы:
(а) порядок потока детерминирован (T-1 [ФАКТ]); (б) цена — готовый
объект с детерминированной provenance (identity-хеш без processing
timestamp — V-9=B); (в) арифметика IEEE-754 с фиксированным
порядком операций (вкл. fee-модель Блокера №3 — начисление/погашение
accrued_entry_fee детерминированы); (г) canonical_json-хеши [ФАКТ];
(д) ноль случайности/сети/часов [ФАКТ AST-гейты]. Восстановление —
replay журнала VPM (PD-13; до завершения — UNRECOVERED fail-closed).

## 8. Точность, округление, единицы (PD-7/PD-12)

* ROUNDING_POLICY = NONE: VPM не округляет/не квантует молча;
  несоответствие tick_size/price_precision (если заданы) →
  PRICE_PRECISION_MISMATCH; нормализация — только upstream с
  provenance-отражением (normalization-поле).
* Единицы/валюта — units_policy (PD-12): явные метки; без
  конвертации; несовместимые единицы → агрегат недоступен.

## 9. Комиссии (PD-8; Блокер №3 — сводка)

fees_policy: PER_TRANSITION_AMOUNT; ОБЯЗАТЕЛЬНЫЕ явные суммы
entry_fee_amount/exit_fee_amount (отсутствие ≠ 0 →
PositionConfigError; явный 0 допустим). Модель учёта v1.2: OPENED
начисляет accrued_entry_fee (без realized-результата); CLOSED
вычитает ОБЕ комиссии РОВНО один раз (realized = gross −
accrued_entry_fee − exit_fee_amount; погашение accrued). RESET_CLEARING
— без комиссии. Slippage — только provenance. Полная модель и
числовые примеры A–E — ACCOUNTING_AND_PNL_MODEL.md §2/§11.

## 10. Явные не-допущения (anti-silent-assumptions)

1. Цена сигнала как цена исполнения — такого поля нет; подмена
   запрещена.
2. «Нет данных = 0» — запрещено (PD-15).
3. Авто-выбор базиса — запрещён; единственный базис OWNER_EXPLICIT.
4. Синтетические/исторические цены как «наблюдения» — запрещены;
   вся provenance в объекте цены.
5. Авто-fallback — запрещён (FORBIDDEN_PRICE_FALLBACKS).
6. VPM не «дожидается» цены (нет pending) — нет цены → отказ;
   retry — ответственность glue.
7. Цена не проверяется по watermark'ам VPM (Блокер №2) — только по
   якорям сигнала.
