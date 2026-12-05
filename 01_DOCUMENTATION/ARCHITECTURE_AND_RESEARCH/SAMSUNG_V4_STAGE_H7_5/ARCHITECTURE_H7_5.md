# SAMSUNG V4 — STAGE H.7.5 (PHASE 1.1: TARGETED ARCHITECTURE CORRECTIONS)
# ARCHITECTURE_H7_5 — VIRTUAL EXECUTION ENGINE: НАЗНАЧЕНИЕ, ГРАНИЦЫ, ИНВАРИАНТЫ

**Дата:** 2026-12-05. ARCHITECTURE ONLY / DOCUMENTATION ONLY —
реализация кода на этой фазе ЗАПРЕЩЕНА (ноль Python, ноль тестов).
**База:** репозиторий `cristal-hub/Samsung-V4-CORE`, ветка `main`,
базлайн-коммит `904593999c6dc6e9f2df4c1a3b8e091d12ac6f72` (= коммит
интеграции владельцем PHASE 1 спецификации H.7.5; родительский коммит
`b111f384b1f95bef523d1d44a89f7aceb0d3b6fb` — базлайн PHASE 1).
Различие деревьев `b111f384…` → `9045939…` — ТОЛЬКО добавление 9 файлов
настоящего пакета; НИ ОДИН принятый файл кода/документов не изменён
(проверено diff-сверкой), поэтому ВСЕ ссылки [ФАКТ] базлайна PHASE 1
действительны на базлайне `9045939…` без переинспекции. Архитектурные
документы принятых стадий не изменяются.
**Статус (PHASE 1.1):** настоящий пакет — целевые архитектурные
корректировки PHASE 1 по четырём обязательным направлениям владельца:
(A) контракт handoff снимка позиции (§4.7; ED-21), (B) восстановление
исходных входных объектов apply() (RECOVERY §8; ED-22), (C) RESET и
кросс-журнальное окно сбоя K2 (RECOVERY §5-§6; ED-25), (D) handoff
bar-доказательств provider'у цены (PRICE §1.4; ED-23). Весь полезный
контент и все валидные выводы PHASE 1 сохранены; несвязанные разделы
стилистически не переписываются.
Контракты этой стадии — **[ПРЕДЛОЖЕНИЕ / PROPOSED]** (ED-1…ED-26;
`OWNER_DECISION_MATRIX.md`) и не считаются утверждёнными до
ратификации владельцем в ТЗ реализации H.7.5.
**Легенда меток (обязательна для всех документов пакета):**
[ФАКТ] ≡ [UPSTREAM FACT] — подтверждено кодом/документами принятых
стадий на базлайне `9045939…`; [ПРЕДЛОЖЕНИЕ] ≡ [PROPOSED] — предложение
H.7.5, не ратифицировано; [ВОПРОС ВЛАДЕЛЬЦУ] ≡ [OWNER DECISION
REQUIRED] — требуется явное решение владельца; [БЛОКИРОВАНО] ≡
[BLOCKED] — реализация невозможна до решения/изменения; [ОТЛОЖЕНО] ≡
[DEFERRED] — вне v1, отложено на будущую стадию. Никакое предложение
настоящего пакета не описывается как одобренное владельцем.
NEXT_BAR_OPEN и любая конвенция price_time НЕ ратифицируются молча:
ED-7/ED-24 остаются [ВОПРОС ВЛАДЕЛЬЦУ].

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
  остаток позиции (PD-5 [ФАКТ]; потребление — ТОЛЬКО через
  PositionStateSource/PositionSnapshot §4.7; ED-21). Позиция FLAT →
  ордер НЕ создаётся (зеркало PD-18).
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

### 4.7. Контракт снимка позиции — PositionStateSource / PositionSnapshot (CORRECTION A; ED-21)

