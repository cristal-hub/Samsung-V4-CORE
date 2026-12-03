# SAMSUNG V4 — STAGE H.7.3.1
# EXECUTION_PRICE_PROVENANCE_CONTRACT — КОНТРАКТ ЦЕНЫ ИСПОЛНЕНИЯ (PD-6/PD-7/PD-8)

**Дата:** 2026-12-02 (стадия H.7.3.1 — Architecture Decision Resolution &
Consistency Finalization; DOCUMENTATION ONLY / ARCHITECTURE ONLY).
**База:** `1237f7e62176250809e82dee9fe887dfb92bdfdd`.
**Статус:** [УТВЕРЖДЕНО РЕШЕНИЯМИ ВЛАДЕЛЬЦА PD-6/PD-7/PD-8]. Настоящий
документ — обязательный контракт H.7.3.1 для цены исполнения.
Замещает ценовую модель H.7.3.0 (выбор базиса из MarketDataView) —
перечень отличий в `H7_3_1_OWNER_DECISIONS.md` §2.

---

## 1. Четыре типа цен — строгое разведение (задание §4.3)

| Тип | Контракт | Назначение | Источник | Допустимость использования |
|---|---|---|---|---|
| **SIGNAL_PRICE** | — (в DC-5/DC-6 поля цены НЕТ [ФАКТ decision_model.py:281-306]) | гипотетическая цена, на которой策略 сформировала сигнал | отсутствует в upstream-контрактах | В VPM НЕ существует и НЕ выводится; упоминание — только для запрета подмены |
| **MARK_PRICE** | `ReferencePrice` (§4) | оценка текущей стоимости для unrealized PnL/exposure | glue/provider на версию состояния | Только снимки/диагностика (PD-9/PD-10); НИКОГДА не цена перехода |
| **EXECUTION_PRICE** | `ExecutionPrice` (§2) | цена виртуального перехода (открытие/закрытие) | доверенный orchestration/execution-price provider (OWNER_EXPLICIT) | Единственная цена переходов OPENED/CLOSED; RESET_CLEARING — без цены (PD-11) |
| **REFERENCE/DIAGNOSTIC_PRICE** | `MarketDataView` (справочный контекст) | диагностический снимок рыночного контекста | glue из state_payload H.3 [ФАКТ instance.py:790-794] | Только журнальная диагностика/снимки; НЕ цена перехода; НЕ источник выбора цены |

Правила разведения: типы НЕ взаимозаменяемы; VPM не преобразует один
тип в другой (mark → execution запрещён явно — задание §4.3); любая
цена в переходе — ТОЛЬКО ExecutionPrice с полной provenance.

## 2. Контракт `ExecutionPrice` (frozen dataclass)

Единственный источник цены перехода. Конструируется ДОВАЕРЕННЫМ
orchestration/execution-price provider (glue-контур владельца),
НЕ вызывающим кодом произвольно и НЕ VPM.

### 2.1. Поля (обязательные, если не указано иное)

