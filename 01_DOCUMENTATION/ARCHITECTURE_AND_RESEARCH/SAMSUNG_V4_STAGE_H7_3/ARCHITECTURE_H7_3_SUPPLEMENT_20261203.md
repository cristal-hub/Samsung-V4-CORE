# SAMSUNG V4 — STAGE H.7.3
# ARCHITECTURE_H7_3 — VIRTUAL POSITION ARCHITECTURE (МАСТЕР-ДОКУМЕНТ)

**Дата:** 2026-12-03.
**Тип:** ARCHITECTURE ONLY / DOCUMENTATION ONLY. Ноль кода.
**База:** main `ac95359` (H.5, H.6, H.7.0, H.7.1 приняты; спецификация
H.7.2 утверждена (H.7.2.4, RQ-1…RQ-12 APPROVED); реализация
`risk_gate/` H.7.2.5 — под предварительной проверкой владельцем).
**Решения владельца:** PD-1…PD-20 RESOLVED (H.7.3.1,
`H7_3_1_OWNER_DECISIONS.md` существующего набора) — ПРИНЯТЫ как
действующие; V-1…V-12 (H.6.2.1) — действуют; RQ-1…RQ-12 (H.7.2.4) —
APPROVED.
**Связь с существующим набором H.7.3.4.2.1:** согласовано, см.
`PREEXISTING_H7_3_RECONCILIATION.md`; настоящий документ заменяет
файл `ARCHITECTURE_H7_3.md` существующего набора при распаковке
(OWNER DECISION — `README.md` §0).

---

## 1. Позиция в конвейере

Virtual Position Manager (VPM) — пятый функциональный слой
принятого конвейера Samsung V4. Risk Gate (H.7.2) находится ПЕРЕД
ним; VPM находится ПОСЛЕ Risk Gate и ПЕРЕД будущими H.7.4
(Audit & Accounting Ledger), H.7.5 (Virtual Execution, опционально),
H.7.6 (персистентность):

```
Decision Engine (H.6)                    [ПРИНЯТО]
   │  DecisionResult (decision_sha256)
   ▼
Decision Stream Reader (H.7.0)           [ПРИНЯТО]
   │  DC-1 DecisionEvent │ DC-2 ResetNotice │ DC-3/DC-4 (аудит-only)
   ▼
Signal Interpreter (H.7.1)               [ПРИНЯТО]
   │  DC-5 SignalRecord (signal_sha256; якоря события)
   ▼
Risk Gate (H.7.2)                        [СПЕЦИФИКАЦИЯ УТВЕРЖДЕНА; H.7.2.5 — под проверкой]
   │  check(DC-5, RiskContext) → DC-6 RiskVerdict (verdict_sha256, allowed, signal_kind)
   ▼
Virtual Position Manager (H.7.3, virtual_position/)   ← ЭТА СТАДИЯ
   │  DC-7 PositionTransition │ VirtualPosition │ ExecutionPrice provenance
   ▼
Audit & Accounting Ledger (H.7.4) │ Virtual Execution (H.7.5) │ Персистентность (H.7.6)
```

Пять независимых понятий, смешение которых запрещено:

1. **Решение** (H.6 `DecisionResult`, DC-1) — результат
   детерминированной оценки стратегии; идентичность
   `decision_sha256`.
2. **Сигнал** (H.7.1 `SignalRecord`, DC-5) — интерпретация решения
   в закрытый словарь signal_kind; идентичность `signal_sha256`;
   ENTRY_SIGNAL/EXIT_SIGNAL — ТОЛЬКО кандидаты.
3. **Вердикт** (H.7.2 `RiskVerdict`, DC-6) — результат проверки
   ограничений риска; `allowed=True` означает ТОЛЬКО «кандидат
   прошёл применимые проверки и может быть передан следующему
   инфраструктурному слою» — НЕ команду создания/закрытия позиции.
4. **Виртуальная позиция** (H.7.3) — сопровождаемое во времени
   состояние; идентичность `position_id` (PD-1); создаётся/меняется
   ТОЛЬКО переходами DC-7 в VPM.
5. **Переход** (`PositionTransition`, DC-7) — единичный
   детерминированный факт изменения состояния позиции; идентичность
   `transition_sha256`.

## 2. Компонентная модель `virtual_position/`

Пакет утверждён владельцем: V-11=ACCEPT, имя `virtual_position/`
(H.6.2.1). Состав (предложение для ТЗ реализации; НОЛЬ кода в этой
стадии):

