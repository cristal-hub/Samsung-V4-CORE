# SAMSUNG V4 — STAGE H.7.5 (PHASE 1.1: TARGETED ARCHITECTURE CORRECTIONS)
# IMPLEMENTATION_ROADMAP — BLUEPRINT БУДУЩЕЙ РЕАЛИЗАЦИИ (НЕ РЕАЛИЗАЦИЯ)

**Дата:** 2026-12-05. ARCHITECTURE ONLY / DOCUMENTATION ONLY —
настоящий документ является ТОЛЬКО планом (blueprint) будущей
реализации; ноль кода, ноль тестов в этой поставке.
**База:** `904593999c6dc6e9f2df4c1a3b8e091d12ac6f72` (main; родитель
`b111f384…` — базлайн PHASE 1).
**Статус:** [ПРЕДЛОЖЕНИЕ / PROPOSED] — группы, границы модулей,
публичный API, тест-план, интеграционные гейты приёмки, зависимости
и блокеры. Реализация стартует ТОЛЬКО после ратификации ED-1…ED-26
(`OWNER_DECISION_MATRIX.md` §3 U-1) и закрытия U-2/U-11…U-15 по
профильным группам. **PHASE 1.1:** группы E/F/G/H пополнены
корректировками A-D; тест-план дополнен UT-H/UT-I и E-T17…E-T22;
гейты обновлены (TOBL-H5-1…8; сценарии 1-26).
**Метки (легенда пакета — полная в ARCHITECTURE_H7_5.md):** [ФАКТ] ≡ [UPSTREAM FACT]; [ПРЕДЛОЖЕНИЕ] ≡ [PROPOSED]; [ВОПРОС ВЛАДЕЛЬЦУ] ≡ [OWNER DECISION REQUIRED]; [БЛОКИРОВАНО] ≡ [BLOCKED]; [ОТЛОЖЕНО] ≡ [DEFERRED].

---

## 1. Предлагаемые группы реализации

| Группа | Содержание | Зависимости | Гейт |
|---|---|---|---|
| A | `errors.py` + `dictionaries.py` (закрытые словари §8.2 ARCHITECTURE; модель ошибок downstream-прецедента) | — | словари == ратифицированные; AST-гейт запретов I/O |
| B | `model.py`: VirtualOrder/VirtualFill (frozen), identity-функции order_sha256/fill_sha256 (ARCHITECTURE §4) | A | свойство детерминизма identity; JSON-безопасность |
| C | `journal.py`: ExecutionJournal (композиция §8; append-before-state; verify_*) | A, B | паритет контракта PositionJournal; digest-детерминизм |
| D | `engine.py` ядро: конфигурация (execution_config_sha256), реестры, process_allowed_decision (ORDERS, diagnostics, ED-18), recovery-статус UNRECOVERED | A-C | fail-closed без recover; ED-18 наблюдаемость |
| E | fill-фаза + pre-flight (ED-20; provider-протокол с BarEvidence ED-23; PositionStateSource/PositionSnapshot ED-21; ED-6/ED-7/ED-8 — после U-13/U-14) + confirm_fill_applied (якоря; ED-10) | D; публичные API VPM; ратификации U-11/U-13/U-14 | согласование pre-flight↔VPM guard-исходов; staleness-правило |
| F | recovery + кросс-журнальный гейт (ED-11: replay, K0-K3, EXG-1…EXG-6) + реконструкция входов (ED-22: recovery_inputs, Option A/B; U-12) | C, E; ратификация U-12 | матрица K0-K3/KA идемпотентно; реконструкция детерминирована |
| G | RESET-протокол (ED-12 + ED-25: on_reset/verify_reset_consistency; РОВНО три исхода; late-ack §7.1/§7.2; RK0-RK3/RK1b; U-15) | F; ратификация U-15 | сценарии 14-19; никаких old-epoch применений; INV-15 |
| H | интеграция/glue-докинг: H5 singleton-run harness (TOBL-H5-1…8 ЖЁСТКИЙ ГЕЙТ), FILL-конвейер сквозной, манифесты | E-G; TOBL-гейт U-2/B-2 | TOBL + гейты §4 |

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
VirtualExecutionEngine(*, policy: PositionOperationPolicy,
                       config: ExecutionConfig,
                       state_source: PositionStateSource)   # ED-21
  .process_allowed_decision(signal, verdict, *, processing_timestamp=None)
      -> VirtualOrder | OrderNotCreatedOutcome
  .fill_outstanding_orders(rid, bar_evidence, price_provider, *,      # ED-23
                           processing_timestamp=None) -> tuple[FillOutcome, ...]
  .confirm_fill_applied(fill_sha256, transition, *, processing_timestamp=None) -> Mapping
  .on_reset(notice, *, processing_timestamp=None) -> Mapping          # ED-25
  .verify_reset_consistency(rid) -> Mapping
  .recover(*, reset_state: Mapping | None = None) -> None             # R §7.3
  .pending_orders(rid=None) -> tuple
  .order_for(rid, decision_sha256) -> VirtualOrder | None
  .journal -> ExecutionJournal
  .config_sha256 -> str
  .recovery_status -> str