**[ПРЕДЛОЖЕНИЕ / PROPOSED ED-21].** PHASE 1 потребляла
`position_view(rid)` (LIFECYCLE §6 п.5; §4.3/§4.5), но не определяла
МЕХАНИЗМ доставки позиционных данных в движок: класс
VirtualPositionManager НЕ импортируется (ED-19 [ФАКТ-запрет
`virtual_position.manager`]), публичных вызовов VPM из движка нет —
apply/advance/on_reset выполняет glue. Настоящая корректировка
определяет явный контракт handoff: доверенный read-only источник
(механизм) + иммутабельный снимок (артефакт-доказательство). Никаких
полей, не существующих в принятом API VPM, не вводится [§4 задания];
ничего из приватных реестров VPM не реконструируется.

#### 4.7.1. Механизм: доверенный PositionStateSource (composition/glue)

Инжектированная доверенная зависимость (тот же домен доверия, что
PriceEvidenceProvider — PRICE §1.1; ядро движка остаётся без I/O —
N-20 [ФАКТ]; синхронные ЧИСТЫЕ вызовы публичных API VPM, выполняемые
glue-объектом):

```
class PositionStateSource (протокол, реализуемый glue):
    def position_view(self, rid) -> PositionView | None
        # публичный VPM.position_view [ФАКТ manager.py:1729-1756]
    def portfolio_freshness(self, rid) -> Mapping
        # ПУБЛИЧНЫЙ PortfolioView.freshness [ФАКТ manager.py:1758-1809;
        # views.py:91-102 freshness_snapshot(): {stream_epoch,
        # confirmed_watermark ("OPEN"|[epoch,version]), applied_watermark,
        # reset_version_anchor, reset_seen}]
    def is_applied(self, rid, decision_sha256) -> bool
        # [ФАКТ manager.py:1675-1682]
    def transition_for(self, rid, decision_sha256) -> PositionTransition | None
        # [ФАКТ manager.py:1684-1695]
    def confirmed_watermark(self, rid) -> tuple | None      # [ФАКТ :1709-1713]
    def applied_watermark(self, rid) -> tuple | None        # [ФАКТ :1715-1719]
    def reset_version_anchor(self, rid) -> int | None       # [ФАКТ :1703-1707]
    def epoch_floor(self, rid) -> int | None                # [ФАКТ :1697-1701]
    def policy_config_sha256(self) -> str
        # ПУБЛИЧНЫЙ vpm.config_sha256 == policy.position_config_sha256
        # [ФАКТ manager.py:270-272] — проверка привязки политики
```

Правила вызова: (а) движок вызывает источник ТОЛЬКО внутри
последовательного однопоточного протокольного шага, для которого
нужны данные (шаг 1 — создание ордера; шаг 2b — pre-flight филла;
шаги recovery/RESET-верификации) — снимок свеж ПО КОНСТРУКЦИИ
(fresh-by-construction);
(б) КЭШИРОВАНИЕ/ПЕРЕНОС снимка между шагами ЗАПРЕЩЕНЫ: каждое
потребление — свежий вызов источника; (в) glue обязан реализовывать
источник поверх РОВНО публичных API VPM (AST-гейт реализации: источник
не содержит приватных имён); (г) НИКАКОГО другого канала позиционных
данных у движка нет — чтение приватных структур VPM запрещено
(S-12-зеркало; §7 задания).

#### 4.7.2. Артефакт: иммутабельный PositionSnapshot

