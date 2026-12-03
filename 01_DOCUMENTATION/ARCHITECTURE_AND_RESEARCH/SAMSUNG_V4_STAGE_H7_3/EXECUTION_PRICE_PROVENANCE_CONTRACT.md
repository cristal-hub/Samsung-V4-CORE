# SAMSUNG V4 — STAGE H.7.3.3
# EXECUTION_PRICE_PROVENANCE_CONTRACT — КОНТРАКТ ЦЕНЫ ИСПОЛНЕНИЯ (PD-6/PD-7/PD-8)

**Дата:** 2026-12-02 (редакция H.7.3.3 — Targeted Critical Corrections
& Protocol Consistency Verification; DOCUMENTATION ONLY /
ARCHITECTURE ONLY).
**База:** `b90e2f79d41c9dc7e6d95ddc282854a5f90b43c8` (H.7.3.2).
**Статус:** [УТВЕРЖДЕНО РЕШЕНИЯМИ ВЛАДЕЛЬЦА PD-6/PD-7/PD-8;
CORRECTION-2 H.7.3.3 подтверждает: цена НЕ зависит от watermark'ов
VPM — валидация только по якорям сигнала; канонический порядок —
EVENT_ORDERING §3 и H7_3_3_ADVANCE_APPLY_SCENARIO_MATRIX].
Правила цены §1-§8 стабильно перенесены из H.7.3.2 (изменения против
H.7.3.1 — §9; протокол коррекции — `H7_3_3_CORRECTION_REPORT.md`).

---

## 1. Четыре типа цен — строгое разведение (§4.3 ТЗ)

| Тип | Контракт | Назначение | Источник | Допустимость использования |
|---|---|---|---|---|
| **SIGNAL_PRICE** | — (в DC-5/DC-6 поля цены НЕТ [ФАКТ decision_model.py:281-306]) | гипотетическая цена, на которой стратегия сформировала сигнал | отсутствует в upstream-контрактах | В VPM НЕ существует и НЕ выводится; упоминание — только для запрета подмены |
| **MARK_PRICE** | `ReferencePrice` (§4) | оценка текущей стоимости для unrealized PnL/exposure | glue/provider на версию состояния | Только снимки/диагностика (PD-9/PD-10); НИКОГДА не цена перехода |
| **EXECUTION_PRICE** | `ExecutionPrice` (§2) | цена виртуального перехода (открытие/закрытие) | доверенный orchestration/execution-price provider (OWNER_EXPLICIT) | Единственная цена переходов OPENED/CLOSED; RESET_CLEARING — без цены (PD-11) |
| **REFERENCE/DIAGNOSTIC_PRICE** | `MarketDataView` (справочный контекст) | диагностический снимок рыночного контекста | glue из state_payload H.3 [ФАКТ instance.py:790-794] | Только журнальная диагностика/снимки; НЕ цена перехода; НЕ источник выбора цены |

Типы НЕ взаимозаменяемы; VPM не преобразует один тип в другой
(mark → execution запрещён явно); любая цена в переходе — ТОЛЬКО
ExecutionPrice с полной provenance.

## 2. Контракт `ExecutionPrice` (frozen dataclass)

Единственный источник цены перехода. Конструируется ДОВЕРЕННЫМ
orchestration/execution-price provider (glue-контур владельца),
НЕ вызывающим кодом произвольно и НЕ VPM.

### 2.1. Поля (обязательные, если не указано иное)

| Поле | Тип | Правило |
|---|---|---|
| `price` | float > 0, конечное (bool запрещён; NaN/±Infinity запрещены) | значение цены; PD-7: без округления VPM |
| `price_basis` | str, закрытый словарь | v1: только `OWNER_EXPLICIT` (единственный допустимый базис перехода) |
| `source` | str (непустой) | метка доверенного provider; входит в identity |
| `price_time` | str ISO-8601 UTC \| None | event-time цены из данных; None допустим только при `time_policy=EVENT_TIME_ABSENT_DECLARED` |
| `time_policy` | str, закрытый словарь {`EVENT_TIME_PROVIDED`, `EVENT_TIME_ABSENT_DECLARED`} | явное объявление наличия/отсутствия timestamp (PD-6) |
| `stream_epoch` | int ≥ 1 | эпоха цены; ОБЯЗАТЕЛЬНО == signal.stream_epoch (§3) |
| `state_version` | int ≥ 1 | версия состояния-источника цены; правило причинности — §3 |
| `event_id`, `sequence_number` | str, int ≥ 1 | событие-источник цены (причинная последовательность) |
| `signal_decision_sha256` | str hex64 | связь с исходным сигналом (decision_sha256 сигнала) |
| `price_source_policy` | str, закрытый словарь {`SAME_EVENT_LATER_POINT`, `LATER_EVENT`} | ЗАЯВЛЕННАЯ provider-ом причинная политика источника цены (валидация — §3.4; Блокер №2) |
| `causality_token` | str (непустой) | детерминированная метка provider (например canonical_sha256({provider_version, event_id, sequence_number, state_version})); VPM фиксирует и включает в identity |
| `slippage` | Mapping \| None | provenance: {applied: bool, method: str \| None, provider_version: str} — provider помечает скорректированную цену; VPM НЕ применяет slippage (PD-8) |
| `normalization` | Mapping \| None | provenance нормализации upstream (PD-7): {applied: bool, method: str \| None, tick_size: float \| None, provider_version} |
| `execution_price_sha256` | str hex64 | canonical identity (§2.3); вычисляется и верифицируется при конструировании |