ExecutionJournal (публичный; ED-13):
  all_records() / journal_for(rid) / count() / count_for(rid) /
  last_record() / digest() / digest_for(rid) / verify_record(r) /
  verify_digest(expected) / verify_continuity() / rebuild_payload(r)

PriceEvidenceProvider (протокол для glue-provider; ED-23):
  price_for(*, order, bar_evidence) -> ExecutionPrice | PriceEvidenceUnavailable

PositionStateSource (протокол; ED-21 — реализуемый glue поверх публичных API VPM):
  position_view(rid) -> PositionView | None
  portfolio_freshness(rid) -> Mapping
  is_applied(rid, decision_sha256) -> bool
  transition_for(rid, decision_sha256) -> PositionTransition | None
  confirmed_watermark(rid) -> tuple | None
  applied_watermark(rid) -> tuple | None
  reset_version_anchor(rid) -> int | None
  epoch_floor(rid) -> int | None
  policy_config_sha256() -> str

ExecutionConfig / OrderNotCreatedOutcome / FillOutcome /
PriceEvidenceUnavailable / BarEvidence (frozen Mapping; ED-23):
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
| UT-F | recovery K0-K3/KA; EXG-гейт; RECOVERY_ACK; конфиг-расхождение; реконструкция входов ED-22 (полные/неполные/искажённые recovery_inputs; Option B-сверка) |
| UT-G | RESET-порядок/точки RK0-RK3/RK1b; Outcome-протокол ED-25 (Outcome 1/2/3); late-ack ветки; old-epoch неприменимость |
| UT-H (PHASE 1.1) | позиционный handoff ED-21: snapshot-связки, staleness, POSITION_VIEW_*-ветки, policy-сверка |
| UT-I (PHASE 1.1) | BarEvidence ED-23: полный payload/голый anchor/чужой payload/пропущенный open/чужая эпоха |
| IT-E | E §9: E-T1…E-T22 (включая TOBL-H5-1…8 = E-T11/E-T22) |
| AST | запреты импортов (runtime_orchestration/audit_ledger/manager/_private), запреты I/O/time/random/threads |
| SAFETY | сценарии 1-26 ARCHITECTURE §12 — сквозная матрица ожиданий |

### 3.2. Негативные обязательства

* Ни один тест не имитирует брокера/сеть/файловую систему в ядре.
* Повторный apply без pre-check → ожидаемый PositionStateError
  [ФАКТ] (негативный тест INV-5).
* Смена execution_config_sha256 при непустом журнале → отказ
  (зеркало PD-17-policy-binding/OD-14 [ФАКТ]).

## 4. Интеграционные гейты приёмки

| Гейт | Критерий | Блокирует |
|---|---|---|
| GATE-1 | Ратификация ED-1…ED-26 владельцем (профильные U-11…U-15 — до соответствующих групп) | все группы |
| GATE-2 | TOBL-H5-1…8 пройдены (или singleton-run отвергнут и режим пересогласован) | группы E-H; при провале — BLOCKED-эскалация (U-2/B-2) |
| GATE-3 | Согласование с VPM: все apply-сценарии FILL-режима не создают ни одного нового VPM-исхода вне принятого контракта (дифф журналов VPM == ожидаемым) | G |
| GATE-4 | Полное ядро/реестры без I/O (AST-гейты); PositionStateSource/провайдер без приватных имён | все |
| GATE-5 | Сценарии 1-26 ARCHITECTURE §12 — побитовое соответствие ожиданиям | H |
| GATE-6 | Кросс-журнальные согласования: EXG-1…EXG-6 идемпотентны; никаких молчаливых «починок»; Outcome-протокол ED-25 инвариантен (INV-15) | F-H |
| GATE-7 | RESET: ни один old-epoch филл не применён после RESET (негативная серия); ни один VOIDED без Outcome-верификации | G |
| GATE-8 | Манифесты поставки пересчитаны; защита принятых файлов подтверждена diff-сверкой | каждая группа |

## 5. Зависимости и блокеры

| Зависимость/блокер | Тип | Статус |
|---|---|---|
| Ратификация ED-1…ED-26 | блокер-старт | UNRESOLVED (U-1; профильные U-11…U-15) |
| H5 singleton-run доказательства (TOBL-H5-1…8) | блокер-групп E-H | UNRESOLVED (U-2/U-16; гипотеза §5 E-документа; провал → B-2 BLOCKED) |
| PositionView handoff (ED-21) | блокер-групп E | UNRESOLVED (U-11) |
| Recovery input-resolution (ED-22) | блокер-групп F | UNRESOLVED (U-12) |
| RESET/K2 Outcome-протокол (ED-25) | блокер-групп G | UNRESOLVED (U-15) |
| BarEvidence (ED-23) / price-time (ED-24) | блокер-групп E | UNRESOLVED (U-13/U-14) |
| Принятые публичные API (VPM/Reader/Risk/Interpreter/validators) | готово [ФАКТ] | базлайн `9045939…` |
| H7.4-фаза активации EXECUTION | отложенная зависимость (после приёмки H.7.5) | U-8 |
| H7.6 персистентность | отложенная (durable restart) | вне v1 |
| Будущие owner-решения U-4…U-10/U-9/U-10 | параметры v1 | до соответствующих групп |

