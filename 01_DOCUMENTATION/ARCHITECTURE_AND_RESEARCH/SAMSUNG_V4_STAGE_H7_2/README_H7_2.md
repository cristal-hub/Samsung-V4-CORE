# SAMSUNG V4 — STAGE H.7.2 (РЕДАКЦИЯ H.7.2.4)
# README — RISK GATE: ARCHITECTURE & CONTRACTS PACKAGE (RESEARCH ONLY)

**Дата:** 2026-12-03 (редакция H.7.2.4 — Owner Decisions Ratification &
Documentation Alignment: владелец ПРЯМО подтвердил принятие
предложенных технических рекомендаций на 100% — все решения
RQ-1…RQ-12 и над-решение V-5 переведены в **APPROVED**; протокол —
`OWNER_DECISIONS_RATIFICATION_H7_2_4.md`; перечень изменений —
`CHANGE_REPORT.md` §H.7.2.4. risk_gate/ НЕ реализован — реализация
только по отдельному ТЗ владельца. Редакция H.7.2.3 — канонический порядок оценки
Risk Gate: переданный RiskContext проходит класс A (структурная
валидация) и класс B (привязка/свежесть) ДО развилки по signal_kind
и ДО проверки наличия RiskProfile; отсутствие профиля не обходит
проверку целостности переданного контекста; нормативный документ —
`H7_2_3_CANONICAL_EVALUATION_PRECEDENCE.md`, перечень изменений —
`CHANGE_REPORT.md` §10. Редакция H.7.2.1 — адресная корректировка
архитектурного пакета H.7.2: устранены внутренние противоречия
EXIT-семантики/свежести RiskContext/идемпотентности, добавлена
матрица решений владельца RQ-1…RQ-12; полный перечень изменений —
`CHANGE_REPORT.md` §2).
**Стадия:** H.7.2 — Risk Gate — Architecture & Contracts Package
(текущая редакция H.7.2.4 — Owner Decisions Ratification,
DOCUMENTATION ONLY / RESEARCH ONLY; предшественники — H.7.2.1/2/3).
**Тип стадии:** RESEARCH ONLY / ARCHITECTURE ONLY. Реализация кода
запрещена. В поставке — ТОЛЬКО документы (ноль файлов кода, ноль
тестов).
**Архитектурная основа (проверена по фактическому коду, [ФАКТ]):**
принятые H.6.2 + H.6.2.1 (`DATA_CONTRACTS.md` §7–§8, §12;
`DOWNSTREAM_ARCHITECTURE.md` §4.3 [N-7]; `SAFETY_AND_STATE_MODEL.md`
S-1…S-12; `IMPLEMENTATION_ROADMAP.md` H.7.2;
`OWNER_DECISIONS_H6_2_1.md`), принятая стадия H.7.0 Decision Stream
Reader (пакет `decision_stream/`, DC-1/DC-2/DC-3/DC-4, включая
коррекции H.7.0.1) и принятая стадия H.7.1 Signal Interpreter
(пакет `signal_interpretation/`, DC-5, включая целевую коррекцию
H.7.1.1 — инвариант Q-7).
**База поставки:** состояние репозитория Samsung-V4-CORE после
принятия поставки H.7.1.1 (эталон регрессий: H.7.1 = 53 passed,
H.7.0 = 62 passed, H.6 = 180 passed, H.2 = 159 passed + 1 skipped,
H.3 = 150 passed, H.5 = 85 passed; Python 3.12.16 и 3.13.5 —
[ФАКТ] TEST_RESULTS.md H.7.1.1). SHA-256 снимок защищённых файлов
до/после подготовки пакета — `COMPATIBILITY_AND_PROTECTED_FILES.md`
и `CHANGE_REPORT.md` (481 файл, 0 изменений).

## 0. Решения владельца (ОБЯЗАТЕЛЬНЫЕ, H.6.2.1, финальные —
переоткрывать запрещено)