### 2.2. Валидация (при конструировании — fail-closed)

1. `price` — конечное положительное float (bool запрещён).
2. `price_basis == OWNER_EXPLICIT`.
3. `source` непустая строка.
4. `time_policy == EVENT_TIME_PROVIDED` ⇒ `price_time` не None;
   `EVENT_TIME_ABSENT_DECLARED` ⇒ `price_time is None`.
5. `stream_epoch ≥ 1`; `state_version ≥ 1`; `sequence_number ≥ 1`.
6. `signal_decision_sha256` — hex64.
7. `price_source_policy` ∈ закрытого словаря; согласованность с
   event-якорями проверяется на apply (§3.4) — provider декларирует,
   VPM проверяет.
8. `causality_token` непустой.
9. `execution_price_sha256` пересчитывается из payload и сверяется
   (несовпадение — дефект сборки → PositionInputError на apply).

### 2.3. Identity

`execution_price_sha256 = canonical_sha256({price, price_basis,
source, price_time, time_policy, stream_epoch, state_version,
event_id, sequence_number, signal_decision_sha256,
price_source_policy, causality_token, slippage, normalization})` —
canonical_json (sort_keys, allow_nan=False [ФАКТ конвенций]);
processing timestamp в payload ОТСУТСТВУЕТ (V-9=B [ПРИНЯТО]).

## 3. Причинная последовательность цены (Блокер №2 — РЕШЕНИЕ)

**Принцип H.7.3.2:** валидация цены зависит ТОЛЬКО от публичных
якорей сигнала (DC-5 [ФАКТ model.py:173-177]) и самой цены. НИКАКОЙ
зависимости от confirmed/applied watermark'ов VPM (устранена
циклическая зависимость H.7.3.1: подтверждение события S происходило
после apply, а apply требовал валидной цены, чья валидность
проверялась по подтверждению S — замкнутый круг; см.
H7_3_2_CORRECTION_REPORT §2).

ExecutionPrice валидна для применения к сигналу S ⇔:

1. **Эпоха:** `execution_price.stream_epoch == S.stream_epoch`
   (строгое равенство; нарушение → PRICE_EPOCH_MISMATCH).
2. **Принадлежность:** `execution_price.signal_decision_sha256 ==
   S.decision_sha256` (нарушение → PRICE_SIGNAL_MISMATCH).
3. **Не-раньше-сигнала:** `execution_price.state_version ≥
   S.state_version_after` — цена сформирована на состоянии, не
   ПРЕДШЕСТВУЮЩЕМ моменту формирования сигнала (цена «до сигнала»
   = look-ahead; нарушение → PRICE_CAUSALITY_REJECTED). Верхней
   границы по state_version НЕТ (легальная будущая цена — LATER_EVENT,
   п.4).
4. **Заявленная политика источника (price_source_policy):**
   * `SAME_EVENT_LATER_POINT`: `execution_price.event_id ==
     S.event_id` И `execution_price.sequence_number ==
     S.sequence_number` — цена из ТОГО ЖЕ события, что породило
     сигнал, но в более поздней точке принятия решения
     (провайдерскую политику «не использовать close, по которому
     сформирован сигнал, если close участвует в предикатах» VPM
     не проверяет — она вне контракта; VPM фиксирует метку,
     владелец аудирует provider);
   * `LATER_EVENT`: `execution_price.sequence_number >
     S.sequence_number` И `execution_price.state_version >
     S.state_version_after` И `execution_price.stream_epoch ==
     S.stream_epoch` — цена из СТРОГО ПОСЛЕДУЮЩЕГО события той же
     эпохи (next-bar-open / next-tick — домен provider / H.7.5;
     H.7.3 цену не выбирает, только проверяет ЗАЯВЛЕННУЮ
     причинность);
   * любое другое сочетание (цена из события, предшествующего
     сигналу; произвольное событие без declared policy;
     event_id/sequence_number не согласованы с заявленной
     политикой) → PRICE_CAUSALITY_REJECTED.
5. **Look-ahead-запреты (§4.4 ТЗ; PD-6):** запрещено
   CURRENT_CANDLE_CLOSE сигнальной свечи как автоматическая цена;
   LAST_KNOWN_PRICE; PREVIOUS_CANDLE_CLOSE как автоматическая цена;
   произвольный MARK_PRICE как execution; цена без проверяемой
   причинной связи с сигналом; цена из будущего события, не
   разрешённого контрактом provider (future-цена легальна ТОЛЬКО
   через LATER_EVENT-политику с явной причинностью). Все
   автоматические fallback запрещены (`FORBIDDEN_PRICE_FALLBACKS`
   §5). Допустимый будущий механизм: H.7.5 / provider предоставляет
   next-bar-open / next-tick с подтверждаемой причинностью и
   временной последовательностью; H.7.3 такую цену НЕ выбирает
   самостоятельно.

