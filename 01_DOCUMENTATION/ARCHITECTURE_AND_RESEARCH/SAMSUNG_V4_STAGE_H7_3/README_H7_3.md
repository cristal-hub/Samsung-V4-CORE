# SAMSUNG V4 — STAGE H.7.3.0
# README — VIRTUAL POSITION MANAGER: ARCHITECTURE DISCOVERY & DESIGN PACKAGE (RESEARCH ONLY)

**Дата:** 2026-12-02 (стадия H.7.3.0 — Architecture Discovery & Design:
изучены фактические upstream-контракты; спроектированы границы
ответственности, жизненный цикл виртуальной позиции, модель цены без
брокера, детерминированный учёт, поставка данных для RiskContext,
идемпотентность/replay/RESET, аудит-модель; решения PD-1…PD-20 —
PENDING_OWNER_DECISION).
**Стадия:** H.7.3 — Virtual Position Manager (VPM) — Architecture
Discovery & Design, DOCUMENTATION ONLY / RESEARCH ONLY.
**Тип стадии:** RESEARCH ONLY / ARCHITECTURE ONLY. Реализация кода
запрещена. В поставке — ТОЛЬКО документы (ноль файлов кода, ноль
тестов).
**Архитектурная основа (проверена по фактическому коду, [ФАКТ]):**
принятые H.6.2 + H.6.2.1 (`DATA_CONTRACTS.md` §7–§12 — DC-5/DC-6/
DC-7/DC-8/DC-9; `DOWNSTREAM_ARCHITECTURE.md` §4.4 [N-8], §4.5/§5.2
[N-9/N-12], §4.6 [N-10], §6 [V-10]; `SAFETY_AND_STATE_MODEL.md`
S-1…S-12; `OWNER_DECISIONS_H6_2_1.md` — V-8/V-9/V-11/V-12 УТВЕРЖДЕНЫ,
V-1…V-7/V-10 ОТКРЫТЫ), принятая стадия H.5 (пакет
`runtime_orchestration/`), H.6 Decision Engine (`decision_engine/`),
H.7.0 Decision Stream Reader (`decision_stream/`), H.7.1 Signal
Interpreter (`signal_interpretation/`), H.7.2 Risk Gate (архитектура
`SAMSUNG_V4_STAGE_H7_2/`, редакция H.7.2.3; пакет `risk_gate/` ещё
не реализован [ФАКТ]).
**База поставки:** коммит
`b5463a92d3b50c8c38d1e6d19ecf79c6c3864d5e` (текущий `main`; обязательная
архитектурная ссылка задачи; включает полный каталог H.7.2 с
редакцией H.7.2.3).

## 0. Решения владельца (наследуются; переоткрывать запрещено)

| Решение | Выбор | Смысл | Отражение в архитектуре H.7.3 |
| --- | --- | --- | --- |
| **V-11** | **ACCEPT** | имена пакетов утверждены: `virtual_position/` (и др.) | пакет и компоненты — только утверждённые имена; Signal Dictionary не расширяется |
| **V-8** | **A** | Reader — отдельный самостоятельный package | H.7.3 потребляет поток Reader'а через glue, не дублируя Reader |
| **V-9** | **B** | event time + processing timestamp — отдельные не-identity поля | все хеши H.7.3 без времени; processing_timestamp — не-identity поле записей |
| **V-12** | **A** | DECISION_ERROR фиксируется в Audit без автоприостановки | DC-1 с DECISION_ERROR доходит как обычный DecisionEvent → NO/ERROR-сигнал → Risk Gate InputError → VPM не получает |
| **V-1/V-2/V-3/V-4/V-6/V-7/V-10** | ОТКРЫТЫ (H.6.2) | identity/qty/цена/fees/краевые политики/персистенция/портфель | детализированы PD-1…PD-20 — выбор остаётся за владельцем; НЕ переоткрываются и НЕ присваиваются |

## 1. Что такое Virtual Position Manager (и что НЕ)

VPM — виртуальный конечный автомат позиции + детерминированный учёт +
поставщик состояния для будущих RiskContext. Он: принимает ПАРУ
(DC-5 SignalRecord, DC-6 RiskVerdict) только при `allowed=True`;
решает открыть/увеличить/уменьшить/закрыть виртуальное вхождение
(домен V-6); ведёт append-only журнал транзишнов; считает
realized/unrealized PnL и экспозиции по явным данным владельца;
обеспечивает шесть групп данных H.7.2 (PORTFOLIO_POSITIONS,
INSTRUMENT/TOTAL_EXPOSURE, CUMULATIVE_RESULT, CONSECUTIVE_LOSSES);
обрабатывает RESET через RESET_CLEARING; идемпотентен по
decision_sha256.

VPM НЕ: генерирует сигналы; считает индикаторы; принимает стратег-
решения; меняет вердикты Risk Gate; исполняет брокерски (реальные/
sandbox-ордера; N-12: ордероподобные объекты — только будущий H.7.5);
строит RiskContext (домен адаптера/glue — RQ-4 A); пишет единый аудит
DC-9 (домен H.7.4); скачивает историю; реализует backtest.

