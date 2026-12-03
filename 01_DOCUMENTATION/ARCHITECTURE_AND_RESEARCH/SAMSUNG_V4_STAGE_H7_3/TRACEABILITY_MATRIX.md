# SAMSUNG V4 — STAGE H.7.3
# TRACEABILITY_MATRIX — МАТРИЦА ТРАССИРУЕМОСТИ

**Дата:** 2026-12-03. ARCHITECTURE ONLY / DOCUMENTATION ONLY.
**Назначение:** двусторонняя трассируемость «требование ТЗ H.7.3 →
документ пакета → решение/контракт → вышестоящий контракт», проверка
направления зависимостей и запретных зон.
**Ратификация (H.7.3.2):** добавлен §2.а — строки
NQ-1…NQ-9 → документы; нормативная запись —
NQ_OWNER_DECISION_RATIFICATION_20261203.md.
**Коррекция H.7.3.5:** добавлен §2.б — решения владельца H.7.3.5
(PD-10 GROSS NON-NEGATIVE EXPOSURE; NQ-9 —
LOCAL_ACCEPTANCE_GATE_SATISFIED) → документы; нормативная запись —
H7_3_5_PD10_GROSS_EXPOSURE_OWNER_DECISION.md.

---

## 1. Требования задания H.7.3 → документы пакета

| Требование (раздел задания) | Документ(ы) пакета | Раздел |
|---|---|---|
| §1 назначение и границы | README §1; ARCHITECTURE §1–§3, §8 | — |
| §1 жизненный цикл | VIRTUAL_POSITION_LIFECYCLE | §1–§4 |
| §1 структура данных и публичные контракты | VIRTUAL_POSITION_DOMAIN_MODEL; PUBLIC_API_PROPOSAL | — |
| §1 взаимодействие с Signal Interpreter | SIGNAL_INTEGRATION_CONTRACT | §1–§7 |
| §1 взаимодействие с Risk Gate | RISK_GATE_INTEGRATION_CONTRACT | §1–§10 |
| §1 входные/выходные сигналы | SIGNAL_INTEGRATION_CONTRACT | §1–§5 |
| §1 частичные изменения позиции | VIRTUAL_POSITION_LIFECYCLE | §6 |
| §1 состояния, переходы, инварианты | VIRTUAL_POSITION_LIFECYCLE; ARCHITECTURE §4 (AI-1…AI-17) | — |
| §1 идентичность, идемпотентность, аудит | VIRTUAL_POSITION_DOMAIN_MODEL §3–§6; EVENT_PROCESSING_AND_IDEMPOTENCY §7–§8 | — |
| §1 ошибки, неопределённые состояния, восстановление | ERROR_MODEL; RESET_AND_RECOVERY | — |
| §1 будущие точки расширения | ARCHITECTURE §8; VIRTUAL_POSITION_LIFECYCLE §6–§7; OWNER_DECISION_MATRIX §3 | — |
| §4.A Domain Model | VIRTUAL_POSITION_DOMAIN_MODEL | §1–§9 |
| §4.B Lifecycle (вкл. защиту от повторного открытия) | VIRTUAL_POSITION_LIFECYCLE | §1, §5 |
| §4.C Risk Gate Integration (что передавать, binding, fresh, INDETERMINATE, обход) | RISK_GATE_INTEGRATION_CONTRACT | §2, §4–§8 |
| §4.D Signal Integration (4 kind; кандидаты) | SIGNAL_INTEGRATION_CONTRACT | §1–§7 |
| §4.E Accounting (без стратегии; открытые решения) | ACCOUNTING_MODEL | §1–§9 |
| §4.F Event Processing & Idempotency | EVENT_PROCESSING_AND_IDEMPOTENCY | §1–§9 |
| §4.G RESET & Recovery (совместимость с H.5–H.7.1) | RESET_AND_RECOVERY | §1–§4, §10 |
| §4.H Errors & Fail-Closed (7 классов) | ERROR_MODEL | §1–§6 |
| §5 Owner Decision Matrix (ID/вопрос/варианты/рекомендация/последствия/зависимости/риск; 3 категории) | OWNER_DECISION_MATRIX | §1–§4 |
| §6 обязательные документы (17) | весь пакет (+1 дополнительный: PREEXISTING_H7_3_RECONCILIATION — назначение в README §2) | — |
| §7 запрещённые действия | ARCHITECTURE §8; ARCHITECTURE_CHANGELOG §3 | — |
| §8 безопасность проекта | README §1; THREAT_AND_FAILURE_ANALYSIS | §1 |
| §9 проверка качества | этот документ; ARCHITECTURE_CHANGELOG; SHA256_MANIFEST | — |
| §10 ZIP-формат | SHA256_MANIFEST.txt; README §2 | — |

