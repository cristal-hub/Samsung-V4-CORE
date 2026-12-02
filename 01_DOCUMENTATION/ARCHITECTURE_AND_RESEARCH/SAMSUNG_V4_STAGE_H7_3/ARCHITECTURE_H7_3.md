# SAMSUNG V4 — STAGE H.7.3.0
# ARCHITECTURE — VIRTUAL POSITION MANAGER (RESEARCH ONLY / ARCHITECTURE ONLY)

**Дата:** 2026-12-02 (стадия H.7.3.0 — Architecture Discovery & Design;
документация, ноль кода, ноль тестов).
**База:** текущий `main` на коммите
`b5463a92d3b50c8c38d1e6d19ecf79c6c3864d5e` (H.7.2.3 — Canonical Risk
Gate Evaluation Precedence & Full Documentation Synchronization;
обязательная архитектурная ссылка задачи). Разница с коммитом
H.7.2.3 проверена: `b5463a92` содержит полный каталог H.7.2 (20
файлов) и НЕ отличается от состояния H.7.2.2 по файлам H.7.2.2
(только добавлены документы H.7.2.3).
**Стадия:** H.7.3 — Virtual Position Manager (VPM) — Architecture
Discovery & Design, DOCUMENTATION ONLY / RESEARCH ONLY.
**Тип стадии:** RESEARCH ONLY / ARCHITECTURE ONLY. Реализация кода
запрещена. В поставке — ТОЛЬКО документы (ноль файлов кода, ноль
тестов).
**Архитектурная основа (проверена по фактическому коду, [ФАКТ]):**
принятые H.6.2 + H.6.2.1 (`DATA_CONTRACTS.md` §7–§12 — контракты
DC-5/DC-6/DC-7/DC-8/DC-9; `DOWNSTREAM_ARCHITECTURE.md` §4.4 [N-8],
§4.5 [N-9/N-12], §4.6 [N-10], §5.2 [N-12]; `SAFETY_AND_STATE_MODEL.md`
S-1…S-12; `OWNER_DECISIONS_H6_2_1.md` — V-8/V-9/V-11/V-12 УТВЕРЖДЕНЫ,
V-1…V-7/V-10 ОТКРЫТЫ), принятая стадия H.5 Runtime Assembly & Event
Orchestration (пакет `runtime_orchestration/`; T-1, P-7/P-8, R-1,
DispatchOutcome), H.6 Decision Engine (`decision_engine/`, 180
passed; Q-6, P-19/P-23/P-24), H.7.0 Decision Stream Reader (пакет
`decision_stream/`, DC-1…DC-4, включая коррекции H.7.0.1),
H.7.1 Signal Interpreter (пакет `signal_interpretation/`, DC-5,
инвариант Q-7 H.7.1.1), H.7.2 Risk Gate (пакет архитектуры
`SAMSUNG_V4_STAGE_H7_2/`, редакция H.7.2.3: DC-6 RiskVerdict,
RiskProfile, RiskContext, F-1, канонический порядок оценки).
**Статус предложений:** вся архитектура этого документа —
**[ПРЕДЛОЖЕНИЕ]** до утверждения владельцем; решения, которые нельзя
вывести из принятых контрактов, собраны в `OWNER_DECISION_MATRIX.md`
(PD-1…PD-20) со статусом PENDING_OWNER_DECISION; открытые решения
верхнего потока V-1…V-7/V-10 (H.6.2) НЕ переоткрываются — настоящая
стадия готовит для них детализацию, а не выбор.

---

## 1. Место VPM в конвейере

Virtual Position Manager — ПЯТЫЙ функциональный слой downstream-конвейера,
определённого в `DOWNSTREAM_ARCHITECTURE.md` H.6.2 (§2, §3) [ФАКТ
документа; канонический поток §3 — предложение N-3]:

```
Decision Engine (H.6)                       [ПРИНЯТО, 180 passed]
   │  DecisionJournal
   ▼
Decision Stream Reader (H.7.0, decision_stream/)   [ПРИНЯТО]
   │  DC-1 DecisionEvent │ DC-2 ResetNotice
   │  DC-3 SuspensionNotice │ DC-4 DeliveryFailureNotice
   ▼
Signal Interpreter (H.7.1, signal_interpretation/) [ПРИНЯТО]
   │  DC-5 SignalRecord (signal_sha256)
   ▼
Risk Gate (H.7.2, risk_gate/ — архитектура принята, редакция H.7.2.3)
   │  DC-6 RiskVerdict (verdict_sha256, allowed, signal_kind)
   ▼
**Virtual Position Manager (H.7.3, virtual_position/)**  ← ЭТА СТАДИЯ
   │  DC-7 PositionTransition / VirtualPosition
   ▼
Audit & Accounting Ledger (H.7.4, audit_ledger/ — будущая стадия)
   │  DC-9 AuditRecord
   ▼
Virtual Execution Engine (H.7.5, virtual_execution/ — ОПЦИОНАЛЬНАЯ
   стадия за Execution Permission Boundary N-12; DC-8)
```

* VPM потребляет ПАРУ (DC-5 SignalRecord, DC-6 RiskVerdict),
  связанную по `signal_sha256`, и DC-2 ResetNotice — через
  glue-оркестрацию владельца (прецедент потока §3
  `DOWNSTREAM_ARCHITECTURE.md`: `if verdict.allowed:
  transition = position_manager.apply(signal, verdict)`) [ФАКТ
  документа H.6.2].
* VPM НИКОГДА не переоценивает риск и не меняет вердикт: он
  применяет сигнал только при `verdict.allowed=True`; попытка
  применить вердикт с `allowed=False` — ошибка СОСТОЯНИЯ слоя
  позиции (протокол), не транзишн [ФАКТ DC-7 H.6.2 §9;
  `DOWNSTREAM_INTEGRATION_H7_3.md` §2 H.7.2].
* `allowed=True` (PERMITTED) — ТОЛЬКО «кандидат прошёл применимые
  проверки Risk Gate и может быть передан следующему
  инфраструктурному слою»; это НЕ команда открыть/закрыть позицию и
  НЕ ордер (§2 ТЗ H.7.2.1; инвариант обязателен для обоих слоёв
  [ФАКТ `DOWNSTREAM_INTEGRATION_H7_3.md` §1 H.7.2]). Решение
  «что делать с кандидатом» (открыть/увеличить/уменьшить/закрыть/
  зафиксировать отказ) — исключительный домен H.7.3 (V-6).
* EXIT-вердикт — integrity-only pass-through (RQ-1 A H.7.2,
  PROPOSED): `allowed=True` для EXIT означает ТОЛЬКО «EXIT-кандидат
  целостен и передан дальше», НЕ команду закрытия позиции; решение о
  закрытии/уменьшении — домен H.7.3 [ФАКТ
  `DOWNSTREAM_INTEGRATION_H7_3.md` §1, строка EXIT, H.7.2].
* VPM не знает о брокере, реальных деньгах, сети и
  песочнице-исполнении. Виртуальное исполнение (ордера/филлы) —
  ОТДЕЛЬНЫЙ опциональный слой H.7.5 (`virtual_execution/`, DC-8) за
  Execution Permission Boundary N-12 [ФАКТ документа H.6.2 §4.5/§5.2];
  ни один другой слой, включая VPM, не создаёт ордероподобные
  объекты (N-12).

## 2. Компоненты пакета `virtual_position/` [ПРЕДЛОЖЕНИЕ]

Имя пакета `virtual_position/` УТВЕРЖДЕНО владельцем (V-11=ACCEPT,
H.6.2.1) [ФАКТ]. Задача §3 требует предложить чистую архитектуру
компонентов, а не один монолитный класс. Декомпозиция внутри пакета
(прецедент внутреннего устройства принятых пакетов: `decision_stream/`
— reader/events/notices/journal/errors; `risk_gate/` — gate/model/
journal/errors по архитектуре H.7.2 §2):