На каждом потреблении движок фиксирует frozen-снимок (доказательство в
payload'ах order_created/fill_created):

```
PositionSnapshot (frozen; все поля JSON-безопасны):
  runtime_instance_id        str   — == rid ордера
  instrument_id              str   — из ИСХОДНОГО сигнала (S-4 [ФАКТ]);
                                     НЕ читается из view (PositionView
                                     поля instrument_id НЕ несёт
                                     [ФАКТ model.py:594-660])
  execution_run_id           str   — из сигнала
  stream_epoch               int   — из view/freshness; == order.stream_epoch
  state_version_binding      Mapping — freshness.confirmed_watermark на
                                     момент capture ("OPEN"|[epoch,version])
  applied_watermark_binding  tuple|None
  reset_version_anchor       int|None
  reset_seen                 bool
  position_view_payload      Mapping — РОВНО PositionView.as_dict()
                                     [ФАКТ model.py:643-658]
  policy_config_sha256       str   — привязка политики (4.7.6)
```

#### 4.7.3. Точные поля публичного position_view(rid), потребляемые H.7.5

[ФАКТ model.py:594-660 — полный набор полей PositionView]:
`position_id, direction, status, opened_qty, remaining_qty,
avg_entry_price, accrued_entry_fee, fees_paid_total, realized_pnl,
opened_event_anchor, stream_epoch, last_transition_anchor,
pnl_unresolved, closed_by`. Роли в H.7.5:

| Поле | Роль в H.7.5 |
|---|---|
| `status` (FLAT/OPEN — POSITION_STATUS_VALUES [ФАКТ]) | ENTRY@OPEN/EXIT@FLAT элигибильность (4.7.4) |
| `direction` (LONG/SHORT или None при FLAT [ФАКТ post_init]) | EXIT-side-маппинг (§4.3) |
| `remaining_qty` | EXIT-количество = ВЕСЬ остаток (PD-5 [ФАКТ]; §4.5) |
| `position_id` | привязка transition_binding (§4.6) |
| `stream_epoch` | привязка снимка к эпохе (4.7.5) |
| `opened_event_anchor`, `last_transition_anchor` | доказательства-якоря в payload'ах EJ |
| остальные (qty/fees/pnl/pnl_unresolved/closed_by) | переносятся в payload как evidence; решений движка на них НЕТ |

#### 4.7.4. Элигибильность ENTRY/EXIT по снимку

| Сигнал | Снимок | Вердикт движка |
|---|---|---|
| ENTRY | status == FLAT | валидно; quantity = policy.quantity_for() (§4.5) |
| ENTRY | status == OPEN | order_not_created(POSITION_OPEN_ENTRY_IGNORED) — PD-2-зеркало [ФАКТ] |
| EXIT | status == OPEN (direction/remaining_qty не-None [ФАКТ post_init FLAT-инвариант]) | валидно; side по §4.3; quantity = remaining_qty |
| EXIT | status == FLAT | order_not_created(NO_OPEN_POSITION_EXIT) — PD-18-зеркало |

Проверка количества с order.quantity-доказательством — LIFECYCLE §6
п.6 (расхождение = дефект сборки → отказ ДО fill_created).

#### 4.7.5. Связка и отказ устаревшего снимка (staleness)

Связь снимка с (rid, instrument, epoch, state_version):

1. `runtime_instance_id`/`instrument_id`/`execution_run_id` — из
   ИСХОДНОГО сигнала ордера; движок сверяет с реестрами ордера
   (S-4/S-5 [ФАКТ]). PositionView НЕ несёт rid/instrument [ФАКТ
   model.py:594-660] — привязка COMPOSITION-обязанность glue,
   верифицируемая сверками ниже.
2. `epoch`: snapshot.stream_epoch == view.stream_epoch ==
   source.epoch_floor(rid) == order.stream_epoch [ФАКТ
   manager.py:1729-1756 — view возвращает stream_epoch
   instance/occurrence].
3. `state_version`: freshness.confirmed_watermark (PortfolioView
   [ФАКТ views.py:91-102]) — авторитетная привязка к версии
   состояния; для fill-фазы дополнительно confirmed ==
   (S.stream_epoch, S.state_version_after) РОВНО — то же условие,
   что guard 3 apply() [ФАКТ manager.py:645-679], проверяемое ДО
   fill_created.
4. **Staleness-правило** (отказ устаревшего снимка): снимок валиден
   ТОЛЬКО в пределах захватившего его шага (4.7.1(б)); на каждом
   потреблении движок повторно запрашивает
   confirmed_watermark/epoch_floor/reset_version_anchor через
   источник и отказывает снимку при: (i) живой confirmed_watermark !=
   snapshot.state_version_binding; (ii) живой epoch_floor !=
   snapshot.stream_epoch; (iii) reset_version_anchor/reset_seen
   изменились с момента capture. Любое расхождение →
   POSITION_VIEW_STALE (fail-closed; НЕТ решения по устаревшим
   данным — S-3-зеркало [ФАКТ]).

#### 4.7.6. Разделяемая PositionOperationPolicy (без приватного доступа VPM)

[ФАКТ policy.py:628-711 build_policy; manager.py:217-218 — policy
фиксируется при конструировании; manager.py:1868-1875 — публичного
канала мутации политики НЕТ]. Glue создаёт РОВНО ОДИН frozen
`PositionOperationPolicy` и передаёт его (а) в конструктор VPM и (б)
в конструктор движка (§4.5). Верификация привязки БЕЗ приватного
доступа: движок на каждом протокольном шаге сверяет
`policy.position_config_sha256` (публичное поле объекта политики
[ФАКТ policy.py:525/485]) с `source.policy_config_sha256()`
(= публичный `vpm.config_sha256` [ФАКТ manager.py:270-272]).
Расхождение → EXECUTION_BLOCKED (дефект композиции; владелец).
position_config_sha256 постоянен для времени жизни manager'а [ФАКТ
manager.py:1872-1873] — сверка детерминирована.

