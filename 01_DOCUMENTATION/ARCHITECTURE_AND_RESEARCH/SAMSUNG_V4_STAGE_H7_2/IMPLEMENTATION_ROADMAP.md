# SAMSUNG V4 — STAGE H.7.2 (РЕДАКЦИЯ H.7.2.4)
# IMPLEMENTATION_ROADMAP — ПЛАН РЕАЛИЗАЦИИ ПОСЛЕ ОТДЕЛЬНОГО ТЗ ВЛАДЕЛЬЦА

**Дата:** 2026-12-03 (редакция H.7.2.4 — предусловия (1) и (2)
выполнены: архитектурный пакет подготовлен, решения RQ-1…RQ-12 и V-5
ратифицированы владельцем (APPROVED); предусловие (3) — отдельное ТЗ
владельца на реализацию — СОХРАНЕНО, реализация автоматически не
запускается. Редакция H.7.2.3 — группа A матрицы тестов
дополнена каноническим порядком оценки: классы A/B переданного
RiskContext до развилки по signal_kind и до проверки наличия
RiskProfile; контрольные сценарии —
`H7_2_3_INTEGRATION_PATCH_MAP.md`; перечень — `CHANGE_REPORT.md`
§10. Редакция H.7.2.1 — обновлены предусловия,
матрица тестов и критерии приёмки под скорректированные контракты:
EXIT pass-through, опциональный контекст, строгое равенство F-1,
финальные/ERROR-исходы; перечень — `CHANGE_REPORT.md` §2).
**Статус:** [ПРЕДЛОЖЕНИЕ] — настоящий план
АКТИВИРУЕТСЯ только после (1) независимой проверки архитектурного
пакета, (2) ратификации владельцем решений RQ-1…RQ-12 и V-5 —
**ВЫПОЛНЕНО** (H.7.2.4, 2026-12-03: все RQ-1…RQ-12 APPROVED,
V-5 APPROVED — `OWNER_DECISIONS_RATIFICATION_H7_2_4.md`) и (3)
ОТДЕЛЬНОГО ТЗ владельца на реализацию H.7.2
(§«Финальное условие» ТЗ; прецедент конвейера H.6 [ФАКТ
IMPLEMENTATION_ROADMAP.md §1 H.6.2]). До отдельного ТЗ владельца
реализация кода ЗАПРЕЩЕНА (RESEARCH ONLY); данная документальная
стадия реализацию НЕ запускает.

---

## 1. Предусловия реализации

| № | Предусловие | Источник |
|---|---|---|
| 1 | Принят архитектурный пакет H.7.2; матрица `OWNER_DECISION_MATRIX.md` ратифицирована владельцем (RQ-1…RQ-12 — APPROVED, H.7.2.4) | настоящая поставка + владелец (H.7.2.4) |
| 2 | Утверждены: все шесть групп v1; пустой профиль запрещён; в production ≥1 включённая группа; отключение всех групп — только acceptance/test с фиксацией в аудите | RQ-2 APPROVED (H.7.2.4) |
| 3 | Утверждены контракт RiskContext (динамическая обязательность; identity/provenance глобально) и предикат свежести — строгое равенство F-1 | RQ-3/RQ-5 APPROVED (H.7.2.4) |
| 4 | Утверждено поведение EXIT без профиля и без контекста: integrity-only pass-through | RQ-1 APPROVED (H.7.2.4) |
| 5 | Правило смены профиля: только на границе RESET при пустом реестре идемпотентности эпохи; повторная установка той же политики — no-op | RQ-9 APPROVED (H.7.2.4) |
| 6 | Утверждена судьба реестра: ERROR — диагностический исход без слота; INDETERMINATE — финальный, занимает слот | RQ-6 APPROVED (H.7.2.4); FAIL_CLOSED §4 |
| 7 | База: H.7.1.1 принята; эталоны регрессий подтверждены (53/62/180/159+1sk/150/85) | TEST_RESULTS.md H.7.1.1 [ФАКТ] |

## 2. Состав реализации (после утверждения)