| Компонент | Суть | Что НЕ делает |
|---|---|---|
| **VirtualPositionManager** (фасад, `manager.py`) | публичный API слоя: `apply()`, `on_reset()`, представления состояния, конфигурация; владелец реестров идемпотентности и epoch-floor экземпляра | не вычисляет сигналы; не читает H.3/H.5 напрямую |
| **PositionStateMachine** (`state_machine.py`) | конечный автомат позиции экземпляра (FLAT → OPEN → CLOSED; транзишны §5), применение политики операции к паре (signal, verdict, view) | не хранит историю (журнал — отдельно); не решает политику (данные владельца) |
| **PositionOperationPolicy** (`policy.py`) | frozen-объект ДАННЫХ ВЛАДЕЛЬЦА: направление/сторона, база количества, база цены, комиссия/проскальзывание, политика частичного закрытия, политика RESET_CLEARING, правила оценки; `position_policy_version` + `position_config_sha256` (N-22) | не содержит эвристик; все значения — явные данные владельца (V-2/V-3/V-4) |
| **PositionJournal** (`journal.py`) | append-only журнал жизненного цикла позиций; digest()/digest_for(rid) — зеркало ReaderJournal/DecisionJournal [ФАКТ] | никогда не изменяет и не удаляет записи; RESET журнал НЕ очищает |
| **PositionView / PortfolioView builder** (`views.py`) | детерминированные read-only снимки состояния позиций экземпляра для будущего поставщика RiskContext (§8); марк-зависимые агрегаты считаются ТОЛЬКО от явно переданной оценки | не строит RiskContext (домен адаптера/glue — RQ-4 A H.7.2); не обращается к H.3 |
| **errors** (`errors.py`) | иерархия ошибок — зеркало P-23 (§9) | — |

Обоснование границ: машина состояний отделена от журнала (не смешивать
мутабельные снимки с иммутабельной историей — задача §5/§11), политика
выделена в самостоятельный frozen-объект данных (N-20: отсутствие
данных/политики — отказ, не подмена; V-2/V-3/V-4 — данные владельца),
view-строитель отделён от машины состояний (только чтение; RiskContext
строит адаптер владельца, не VPM — §8).

## 3. Входы и выходы

### 3.1. Входы [ПРЕДЛОЖЕНИЕ]

| Вход | Контракт | От кого | Примечание |
|---|---|---|---|
| `SignalRecord` | DC-5 [ФАКТ H.7.1] | glue (из потока Reader → Interpreter) | frozen; `signal_sha256`, `signal_kind ∈ {ENTRY_SIGNAL, EXIT_SIGNAL}` |
| `RiskVerdict` | DC-6 [ФАКТ H.7.2 §2.1] | glue (из `risk_gate.check()`) | frozen; `allowed=True` — обязательное условие вызова; `signal_kind` совпадает с DC-5 (инвариант §2.3.13 H.7.2) |
| `ResetNotice` | DC-2 [ФАКТ H.7.0 notices.py:108-115] | glue (из потока Reader) | `stream_epoch_after` — НОВАЯ эпоха; `state_version_after` nullable (trigger="api") |
| `MarketDataView` | ПРЕДЛОЖЕНИЕ H.7.3 (§6.3) | glue (из публичного `RuntimeInstance.state_payload()` H.3 [ФАКТ, instance.py:790-794]) | `last_price`, `last_bar`, якоря `stream_epoch`/`state_version`; единственный канал рыночных данных в VPM |
| `PositionOperationPolicy` | ПРЕДЛОЖЕНИЕ H.7.3 (§4) | владелец (конфигурация слоя) | frozen; все количественные правила — данные владельца |
| `processing_timestamp` | не-identity метка (V-9=B) [ПРИНЯТО ВЛАДЕЛЬЦЕМ] | glue | в identity-хеши не входит |

