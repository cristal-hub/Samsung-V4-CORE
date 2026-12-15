# HE-P17 R1 — G02: VIRTUAL EXECUTION BOUNDARY (EXECUTION_DISABLED, H7.5 fills ↔ исторический контур)

**Задание:** HE-P17 R1 (§11). **База:** `3d8b3e6f0db377e0f0c7a8ab97cf65651eb56c5c` (origin/main).
**Предыдущее заключение:** «Historical Engine работает с EXECUTION_DISABLED, а VirtualFill/Virtual Positions проверяются через отдельный H7.5 test stack».
**Метод:** непосредственная проверка по коду: место установки EXECUTION_DISABLED, все production-потребители, обходные пути, достижимость VirtualOrder/VirtualFill из исторического прогона, независимость H7.5-стека, связи контуров. Исполнение НЕ включалось; H7.5 НЕ изменялся.

---

## 1. Реальное значение и место установки EXECUTION_DISABLED

- `historical_engine/virtual_integration.py:160` — **`EXECUTION_DISABLED = True`** — константа-монитор стадии HE-3 («Значение НЕ является настройкой»).
- Место жёсткой установки флага: `virtual_integration.py:627-634` — VirtualIntegrationBuilder.build конструирует `ExecutionConfig(execution_policy_version=..., execution_enabled=False)` и сразу fail-closed проверяет `is not False → raise VirtualIntegrationStateError`.
- Проверка на уровне конфигурации: `VirtualRunConfig` НЕ СОДЕРЖИТ поля execution_enabled (docstring: «Поля execution_enabled НЕ СУЩЕСТВУЕТ… включить исполнение через конфигурацию невозможно», virtual_integration.py:205-212) + финальный монитор `if not EXECUTION_DISABLED: raise` (:352-355).
- Повторные проверки в рантайме: `HistoricalExecutionSink.__init__` (:844-846) и `VirtualHistoryRunner.__init__` (:938-940) — `integration.execution_enabled is not False → raise`.
- Точка отказа создания ордера: `virtual_execution/engine.py` `create_order` — `if not self._config.execution_enabled: → OrderNotCreatedOutcome(reason="EXECUTION_NOT_PERMITTED")` + audit-only запись `order_not_created` (INV-1/ED-18; fail-closed по умолчанию).

## 2. Все production-потребители флага

| Потребитель | Использование |
|---|---|
| VirtualIntegrationBuilder.build | создаёт ExecutionConfig c execution_enabled=False; fail-closed монитор |
| VirtualIntegration.execution_enabled (property) | возвращает фактический флаг конфигурации H7.5 |
| HistoricalExecutionSink.__init__ / VirtualHistoryRunner.__init__ | повторные fail-closed проверки False |
| ExecutionEngine.create_order | EXECUTION_NOT_PERMITTED исход при False |
| ExecutionCompositionRoot | audit-only ветки (window_skips/order_creation_blocked/audit_only_items; fills-фаза не создаёт исполнений при пустом outstanding) |
| HE-4 results.py | cross-consistency: sources.execution_enabled обязана == engine_snapshot.execution_enabled (:1182-1208); ExecutionStatisticsSection.execution_disabled/ORDER_CREATION_NOT_PERMITTED |

Обходных путей (присвоений True, делегирующих прокси, «теневых» конфигураций) в production-коде НЕ обнаружено: единственный конструктор ExecutionConfig исторического контура — build; единственный вызываемый composition — с этим конфигом; других вызовов `create_order`/`fill_outstanding_orders` из historical_engine нет.

## 3. Возможность создания VirtualOrder/VirtualFill из исторического production run