```
risk_gate/
    __init__.py      — публичный API + bootstrap + маркеры
    errors.py        — RiskGateError/Config/Input/State/Evaluation
    policy.py        — RiskProfile, RISK_CONSTRAINT_GROUPS, валидация
    context.py       — RiskContext, RISK_CONTEXT_SECTIONS, валидация
    verdict.py       — DC-6 RiskVerdict, VERDICT_STATUS_VALUES,
                       RISK_REASON_CODES, инварианты §2.3
                       DATA_CONTRACTS_H7_2
    journal.py       — RiskJournal (5 kind записей: verdict,
                       risk_gate_integrity_violation, reset,
                       reset_repeat, risk_gate_evaluation_error)
    gate.py          — RiskGate: конвейер check(), set_profile,
                       apply_reset, реестры, floor, snapshot
    tests/           — матрица групп A–F (§3)
```

Механические конвенции — прецеденты H.7.0/H.7.1 [ФАКТ]:
stdlib-only; frozen dataclass + deep-freeze + jsonable_copy;
canonical_sha256 identity с самоверификацией; закрытые словари;
AST-гейты; заголовочные маркеры ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF
/ NOT_TRADING_LOGIC / NOT_A_PROFITABLE_STRATEGY / READ_ONLY /
RESEARCH_ONLY / VIRTUAL_EXECUTION_ONLY в каждом файле.

## 3. Матрица тестов (план)

| Группа | Сценарии | Закрывает |
|---|---|---|
| **A. Протокол и маршрутизация** | check() только для ENTRY_SIGNAL/EXIT_SIGNAL; NO_SIGNAL/ERROR_SIGNAL → RiskGateInputError без записи; канонический порядок оценки: класс A (шаг 4) → класс B (шаг 5) → развилка по signal_kind (шаг 6) → наличие профиля для ENTRY (шаг 7) → оценка групп (шаг 8) — переданный RiskContext проходит A и B при любом signal_kind и при любом состоянии профиля; ENTRY при отсутствии профиля (после успешных A/B или при context=None) → BLOCKED/RISK_POLICY_ABSENT (финальный, регистрируется); ENTRY при отсутствии профиля и переданном чужом/несвежем контексте → ERROR/RISK_INTEGRITY_VIOLATION (audit-only, слот свободен); EXIT при отсутствии профиля → PERMITTED integrity-only pass-through (RQ-1 A — по утверждённому варианту); check(signal, context=None) легален (EXIT pass-through; ENTRY → INDETERMINATE при включённых группах); типовые ошибки входа; метка processing_timestamp (V-9=B) | §4/§5 ARCHITECTURE; §2 H7_2_3_CANONICAL_EVALUATION_PRECEDENCE; контрольные сценарии 1–12 — H7_2_3_INTEGRATION_PATCH_MAP; RQ-1/RQ-3; FAIL_CLOSED §3.1 |
| **B. Группы ограничений** | для каждой утверждённой группы: сработал лимит (BLOCKED/RISK_LIMIT_EXCEEDED, triggered_constraints {group_code, observed, limit}); не сработал (PERMITTED); данных нет (INDETERMINATE/RISK_STATE_UNAVAILABLE, not_evaluated_groups); отключённая/отсутствующая группа (not_applicable); канонический порядок оценки; строгая валидация профиля (NaN/Infinity/типы/неизвестная группа/ПУСТОЙ constraints → ConfigError) | RQ-2; RISK_POLICY_MODEL §3–§4 |
| **C. EXIT-семантика** | EXIT игнорирует лимиты входа (группы в not_applicable_groups = все шесть); EXIT без профиля и без контекста → PERMITTED (evaluation_complete=True, risk_policy_*/risk_context_sha256=None — без фиктивных хешей); EXIT с валидным контекстом → PERMITTED; EXIT с чужим/несвежим (F-1: строгое равенство) контекстом → ERROR-исход RISK_INTEGRITY_VIOLATION (не занимает реестр); EXIT не содержит полей команды (нет цены/количества); EXIT никогда BLOCKED/INDETERMINATE | §6 ARCHITECTURE; §3/§5 ТЗ H.7.2.1 |
| **D. Детерминизм и identity** | одинаковые (сигнал, профиль, контекст) → бит-в-бит вердикт и verdict_sha256; самоверификация хешей профиля/контекста/вердикта (fail-closed подмена); инвариант PERMITTED ⇔ evaluation_complete=True; инварианты EXIT §2.3.11–13 DC-6; replay: повторный прогон по тем же данным → те же вердикты и digest журнала | N-23; §7 ТЗ; §3.3 ТЗ H.7.2.1 |
| **E. Идемпотентность/RESET/изоляция** | повтор signal_sha256 с финальным вердиктом → RiskGateStateError без второй записи kind=verdict; ERROR-исход НЕ занимает реестр: после исправления контекста повтор даёт ровно один финальный вердикт (журнал: несколько integrity-диагностик + один verdict); INDETERMINATE регистрируется (повтор запрещён даже после доставки данных); смена профиля при непустом реестре эпохи → StateError (RQ-9); RESET: очистка реестра rid, floor, audit-записи reset/reset_repeat, журнал не очищается, другие экземпляры не затронуты; запись старой эпохи → StateError; кросс-экземплярные одинаковые сигналы не конфликтуют | S-1/S-3/S-5/S-6; §7 ТЗ H.7.2.1; FAIL_CLOSED §4–§5 |
| **F. AST-безопасность** | запрет I/O/сети/файлов (open/os/socket/subprocess/…); запрет datetime/now/time.time/random/secrets; запрет потоков/asyncio; запрет импортов virtual_position/virtual_execution/audit_ledger; отсутствие упоминаний risk_gate в принятых пакетах; запрет брокерских/торговых вычислений; маркеры NOT_TRADING_LOGIC | §12 ТЗ; S-7/S-9/S-12 |