Чего VPM НЕ получает и не запрашивает: `DecisionResult` напрямую
(родословная — только хеши decision_sha256 [N-15]); события H.3/H.5
(нет тиков/баров кроме view от glue); SuspensionNotice/DeliveryFailureNotice
(DC-3/DC-4 — только Audit Ledger [ФАКТ документа H.6.2 §4.1/DC-4]);
доступ к приватным полям любых пакетов (запрет §13/§16 ТЗ; S-12).

### 3.2. Выходы [ПРЕДЛОЖЕНИЕ]

| Выход | Контракт | Кому | Примечание |
|---|---|---|---|
| `PositionTransition` | DC-7 (детализация — `DATA_CONTRACTS_H7_3.md` §4) | glue; Audit Ledger (H.7.4) | frozen; `transition_sha256`; полная родословная decision→signal→verdict |
| `VirtualPosition` (снимок вхождения) | DC-7 (§3 `DATA_CONTRACTS_H7_3.md`) | glue; Audit Ledger; будущий RiskContext-адаптер | frozen read-only |
| `PositionView` / `PortfolioView` | ПРЕДЛОЖЕНИЕ H.7.3 (§8) | glue/будущий адаптер RiskContext | только чтение; «отсутствие данных ≠ ноль» |
| записи `PositionJournal` | ПРЕДЛОЖЕНИЕ H.7.3 (`AUDIT_AND_EVENT_MODEL.md`) | Audit Ledger (сверка digest) | append-only; RESET не очищает |
| `PositionJournal.digest()/digest_for()` | прецедент digest'ов [ФАКТ DecisionJournal] | Audit Ledger | сверка целостности (DC-9) |
| `position_state_snapshot()` | прецедент `state_snapshot` H.7.0/H.7.1 | диагностика/тесты | детерминированный JSON |

Ошибки — иерархия §9; исключения возвращаются вызывающему (glue),
верdict-подобного объекта VPM не создаёт (у слоя позиции нет словаря
вердиктов — есть закрытый словарь `transition_kind`).

## 4. Политика операции позиции (PositionOperationPolicy)

Все количественные и ценовые решения DC-7 — «ЗАПОЛНЯЮТСЯ ТОЛЬКО из
данных владельца (параметры профиля/политика [V-2/V-3/V-4]); базовый
контракт оставляет их nullable с явным требованием политики до
активации слоя» [ФАКТ DC-7 H.6.2 §9]. Архитектурная форма этих
данных — frozen-объект `PositionOperationPolicy` [ПРЕДЛОЖЕНИЕ]:

| Блок политики | Содержание | Открытое решение |
|---|---|---|
| направление/сторона | источник направления позиции: LONG-ONLY (явная конфигурация) / явная политика владельца per-instance; в DC-5/DC-6 поля стороны НЕТ [ФАКТ — DecisionResult не содержит side; SignalDirection Stage A не потребляется H.2+] | PD-3 (новое; V-2 частично) |
| база количества | источник quantity для OPENED/INCREASED/DECREASED: явное значение владельца / параметр профиля / будущий sizing-слой; константы в проде запрещены (только fixture) | V-2, PD-4 |
| база цены исполнения | выбор цены из `MarketDataView`: close текущего бара / `last_price` / явно переданная цена; policy версии | V-3, PD-6 |
| комиссия/проскальзывание | явная модель: ноль как ЯВНОЕ значение разрешён; ставка/сумма; `fee_policy_version` | V-4, PD-8 |
| частичное закрытие | разрешено ли; источник доли закрытия (данные владельца; `partial_close.close_fraction` каталога блоков H.2 в downstream-контракты НЕ доставляется [ФАКТ — DecisionResult не содержит block-выходов]) | PD-5 |
| политика при открытой позиции | ENTRY при OPEN: diagnostic-ignore (рекомендация v1) / pyramid (INCREASED) / reject-диагностика | V-6, PD-2 |
| политика RESET_CLEARING | оценка закрываемой позиции при RESET: без реализации PnL (рекомендация v1) / по явно переданной оценке | PD-11 |
| правила оценки (valuation) | экспозиция: mark-notional (рекомендация) / entry-notional; источник mark — переданная оценка из state_payload | PD-9/PD-10 |
| точность/округление | без молчаливого округления (v1); правила квантования — опция владельца | PD-7 |