| Модуль | Ответственность | Явно НЕ делает |
|---|---|---|
| `manager.py` — `VirtualPositionManager` | фасад: `advance()` / `apply()` / `on_reset()` / `recover()` (advance-only протокол, PD-20/CORRECTION-2); ДВА реестра идемпотентности (PD-17); водяные знаки + `reset_version_anchor` (PD-20/CORRECTION-1); read-only view | не вычисляет сигналы; не читает H.3/H.5; не строит RiskContext (PD-16) |
| `state_machine.py` — `PositionStateMachine` | FSM слота/вхождений (FLAT/OPEN/CLOSED/CLEARED; 8 kinds; переходы accrued_entry_fee); guards 0–9 | не хранит историю; не решает политику |
| `policy.py` — `PositionOperationPolicy` (VP-2) | frozen данные владельца: направление, количество, цена, точность, комиссии, единицы, период/streak, RESET-политика | никаких эвристик; все значения явные; неполная политика → `PositionConfigError` |
| `pricing.py` — `ExecutionPrice` (VP-5), `ReferencePrice` (VP-6), `MarketDataView` (VP-1) | валидация + identity-хеши + причинность цены ПО ЯКОРЯМ СИГНАЛА (PD-6) | не выбирает цену; без fallback; без зависимости от водяных знаков |
| `model.py` | `VirtualPosition` (вкл. accrued_entry_fee), `PositionTransition`, view-типы, закрытые словари | — |
| `journal.py` — `PositionJournal` (VP-3) | append-only; `digest()` / `digest_for(rid)` (зеркало ReaderJournal/SignalJournal/RiskJournal) | никогда не изменяет и не удаляет записи |
| `views.py` | конструктор `PositionView` / `PortfolioView` (VP-4) со свежестью и полнотой | не строит RiskContext (PD-16) |
| `errors.py` | иерархия `PositionError` (ERROR_MODEL.md §1) | — |

## 3. Входы и выходы

**Входы (только через owner-glue оркестрацию):**
DC-5 `SignalRecord` (frozen; signal_kind ∈ {ENTRY_SIGNAL,
EXIT_SIGNAL}); DC-6 `RiskVerdict` (`allowed=True` обязателен для
apply); VP-5 `ExecutionPrice` (доверенный provider через glue —
ОБЯЗАТЕЛЕН для OPENED/CLOSED; OWNER_EXPLICIT); VP-6 `ReferencePrice`
(mark — только для снимков, никогда не цена перехода); DC-2
`ResetNotice` (единственный элемент управления; `state_version_after`
= `reset_version_anchor`); VP-1 `MarketDataView` (справочный контекст,
НЕ источник цены); VP-2 `PositionOperationPolicy` (владелец, frozen);
`processing_timestamp` (V-9=B — вне identity).

VPM НИКОГДА не получает: DecisionResult напрямую (родословная —
только хеши, N-15), события H.3/H.5, DC-3/DC-4 (аудит-only, слой
Ledger), приватные поля других пакетов (S-12).

**Выходы:** `PositionTransition` (DC-7/T), `VirtualPosition`
(DC-7/V), записи `PositionJournal` (VP-3) + digest,
`PositionView` / `PortfolioView` (VP-4), `state_snapshot()`.
VPM не создаёт объектов, подобных вердиктам, и не пишет DC-9.

## 4. Ключевые архитектурные инварианты

