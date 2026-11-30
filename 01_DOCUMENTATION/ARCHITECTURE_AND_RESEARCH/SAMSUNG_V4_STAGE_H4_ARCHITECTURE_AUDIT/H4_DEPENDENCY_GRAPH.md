# SAMSUNG V4 CORE — STAGE H.4
# DEPENDENCY GRAPH — ГРАФ ЗАВИСИМОСТЕЙ ТЕКУЩИХ И БУДУЩИХ ПОДСИСТЕМ

**Дата:** 2026-12-01. Обозначения: сплошные стрелки = фактические импорты/вызовы (FACT); пунктирные = планируемые связи (PROPOSAL); [T] = защищено тестом; [SHA] = защищено SHA-якорем.

---

## 1. Фактический граф принятого CORE (FACT)

```
                        ┌─────────────────────────────────────────────────────────┐
                        │                   candidate/ (Stage A)                  │
                        │                                                         │
   ┌────────────────┐   │   ┌── КЛАСТЕР НОВОГО ДВИЖКА ──────────────┐             │
   │ 01_DOCUMENT.   │   │   │ strategy_api.py ──► attribution.py    │             │
   │ Stage 1/1.1/   │   │   │        ▲                    │        │             │
   │ 2/2.1 (доки)   │   │   │        │            engine_config.py  │             │
   │  СУПЕРСЕД*     │   │   │   strategies/__init__.py      │        │             │
   └────────────────┘   │   │   (реестр, activatable=∅) ────┘        │             │
                        │   │        ▲                               │             │
                        │   │   strategies/legacy_samsung_v4         │             │
                        │   │   (regression-only адаптер)            │             │
                        │   └────────────────────────────────────────┘             │
                        │   ┌── LEGACY-КЛАСТЕР (SANDBOX-робот) ─────┐             │
                        │   │ main.py ─► strategy.py(StrategyManager)│            │
                        │   │   │          └► risk_manager.py        │            │
                        │   │   ├─► execution.py(ExecutionMonitor)   │            │
                        │   │   ├─► order_ledger.py(OrderLedger)     │            │
                        │   │   ├─► screener.py ─► tinkoff_client.py │            │
                        │   │   ├─► logger.py, telegram_bot.py       │            │
                        │   │   └─► build_safety.py ─► safe_start.py │            │
                        │   │        (все: config.py)                │            │
                        │   └────────────────────────────────────────┘             │
                        │   МЕЖКЛАСТЕРНЫХ ИМПОРТОВ НЕТ (grep: 0)                   │
                        └─────────────────────────────────────────────────────────┘
                                            ▲
                                            │ importlib + SHA-якорь 94330280… [SHA][T]
┌───────────────────────────────────────────┴─────────────────────────────────────┐
│                 Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/                        │
│                                                                                 │
│  strategy_definitions ──► parameter_profiles ──► strategy_passports              │
│        │   ▲                        │  ▲                  │                      │
│        │   │                        │  │                  │                      │
│        ▼   │                        ▼  │                  ▼                      │
│  block_registry ◄────────────────────┴──────────── active_selection             │
│        │                          │                    │                        │
│        ▼                          ▼                    ▼                        │
│  validators (canonical/ids/immutability/materiality/persistence/require/errors)│
│        ▲                                                                        │
│        │  (единственная внешняя зависимость пакета)                             │
│        └── compat/stage_a_bridge.py  ──► candidate/strategy_api.py [SHA]        │
│  schemas/ (5 JSON, информативные)                                               │
└─────────────────────────────────────────────────────────────────────────────────┘
                                            ▲
                                            │ абсолютные импорты 5 доменов [T: AST
                                            │  нет дублирования; conftest SHA-гейт 41da2575…]
┌───────────────────────────────────────────┴─────────────────────────────────────┐
│            Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/            │
│                                                                                 │
│  identity ──► lifecycle ──► events ──► blocks ──► state ──► persistence          │
│                 │                          │         │                          │
│                 ▼                          ▼         ▼                          │
│            errors ◄──────────── instance ──► manager                          │
│                    (RuntimeInstance: process_event/snapshot/restore/trace)      │
│  runtime_test_blocks (3 fixture-блока REGISTERED) ──► ExecutiveBlockRegistry    │
│  Stage A НЕ импортируется напрямую (только через H.2) [T: test_i_compat]        │
└─────────────────────────────────────────────────────────────────────────────────┘

* СУПЕРСЕД: 01_DOCUMENTATION описывает superseded проект «StrategySwitch»; FACT-база о
  монолите остаётся точной, архитектурные обещания перекрыты Stage A/H.2/H.3.
```