Инварианты политики:
1. Отсутствие политики или её неполнота → слой НЕ активируется:
   `PositionConfigError` при конфигурации (fail-closed; прецедент Q-1
   [ФАКТ H.6: порог не задан → DecisionConfigError]; зеркало
   `RiskGateConfigError` H.7.2 и EXECUTION_NOT_PERMITTED N-12).
2. Политика frozen; `position_config_sha256` входит в identity каждой
   транзишн-записи → смена политики невозможна без смены identity
   записей (N-22; прецедент decision_config_sha256 [ФАКТ]; R-22 H.6).
3. Смена политики при непустом реестре применённых транзишнов эпохи —
   `PositionConfigError`/`PositionStateError` по правилу владельца
   (зеркало RQ-9 H.7.2; правило — PD-17).
4. Единицы измерения — метка владельца (прецедент RISK_POLICY_MODEL
   §1.5 H.7.2); VPM сравнивает и складывает числа, не интерпретируя
   физический смысл; конвертация валют в H.7.3 отсутствует (в
   принятых контрактах поля валюты нет — [ФАКТ]; PD-12).

## 5. Канонический сценарий обработки

```
glue-оркестрация владельца (прецедент §3 DOWNSTREAM_ARCHITECTURE.md):
  for item in reader_stream:                       # H.7.0 поток
      if item is DecisionEvent:
          signal  = interpreter.interpret(item.decision)         # H.7.1
          view    = build_market_data_view(instance, item)       # из state_payload [ФАКТ]
          context = adapter.build_context(view, pm.portfolio_view(...))  # RiskContext, RQ-4 A
          verdict = risk_gate.check(signal, context)             # H.7.2 (канонический порядок H.7.2.3)
          if verdict.allowed:                                    # fail-closed [ФАКТ документа H.6.2]
              transition = position_manager.apply(signal, verdict, view)   # H.7.3
          ledger.record_all(...)                                 # H.7.4
      elif item is ResetNotice:
          interpreter.on_reset(item); risk_gate.on_reset(item)
          position_manager.on_reset(item)                        # RESET_CLEARING → FLAT [ФАКТ DC-7]
          ledger.record_reset(item)
      elif item is SuspensionNotice:                             # DC-3: без действий по состоянию
          ledger.record_suspension(item)                         # glue ОБЯЗАН прекратить apply() экземпляра
      elif item is DeliveryFailureNotice:                        # DC-4: только Ledger
          ledger.record_delivery_failure(item)
```

Инварианты сценария (наследуются и уточняются):
1. VPM вызывается ТОЛЬКО для элементов потока Reader'а; порядок
   обработки = порядок потока = порядок доставки H.5 (T-1) [ФАКТ];
   на каждое решение — ровно один элемент потока (зеркало
   exactly-one-outcome-per-event H.5 P-7) [ФАКТ].
2. `apply()` вызывается только при `verdict.allowed=True` (fail-closed
   glue); VPM перепроверяет и при `allowed=False` поднимает
   `PositionStateError` (протокол) [ФАКТ DC-7].
3. SuspensionNotice → glue прекращает `apply()` для экземпляра до
   ResetNotice (DC-3 [ФАКТ]); VPM не получает и не снимает
   приостановку сам (запрет снятия — P-24 [ПРИНЯТО]).
4. Нет буферизации между батчами (R-1 H.5 [ПРИНЯТО]): VPM не
   ретранслирует и не откладывает события; «отложенное закрытие по
   следующему бару» в v1 НЕ поддерживается (последствия — PD-6).

## 6. Модель цены: `MarketDataView` как единственный канал

**Проблема [ФАКТ]:** ни DC-5 SignalRecord, ни DC-6 RiskVerdict не
содержат цены, количества или стороны [ФАКТ — DecisionResult
 decision_model.py:281-306 без price/qty/side; OPEN_DECISIONS H.6.2
 V-3: «DecisionResult не содержит цен»]. При этом VPM обязан
 вычислять entry/exit price, exposure и PnL (задача §5/§7).