| ID | Инвариант | Источник |
|---|---|---|
| AI-1 | PERMITTED (любой signal_kind) ≠ создание позиции/исполнение/команда закрытия | §2 ТЗ H.7.2.1; DC-7 протокол H.6.2 |
| AI-2 | apply() ТОЛЬКО при `verdict.allowed=True`; иначе `PositionStateError` (ошибка СОСТОЯНИЯ слоя позиции, не переход) | DC-7 [ФАКТ H.6.2]; DOWNSTREAM_INTEGRATION_H7_3 §2.3 |
| AI-3 | связка пары: `verdict.signal_sha256 == signal.signal_sha256`; расхождение — `PositionStateError` (зеркало P-23) | DOWNSTREAM_INTEGRATION_H7_3 §3.2 |
| AI-4 | F-1 строгое равенство: `context.stream_epoch == signal.stream_epoch AND context.state_version == signal.state_version_after`; не ослабляется никогда | RQ-5 A; RISK_CONTEXT_MODEL §5 |
| AI-5 | advance-only: ЕДИНСТВЕННЫЙ канал подтверждения события — `advance()` ДО построения контекста; `confirmed == (S.stream_epoch, S.state_version_after)` РОВНО после advance | PD-20; CORRECTION-2 |
| AI-6 | `applied` продвигается ТОЛЬКО успешным state-changing переходом, РОВНО ОДИН РАЗ, внутри apply(); диагностические исходы не двигают applied | PD-20; CORRECTION-2 |
| AI-7 | два реестра идемпотентности (state-changing / диагностический дедуп); проверки ДО мутаций; отказ не занимает слот успеха | PD-17 |
| AI-8 | якорная модель: `reset_version_anchor A = ResetNotice.state_version_after`; первое ОБЫЧНОЕ событие новой эпохи == A+2 РОВНО (сценарий A); сценарий B — K+1 от ВОССТАНОВЛЕННОГО watermark при K == J и гейте C-1…C-10; BASELINE_UNRESOLVED — fail-closed | PD-20; CORRECTION-1; H.7.3.4 |
| AI-9 | RESET без фиктивного закрытия: RESET_CLEARING; pnl_unresolved=True; вне win/loss-статистики; accrued_entry_fee/fees_paid_total СОХРАНЯЮТСЯ | PD-11; CORRECTION-3 |
| AI-10 | append-only журнал никогда не очищается; восстановление ТОЛЬКО из собственного журнала; бит-в-бит | PD-13; DC-2(б) |
| AI-11 | направление зависимостей: `virtual_position/ → risk_gate/`, `signal_interpretation/`, `decision_stream/`; risk_gate НИКОГДА не импортирует H.7.3; циклическая зависимость структурно исключена | RQ-11 A; S-12 |
| AI-12 | цена перехода — ТОЛЬКО валидированная ExecutionPrice (OWNER_EXPLICIT) с причинностью по якорям сигнала; ни один запрещённый fallback не достижим | PD-6; PD-7 |
| AI-13 | отсутствие данных ≠ ноль ≠ пропуск проверки: недостающие данные никогда не интерпретируются как «нулевая позиция»/«нулевой риск» | V-5 APPROVED; RQ-3/RQ-12 |
| AI-14 | никакие системные часы/случайность/локальные счётчики не входят в identity-хеши; processing_timestamp — вне identity (V-9=B) | PD-19; V-9=B |
| AI-15 | одна активная позиция на слот; открытие второй — диагностический no-op `ENTRY_IGNORED_POSITION_OPEN` | PD-2 |
| AI-16 | полное закрытие EXIT'ом; частичные операции — `UNSUPPORTED_OPERATION` (UNSUPPORTED_IN_V1) | PD-5 |
| AI-17 | отсутствие профиля Risk Gate для ENTRY — домен Risk Gate (BLOCKED/RISK_POLICY_ABSENT); VPM не дублирует эту проверку | RQ-1 (EXIT-часть); DC-7 протокол |

## 5. Направление зависимостей

```
virtual_position/ ──импортирует──▶ signal_interpretation/ (публичный DC-5)
                  ──импортирует──▶ risk_gate/ (публичный RiskVerdict DC-6)
                  ──импортирует──▶ decision_stream/ (публичный DC-2 ResetNotice)
virtual_position/ ──НЕ импортирует──▶ decision_engine/ (родословная — только хеши)
                  ──НЕ импортирует──▶ runtime_orchestration/ (данные только через VP-1/VP-5/VP-6)
                  ──НИКОГДА не импортирует──▶ virtual_execution/, audit_ledger/ (будущие)
risk_gate/ ──НЕ импортирует──▶ virtual_position/ (НИКОГДА; RQ-11; AST-гейт H.7.2 группа F)
все принятые пакеты ──НЕ импортируют──▶ virtual_position/
audit_ledger/ (H.7.4, будущее) ──читает──▶ публичные записи/журнал/digest VPM
virtual_execution/ (H.7.5, будущее) ──шов──▶ будущий fill → transition
```

Допустимые импорты: stdlib (dataclasses, typing, math, functools,
hashlib) + публичные API signal_interpretation/, risk_gate/,
decision_stream/. Запрещено (AST-гейт): decision_engine,
runtime_orchestration, H.3 strategy_runtime, Stage A candidate;
сетевые/брокерские библиотеки; файловая система; datetime.now/time.*
в identity-путях; объекты, подобные ордерам; механизмы
FORBIDDEN_PRICE_FALLBACKS / FORBIDDEN_QUANTITY_SOURCES; построение
RiskContext (PD-16); запись DC-9. Прямой доступ к внутренним
структурам `risk_gate/` (реестры, journal._records) исключён — H.7.3
получает ТОЛЬКО frozen `RiskVerdict` через `as_dict()`/публичные
поля (DOWNSTREAM_INTEGRATION_H7_3 §2.2).

## 6. Границы (разделение ответственности)