## 2. Решения владельца → документы пакета

| Решение | Документ(ы), где реализовано |
|---|---|
| PD-1 | VIRTUAL_POSITION_DOMAIN_MODEL §3 |
| PD-2 | VIRTUAL_POSITION_LIFECYCLE §1–§2, §4; DOMAIN_MODEL §7 |
| PD-3/PD-4 | ACCOUNTING_MODEL §1; DOMAIN_MODEL §8 |
| PD-5 | VIRTUAL_POSITION_LIFECYCLE §6 |
| PD-6/PD-7 | ACCOUNTING_MODEL §3, §8; PUBLIC_API_PROPOSAL §3 |
| PD-8 | ACCOUNTING_MODEL §2–§4 |
| PD-9 | ACCOUNTING_MODEL §5 |
| PD-10 | ACCOUNTING_MODEL §6; RISK_GATE_INTEGRATION_CONTRACT §2; H7_3_5_PD10_GROSS_EXPOSURE_OWNER_DECISION.md (редакция H.7.3.5 — GROSS) |
| PD-11 | RESET_AND_RECOVERY §3 |
| PD-12 | ACCOUNTING_MODEL §7 |
| PD-13 | RESET_AND_RECOVERY §5–§6 |
| PD-14 | ACCOUNTING_MODEL §4; RISK_GATE_INTEGRATION_CONTRACT §2 |
| PD-15 | ERROR_MODEL §4; ACCOUNTING_MODEL §9 |
| PD-16 | RISK_GATE_INTEGRATION_CONTRACT §1; OWNER_DECISION_MATRIX NQ-6 |
| PD-17 | EVENT_PROCESSING_AND_IDEMPOTENCY §4, §7; VIRTUAL_POSITION_LIFECYCLE §3 (guards) |
| PD-18 | VIRTUAL_POSITION_LIFECYCLE §2, §4 |
| PD-19 | EVENT_PROCESSING_AND_IDEMPOTENCY §8; DOMAIN_MODEL §9 |
| PD-20 | EVENT_PROCESSING_AND_IDEMPOTENCY §2–§3; RISK_GATE_INTEGRATION_CONTRACT §4; RESET_AND_RECOVERY §4 |
| RQ-1 | RISK_GATE_INTEGRATION_CONTRACT §7; SIGNAL_INTEGRATION_CONTRACT §3; ERROR_MODEL §2.1 |
| RQ-2 | ARCHITECTURE §4 (AI-13); RISK_GATE_INTEGRATION_CONTRACT §2 (комментарий о группах) |
| RQ-3/RQ-12 | RISK_GATE_INTEGRATION_CONTRACT §6 |
| RQ-4 | RISK_GATE_INTEGRATION_CONTRACT §1 |
| RQ-5 | RISK_GATE_INTEGRATION_CONTRACT §4 (F-1) |
| RQ-6 | RISK_GATE_INTEGRATION_CONTRACT §6–§7 |
| RQ-9 | OWNER_DECISION_MATRIX NQ-8; RESET_AND_RECOVERY §2 |
| RQ-10 | ERROR_MODEL §5; SIGNAL_INTEGRATION_CONTRACT §5 |
| RQ-11 | ARCHITECTURE §5; RISK_GATE_INTEGRATION_CONTRACT §8 |
| V-5 | ARCHITECTURE §4 (AI-13); ERROR_MODEL (принцип) |
| V-9=B | ARCHITECTURE §4 (AI-14); EVENT_PROCESSING_AND_IDEMPOTENCY §8 |
| V-11 | ARCHITECTURE §2 (имя пакета) |
| V-12=A | SIGNAL_INTEGRATION_CONTRACT §5; ERROR_MODEL §5 |

