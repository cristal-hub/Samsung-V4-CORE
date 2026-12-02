# SAMSUNG V4 — STAGE H.7.2
# IMPLEMENTATION_ROADMAP — ПЛАН РЕАЛИЗАЦИИ ПОСЛЕ УТВЕРЖДЕНИЯ (ПРЕДЛОЖЕНИЕ)

**Дата:** 2026-12-02. **Статус:** [ПРЕДЛОЖЕНИЕ] — настоящий план
АКТИВИРУЕТСЯ только после (1) независимой проверки архитектурного
пакета, (2) утверждения владельцем решений `OPEN_DECISIONS.md`
(RQ-1…RQ-12; V-5) и (3) отдельного ТЗ владельца на реализацию H.7.2
(§«Финальное условие» ТЗ; прецедент конвейера H.6 [ФАКТ
IMPLEMENTATION_ROADMAP.md §1 H.6.2]). До того момента реализация
кода ЗАПРЕЩЕНА (RESEARCH ONLY).

---

## 1. Предусловия реализации

| № | Предусловие | Источник |
|---|---|---|
| 1 | Приняты архитектурный пакет H.7.2 и решения RQ-1…RQ-12 | настоящая поставка + владелец |
| 2 | Зафиксирован активный состав групп v1 и правило обязательного набора | RQ-2 |
| 3 | Зафиксирован контракт RiskContext и предикат свежести | RQ-3/RQ-5 |
| 4 | Зафиксировано поведение EXIT без профиля | RQ-1 |
| 5 | Правило смены профиля (граница эпохи или свободная) | RQ-9 |
| 6 | База: H.7.1.1 принята; эталоны регрессий подтверждены (53/62/180/159+1sk/150/85) | TEST_RESULTS.md H.7.1.1 [ФАКТ] |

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
    journal.py       — RiskJournal (4 kind записей)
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
| **A. Протокол и маршрутизация** | check() только для ENTRY_SIGNAL/EXIT_SIGNAL; NO_SIGNAL/ERROR_SIGNAL → RiskGateInputError без записи; профиль отсутствует → BLOCKED/RISK_POLICY_ABSENT (ENTRY) и вариант RQ-1 (EXIT); типовые ошибки входа; метка processing_timestamp (V-9=B) | §5 ARCHITECTURE; RQ-1 |
| **B. Группы ограничений** | для каждой утверждённой группы: сработал лимит (BLOCKED/RISK_LIMIT_EXCEEDED, triggered_constraints {group_code, observed, limit}); не сработал (PERMITTED); данных нет (INDETERMINATE/RISK_STATE_UNAVAILABLE, not_evaluated_groups); отключённая группа (not_applicable); канонический порядок оценки; строгая валидация профиля (NaN/Infinity/типы/неизвестная группа → ConfigError) | RQ-2; RISK_POLICY_MODEL §3–§4 |
| **C. EXIT-семантика** | EXIT игнорирует лимиты входа (группы в not_applicable_groups); EXIT при валидном контексте → PERMITTED; EXIT при чужом/устаревшем контексте → ERROR/RISK_INTEGRITY_VIOLATION; EXIT не содержит полей команды (нет цены/количества) | §6 ARCHITECTURE; §5.2 ТЗ |
| **D. Детерминизм и identity** | одинаковые (сигнал, профиль, контекст) → бит-в-бит вердикт и verdict_sha256; самоверификация хешей профиля/контекста/вердикта (fail-closed подмена); replay: повторный прогон по тем же данным → те же вердикты и digest журнала | N-23; §7 ТЗ |
| **E. Идемпотентность/RESET/изоляция** | повтор signal_sha256 → RiskGateStateError без второй записи; RESET: очистка реестра rid, floor, audit-записи reset/reset_repeat, журнал не очищается, другие экземпляры не затронуты; запись старой эпохи → StateError; кросс-экземплярные одинаковые сигналы не конфликтуют | S-1/S-3/S-5/S-6; §5 FAIL_CLOSED |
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
4. Инвариант DC-6: allowed=True ⇔ PERMITTED; fail-closed
   профиля/контекста подтверждён тестами; вердикты — только через
   RiskJournal (append-only).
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