#### 4.7.7. Отсутствующий/неоднозначный/устаревший/структурно-невалидный снимок

| Ситуация | Детекция | Исход |
|---|---|---|
| View отсутствует | position_view(rid) == None [ФАКТ manager.py:1731-1732 — unknown rid] | order_not_created(POSITION_VIEW_UNAVAILABLE); fail-closed |
| Неоднозначный слот | VPM.position_view РЕЖЕТ PositionInputError при >1 открытых слотах [ФАКТ manager.py:1749-1753] | glue фиксирует отказ источника → order_not_created(POSITION_VIEW_AMBIGUOUS); инцидент владельцу (v1: H5 dispatch гарантирует один активный слот на rid [ФАКТ]; нарушение = протокол-аномалия) |
| Устаревший | 4.7.5 staleness-правило | order_not_created(POSITION_VIEW_STALE) |
| Структурно невалидный (envelope) | конструктор PositionView fail-closed [ФАКТ model.py:605-641] + сверка binding-полей движком (rid/instrument/epoch/policy) | order_not_created(POSITION_VIEW_INVALID); EXECUTION_BLOCKED при расхождении policy (4.7.6) |
| Источник недоступен/исключение | glue-отказ вызова | order_not_created(POSITION_VIEW_UNAVAILABLE); систематический отказ → EXECUTION_BLOCKED |

Новые причины `POSITION_VIEW_UNAVAILABLE / POSITION_VIEW_STALE /
POSITION_VIEW_AMBIGUOUS / POSITION_VIEW_INVALID` — расширение
закрытого словаря EXECUTION_REASON_CODES (N-20 [ФАКТ]: расширение —
только решение владельца) — [ВОПРОС ВЛАДЕЛЬЦУ / OWNER DECISION
REQUIRED] в составе ED-21. До ратификации ТЗ реализации эти причины
не активируются.

#### 4.7.8. Полнота публичного API (оценка BLOCKED-риска)

Публичный API VPM ДОСТАТОЧЕН для v1 без изменения принятых
контрактов: position_view(rid) даёт статус/направление/остаток/якоря
[ФАКТ model.py:594-660], PortfolioView.freshness даёт
runtime_instance_id + confirmed/applied watermark + reset-якорь +
reset_seen [ФАКТ model.py:667-700; views.py:91-102], watermark-геттеры
и is_applied/transition_for публичны [ФАКТ manager.py:1675-1719].
**[ОТЛОЖЕНО / DEFERRED]** (наследованный U-9/OPEN-7 [ФАКТ]):
пер-инструментный селектор слотов (мульти-слотовый view) — v1 не
нужен (один активный слот на rid [ФАКТ manager.py:1745-1748]).
PositionView НЕ несёт runtime_instance_id/instrument_id/state_version
как поля — привязка поставляется композицией и верифицируется
4.7.5-сверками; это ОСОЗНАННОЕ свойство принятого API, не пробел,
требующий BLOCKED.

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
**[PHASE 1.1]** Восстановление ИСХОДНЫХ входных объектов apply()
(SignalRecord/RiskVerdict/ExecutionPrice) — отдельный контракт
(RECOVERY §8; ED-22): hash'и сами по себе объекты не
реконструируют [ФАКТ guard 1 apply — isinstance-проверки]; EJ
хранит минимальные канонические reconstruction-данные (Option A —
основной механизм), опциональный доверенный resolver — ТОЛЬКО
верификация (Option B).

