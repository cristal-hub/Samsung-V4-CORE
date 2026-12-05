# SAMSUNG V4 — STAGE H.7.5 (PHASE 1: ARCHITECTURE SPECIFICATION)
# ARCHITECTURE_H7_5 — VIRTUAL EXECUTION ENGINE: НАЗНАЧЕНИЕ, ГРАНИЦЫ, ИНВАРИАНТЫ

**Дата:** 2026-12-05. ARCHITECTURE ONLY / DOCUMENTATION ONLY —
реализация кода на этой фазе ЗАПРЕЩЕНА (ноль Python, ноль тестов).
**База:** репозиторий `cristal-hub/Samsung-V4-CORE`, ветка `main`,
базлайн-коммит `b111f384b1f95bef523d1d44a89f7aceb0d3b6fb` (= коммит
интеграции владельцем корректировок PHASE 2.1 H7.4; родительский коммит
`5d0ac37281d70c7401ee251a3ca88d0d139f32a7` — базлайн PHASE 2.1). Все
ссылки [ФАКТ] инспектированы по дереву этого коммита. Архитектурные
документы принятых стадий не изменяются.
**Статус:** настоящий пакет — ПОЛНАЯ архитектурная спецификация стадии
H.7.5 (Virtual Execution Engine). Контракты этой стадии —
**[ПРЕДЛОЖЕНИЕ]** (ED-1…ED-20; `OWNER_DECISION_MATRIX.md`) и не
считаются утверждёнными до ратификации владельцем в ТЗ реализации
H.7.5. Всё, что помечено **[ФАКТ]**, подтверждено кодом/документами
принятых стадий на базлайне `b111f384…`. Всё, что помечено
**[ОТКРЫТО]** / **[БЛОКЕР-РИСК]**, не решается в этом пакете молча.
Никакое предложение настоящего пакета не описывается как
одобренное владельцем.

---

## 1. Назначение стадии

### 1.1. Роль в конвейере

H.7.5 — виртуальный исполнительский слой между Risk Gate (H.7.2.5) и
Virtual Position Manager (H.7.3.1). В режиме DIRECT (текущий v1,
[ФАКТ] `VIRTUAL_EXECUTION_AND_PRICE_MODEL.md` §1) VPM применяет
переходы напрямую от пары (SignalRecord, RiskVerdict) + обязательной
`ExecutionPrice`. H.7.5 вводит ОПЦИОНАЛЬНЫЙ FILL-режим: между
вердиктом и VPM встаёт движок виртуального исполнения, который:

* создаёт виртуальные ордера (VirtualOrder, DC-8 [ФАКТ]);
* управляет жизненным циклом виртуального ордера (закрытый конечный
  автомат — `VIRTUAL_ORDER_LIFECYCLE.md`);
* получает и валидирует доказательства цены исполнения через ЯВНО
  доверенный provider-контракт (`EXECUTION_PRICE_POLICY.md`);
* создаёт виртуальные исполнения (VirtualFill, DC-8 [ФАКТ]);
* отменяет неисполненные виртуальные ордера;
* координирует РОВНО ОДНОКРАТНОЕ применение филла к VPM (протокол
  двух журналов — `RECOVERY_AND_RESET_PROTOCOL.md`);
* ведёт СОБСТВЕННЫЙ append-only ExecutionJournal;
* предоставляет будущий публичный контракт источника для H.7.4 Audit
  Ledger (§11; слой EXECUTION в этой задаче НЕ активируется).

Домен «выбор правила цены (next-bar-open/tick/…)» — provider /
H.7.5 по PD-6 [ФАКТ `H7_3_1_OWNER_DECISIONS.md` §PD-6]; объекты
ордероподобной формы создаёт ТОЛЬКО H.7.5 (N-12 [ФАКТ
`DOWNSTREAM_ARCHITECTURE.md` §5.2]). Настоящая стадия реализует
именно этот отложенный домен и шов
`DOWNSTREAM_INTEGRATION.md` §4 (H.7.3.4) / §4 (H.7.4) [ФАКТ].

### 1.2. Обязанности (полный список)

| # | Обязанность | Детализация |
|---|---|---|
| R1 | Создание VirtualOrder по разрешённому вердикту при явном разрешении исполнения | §4; ED-9/ED-18 |
| R2 | Закрытый жизненный цикл ордера/филла | `VIRTUAL_ORDER_LIFECYCLE.md` |
| R3 | Получение/валидация доказательств цены через доверенный provider-контракт | `EXECUTION_PRICE_POLICY.md` |
| R4 | Создание VirtualFill; pre-flight валидация до FILL_CREATED | ED-20; `EXECUTION_PRICE_POLICY.md` §4 |
| R5 | Координация РОВНО ОДНОКРАТНОГО применения филла к VPM | `RECOVERY_AND_RESET_PROTOCOL.md` §1-§4 |
| R6 | Отмена неисполненных ордеров (в т.ч. при RESET) | `VIRTUAL_ORDER_LIFECYCLE.md` §4; `RECOVERY_AND_RESET_PROTOCOL.md` §5 |
| R7 | Собственный append-only ExecutionJournal с per-record identity | §8; ED-13 |
| R8 | Собственный recovery (replay собственного журнала) + протокол двух журналов | `RECOVERY_AND_RESET_PROTOCOL.md` §2-§4 |
| R9 | Будущий контракт источника для H.7.4 (без активации слоя) | §11; ED-14 |

### 1.3. Запреты (полный список; каждый пункт проверяем)

H.7.5 НИКОГДА:

1. не генерирует торговые сигналы и не интерпретирует решения
   (домены H.6/H.7.0/H.7.1 [ФАКТ N-1/N-3/N-5]);
