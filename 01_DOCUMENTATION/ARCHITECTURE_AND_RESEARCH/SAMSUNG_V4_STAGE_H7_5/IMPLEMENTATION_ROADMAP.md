# SAMSUNG V4 — STAGE H.7.5 (PHASE 1: ARCHITECTURE SPECIFICATION)
# IMPLEMENTATION_ROADMAP — BLUEPRINT БУДУЩЕЙ РЕАЛИЗАЦИИ (НЕ РЕАЛИЗАЦИЯ)

**Дата:** 2026-12-05. ARCHITECTURE ONLY / DOCUMENTATION ONLY —
настоящий документ является ТОЛЬКО планом (blueprint) будущей
реализации; ноль кода, ноль тестов в этой поставке.
**База:** `b111f384b1f95bef523d1d44a89f7aceb0d3b6fb` (main).
**Статус:** [ПРЕДЛОЖЕНИЕ] — группы, границы модулей, публичный API,
тест-план, интеграционные гейты приёмки, зависимости и блокеры.
Реализация стартует ТОЛЬКО после ратификации ED-1…ED-20
(`OWNER_DECISION_MATRIX.md` §3 U-1) и закрытия U-2.

---

## 1. Предлагаемые группы реализации

| Группа | Содержание | Зависимости | Гейт |
|---|---|---|---|
| A | `errors.py` + `dictionaries.py` (закрытые словари §8.2 ARCHITECTURE; модель ошибок downstream-прецедента) | — | словари == ратифицированные; AST-гейт запретов I/O |
| B | `model.py`: VirtualOrder/VirtualFill (frozen), identity-функции order_sha256/fill_sha256 (ARCHITECTURE §4) | A | свойство детерминизма identity; JSON-безопасность |
| C | `journal.py`: ExecutionJournal (композиция §8; append-before-state; verify_*) | A, B | паритет контракта PositionJournal; digest-детерминизм |
| D | `engine.py` ядро: конфигурация (execution_config_sha256), реестры, process_allowed_decision (ORDERS, diagnostics, ED-18), recovery-статус UNRECOVERED | A-C | fail-closed без recover; ED-18 наблюдаемость |
| E | fill-фаза + pre-flight (ED-20; provider-протокол; ED-6/ED-7/ED-8) + confirm_fill_applied (якоря; ED-10) | D; публичные API VPM | согласование pre-flight↔VPM guard-исходов |
| F | recovery + кросс-журнальный гейт (ED-11: replay, K0-K3, EXG-1…EXG-6) | C, E | матрица K0-K3/KA идемпотентно |
| G | RESET-протокол (ED-12: on_reset/verify_reset_consistency; RK1-RK3) | F | сценарии 9/10; никаких old-epoch применений |
| H | интеграция/glue-докинг: H5 singleton-run harness (TOBL-H5-1…6), FILL-конвейер сквозной, манифесты | E-G | TOBL + гейты §4 |

Каждая группа — отдельная поставка с собственным отчётом и манифестом
(прецедент групп A-I H7.4 PHASE 2 [ФАКТ
`SAMSUNG_V4_STAGE_H7_4/IMPLEMENTATION/IMPLEMENTATION_REPORT.md`]).

## 2. Границы модулей и публичный API (проект)

### 2.1. Модули

Ровно ARCHITECTURE §3; никаких дополнительных модулей без ратификации.
Ядро (model/journal/engine) — без I/O/времени/случайности/потоков
(N-20; AST-гейт — прецедент групп J H.5/H.6 [ПРИНЯТО]).

### 2.2. Публичный API (blueprint; BOUNDARIES §3)