| Решение | Выбор | Смысл | Отражение в архитектуре H.7.2 |
| --- | --- | --- | --- |
| **V-11** | **ACCEPT** | Имена компонентов/пакетов и Signal Dictionary утверждены | пакет и компонент — `risk_gate/` / `RiskGate` (дословно утверждённое имя); вход — DC-5 `SignalRecord` с закрытым словарём `signal_kind` без изменений |
| **V-12** | **A** | DECISION_ERROR фиксируется в Audit; автоматическая приостановка downstream не вводится | `ERROR_SIGNAL` не маршрутизируется в `check()` (протокол: Risk Gate для него не вызывается — матрица SAFETY_AND_STATE_MODEL.md §5 H.6.2); собственной приостановки Risk Gate не вводит; семантика DecisionStateError H.6/H.7.0 не изменяется |
| **V-9** | **B** | event time и processing timestamp — отдельные не-identity поля | `verdict_sha256`/`risk_policy_sha256`/`risk_context_sha256` не содержат системного времени; `processing_timestamp` — только не-identity поле записи Risk Journal (значение владельца или None; Risk Gate не обращается к часам) |
| **V-8** | **A** | Reader — отдельный самостоятельный package | Risk Gate потребляет ТОЛЬКО публичные DC-5 (из `signal_interpretation/`) и DC-2 (из `decision_stream/`); приватные поля принятых компонентов не используются |

Решение **V-5** (состав правил риска и fail-closed умолчание) —
**APPROVED** (ратифицировано владельцем 2026-12-03, H.7.2.4;
каноническая позиция — `OWNER_DECISIONS_RATIFICATION_H7_2_4.md` §4).
Вопросы RQ-1…RQ-12 также ратифицированы владельцем (все — APPROVED;
матрица — `OWNER_DECISION_MATRIX.md`, редакция H.7.2.4; исторический
анализ — `OPEN_DECISIONS.md`). Открытых вопросов RQ-* не осталось;
реализация кода — только по отдельному ТЗ владельца.

## 1. Назначение Risk Gate

`risk_gate/` — инфраструктурный слой контроля ограничений риска,
расположенный **после** H.7.0 Decision Stream Reader и H.7.1 Signal
Interpreter и **перед** будущим H.7.3 Virtual Position Manager.

Основной вход — публичный **DC-5 SignalRecord** из H.7.1. Назначение —
проверить, допускается ли дальнейшая передача ENTRY-кандидата в
следующий инфраструктурный слой с точки зрения заранее заданных
(явно заданных владельцем) ограничений риска, и выдать объяснимый,
детерминированный, аудируемый результат — **DC-6 RiskVerdict**.

Главные принципы (ТЗ H.7.2 §1/§3/§12):

1. Risk Gate **не создаёт торговые сигналы** и не изменяет решения
   Decision Engine.
2. Risk Gate **не придумывает и не оптимизирует торговую стратегию**:
   все численные пороги — явные данные владельца в `RiskProfile`;
   в архитектуре нет значений по умолчанию, незаметно разрешающих
   рискованные действия.
3. Успешная проверка кандидата (PERMITTED — для любого signal_kind)
   означает ТОЛЬКО: «кандидат прошёл применимые проверки Risk Gate и
   может быть передан следующему инфраструктурному слою» (§2 ТЗ
   H.7.2.1). Это НЕ означает, что позиция создана, сделка исполнена,
   рассчитан размер позиции или разрешена отправка ордера брокеру;
   PERMITTED для EXIT — НЕ команда закрытия позиции и НЕ ордер.
4. Риск-контроль новых входов не препятствует управлению уже
   открытой виртуальной позицией (EXIT pass-through — §5.2 ТЗ;
   `ARCHITECTURE_H7_2.md` §6; EXIT не блокируется отсутствием
   профиля/контекста — RQ-1 A, APPROVED).
5. Fail-closed: неопределимость обязательной проверки — отказ
   разрешения входа; отсутствие данных не считается нулевым риском;
   отказ по лимиту не смешивается с технической ошибкой.
6. READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
   NO LIVE ORDERS / NO REAL MONEY. I/O, сеть, файловые операции,
   системное время, случайность, потоки в ядре Risk Gate
   отсутствуют (группа F AST-гейтов — `IMPLEMENTATION_ROADMAP.md`).