Нарушение любого правила → диагностический отказ
`EXECUTION_PRICE_REJECTED` с reason из словаря (переход отклонён;
состояние не меняется; state-changing idempotency slot НЕ занимается;
повтор после получения корректной цены допустим — PD-15/PD-17).
Структурно невалидный объект (§2.2) → PositionInputError (шаг 1
стражей); семантически невалидный (§3) → диагностический отказ.

## 4. Контракт `ReferencePrice` (mark; PD-9/PD-10)

frozen dataclass для снимков (unrealized PnL, exposure):

| Поле | Тип | Правило |
|---|---|---|
| `price` | float > 0, конечное | оценка |
| `source` | str (непустой) | метка provider |
| `stream_epoch`, `state_version` | int | якоря: сверяются адаптером с требованиями снимка (строгие правила — PD-20-протокол §3.1) |
| `reference_price_sha256` | str hex64 | canonical identity (payload без processing timestamp) |

Использование: ТОЛЬКО в `portfolio_view(mark=...)`-снимках; никогда
в переходах. Недоступность/невалидность → None + причина (PD-9/PD-15);
никогда не ноль; никогда не конвертируется в ExecutionPrice
(запрет «произвольный MARK_PRICE в качестве цены исполнения» — §3.5).

## 5. Запрещённые механизмы (закрытые словари; PD-6/PD-15)

`FORBIDDEN_PRICE_FALLBACKS` = {LAST_KNOWN_PRICE,
PREVIOUS_CANDLE_CLOSE, CURRENT_CANDLE_CLOSE,
ARBITRARY_MARKET_DATA_VIEW, ZERO_PRICE, PREVIOUS_OPERATION_PRICE} —
все запрещены решением PD-6; реализация не содержит ни одного
(SAFETY-обзор; ROADMAP группа C/G). Ценовая политика VPM
(`price_policy` в PositionOperationPolicy) = {basis:
OWNER_EXPLICIT, provider_versions: закрытый список доверенных
source-меток}. `PRICE_BASIS_VALUES` перехода v1 = {OWNER_EXPLICIT}.

## 6. Взаимодействие с PD-7 (точность)

VPM: ROUNDING_POLICY = NONE — не округляет, не квантует, не «чинит»
цену. Проверка соответствия tick_size/price_precision (если заданы):
несоответствие → EXECUTION_PRICE_REJECTED / PRICE_PRECISION_MISMATCH.
Нормализация — только upstream: provider помечает её в
`normalization` (provenance); VPM принимает цену как есть и фиксирует
provenance в журнале перехода.

## 7. Взаимодействие с PD-8 (комиссия/проскальзывание)

Комиссии — явные суммы fees_policy (PER_TRANSITION_AMOUNT;
entry_fee_amount/exit_fee_amount; обязательные поля; отсутствие ≠ 0
→ PositionConfigError; явный 0 допустим). Полная модель учёта (v1.2:
аккумулирование entry fee на позиции; вычитание РОВНО ОДИН раз в
CLOSED) — `ACCOUNTING_AND_PNL_MODEL.md` §2 (редакция H.7.3.2;
Блокер №3). RESET_CLEARING — fees_amount=None (без комиссии — PD-11).
Slippage: только provenance-поле; VPM не применяет/не вычисляет.

## 8. Журнальное отражение

Каждый state-changing переход несёт в payload полный
ExecutionPrice.as_dict() (включая price_source_policy,
causality_token, provenance slippage/normalization, identity-хеш) —
полная воспроизводимость выбора цены. Диагностические отказы цены
несут reason из словаря PD-15 + якоря невалидной цены (если объект
существовал) без значений полей успеха.

## 9. Изменения против H.7.3.1 (сводка)

| # | H.7.3.1 | H.7.3.2 | Причина |
|---|---|---|---|
| 1 | Причинность: `state_version ≥ S.state_version_after` И `state_version ≤ confirmed_watermark_after_S` (верхняя граница по неподтверждённому watermark'у → цикл с apply) | Верхняя граница УДАЛЕНА; цена проверяется только по якорям сигнала + declared price_source_policy (§3) | Блокер №2 |
| 2 | Поля event_id/sequence_number — справочные | + `price_source_policy` {SAME_EVENT_LATER_POINT, LATER_EVENT} — заявленная причинная политика, валидируемая VPM против якорей сигнала (§3.4); входит в identity | Блокер №2 (проверяемость причинности) |
| 3 | Look-ahead: «same-bar-close допустим как явный выбор provider'а» без структурной метки | SAME_EVENT_LATER_POINT — структурная метка для same-event цены; LATER_EVENT — для next-event цены; остальные сочетания — PRICE_CAUSALITY_REJECTED | Блокер №2 / §4.4 ТЗ |
| 4 | — | Явный запрет MARK_PRICE→execution в терминах словаря (§4) | §4.4 ТЗ |