```
VirtualExecutionEngine(*, policy: PositionOperationPolicy, config: ExecutionConfig)
  .process_allowed_decision(signal, verdict, *, processing_timestamp=None)
      -> VirtualOrder | OrderNotCreatedOutcome
  .fill_outstanding_orders(rid, event_anchor, price_provider, *,
                           processing_timestamp=None) -> tuple[FillOutcome, ...]
  .confirm_fill_applied(fill_sha256, transition, *, processing_timestamp=None) -> Mapping
  .on_reset(notice, *, processing_timestamp=None) -> Mapping
  .verify_reset_consistency(rid) -> Mapping
  .recover() -> None
  .pending_orders(rid=None) -> tuple
  .order_for(rid, decision_sha256) -> VirtualOrder | None
  .journal -> ExecutionJournal
  .config_sha256 -> str
  .recovery_status -> str

ExecutionJournal (публичный; ED-13):
  all_records() / journal_for(rid) / count() / count_for(rid) /
  last_record() / digest() / digest_for(rid) / verify_record(r) /
  verify_digest(expected) / verify_continuity() / rebuild_payload(r)

PriceEvidenceProvider (протокол для glue-provider):
  price_for(*, order, bar_anchor) -> ExecutionPrice | PriceEvidenceUnavailable

ExecutionConfig / OrderNotCreatedOutcome / FillOutcome / PriceEvidenceUnavailable:
  frozen-объекты; as_dict() JSON-безопасный.
```

Все сигнатуры — проект для ТЗ реализации; любые изменения — через
ратификацию. Импорт-белый список — ED-19 (BOUNDARIES §1.2/§6).

## 3. Тест-план (будущий; blueprint)

### 3.1. Группы тестов

| Группа | Покрытие |
|---|---|
| UT-A | словари/ошибки (fail-closed конструирования) |
| UT-B | identity-детерминизм order/fill sha; различие контента → различие sha |
| UT-C | журнал: композиция, digest/verify, append-before-state, дефект-ветки |
| UT-D | permission (ED-18), дедуп/конфликт (ED-4), cardinality (ED-5) |
| UT-E | pre-flight-ветки (структура/пара/is_applied/элигибильность/qty/цена); согласование с validate_execution_price_causality |
| UT-F | recovery K0-K3/KA; EXG-гейт; RECOVERY_ACK; конфиг-расхождение |
| UT-G | RESET-порядок/точки RK1-RK3; old-epoch неприменимость |
| IT-E | E §9: E-T1…E-T16 (включая TOBL-H5-1…6 = E-T11) |
| AST | запреты импортов (runtime_orchestration/audit_ledger/manager/_private), запреты I/O/time/random/threads |
| SAFETY | сценарии 1-16 ARCHITECTURE §12 — сквозная матрица ожиданий |

### 3.2. Негативные обязательства

* Ни один тест не имитирует брокера/сеть/файловую систему в ядре.
* Повторный apply без pre-check → ожидаемый PositionStateError
  [ФАКТ] (негативный тест INV-5).
* Смена execution_config_sha256 при непустом журнале → отказ
  (зеркало PD-17-policy-binding/OD-14 [ФАКТ]).

## 4. Интеграционные гейты приёмки

| Гейт | Критерий | Блокирует |
|---|---|---|
| GATE-1 | Ратификация ED-1…ED-20 владельцем | все группы |
| GATE-2 | TOBL-H5-1…6 пройдены (или singleton-run отвергнут и режим пересогласован) | группы E-H; при провале — BLOCKED-эскалация (U-2) |
| GATE-3 | Согласование с VPM: все apply-сценарии FILL-режима не создают ни одного нового VPM-исхода вне принятого контракта (дифф журналов VPM == ожидаемым) | G |
| GATE-4 | Полное ядро/реестры без I/O (AST-гейты) | все |
| GATE-5 | Сценарии 1-16 ARCHITECTURE §12 — побитовое соответствие ожиданиям | H |
| GATE-6 | Кросс-журнальные согласования: EXG-1…EXG-6 идемпотентны; никаких молчаливых «починок» | F-H |
| GATE-7 | RESET: ни один old-epoch филл не применён после RESET (негативная серия) | G |
| GATE-8 | Манифесты поставки пересчитаны; защита принятых файлов подтверждена diff-сверкой | каждая группа |