### 2.а Ратифицированные решения NQ-1…NQ-9 (H.7.3.2) → документы

| Решение | Документ(ы), где реализовано |
|---|---|
| NQ-1 (OPTION B — MERGE) | NQ_OWNER_DECISION_RATIFICATION_20261203 §2; OWNER_DECISION_MATRIX_SUPPLEMENT §5; README §6 (DOCUMENT AUTHORITY AND NAVIGATION) |
| NQ-2 (OPTION A — IMPLEMENTATION AS REFERENCE) | NQ_OWNER_DECISION_RATIFICATION §3; RISK_GATE_INTEGRATION_CONTRACT §11 |
| NQ-3 (OPTION A — MANDATORY BOOTSTRAP ANCHOR) | NQ_OWNER_DECISION_RATIFICATION §4; EVENT_PROCESSING_AND_IDEMPOTENCY §2–§3 (PD-20; BASELINE_UNRESOLVED) |
| NQ-4 (OPTION A — MANDATORY GLUE OBLIGATION) | NQ_OWNER_DECISION_RATIFICATION §5; EVENT_PROCESSING_AND_IDEMPOTENCY §2–§3; RESET_AND_RECOVERY §1–§2 (DC-2 anchor) |
| NQ-5 (OPTION A — EXPLICIT PROVIDER REGISTRATION) | NQ_OWNER_DECISION_RATIFICATION §6; ACCOUNTING_MODEL §3, §8–§9 (PD-6; обязательства glue/provider) |
| NQ-6 (OPTION A — EXTERNAL OWNER-GLUE COMPONENT) | NQ_OWNER_DECISION_RATIFICATION §7; RISK_GATE_INTEGRATION_CONTRACT §1, §11; TRACEABILITY §4 |
| NQ-7 (OPTION A — FAIL-CLOSED / OWNER RESOLUTION) | NQ_OWNER_DECISION_RATIFICATION §8; EVENT_PROCESSING_AND_IDEMPOTENCY §5; RESET_AND_RECOVERY §4 (CONFLICTING_RESET; F-11/R13) |
| NQ-8 (OPTION A — SHARED POST-RESET EMPTY-REGISTRY WINDOW) | NQ_OWNER_DECISION_RATIFICATION §9; RESET_AND_RECOVERY §10 (RQ-9); EVENT_PROCESSING_AND_IDEMPOTENCY §7 (PD-17) |
| NQ-9 (OPTION B — DEFERRED_PENDING_H7_2_5_OWNER_LOCAL_ACCEPTANCE) | NQ_OWNER_DECISION_RATIFICATION §10; IMPLEMENTATION_ROADMAP_SUPPLEMENT §1 (ратифицированная последовательность) |

### 2.б Решения владельца H.7.3.5 (2026-12-03) → документы

| Решение/документ | Документ(ы), где реализовано |
|---|---|
| PD-10 — GROSS NON-NEGATIVE EXPOSURE (H7.3 v1; прежняя знаковая формула SUPERSEDED) | H7_3_5_PD10_GROSS_EXPOSURE_OWNER_DECISION.md; ACCOUNTING_MODEL §6; RISK_GATE_INTEGRATION_CONTRACT §2; H7_3_5_CROSS_DOCUMENT_AUDIT.md |
| NQ-9 — LOCAL_ACCEPTANCE_GATE_SATISFIED — IMPLEMENTATION_SOW_NOT_AUTHORIZED (реализация virtual_position/ не начата) | H7_2_5_LOCAL_VERIFICATION_RECORD_20261203.md; IMPLEMENTATION_ROADMAP_SUPPLEMENT §1; OWNER_DECISION_MATRIX_SUPPLEMENT §5 (примечания H.7.3.5); README §5–§6 |
| Локальная проверка H7.2.5 (782 passed, 1 skipped — LOCAL_VERIFICATION_PASSED — OWNER REVIEWED) | H7_2_5_LOCAL_VERIFICATION_RECORD_20261203.md |