## 10. RESET — сводка

RESET имеет приоритет над ожидающими филлами. Порядок (ED-12;
детально — `RECOVERY_AND_RESET_PROTOCOL.md` §5-§6): (1) обнаружение и
валидация ResetNotice (DC-2 [ФАКТ]); (2) отмена всех outstanding
ордеров старой эпохи (PENDING→CANCELLED + записи order_cancelled);
(3) append служебной записи reset_cancelled (+ fill_voided для
филлов без применения — НО решение о VOIDED принимается ТОЛЬКО после
VPM-инспекции по РОВНО трём исходам Outcome 1/2/3 (R §6; ED-25):
отсутствие fill_applied не доказывает неприменение); (4) вызов
СУЩЕСТВУЮЩЕГО RESET-контракта VPM — `vpm.on_reset(notice)`
(RESET_CLEARING по PD-11 [ФАКТ]; семантика VPM НЕ меняется); (5)
верификация согласованности обеих сторон (публичные якоря); (6)
блокировка исполнения при любом рассогласовании. Филл старой эпохи
не может быть применён после RESET (эпохальные проверки + структурный
бэкстоп guard 4 EPOCH_MISMATCH VPM [ФАКТ]); журнальная история
НИКОГДА не удаляется и не сбрасывается (DC-2(б) [ФАКТ]).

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

## 12. Матрица сценариев (PHASE 1.1 — 26 случаев; §11 задания)

Формат: вход/предусловия; ожидаемое состояние и переход; журнальные
записи (ExecutionJournal = EJ; PositionJournal = PJ); эффект VPM;
recovery/fail-closed; ссылка на решение/блокер. Ссылки на документы:
L = `VIRTUAL_ORDER_LIFECYCLE.md`, P = `EXECUTION_PRICE_POLICY.md`,
E = `EVENT_ORDERING_AND_VPM_INTEGRATION.md`, R =
`RECOVERY_AND_RESET_PROTOCOL.md`. Метки: [ПРЕДЛОЖЕНИЕ] —
поведение ратифицируется ED-x; [ФАКТ] — детекция/исход определены
принятым upstream-контрактом.

### 12.1. Создание ордера (pre-flight; позиционный handoff)