**Решение [ПРЕДЛОЖЕНИЕ]:** рыночные данные входят в VPM ТОЛЬКО через
frozen `MarketDataView`, собираемый glue-оркестрацией из публичного
`RuntimeInstance.state_payload()` H.3 [ФАКТ, instance.py:790-794] на
ТУ ЖЕ версию состояния, что и проверяемый сигнал:

| Поле view | Источник [ФАКТ] | Примечание |
|---|---|---|
| `stream_epoch`, `state_version` | `RuntimeState.event_stream_epoch`/`state_version` (payload) | якоря связки: ОБЯЗАНЫ совпадать с `signal.stream_epoch`/`signal.state_version_after` — зеркало строгого равенства F-1 H.7.2; расхождение — отказ применения данных (§6.4) |
| `last_price: float \| None` | `state_payload().last_price` [ФАКТ state.py:137] | обновляется ТОЛЬКО событиями MARKET_DATA_UPDATE [ФАКТ instance.py:494-496]; в чисто бар-прогонах = None |
| `last_bar: Mapping \| None` | `state_payload().last_bar` [ФАКТ state.py:138] | `{open, high, low, close, volume}` [ФАКТ BAR_KEYS events.py:92]; обновляется на BAR_CLOSED |
| `source` | метка владельца | не-identity диагностика |

1. VPM НЕ читает H.3 сам и не знает о RuntimeEvent: view — данные
   владельца, проверяемые на связку (mirror class B H.7.2, §6.4).
2. Цена исполнения выбирается ПОЛИТИКОЙ (PD-6) из view: базис
   CURRENT_BAR_CLOSE (`last_bar["close"]` — цена бара, породившего
   решение [ФАКТ: решение принимается на том же событии]) или
   LAST_PRICE (`last_price` — только прогоны с MARKET_DATA_UPDATE).
   Отсутствие данных выбранного базиса ≠ ноль: транзишн не применяется
   (§5.7), фиксируется диагностика (§9.4).
3. VPM хранит в позиции entry/exit цены ТОЛЬКО из переданных view —
   никаких синтетических/исторических цен (задача §6; V-3).
4. Тик/бар: словарь событий закрыт [ФАКТ RuntimeEventType: 5 значений];
   tick-исполнение возможно ТОЛЬКО если источник владельца подаёт
   MARKET_DATA_UPDATE (H.6 cadence_mode BAR_AND_TICKS [ФАКТ
   decision_config.py:26-28]); схема OHLC-бара единственная,
   мульти-таймфреймов в принятых контрактах нет [ФАКТ].
5. Связка view (обязательства glue): `view.stream_epoch ==
   signal.stream_epoch` И `view.state_version ==
   signal.state_version_after`; невязка — записи в журнал нет,
   транзишна нет, реестр не занимается; повтор после исправления view
   допустим (mirror ERROR-исхода класса B H.7.2.3 — audit-only).
6. Прогон без цен (bar-source без MARKET_DATA_UPDATE и базис
   LAST_PRICE) — слой возвращает диагностику отсутствия данных на
   каждую транзишн-попытку; позиция не открывается (fail-closed,
   V-3 не решён владельцем → PD-6).

## 7. Состояние позиции и портфельный снимок

* Позиция — вхождение occurrence, идентифицируемое
  `position_id` (детализация — `VIRTUAL_POSITION_MODEL.md`; V-1):
  slot `position_key` = (execution_run_id, instrument_id,
  definition_sha256, profile_hash) — зеркало 4-составного ключа
  экземпляра H.3 [ФАКТ manager.py:194-195; name mapping
  definition_hash ≡ definition_sha256 — одно значение], внутри слота
  монотонный `position_seq` внутри (rid, stream_epoch).