**Изолированные узлы (без входящих связей):** legacy-кластер монолита; 01_DOCUMENTATION. **Точки, в которых граф РАЗОРВАН (gap):** ActiveSelection ⇢ RuntimeManager (нет ребра); источник данных ⇢ RuntimeEvent (нет ребра); Runtime ⇢ любой исполнительный контур (нет ребра); Stage A-кластер ⇢ H.2/H.3 (нет ребра из candidate).

---

## 2. Планируемый граф после Stage H.5 (PROPOSAL)

```
                                  ActiveSelectionManager (H.2)
                                          │  current_for_instrument / GLOBAL
                                          ▼
   DefinitionStore ─► RuntimeAssembler ─► RuntimeManager.create_instance (H.3)
   ProfileStore  ──►      │  [validate_profile H.2]      │
   BlockRegistry ──►      │  [verify_passport H.2]       ▼
   (H.2 bridge к        │  [create_instance H.3]   RuntimeInstance (H.3)
    Stage A) ───────────┤                               ▲
                        ▼                               │ dispatch(RuntimeEvent)
   ExecutionRunRegistry ◄── RunSpec (5 хешей H.2 + run) │
                        │                               │
                        └────────────► EventDispatcher ──┘
                                           ▲
                                           │ BAR_CLOSED / SESSION_*
                            InMemoryBarSource (H.5, минимальный)
                            ┆ (позже: HistoricalProvider/MarketDataAdapter — H.7)
```

## 3. Таблица зависимостей подсистем (текущее + будущее)

| Подсистема | Зависит от (сейчас) | Используется (сейчас) | Будущие зависимости после H.5 |
|---|---|---|---|
| candidate/strategy_api | — (stdlib) | attribution, engine_config, strategies, H.2 bridge | без изменений |
| candidate/legacy-кластер | config, SDK SANDBOX | — | вне новой платформы; источник прецедентов |
| H.2 домены | validators + Stage A bridge | H.3 (5 доменов) | + RuntimeAssembler (H.5) |
| H.2 active_selection | stores/registry/bridge | примеры/тесты | + RuntimeAssembler (разрешение выбора) |
| H.3 strategy_runtime | H.2 (5 доменов) | тесты | + RuntimeAssembler (сборка), + EventDispatcher (доставка), + BarSource (события) |
| H.5 runtime_orchestration | H.2 + H.3 | — | → H.6 Decision Engine (block_outputs экземпляра), → H.7 Market Data (интерфейс потребителя), → H.8 Portfolio (точка монтирования run-контекста) |
| H.6 Decision Engine (план) | H.5, definition entry/exit-логика | — | → H.8/H.9 |
| H.7 Market Data (план) | H.3 RuntimeEvent-схема | — | → H.5 BarSource-замена, → H.9 |
| H.8 Portfolio/Risk (план) | H.5 (экземпляры+run), H.9 (исполнение) | — | → H.10 |
| H.9 Execution (план) | H.3, H.8 | — | → исторический симулятор + виртуальный адаптер |
| Research/OOS (план) | H.5 RunSpec, H.7, H.9 | — | воспроизводимые прогоны |

## 4. Инварианты графа (защищённые)

1. H.3 → H.2 — однонаправленное ребро; обратных импортов нет (AST-тест H.3). FACT.
2. H.2 → Stage A — единственное ребро через bridge с SHA-якорем; изменение strategy_api.py ломает загрузку (fail-closed). FACT.
3. Ни один пакет не зависит от legacy-монолита (grep: 0). FACT.
4. Новые этапы добавляют ТОЛЬКО исходящие рёбра от новых узлов к принятым; ребро «принятый узел → новый узел» запрещено (аддитивность, проверяется неизменностью SHA принятых пакетов). PROPOSAL (закрепить в каждом ТЗ).