НЕВОЗМОЖНА структурно:
1. ордер создаётся ТОЛЬКО `ExecutionEngine.create_order` при allowed verdict И execution_enabled=True — в историческом контуре всегда False → OrderNotCreatedOutcome(EXECUTION_NOT_PERMITTED) + запись order_not_created (проверено тестами S01: `order_created not in kinds`, `orders_created == 0`);
2. fill создаётся ТОЛЬКО `ExecutionEngine.fill_outstanding_orders` (engine.py:1185), вызываемым из `ExecutionCompositionRoot._window_phase` (composition.py:574) — outstanding-ордеров в историческом контуре не существует (см. 1), поэтому fill-фаза не даёт исходов;
3. Virtual Positions: VPM в историческом контуре используется для watermark/advance и exposure-чтений (PD-20), apply()-переходы позиций выполняются только при fill (ED-10 протокол) — в audit-only контуре не происходят.

## 4. Независимость тестового H7.5-стека и связи между контурами

- H7.5 test stack: `virtual_execution/tests/stack.py` (H75Stack) — строит СОБСТВЕННЫЕ реальные компоненты с `execution_enabled=True`. Прецедент использования вне пакета — `execution_audit_glue/tests/conftest.py` (принятый механизм).
- Тесты HE-P17 S13–S15 импортируют H75Stack явным путём (`sys.path` → virtual_execution/tests) и помечают в докстрингах, что это отдельный контур, НЕ подключённый к историческому входу.
- Связь между контурами: ТОЛЬКО переиспользование одного и того же production-пакета virtual_execution (реальные классы). Состояний/экземпляров/журналов/ledger между историческим прогоном и H7.5-стеком НЕТ: у H75Stack свой engine/vpm/ledger, у исторической сборки — свои. Результаты H7.5-стека не входят в HE-4 result исторического прогона (results.py документирует семантику execution_enabled=False).
- Тест hep12 (test_hep12_readiness_harness.py) дополнительно доказывает невозможность подсунуть execution_enabled в конфигурацию исторического прогона.

## 5. Ответы на обязательные вопросы §11

1. **Реальное значение EXECUTION_DISABLED** — True (константа-монитор HE-3; фактический флаг ExecutionConfig исторического контура всегда False).
2. **Место установки** — historical_engine/virtual_integration.py:160 (монитор) и :627-634 (жёсткая установка в build + fail-closed проверка); повторные проверки :844-846, :938-940.
3. **Все production consumers** — таблица §2 (build/property/sink/runner/engine.create_order/composition/results).
4. **Обходные пути** — не обнаружены (0 в production-коде; VirtualRunConfig физически не несёт поле; несколько независимых fail-closed мониторов).
5. **Возможность создания VirtualOrder/VirtualFill из исторического production run** — нет (§3; структурно исключено).
6. **Независимость тестового H7.5 stack** — подтверждена (собственная сборка реальных компонентов;execution_enabled=True только там).
7. **Наличие связи между результатами двух контуров** — только общий production-код; общих состояний/данных/результатов нет; результаты S13–S15 нельзя засчитывать как исполнение исторического прогона (и тесты этого не заявляют).

## 6. Статус доказательства

| Утверждение | Статус |
|---|---|
| Исторический контур audit-only (execution_enabled=False) | CODE-VERIFIED + TEST-VERIFIED (S01/S16/S20; hep12) |
| Fills-цепь (order→fill→VPM apply→ED-10) работает на реальном стеке H7.5 | TEST-VERIFIED (S13–S15; suite'ы virtual_execution/execution_audit_glue/h7_6) — ОТДЕЛЬНЫЙ КОНТУР |
| Соединение fills-контура с историческим входом | **NOT PROVEN** (не существует; стадийная граница HE-3; активация — отдельное архитектурное разрешение) |
| Детерминизм VirtualFill/VirtualPosition в историческом production run | **NOT APPLICABLE** — объекты в историческом прогоне не создаются (не заявлять; §13 задания) |

## 7. Разметка по уровням (§12)

- LEVEL C — Virtual Execution: доказательства S13–S15 относятся К ОТДЕЛЬНОМУ тестовому стеку H7.5; историческое исполнение — audit-only (S01/S12/S16/S17/S19/S20). Уровни не объединяются ни в одном утверждении поставки R1.