* Мутабельное состояние экземпляра: текущий slot (FLAT/OPEN),
  активное вхождение (remaining_qty, avg_entry_price, realized_pnl,
  якоря), счётчики (последовательные убытки — PD-14, cumulative
  realized PnL эпохи), реестры идемпотентности, epoch-floor.
  ВСЁ перечисленное очищается при ResetNotice (DC-2 [ФАКТ]; §10).
* Иммутабельная история: `PositionJournal` (append-only; RESET не
  очищает [ФАКТ DC-2 правило (б); DC-9]).
* `PortfolioView` — детерминированный read-only снимок для будущего
  поставщика RiskContext: значения шести разделов или явное
  «недоступно» (None) с якорями свежести; марк-зависимые поля —
  ТОЛЬКО от явно переданной оценки (§8; «отсутствие ≠ ноль»).

## 8. Граница с будущим поставщиком RiskContext (обязательная)

H.7.2 зафиксировал [ФАКТ `DOWNSTREAM_INTEGRATION_H7_3.md` §4 H.7.2;
RISK_CONTEXT_MODEL §8, RQ-4 A PROPOSED]: контекст собирает
glue-оркестрация из публичных источников — сегодня снимок H.3,
после реализации H.7.3 — снимки виртуального портфеля; вариант
«Risk Gate читает H.3/H.7.3 сам» ЗАПРЕЩЁН (S-12; §4.3/§12 ТЗ H.7.2).
Следовательно:

* **VPM НЕ строит RiskContext.** VPM предоставляет детерминированные
  read-only представления (`PortfolioView`), из которых адаптер/glue
  строит `RiskContext` (DC-6 H.7.2) под КАЖДЫЙ сигнал с выполнением
  F-1 (строгое равенство stream_epoch/state_version — RQ-5 H.7.2,
  редакция H.7.2.3 сохраняет strict equality).
* Разделы `RISK_CONTEXT_SECTIONS` = {PORTFOLIO_POSITIONS,
  INSTRUMENT_EXPOSURE, TOTAL_EXPOSURE, CUMULATIVE_RESULT,
  CONSECUTIVE_LOSSES} [ФАКТ DATA_CONTRACTS_H7_2 §5.1/RISK_CONTEXT_MODEL
  §2] заполняются адаптером из `PortfolioView` + `MarketDataView`;
  недоступное значение → раздел НЕ объявляется в `provided_sections`
  (None ≠ 0 → INDETERMINATE при необходимости группы — семантика
  H.7.2 класса C).
* Владелец адаптера — отдельное решение PD-16 (glue против
  выделенного компонента-адаптера будущей стадии); в H.7.3 адаптер
  НЕ создаётся.
* Полная карта «раздел → источник → расчёт → свежесть → RESET» —
  `RISK_CONTEXT_DATA_PROVIDER.md`.

## 9. Модель ошибок (зеркало P-23)

Иерархия [ПРЕДЛОЖЕНИЕ; прецеденты errors.py H.6/H.7.0 и архитектуры
H.7.1/H.7.2 — S-8]:

```
PositionError(Exception)
 ├─ PositionConfigError        — дефект конфигурации/политики слоя
 │                               (неполная политика, пустая база,
 │                               смена политики при непустом реестре —
 │                               правило PD-17); ДО любых мутаций
 ├─ PositionInputError         — некорректный вход apply()/on_reset():
 │                               неверные типы, signal_kind вне
 │                               {ENTRY_SIGNAL, EXIT_SIGNAL}, нарушение
 │                               self-hash DC-5/DC-6, невязка пары
 │                               verdict↔signal (signal_sha256/
 │                               decision_sha256/identity-поля), невязка
 │                               view↔signal по классу B — НЕТ: невязка
 │                               view → диагностика §6.4, не исключение;
 │                               ошибок NO_SIDE-EFFECT: без транзишна,
 │                               без записи журнала, без мутаций
 ├─ PositionStateError         — нарушение состояния слоя: apply() при
 │                               allowed=False (протокол DC-7), повтор
 │                               применённого decision_sha256, запись
 │                               старой эпохи (stream_epoch < floor),
 │                               устаревший RESET (epoch_after ≤ floor);
 │                               приостанавливает обработку экземпляра
 │                               на слое до внешнего сброса владельцем
 │                               (прецедент P-24/S-8; снятие — ТОЛЬКО
 │                               ResetNotice)
 └─ PositionEvaluationError    — дефект сборки ОДНОГО диагностического
                                 элемента; изолируется в audit-only
                                 запись журнала; независимые
                                 последующие элементы продолжают
                                 обработку; НЕ маскируется в StateError
```