## 2. Состав поставки (только документы)

```
01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_2/
    README_H7_2.md                        — этот файл: обзор, решения владельца, границы
    ARCHITECTURE_H7_2.md                  — архитектура слоя: место в конвейере, конвейер проверки, семантика ENTRY/EXIT/NO/ERROR
    DATA_CONTRACTS_H7_2.md                — контракты DC-6 RiskVerdict, RiskProfile, RiskContext, Risk Journal (identity-поля, валидация, родословная)
    RISK_POLICY_MODEL.md                  — модель политики риска: реестр групп ограничений, строгая валидация, версионирование, запрет умолчаний
    RISK_CONTEXT_MODEL.md                 — модель контекста риска: поля, источники, обоснование, свежесть/происхождение, регистр зависимостей
    FAIL_CLOSED_AND_STATE_MODEL.md        — таксономия отказов (BLOCKED/INDETERMINATE/ERROR), матрица применимости, состояние слоя, идемпотентность, RESET
    PUBLIC_API_AND_DEPENDENCIES.md        — публичный API risk_gate/, иерархия ошибок, направления зависимостей, AST-гейты
    DOWNSTREAM_INTEGRATION_H7_3.md        — граница с будущим Virtual Position Manager, исключение циклических зависимостей
    OPEN_DECISIONS.md                     — RQ-1…RQ-12: варианты, плюсы/минусы, рекомендации, что решает владелец
    OWNER_DECISION_MATRIX.md              — единая матрица решений владельца RQ-1…RQ-12 (редакция H.7.2.4: все решения APPROVED, поля решений заполнены)
    OWNER_DECISIONS_RATIFICATION_H7_2_4.md— (новое в H.7.2.4) протокол ратификации: RQ-1…RQ-12 APPROVED, V-5 APPROVED, границы документальной стадии
    IMPLEMENTATION_ROADMAP.md             — план последующей реализации: группы тестов A–F, критерии приёмки, регрессии
    SAFETY_AND_SECURITY_REVIEW.md         — обзор безопасности: запрещённая функциональность, защитные маркеры, аудит
    COMPATIBILITY_AND_PROTECTED_FILES.md  — защищённые компоненты, совместимость с принятыми стадиями, сверка SHA-256 до/после
    ARCHITECTURE_REVIEW_REPORT.md         — отчёт архитектурного аудита: проверенные API [ФАКТ], согласованность, обнаруженные расхождения
    CHANGE_REPORT.md                      — перечень созданного/изменённого (только документы), протокол проверок поставки
    SHA256_MANIFEST.txt                   — контрольные суммы файлов поставки
    H7_2_3_CANONICAL_EVALUATION_PRECEDENCE.md — (новое в H.7.2.3) нормативный канонический порядок оценки Risk Gate и перечень синхронизированных документов
    H7_2_3_CHANGE_REPORT.md               — (новое в H.7.2.3) отчёт редакции H.7.2.3: противоречие порядка, каноническое решение, объём синхронизации
    H7_2_3_INTEGRATION_PATCH_MAP.md       — (новое в H.7.2.3) карта синхронизации и контрольные сценарии будущих тестов реализации
    SHA256_MANIFEST_H7_2_3.txt            — (новое в H.7.2.3) контрольные суммы документов редакции H.7.2.3
```

Код, тесты, конфигурации и любые файлы вне указанного каталога в
поставку НЕ входят и НЕ изменяются (§16 ТЗ; проверка —
`COMPATIBILITY_AND_PROTECTED_FILES.md`, `CHANGE_REPORT.md` §4).

## 3. Контракты уровня архитектуры (имена — едины во всех документах)