| # | Сценарий (вход/предусловия) | Состояние/переход | EJ-записи | VPM/PJ | Recovery / fail-closed | Ссылка |
|---|---|---|---|---|---|---|
| 1 | Allowed ENTRY, позиция FLAT (валидный снимок: status=FLAT [ФАКТ view]), execution_enabled=True | ордер создан PENDING; позже FILLED→APPLIED | order_created; fill_created; fill_applied | transition(OPENED) при apply | K0-K3 применимы | §4.7.4; ED-21 |
| 2 | Allowed ENTRY при уже открытой позиции (status=OPEN) | ордер НЕ создаётся | order_not_created(POSITION_OPEN_ENTRY_IGNORED; audit-only) | НЕТ (в FILL-режиме VPM-диагностика ENTRY@OPEN недостижима — честное различие журналов) | не применим; продолжение | PD-2-зеркало; L §5 п.4 |
| 3 | Allowed EXIT при открытой позиции (status=OPEN; remaining_qty>0) | ордер создан; quantity = весь remaining_qty; FILLED→APPLIED | order_created; fill_created; fill_applied | transition(CLOSED) | K0-K3 | PD-5; §4.5 |
| 4 | Allowed EXIT при FLAT | ордер НЕ создаётся | order_not_created(NO_OPEN_POSITION_EXIT) | НЕТ | продолжение | PD-18-зеркало; §4.7.4 |
| 5 | PositionView отсутствует (rid неизвестен VPM; позиция view == None [ФАКТ manager.py:1731]) | ордер НЕ создаётся | order_not_created(POSITION_VIEW_UNAVAILABLE) | НЕТ | fail-closed диагностика; продолжение | ED-21 §4.7.7 [ПРЕДЛОЖЕНИЕ] |
| 6 | Устаревший PositionView (snapshot binding != живым watermark'ам; §4.7.5) | ордер НЕ создаётся | order_not_created(POSITION_VIEW_STALE) | НЕТ | fail-closed; повторный шаг обязан взять свежий снимок | ED-21 §4.7.5 [ПРЕДЛОЖЕНИЕ] |
| 7 | PositionView с неоднозначным слотом (>1 открытых слот) | ордер НЕ создаётся; инцидент | order_not_created(POSITION_VIEW_AMBIGUOUS) | НЕТ (view режет PositionInputError [ФАКТ manager.py:1749]) | инцидент владельцу | §4.7.7; U-9 [ОТЛОЖЕНО] |
| 8 | ENTRY: quantity order-доказательства != policy.quantity_for() (дефект сборки) | ордер НЕ создаётся (или отказ ДО fill_created при расхождении на pre-flight) | order_not_created(QUANTITY_UNAVAILABLE) либо отказ pre-flight | НЕТ | fail-closed; владелец (дефект glue) | INV-9; L §6 п.6 |
| 9 | EXIT: quantity != текущий remaining_qty на pre-flight | филл НЕ создаётся; ордер остаётся PENDING | отказ pre-flight (диагностика) —[state ордера не меняется] | НЕТ | повторная попытка на следующем допустимом баре | INV-9; ED-20 |

### 12.2. Recovery и реконструкция входных объектов (ED-22/ED-25)

| # | Сценарий | Состояние/переход | EJ-записи | VPM/PJ | Recovery / fail-closed | Ссылка |
|---|---|---|---|---|---|---|
| 10 | Missing SignalRecord при recovery (payload не реконструируется / нет в EJ) | K1-завершение невозможно | — | apply НЕ вызывается | fail-closed: EXECUTION_BLOCKED (K1-ордер заморожен FILLED; применение не выполняется; владелец; RESET-путь может VOIDED по §6.5 R-документа) | ED-22; R §8 |
| 11 | Missing RiskVerdict при recovery | аналогично 10 | — | apply НЕ вызывается | fail-closed: EXECUTION_BLOCKED | ED-22; R §8 |
| 12 | Missing ExecutionPrice при recovery (fill_created без price-payload — дефект сборки) | K1-завершение невозможно | — | apply НЕ вызывается | fail-closed: EXECUTION_BLOCKED (реконструкция цены из другого источника ЗАПРЕЩЕНА — fallback-запрет) | ED-22; P §5 |
| 13 | Реконструированный объект с НЕСОВПАДАЮЩИМ хешем (lineage-сверка провалилась: signal_sha256/verdict_sha256/execution_price_sha256 != order-lineage) | реконструированный объект ОТВЕРГНУТ ДО apply | execution_blocked | apply НЕ вызывается | fail-closed: EXECUTION_BLOCKED; НИКАКОЙ тихой подмены; владелец | ED-22; конструкторы fail-closed [ФАКТ model.py:169-172; pricing.py §2.2 п.9] |
| 14 | fill_created существует; VPM-переход ОТСУТСТВУЕТ (is_applied==False; transition_for==None; RESET не наступал) | K1: ордер FILLED; обязательство живо | fill_created (был) | перехода нет | завершение шагов 2-3 протокола на следующем доставленном событии; пропущенный бар без RESET → fail-closed по умолчанию | R §3.2; K1 |
| 15 | fill_created существует; VPM-переход ЕСТЬ; fill_applied ОТСУТСТВУЕТ (окно K2) | K2: ордер FILLED; переход в PJ/реестрах | fill_created (был); fill_applied (recovery) | переход ЕСТЬ [ФАКТ is_applied/transition_for] | верификация ВСЕХ якорей → append fill_applied (recovery; FILLED→APPLIED); расхождение якорей → Outcome 3 | R §6 Outcome 1; ED-25 |
| 16 | Окно K2, ЗА которым следует RESET (§6 задания) | до RESET: Outcome 1/2/3 решается по §6 R-документа; fill не может быть помечен VOIDED из-за отсутствия ack | fill_applied (Outcome 1) или fill_voided+reset_cancelled (Outcome 2) или execution_blocked (Outcome 3) | Outcome 1: переход уже есть; Outcome 2: сброс штатный | точно три исхода (R §6): 1 — verify+append fill_applied, затем RESET; 2 — verify-не-применён+VOIDED+RESET; 3 — EXECUTION_BLOCKED, владелец | ED-25; R §6 |
| 17 | VPM reset СУЩЕСТВУЕТ; EJ reset-ack ОТСУТСТВУЕТ (сбой RK1-обратный: vpm.on_reset выполнен, EJ-шаги 2-3 не записаны — api-reset или дефект порядка) | ордера old-epoch всё ещё PENDING/FILLED в EJ; VPM уже в новой эпохе | order_cancelled(RESET; late-ack); fill_voided (Outcome 2) или fill_applied (Outcome 1 для K2); reset_cancelled(late) | reset уже применён (repeat notice → no-op+observation [ФАКТ manager.py:1129-1148]) | поздняя ретро-фиксация шагов 2-3 + верификация; расхождение → blocked | ED-25; R §6.4-§6.5 |
| 18 | EJ reset-записи СУЩЕСТВУЮТ; VPM reset ОТСУТСТВУЕТ (сбой RK1: EJ-отмены записаны, vpm.on_reset не выполнен) | EJ: отмены; VPM: старая эпоха жива | reset_cancelled (был) | сброс НЕ применён | повторная доставка ResetNotice → vpm.on_reset (первый полный сброс); verify | R §5.4 RK1 |
| 19 | ВАЖНО: is_applied==False ПОСЛЕ VPM-reset — НЕ доказательство неприменения (reset_ephemeral чистит state_registry/transition_map [ФАКТ manager.py:166-176]; журнал сохранён DC-2(б)) | old-epoch fill: применение уже могло быть | — | реестры пусты; ПЕРЕХОД жив в PJ [ФАКТ] | Outcome-решение ТОЛЬКО через PJ-инспекцию glue (публичный vpm.journal) — R §6.2 п.3; иначе Outcome 3 | ED-25; R §6.2 |

### 12.3. Цена, события, интеграция

| # | Сценарий | Состояние/переход | EJ-записи | VPM/PJ | Recovery / fail-closed | Ссылка |
|---|---|---|---|---|---|---|
| 20 | Risk denied (allowed=False) | ордер НЕ создаётся | НЕТ (доказательства — RiskJournal) | НЕТ (apply не вызывается) | не применим | DC-6 [ФАКТ]; PERMITTED ≠ приказ |
| 21 | Исполнение запрещено (execution_enabled=False) | fail-closed результат | order_not_created(EXECUTION_NOT_PERMITTED) | НЕТ | продолжение; отказ наблюдаем | ED-18; N-12 |
| 22 | Price provider получает ЯКОРЬ БЕЗ bar-payload (с evidence без OHLC) | цена НЕ собирается; провайдер отказ | отказ → order_cancelled(PRICE_EVIDENCE_UNAVAILABLE/INVALID) | НЕТ | никакой выдумки OHLC [ФАКТ-запрет]; ордер отменён явно | ED-23; P §1.4 |
| 23 | Bar-payload и event-якорь НЕ совпадают (payload чужого события/эпохи; seq ≤ after_seq; state_version_after None) | evidence отвергнут | order_cancelled(PRICE_EVIDENCE_INVALID) | НЕТ | pre-flight п.5 (якоря) + causality [ФАКТ pricing.py:360] | ED-23; P §3 |
| 24 | Пропущенный bar OPEN (ключ open отсутствует/невалиден) | evidence отвергнут provider'ом | order_cancelled(PRICE_EVIDENCE_INVALID/UNAVAILABLE) | НЕТ | H3 сам режет невалидные payload'ы [ФАКТ events.py:102-131]; defensive-проверка provider'а | ED-23; P §1.4 |
| 25 | Неверная интерпретация price_time (bar-open метка приписана event_time / EVENT_TIME_PROVIDED без owner-семантики) | НЕ возникает в корректной реализации: оба варианта price_time остаются [ВОПРОС ВЛАДЕЛЬЦУ]; identity цены детерминирована в обоих | — | — | ратификация ED-7/ED-24 владельцем ДО ТЗ; до ратификации ни один вариант не активируется | ED-7/ED-24 [ВОПРОС ВЛАДЕЛЬЦУ] |
| 26 | Дубликат сигнала / конфликтующий ордер (тот же ключ (rid, epoch, decision), другой контент) | no-op (идентичный) / ExecutionStateError (конфликт) | НЕТ / execution_protocol_violation | НЕТ | L §3 | ED-4 |

Дополнительные интеграционные сценарии (перенесены без изменений из
PHASE 1, сохраняют статус): H5 singleton-run изменение поведения
(E §5.7; TOBL-H5-1…8; E-T11 — при провале любого обязательства
**[БЛОКИРОВАНО]**); несколько runtime_instance_id с интерливингом
(E §6; E-T8); VPM watermark продвинулся до отложенного филла (E §8:
guard 3 PREFIX_NOT_CONFIRMED [ФАКТ] → execution_blocked);
старо-эпохальный филл после RESET (R §5.2: неприменим — эпохальные
проверки + guard 4 EPOCH_MISMATCH [ФАКТ]); RESET при outstanding-
ордере (R §5); не-accepted допустимый бар (P §4: skip-политика ED-6);
тиковое исполнение (P §2.4 — вне v1); приостановка H.6 (E §7; ED-17).

Полная сквозная детализация каждого случая — профильные разделы:
позиционный handoff — ARCH §4.7; реконструкция — R §8; K2/RESET-исходы
— R §6; bar-evidence — P §1.4; singleton-run — E §5.

## 13. Архитектурные инварианты (INV-1…INV-16)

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
15. **INV-15 (ack-отсутствие ≠ неприменение; PHASE 1.1)**: отсутствие
    fill_applied в ExecutionJournal НИКОГДА не трактуется как
    доказательство того, что VPM не применил филл; единственное
    доказательство применения/неприменения — VPM через публичные
    is_applied()/transition_for(), а при очищенных RESET'ом реестрах —
    PositionJournal (публичное чтение glue) (R §6; ED-25).
16. **INV-16 (позиционный handoff; PHASE 1.1)**: позиционные данные
    поступают в движок ТОЛЬКО через доверенный glue-источник
    PositionStateSource (публичные API VPM) и фиксируются
    иммутабельным PositionSnapshot; приватные структуры VPM не
    читаются; снимок валиден только в пределах своего шага (§4.7;
    ED-21).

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
| PositionStateSource | доверенный read-only glue-источник позиционных данных поверх публичных API VPM; единственный канал позиционных данных движка | ED-21; §4.7.1 [ПРЕДЛОЖЕНИЕ] |
| PositionSnapshot | иммутабельный снимок позиции (PositionView.as_dict() + freshness-привязка + composition-binding), фиксируемый движком как доказательство | ED-21; §4.7.2 [ПРЕДЛОЖЕНИЕ] |
| BarEvidence | иммутабельный handoff bar-доказательств glue→provider (identity-якоря события + payload {bar: OHLCV}); замена «голого» bar_anchor | ED-23; P §1.4 [ПРЕДЛОЖЕНИЕ] |
| Outcome 1/2/3 | ровно три исхода RESET-решения о филле CREATED-без-ack: (1) переход существует → recovery fill_applied; (2) переход отсутствует (верифицировано) → VOIDED; (3) непоказуемо → EXECUTION_BLOCKED | ED-25; R §6 [ПРЕДЛОЖЕНИЕ] |
| Reconstruction-данные | минимальные канонические payload'ы (SignalRecord/RiskVerdict/ExecutionPrice as_dict), хранимые EJ для восстановления входов apply() | ED-22; R §8 [ПРЕДЛОЖЕНИЕ] |
| execution_config_sha256 | identity конфигурации слоя (N-22-зеркало) | ED-18 |

Терминология унаследована без переименований из принятых стадий
(signal/verdict/transition/watermark/journal/recovery). Настоящий
глоссарий обязателен для всех документов пакета H.7.5.