## 6. Трассируемая матрица (требование → документ/раздел → будущие тесты)

### 6.1. Требования PHASE 1

| # | Требование задания | Раздел(ы) пакета | Будущие тесты |
|---|---|---|---|
| 1 | §3 назначение/запреты H.7.5 | ARCHITECTURE §1; BOUNDARIES §6/§7 | AST; SAFETY |
| 2 | §6.1 permission (N-12; default disabled; EXECUTION_NOT_PERMITTED наблюдаем) | ARCHITECTURE §2; OWNER_MATRIX ED-18 | UT-D; E-T16; сценарий 21 |
| 3 | §6.2 закрытый автомат | LIFECYCLE §1-§2; ED-3 | UT-D; L-серия; сценарии 20-26 |
| 4 | §6.3 кардинальность + обоснование | LIFECYCLE §5; ED-5 | UT-D; сценарий 26 |
| 5 | §6.4 quantity/direction/side | ARCHITECTURE §4.3/§4.5/§4.7; ED-2/ED-9/ED-21 | UT-E/UT-H; E-T2/E-T3 |
| 6 | §6.5 ExecutionPrice/NEXT_BAR_OPEN/fallback-запреты | PRICE §1-§5; ED-6/ED-7/ED-8 | UT-E/UT-I; E-T12/E-T13/E-T20; сценарии 22-25 |
| 7 | §6.6 порядок S/T; watermark; гипотеза H5 | EVENT_ORDERING §1-§5; ED-15/ED-16/ED-26 | IT-E: E-T1/E-T4/E-T7/E-T11/E-T22; сценарий 16 |
| 8 | §6.7 ExecutionJournal; раздельные хеши; будущий API H7.4 | ARCHITECTURE §8; ED-13/ED-14 | UT-C; GATE-6 |
| 9 | §6.8 протокол двух журналов/recovery/якоря | RECOVERY §1-§4, §8; ED-10/ED-11/ED-22 | UT-F; E-T10/E-T18; сценарии 10-15 |
| 10 | §6.9 RESET | RECOVERY §5-§7; ED-12/ED-25 | UT-G; E-T9/E-T19/E-T21; сценарии 14-19 |
| 11 | §6.10 интеграция H7.4 (без активации) | ARCHITECTURE §11; ED-14 | GATE-6; U-8 |
| 12 | §11 сценарии 1-26 | ARCHITECTURE §12 (полная матрица) | SAFETY-серия |
| 13 | §13-§14 трассировка/терминология | ARCHITECTURE §15; настоящая §6 | кросс-док проверка поставки |
| 14 | §5 инспекция контрактов (H6.2/H7.2.5/H7.3.1/H7.4/H5/H7.0) | все документы, ссылки [ФАКТ] с путями/строками | ревью владельца |

### 6.2. Корректировки PHASE 1.1 (§4-§9 задания)

| Корректировка | Раздел(ы) пакета | Будущие тесты | Блокер до ратификации |
|---|---|---|---|
| A — PositionView handoff | ARCH §4.7; BOUNDARIES §1.2/§2.1/§3; OWNER ED-21/U-11 | UT-H; E-T17; сценарии 1-9 | U-11 (группа E) |
| B — Recovery input-resolution | RECOVERY §8; OWNER ED-22/U-12 | UT-F; E-T18; сценарии 10-13 | U-12 (группа F) |
| C — RESET/K2 три исхода | RECOVERY §5.1-§5.2, §6-§7; LIFECYCLE §1.3/§2.1/§7; OWNER ED-25/U-15 | UT-G; E-T19/E-T21; сценарии 14-19 | U-15 (группа G) |
| D — BarEvidence handoff | PRICE §1.2/§1.4; E §3 шаг 2; OWNER ED-23/U-13 | UT-I; E-T20; сценарии 22-24 | U-13 (группа E) |
| price-time unresolved | PRICE §7 (six-notions §7.1); OWNER ED-24/U-14 | E-T20-ветка; сценарий 25 | U-14 (группа E) |
| H5 singleton-run жёсткий гейт | E §5 (TOBL-H5-1…8); OWNER ED-26/U-2/U-16/B-2 | E-T11/E-T22; сценарий 16 | U-2/B-2 (группа H) |

Покрытие сценариев (ARCH §12): 1→E-T1; 2→UT-H/сц.2; 3→E-T3;
4→UT-H/сц.4; 5→UT-H/сц.5; 6→UT-H/сц.6; 7→UT-H/сц.7; 8→UT-E/сц.8;
9→UT-E/сц.9; 10-13→UT-F/E-T18; 14→R §3.2; 15→UT-F/E-T19; 16→UT-G/
E-T19; 17→UT-G §7.1; 18→UT-G §7.2/E-T21; 19→UT-G §6.2; 20→DC-6;
21→E-T16; 22→UT-I/E-T20; 23→UT-I/E-T20; 24→UT-I/E-T20; 25→ED-24
(до ратификации не активируется); 26→LIFECYCLE §3.