2. не принимает решения Risk Gate и не ослабляет их (домен H.7.2.5
   [ФАКТ N-7; PERMITTED ≠ приказ — `risk_gate/verdict.py` docstring]);
3. не вычисляет и не меняет размер позиции (домен VPM: PD-3/PD-4
   [ФАКТ]; `policy.quantity_for()` — единственный источник ENTRY-
   количества, тот же объект политики, что передан VPM);
4. не владеет состоянием виртуальной позиции (домен VPM [ФАКТ
   `SAFETY_AND_STATE_MODEL.md` §1]; H.7.5 читает ТОЛЬКО публичные
   read-only view — `position_view()`/`portfolio_view()`);
5. не пишет напрямую в глобальную audit-chain H.7.4 (PD-19/N-10
   [ФАКТ]; единственный писатель chain — Audit Ledger);
6. не взаимодействует с брокером, не создаёт реальных или sandbox-
   ордеров, не выполняет сетевых вызовов (N-9 [ФАКТ
   `DOWNSTREAM_ARCHITECTURE.md` §4.5]; FORCE_TRADE не существует);
7. не использует реальные деньги (политика READ ONLY / RESEARCH
   ONLY / VIRTUAL EXECUTION ONLY / NO LIVE ORDERS / NO REAL MONEY);
8. не вызывает lifecycle H.3/H.5 и не мутирует состояние H.3/H.5/H.6
   (N-11/граница lifecycle [ФАКТ `DOWNSTREAM_ARCHITECTURE.md` §5.1/§5.3]);
9. не изменяет принятые пакеты: `runtime_orchestration/`,
   `decision_engine/`, `decision_stream/`, `signal_interpretation/`,
   `risk_gate/`, `virtual_position/`, `audit_ledger/` (§4 задания);
10. не подменяет типы цен (SIGNAL_PRICE/MARK_PRICE не являются ценами
    перехода — [ФАКТ] `EXECUTION_PRICE_PROVENANCE_CONTRACT.md` §1);
11. не применяет fallback цены/количества (`FORBIDDEN_PRICE_FALLBACKS`
    [ФАКТ PD-6/PD-15]; `FORBIDDEN_QUANTITY_SOURCES` [ФАКТ PD-4]).

Интеграция — ТОЛЬКО через существующие публичные API и внешнюю
композицию/glue (§4 задания; прецедент glue-исполнения протоколов —
C-1…C-10 H.7.3.4 [ФАКТ `manager.py` module docstring]).

## 2. Активация и граница разрешения исполнения (N-12)

**[ФАКТ N-12]** (`DOWNSTREAM_ARCHITECTURE.md` §5.2): объекты
ордероподобной формы создаёт ТОЛЬКО Virtual Execution Engine; слой
активен только при явном флаге конфигурации прогона, входящем в
`<layer>_config_sha256` (N-22); по умолчанию (конфигурация не задана)
слой не создаёт объекты и фиксирует причину EXECUTION_NOT_PERMITTED
в аудите.

**[ПРЕДЛОЖЕНИЕ ED-18]** — конкретизация для H.7.5:

1. Конфигурация слоя — frozen-объект `ExecutionConfig`
   (blueprint — `IMPLEMENTATION_ROADMAP.md` §2) с полями
   `execution_policy_version`, `execution_enabled: bool`
   (значение по умолчанию — False), `price_event_kinds`
   (v1 — ровно {BAR_CLOSED}; ED-6), служебными блоками provider-
   контракта; identity — `execution_config_sha256 = canonical_sha256`
   (payload без самого поля; N-22-зеркало [ФАКТ
   `DATA_CONTRACTS_H7_4.md` §7 audit_config_sha256]).
2. `RiskVerdict.allowed=True` (DC-6 [ФАКТ]) — НЕ разрешение на
   исполнение. Разрешение — отдельный явный флаг
   `execution_enabled=True` в конфигурации прогона. Оба условия
   (allowed verdict + явное разрешение) обязательны одновременно.
3. `execution_enabled=False` (в т.ч. конфигурация не задана):
   ордер НЕ создаётся, филл НЕ создаётся; glue для КАЖДОГО allowed-
   вердикта обращается к движку, который возвращает fail-closed
   результат `ORDER_NOT_CREATED(reason=EXECUTION_NOT_PERMITTED)` и
   журналирует audit-only диагностическую запись `order_not_created`
   (ED-13) — причина наблюдаема через собственный журнал слоя и
   будущий интеграционный контракт аудита (§11). Альтернатива
   «glue замалчивает обращение к движку» запрещена: отказ должен
   быть наблюдаем (§6.1 задания; N-12-прецедент fail-closed Q-1).
4. Флаг входит в `execution_config_sha256`: смена разрешения =
   другая identity конфигурации (смена при непустом журнале —
   запрещена, зеркало PD-17-policy-binding / OD-14 [ФАКТ
   `DATA_CONTRACTS_H7_4.md` §7]).
5. Умолчание — исполнение ЗАПРЕЩЕНО (fail-closed; отсутствие
   конфигурации не интерпретируется как разрешение).

Режим конвейера (DIRECT | FILL) — выбор glue на уровне прогона:
DIRECT — текущее принятое поведение [ФАКТ PD-6]; FILL — настоящий
пакет. VPM в обоих режимах использует ОДНИ И ТЕ ЖЕ публичные API
(`advance()`/`apply()`/`on_reset()`) — VPM не знает о режиме
([ФАКТ] `DOWNSTREAM_INTEGRATION.md` §4 H.7.3.4: «VPM и в FILL-режиме
только потребляет проверенную цену»).

## 3. Компонентная декомпозиция (предложение; ED-1)