| Объект | Роль | Статус |
| --- | --- | --- |
| **DC-6 `RiskVerdict`** | выходной контракт проверки (frozen dataclass + `as_dict()`; identity `verdict_sha256`; правила None-ности risk_policy_*/risk_context_sha256 и поле signal_kind — редакция H.7.2.1) | [УТВЕРЖДЕНО ВЛАДЕЛЬЦЕМ — H.7.2.4] — развитие §8 `DATA_CONTRACTS.md` H.6.2; состав утверждён владельцем (реализация — отдельное ТЗ) |
| **`RiskProfile`** | неизменяемая политика риска владельца (identity `risk_policy_sha256`) | [УТВЕРЖДЕНО ВЛАДЕЛЬЦЕМ — H.7.2.4; V-5 APPROVED] |
| **`RiskContext`** | внешний контекст риска, передаваемый в Risk Gate извне (identity `risk_context_sha256`) | [УТВЕРЖДЕНО ВЛАДЕЛЬЦЕМ — H.7.2.4] |
| **`RiskJournal`** | append-only журнал проверок (kind: verdict/risk_gate_integrity_violation/reset/reset_repeat/risk_gate_evaluation_error) | [УТВЕРЖДЕНО ВЛАДЕЛЬЦЕМ — H.7.2.4] |
| **`RiskGate`** | компонент-класс пакета `risk_gate/` | имя пакета `risk_gate/` и компонента `RiskGate` УТВЕРЖДЕНЫ (V-11=ACCEPT, H.6.2.1); программный компонент ЕЩЁ НЕ РЕАЛИЗОВАН (`risk_gate/` отсутствует в репозитории); структура реализации — предмет утверждённой архитектуры (`ARCHITECTURE_H7_2.md`) и ОТДЕЛЬНОГО implementation SOW владельца |
| Ошибки | `RiskGateError` / `RiskGateConfigError` / `RiskGateInputError` / `RiskGateStateError` / `RiskGateEvaluationError` | [УТВЕРЖДЕНО ВЛАДЕЛЬЦЕМ — H.7.2.4] — зеркало P-23 |
| Статус вердикта | `PERMITTED` / `BLOCKED` / `INDETERMINATE` / `ERROR` — закрытый словарь | [УТВЕРЖДЕНО ВЛАДЕЛЬЦЕМ — H.7.2.4] |
| Причины | закрытый словарь `RISK_REASON_CODES`: `RISK_ALLOWED`, `RISK_POLICY_ABSENT`, `RISK_POLICY_DENIED` (резерв v1), `RISK_LIMIT_EXCEEDED`, `RISK_STATE_UNAVAILABLE`, `RISK_INTEGRITY_VIOLATION`, `RISK_INTERNAL_ERROR` | [УТВЕРЖДЕНО ВЛАДЕЛЬЦЕМ — H.7.2.4] — расширение начального набора DC-6 (V-5 APPROVED) |
| Группы ограничений | закрытый реестр v1: `MAX_ACTIVE_POSITIONS`, `MAX_POSITIONS_PER_INSTRUMENT`, `MAX_INSTRUMENT_EXPOSURE`, `MAX_TOTAL_EXPOSURE`, `MIN_PERIOD_PNL`, `MAX_CONSECUTIVE_LOSSES` | [УТВЕРЖДЕНО ВЛАДЕЛЬЦЕМ — H.7.2.4] — активный состав v1 выбирает владелец в RiskProfile (RQ-2 APPROVED) |
| Разделы RiskContext | закрытый реестр v1: `PORTFOLIO_POSITIONS`, `INSTRUMENT_EXPOSURE`, `TOTAL_EXPOSURE`, `CUMULATIVE_RESULT`, `CONSECUTIVE_LOSSES` | [УТВЕРЖДЕНО ВЛАДЕЛЬЦЕМ — H.7.2.4] — динамическая обязательность (RQ-3 APPROVED) |

## 4. Ключевые архитектурные факты, определяющие проект

1. **H.7.3 ещё не существует** [ФАКТ — в репозитории нет
   `virtual_position/`]: состояние виртуального портфеля, экспозиции
   и счётчиков убытков в системе НЕ содержится. Risk Gate не имеет
   права ни обращаться к будущему слою, ни имитировать данные —
   вся портфельная статистика поступает ТОЛЬКО через внешний
   `RiskContext`; ограничения, требующие этих данных, до появления
   H.7.3 являются зависимостями (реестр —
   `RISK_CONTEXT_MODEL.md` §6; вопрос RQ-12).