| Поле | Тип | Правило |
|---|---|---|
| `price` | float > 0, конечное (bool запрещён; NaN/±Infinity запрещены) | значение цены; PD-7: без округления VPM |
| `price_basis` | str, закрытый словарь | v1: только `OWNER_EXPLICIT` (единственный допустимый базис перехода) |
| `source` | str (непустой) | метка доверенного provider (например `glue_execution_price_provider_v1`); не-identity? — входит в identity (см. §2.3) |
| `price_time` | str ISO-8601 UTC \| None | event-time цена из данных; None ДОПУСТИМ только если provider явно декларирует отсутствие (поле `time_policy`); в identity входит |
| `time_policy` | str, закрытый словарь {`EVENT_TIME_PROVIDED`, `EVENT_TIME_ABSENT_DECLARED`} | явное объявление наличия/отсутствия timestamp (контракт допускает отсутствие только явно — PD-6) |
| `stream_epoch` | int ≥ 1 | эпоха, к которой относится цена; ОБЯЗАТЕЛЬНО == signal.stream_epoch |
| `state_version` | int | версия состояния, на которую рассчитана/подтверждена цена; правило причинности — §3 |
| `event_id`, `sequence_number` | str, int | привязка к событию-источнику цены (причинная последовательность) |
| `signal_decision_sha256` | str hex64 | связь с исходным сигналом (decision_sha256 сигнала, к которому применяется цена) |
| `causality_token` | str (непустой) | информация для проверки причинной последовательности: детерминированная метка provider (например, `canonical_sha256({provider_version, event_id, sequence_number, state_version})`); VPM не интерпретирует семантику, но фиксирует и включает в identity |
| `slippage` | Mapping \| None | provenance-отражение: {applied: bool, method: str \| None, provider_version: str} — provider помечает скорректированную цену; VPM НЕ применяет slippage сам (PD-8) |
| `normalization` | Mapping \| None | provenance-отражение нормализации цены upstream (PD-7): {applied: bool, method: str \| None, tick_size: float \| None, provider_version} |
| `execution_price_sha256` | str hex64 | canonical identity (§2.3); вычисляется и верифицируется при конструировании (fail-closed; прецедент DC-5/RiskProfile) |

### 2.2. Валидация (при конструировании — fail-closed)

1. `price` — конечное положительное float (bool запрещён).
2. `price_basis == OWNER_EXPLICIT` (v1-словарь: единственное значение).
3. `source` непустая строка.
4. `time_policy == EVENT_TIME_PROVIDED` ⇒ `price_time` не None
   (ISO-8601 UTC из данных события); `EVENT_TIME_ABSENT_DECLARED` ⇒
   `price_time is None` (явное объявление отсутствия).
5. `stream_epoch ≥ 1`; `state_version ≥ 1`; `sequence_number ≥ 1`.
6. `signal_decision_sha256` — hex64.
7. `causality_token` непустой.
8. `execution_price_sha256` пересчитывается из payload и сверяется
   (несовпадение — дефект сборки → PositionInputError на apply).

### 2.3. Identity

`execution_price_sha256 = canonical_sha256({price, price_basis,
source, price_time, time_policy, stream_epoch, state_version,
event_id, sequence_number, signal_decision_sha256, causality_token,
slippage, normalization})` — canonical_json (sort_keys,
allow_nan=False [ФАКТ конвенций]); processing timestamp в payload
ОТСУТСТВУЕТ (V-9=B [ПРИНЯТО]; время — только event-time из данных).

## 3. Причинная последовательность и look-ahead контроль (PD-6)

**Правило (реализация решения владельца):** ExecutionPrice валидна
для применения к сигналу S тогда и только тогда, когда:

1. `execution_price.stream_epoch == S.stream_epoch` (строгое
   равенство эпох; нарушение → PRICE_EPOCH_MISMATCH — переход
   отклонён);
2. `execution_price.signal_decision_sha256 == S.decision_sha256`
   (цена принадлежит именно этому сигналу; нарушение →
   PRICE_SIGNAL_MISMATCH);
3. `execution_price.state_version ≥ S.state_version_after` И
   `execution_price.state_version ≤ confirmed_watermark_after_S`
   — цена подтверждена на состоянии, достигнутом НЕ РАНЬШЕ момента
   формирования сигнала (исключает использование pre-signal данных
   как «исполнения») и НЕ ПОЗЖЕ подтверждённого префикса обработки
   (точная арифметика — `EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md`
   §4; опережение watermark → PRICE_STALE-класс диагностики
   WAITING_FOR_PREFIX);
4. событие-источник цены (`event_id`, `sequence_number`) принадлежит
   той же эпохе и либо совпадает с событием сигнала, либо следует
   ПОСЛЕ него в последовательности потока (никогда до — look-ahead
   запрещён; следующее событие допустимо только как ЯВНО выбранная
   provider-ом цена следующего бара/тика — правило выбора
   next-bar-open/tick находится в provider, не в VPM [PD-6]).