Имя пакета `virtual_execution/` утверждено владельцем (V-11=ACCEPT
[ФАКТ `DOWNSTREAM_ARCHITECTURE.md` §9]; имя компонента Virtual
Execution Engine — та же ратификация). Внутренняя компоновка —
[ПРЕДЛОЖЕНИЕ ED-1] (ратификация в ТЗ реализации):

| Модуль | Содержание | Аналог-прецедент [ФАКТ] |
|---|---|---|
| `virtual_execution/model.py` | frozen-объекты VirtualOrder/VirtualFill + identity-функции order_sha256/fill_sha256 | `virtual_position/model.py` |
| `virtual_execution/dictionaries.py` | закрытые словари (§8.2) | `virtual_position/dictionaries.py` |
| `virtual_execution/journal.py` | ExecutionJournal (§8) | `virtual_position/journal.py` |
| `virtual_execution/engine.py` | VirtualExecutionEngine — фасад состояния исполнения | `virtual_position/manager.py` (фасад-прецедент) |
| `virtual_execution/errors.py` | ExecutionConfigError/InputError/StateError/EvaluationError | `virtual_position/errors.py`; модель ошибок downstream [ФАКТ `DOWNSTREAM_ARCHITECTURE.md` §7] |

Движок — единственный владелец реестров ордеров/филлов; glue —
оркестратор протокола (§7; `RECOVERY_AND_RESET_PROTOCOL.md` §1).
Внутри вычислительного ядра — ноль I/O, ноль системного времени,
ноль случайности, ноль потоков (N-20/конвенции [ФАКТ
`DATA_CONTRACTS.md` §1]; AST-гейты — прецедент групп J H.5/H.6).

## 4. Модель данных: VirtualOrder / VirtualFill (конкретизация DC-8)

### 4.1. Upstream-контракт [ФАКТ]

DC-8 (`DATA_CONTRACTS.md` §10 H.6.2): VirtualOrder несёт
`order_sha256`; родословную (verdict_sha256 → signal_sha256 →
decision_sha256); `side` (закрытый набор); `quantity_basis` (данные
владельца [V-2]); `order_policy_version`; `created_event_binding`
(event_id/epoch/state_version). VirtualFill несёт `fill_sha256`;
`order_sha256`; цену — по политике владельца [V-3]; время — по
принятой политике V-9=B (отдельное не-identity поле); без них fill
не собирается (fail-closed). Правила: порядок «заказ → fill»
детерминирован политикой; fill применяется к позиции РОВНО ОДИН
раз; RESET — отмена незавершённых ордеров служебной записью.

### 4.2. Предложение (ED-2/ED-9; ратифицируется в ТЗ)

`VirtualOrder` (frozen dataclass; все поля JSON-безопасны):

| Поле | Тип | Правило |
|---|---|---|
| `order_sha256` | hex64 | canonical identity (§4.4); вычисляется при конструировании и верифицируется (fail-closed) |
| `runtime_instance_id`, `execution_run_id`, `instrument_id` | str | наследуются из SignalRecord verbatim (S-4/N-15 [ФАКТ]) |
| `decision_sha256`, `signal_sha256`, `verdict_sha256` | hex64 | полная родословная [ФАКТ DC-8] |
| `stream_epoch`, `state_version_after`, `event_id`, `event_type`, `sequence_number` | int/str | якоря сигнального события S [ФАКТ DC-5 model.py:173-177] |
| `signal_kind` | str | ENTRY_SIGNAL \| EXIT_SIGNAL (другие в движок не поступают [ФАКТ ROUTABLE_SIGNAL_KINDS]) |
| `side` | str, словарь `ORDER_SIDE_VALUES = {BUY, SELL}` | детерминированный маппинг §4.3 (ED-2) |
| `quantity` | float > 0, конечное | разрешённое количество (ED-9); запись-доказательство, НЕ источник истины (§4.5) |
| `quantity_basis` | str, словарь `ORDER_QUANTITY_BASIS_VALUES = {POLICY_FIXED_VALUE, POLICY_MAPPING, EXIT_REMAINING_POSITION}` | происхождение количества (ED-9; конкретизация DC-8 `quantity_basis`) |
| `order_policy_version` | str | метка владельца (DC-8 [ФАКТ]) |
| `execution_config_sha256` | hex64 | identity конфигурации слоя (N-22; ED-18) |
| `created_event_binding` | frozen Mapping {event_id, stream_epoch, state_version_after} | DC-8 [ФАКТ] |
| `eligible_bar_binding` | frozen Mapping {event_kind: "BAR_CLOSED", stream_epoch, after_sequence_number} | привязка допустимого бара (ED-6; `EXECUTION_PRICE_POLICY.md` §3) |
| `state` | str, словарь `ORDER_STATE_VALUES` | текущее состояние (§5) |

`VirtualFill` (frozen dataclass):

| Поле | Тип | Правило |
|---|---|---|
| `fill_sha256` | hex64 | canonical identity (§4.4) |
| `order_sha256` | hex64 | ссылка на ордер [ФАКТ DC-8] |
| `quantity` | float > 0 | РОВНО `order.quantity` (полный филл; частичных нет — ED-5) |
| `execution_price` | `ExecutionPrice` (VP-5 [ФАКТ `virtual_position/pricing.py`]) | полный объект цены с provenance; НЕ копия полей — именно принятый тип (VPM apply() проверяет isinstance [ФАКТ manager.py guard 1]) |
| `execution_config_sha256` | hex64 | identity конфигурации |
| `state` | str, словарь `FILL_STATE_VALUES = {CREATED, APPLIED, VOIDED}` | жизненный цикл филла (§5) |
| `transition_binding` | frozen Mapping \| None | заполняется ТОЛЬКО при APPLIED (§4.6) |