## 5. Зависимости и блокеры

| Зависимость/блокер | Тип | Статус |
|---|---|---|
| Ратификация ED-1…ED-20 | блокер-старт | UNRESOLVED (U-1) |
| H5 singleton-run доказательства | блокер-групп E-H | UNRESOLVED (U-2; гипотеза §5 E-документа) |
| Принятые публичные API (VPM/Reader/Risk/Interpreter/validators) | готово [ФАКТ] | базлайн `b111f384…` |
| H7.4-фаза активации EXECUTION | отложенная зависимость (после приёмки H.7.5) | U-8 |
| H7.6 персистентность | отложенная (durable restart) | вне v1 |
| Будущие owner-решения U-3…U-7/U-9/U-10 | параметры v1 | до соответствующих групп |

## 6. Трассируемая матрица (требование → документ/раздел → будущие тесты)

| # | Требование задания | Раздел(ы) пакета | Будущие тесты |
|---|---|---|---|
| 1 | §3 назначение/запреты H.7.5 | ARCHITECTURE §1; BOUNDARIES §6/§7 | AST; SAFETY |
| 2 | §6.1 permission (N-12; default disabled; EXECUTION_NOT_PERMITTED наблюдаем) | ARCHITECTURE §2; OWNER_MATRIX ED-18 | UT-D; E-T16; сценарий 4 |
| 3 | §6.2 закрытый автомат | LIFECYCLE §1-§2; ED-3 | UT-D; L-серия; сценарии 6-8 |
| 4 | §6.3 кардинальность + обоснование | LIFECYCLE §5; ED-5 | UT-D; сценарий 8 |
| 5 | §6.4 quantity/direction/side | ARCHITECTURE §4.3/§4.5; ED-2/ED-9 | UT-E; E-T2/E-T3 |
| 6 | §6.5 ExecutionPrice/NEXT_BAR_OPEN/fallback-запреты | PRICE §1-§5; ED-6/ED-7/ED-8 | UT-E; E-T12/E-T13; сценарии 5/6/15 |
| 7 | §6.6 порядок S/T; watermark; гипотеза H5 | EVENT_ORDERING §1-§5; ED-15/ED-16 | IT-E: E-T1/E-T4/E-T7/E-T11; сценарий 16 |
| 8 | §6.7 ExecutionJournal; раздельные хеши; будущий API H7.4 | ARCHITECTURE §8; ED-13/ED-14 | UT-C; GATE-6 |
| 9 | §6.8 протокол двух журналов/recovery/якоря | RECOVERY §1-§4; ED-10/ED-11 | UT-F; E-T10; сценарии 11/12 |
| 10 | §6.9 RESET | RECOVERY §5; ED-12 | UT-G; E-T9; сценарии 9/10 |
| 11 | §6.10 интеграция H7.4 (без активации) | ARCHITECTURE §11; ED-14 | GATE-6; U-8 |
| 12 | §8 сценарии 1-16 | ARCHITECTURE §12 (полная матрица) | SAFETY-серия |
| 13 | §9 трассировка/терминология | ARCHITECTURE §15; настоящая §6 | кросс-док проверка поставки |
| 14 | §5 инспекция контрактов (H6.2/H7.2.5/H7.3.1/H7.4/H5/H7.0) | все документы, ссылки [ФАКТ] с путями/строками | ревью владельца |

Покрытие сценариев: 1→E-T1; 2→E-T3; 3→ARCHITECTURE §12.3; 4→E-T16;
5→PRICE §4/ED-6; 6→E-T13; 7→LIFECYCLE §3; 8→LIFECYCLE §3; 9→UT-G;
10→UT-G/RK1; 11→UT-F K2; 12→EXG; 13→E-T12; 14→E-T8; 15→PRICE §3.4;
16→E-T4/E-T7.