Интерпретация: H.7.3 VPM только ПОТРЕБЛЯЕТ проверенную цену. VPM не
выбирает цену из нескольких, не «дожидается» цены и не создаёт
pending-очередей: если provider не передал валидную ExecutionPrice
вместе с apply()-вызовом → переход отклонён (PRICE_UNAVAILABLE),
повтор после получения цены допустим (диагностический реестр, PD-17).

## 4. Контракт `ReferencePrice` (mark; PD-9/PD-10)

frozen dataclass для снимков (unrealized PnL, exposure):

| Поле | Тип | Правило |
|---|---|---|
| `price` | float > 0, конечное | оценка |
| `source` | str (непустой) | метка provider |
| `stream_epoch`, `state_version` | int | якоряfreshness: обязаны соответствовать требованиям снимка (PD-20-протокол) |
| `reference_price_sha256` | str hex64 | canonical identity (payload без processing timestamp) |

Использование: ТОЛЬКО в `portfolio_view(mark=...)`-снимках; никогда
в переходах. Недоступность/невалидность → None + причина (PD-9/PD-15);
никогда не ноль; никогда не конвертируется в ExecutionPrice.

## 5. Запрещённые механизмы (закрытые словари; PD-6/PD-15)

`FORBIDDEN_PRICE_FALLBACKS` = {LAST_KNOWN_PRICE,
PREVIOUS_CANDLE_CLOSE, CURRENT_CANDLE_CLOSE, ARBITRARY_MARKET_DATA_VIEW,
ZERO_PRICE, PREVIOUS_OPERATION_PRICE} — все перечислены в решении
владельца PD-6; реализация не содержит ни одного (SAFETY-обзор;
ROADMAP группа F). Ценовая политика VPM (`price_policy` в
PositionOperationPolicy) = {basis: OWNER_EXPLICIT, provider_versions:
закрытый список доверенных source-меток (пустой список = любой
доверенный provider помечен в политике явно), precision: PD-7}.
`price_basis`-словарь перехода v1 = {OWNER_EXPLICIT} —
CURRENT_BAR_CLOSE/LAST_PRICE удалены из допустимых базисов перехода
(справочные обозначения контекста остаются только в
MarketDataView-диагностике).

## 6. Взаимодействие с PD-7 (точность)

VPM: ROUNDING_POLICY = NONE — не округляет, не квантует, не
«чинит» цену. Проверка соответствия tick_size/price_precision (если
заданы в политике): несоответствие → EXECUTION_PRICE_REJECTED /
PRICE_PRECISION_MISMATCH (переход отклонён). Нормализация — только
upstream: provider помечает её в `normalization` (provenance); VPM
принимает цену как есть и фиксирует provenance в журнале перехода.

## 7. Взаимодействие с PD-8 (комиссия/проскальзывание)

`fees_amount` перехода = явная сумма из fees_policy
(PER_TRANSITION_AMOUNT; entry_fee_amount/exit_fee_amount; обязательные
поля; None запрещён — отсутствие в конфигурации → PositionConfigError;
явный 0 допустим). RESET_CLEARING — fees_amount=None (без комиссии —
PD-11). Slippage: только provenance-поле ExecutionPrice
(§2.1); VPM не применяет/не вычисляет/не проверяет величину — только
фиксирует факт и метку метода в журнале.

## 8. Журнальное отражение

Каждый state-changing переход несёт в payload: полный
ExecutionPrice.as_dict() (включая provenance slippage/normalization,
causality_token, identity-хеш) — полная воспроизводимость выбора
цены без обращения к provider. Диагностические отказы цены несут
причину из словаря PD-15 + якоря невалидной цены (если объект
существовал) без значения цены в payload-полях успеха.