Время: оба объекта НЕ содержат вычисляемых меток; processing_timestamp
— не-identity метка владельца на УРОВНЕ ЖУРНАЛЬНОЙ записи (V-9=B
[ФАКТ]; прецедент PositionJournal [ФАКТ journal.py:67-124]).

### 4.3. Детерминированный side-маппинг (ED-2)

| Источник | Направление | Side |
|---|---|---|
| ENTRY_SIGNAL + `policy.direction_for(instrument_id) == LONG` | открытие LONG | BUY |
| ENTRY_SIGNAL + `policy.direction_for(instrument_id) == SHORT` | открытие SHORT | SELL |
| EXIT_SIGNAL + `position_view(rid).direction == LONG` | закрытие LONG | SELL |
| EXIT_SIGNAL + `position_view(rid).direction == SHORT` | закрытие SHORT | BUY |

Источники направления: ENTRY — публичный метод
`PositionOperationPolicy.direction_for()` [ФАКТ policy.py:603-609]
(PD-3: только явный OWNER_MAPPING; автопредположение запрещено);
EXIT — публичное read-only поле `PositionView.direction` [ФАКТ
model.py:594-660]. Направление НЕ выводится из типа сигнала
(PD-3 [ФАКТ]) и НЕ читается из приватных структур VPM. Словарь
`{BUY, SELL}` — [ПРЕДЛОЖЕНИЕ] (DC-8 фиксирует закрытый набор без
значений — значения ратифицируются в ТЗ; `OWNER_DECISION_MATRIX.md`
ED-2).

### 4.4. Identity и разделение хешей

Три хеша РАЗДЕЛЕНЫ (§6.7 задания; PD-19-прецедент «каждый hash —
чёткий scope» [ФАКТ]):

```
order_sha256 = canonical_sha256({runtime_instance_id, execution_run_id,
    instrument_id, decision_sha256, signal_sha256, verdict_sha256,
    stream_epoch, state_version_after, event_id, event_type,
    sequence_number, signal_kind, side, quantity, quantity_basis,
    order_policy_version, execution_config_sha256,
    created_event_binding, eligible_bar_binding})

fill_sha256 = canonical_sha256({order_sha256, quantity,
    execution_price_sha256, execution_config_sha256})

record_sha256 (журнальная запись) = canonical_sha256({record_index,
    kind, source, runtime_instance_id, event_time, payload})
    — композиция-зеркало PositionJournal [ФАКТ journal.py:114-124]
```

* canonical_json (sort_keys, allow_nan=False) [ФАКТ конвенций];
* processing_timestamp отсутствует во всех identity-формах (V-9=B);
* `execution_price_sha256` — ВНУТРИ identity филла: два филла с
  разными ценами/якорями — разные identity (зеркало OD-16-границы:
  метки, покрытые source identity, identity-ЗНАЧИМЫ [ФАКТ
  `DATA_CONTRACTS_H7_4.md` §9]);
* порядок: order_sha256 → fill_sha256 → record_sha256 — независимые
  scope, ни один не дублирует другой.

### 4.5. Количество: VPM — единственный источник истины

Позиционный sizing остаётся у VPM (PD-3/PD-4 [ФАКТ]). H.7.5:

* ENTRY: `quantity = policy.quantity_for(instrument_id)` — публичный
  метод ТОГО ЖЕ frozen-объекта `PositionOperationPolicy`, который
  glue передал VPM при конструировании (композиция/glue; §6.4
  задания). Никакого собственного sizing-вычисления; отсутствие
  значения → ордер НЕ создаётся (диагностика, зеркало
  QUANTITY_UNAVAILABLE [ФАКТ manager.py guard 6]).
* EXIT: `quantity = position_view(rid).remaining_qty` — ВЕСЬ
  остаток позиции (PD-5 [ФАКТ]); позиция FLAT → ордер НЕ создаётся
  (зеркало PD-18).
* Значение `order.quantity` — ЗАПИСЬ-ДОКАЗАТЕЛЬСТВО момента создания.
  Источник истины при apply() — VPM (guard 6 пересчитывает
  OPENED-количество из политики [ФАКТ manager.py:747-786]; CLOSED —
  из состояния слота). Расхождение записи с авторитетным значением
  на pre-flight → отказ ДО FILL_CREATED (ED-20) — см.
  `VIRTUAL_ORDER_LIFECYCLE.md` §6.

Поставка политики через композицию: glue создаёт РОВНО ОДИН frozen
`PositionOperationPolicy` (фабрика `build_policy()` [ФАКТ
policy.py:628-711]) и передаёт его (а) в конструктор VPM и (б) в
конструктор движка. H.7.5 вызывает ТОЛЬКО публичные методы политики
(`direction_for`, `quantity_for`, `provider_registered`) и читает
только публичные поля (`position_policy_version`, `config_sha256`,
`price_policy`, `fees_policy`, `units_policy`) — приватные атрибуты
VPM не читаются (S-12-зеркало; §7 задания).

### 4.6. Связка филла с переходом VPM (post-apply)

При FILL_APPLIED фиксируется `transition_binding`:
{transition_sha256, position_id, transition_kind, decision_sha256,
signal_sha256, verdict_sha256, stream_epoch, state_version_after,
execution_price_sha256, applied_watermark:{stream_epoch,
state_version}} — все значения берутся из ПУБЛИЧНОГО
`PositionTransition`/`transition_for()` [ФАКТ manager.py:1684-1695;
model.py TRANSITION_IDENTITY_FIELDS:343-357]. Филл без
transition_binding с state=APPLIED невозможен (fail-closed
конструирования).

## 5. Жизненный цикл — сводка

Закрытый автомат (детально — `VIRTUAL_ORDER_LIFECYCLE.md`):