| Вопрос | Risk Gate (H.7.2) | VPM (H.7.3) | Signal Interpreter (H.7.1) | Runtime Orchestration (H.5) | Decision Engine (H.6) |
|---|---|---|---|---|---|
| допустимость ENTRY по политике риска | ДА — DC-6 | НЕТ (не переоценивает) | НЕТ | НЕТ | НЕТ |
| допустимость EXIT (integrity-only pass-through) | ДА — DC-6, `allowed=True` = разрешение передать кандидата дальше | решение о закрытии/уменьшении — исключительный домен VPM (DC-7) | НЕТ | НЕТ | НЕТ |
| создать/изменить/закрыть виртуальную позицию | НЕТ (никогда) | ДА — переходы DC-7 | НЕТ | НЕТ | НЕТ |
| расчёт количества/цены/комиссий | НЕТ | ТОЛЬКО из данных владельца [V-2/V-3/V-4] | НЕТ | НЕТ | НЕТ |
| интерпретация решения в сигнал | НЕТ | НЕТ | ДА — DC-5 | НЕТ | НЕТ |
| управление жизненным циклом/доставкой событий | НЕТ | НЕТ | НЕТ | ДА (без бизнес-логики позиции) | НЕТ |
| RESET | очистка реестров/счётчиков экземпляра; журнал сохраняется | RESET_CLEARING → FLAT; аудит сохраняется | очистка реестра интерпретации | никакой автоматической жизненной транзиции | очистка состояния решения |

Инвариант слоёв: ENTRY-ограничения Risk Gate никогда не блокируют
EXIT-кандидатов (H.7.2 §6); VPM получает маршрутизацию по
`verdict.signal_kind`.

## 7. Детерминизм

* Только stdlib; никаких I/O, сети, системного времени,
  случайности, асинхронности, потоков, глобальных мутабельных
  синглтонов, фоновых задач.
* Все identity-хеши — `canonical_sha256` (H.2
  `validators/canonical.py`: sort_keys, allow_nan=False,
  ensure_ascii=True); NaN/±Infinity запрещены ВЕЗДЕ (дeterminированная
  сериализация невозможна); bool в числовых полях запрещён.
* `processing_timestamp` — опциональная метка владельца; вне
  identity-хешей (V-9=B; PD-19).
* Фиксированный порядок операций IEEE-754 double → бит-в-бит
  воспроизводимость (N-23).
* Repeatable compute: одинаковые входы → одинаковые переходы,
  журналы, дайджесты, снимки (H-группа тестов реализации).

## 8. Non-goals (границы v1, осознанные)

Торговая стратегия/индикаторы/фильтры; решения входа/выхода;
оптимизация порогов; изменение вердиктов Risk Gate; брокерское
исполнение/сеть/ордера (N-12 → H.7.5); построение RiskContext
(PD-16 — внешний glue-адаптер); запись DC-9 (H.7.4); решения sizing
(PD-4); частичное закрытие/пирамидинг (PD-2/PD-5);
slippage-моделирование (PD-8 — только provenance);
кросс-экземплярная агрегация (PD-10); конвертация валют (PD-12);
backtest-движок; загрузка исторических данных; глобальная audit-цепь
в VPM (PD-19 — будущий Ledger); wall-clock периоды (PD-14 — период =
stream_epoch); pending orders/fill engine (H.7.5); snapshot
restoration в ядре v1 (PD-13 — recover() из журнала; snapshot —
H.7.6). Концепция Force Trade отсутствует в проекте.

## 9. Опора на принятые стадии [ФАКТ контрактов]

| Стадия | Что H.7.3 использует (только публичные API) | Документ подтверждения |
|---|---|---|
| H.5 | `DispatchOutcome.state_version_after` — публичный якорь версии; T-1 детерминированный порядок; R-1 без буферизации; R-5: после RESET обязательная цепочка reinitialize()→activate() до первого события | assembler/lifecycle_controller/dispatcher |
| H.6 | `decision_sha256`, `decision_config_sha256`, закрытая таксономия решений; DC-7 [ПРЕДЛОЖЕНИЕ H.6.2 §9] — основа контракта переходов | decision_model/decision_engine |
| H.7.0 | DC-1 `DecisionEvent`; DC-2 `ResetNotice` (`state_version_after: Optional[int]` — публичный якорь базы эпохи; ключ идемпотентности `(rid, stream_epoch_after)`) | events/notices/reader |
| H.7.1 | DC-5 `SignalRecord` (18 полей; `signal_sha256`; якоря события `event_id/event_type/sequence_number/stream_epoch/state_version_after`) — основа причинности цены и связки пары | model/interpreter |
| H.7.2 | DC-6 `RiskVerdict`; `RiskContext` (5 разделов/6 полей); F-1; классы A/B/C; `ROUTABLE_SIGNAL_KINDS`; `apply_reset()` | DATA_CONTRACTS_H7_2; risk_gate/ |

## 10. Соответствие утверждённой спецификации и реализации Risk Gate

Спецификация H.7.2 (утверждена H.7.2.4) — первоисточник; реализация
`risk_gate/` (H.7.2.5) — справочная (под предварительной проверкой).
Проверка соответствия интеграционного контракта H.7.3 обеим —
`RISK_GATE_INTEGRATION_CONTRACT.md` §10 (вердикт: соответствие
подтверждено; расхождений контрактов не обнаружено).