Правила разведения — зеркала H.7.2 (классы A/B/протокол):

1. **Структурная некорректность входа** (класс A-аналог) —
   `PositionInputError`: без вердикта/транзишна, без записи, без
   мутаций. EXIT-семантика не освобождает вход от структурного
   контракта (прецедент H.7.2 §4 шаг 4).
2. **Невязка рыночных данных** (view↔signal, класс B-аналог) —
   транзишна нет, реестр не занимается, audit-only запись журнала
   kind=`position_data_violation`; повтор после исправления view
   допустим. Это НЕ исключение: слой возвращает диагностику (§9.4).
3. **Протокольные нарушения** (`allowed=False`, повтор применённого,
   старая эпоха) — `PositionStateError` (зеркало RiskGateStateError).
4. Отсутствие ДАННЫХ (цены/количества/оценки) — НЕ ошибка объекта и
   НЕ ноль: диагностическая транзишн-запись kind=
   POSITION_DATA_UNAVAILABLE без изменения состояния (§5.7;
   PD-15).

## 10. Идемпотентность, реестры, RESET — сводка

(Полная модель — `IDEMPOTENCY_REPLAY_AND_RESET.md`.)

* Ключ идемпотентности слоя — `decision_sha256` [ФАКТ DC-7:
  «транзишн применяется ровно один раз на decision_sha256»] в связке
  (rid, stream_epoch); `event_id` сам по себе ключом НЕ является
  (задача §9): один event может породить NO_SIGNAL/ERROR/ENTRY/EXIT,
  identity несут хеши (N-15).
* Реестр применённых транзишнов (state-changing kinds) per instance;
  диагностические записи (без изменения состояния) реестр НЕ
  занимают — уточнение открытого состава DC-7, решение PD-17.
* RESET (DC-2): (а) очистка ВСЕГО мутабельного состояния экземпляра,
  включая реестры; (б) append-only аудит сохраняется; (в) новые ключи
  включают stream_epoch_after (N-14) [ФАКТ DC-2]. Открытая позиция
  закрывается служебным транзишном RESET_CLEARING → FLAT [ФАКТ DC-7;
  PD-11 — оценка при сбросе]. Очистка реестра ≠ удаление истории:
  журнал и записи аудит-контура сохраняются.
* Повтор RESET той же (rid, stream_epoch_after) — no-op + audit-запись
  (mirror `apply_reset` H.7.2); устаревший RESET (epoch_after ≤ floor)
  — `PositionStateError`.
* Повторный прогон (replay) состояния — воспроизведение из журнала
  транзишнов и upstream-родословной без системного времени/сети/
  случайности (N-23; §10.4). Персистентность на диск — стадия
  H.7.6 (V-7 ОТКРЫТО; PD-13).

## 11. Явные не-цели (§12 задачи; §8 DOWNSTREAM_ARCHITECTURE.md)

VPM не делает и не содержит: торговую стратегию и индикаторы;
entry/exit-решения стратегии; оптимизацию порогов; изменение решений
Risk Gate; брокерское исполнение, сеть, реальные/sandbox-ордера,
LIVE; загрузку исторических данных; backtest-движок; order-like
объекты (N-12 — домен H.7.5); construction RiskContext (домен
адаптера/glue, RQ-4 A); единый аудит-конверт DC-9 (домен H.7.4
Audit Ledger); позицию sizing как риск-решение (лимиты — домен
H.7.2 RiskProfile); кросс-экземплярное портфельное агрегирование
(V-10 ОТКРЫТО, отложено владельцем — PD-10).