```
ОРДЕР:   PENDING → FILLED → APPLIED
         PENDING → CANCELLED
ФИЛЛ:    CREATED → APPLIED
         CREATED → VOIDED (служебная отмена окна сбоя/RESET; ED-11/ED-12)
```

Терминальные: APPLIED, CANCELLED (у ордера); APPLIED, VOIDED (у
филла). Переходов из терминальных нет; из FILLED — только → APPLIED;
недопустимый переход — ГРОМКИЙ отказ (ExecutionStateError +
журнальная запись протокольного нарушения), НИКОГДА не тихий no-op
(§6.2 задания). Каждый переход — журнальная запись с собственной
identity (§8).

## 6. Цена исполнения — сводка

Авторитетный контракт — принятый `ExecutionPrice` provenance-контракт
H.7.3 (`EXECUTION_PRICE_PROVENANCE_CONTRACT.md`, PD-6/PD-7/PD-8
[ФАКТ]). H.7.5: получает доказательства цены от ЯВНО доверенного
provider (source зарегистрирован в `policy.price_policy.provider_versions`
— проверка публичным методом `provider_registered()` [ФАКТ
policy.py:611-613]); v1-модель — NEXT_BAR_OPEN: цена = OPEN первого
допустимого бара (BAR_CLOSED, [ФАКТ events.py:75-92]) СТРОГО после
сигнального события; `price_source_policy=LATER_EVENT` (валидация
VPM по якорям сигнала [ФАКТ контракт §3.4]); отсутствующая/невалидная
цена допустимого бара → ЯВНАЯ отмена ордера, НИКОГДА fallback
(FORBIDDEN_PRICE_FALLBACKS [ФАКТ]; §6.5 задания). Детали —
`EXECUTION_PRICE_POLICY.md`.

## 7. Порядок событий — сводка

Ключевой инвариант FILL-режима — **fill-before-advance**: применение
филла сигнала S (по событию T) выполняется ДО advance(T), пока
confirmed watermark VPM == (S.stream_epoch, S.state_version_after)
РОВНО (предусловие apply() [ФАКТ manager.py guard 3,
PREFIX_NOT_CONFIRMED]); после применения S glue подтверждает T через
advance(T) и только затем обрабатывает текущий сигнал события T
(PD-20-протокол сохраняется без изменений). Полная каноническая
последовательность, интеграция Reader, гипотеза H5 singleton-run и
доказательные обязательства — `EVENT_ORDERING_AND_VPM_INTEGRATION.md`.

## 8. ExecutionJournal

### 8.1. Композиция (ED-13; зеркало принятых журналов)

Frozen-записи с полями: `record_index` (монотонный 0-based сквозной
int), `kind`, `source` (РОВНО "EXECUTION" — словарь
`EXECUTION_JOURNAL_SOURCES = {EXECUTION}`), `runtime_instance_id`
(str | None; None-семантика сохранена — сервисные записи без
экземпляра), `event_time` (verbatim из данных, V-9=B; None-правило),
`payload` (полная frozen-форма), `record_sha256` (§4.4),
`processing_timestamp` (НЕ-identity метка владельца). Формулы —
зеркало PositionJournal [ФАКТ journal.py:67-199] и AuditJournal
[ФАКТ audit_ledger/journal.py:76-124].

### 8.2. Закрытые словари v1 (ED-13; расширение — только решение владельца, N-20)

```
ORDER_STATE_VALUES         = {PENDING, FILLED, APPLIED, CANCELLED}
FILL_STATE_VALUES          = {CREATED, APPLIED, VOIDED}
ORDER_SIDE_VALUES          = {BUY, SELL}
ORDER_QUANTITY_BASIS_VALUES= {POLICY_FIXED_VALUE, POLICY_MAPPING,
                              EXIT_REMAINING_POSITION}
CANCELLATION_REASONS       = {RESET, PRICE_EVIDENCE_UNAVAILABLE,
                              PRICE_EVIDENCE_INVALID, ELIGIBLE_BAR_NOT_PROCESSED}
EXECUTION_RECORD_KINDS     = {order_created, fill_created, fill_applied,
                              order_cancelled, reset_cancelled, recovery_ack,
                              order_not_created, fill_voided,
                              execution_blocked, execution_protocol_violation,
                              execution_evaluation_error}
EXECUTION_JOURNAL_SOURCES  = {EXECUTION}
EXECUTION_REASON_CODES     = {EXECUTION_NOT_PERMITTED, OUTSTANDING_ORDER_EXISTS,
                              POSITION_OPEN_ENTRY_IGNORED, NO_OPEN_POSITION_EXIT,
                              QUANTITY_UNAVAILABLE, DIRECTION_UNAVAILABLE,
                              PRICE_EVIDENCE_UNAVAILABLE, PRICE_EVIDENCE_INVALID,
                              DUPLICATE_CONTENT_NOOP, CONFLICTING_REQUEST,
                              PROTOCOL_VIOLATION, JOURNAL_DEFECT}
ELIGIBLE_PRICE_EVENT_KINDS = {BAR_CLOSED}   # v1; ED-6
```

Минимум §6.7 задания покрыт: ORDER_CREATED/FILL_CREATED/FILL_APPLIED/
ORDER_CANCELLED/RESET_CANCELLED/RECOVERY_ACK — kind'ы `order_created`,
`fill_created`, `fill_applied`, `order_cancelled`, `reset_cancelled`,
`recovery_ack`.

### 8.3. Публичный API журнала (удовлетворяет будущему требованию H.7.4)

[ФАКТ требование] `DOWNSTREAM_INTEGRATION.md` §4 п.2 (H.7.4): слой-журнал
H.7.5 становится источником Audit Ledger при условии per-record
identity-хеша (record_sha256) и digest()/digest_for(). Публичный API
(прецедент JournalDigestSource [ФАКТ `PUBLIC_API_AND_DEPENDENCIES.md`
§4 H.7.4; journal.py:125-199 VPM]):