Объём и нумерация тестов уточняются в ТЗ реализации (прецедент
53 теста H.7.1).

## 4. Критерии приёмки реализации

1. Все группы A–F зелёные на Python 3.12.16 и 3.13.5 (эталонные
   версии H.7.1 [ФАКТ]).
2. Регрессии без изменений: `signal_interpretation/tests` = 53;
   `decision_stream/tests` = 62; `decision_engine/tests` = 180;
   H.2 = 159 passed + 1 skipped; H.3 = 150; H.5 = 85.
3. SHA-256 защищённых каталогов (candidate/, H.2, H.3,
   runtime_orchestration/, decision_engine/, decision_stream/,
   signal_interpretation/, документация H.6/H.7.0/H.7.1) неизменен
   до/после (прецедент PREVIOUS_STAGES_IMMUTABILITY_REPORT).
4. Инварианты DC-6: allowed=True ⇔ PERMITTED и
   PERMITTED ⇒ evaluation_complete=True; EXIT-исходы ⊆
   {PERMITTED, ERROR}; fail-closed
   профиля/контекста подтверждён тестами; вердикты — только через
   RiskJournal (append-only; не более одной kind=verdict записи на
   signal_sha256 в пределах (rid, эпоха)).
5. ZIP-поставка в чат (код + тесты + документы стадии + manifest);
   GitHub/commit/push не выполняются.

## 5. Риски реализации и их закрытие

| Риск | Закрытие |
|---|---|
| правила риска — домен владельца; исполнитель не изобретает | лимиты ТОЛЬКО из RiskProfile; тест B не содержит «магических» значений кроме fixture-данных владельца; AST-гейт |
| контекстные данные отсутствуют до H.7.3 | регистр RQ-12; режимы (a)/(b) владельца; тесты на fixture-контексты |
| дрейф политики | risk_policy_version + risk_policy_sha256 в каждом вердикте (R-22) |
| расползание в торговую логику | группы F AST-гейтов; маркеры; §12 ТЗ |
| расхождение digest'ов журналов | RiskJournal digest() API для будущего Audit Ledger (DC-9); сверка — домен H.7.4 |

## 6. Оценка объёма (проектная)

| Артефакт | Оценка |
|---|---|
| код ядра (6 модулей) | сопоставимо с H.7.1 (≈1.2 тыс. строк с заголовками/докстрингами) |
| тесты A–F | 55–70 тестов (больше H.7.1 из-за матрицы групп B) |
| документы стадии | README, IMPLEMENTATION_REPORT, TEST_RESULTS, PREVIOUS_STAGES_IMMUTABILITY_REPORT, TEST_RUN_INSTRUCTIONS, SHA256_MANIFEST, CHANGE_REPORT (прецедент H.7.1) |

## 7. Что НЕ входит в реализацию H.7.2 (повтор §12/§13 ТЗ)

Реализация Risk Gate НЕ включает: виртуальные позиции (H.7.3),
ордера/исполнение (H.7.5), Audit Ledger (H.7.4), поставщика
контекста (RQ-4(b) — если владелец его закажет), календарные
лимиты (без решения RQ-5-варианта), любые численные лимиты.