## 3. Вышестоящие контракты → использование в H.7.3

| Контракт | Слой | Использование H.7.3 | Изменение контракта |
|---|---|---|---|
| DC-1 DecisionEvent | H.7.0 | косвенно (через DC-5) | НЕТ |
| DC-2 ResetNotice | H.7.0 | on_reset(); якорь A (state_version_after); ключ (rid, stream_epoch_after) | НЕТ |
| DC-3/DC-4 | H.7.0 | НЕ получает (аудит-only, H.7.4) | НЕТ |
| DC-5 SignalRecord | H.7.1 | вход apply(); якоря события; signal_kind | НЕТ (frozen для всех слоёв) |
| DC-6 RiskVerdict | H.7.2 | вход apply(); allowed=True протокол; signal_kind маршрутизация | НЕТ |
| RiskContext | H.7.2 | строится glue-адаптером из portfolio_view (PD-16); F-1 | НЕТ |
| RiskProfile | H.7.2 | не используется VPM (домен Risk Gate) | НЕТ |
| DC-7 [ПРЕДЛОЖЕНИЕ H.6.2 §9] | H.6.2 | конкретизирован: PositionTransition/VirtualPosition; V-1/V-2/V-3/V-6 закрыты PD-1/PD-4/PD-6/PD-2/PD-5/PD-15/PD-17/PD-18 | контент по ТЗ H.7.3 (разрешено DC-7 [ПРЕДЛОЖЕНИЕ]) |
| DispatchOutcome.state_version_after | H.5 | публичный якорь версии (P-20 verbatim) | НЕТ |
| H.5 R-1/R-5/T-1 | H.5 | без буферизации; reinitialize+activate после RESET; детерминированный порядок | НЕТ |
| H.3 lifecycle | H.3 | факты: RESET потребляет A; initialize() — единственный выход из RESET (A+1); основа правила A+2 | НЕТ |
| canonical_sha256/jsonable_copy/deep_freeze | H.2 | все identity/сериализация | НЕТ |

## 4. Проверка направления зависимостей

| Правило | Статус |
|---|---|
| virtual_position/ → risk_gate/ (импорт публичного RiskVerdict) | соблюдаются (ARCHITECTURE §5) |
| virtual_position/ → signal_interpretation/ (DC-5) | соблюдаются |
| virtual_position/ → decision_stream/ (DC-2) | соблюдаются |
| risk_gate/ → virtual_position/ | ЗАПРЕЩЕНО и не предполагается (RQ-11; AST-гейт H.7.2 группа F) |
| все принятые пакеты → virtual_position/ | ЗАПРЕЩЕНО (S-12) |
| virtual_position/ → decision_engine/runtime_orchestration/H.3 | ЗАПРЕЩЕНО (родословная — только хеши; данные — через VP-объекты) |
| циклические зависимости | структурно исключены |
| изменения контрактов H.7.2 ради удобства H.7.3 | НЕТ (RISK_GATE_INTEGRATION_CONTRACT §9) |

## 5. Запретные зоны (задание §7) → где гарантировано

| Запрет | Гарантия |
|---|---|
| Python-пакет virtual_position/ / исполняемый код | поставка — только .md + manifest (SHA256_MANIFEST; ARCHITECTURE_CHANGELOG §3) |
| изменение H.2–H.7.2 / risk_gate / публичных API | пакет содержит ТОЛЬКО новые файлы каталога H.7.3; ноль правок защищённых файлов |
| брокерские SDK / LIVE/SANDBOX order API / исполнение / Force Trade | README §1; ARCHITECTURE §8; THREAT_AND_FAILURE_ANALYSIS TF-табличная строка |
| стратегия/индикаторы/фильтры/backtest/исторические данные/сеть/.env | ARCHITECTURE §7–§8; все identity без времени/случайности |