```
all_records() / journal_for(rid) / count() / count_for(rid) /
last_record() / digest() / digest_for(rid) /
verify_record(record) / verify_digest(expected) /
verify_continuity() / rebuild_payload(record)
```

append — ТОЛЬКО внутренняя операция движка (единственный писатель —
прецедент AL-2 [ФАКТ audit_ledger/journal.py:76-86]). Порядок
append-before-state: журнальная запись успешна ДО мутации реестров
(прецедент PD-13/PD-17 [ФАКТ]; AL-2 append-before [ФАКТ]).

## 9. Протокол двух журналов и recovery — сводка

Каноническая последовательность применения (glue-исполнение; ED-10):

```
Шаг 1  ExecutionJournal: append fill_created (ордер PENDING→FILLED)
Шаг 2  glue: vpm.apply(ИСХОДНЫЙ signal, ИСХОДНЫЙ verdict, ExecutionPrice)
       — VPM append-ит собственный PositionTransition
Шаг 3  ExecutionJournal: append fill_applied — ПОСЛЕ верификации
       всех якорей перехода через публичные is_applied()/transition_for()
```

Recovery обрабатывает сбой между ЛЮБОЙ парой шагов (матрица точек
сбоя K0-K4 — `RECOVERY_AND_RESET_PROTOCOL.md` §2); идемпотентные
pre-checks делают каждый шаг повторобезопасным; при непоказуемой
согласованности — fail-closed EXECUTION_BLOCKED (никогда не «тихое
продолжение», никогда слепой повторный apply: повторный `apply()` VPM
— PositionStateError по state-registry [ФАКТ guard 4b], а НЕ
успешный идемпотентный replay). Ограничение честности: v1 H.7.5 —
in-memory; восстановление — ТОЛЬКО из доступного/реинжектированного
журнала с валидными записями; durable restart/snapshot restoration —
H.7.6 (PD-13-зеркало [ФАКТ]; §6.8 задания). In-memory журнал НЕ
переживает завершение процесса — это заявлено явно, не скрыто.

## 10. RESET — сводка

RESET имеет приоритет над ожидающими филлами. Порядок (ED-12;
детально — `RECOVERY_AND_RESET_PROTOCOL.md` §5): (1) обнаружение и
валидация ResetNotice (DC-2 [ФАКТ]); (2) отмена всех outstanding
ордеров старой эпохи (PENDING→CANCELLED + записи order_cancelled);
(3) append служебной записи reset_cancelled (+ fill_voided для
филлов без применения из окон сбоев); (4) вызов СУЩЕСТВУЮЩЕГО
RESET-контракта VPM — `vpm.on_reset(notice)` (RESET_CLEARING по
PD-11 [ФАКТ]; семантика VPM НЕ меняется); (5) верификация
согласованности обеих сторон (публичные якоря); (6) блокировка
исполнения при любом рассогласовании. Филл старой эпохи не может
быть применён после RESET (эпохальные проверки + структурный бэкстоп
guard 4 EPOCH_MISMATCH VPM [ФАКТ]); журнальная история НИКОГДА не
удаляется и не сбрасывается (DC-2(б) [ФАКТ]).

## 11. Граница с H.7.4 Audit Ledger

**[ФАКТ]** (`DATA_CONTRACTS.md` §11; `AUDIT_LAYERS` [ФАКТ
audit_ledger/dictionaries.py:41-47]): слой EXECUTION зарезервирован
в DC-9, но в v1 НЕ активирован: `observe("EXECUTION", …)` →
AuditInputError (fail-closed; [ФАКТ] `DATA_CONTRACTS_H7_4.md` §7 —
enabled_layers v1 = {DECISION_STREAM, SIGNAL, RISK, POSITION, LEDGER}
РОВНО; [ФАКТ] `AUDIT_RECORD_MODEL.md` §5 — строка EXECUTION
«ЗАРЕЗЕРВИРОВАНО»).

**[ПРЕДЛОЖЕНИЕ ED-14]** — граница будущего расширения (БЕЗ изменения
H.7.4 в этой задаче):

1. H.7.5 владеет ТОЛЬКО собственным журналом; единственный писатель
   глобальной chain — Audit Ledger (N-10/PD-19 [ФАКТ]); H.7.5 не
   вызывает ни одного метода AuditLedger.
2. Активация слоя EXECUTION — ОТДЕЛЬНАЯ будущая фаза расширения
   H.7.4 ПОСЛЕ приёмки архитектуры и реализации H.7.5: владелец
   расширяет enabled_layers (ядро Ledger не меняется [ФАКТ
   `DOWNSTREAM_INTEGRATION.md` §4 п.5]); закрытая per-kind таблица
   извлечения якорей дополняется позициями EXECUTION с якорями
   order_sha256/fill_sha256 (расширение закрытой таблицы — решение
   владельца [ФАКТ] там же §4 п.3).
3. Публичный контракт источника, который H.7.4 потребует от журнала
   H.7.5 (JournalDigestSource [ФАКТ PUBLIC_API §4 H.7.4]):
   `all_records()`, `count()`, `count_for(rid)`, `digest()`,
   `digest_for(rid)` — покрыты §8.3; per-record `record_sha256` на
   каждой записи — покрыт §8.1. Условие приёмки источника
   сформулировано в H.7.4 заранее [ФАКТ DOWNSTREAM §4 п.2].
4. До активации слой H.7.5 остаётся вне Audit Ledger; наблюдаемость
   EXECUTION_NOT_PERMITTED и иных отказов — через собственный
   ExecutionJournal (§2 п.3) и будущий adapter-glue.