2. **Матрица состояний H.6.2** (`SAFETY_AND_STATE_MODEL.md` §5,
   [ФАКТ документа]): Risk Gate вызывается ТОЛЬКО для элементов,
   интерпретированных как `ENTRY_SIGNAL`/`EXIT_SIGNAL`;
   NO_DECISION/ENTRY_REJECTED/EXIT_REJECTED (→ `NO_SIGNAL`) и
   DECISION_ERROR (→ `ERROR_SIGNAL`, V-12=A) в Risk Gate не
   направляются. Протокол `check()` закрепляет это структурно.
3. **Ключ идемпотентности DC-6 — `signal_sha256`** [ФАКТ —
   DATA_CONTRACTS.md §12: «DC-6 | Risk → Position | signal_sha256»];
   изоляция по `runtime_instance_id` и текущей эпохе; RESET очищает
   счётчики/реестры экземпляра, append-only аудит сохраняется.
4. **V-9=B**: контекст не содержит системного времени; устаревание
   определяется сравнением версий состояния (поток/версия состояния),
   а не часами (`RISK_CONTEXT_MODEL.md` §5; вопрос RQ-5).
5. **Прецедент ключевых механизмов** [ФАКТ]: deep-freeze и
   `canonical_sha256` — H.2 `validators/` (canonical.py:75-93;
   immutability.py:161-177); fail-closed конструирование identity с
   самоверификацией хеша — DC-5 `SignalRecord`
   (signal_interpretation/model.py); append-only журнал с
   record_sha256/digest() — `SignalJournal`
   (signal_interpretation/journal.py); реестр идемпотентности +
   floor эпохи + DC-2 reset no-op — `SignalInterpreter`
   (signal_interpretation/interpreter.py).

## 5. Что поставка НЕ содержит

* исходного кода, тестов, конфигураций;
* численных значений лимитов (все пороги — данные владельца);
* торговых правил, индикаторов, sizing, цен, направлений;
* виртуальных позиций, ордеров, исполнения, брокерских операций;
* изменений любых принятых компонентов и их документации;
* утверждений о выполненной реализации — `risk_gate/` не создан;
  реализация — отдельное ТЗ владельца (RESEARCH ONLY).

## 6. Как читать пакет

1. Обзор и границы — этот файл.
2. Архитектура и семантика сигналов — `ARCHITECTURE_H7_2.md`;
   канонический порядок оценки конвейера (нормативный при
   расхождении старых формулировок) —
   `H7_2_3_CANONICAL_EVALUATION_PRECEDENCE.md`.
3. Контракты (поля/типы/валидация) — `DATA_CONTRACTS_H7_2.md`;
   детализация политики — `RISK_POLICY_MODEL.md`; детализация
   контекста — `RISK_CONTEXT_MODEL.md`.
4. Поведение при отказах и состояние —
   `FAIL_CLOSED_AND_STATE_MODEL.md`; API —
   `PUBLIC_API_AND_DEPENDENCIES.md`.
5. Граница с H.7.3 — `DOWNSTREAM_INTEGRATION_H7_3.md`.
6. Решения владельца — `OPEN_DECISIONS.md` + `OWNER_DECISION_MATRIX.md`
   (редакция H.7.2.4: решения ратифицированы — APPROVED); план
   реализации — `IMPLEMENTATION_ROADMAP.md`.
7. Проверки поставки — `ARCHITECTURE_REVIEW_REPORT.md`,
   `SAFETY_AND_SECURITY_REVIEW.md`,
   `COMPATIBILITY_AND_PROTECTED_FILES.md`, `CHANGE_REPORT.md`,
   `SHA256_MANIFEST.txt`.

Все имена, статусы, коды причин и группы ограничений употребляются во
всех документах пакета дословно одинаково (сверка —
`ARCHITECTURE_REVIEW_REPORT.md` §3).