Ключевой инвариант (§2 ТЗ H.7.2.1 [ФАКТ]): **PERMITTED — только
разрешение передачи кандидата дальше, НЕ команда сделки/позиции**;
VPM не переоценивает риск и не превращает кандидат в исполнение.

## 2. Состав поставки (полный каталог)

```
01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_3/
    README_H7_3.md                        — этот файл
    ARCHITECTURE_H7_3.md                  — место в конвейере, компоненты, входы/выходы, политика, сценарий, модель цены, ошибки
    DATA_CONTRACTS_H7_3.md                — детализация DC-7: VirtualPosition/PositionTransition/MarketDataView/Policy/Views/журнал/словари
    VIRTUAL_POSITION_MODEL.md             — поля позиции и обоснования; identity/mutable/events/snapshots; пробел side/qty
    POSITION_LIFECYCLE_MODEL.md           — FSM; 14 ситуаций жизненного цикла; стражи apply(); RESET
    VIRTUAL_EXECUTION_AND_PRICE_MODEL.md  — домены исполнения; источники цены; базисы; stale/missing/gaps; replay; точность
    ACCOUNTING_AND_PNL_MODEL.md           — realized/unrealized; average-cost; экспозиции; fees; валюты; missing ≠ 0
    RISK_CONTEXT_DATA_PROVIDER.md         — граница VPM/адаптер (RQ-4 A); watermark-протокол; карта шести групп H.7.2
    IDEMPOTENCY_REPLAY_AND_RESET.md       — ключи идемпотентности; матрица повторов/конфликтов; replay; модель RESET
    AUDIT_AND_EVENT_MODEL.md              — журнал транзишнов; атрибуты событий; граница DC-9/H.7.4
    PUBLIC_API_AND_DEPENDENCIES.md        — структура пакета; API; ошибки; направления импортов; AST-запреты
    DOWNSTREAM_INTEGRATION.md             — границы: Risk Gate/glue/Ledger H.7.4/FILL H.7.5/персистентность H.7.6/адаптер
    OPEN_DECISIONS.md                     — аналитическое обоснование PD-1…PD-20
    OWNER_DECISION_MATRIX.md              — формальная матрица PD-1…PD-20 (решения пусты; PENDING_OWNER_DECISION)
    IMPLEMENTATION_ROADMAP.md             — предусловия; порядок работ; группы тестов A–F; критерии приёмки
    SAFETY_AND_SECURITY_REVIEW.md         — VIRTUAL EXECUTION ONLY; не-цели; fail-closed-механизмы
    COMPATIBILITY_AND_PROTECTED_FILES.md  — защищённые компоненты; сверка базы/поставки; совместимость
    ARCHITECTURE_REVIEW_REPORT.md         — discovery-выводы; матрица согласованности 20×upstream
    CHANGE_REPORT.md                      — состав поставки; протокол проверок
    SHA256_MANIFEST.txt                   — контрольные суммы (19 записей; manifest сам исключён)
```

## 3. Порядок чтения

1. Этот README (границы и статус).
2. `ARCHITECTURE_H7_3.md` (компоненты, конвейер, политика, ошибки).
3. `DATA_CONTRACTS_H7_3.md` (объекты и словари) +
   `VIRTUAL_POSITION_MODEL.md`/`POSITION_LIFECYCLE_MODEL.md`
   (почему такие поля и состояния).
4. `VIRTUAL_EXECUTION_AND_PRICE_MODEL.md` + `ACCOUNTING_AND_PNL_MODEL.md`
   (цена и учёт — критические разделы).
5. `RISK_CONTEXT_DATA_PROVIDER.md` + `IDEMPOTENCY_REPLAY_AND_RESET.md`
   + `AUDIT_AND_EVENT_MODEL.md` (границы данных/надёжности/аудита).
6. `PUBLIC_API_AND_DEPENDENCIES.md` + `DOWNSTREAM_INTEGRATION.md`
   (интерфейс и швы).
7. `OPEN_DECISIONS.md` → `OWNER_DECISION_MATRIX.md` (решения).
8. `IMPLEMENTATION_ROADMAP.md`, `SAFETY_AND_SECURITY_REVIEW.md`,
   `COMPATIBILITY_AND_PROTECTED_FILES.md`,
   `ARCHITECTURE_REVIEW_REPORT.md`, `CHANGE_REPORT.md`.

## 4. Статус и границы

* Вся архитектура — **[ПРЕДЛОЖЕНИЕ]** до утверждения владельцем;
  PD-1…PD-20 — PENDING_OWNER_DECISION (реализация не стартует).
* Изменённые файлы вне каталога H.7.3: **0** (см. CHANGE_REPORT §4);
  код/тесты/секреты: отсутствуют.
* Прецеденты [ФАКТ] ссылаются на код базы b5463a92 (файловые
  координаты приведены в тексте документов).