5. Запрет на «досрочную эмуляцию» слоя: никакой glue не подаёт
   записи H.7.5 в observe() до отдельной ратификации (fail-closed
   AuditInputError всё равно отклонит [ФАКТ]).

## 12. Матрица сценариев (§8 задания — 16 случаев)

Формат: ожидаемое состояние; ожидаемые журнальные записи
(ExecutionJournal = EJ; PositionJournal = PJ); меняется ли VPM;
продолжение/блокировка; recovery. Ссылки на документы: L =
`VIRTUAL_ORDER_LIFECYCLE.md`, P = `EXECUTION_PRICE_POLICY.md`,
E = `EVENT_ORDERING_AND_VPM_INTEGRATION.md`, R =
`RECOVERY_AND_RESET_PROTOCOL.md`.

| # | Сценарий | Ожидаемое состояние | Журнальные записи | VPM меняется? | Продолжение? | Recovery |
|---|---|---|---|---|---|---|
| 1 | Allowed ENTRY + валидная цена next-bar-open | ордер PENDING→FILLED→APPLIED; виртуальная позиция открыта (VPM OPENED) | EJ: order_created; fill_created; fill_applied. PJ: transition(OPENED); advance_confirmation | ДА (OPENED) | Продолжает | R/K0-K3 применимы |
| 2 | Allowed EXIT, всё remaining quantity | ордер FILLED→APPLIED; позиция закрыта (CLOSED); quantity = remaining_qty на момент создания | EJ: order_created; fill_created; fill_applied. PJ: transition(CLOSED) | ДА (CLOSED) | Продолжает | R/K0-K3 |
| 3 | Risk denied (allowed=False) | ордер НЕ создаётся; никакой объект H.7.5 не существует | EJ: НЕТ (доказательства — RiskJournal/аудит H.7.2.5) | НЕТ (в FILL-режиме apply не вызывается) | Продолжает | не применим |
| 4 | Исполнение запрещено (execution_enabled=False) | fail-closed результат; ордер/филл не создаются | EJ: order_not_created (reason=EXECUTION_NOT_PERMITTED; audit-only) | НЕТ | Продолжает (решения аудируются) | не применим |
| 5 | Нет допустимого следующего бара (конец потока) | ордер остаётся PENDING; сроков нет (нет wall-clock домена; OPEN-9) | EJ: order_created | НЕТ | Продолжает (ордер инертен); отчёт конца прогона фиксирует pending-счётчик | ордер восстанавливается replay'ем |
| 6 | Невалидная provenance цены допустимого бара | ордер CANCELLED (явная отмена; P-запрет fallback) | EJ: order_cancelled (reason=PRICE_EVIDENCE_INVALID) | НЕТ | Продолжает | терминально |
| 7 | Дубликат сигнала (повтор того же decision) | повтор РОВНО того же order_sha256 → идемпотентный no-op (существующий ордер возвращается); другой контент при том же ключе → конфликт | EJ: НЕТ новых записей (no-op) / execution_protocol_violation (конфликт) | НЕТ | Продолжает (no-op) / блокируется (конфликт — владелец) | L §3 |
| 8 | Конфликтующий дубликат ордера (тот же (rid, epoch, decision), другой контент) | ExecutionStateError (громко); второй ордер НЕ создаётся | EJ: execution_protocol_violation | НЕТ | Блокируется для этого решения; владелец | L §3 |
| 9 | RESET при outstanding-ордере | ордер PENDING→CANCELLED до vpm.on_reset; новая эпоха | EJ: order_cancelled (reason=RESET); reset_cancelled | ДА — только штатный RESET-контракт (RESET_CLEARING при открытой позиции) | Продолжает в новой эпохе | R §5 (точки RK1-RK3) |
| 10 | RESET при филле created-but-not-applied (только окно сбоя) | филл VOIDED (служебно); ордер остаётся FILLED (переходов из FILLED нет — автомат сохранён); применение НЕ выполняется | EJ: fill_voided; reset_cancelled | НЕТ этим филлом; штатный RESET-контракт | Продолжает | R §5 шаг 3 и §5.2 п.2 |
| 11 | Сбой после перехода VPM до fill_applied | recovery: is_applied==True + якоря совпали → append fill_applied | EJ: fill_created (был); fill_applied (recovery) | уже применён (переход существует) | Продолжает после завершения протокола | R §2 K2 |
| 12 | Расхождение EJ и PJ (fill_applied без перехода / якоря не совпали) | EXECUTION_BLOCKED (fail-closed); исполнения экземпляра остановлены | EJ: execution_blocked | НЕ «чинится» H.7.5 (инцидент — владельцу; N-10-зеркало) | БЛОКИРОВКА до вмешательства владельца | R §4 |
| 13 | Отказ доставки H.5 (не-accepted исход) | элемент потока не создаётся [ФАКТ DC-4]; fill-фаза для события не выполняется; событие не является допустимым баром (нет якоря) | EJ: НЕТ | НЕТ | Продолжает | не применим; доказательства в журнале H.6 (delivery_failure) |
| 14 | Несколько runtime_instance_id | полная изоляция по rid (реестры, ордера, journal_for; S-5 [ФАКТ]) | EJ: записи с runtime_instance_id записи | только целевой rid | Продолжает | per-rid |
| 15 | SAME_EVENT_LATER_POINT vs LATER_EVENT | филлы v1 используют ТОЛЬКО LATER_EVENT (цена события T, строго после S); SAME_EVENT-цена не проходит pre-flight | EJ: при попытке SAME_EVENT — order_cancelled (PRICE_EVIDENCE_INVALID) | НЕТ | Продолжает | P §3/§4 |
| 16 | Попытка advance(T) до обработки pending-филла | нарушение протокола glue: VPM guard PREFIX_NOT_CONFIRMED → PositionStateError + protocol_violation [ФАКТ manager.py guard 3] | PJ: protocol_violation (VPM [ФАКТ]); EJ: execution_blocked | переход НЕ применён | БЛОКИРОВКА исполнения экземпляра; владелец | E §8; R §4 |

## 13. Архитектурные инварианты (INV-1…INV-14)

1. **INV-1 (permission)**: ордер/филл создаётся ТОЛЬКО при
   (allowed verdict) И (execution_enabled=True); умолчание —
   запрещено (N-12 [ФАКТ]; ED-18).
2. **INV-2 (одиночный автор oрдеров)**: объекты ордероподобной формы
   создаёт ТОЛЬКО H.7.5 (N-12 [ФАКТ]).
3. **INV-3 (cardinality)**: один decision → не более одного ордера;
   один ордер → не более одного ПОЛНОГО филла; без частичных филлов,
   замен, пирамидинга, частичного закрытия (§6.3 задания; PD-2/PD-5
   [ФАКТ]; обоснование — L §5).
4. **INV-4 (fill-before-advance)**: применение филла S (по событию T)
   — до advance(T); confirmed на момент apply == (S.epoch,
   S.state_version_after) РОВНО [ФАКТ guard 3].
5. **INV-5 (exactly-once)**: филл применяется к VPM РОВНО ОДИН раз;
   повторный apply — громкая ошибка состояния, не идемпотентный
   replay (PD-17 state-registry [ФАКТ]; §6.8 задания).
6. **INV-6 (append-before-state)**: журнальная запись — до мутации
   реестров движка; отказ append → мутации нет (PD-13/PD-17-зеркало).
7. **INV-7 (identity)**: order_sha256 / fill_sha256 / record_sha256
   — раздельные детерминированные identity (§4.4); processing_timestamp
   вне identity (V-9=B).
8. **INV-8 (fail-closed цены)**: отсутствующая/невалидная цена
   допустимого бара → явная отмена; fallback-словари PD-6/PD-15
   наследуются полностью [ФАКТ].
9. **INV-9 (qty-authority)**: sizing-истина — VPM; записи H.7.5 —
   доказательства (§4.5; PD-3/PD-4).
10. **INV-10 (RESET-приоритет)**: RESET приоритетнее pending-филлов;
    старо-эпохальный филл неприменим после RESET (§10; PD-11/N-14).
11. **INV-11 (single-writer)**: H.7.5 — единственный писатель своего
    журнала; НЕ писатель глобальной chain (PD-19/N-10 [ФАКТ]).
12. **INV-12 (изоляция)**: ключи реестров начинаются с
    runtime_instance_id; кросс-экземплярных мутаций нет (S-5 [ФАКТ]).
13. **INV-13 (закрытые словари)**: все причины/статусы — из
    §8.2/N-20; расширение — только решение владельца.
14. **INV-14 (без I/O/времени/случайности в ядре)**: ядро движка —
    чистые вычисления над входами и журналами (N-20 [ФАКТ]).

## 14. Явные не-цели (исключения)

* Нет тикового исполнения, частичных филлов, стоп-ордеров,
  OCO/bracket-логики, замены ордеров, тайм-экспирации ордеров
  (нет wall-clock домена — PD-14-зеркало), очередей ордеров глубже
  одного outstanding на слот.
* Нет портфельного/кросс-инстансного агрегирования (V-10 отложено
  [ФАКТ]).
* Нет персистентности на диске, durable restart, snapshot restore
  (H.7.6 — §6.8 задания).
* Нет активации слоя EXECUTION Audit Ledger (отдельная будущая фаза —
  §11).
* Нет брокерской/сетевой/реально-денежной функциональности (N-9
  [ФАКТ]).
* Нет изменений принятых пакетов и контрактов (§4 задания); все
  потребности закрываются внешней композицией/glue.

## 15. Терминология (канонический глоссарий пакета)

| Термин | Значение | Первоисточник |
|---|---|---|
| Сигнальное событие S | событие, породившее DecisionEvent/SignalRecord, из которого создан ордер; якоря (stream_epoch, state_version_after, event_id, sequence_number) | DC-5 [ФАКТ] |
| Событие исполнения T | первый допустимый бар (BAR_CLOSED) строго после S той же эпохи с accepted-исходом; поставщик цены филла | ED-6; P §3 |
| fill-before-advance | инвариант INV-4 | E §1 |
| FILL-режим | режим glue: переходы VPM применяются только по филлам H.7.5 | [ФАКТ DOWNSTREAM_INTEGRATION §4 H.7.3.4] |
| DIRECT-режим | текущий принятый режим немедленного apply | [ФАКТ PD-6] |
| outstanding-ордер | ордер в состоянии PENDING | L §1 |
| Pre-flight | полная валидация до FILL_CREATED (структура, provenance, причинность, элигибильность, конфликты) | ED-20 |
| ExecutionJournal (EJ) | append-only журнал слоя исполнения (§8) | ED-13 |
| EXECUTION_BLOCKED | fail-closed блокировка исполнения экземпляра при непоказуемой согласованности | R §4 |
| fill_voided | служебная отмена филла без применения (окно сбоя/RESET) | ED-11/ED-12 |
| Допустимый бар (eligible bar) | BAR_CLOSED-событие с accepted-исходом, строго после S, той же эпохи | ED-6 |
| Доверенный provider | glue-контур владельца, поставляющий ExecutionPrice с source из policy.price_policy.provider_versions | PD-6 [ФАКТ] |
| execution_config_sha256 | identity конфигурации слоя (N-22-зеркало) | ED-18 |

Терминология унаследована без переименований из принятых стадий
(signal/verdict/transition/watermark/journal/recovery). Настоящий
глоссарий обязателен для всех документов пакета H.7.5.
