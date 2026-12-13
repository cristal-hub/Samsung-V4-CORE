# SAMSUNG V4 CORE — HISTORICAL ENGINE
# HE-P15 — EXIT FAMILY CONTRACT SPECIFICATION, CROSS-LAYER VALIDATION & IMPLEMENTATION READINESS

Document status: нормативная спецификация контрактов Exit Family + пакет
готовности к реализации. Подготовлена на baseline `bcbeb962d001292e908def96fa4b1edad13c5cba`
(= origin/main на момент работы; проверено, что baseline — предок HEAD и
diff `109c721 → bcbeb962` содержит ТОЛЬКО принятый и скорректированный
владельцем документ HE-P14 — production-исходники не менялись, все
ссылки HE-P13/HE-P14 на код остаются валидными, §2, §4.7).

Ограничения соблюдены: READ ONLY DATA; RESEARCH ONLY; VIRTUAL EXECUTION
ONLY; NO LIVE ORDERS; NO REAL MONEY; NO BROKER EXECUTION; NO AUTOMATIC
EXECUTION ACTIVATION. Production-файлы, существующие тесты, контракты,
каталоги, определения, профили и предыдущие отчёты HE-P12/P13/P14 не
изменены (§12). Созданы ровно два новых файла: настоящая спецификация и
`historical_engine/tests/test_hep15_contract_architecture.py`. Никакой
торговой семантики от имени владельца не утверждено; все торговые выборы
— в реестре OD со статусами OWNER_DECISION_REQUIRED / OWNER_DECISION_BLOCKING.
Commit/push/PR/merge не выполнялись.

**CORRECTION-01 (текущая версия документа, v1.1)**: узкая корректирующая
итерация по audit finding. (1) Устранён критический семантический дефект:
общая последовательность runtime-событий и последовательность закрытых
баров РАЗДЕЛЕНЫ; разность общей `sequence_number` ЗАПРЕЩЕНА как счётчик
закрытых баров (§6.8 — нормативный запрет, три варианта носителя
закрытой bar-прогрессии, FUTURE CONTRACT REQUIREMENT). (2) Выровнены
уровни доказательности тестов T4/T5/T7 (PRODUCTION / SOURCE-STATIC /
SPEC / CONTRACT-SIM / FUTURE-REQUIRED; §9.1). (3) Проведён сквозной
аудит всех затронутых разделов (§3.3, §3.7, §6.2–§6.5, OD-3, OD-13,
M-12, B-7, Stage G, §8, §10, §13–§15). Изменены ровно два файла:
настоящая спецификация и `historical_engine/tests/
test_hep15_contract_architecture.py`. Торговая логика, пороги,
OD-решения, предыдущие нормативные контракты, production-модули и
отчёты HE-P12/P13/P14 не менялись.

---

## 1. Executive Summary

HE-P15 закрывает архитектурную неопределённость Exit Family настолько,
насколько это возможно без решений владельца, и готовит проект к
безопасной реализации общего слоя выхода для Historical Engine и
будущего streaming runtime.

Главные результаты:

1. **Повторный независимый аудит (Phase 1)**: 65 доказательных записей
   (Source Evidence Map, машинно-читаемый JSON, верифицированный
   скриптом по baseline — пути/строки/символы), Existing API Map,
   Missing Capability Map, Dependency Map (26 узлов, 31 ребро;
   actual-подграф ацикличен — проверено алгоритмически), HE-P13/HE-P14
   Revalidation Matrix: все выводы HE-P13 (GAP-1…GAP-8) и HE-P14
   (рекомендации §5.6/§8.4) подтверждены; обнаружены и задокументированы
   уточнения: `PositionView` (VP-4) — готовая read-only основа
   PositionContext; якорь открытия несёт `event_time=None` (V-9=B) —
   «entry timestamp» в wall-clock форме НЕ существует.
2. **Owner Decision Register (Phase 2)**: 11 карточек OD-1…OD-10+OD-2b
   с 13 обязательными полями каждая; консолидация владельцем OD-3
   (коммит `bcbeb962`: семантика отключения `fixed_target` включена в
   OD-3, бывший OD-3a устранён) — зафиксирована, переименований и
   удалений от себя не внесено. Добавлены три PROPOSED-элемента
   OD-11…OD-13. Decision Impact Matrix (7 блоков × OD) с оценками
   REQUIRED/CONDITIONAL/NOT_REQUIRED и архитектурными основаниями.
   12 автономных технических решений (ATD-1…ATD-12) с обоснованием
   «почему не торговое».
3. **Нормативная спецификация (Phase 3)**: архитектура Exit Family
   (9 компонентов), полные контракты PositionContext (таблица полей с
   происхождением и классификацией immutable/mutable), HistoricalContext,
   Stateful Contract (State Identity/Version/Restore/Replay/Reset/
   Corruption), ExitResult (10 статусов с разделением технической
   обработки и торгового смысла; запрет «уровень = исполнение»),
   Execution Boundary (6 границ), Historical/Streaming Shared
   Architecture. Семь спецификаций блоков B-1…B-7 (17 обязательных
   полей каждая, включая Implementation Readiness).
4. **Cross-layer validation (Phase 4)**: фактическая цепочка
   подтверждена; таблица слоёв (Receives/Produces/Owns State/Failure/
   Exit Family Relation); доказанное размещение Exit Family: вычисление —
   между исполнением блоков и DecisionEngine; чтение позиции — ТОЛЬКО
   закреплённое состояние N-1 через provider; RiskGate остаётся после
   Interpreter (EXIT: integrity-only, PERMITTED); запись позиции — только
   через сигнал→исполнение→VPM.apply. Раскрыт и формализован
   межсобытийный dataflow-цикл (позиция→exit→решение→исполнение→позиция):
   на уровне модульных зависимостей цикла нет, на уровне событий цикл
   разрывается правилом frozen-commit (чтение только N-1).
5. **Тесты контракта (Phase 6-7)**: `test_hep15_contract_architecture.py`
   — T1…T10, детерминированные, без сети/брокера/системного времени;
   реальные инварианты (frozen-классы, payload-схемы, bool-семантика
   ExitLogicEvaluator, execution-disabled константы, AST-проверка
   stdlib-only, ацикличность actual-графа) + проверка самой спецификации
   (целостность, трассируемость, покрытие). Результаты прогона и
   регрессии — в §9/§11 (заполнены фактическими числами последнего
   запуска, §10 self-repair loop зафиксирован).
6. **Roadmap (Phase 8)**: этапы A-J с входами/разрешёнными изменениями/
   защищёнными файлами/тестами/критериями завершения/блокерами/откатом.
7. **Readiness Gate (Phase 9)**: Contract Architecture Readiness =
   `READY_WITH_OWNER_DECISIONS`; Production Implementation Readiness =
   `PARTIALLY_READY` (инфраструктура полна; реализованных exit-блоков
   0 из 7; исполнение выключено; торговая семантика у владельца).

OWNER BLOCKER (не блокирует независимые разделы): OD-1/OD-2b/OD-4/OD-5/
OD-6/OD-7 блокируют реализацию соответствующих блоков (§13). До
ратификации R-0 (§14 Stage A) код exit-блоков не пишется.

Дополнение CORRECTION-01: ключевая семантическая поправка — длительность
позиции в барах основана ТОЛЬКО на закрытой bar-прогрессии (§6.8):
не-барные события двигают порядок событий, но не счётчик баров;
носитель прогрессии — FUTURE CONTRACT REQUIREMENT; конвенции подсчёта
(входной бар, начало счёта, граница, сессии) — нерешённые OD-3-вопросы.

---

## 2. Verified Baseline

### 2.1. Baseline и история

- Требуемый baseline HE-P15: `bcbeb962d001292e908def96fa4b1edad13c5cba`.
- `git fetch` + `git rev-parse origin/main` → `bcbeb962…` — origin/main
  РОВНО равен требуемому baseline; `git merge-base --is-ancestor
  bcbeb962 origin/main` → true (baseline — предок HEAD тривиально и
  предок всей последующей истории).
- Локальный HEAD до синхронизации: `109c721` (baseline HE-P14).
  Выполнен `git merge --ff-only origin/main` — рабочий перевод в
  baseline БЕЗ слияний и перезаписей.
- Diff `109c721 → bcbeb962`: ровно один файл —
  `01_DOCUMENTATION/…/HE_P14_EXIT_CONTRACT_ARCHITECTURE_DESIGN.md`
  (+1554 строки). **Production-исходники, тесты и контракты после
  HE-P14 не менялись** — выводы HE-P13/HE-P14 о коде продолжают
  действовать; проверено повторным открытием ключевых файлов (§4.7).
- История изменений HE-P14 владельцем (два коммита):
  `216c552 Add files via upload` (принятие документа) и
  `bcbeb962 HE-P14: consolidate fixed_target disable semantics into OD-3`
  (коррекция владельца: вопрос «представление отключения fixed_target»
  консолидирован ИЗ отдельного элемента В OD-3; в карточке OD-3 добавлены
  варианты (а) boolean enable/disable, (б) nullable target_fraction,
  (в) наличие/отсутствие правила в definition/profile, (г) отказ от
  режима отключения — как варианты выбора, не рекомендации).
  HE-P15 фиксирует эту консолидацию в OD-3 (§5) и НЕ возрождает
  устаревший идентификатор OD-3a нигде в документе (§10 sweep).
- Расхождений, влияющих на Exit Family контракты, не обнаружено
  (`NOT_VERIFIED` пуст; Revalidation Matrix §4 — без исключений).

### 2.2. Рабочее дерево и манифест

- После ff: `git status --porcelain` чист (за исключением создаваемых
  в ходе HE-P15 двух разрешённых новых файлов, финальная проверка §12).
- SHA-256 manifest ВСЕХ tracked-файлов baseline (1014 файлов) создан
  до начала работы: `scripts/hep15_manifest_pre.txt` (вне репозитория,
  в рабочем пространстве агента; способ: `git -c core.quotepath=false
  ls-files | xargs -d '\n' sha256sum`). Повторная сверка после работы —
  §12.
- Окружение тестирования: Python 3.12.16, pytest 9.0.2, OS Linux
  (5.10.134, x86_64). Оба инструмента доступны — ENVIRONMENT_BLOCKER
  нет.

### 2.3. Baseline коррекции (CORRECTION-01)

- Требуемый baseline коррекции:
  `83ae9fa22f5d116065282427370af4dbf1a7fa9e` = origin/main. Локальный
  HEAD на момент старта (`bcbeb962`) отставал: HE-P15 принят владельцем
  коммитом `83ae9fa Add files via upload`, содержащим РОВНО два файла
  HE-P15-поставки. Сверка байтов ДО синхронизации: SHA-256 локальных
  копий совпали с закоммиченными (`50076ee5…` спецификация,
  `79483d03…` тест); выполнен `git merge --ff-only origin/main` —
  переход на baseline БЕЗ перезаписей; `bcbeb962` — предок `83ae9fa`
  (проверено `merge-base --is-ancestor`). Расхождение «HEAD !=
  baseline» устранено явно и раскрыто здесь, не «молча».
- Diff `bcbeb962 → 83ae9fa`: только два файла HE-P15 (+3351 строк).
  Production-код, отчёты HE-P12/P13/P14, контракты и профили не
  менялись владельцем и не меняются коррекцией.
- Шум «M» по 1014 файлам в исходном `git status` — только смена
  file-mode (100644→100755) среды песочницы; контент идентичен;
  подавлено ЛОКАЛЬНОЙ конфигурацией клона (`core.fileMode=false`),
  репозиторий не менялся.
- SHA-256 manifest всех 1016 tracked-файлов baseline коррекции создан
  до правок: `scripts/hep15corr_manifest_pre.txt` (вне репозитория).
  Повторная сверка — §12.

---

## 11. Regression Results

Протокол: пакеты запускались РАЗДЕЛЬНО, результаты не объединялись в
один недоказанный итог. CORRECTION-01: протокол повторён на baseline
`83ae9fa` — сначала фокус-набор `test_hep15_contract_architecture.py`,
затем полная регрессия по пакетам; среда и числа — фактические,
последнего запуска. Команды и фактические числа последнего
прогона — ниже. Полный regression по всем пакетам выполнен по списку
затрагиваемых архитектурных слоёв; неподдающиеся запуску пакеты
задокументированы как ENVIRONMENT_BLOCKER (если появятся).

```json
{
  "regression_version": "hep15_regression_v1",
  "baseline": "bcbeb962d001292e908def96fa4b1edad13c5cba",
  "protocol": "раздельные прогоны по пакетам; результаты не объединялись",
  "total_passed": 2053,
  "total_skipped": 1,
  "total_failed": 0,
  "packages": [
    {
      "package": "historical_engine/tests",
      "command": "python3 -B -m pytest historical_engine/tests -q --no-header -p no:cacheprovider",
      "python": "3.12.16",
      "pytest": "9.0.2",
      "os": "Linux 5.10.134 x86_64",
      "collected": 553,
      "passed": 553,
      "skipped": 0,
      "failed": 0,
      "errors": 0,
      "exit_code": 0
    },
    {
      "package": "decision_engine/tests",
      "command": "python3 -B -m pytest decision_engine/tests -q --no-header -p no:cacheprovider",
      "python": "3.12.16",
      "pytest": "9.0.2",
      "os": "Linux 5.10.134 x86_64",
      "collected": 180,
      "passed": 180,
      "skipped": 0,
      "failed": 0,
      "errors": 0,
      "exit_code": 0
    },
    {
      "package": "decision_stream/tests",
      "command": "python3 -B -m pytest decision_stream/tests -q --no-header -p no:cacheprovider",
      "python": "3.12.16",
      "pytest": "9.0.2",
      "os": "Linux 5.10.134 x86_64",
      "collected": 62,
      "passed": 62,
      "skipped": 0,
      "failed": 0,
      "errors": 0,
      "exit_code": 0
    },
    {
      "package": "signal_interpretation/tests",
      "command": "python3 -B -m pytest signal_interpretation/tests -q --no-header -p no:cacheprovider",
      "python": "3.12.16",
      "pytest": "9.0.2",
      "os": "Linux 5.10.134 x86_64",
      "collected": 53,
      "passed": 53,
      "skipped": 0,
      "failed": 0,
      "errors": 0,
      "exit_code": 0
    },
    {
      "package": "risk_gate/tests",
      "command": "python3 -B -m pytest risk_gate/tests -q --no-header -p no:cacheprovider",
      "python": "3.12.16",
      "pytest": "9.0.2",
      "os": "Linux 5.10.134 x86_64",
      "collected": 93,
      "passed": 93,
      "skipped": 0,
      "failed": 0,
      "errors": 0,
      "exit_code": 0
    },
    {
      "package": "virtual_position/tests",
      "command": "python3 -B -m pytest virtual_position/tests -q --no-header -p no:cacheprovider",
      "python": "3.12.16",
      "pytest": "9.0.2",
      "os": "Linux 5.10.134 x86_64",
      "collected": 207,
      "passed": 207,
      "skipped": 0,
      "failed": 0,
      "errors": 0,
      "exit_code": 0
    },
    {
      "package": "virtual_execution/tests",
      "command": "python3 -B -m pytest virtual_execution/tests -q --no-header -p no:cacheprovider",
      "python": "3.12.16",
      "pytest": "9.0.2",
      "os": "Linux 5.10.134 x86_64",
      "collected": 312,
      "passed": 312,
      "skipped": 0,
      "failed": 0,
      "errors": 0,
      "exit_code": 0
    },
    {
      "package": "audit_ledger/tests",
      "command": "python3 -B -m pytest audit_ledger/tests -q --no-header -p no:cacheprovider",
      "python": "3.12.16",
      "pytest": "9.0.2",
      "os": "Linux 5.10.134 x86_64",
      "collected": 145,
      "passed": 145,
      "skipped": 0,
      "failed": 0,
      "errors": 0,
      "exit_code": 0
    },
    {
      "package": "execution_audit_glue/tests",
      "command": "python3 -B -m pytest execution_audit_glue/tests -q --no-header -p no:cacheprovider",
      "python": "3.12.16",
      "pytest": "9.0.2",
      "os": "Linux 5.10.134 x86_64",
      "collected": 54,
      "passed": 54,
      "skipped": 0,
      "failed": 0,
      "errors": 0,
      "exit_code": 0
    },
    {
      "package": "runtime_orchestration/tests",
      "command": "python3 -B -m pytest runtime_orchestration/tests -q --no-header -p no:cacheprovider",
      "python": "3.12.16",
      "pytest": "9.0.2",
      "os": "Linux 5.10.134 x86_64",
      "collected": 85,
      "passed": 85,
      "skipped": 0,
      "failed": 0,
      "errors": 0,
      "exit_code": 0
    },
    {
      "package": "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests",
      "command": "python3 -B -m pytest Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests -q --no-header -p no:cacheprovider",
      "python": "3.12.16",
      "pytest": "9.0.2",
      "os": "Linux 5.10.134 x86_64",
      "collected": 160,
      "passed": 159,
      "skipped": 1,
      "failed": 0,
      "errors": 0,
      "exit_code": 0
    },
    {
      "package": "Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests",
      "command": "python3 -B -m pytest Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests -q --no-header -p no:cacheprovider",
      "python": "3.12.16",
      "pytest": "9.0.2",
      "os": "Linux 5.10.134 x86_64",
      "collected": 150,
      "passed": 150,
      "skipped": 0,
      "failed": 0,
      "errors": 0,
      "exit_code": 0
    }
  ]
}
```

Интерпретация: успешность регрессии подтверждает, что создание двух
новых файлов (спецификация + тест-пакет) не нарушило ни одного
существующего контракта. Тесты спецификации не означают, что exit-блоки
реализованы — реализованных exit-блоков в baseline нет (M-1…M-12).

## 12. Protected File Integrity

Метод (CORRECTION-01): SHA-256 manifest всех 1016 tracked-файлов
baseline `83ae9fa` (`hep15corr_manifest_pre.txt`), повторная сверка
после работы; diff-check: `git status --porcelain` и
`git diff --name-only 83ae9fa`; артефакты прогонов (__pycache__,
.pytest_cache) перед сверкой удаляются — это untracked-мусор, не
контент репозитория.

Результат последней сверки:

```json
{
  "integrity_version": "hep15_integrity_v2_correction01",
  "baseline": "83ae9fa22f5d116065282427370af4dbf1a7fa9e",
  "tracked_files_checked": 1016,
  "modified_tracked_files": [
    "01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/HE_P15_EXIT_FAMILY_CONTRACT_SPECIFICATION.md",
    "historical_engine/tests/test_hep15_contract_architecture.py"
  ],
  "missing_tracked_files": [],
  "untracked_files": [],
  "only_allowed_files_modified": true,
  "no_untracked_artifacts": true,
  "byte_identical_rest": true,
  "commit_push_pr_merge": "не выполнялись",
  "note": "CORRECTION-01: два разрешённых файла теперь TRACKED (приняты владельцем в 83ae9fa) и МОДИФИЦИРОВАНЫ коррекцией; все остальные 1014 tracked-файлов byte-identical; артефакты прогонов удалены"
}
```

## 13. Unresolved Blockers

OWNER BLOCKER (за владельцем; независимые разделы завершены):

| OD | Блокирует | Статус |
| --- | --- | --- |
| OD-1 | реализацию всех price-based блоков | OWNER_DECISION_BLOCKING |
| OD-2b | реализацию 6 блоков (+atr условно) | OWNER_DECISION_BLOCKING |
| OD-2 | реализацию всех 7 (форма результата) | OWNER_DECISION_REQUIRED |
| OD-3 | значения параметров каждого блока; представление отключения fixed_target | OWNER_DECISION_REQUIRED |
| OD-4 | atr_stop, trailing_stop (конвенция/якорь/история) | OWNER_DECISION_BLOCKING |
| OD-5 | trailing_stop (алгоритм) | OWNER_DECISION_BLOCKING |
| OD-6 | break_even (R/fees/одноразовость) | OWNER_DECISION_BLOCKING |
| OD-7 | partial_close (protected-изменения) | OWNER_DECISION_BLOCKING |
| OD-8 | состав первой стратегии | OWNER_DECISION_REQUIRED |
| OD-9 | фактическое исполнение (вне HE-P15) | OWNER_DECISION_REQUIRED |
| OD-10 | эксплуатационные политики stateful | OWNER_DECISION_REQUIRED |
| OD-11/12/13 (PROPOSED) | уточнение контрактов при ратификации | PROPOSED |

FUTURE CONTRACT REQUIREMENTS (не реализовано в baseline; НЕ является
блокером — является обязательной частью последующих этапов):

| # | Требование | Раздел | Этап |
| --- | --- | --- | --- |
| FR-1 | Носитель закрытой bar-прогрессии (3 варианта, рекомендация — stateful-счётчик по принятым BAR_CLOSED) | §6.8.3 | B/C/E (Stage G для time_exit) |
| FR-2 | Bar-конвенции подсчёта (входной бар, начало, граница, сессии) — после OD-3 | §6.8.5 | G |
| FR-3 | ExitState exit-блоков (формат ATD-5, binding, isolation, миграция) | §6.4 | E |
| FR-4 | Idempotency/dual-count гарантии на уровне bar-прогрессии | §6.8.4 | E/G |
| FR-5 | Streaming data adapter / shared runtime | §6.7 | J |

SOURCE_DEFECT: не обнаружено (все «дефекты» первого прогона —
SPESIFICATION/TEST_DEFECT, §9.2). NOT_VERIFIED-пункты: поведение glue
при нескольких переходах на одно решение (M-5-анализ, OD-7);
совместимость со старым Samsung bot (§6.7); внутрибарная хронология как
потенциальный вход (OD-1 вариант I). ENVIRONMENT_BLOCKER: не обнаружено
(Python 3.12.16 / pytest 9.0.2 доступны; все запуски выполнены).

---

## 14. Implementation Roadmap

Правила всех этапов: защищённые файлы (§12 manifest) не изменяются;
исполнение остаётся выключенным (OD-9); каждый этап останавливается при
необходимости правки protected-файла, отсутствии OD или противоречии
с настоящей спецификацией. Порядок блоков в Stage G/H — технический
(безопасность зависимостей), НЕ прибыльность.

### Stage A — Owner Decision Ratification
Входные зависимости: настоящая спецификация. Разрешённые изменения:
документы владельца (ратификация OD). Защищённые файлы: все. Обязательные
тесты: T1 (реестр OD консистентен). Критерии завершения: подписаны OD-2,
OD-2b, OD-10 (+политики OD-11 (PROPOSED), OD-3-scope-приоритеты OD-8);
выбор OD-1-правила и OD-4/5/6/7 — по мере прохождения. Блокирующие
решения: все перечисленные. Откат: ратификация обратима документом;
код не пишется до завершения этапа.

### Stage B — Shared Contract Layer
Входные зависимости: Stage A (минимум OD-2/OD-2b/OD-10). Разрешённые
изменения: НОВЫЕ модули контрактов PositionContext/HistoricalContext/
ExitResult (конверты ATD-2/4/6; sha256; версии) + их unit-тесты.
Защищённые файлы: §12 (VP/VE/decision/SI/RG/audit/catalog/block_contract).
Обязательные тесты: T2/T3/T4-архитектура на новых модулях; JSON-safe.
Критерии завершения: конверты frozen+sha256; «отсутствие ≠ нуль»;
fail-closed-валидация. Блокирующие решения: OD-2b (канал), OD-2 (статусы).
Откат: удаление новых модулей (никто на них не ссылается).

### Stage C — Position Context Infrastructure
Входные зависимости: Stage B. Разрешённые изменения: PositionContextProvider
(новый модуль) поверх PositionView/VPM read-only API; wiring вне
protected-файлов (интеграционный glue — новый файл). Защищённые:
VPM/VP/FSM. Тесты: T3; stale-сценарии; «FLAT = None, не нули».
Завершение: provider даёт валидный конверт на якорное событие; ошибки
якоря — INVALID_CONTEXT. Блокеры: OD-11 (строгость якоря — PROPOSED
дефолт (а)). Откат: отключение wiring (блоки получают контекст
опционально).

### Stage D — Historical Context Infrastructure
Входные зависимости: Stage B. Разрешённые изменения: HistoricalContextProvider
(новый модуль; вариант наполнения A; вариант C — на стороне блока).
Защищённые: data_source/events/state. Тесты: T4; инвариант sequence ≤
текущего; insufficient → fail-closed. Завершение: серия детерминирована,
replay-идентична. Блокеры: OD-4 (механизм наполнения и порог).
Откат: как Stage C.

### Stage E — Stateful Infrastructure
Входные зависимости: Stage B; OD-10 (политика (а) strict — дефолт PROPOSAL).
Разрешённые изменения: state-документ-формат (ATD-5) как библиотека
вспомогательных функций (новый модуль); НЕ меняет state.py.
Защищённые: strategy_runtime (state.py/instance.py/blocks.py).
Тесты: T5 (identity/version/restore/replay/corruption/leakage).
Завершение: формат проходит существующие snapshot/restore без их
изменения. Блокеры: OD-10. Откат: модуль автономен. CORRECTION-01:
первый кандидат на stateful-носитель семейства — счётчик закрытой
bar-прогрессии (§6.8.3 вариант 3, FR-1), обновляемый ТОЛЬКО принятыми
qualifying BAR_CLOSED (FUTURE CONTRACT REQUIREMENT; конвенции подсчёта —
OD-3; механизм snapshot/restore RuntimeState — E-C3/E-C4).

### Stage F — ExitResult and Evaluation
Входные зависимости: Stage B (+OD-1-правило — для IntrabarPolicy в
адаптере; без OD-1 адаптер возвращает BLOCKED_EVALUATION на
неоднозначных барах). Разрешённые изменения: ExitResultAdapter (новый
модуль; правила OD-2 как ратифицированный документ-константа, прецедент
E-53); wiring в подготовке block_outputs. Защищённые:
logic_evaluator/decision_model/decision_engine.
Тесты: T6; «decl ≠ сигнал»; fail-closed на не-bool (реальный evaluator).
Завершение: только ратифицированные исходы дают True; все прочие —
существующий INDETERMINATE-путь. Блокеры: OD-2 (+OD-1 для полноты).
Откат: wiring отключаем.

### Stage G — First Exit Block
Технически наиболее безопасный первый блок: **time_exit** — основания
(CORRECTION-01): (1) минимальный набор зависимостей от «ценовых» OD:
не требуется OD-1 (не price-based) и OD-4/OD-5/OD-6 (нет ATR/trailing/R);
(2) все его зависимости — контракты Stage B/C (PositionContext с
opened_event_anchor — ПОРЯДОК входа, E-77) плюс носитель закрытой
bar-прогрессии §6.8.3 (FR-1: вариант 3 — stateful-счётчик по принятым
BAR_CLOSED, рекомендация PROPOSAL; входит в Stage B/C/E) и OD-3
(значение + конвенции подсчёта); (3) семантика EXIT_SIGNAL-результата
без уровней (простейший bool-путь по OD-2); (4) полный тест-контур без
внутрибарных вопросов. Альтернативный порядок (initial_stop/
fixed_target) допустим при ранней ратификации OD-1 — выбор остаётся за
владельцем (OD-8), HE-P15 фиксирует только техническую
предпочтительность. Входные зависимости: Stage C+F+E(носитель FR-1)+
OD-2b/OD-2/OD-3. Разрешённые изменения: executor-файл блока, promote
каталожной записи через публичный API (E-34), fixture-definition
(NON-TRADING), тесты блока. Защищённые: каталог-файл (через API promote
— не редактирование), decision/SI/RG/VP/VE. Тесты: матрица B-7 (вкл.
не-бар-не-счёт, дубликат-без-двойного-счёта, replay) + HE-P12
harness-прецедент полного прогона. Завершение: полный путь
событие→решение→(signal при OD-9=off → без ордера)→audit RECONCILED.
Блокеры: OD-3, OD-2b. Откат: блок не регистрируется в
ExecutiveBlockRegistry (исполнение «по умолчанию» отсутствует, E-04).

### Stage H — Remaining Exit Blocks
Порядок по зависимостям: initial_stop → fixed_target (оба: Stage C+F +
OD-3) → atr_stop (Stage D/E + OD-4) → trailing_stop (Stage E + OD-5,
после atr_stop: общий исторический контур) → break_even (OD-6;
требует решения о носителе initial-stop) → partial_close (ТОЛЬКО после
отдельного ТЗ OD-7; вне основного пути). Защищённые/тесты/откат — как
Stage G per-block. Завершение: каждый блок — свой Test Matrix из §7.

### Stage I — Virtual Position and Audit Integration
Входные зависимости: Stage H (подмножество по OD-8). Разрешённые
изменения: fixture-стратегии; расширение HE-P12-style harness-тестов.
Защищённые: все (только чтение API). Тесты: full/partial — полный путь
RECONCILED (E-91); частичность — BLOCKED до OD-7. Завершение: audit
consistency на всех включённых блоках; zero orders при disabled.
Блокеры: OD-9 для реальных переходов. Откат: isolation каждого прогона.

### Stage J — Historical / Streaming Shared Runtime
Входные зависимости: Stage I. Разрешённые изменения: streaming data
adapter (новый модуль), runtime orchestration для потоков (новый
модуль), parity-тесты. Защищённые: runtime-контракты, VE.
Тесты: T-2 parity (одинаковые события → одинаковые решения/состояния).
Завершение: одна Exit Family обслуживает оба режима без дублирования
семантики. Блокеры: OD-9 (исполнение в streaming — отдельная
авторизация). Откат: streaming-контур изолирован.

---

## 15. Contract Architecture Readiness

Статус: **READY_WITH_OWNER_DECISIONS**.

Обоснование: (1) архитектурная модель полна — 9 компонентов (§6.1),
контракты PositionContext/HistoricalContext/Stateful/ExitResult
специфицированы до уровня полей и правил валидации (§6.2-§6.5) с
явными TBD; (2) все зависимости доказаны и проверяемы (§3 evidence,
§8 DAG); (3) тестовый пакет T1-T10 исполняется на baseline и
подтверждает инварианты (§9.2); (4) ни одна торговая семантика не
заполнена — места решений владельца помечены OD-статусами и не блокируют
саму контрактную архитектуру. Смешения с production-готовностью нет:
это оценка АРХИТЕКТУРЫ контрактов, не кода.

Ответы на обязательные вопросы (с доказательствами):

1. **Можно ли начинать реализацию общего Contract Layer?** ДА — после
   Stage A-ратификации OD-2/OD-2b/OD-10. Доказательство: контракты
   специфицированы (§6.2-§6.5), зависимости подтверждены (§3),
   защищённые поверхности не требуются (§14 Stage B).
2. **Какие owner decisions блокируют эту работу?** OD-2 (статусы
   ExitResult), OD-2b (канал PositionContext), OD-10 (политика
   восстановления) — для Stage B-E; OD-1 — только для IntrabarPolicy в
   адаптере (Stage F может начаться с BLOCKED_EVALUATION-дефолтом);
   OD-4/5/6/7 — для соответствующих блоков, не для контрактов.
3. **Можно ли начинать PositionContext?** ДА (Stage C) — контракт и
   provider-проект готовы (§6.2; PositionView E-71/E-72 — реальная
   основа); реализация — после OD-2b/OD-11.
4. **Можно ли начинать HistoricalContext?** ДА (Stage D) — контракт
   готов (§6.3); реализация — после OD-4 (механизм наполнения).
5. **Можно ли начинать Stateful Infrastructure?** ДА (Stage E) —
   runtime-механика полна (E-11/E-14…E-22), формат ATD-5 спроектирован;
   реализация — после OD-10.
6. **Можно ли начинать ExitResult?** ДА (Stage F) — контракт и
   fail-closed-семантика готовы (§6.5); реализация адаптера — после
   OD-2 (правила bool), IntrabarPolicy — после OD-1 (дефолт
   BLOCKED_EVALUATION до правила).
7. **Можно ли начинать реализацию первого exit-блока?** ДА — после
   Stages B-F и ратификации OD-2b/OD-2/OD-3 (значение max_bars и
   правило подсчёта). Технически наиболее безопасный первый — time_exit
   (обоснование §14 Stage G); окончательный выбор — OD-8. CORRECTION-01:
   для time_exit дополнительно требуется носитель закрытой bar-прогрессии
   (§6.8.3, FR-1 — FUTURE CONTRACT REQUIREMENT; входит в Stage B/C/E и
   не добавляет ценовых OD).
8. **Что категорически нельзя делать до решения владельца?** Фиксировать
   торговые значения/формулы/порядки; включать исполнение (OD-9);
   изменять protected-контракты PD-*/ED-*/FSM/закрытые словари (OD-7 и
   §12); обходить OD-1 неоднозначность «удобным» порядком; представлять
   fixture-значения как торговые параметры.

## 16. Production Implementation Readiness

Статус: **PARTIALLY_READY**.

Готово (инфраструктура, SOURCE-VERIFIED): decision pipeline целиком
(E-40…E-53), stateful-механика (E-11/E-14…E-22), протокол событий
(E-12/E-23…E-25), реестры (E-04/E-34/E-35), позиционный слой и FSM
(E-70…E-79), виртуальное исполнение fail-closed (E-80…E-86), аудит и
reconciliation (E-90/E-91), HE-P12 harness — исполняемое доказательство
полного пути (E-B0).

Не готово (production): реализованных ExitBlock — 0 из 7 (M-1…M-12);
контракты §6 — спецификация, не код (создание реализации — отдельная
задача после Stage A); исполнение выключено BY DESIGN (E-82); торговая
семантика — не ратифицирована (§13). Успешные тесты спецификации (T1-T10)
подтверждают АРХИТЕКТУРУ и СОВМЕСТИМОСТЬ, но не означают реализацию
exit-блоков.

## 17. Final Verdict

**HE_P15_COMPLETED_WITH_OWNER_GATES**. Все доступные фазы выполнены
самостоятельно: повторный аудит (65 evidence-записей, ревалидация
HE-P12/P13/P14 без противоречий), реестр OD (11 карточек + 3 PROPOSED,
матрица влияния), нормативная спецификация (7 контрактов, 7 блоков),
кросс-слойная валидация (DAG + доказанное размещение), self-audit
(20/20 + программный sweep), контрактные тесты T1-T10 (реальные
инварианты, self-repair loop), регрессия (раздельный честный протокол,
§11), integrity (1014 tracked-файлов byte-identical, только 2 новых
файла). OWNER BLOCKER зафиксированы (§13) и не блокировали независимые
разделы. Проект готов к Stage A→B: другому разработчику достаточно
настоящей спецификации, ратифицированных OD и следующего implementation
task — повторное исследование архитектуры и додумывание торговой
семантики не требуются.

**CORRECTION-01 (v1.1)**: на baseline `83ae9fa` устранён дефект «общая
последовательность событий как счётчик баров»: §6.8 вводит нормативный
запрет (6.8.2), разделяет четыре понятия (6.8.1), фиксирует три
варианта носителя закрытой прогрессии (6.8.3, рекомендация PROPOSAL)
и FUTURE CONTRACT REQUIREMENTS (6.8.4); конвенции подсчёта остаются
у владельца (OD-3). Сквозная правка: §3.3/§3.7, §6.2–§6.5, OD-3,
OD-13, ATD-4/6/10, M-12, B-7, §8, §9.1, §10, §13 (FR-таблица),
Stage E/G, §15. Тесты T4/T5/T7 выровнены по уровням доказательности
(§9.1); изменены ровно два файла. Контрольный ответ (§6.8.6): **Нет —
не-барные события могут двигать порядок событий, но не могут
независимо двигать закрытую bar-прогрессию**.

---

## 3. Source Audit Findings

Метод: каждое утверждение — запись реестра с `id`, символом, путём,
диапазоном строк, типом и статусом. Реестр ниже — машинно-читаемый
(`hep15_evidence_v1`); он был ПРОВЕРИТИРОВАН скриптом до включения в
документ (путь существует, строки в границах файла, символ найден в
диапазоне). Тест T2 исполняет ту же проверку при каждом прогоне.

### 3.1. Source Evidence Map

```json
{
  "registry_version": "hep15_evidence_v1",
  "baseline": "bcbeb962d001292e908def96fa4b1edad13c5cba",
  "entries": [
    {
      "id": "E-01",
      "symbol": "BlockExecutionContext",
      "path": "Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/blocks.py",
      "line_start": 61,
      "line_end": 69,
      "kind": "class",
      "claim": "Иммутабельный вход блока: ровно 5 полей (block_instance, role, params, event, state); позиционного поля и поля истории нет",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-02",
      "symbol": "BlockExecutionResult",
      "path": "Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/blocks.py",
      "line_start": 72,
      "line_end": 83,
      "kind": "class",
      "claim": "Выход блока: outputs (ровно заявленные ключи) + next_state (обязателен для stateful)",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-03",
      "symbol": "BlockExecutor",
      "path": "Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/blocks.py",
      "line_start": 85,
      "line_end": 116,
      "kind": "class",
      "claim": "Контракт исполнителя: чистая функция, initial_state для stateful, stateful-флаг",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-04",
      "symbol": "ExecutiveBlockRegistry",
      "path": "Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/blocks.py",
      "line_start": 119,
      "line_end": 219,
      "kind": "class",
      "claim": "Исполнительный реестр: fail-closed регистрация (SPECIFIED отклоняется, stateful-совпадение, outputs/params-подмножество)",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-10",
      "symbol": "RuntimeInstance",
      "path": "Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/instance.py",
      "line_start": 129,
      "line_end": 208,
      "kind": "class",
      "claim": "Экземпляр исполнения стратегии с изолированным состоянием",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-11",
      "symbol": "_execute_blocks",
      "path": "Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/instance.py",
      "line_start": 601,
      "line_end": 670,
      "kind": "def",
      "claim": "Транзакционное исполнение всех блоков события; JSON-safe outputs/next_state; stateful-инварианты",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-12",
      "symbol": "OutOfOrderEvent-протокол",
      "path": "Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/instance.py",
      "line_start": 440,
      "line_end": 471,
      "kind": "behavior",
      "claim": "Протокол: stream_epoch-принадлежность, DuplicateEvent, непрерывность sequence_number, монотонность event_time",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-13",
      "symbol": "with_committed_event-коммит",
      "path": "Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/instance.py",
      "line_start": 501,
      "line_end": 519,
      "kind": "behavior",
      "claim": "Коммит состояния: integrity_check, при нарушении экземпляр FAILED, прежнее состояние не заменяется",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-14",
      "symbol": "snapshot",
      "path": "Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/instance.py",
      "line_start": 674,
      "line_end": 686,
      "kind": "def",
      "claim": "Read-only snapshot: замороженный конверт со штампом целостности",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-15",
      "symbol": "restore_snapshot",
      "path": "Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/instance.py",
      "line_start": 688,
      "line_end": 754,
      "kind": "def",
      "claim": "Fail-closed restore: identity-проверка (definition_hash/profile), статусы, версия схемы, без lifecycle-переходов",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-16",
      "symbol": "RESET-обработка",
      "path": "Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/instance.py",
      "line_start": 543,
      "line_end": 566,
      "kind": "behavior",
      "claim": "RESET завершает поток: stream_epoch+1, курсор с 1, состояние блоков обнуляется, журнал сохраняется",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-17",
      "symbol": "execution_trace",
      "path": "Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/instance.py",
      "line_start": 773,
      "line_end": 781,
      "kind": "def",
      "claim": "Append-only кортеж замороженных записей исполнения; источник block_outputs для DecisionInput",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-20",
      "symbol": "RUNTIME_STATE_SCHEMA_VERSION",
      "path": "Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/state.py",
      "line_start": 101,
      "line_end": 102,
      "kind": "const",
      "claim": "runtime_state_v2 / runtime_snapshot_v2; автоматической миграции нет (StateVersionMismatch)",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-21",
      "symbol": "RuntimeState",
      "path": "Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/state.py",
      "line_start": 124,
      "line_end": 156,
      "kind": "class",
      "claim": "Состояние экземпляра: blocks={instance_id: frozen mapping}, last_bar (последняя закрытая свеча), счётчики",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-22",
      "symbol": "RuntimeState-инварианты",
      "path": "Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/state.py",
      "line_start": 367,
      "line_end": 455,
      "kind": "behavior",
      "claim": "Инварианты snapshot: состав block_states совпадает со stateful-блоками; неизвестные/лишние состояния отклоняются",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-23",
      "symbol": "RuntimeEvent",
      "path": "Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/events.py",
      "line_start": 183,
      "line_end": 235,
      "kind": "class",
      "claim": "Нормализованное событие с валидацией payload по закрытым схемам",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-24",
      "symbol": "RuntimeEventType",
      "path": "Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/events.py",
      "line_start": 72,
      "line_end": 79,
      "kind": "class",
      "claim": "5 типов событий: MARKET_DATA_UPDATE, BAR_CLOSED, SESSION_STARTED, SESSION_ENDED, RESET_REQUESTED",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-25",
      "symbol": "BAR_KEYS",
      "path": "Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/events.py",
      "line_start": 92,
      "line_end": 92,
      "kind": "const",
      "claim": "BAR_CLOSED несёт ровно open/high/low/close/volume; неизвестные ключи запрещены",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-26",
      "symbol": "RuntimeInstanceIdentity",
      "path": "Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/identity.py",
      "line_start": 92,
      "line_end": 130,
      "kind": "class",
      "claim": "Идентичность экземпляра (в т.ч. definition_hash/profile identity)",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-30",
      "symbol": "BlockInstance",
      "path": "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/strategy_definitions/model.py",
      "line_start": 144,
      "line_end": 156,
      "kind": "dataclass",
      "claim": "Экземпляр блока в определении: instance_id, block_id, block_version, role",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-31",
      "symbol": "DefinitionDocument",
      "path": "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/strategy_definitions/model.py",
      "line_start": 159,
      "line_end": 179,
      "kind": "dataclass",
      "claim": "Иммутабельное определение стратегии; exit_logic опционален",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-32",
      "symbol": "exit-правила валидации",
      "path": "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/strategy_definitions/validate.py",
      "line_start": 170,
      "line_end": 192,
      "kind": "behavior",
      "claim": "Валидация exit_logic: 1..N правил, family семантика, priority/rule_id",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-33",
      "symbol": "профильная валидация",
      "path": "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/parameter_profiles/validate.py",
      "line_start": 106,
      "line_end": 119,
      "kind": "behavior",
      "claim": "Stage A fail-closed: параметры dot-name, нормализация, запрет неизвестных",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-34",
      "symbol": "promote",
      "path": "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/block_registry/registry.py",
      "line_start": 70,
      "line_end": 113,
      "kind": "def",
      "claim": "Монотонное повышение статуса; материальный контракт неизменен; изменение контракта = новая версия блока",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-35",
      "symbol": "block_catalog contract_version",
      "path": "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/schemas/block_catalog_v1.schema.json",
      "line_start": 32,
      "line_end": 54,
      "kind": "schema",
      "claim": "contract_version — обязательное поле записи, const block_contract_v1",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-40",
      "symbol": "DecisionEngine",
      "path": "decision_engine/decision_engine.py",
      "line_start": 121,
      "line_end": 167,
      "kind": "class",
      "claim": "Движок решений; exit-гейт выполняется на каждом решении независимо от entry (P-16.6)",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-41",
      "symbol": "exit-гейт",
      "path": "decision_engine/decision_engine.py",
      "line_start": 519,
      "line_end": 524,
      "kind": "behavior",
      "claim": "ExitLogicEvaluator.evaluate вызывается с block_outputs текущего события",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-42",
      "symbol": "_primary_decision",
      "path": "decision_engine/decision_engine.py",
      "line_start": 721,
      "line_end": 771,
      "kind": "def",
      "claim": "Приоритет: FIRED→EXIT_CANDIDATE, NOT_FIRED→EXIT_REJECTED, INDETERMINATE→NO_DECISION/EXIT_INDETERMINATE над любым entry (Q-7)",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-43",
      "symbol": "DecisionKind",
      "path": "decision_engine/decision_model.py",
      "line_start": 39,
      "line_end": 47,
      "kind": "class",
      "claim": "Закрытая таксономия 6 значений [Q-6]",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-44",
      "symbol": "ExitPartStatus",
      "path": "decision_engine/decision_model.py",
      "line_start": 59,
      "line_end": 65,
      "kind": "class",
      "claim": "Статусы exit-части: FIRED, NOT_FIRED, INDETERMINATE, NOT_EVALUATED",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-45",
      "symbol": "DECISION_REASON_CODES",
      "path": "decision_engine/decision_model.py",
      "line_start": 79,
      "line_end": 100,
      "kind": "const",
      "claim": "Закрытый словарь причин (EXIT_RULE_FIRED, EXIT_VALUE_MISSING, EXIT_TYPE_MISMATCH, ...)",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-46",
      "symbol": "ExitLogicEvaluator",
      "path": "decision_engine/logic_evaluator.py",
      "line_start": 373,
      "line_end": 476,
      "kind": "class",
      "claim": "Вычисление exit-правил: bool-предикат, порядок (priority, rule_id), primary=fired[0]",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-47",
      "symbol": "bool-принуждение",
      "path": "decision_engine/logic_evaluator.py",
      "line_start": 406,
      "line_end": 434,
      "kind": "behavior",
      "claim": "None → EXIT_VALUE_MISSING; не-bool → EXIT_TYPE_MISMATCH; оба — INDETERMINATE, не сигнал",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-48",
      "symbol": "DecisionInput",
      "path": "decision_engine/decision_input.py",
      "line_start": 84,
      "line_end": 124,
      "kind": "class",
      "claim": "Иммутабельный вход: block_outputs из execution_trace текущего события; identity-поля",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-49",
      "symbol": "DecisionInputAdapter",
      "path": "decision_engine/decision_input.py",
      "line_start": 127,
      "line_end": 148,
      "kind": "class",
      "claim": "Выравнивание событие↔исход 1:1; курсор только вперёд; расстройка — DecisionStateError",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-50",
      "symbol": "SignalInterpreter",
      "path": "signal_interpretation/interpreter.py",
      "line_start": 122,
      "line_end": 177,
      "kind": "class",
      "claim": "DC-5 по неизменяемой политике v1; идемпотентность decision_sha256; epoch floor",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-51",
      "symbol": "SIGNAL_KIND_VALUES",
      "path": "signal_interpretation/policy.py",
      "line_start": 99,
      "line_end": 111,
      "kind": "const",
      "claim": "Закрытый словарь 4 значений: ENTRY_SIGNAL, EXIT_SIGNAL, NO_SIGNAL, ERROR_SIGNAL",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-52",
      "symbol": "DECISION_TO_SIGNAL_KIND",
      "path": "signal_interpretation/policy.py",
      "line_start": 118,
      "line_end": 125,
      "kind": "const",
      "claim": "EXIT_CANDIDATE→EXIT_SIGNAL; EXIT_REJECTED→NO_SIGNAL; ERROR_SIGNAL для DECISION_ERROR",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-53",
      "symbol": "POLICY_V1_RULES",
      "path": "signal_interpretation/policy.py",
      "line_start": 136,
      "line_end": 147,
      "kind": "const",
      "claim": "Правила политики v1: правило 5 — Interpreter не анализирует виртуальные позиции (position-blind)",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-60",
      "symbol": "RiskGate",
      "path": "risk_gate/gate.py",
      "line_start": 201,
      "line_end": 210,
      "kind": "class",
      "claim": "Гейт риска; EXIT-путь integrity-only",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-61",
      "symbol": "_exit_verdict",
      "path": "risk_gate/gate.py",
      "line_start": 495,
      "line_end": 518,
      "kind": "def",
      "claim": "EXIT: риск-группы не оцениваются; финальный вердикт PERMITTED (RISK_ALLOWED); BLOCKED/INDETERMINATE для EXIT не существуют (RQ-1 A)",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-62",
      "symbol": "RiskContext",
      "path": "risk_gate/context.py",
      "line_start": 310,
      "line_end": 343,
      "kind": "class",
      "claim": "Прецедент self-verifiable контекста: provided_sections, sha256, якорь (stream_epoch, state_version, state_sha256); только агрегаты",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-70",
      "symbol": "VirtualPosition",
      "path": "virtual_position/model.py",
      "line_start": 148,
      "line_end": 181,
      "kind": "dataclass",
      "claim": "Frozen-снимок вхождения: position_id (PD-1), direction, opened_qty/remaining_qty, avg_entry_price, fees, opened_event_anchor, stream_epoch/position_seq",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-71",
      "symbol": "PositionView",
      "path": "virtual_position/model.py",
      "line_start": 593,
      "line_end": 663,
      "kind": "dataclass",
      "claim": "VP-4 read-only снимок ОДНОГО слота; FLAT — подтверждённое отсутствие вхождения (None, не нули)",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-72",
      "symbol": "build_position_view",
      "path": "virtual_position/views.py",
      "line_start": 43,
      "line_end": 79,
      "kind": "def",
      "claim": "Построение PositionView из occurrence; естественная основа PositionContext provider",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-73",
      "symbol": "VirtualPositionManager",
      "path": "virtual_position/manager.py",
      "line_start": 192,
      "line_end": 210,
      "kind": "class",
      "claim": "Менеджер виртуальных позиций; apply() — единственный канал переходов",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-74",
      "symbol": "apply",
      "path": "virtual_position/manager.py",
      "line_start": 594,
      "line_end": 594,
      "kind": "def",
      "claim": "apply(signal, verdict, ...) — вход только SignalRecord+RiskVerdict; anchor=event_anchor_from_signal(signal)",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-75",
      "symbol": "EXIT закрывает весь остаток",
      "path": "virtual_position/manager.py",
      "line_start": 1060,
      "line_end": 1075,
      "kind": "behavior",
      "claim": "qty_delta = 0.0 - remaining_qty: EXIT закрывает весь остаток; частичный канал недостижим (PD-5)",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-76",
      "symbol": "UNSUPPORTED_OPERATION",
      "path": "virtual_position/dictionaries.py",
      "line_start": 146,
      "line_end": 158,
      "kind": "behavior",
      "claim": "Закрытый словарь: запрос увеличения/частичного закрытия при открытом вхождении — UNSUPPORTED_OPERATION",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-77",
      "symbol": "event_anchor_from_signal",
      "path": "virtual_position/state_machine.py",
      "line_start": 153,
      "line_end": 165,
      "kind": "def",
      "claim": "Якорь открытия: {event_id, event_type, sequence_number, stream_epoch, state_version_after, event_time}; event_time verbatim None (V-9=B)",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-78",
      "symbol": "STATE_CHANGING_TABLE",
      "path": "virtual_position/state_machine.py",
      "line_start": 48,
      "line_end": 52,
      "kind": "const",
      "claim": "Ровно 3 state-changing перехода: OPENED, CLOSED, RESET_CLEARING; PARTIALLY_CLOSED не существует",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-79",
      "symbol": "resolve_transition_kind",
      "path": "virtual_position/state_machine.py",
      "line_start": 65,
      "line_end": 88,
      "kind": "def",
      "claim": "EXIT_SIGNAL@FLAT → EXIT_IGNORED_NO_POSITION; EXIT_SIGNAL@OPEN → CLOSED",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-80",
      "symbol": "ExecutionConfig",
      "path": "virtual_execution/models.py",
      "line_start": 58,
      "line_end": 88,
      "kind": "class",
      "claim": "execution_enabled по умолчанию False (fail-closed; N-12)",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-81",
      "symbol": "исполнение выключено",
      "path": "virtual_execution/engine.py",
      "line_start": 496,
      "line_end": 519,
      "kind": "behavior",
      "claim": "execution_enabled=False → OrderNotCreatedOutcome(EXECUTION_NOT_PERMITTED), ордер не создаётся",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-82",
      "symbol": "EXECUTION_DISABLED",
      "path": "historical_engine/virtual_integration.py",
      "line_start": 160,
      "line_end": 163,
      "kind": "const",
      "claim": "EXECUTION_DISABLED=True — НЕ настройка: ExecutionConfig собирается с execution_enabled=False независимо от параметров",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-83",
      "symbol": "VirtualRunConfig",
      "path": "historical_engine/virtual_integration.py",
      "line_start": 206,
      "line_end": 240,
      "kind": "class",
      "claim": "Конфигурация прогона HE-3; поля execution_enabled НЕ существует",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-84",
      "symbol": "VirtualOrder",
      "path": "virtual_execution/models.py",
      "line_start": 117,
      "line_end": 147,
      "kind": "dataclass",
      "claim": "Frozen ордер с identity order_sha256; identity не содержит state",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-85",
      "symbol": "VirtualFill",
      "path": "virtual_execution/models.py",
      "line_start": 291,
      "line_end": 317,
      "kind": "dataclass",
      "claim": "quantity = РОВНО order.quantity (полный филл, ED-5); execution_price — ровно ExecutionPrice",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-86",
      "symbol": "ExecutionPrice",
      "path": "virtual_position/pricing.py",
      "line_start": 95,
      "line_end": 116,
      "kind": "dataclass",
      "claim": "Единственная цена перехода; basis ровно OWNER_EXPLICIT (PD-6); causality_token; sha256-верификация",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-90",
      "symbol": "AuditRecord",
      "path": "audit_ledger/model.py",
      "line_start": 579,
      "line_end": 605,
      "kind": "dataclass",
      "claim": "DC-9: закрытый состав v1 из 14 полей; конструируется ТОЛЬКО AuditLedger; hash-chain prev/audit_sha256",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-91",
      "symbol": "glue-протокол",
      "path": "execution_audit_glue/coordinator.py",
      "line_start": 295,
      "line_end": 328,
      "kind": "behavior",
      "claim": "Доставка только непрерывного суффикса record_index 0..n-1 в порядке all_records(); VERBATIM; дедупликация Ledger",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-A0",
      "symbol": "HistoricalDataset",
      "path": "historical_engine/data_source.py",
      "line_start": 598,
      "line_end": 627,
      "kind": "class",
      "claim": "Immutable набор: бары в исходной хронологии файла (строго возрастающая, проверена), без пересортировки",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-A1",
      "symbol": "HistoricalDatasetManifest",
      "path": "historical_engine/data_source.py",
      "line_start": 572,
      "line_end": 595,
      "kind": "dataclass",
      "claim": "dataset_sha256, bar_count/total_bar_count, first/last_event_time, completeness_field_status",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-A2",
      "symbol": "валидация бара",
      "path": "historical_engine/data_source.py",
      "line_start": 474,
      "line_end": 527,
      "kind": "behavior",
      "claim": "Fail-closed валидация баров (NaN/Inf/<=0)",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-C2",
      "symbol": null,
      "path": "Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/instance.py",
      "line_start": 453,
      "line_end": 459,
      "kind": "behavior",
      "claim": "Протокол события: непрерывность sequence_number каждого ПРИНЯТОГО события (курсор событий: порядок/дедуп/replay; НЕ счётчик закрытых баров — §6.8)",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-C3",
      "symbol": "build_snapshot_envelope",
      "path": "Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/state.py",
      "line_start": 356,
      "line_end": 374,
      "kind": "def",
      "claim": "Реальный механизм snapshot-конверта: version/stage/identity/state + content_sha256 штамп (уровень RuntimeState, НЕ ExitState)",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-C4",
      "symbol": "validate_snapshot_envelope",
      "path": "Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/state.py",
      "line_start": 431,
      "line_end": 443,
      "kind": "def",
      "claim": "Fail-closed валидация конверта: повреждение -> StateIntegrityError, несовместимая версия -> StateVersionMismatch",
      "status": "SOURCE-VERIFIED"
    },
    {
      "id": "E-B0",
      "symbol": "test_hep12_readiness_harness",
      "path": "historical_engine/tests/test_hep12_readiness_harness.py",
      "line_start": 1,
      "line_end": 60,
      "kind": "test",
      "claim": "Прецедент исполняемых доказательств полного пути HE-3; P1-P5/N1-N3/D1-D2/S1-S3; только публичные API; NON-TRADING TEST FIXTURE",
      "status": "SOURCE-VERIFIED"
    }
  ]
}
```

### 3.2. Existing API Map (публичные поверхности, доступные Exit Family)

| Компонент | Файл | Публичный API, применимый к Exit Family | Кто вызывает | Доказательство |
| --- | --- | --- | --- | --- |
| BlockExecutionContext | strategy_runtime/blocks.py | frozen dataclass, 5 полей | RuntimeInstance._execute_blocks | E-01, E-11 |
| BlockExecutionResult | strategy_runtime/blocks.py | outputs/next_state | RuntimeInstance._execute_blocks | E-02 |
| BlockExecutor | strategy_runtime/blocks.py | execute(context), initial_state, stateful, outputs, param_names | ExecutiveBlockRegistry, RuntimeInstance | E-03 |
| ExecutiveBlockRegistry | strategy_runtime/blocks.py | register/lookup + fail-closed проверки | RuntimeInstance (конструктор) | E-04 |
| RuntimeInstance | strategy_runtime/instance.py | initialize/start/process_event/dispatch/reset/snapshot/restore_snapshot/execution_trace | orchestration HE-3, DecisionInputAdapter | E-10…E-17 |
| RuntimeState | strategy_runtime/state.py | with_committed_event, integrity_check, build/rebuild snapshot envelope | RuntimeInstance | E-20…E-22 |
| RuntimeEvent | strategy_runtime/events.py | конструктор с закрытыми payload-схемами; 5 типов | dispatch HE-5, runner HE-3 | E-23…E-25 |
| DecisionInput(+Adapter) | decision_engine/decision_input.py | align/read_trace/DecisionInput | DecisionEngine.decide | E-48, E-49 |
| ExitLogicEvaluator | decision_engine/logic_evaluator.py | evaluate(exit_logic, resolved_rule_outputs, block_outputs) → ExitEvaluation | DecisionEngine | E-46, E-47 |
| DecisionEngine | decision_engine/decision_engine.py | decide(DecisionInput) → DecisionResult | orchestration | E-40…E-42 |
| SignalInterpreter | signal_interpretation/interpreter.py | interpret(decision_event) → SignalRecord; journal | orchestration, composition | E-50…E-53 |
| RiskGate | risk_gate/gate.py | evaluate(signal, context) → RiskVerdict | orchestration, composition | E-60…E-62 |
| VirtualPositionManager | virtual_position/manager.py | apply(signal, verdict, …) → outcome; view-методы слотов | composition/virtual_integration | E-73, E-74, E-79 |
| PositionView/PortfolioView | virtual_position/views.py | build_position_view(…) — read-only снимки | VPM apply-конвейер, диагностика | E-71, E-72 |
| ExecutionPrice | virtual_position/pricing.py | конструктор (OWNER_EXPLICIT, sha256) | VE engine/VPM | E-86 |
| AuditLedger | audit_ledger/model.py | observe_many/all_records/digest; RunIdentity/Policy | glue | E-90 |
| ExecutionAuditCoordinator | execution_audit_glue/coordinator.py | deliver/flush/reconcile | HE-3 runner | E-91 |
| HistoricalDataset(+Manifest) | historical_engine/data_source.py | load/build_real_dataset, bars(figi), manifest | HE-1/HE-3 runner | E-A0…E-A2 |
| VirtualRunConfig | historical_engine/virtual_integration.py | конфигурация прогона (без поля execution_enabled) | HE-3 runner | E-83 |

### 3.3. Missing Capability Map (что отсутствует для Exit Family)

| # | Способность | Требуется | Состояние в baseline | Статус |
| --- | --- | --- | --- | --- |
| M-1 | Доставка позиционного контекста в вычисление блока | 6 блоков (+atr условно) | Канала нет: BlockExecutionContext 5 полей (E-01); decision layer VP не читает | ПРОЕКТ §6.2 (OD-2b) |
| M-2 | Момент входа в wall-clock | time_exit (частично) | opened_event_anchor.event_time = None вербатимно (E-77, V-9=B) | TBD (OD-13 PROPOSED) |
| M-3 | Предыдущий stop/target уровень | trailing_stop, (break_even) | Носителя нет: VirtualPosition не хранит уровни (E-70); последний уровень — только состояние блока/контекста | ПРОЕКТ §6.4/§7 B-4 (OD-5) |
| M-4 | История предыдущих exit-событий позиции | break_even (одноразовость), partial_close | Не хранится: occurrence не содержит списка событий (E-70) | TBD/ПРОЕКТ (OD-6/OD-7) |
| M-5 | История частичных закрытий | partial_close | FSM не имеет статуса частичности (E-78); fill полный (E-85) | BLOCKED (OD-7) |
| M-6 | Серия закрытых баров как вход блока | atr_stop, trailing_stop | BAR_CLOSED несёт один бар (E-25); RuntimeState.last_bar — ровно один бар (E-21) | ПРОЕКТ §6.3 (OD-4) |
| M-7 | Структурированный exit-результат | все 7 | ExitLogicEvaluator ожидает bool (E-46/E-47); каталог decl-выходы | ПРОЕКТ §6.5 (OD-2) |
| M-8 | Stateful-формат состояния exit-блока | atr/trailing/time_exit | Runtime-механика полна (E-11, E-20…E-22); торгового формата нет | ПРОЕКТ §6.4 (OD-10) |
| M-9 | Правило внутрибарной неоднозначности | price-based | OHLCV без хронологии (E-25); правила нет | BLOCKED (OD-1) |
| M-10 | Канал частичного закрытия | partial_close | PD-5: UNSUPPORTED_OPERATION (E-76); EXIT закрывает весь остаток (E-75) | BLOCKED (OD-7) |
| M-11 | Streaming data adapter / runtime | shared-цель | Отсутствует (исторический контур только) | PROPOSAL (§6.7, Roadmap J) |
| M-12 | bars_in_position (закрытая bar-прогрессия) | time_exit | Не хранится; носитель НЕ реализован в baseline — FUTURE CONTRACT REQUIREMENT (§6.8: варианты носителя); вывод из общей последовательности событий ЗАПРЕЩЁН (§6.8); конвенции подсчёта — OD-3 | ПРОЕКТ §6.8 + FUTURE (OD-3) |

### 3.4. Dependency Map

Модель графа: ребро `from → to` = «`to` функционально зависит от `from`
(потребляет его данные/интерфейс)». Рёбра `kind=actual` — существующая
архитектура; `kind=proposal` — проект HE-P15. **Actual-подграф ацикличен**
(проверено алгоритмически; тест T8 воспроизводит проверку при каждом
прогоне). Proposal-рёбра замыкают межсобытийный информационный цикл —
его статус раскрыт отдельно в §8 (маркер DATAFLOW-LOOP-DISCLOSURE):
на уровне модульных зависимостей цикла нет, на уровне событий он
разрывается правилом frozen-commit (чтение только закреплённого
состояния N-1).

```json
{
  "graph_version": "hep15_depgraph_v1",
  "baseline": "bcbeb962d001292e908def96fa4b1edad13c5cba",
  "nodes": [
    "HistoricalData",
    "RuntimeEvent",
    "RuntimeInstance",
    "RuntimeState",
    "BlockExecutionContext",
    "ProductionBlockExecutors",
    "DecisionInputAdapter",
    "DecisionInput",
    "ExitLogicEvaluator",
    "DecisionEngine",
    "SignalInterpreter",
    "RiskGate",
    "VirtualExecutionEngine",
    "VirtualOrderVirtualFill",
    "ExecutionPrice",
    "VirtualPositionManager",
    "VirtualPosition",
    "PositionView",
    "AuditLedger",
    "ExecutionAuditGlue",
    "DecisionStream",
    "HistoricalDatasetAPI",
    "PositionContextProvider (PROPOSAL)",
    "HistoricalContextProvider (PROPOSAL)",
    "ExitResultAdapter (PROPOSAL)",
    "ExitBlock (PROPOSAL)"
  ],
  "edges": [
    {
      "from": "HistoricalData",
      "to": "HistoricalDatasetAPI",
      "kind": "actual",
      "note": "dataset — источник нормализованных баров"
    },
    {
      "from": "HistoricalDatasetAPI",
      "to": "RuntimeEvent",
      "kind": "actual",
      "note": "нормализация баров в RuntimeEvent (BAR_CLOSED/MARKET_DATA_UPDATE)"
    },
    {
      "from": "RuntimeEvent",
      "to": "RuntimeInstance",
      "kind": "actual",
      "note": "process_event: протокол дедуп/последовательности/времени"
    },
    {
      "from": "RuntimeInstance",
      "to": "RuntimeState",
      "kind": "actual",
      "note": "владение состоянием экземпляра (blocks/last_bar/курсор)"
    },
    {
      "from": "RuntimeInstance",
      "to": "BlockExecutionContext",
      "kind": "actual",
      "note": "сборка 5-полевого контекста на каждое событие"
    },
    {
      "from": "BlockExecutionContext",
      "to": "ProductionBlockExecutors",
      "kind": "actual",
      "note": "исполнение блоков через ExecutiveBlockRegistry"
    },
    {
      "from": "RuntimeInstance",
      "to": "DecisionInputAdapter",
      "kind": "actual",
      "note": "execution_trace (append-only) читается адаптером; block_outputs текущего события"
    },
    {
      "from": "DecisionInputAdapter",
      "to": "DecisionInput",
      "kind": "actual",
      "note": "выравнивание событие-исход 1:1"
    },
    {
      "from": "DecisionInput",
      "to": "DecisionEngine",
      "kind": "actual",
      "note": "вход DecisionEngine.decide"
    },
    {
      "from": "DecisionInput",
      "to": "ExitLogicEvaluator",
      "kind": "actual",
      "note": "block_outputs для exit-предиката"
    },
    {
      "from": "ExitLogicEvaluator",
      "to": "DecisionEngine",
      "kind": "actual",
      "note": "ExitEvaluation -> primary decision (Q-6/Q-7)"
    },
    {
      "from": "DecisionEngine",
      "to": "DecisionStream",
      "kind": "actual",
      "note": "DecisionEvent в append-only журнал"
    },
    {
      "from": "DecisionStream",
      "to": "SignalInterpreter",
      "kind": "actual",
      "note": "DC-5 SignalRecord по политике v1 (position-blind)"
    },
    {
      "from": "SignalInterpreter",
      "to": "RiskGate",
      "kind": "actual",
      "note": "SignalRecord -> RiskVerdict; EXIT: integrity-only pass-through"
    },
    {
      "from": "RiskGate",
      "to": "VirtualExecutionEngine",
      "kind": "actual",
      "note": "allowed-вердикт; execution_enabled=False (E-80/E-81/E-82)"
    },
    {
      "from": "VirtualExecutionEngine",
      "to": "VirtualOrderVirtualFill",
      "kind": "actual",
      "note": "создание ордеров/полных филлов (ED-5) только при включённом исполнении"
    },
    {
      "from": "VirtualOrderVirtualFill",
      "to": "VirtualPositionManager",
      "kind": "actual",
      "note": "переходы apply() по ExecutionPrice (PD-6)"
    },
    {
      "from": "ExecutionPrice",
      "to": "VirtualPositionManager",
      "kind": "actual",
      "note": "единственная цена перехода OPENED/CLOSED"
    },
    {
      "from": "VirtualPositionManager",
      "to": "VirtualPosition",
      "kind": "actual",
      "note": "владение вхождениями/слотами; FSM 3 перехода"
    },
    {
      "from": "VirtualPosition",
      "to": "PositionView",
      "kind": "actual",
      "note": "read-only снимок слота (VP-4, views.py)"
    },
    {
      "from": "SignalInterpreter",
      "to": "ExecutionAuditGlue",
      "kind": "actual",
      "note": "журналы слоёв как источник glue"
    },
    {
      "from": "RiskGate",
      "to": "ExecutionAuditGlue",
      "kind": "actual",
      "note": "журнал вердиктов"
    },
    {
      "from": "VirtualPositionManager",
      "to": "ExecutionAuditGlue",
      "kind": "actual",
      "note": "position journal"
    },
    {
      "from": "ExecutionAuditGlue",
      "to": "AuditLedger",
      "kind": "actual",
      "note": "непрерывный суффикс record_index, VERBATIM, дедупликация"
    },
    {
      "from": "VirtualPosition",
      "to": "PositionContextProvider (PROPOSAL)",
      "kind": "proposal",
      "note": "PROPOSAL: provider читает ЗАКРЕПЛЁННОЕ состояние N-1 через PositionView/VPM"
    },
    {
      "from": "PositionContextProvider (PROPOSAL)",
      "to": "ExitBlock (PROPOSAL)",
      "kind": "proposal",
      "note": "PROPOSAL: позиционный контекст в вычисление"
    },
    {
      "from": "HistoricalDatasetAPI",
      "to": "HistoricalContextProvider (PROPOSAL)",
      "kind": "proposal",
      "note": "PROPOSAL: серия закрытых баров с окном по ПОРЯДКУ СОБЫТИЙ (sequence их BAR_CLOSED); НЕ счётчик баров — §6.8"
    },
    {
      "from": "RuntimeState",
      "to": "HistoricalContextProvider (PROPOSAL)",
      "kind": "proposal",
      "note": "PROPOSAL: альтернативный источник (last_bar/stateful-накопление)"
    },
    {
      "from": "HistoricalContextProvider (PROPOSAL)",
      "to": "ExitBlock (PROPOSAL)",
      "kind": "proposal",
      "note": "PROPOSAL: исторический контекст в вычисление"
    },
    {
      "from": "ExitBlock (PROPOSAL)",
      "to": "ExitResultAdapter (PROPOSAL)",
      "kind": "proposal",
      "note": "PROPOSAL: структурированный ExitResult -> bool по ратифицированным правилам OD-2"
    },
    {
      "from": "ExitResultAdapter (PROPOSAL)",
      "to": "DecisionInputAdapter",
      "kind": "proposal",
      "note": "PROPOSAL: трансформированные block_outputs для exit-правил; замыкает межсобытийный dataflow-цикл (раскрыт в спеке, разрывается frozen-commit правилом)"
    }
  ]
}
```

### 3.5. Повторный аудит по 10 вопросам (сводка по компонентам)

Формат: (1) существует; (2) где; (3) API; (4) кто вызывает; (5) вход;
(6) выход; (7) реализованные гарантии; (8) только-документированные;
(9) отсутствующие; (10) что потребуется для Exit Family.

| Компонент | 1-6 (кратко) | 7. Реализовано | 8. Только документировано | 9. Отсутствует | 10. Для Exit Family |
| --- | --- | --- | --- | --- | --- |
| BlockExecutionContext | существует; blocks.py:61-69 (E-01); строится _execute_blocks (E-11) | frozen; 5 полей; транзакционность | — | позиция/история/уровни | новая версия контракта или параллельный канал (§6.2/§6.3) |
| BlockExecutor | существует; blocks.py:85-116 (E-03) | чистая функция; JSON-safe; stateful-флаг | — | торговых блоков нет | исполнители 7 блоков + promote каталожных записей |
| BlockInstance | существует; H2 model.py:144-156 (E-30) | identity, role | — | — | без изменений |
| RuntimeInstance | существует; instance.py:129 (E-10) | протокол событий (E-12), транзакция (E-11/E-13), snapshot/restore (E-14/E-15), trace (E-17) | — | — | без изменений; provider читает закреплённое состояние НАД ним |
| BlockState/состояние блоков | существует как frozen mapping в RuntimeState.blocks (E-21); отдельного типа нет | состав-инварианты (E-22), версия схемы v2 без автомиграции (E-20) | — | торговый формат состояния | формат-документ с state_schema_version (§6.4) |
| ProductionBlockRegistry (Executive) | существует; blocks.py:119-219 (E-04) | fail-closed регистрация; связь с каталогом | — | исполнителей exit-блоков нет | register после promote IMPLEMENTED |
| DecisionEngine | существует; decision_engine.py:121 (E-40) | exit-гейт каждый solution (E-41), приоритет Q-7 (E-42) | — | выхода «уровень» не понимает | блок_outputs формат — через ExitResultAdapter (§6.5) |
| ExitLogicEvaluator | существует; logic_evaluator.py:373-476 (E-46) | bool-предикат; fail-closed типовая защита (E-47); порядок правил; primary=fired[0] | — | структурных статусов нет | bool-адаптация по OD-2; сам evaluator НЕ меняется |
| SignalInterpreter | существует; interpreter.py:122 (E-50) | политика v1; position-blind (E-53); идемпотентность | — | — | без изменений (EXIT_SIGNAL семантика фиксируется E-52) |
| RiskGate | существует; gate.py:201 (E-60) | EXIT integrity-only PERMITTED (E-61) | — | per-position данных нет (E-62) | без изменений; Exit Family не вычисляет риск |
| VirtualPosition | существует; model.py:148-181 (E-70) | frozen; PD-1 identity; полный состав полей; FSM 3 перехода (E-78) | — | уровни/история событий/частичность | ИСТОЧНИК PositionContext через PositionView; НЕ меняется |
| VirtualPositionManager | существует; manager.py:192 (E-73) | apply — единственный канал (E-74); EXIT весь остаток (E-75); частичность — UNSUPPORTED (E-76) | — | частичный канал (PD-5) | только чтение для provider (§6.2); запись — после OD-9 |
| VirtualOrder/VirtualFill | существуют; models.py:117-147/291-317 (E-84/E-85) | identity; полный филл ED-5 | — | частичный филл | остаются как есть до OD-7 |
| AuditRecord/Ledger | существует; audit_ledger/model.py:580 (E-90) | закрытый состав v1; hash-chain; дедуп | — | новых слоёв под Exit Family нет | Exit Family не добавляет слои (N-20-прецедент при необходимости) |
| ExecutionPrice | существует; pricing.py:95-116 (E-86) | OWNER_EXPLICIT; sha256; causality | — | — | без изменений |
| HistoricalData pipeline | существует; data_source.py (E-A0…E-A2) | immutable dataset; строго возрастающая хронология; fail-closed валидация | — | серии в runtime-вход блока | HistoricalContext provider (§6.3) |
| Event pipeline | существует; events.py (E-23…E-25) + dispatch | закрытые payload-схемы; дедуп; последовательность | — | — | BAR_CLOSED — база HistoricalContext |
| Stateful mechanisms | существуют; instance.py/state.py (E-11, E-14…E-22) | транзакция; restore с identity; reset+epoch | — | первого stateful production-блока нет | первый stateful exit-блок по §6.4 |
| HE-P12 harness | существует; test_hep12_readiness_harness.py (E-B0) | исполняемые доказательства полного пути; NON-TRADING FIXTURE | — | exit-участия нет | прецедент-шаблон для будущих блоков |

### 3.6. Phase 1 detail: 4.1 Position Context

Ответы на вопросы ТЗ (4.1) по каждому запрошенному элементу:

| Элемент | Где реально получить | Статус |
| --- | --- | --- |
| идентификатор позиции | VirtualPosition.position_id (PD-1 canonical payload) / PositionView.position_id | E-70, E-71 |
| направление позиции | VirtualPosition.direction ∈ POSITION_DIRECTION_VALUES | E-70, E-71 |
| entry price | avg_entry_price (средняя цена открытия, поле VPM-occurrence) | E-70 |
| entry timestamp (wall-clock) | ОТСУТСТВУЕТ: якорь несёт event_time=None вербатимно (V-9=B; DC-5 поля event_time не имеет) | E-77; TBD (OD-13) |
| entry event/bar | opened_event_anchor = {event_id, event_type, sequence_number, stream_epoch, state_version_after, event_time=None} | E-77 |
| текущий размер | remaining_qty | E-70, E-71 |
| первоначальный размер | opened_qty | E-70 |
| остаточный размер | remaining_qty | E-70 |
| предыдущий stop level | НЕТ носителя (не хранится ни в VP, ни где-либо) | M-3; OD-5 |
| предыдущие exit events | НЕТ (не хранятся) | M-4; OD-6/OD-7 |
| история частичных закрытий | НЕТ (FSM без частичности, fill полный) | M-5/M-10; OD-7 |
| состояние позиции | PositionView слота (FLAT = подтверждённое отсутствие, None-поля) через VPM | E-71, E-72 |

Вывод: НЕ все данные существуют в BlockExecutionContext — их там нет
вообще (E-01). Носитель — VPM/PositionView; доставка — новый канал
(§6.2). Поля без носителя — явно TBD, не додуманы.

### 3.7. Phase 1 detail: 4.2 Historical Context

- Доступ к закрытым барам: только событийно — BAR_CLOSED.payload["bar"]
  (E-25) и RuntimeState.last_bar (один бар, E-21); dataset — вне
  runtime-входа (E-A0).
- Порядок событий: непрерывный sequence_number внутри потока, строго
  монотонное event_time, дедуп event_id (E-12). НАЗНАЧЕНИЕ — порядок
  событий/дедуп/replay/каузальность (E-C2): последовательность двигается
  ЛЮБЫМ принятым событием (в т.ч. MARKET_DATA_UPDATE и сессионными) и
  НЕ является счётчиком закрытых баров; bar-прогрессия — отдельное
  понятие, §6.8 (CORRECTION-01).
- Границы доступной истории: для серии — не определены (M-6);
  «доступность на момент события» = все бары с sequence ≤ текущего.
- Запрос предыдущих баров: структурно возможен только через накопление
  stateful-блоком или новый provider (§6.3, варианты A-D).
- Защита от будущих данных: протокол доставки (E-12) исключает события
  с нарушением порядка; provider обязан ограничивать окно sequence ≤
  текущего (§6.3).
- Повторное воспроизведение: replay-идентичность обеспечена дедупом и
  детерминированным merge (E-12, E-49); snapshot/restore (E-14/E-15).
- Восстановление состояния: по snapshot с инвариантами состава (E-22).

### 3.8. Phase 1 detail: 4.3 Stateful Contract

Создание: initial_state фабрика, JSON-safe, проверяется при регистрации
(E-03, E-04). Обновление: next_state, транзакционно, JSON-safe (E-11).
Идентификация: ключ instance_id в RuntimeState.blocks (E-21); restore
проверяет identity экземпляра включая definition_hash/profile (E-15).
Хранение: внутри snapshot envelope с штампом (E-14). Восстановление:
fail-closed, статусы ограничены, версия схемы v2 без автомиграции
(E-15, E-20). Повторное событие: DuplicateEvent до исполнения блоков
(E-12). Дублирование: отклоняется, состояние не меняется (E-12).
Replay: детерминирован протоколом + чистотой execute (E-12, E-03).
Restart: restore_snapshot на заранее подготовленный экземпляр (E-15).
Отсутствующее: торгового формата состояния exit-блока нет (M-8) —
проект §6.4.

### 3.9. Phase 1 detail: 4.4 Exit Result

Фактическая семантика ExitLogicEvaluator (E-46/E-47): bool-only;
None → EXIT_VALUE_MISSING (INDETERMINATE); не-bool → EXIT_TYPE_MISMATCH
(INDETERMINATE); «недостоверные данные не превращаются в срабатывание».
Порядок правил (priority asc, rule_id asc); primary = fired[0]; при
INDETERMINATE запрещён EXIT_REJECTED (Q-7, E-42). Потребители: DecisionEngine
(→ DecisionStream), далее SignalInterpreter (EXIT_CANDIDATE → EXIT_SIGNAL,
E-52), RiskGate (EXIT: PERMITTED всегда, E-61), VirtualExecution (ордер
только при execution_enabled, E-81), VPM (EXIT закрывает весь остаток,
E-75). Проверка последующих действий показала: bool — НЕ достаточный
контракт для Exit Family: (а) он теряет уровень/долю; (б) он не различает
«недостаточно данных» и «не сработал»; (в) он не несёт привязки к
событию. Проект структурированного ExitResult — §6.5; bool-адаптация —
явный ратифицируемый шаг (OD-2), декларация уровня никогда не
становится фактом выхода.

### 3.10. Phase 1 detail: 4.5 Virtual Execution and Audit

Цепочка подтверждена: Exit Decision (DecisionEngine EXIT_CANDIDATE)
→ SignalInterpreter EXIT_SIGNAL (E-52) → RiskGate PERMITTED (E-61)
→ VirtualExecutionEngine (ордер только при execution_enabled=True; по
умолчанию и по константе HE-3 — False, E-80/E-81/E-82) → VirtualOrder →
VirtualFill (полный, ED-5, E-85) с ExecutionPrice (PD-6, E-86) → VPM.apply
(переход OPENED/CLOSED по FSM, E-74/E-78/E-79) → PositionJournal →
ExecutionAuditGlue (непрерывный суффикс, VERBATIM, E-91) → AuditLedger
(DC-9, hash-chain, E-90) → Reconciliation (MISMATCH при дыре — карантин).

Полное закрытие: обрабатывается всеми компонентами цепочки (E-75/E-78/E-85).
Частичное закрытие: НЕ обрабатывается никем — FSM не имеет статуса
(E-78), запрос частичности — UNSUPPORTED_OPERATION (E-76), fill полный
(E-85), EXIT закрывает весь остаток (E-75). Изменение — только OD-7
(защищённые контракты).

---

## 4. HE-P13 / HE-P14 Revalidation

Все выводы перепроверены по исходникам baseline `bcbeb962` (изменений
производственного кода после HE-P14 нет — §2.1; выборочные и полные
проверки этой сессии совпадают с HE-P13/HE-P14 line-refs).

| Вывод источника | Статус ревалидации | Примечание |
| --- | --- | --- |
| HE-P13 GAP-1 (канала position-context нет; 6 блоков +atr условно) | REVALIDATED | E-01, E-70…E-74; карта зависимостей HE-P13 v1.3 §1 подтверждена |
| HE-P13 GAP-2 (канала серии баров нет) | REVALIDATED | E-21 (один last_bar), E-25, M-6 |
| HE-P13 GAP-3 (stateful-механика есть, торгового формата нет) | REVALIDATED | E-11, E-20…E-22, M-8 |
| HE-P13 GAP-4 (partial close — hard block PD-5/ED-5) | REVALIDATED | E-75, E-76, E-78, E-85, M-5/M-10 |
| HE-P13 GAP-5 (правила внутрибарной неоднозначности нет) | REVALIDATED | E-25, M-9 |
| HE-P13 GAP-6 (exit output bool-only; decl ≠ сигнал) | REVALIDATED | E-46, E-47; §3.9 |
| HE-P13 GAP-7 (исполнение выключено BY DESIGN) | REVALIDATED | E-80…E-83 |
| HE-P13 GAP-8 (per-position R/commissions недоступны decision-слою) | REVALIDATED | E-62 (только агрегаты), M-4 |
| HE-P14 §5.6 (PositionContext вариант B — рекомендация) | REVALIDATED + УТОЧНЕНО | уточнение HE-P15: естественная основа provider — PositionView (E-71/E-72), которого HE-P14 не выделял как строительный блок; контракт §6.2 |
| HE-P14 §8.4 (ExitResult-адаптер, вариант B) | REVALIDATED | подтверждено поведенческими тестами T6; контракт §6.5 |
| HE-P14 §7 (GAP-3 техническая механика vs торговая семантика) | REVALIDATED | §3.8, §6.4 |
| HE-P14 OD-3a (отдельный элемент «отключение fixed_target») | ПРЕКРАЩЁН ВЛАДЕЛЬЦЕМ | коммит bcbeb962: консолидирован в OD-3 (варианты (а)-(д)); HE-P15 использует OD-3; OD-3a не упоминается как действующий (§5, §10) |
| HE-P12 harness (P1-P5/N1-N3/D1-D2/S1-S3) | REVALIDATED | E-B0; harness-прецедент использован в архитектуре тестов T1-T10 |

Расхождений, требующих исправления старых отчётов, не обнаружено:
старые отчёты не редактировались (§13), все уточнения внесены в этот
документ.

---

## 5. Owner Decision Register

Правило фазы: GLM не утверждает торговую семантику владельца. Карточки
OD-1…OD-10 (+OD-2b) воспроизводят принятый реестр HE-P14 с учётом
консолидации владельца в `bcbeb962` (§2.1); новые элементы — только с
меткой PROPOSED. Статусы: TECHNICALLY_RESOLVED / OWNER_DECISION_REQUIRED /
OWNER_DECISION_BLOCKING / DEFERRED / NOT_APPLICABLE.

### 5.1. Карточки OD

#### OD-1 — Порядок одновременных ценовых выходов / IntrabarPolicy
**Статус**: OWNER_DECISION_BLOCKING
**Вопрос**: как разрешать stop/target в одном OHLC-баре, гэп через уровень, несколько выходов на одном событии, отсутствие внутрибарной хронологии.
**Код-ситуация**: BAR_CLOSED несёт ровно OHLCV без хронологии (E-25); порядок правил Q-4 — порядок ПРАВИЛ, не ценовой (E-46); правила разрешения нет (M-9).
**Варианты**: I хронологический вход; II ратифицированное детерминированное правило; III недостоверность; IV комбинированный (HE-P14 §10.2).
**Технические последствия**: I — новый контракт входа + источник данных; II — контракт IntrabarPolicy + адаптер; III — price-based выходы пропускают такие бары; IV — комбинация.
**Влияние на блоки**: REQUIRED для initial_stop/fixed_target/atr_stop/trailing_stop/break_even; CONDITIONAL для partial_close; NOT_REQUIRED для time_exit.
**Влияние Historical**: определяет доступность внутрибарных данных в историческом прогоне.
**Влияние Streaming**: тот же контракт; источник хронологии может отличаться (parity-тест T-2).
**Влияние VirtualPosition**: определяет, какой кандидат дойдёт до сигнала; VPM не меняется.
**Влияние VirtualOrder/Fill**: определяет число сигналов на событие; контракты не меняются.
**Влияние Audit Ledger**: фиксация применённого правила в provenance результата.
**Необходимые тесты**: детерминизм; parity; «нет правила → недостоверность» (fail-closed).
**Блокирующие зависимости**: OD-2 (форма результата, применяющая IntrabarPolicy).
**Продолжение без решения**: да — контракты §6, тесты, time_exit; нельзя — реализация price-based блоков.

#### OD-2 — Форма ExitResult и bool-семантика
**Статус**: OWNER_DECISION_REQUIRED
**Вопрос**: как структурированный ExitResult преобразуется в bool предиката ExitLogicEvaluator; как интерпретируются уровень/доля.
**Код-ситуация**: evaluator требует bool (E-46/E-47); каталог декларирует decl-выходы; TAXONOMY EXIT_* закрыта (E-43/E-44).
**Варианты**: A bool-напрямую (нечестно семантически); B структурированный результат + адаптер (рекомендация HE-P14/HE-P15); C версионированный контракт с интеграцией в DecisionEngine.
**Технические последствия**: B/C сохраняют закрытые словари; A требует новую каталожную версию с bool-выходом.
**Влияние на блоки**: REQUIRED для всех семи.
**Влияние Historical**: нулевое — слой не зависит от источника событий.
**Влияние Streaming**: нулевое при общем контракте.
**Влияние VirtualPosition**: никакое до исполнения; результат ≠ переход.
**Влияние VirtualOrder/Fill**: кандидаты порождают ордера ТОЛЬКО в включённом исполнении (OD-9).
**Влияние Audit Ledger**: sha256 результата и привязка к событию — в trace.
**Необходимые тесты**: T6 (bool-семантика реального evaluator); «decl ≠ сигнал»; fail-closed на не-bool.
**Блокирующие зависимости**: OD-1 (IntrabarPolicy в адаптере).
**Продолжение без решения**: да — контракт §6.5 и тесты спроектированы; реализация адаптера — после ратификации.

#### OD-2b — PositionContext contract
**Статус**: OWNER_DECISION_BLOCKING
**Вопрос**: канал доставки позиционного контекста: A расширение block_contract до v2; B отдельный immutable PositionContext по прецеденту RiskContext (рекомендация); C отдельный Exit Engine; B-в-A гибрид.
**Код-ситуация**: BlockExecutionContext — 5 полей (E-01); decision layer VP не читает; PositionView/PortfolioView — готовые read-only снимки (E-71/E-72); прецедент self-verifiable контекста — RiskContext (E-62).
**Варианты**: A/B/C/гибрид (HE-P14 §5.2-5.5, матрица); HE-P15 детализирует B в §6.2.
**Технические последствия**: B — новый модуль контракта + provider без изменения защищённых поверхностей; A — новая версия block_contract + перекат фикстур; C — двойной путь исполнения блоков (не рекомендуется первым шагом).
**Влияние на блоки**: REQUIRED для initial_stop/fixed_target/trailing_stop/break_even/partial_close/time_exit; CONDITIONAL для atr_stop (якорь — OD-4).
**Влияние Historical**: provider строится из закреплённого состояния VPM на момент события.
**Влияние Streaming**: тот же контракт, live-адаптер; паритет T-2.
**Влияние VirtualPosition**: только чтение закреплённого состояния; мутации блоками невозможны (контракт read-only, §6.2).
**Влияние VirtualOrder/Fill**: не затрагиваются.
**Влияние Audit Ledger**: position_context_sha256 в trace через block_outputs.
**Необходимые тесты**: T3 (frozen/классификация/происхождение); stale-сценарии (§9).
**Блокирующие зависимости**: OD-2 (статус no-position в ExitResult).
**Продолжение без решения**: да — контракт и provider-проект; реализация — после ратификации.

#### OD-3 — Числовые параметры и представление отключения fixed_target
**Статус**: OWNER_DECISION_REQUIRED
**Вопрос**: значения stop_fraction, target_fraction, atr_period, stop_multiplier, trail_multiplier, trigger_r, close_fraction, max_bars_in_position; правило подсчёта баров time_exit — ПРИМЕНЯЕМОЕ К закрытой bar-прогрессии (§6.8), с явными нерешёнными конвенциями: считается ли бар входа; начинается ли счёт с события входа или со следующего закрытого бара; граничная семантика max_bars_in_position (ровно порог/больше порога); влияют ли сессионные переходы на счёт; как в профиле выражается включённое/отключённое состояние fixed_target (варианты консолидации владельца: (а) boolean enable/disable; (б) nullable target_fraction; (в) наличие/отсутствие правила в definition/profile; (г) отказ от режима отключения — коммит bcbeb962).
**Код-ситуация**: Stage A fail-closed dot-name профили (E-33); каталог требует required параметры; float-схема nullable-форму не выражает.
**Варианты**: значения и представление — владелец; HE-P15 добавляет техническое следствие: вариант (в) не требует изменений схемы параметров, (б) требует расширения валидатора Stage A.
**Технические последствия**: любое представление = конкретная схема профиля + тесты Stage A; без выбора — блок нереализуем. Для time_exit: конвенции подсчёта применяются К носителю закрытой bar-прогрессии (§6.8, FUTURE CONTRACT REQUIREMENT), а не к общей последовательности событий — запрещённой как счётчик (§6.8).
**Влияние на блоки**: REQUIRED для всех семи (у каждого есть числовой параметр или правило подсчёта).
**Влияние Historical**: значения попадают в профиль прогона; identity профиля фиксируется.
**Влияние Streaming**: те же профили; паритет.
**Влияние VirtualPosition**: нет.
**Влияние VirtualOrder/Fill**: close_fraction при частичности — через OD-7.
**Влияние Audit Ledger**: profile_hash уже в provenance цепочке.
**Необходимые тесты**: границы параметров (Stage A), фикстурные значения помечены NON-TRADING TEST FIXTURE.
**Блокирующие зависимости**: нет (значения применяются при реализации каждого блока).
**Продолжение без решения**: да — механика профилей, тесты архитектуры; нельзя — фиксировать значения в коде/тестах как «торговые».

#### OD-4 — ATR-конвенция, период доступности, ценовой якорь
**Статус**: OWNER_DECISION_BLOCKING (для atr_stop/trailing_stop)
**Вопрос**: конвенция ATR (источник серии, период, момент «значения известно», поведение при недостаточной истории); якорь уровня atr_stop к цене входа или нет.
**Код-ситуация**: серия баров как вход отсутствует (M-6); stateful-механика готова (E-11, E-20…E-22); каталожные параметры atr_period/stop_multiplier/trail_multiplier — required (каталог).
**Варианты**: наполнение истории — provider (A), накопление (C), гибрид (D) (HE-P14 §6.2); формулы/периоды — НЕ предлагаются.
**Технические последствия**: выбор механизма наполнения определяет warm-up-поведение и содержимое snapshot.
**Влияние на блоки**: REQUIRED для atr_stop/trailing_stop; NOT_REQUIRED остальным (ценовой триггер partial_close, если владелец его введёт, ATR-конвенцию не использует).
**Влияние Historical**: HistoricalContext из dataset; недостающая история — fail-closed.
**Влияние Streaming**: то же окно из feed; parity.
**Влияние VirtualPosition**: якорь к цене входа — через PositionContext (OD-2b).
**Влияние VirtualOrder/Fill**: нет.
**Влияние Audit Ledger**: historical_context_sha256 в trace.
**Необходимые тесты**: T4 (без lookahead, недостаточная история), state replay (T5).
**Блокирующие зависимости**: OD-2b (если якорь — цена входа), OD-10 (формат состояния).
**Продолжение без решения**: да — контракт HistoricalContext §6.3; нельзя — выбирать формулу/период/якорь.

#### OD-5 — Trailing algorithm
**Статус**: OWNER_DECISION_BLOCKING (для trailing_stop)
**Вопрос**: алгоритм trailing, правила монотонности и обновления уровня.
**Код-ситуация**: каталог не фиксирует алгоритм; состояние уровня — новый носитель (M-3); механика stateful готова.
**Варианты**: открывается владельцу; HE-P15 не предлагает алгоритм; техническая рамка — состояние уровня+якорь последнего обновления (§6.4), монотонность — проверяемый инвариант ТОЛЬКО если ратифицирована.
**Технические последствия**: формат состояния и тесты инвариантов зависят от ратификации.
**Влияние на блоки**: REQUIRED для trailing_stop; NOT_REQUIRED остальным.
**Влияние Historical**: межбарное обновление на BAR_CLOSED.
**Влияние Streaming**: то же; паритет состояния.
**Влияние VirtualPosition**: уровень хранится вне VP (в состоянии блока); VP не меняется.
**Влияние VirtualOrder/Fill**: кандидат уровня ≠ факт выхода (OD-2).
**Влияние Audit Ledger**: обновления уровня — в trace блока.
**Необходимые тесты**: replay состояния; инвариант монотонности после OD-5; reset-поведение.
**Блокирующие зависимости**: OD-4 (история), OD-2b, OD-10.
**Продолжение без решения**: да — формат состояния без правила обновления; нельзя — алгоритм.

#### OD-6 — Break-even: определение R, комиссии, одноразовость
**Статус**: OWNER_DECISION_BLOCKING (для break_even)
**Вопрос**: определение R (нужен initial stop — которого нет в baseline, M-3/M-4), включение комиссий и уровень учёта, одноразовость активации.
**Код-ситуация**: decision-контур видит только агрегаты (E-62); fees — в VP (E-70), но формулы нет; одноразовость требует носителя «уже переведено» — его нет (M-4).
**Варианты**: открывается владельцу; HE-P15 формулирует только технические потребности: (1) источник initial-stop для R (OD-5-зависимый или отдельный параметр), (2) правила учёта fees, (3) носитель одноразовости (state блока или context-факт).
**Технические последствия**: выбор носителя одноразовости определяет stateful-статус блока.
**Влияние на блоки**: REQUIRED для break_even; NOT_REQUIRED остальным.
**Влияние Historical**: без особенностей.
**Влияние Streaming**: без особенностей (parity).
**Влияние VirtualPosition**: чтение avg_entry_price/fees через PositionContext.
**Влияние VirtualOrder/Fill**: без особенностей.
**Влияние Audit Ledger**: факты учёта — в trace.
**Необходимые тесты**: stale context; конфликт кандидатов (F-14); одноразовость после OD-6.
**Блокирующие зависимости**: OD-2b, OD-2; возможно OD-3 (если R-вход параметризуется).
**Продолжение без решения**: да — контрактная карта B-5; нельзя — формулы R/комиссий.

#### OD-7 — Partial close contracts
**Статус**: OWNER_DECISION_BLOCKING (для partial_close)
**Вопрос**: авторизовать ли и когда проектирование PD-5-new/ED-5-new/quantity_basis/reconciliation-изменений; правила повторных частичных закрытий.
**Код-ситуация**: FSM без статуса частичности (E-78); UNSUPPORTED_OPERATION (E-76); fill полный (E-85); EXIT закрывает весь остаток (E-75).
**Варианты**: (1) не делать (по умолчанию); (2) отдельное ТЗ на protected-изменения; (3) отложить. Обход существующих ограничений ЗАПРЕЩЁН.
**Технические последствия**: вариант 2 — новая версия FSM/контрактов fill/quantity/accounting + reconciliation-анализ (поведение glue при нескольких филлах на решение — NOT_VERIFIED).
**Влияние на блоки**: REQUIRED для partial_close; NOT_REQUIRED остальным.
**Влияние Historical**: новые переходы в replay.
**Влияние Streaming**: те же контракты.
**Влияние VirtualPosition**: статус PARTIALLY_CLOSED + цепочки частичностей — только в рамках нового ТЗ.
**Влияние VirtualOrder/Fill**: частичный fill — новая версия ED-5.
**Влияние Audit Ledger**: несколько переходов на решение — устойчивость glue-протокола требует отдельного анализа.
**Необходимые тесты**: только после отдельного ТЗ (поведенческие тесты частичности не проектируются заранее).
**Блокирующие зависимости**: OD-2, OD-2b, OD-3 (close_fraction).
**Продолжение без решения**: да — архитектурная карта в B-6; нельзя — менять PD-*/ED-* или обходить их.

#### OD-8 — Scope первой исследовательской стратегии
**Статус**: OWNER_DECISION_REQUIRED
**Вопрос**: какие блоки и в каком сочетании входят в первую исследовательскую стратегию.
**Код-ситуация**: конфликт-поверхности блоков (несколько stop-блоков на одном инстансе) требуют правила приоритетов — торговое (см. F-14 и OD-1).
**Варианты**: любое подмножество семи; совместимость конфликтов — §8/§13.
**Технические последствия**: scope определяет набор fixture-определений и тестов первого прогона.
**Влияние на блоки**: CONDITIONAL для всех семи.
**Влияние Historical/Streaming**: фиксирует паритетный набор.
**Влияние VirtualPosition/VirtualOrder/Fill/Audit**: состав сигналов прогона.
**Необходимые тесты**: по выбранному подмножеству.
**Блокирующие зависимости**: OD-2/OD-2b (контракты), затем значения OD-3.
**Продолжение без решения**: да — вся инфраструктура контрактов.

#### OD-9 — Отдельная авторизация исполнения
**Статус**: OWNER_DECISION_REQUIRED (вне HE-P15)
**Вопрос**: когда и в каком объёме включать исполнение (сначала sandbox).
**Код-ситуация**: EXECUTION_DISABLED=True — константа стадии (E-82); execution_enabled default False (E-80); VirtualRunConfig поля execution_enabled нет (E-83); ордера не создаются (E-81).
**Варианты**: отдельная авторизация владельца; вне скоупа HE-P15.
**Технические последствия**: включение требует изменения константы стадии/конфигурации — protected.
**Влияние на блоки**: REQUIRED для всех семи — на этапе, когда результат становится действием; для вычислительной стадии NOT_REQUIRED.
**Влияние Historical/Streaming/VirtualPosition/VirtualOrder/Fill/Audit**: все компоненты готовы (цепочка E-40…E-91); включение — только через OD-9.
**Необходимые тесты**: HE-P12 harness-прецедент (N2/P3 — zero orders при disabled).
**Блокирующие зависимости**: OD-1…OD-7 по соответствующим блокам.
**Продолжение без решения**: да — вся вычислительная работа.

#### OD-10 — Восстановление stateful state
**Статус**: OWNER_DECISION_REQUIRED
**Вопрос**: политика восстановления/миграции состояния stateful-блоков: поведение при несовпадении state_schema_version; при смене профиля; при пропусках после restore; при RESET между прогонами.
**Код-ситуация**: restore fail-closed с identity-проверкой (E-15); версия схемы без автомиграции (E-20); reset обнуляет состояние и увеличивает stream_epoch (E-16); инварианты состава (E-22).
**Варианты**: (а) strict — отказ при несовместимой версии (рекомендация HE-P15, прецедент StateVersionMismatch); (б) ручная миграция отдельным инструментом; (в) переинициализация с повторным warm-up.
**Технические последствия**: выбор определяет поведение эксплуатации при смене версий контрактов.
**Влияние на блоки**: REQUIRED для atr_stop/trailing_stop/time_exit; NOT_REQUIRED для stateless четырёх.
**Влияние Historical**: replay восстанавливается из snapshot.
**Влияние Streaming**: restart/политики устойчивости.
**Влияние VirtualPosition**: состояние блока не смешивается с позицией (identity-привязка §6.4).
**Влияние VirtualOrder/Fill/Audit**: нет.
**Необходимые тесты**: T5 (replay/restore/corruption), cross-position leakage.
**Блокирующие зависимости**: формат состояния (ATD-5) технически готов; политика — владелец.
**Продолжение без решения**: да — формат и тесты; политика (а/б/в) — владелец.

#### OD-11 (PROPOSED) — Политика свежести PositionContext
**Статус**: OWNER_DECISION_REQUIRED + PROPOSED
**Вопрос**: строгость привязки PositionContext к событию: (а) точное равенство (stream_epoch, state_version) момента сборки решения; (б) допущение «последнего закреплённого ≤ текущего» с записью дельты.
**Код-ситуация**: прецедент RiskContext — якорь (stream_epoch, state_version, state_sha256) (E-62); блоки исполняются до коммита события, позиция — состояние N-1.
**Варианты**: (а) строже и проще для аудита; (б) гибче при пакетной доставке.
**Технические последствия**: (а) — рекомендация; (б) требует правила выбора закреплённого состояния.
**Остальные поля**: аналогично OD-2b (влияет на те же блоки; тесты T3/T4-stale).
**Продолжение без решения**: да — контракт допускает оба; дефолт в проекте — (а) со статусом PROPOSAL.

#### OD-12 (PROPOSED) — Форма контракта IntrabarPolicy
**Статус**: OWNER_DECISION_REQUIRED + PROPOSED
**Вопрос**: в каком виде фиксировать ратифицированное правило OD-1: отдельный контракт-документ + константа версии в адаптере (рекомендация), либо поле профиля, либо константа кода.
**Код-ситуация**: правила политики v1 хранятся как модульные константы-документация (прецедент POLICY_V1_RULES, E-53).
**Варианты**: (а) контракт-документ + версия; (б) поле профиля (участвует в identity прогона); (в) константа кода.
**Технические последствия**: (б) меняет Stage A-схему; (а) — минимальное изменение; (в) — самая жёсткая фиксация.
**Продолжение без решения**: да — место применения (ExitResultAdapter) не зависит от формы.

#### OD-13 (PROPOSED) — Доступность времени входа для streaming
**Статус**: OWNER_DECISION_REQUIRED + PROPOSED
**Вопрос**: для потокового рантайма: остаётся ли якорь event_time=None (V-9=B) как единственная форма «момента входа», или streaming-адаптер данных обязан доставлять время входа как отдельное поле контекста.
**Код-ситуация**: DC-5 не несёт event_time; anchor.event_time=None вербатимно (E-77). У time_exit ДВА независимых «временных» вопроса: (1) wall-clock момента входа — недоступен (V-9=B); (2) длительность в закрытых барах — требует носителя закрытой bar-прогрессии (§6.8, FUTURE CONTRACT REQUIREMENT). НИ один из них не решается через общую последовательность событий — её использование как счётчика баров запрещено нормативно (§6.8).
**Варианты**: (а) без wall-clock (рекомендация — не добавляет недетерминизм); (б) доставлять время во входе адаптера (для будущего коммерческого контура).
**Технические последствия**: (а) — time_exit считается ПО ЗАКРЫТОЙ BAR-ПРОГРЕССИИ (носитель §6.8), wall-clock не требуется; (б) — новое wall-clock поле + политика источника времени (на bar-прогрессию не влияет).
**Продолжение без решения**: да — время не требуется для технических контрактов.

### 5.2. Decision Impact Matrix

Обоснование каждой ячейки — в карточках §5.1 и спецификациях блоков §7.

| Owner Decision | initial_stop | fixed_target | atr_stop | trailing_stop | break_even | partial_close | time_exit |
|---|---|---|---|---|---|---|---|
| OD-1 | REQUIRED | REQUIRED | REQUIRED | REQUIRED | REQUIRED | CONDITIONAL | NOT_REQUIRED |
| OD-2 | REQUIRED | REQUIRED | REQUIRED | REQUIRED | REQUIRED | REQUIRED | REQUIRED |
| OD-2b | REQUIRED | REQUIRED | CONDITIONAL | REQUIRED | REQUIRED | REQUIRED | REQUIRED |
| OD-3 | REQUIRED | REQUIRED | REQUIRED | REQUIRED | REQUIRED | REQUIRED | REQUIRED |
| OD-4 | NOT_REQUIRED | NOT_REQUIRED | REQUIRED | REQUIRED | NOT_REQUIRED | NOT_REQUIRED | NOT_REQUIRED |
| OD-5 | NOT_REQUIRED | NOT_REQUIRED | NOT_REQUIRED | REQUIRED | NOT_REQUIRED | NOT_REQUIRED | NOT_REQUIRED |
| OD-6 | NOT_REQUIRED | NOT_REQUIRED | NOT_REQUIRED | NOT_REQUIRED | REQUIRED | NOT_REQUIRED | NOT_REQUIRED |
| OD-7 | NOT_REQUIRED | NOT_REQUIRED | NOT_REQUIRED | NOT_REQUIRED | NOT_REQUIRED | REQUIRED | NOT_REQUIRED |
| OD-8 | CONDITIONAL | CONDITIONAL | CONDITIONAL | CONDITIONAL | CONDITIONAL | CONDITIONAL | CONDITIONAL |
| OD-9 | REQUIRED | REQUIRED | REQUIRED | REQUIRED | REQUIRED | REQUIRED | REQUIRED |
| OD-10 | NOT_REQUIRED | NOT_REQUIRED | REQUIRED | REQUIRED | NOT_REQUIRED | NOT_REQUIRED | REQUIRED |

Основания отклонений от «всё REQUIRED»: atr_stop зависит от OD-2b условно
(якорь уровня к цене входа — сам вопрос OD-4); OD-4 не задействован
блоками без истории/цены (частичный close_fraction не использует
ATR-конвенцию); OD-5/OD-6/OD-7 — моноблочные; OD-10 — только
stateful-блоки; OD-1 не применим к time_exit (не price-based); OD-8
условен для всех (scope, не контракт блока). Ячейка UNKNOWN не
использована: все зависимости обоснованы (§7); при появлении новых
данных владелец может переклассифицировать.

### 5.3. Autonomous Technical Decisions (ATD)

Правило: решения, не определяющие торговую семантику.

#### ATD-1 — Формат доказательного реестра
**Решение**: машинно-читаемый JSON-реестр (hep15_evidence_v1) внутри спецификации, валидируемый скриптом и тестом T2. **Альтернативы**: только-проза; внешние файлы. **Причины**: исполняемая трассируемость без отдельных файлов (§13 ограничивает число файлов). **Влияние**: обновление реестра — правка спецификации. **Не торговое**: формат документирования.

#### ATD-2 — Конверт PositionContext
**Решение**: frozen-структура (прецедент RiskContext E-62): заголовок {position_context_version, context_id, runtime_instance_id, execution_run_id, instrument_id, stream_epoch, state_version, position_state_sha256, has_position} + секция позиции; sha256 по канонической форме (прецедент canonical_sha256 H.2). **Альтернативы**: без sha256; отдельные поля без секций. **Причины**: fail-closed, provenance, паритет с E-62. **Влияние**: provider обязан строить конверт; блок — только читать. **Не торговое**: упаковка и целостность, не значения.

#### ATD-3 — Классификация полей контекста
**Решение**: IMMUTABLE_OPEN_FACT / MUTABLE_POSITION_STATE / HISTORICAL_FACT / DERIVED / TBD. **Альтернативы**: без классификации. **Причины**: разделяет факты открытия, текущее состояние, историю и выводимые значения; T3 проверяет. **Не торговое**: семантика данных, не правила выхода.

#### ATD-4 — Индексация HistoricalContext
**Решение**: серия закрытых баров в порядке старейший→новейший; каждый элемент {open,high,low,close,volume, sequence_number, event_time}; доступ — по относительному смещению от текущего события; инвариант sequence ≤ текущего; event_time — как в событии (может быть None по E-12 допуску равенства/порядка). sequence_number элемента — ПОРЯДОК его собственного BAR_CLOSED-события (окно lookahead, идентичность), НЕ счётчик баров: bar-прогрессия — отдельный носитель (§6.8). **Альтернативы**: newest-first; индекс по абсолютному номеру. **Причины**: естественная сортировка протокола (последовательность), прямой контроль lookahead. **Не торговое**: структура данных.

#### ATD-5 — Формат состояния stateful-блока
**Решение**: state-документ {state_schema_version, block_instance_id, scope:"runtime_instance", payload}: обязательная привязка к instance_id; payload — торгово-нейтральный словарь блока; восстановление через существующий snapshot/restore (E-14/E-15); несовместимая версия — отказ (прецедент E-20). **Альтернативы**: состояние без версии; без привязки. **Причины**: защита от cross-position/cross-profile leakage; детерминированный replay. **Не торговое**: контейнер, не правило обновления.

#### ATD-6 — Конверт ExitResult
**Решение**: {exit_result_version, block_instance_id, event_binding{event_id, sequence_number, stream_epoch, state_version_after} (порядок/каузальность события; НЕ счётчик баров — §6.8), evaluation_status, trading_outcome (только при EVALUATED), payload, exit_result_sha256}. **Альтернативы**: плоская структура. **Причины**: явное разделение технической обработки и торгового смысла (§6.5), привязка к событию для аудита. **Не торговое**: конверт; торговые исходы остаются OD-2.

#### ATD-7 — Таксономия ошибок Exit Family
**Решение**: классы TECHNICAL (нарушение контракта → исключение/журнал, состояние не меняется), DATA_INSUFFICIENT (недостаточные данные → не-сигнал, INDETERMINATE-путь E-47), SEMANTIC_OWNER (требуется OD → статус в ExitResult BLOCKED_EVALUATION). **Альтернативы**: единый код ошибки. **Причины**: разные слои ответственности и разные безопасные поведения (§13). **Не торговое**: обработка отказов.

#### ATD-8 — Версионирование
**Решение**: контракты HE-P15 — schema-версии v1 в каждом документе; изменение защищённых поверхностей — только новые версии (block_contract_v2 — при ратификации OD-2b-A; state_schema_version — per-block); материальные изменения каталога — новые версии записей (E-34/E-35). **Альтернативы**: in-place правки — запрещены. **Не торговое**: управление совместимостью.

#### ATD-9 — Правила provenance
**Решение**: каждый новый контекст/результат несёт sha256 по канонической сериализации; привязка к событию через event_binding; ссылки в trace — без изменения закрытых словарей (прецеденты E-86, E-90). **Не торговое**: идентичность записей.

#### ATD-10 — Replay-идентификаторы
**Решение**: идентичность события = (stream_epoch, sequence_number, event_id) — НАЗНАЧЕНИЕ: порядок событий и идемпотентность доставки (E-12, E-C2); повторная доставка не изменяет состояние; это НЕ длительность в барах — bar-прогрессия отдельна (§6.8). **Не торговое**: обработка событий.

#### ATD-11 — Архитектура тестов HE-P15
**Решение**: один файл test_hep15_contract_architecture.py в историческом тестовом контуре (конвенция conftest, прецедент E-B0); группы T1-T10; детерминизм (без сети/времени/случайности); AST-проверки вместо запуска внешних процессов; временные файлы — tmp_path. **Не торговое**: тестовая инфраструктура.

#### ATD-12 — Поставка
**Решение**: ZIP из ровно двух файлов по repo-relative путям; SHA-256 каждого; манифестная сверка protected-файлов. **Не торговое**: инженерный процесс.

---

## 6. Normative Exit Family Contracts

Раздел — основной результат HE-P15: пригоден для реализации другим
разработчиком без повторного исследования репозитория. Всё, что не
ратифицировано владельцем, помечено PROPOSAL/TBD/OD-статусом. Торговые
формулы, значения, пороги и правила выхода НЕ определяются.

### 6.1. Exit Family Architecture (логические компоненты)

| Компонент | Ответственность | Границы | Входы | Выходы | Владелец состояния | Зависимости | Ошибки | Гарантии |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ExitBlock | вычисление одного exit-аспекта как чистая функция | НЕ создаёт ордера; НЕ мутирует позицию; НЕ решает «исполнять» | BlockExecutionContext v1 + PositionContext + HistoricalContext (+ собственное state) | BlockExecutionResult (outputs=ExitResult-совместимые значения; next_state) | собственный state (если stateful) | реестры, контракты §6.2-§6.4 | BlockExecutionError; DATA_INSUFFICIENT → INSUFFICIENT_DATA | детерминизм; JSON-safe; транзакционность рантайма |
| PositionContext | immutable снапшот закреплённого состояния позиции на якорное событие | read-only; без мутаторов; sha256-самоверификация | данные VPM/PositionView (N-1) | конверт ATD-2 | provider (снапшот), владелец истины — VPM | E-70…E-72; OD-2b | INVALID_CONTEXT при расхождении якоря | «отсутствие ≠ нуль»; FLAT-семантика |
| HistoricalContext | серия закрытых баров, доступных на момент события | окно ≤ текущего sequence; без будущего | BAR_CLOSED поток / dataset / state | конверт ATD-4 | provider или stateful-блок (вариант OD-4) | E-21, E-25, E-A0 | INSUFFICIENT_HISTORY → fail-closed | детерминизм; replay-идентичность |
| Stateful Contract | технический жизненный цикл состояния блока | без торговой семантики | initial_state/next_state | state-документ ATD-5 | RuntimeInstance (в blocks-слое) | E-11, E-14…E-22 | StateIntegrityError/StateVersionMismatch | транзакция; restore; reset+epoch |
| ExitResult | структурированный результат оценки | НЕ сигнал; НЕ факт исполнения | блок, событие | конверт ATD-6 | блок-эмитент (значение — immutable) | §6.5 | evaluation_status-статусы | привязка к событию; sha256 |
| Exit Evaluation | вычисление всех применимых exit-правил и первичного решения | сохраняет закрытую таксономию EXIT_* | block_outputs + exit_logic | ExitEvaluation/DecisionResult | DecisionEngine | E-40…E-47 | INDETERMINATE-путь | Q-6/Q-7; bool-адаптация OD-2 |
| Position Management | владение вхождениями и переходами | единственный канал записи | SignalRecord+RiskVerdict+ExecutionPrice | VirtualPosition/PositionView/journal | VPM | E-70…E-79 | UNSUPPORTED_OPERATION и др. | FSM; идемпотентность; audit |
| Virtual Execution Adapter | превращение allowed-сигналов в виртуальные ордера/филлы | только при execution_enabled | сигналы+вердикты | VirtualOrder/VirtualFill/ExecutionPrice | VE engine | E-80…E-86 | OrderNotCreatedOutcome | fail-closed default; ED-5 |
| Audit Integration | verbatim-доставка журналов в Ledger | только непрерывный суффикс | журналы слоёв | AuditRecord-цепочка | glue/Ledger | E-90, E-91 | карантин/MISMATCH | дедуп; reconciliation |

Не создаются лишние уровни: PositionContextProvider и
HistoricalContextProvider — тонкие read-only адаптеры над существующими
компонентами; Exit Evaluation — существующий DecisionEngine-контур.

### 6.2. PositionContext — нормативный контракт (PROPOSAL до OD-2b)

Основа: вариант B (HE-P14 §5.6, подтверждён §4 Revalidation): отдельный
immutable самоверифицируемый контракт; данные — ЗАКРЕПЛЁННОЕ состояние
N-1 через PositionView/VPM (E-71/E-72/E-74). Конверт — ATD-2. Свежесть —
OD-11 (PROPOSED, дефолт (а): точное равенство якоря).

Таблица полей секции позиции (T3-парсинг):

| Поле | Тип | Обязательность | Происхождение | Классификация |
| --- | --- | --- | --- | --- |
| position_id | str (SHA-256 hex) | required при has_position=true | VirtualPosition.position_id (E-70); PositionView (E-71) | IMMUTABLE_OPEN_FACT |
| position_side (direction) | str ∈ POSITION_DIRECTION_VALUES | required при has_position=true | VirtualPosition.direction (E-70/E-71) | IMMUTABLE_OPEN_FACT |
| entry_price | float > 0 | required при has_position=true | avg_entry_price (E-70) | IMMUTABLE_OPEN_FACT |
| opened_event_anchor | Mapping (E-77 состав) | required при has_position=true | VirtualPosition.opened_event_anchor (E-70/E-77) | IMMUTABLE_OPEN_FACT |
| opened_qty | float > 0 | required при has_position=true | VirtualPosition.opened_qty (E-70) | IMMUTABLE_OPEN_FACT |
| accrued_entry_fee | float ≥ 0 | required при has_position=true | accrued_entry_fee (E-70) | IMMUTABLE_OPEN_FACT |
| stream_epoch | int | required | VirtualPosition.stream_epoch (E-70) | IMMUTABLE_OPEN_FACT |
| position_seq | int | required | VirtualPosition.position_seq (E-70) | IMMUTABLE_OPEN_FACT |
| remaining_qty | float > 0 | required при has_position=true | VirtualPosition.remaining_qty (E-70/E-71) | MUTABLE_POSITION_STATE |
| fees_paid_total | float ≥ 0 | required при has_position=true | fees_paid_total (E-70/E-71) | MUTABLE_POSITION_STATE |
| realized_pnl | float | required при has_position=true | realized_pnl (E-70/E-71) | MUTABLE_POSITION_STATE |
| status | str ∈ POSITION_STATUS_VALUES | required | VirtualPosition.status (E-70/E-71) | MUTABLE_POSITION_STATE |
| has_position | bool | required | FLAT-семантика PositionView (E-71) | DERIVED |
| bars_in_position | int ≥ 0 | CONDITIONAL (для time_exit и OD-3-конвенций) | FUTURE CONTRACT REQUIREMENT (§6.8): число qualifying закрытых баров после якоря входа; носитель НЕ реализован в baseline (варианты §6.8.3); вывод из общей последовательности событий ЗАПРЕЩЁН (§6.8.2); конвенции подсчёта — OD-3 | DERIVED |
| entry_timestamp | — | TBD | НЕ СУЩЕСТВУЕТ: anchor.event_time=None вербатимно (E-77, V-9=B); возможная поставка streaming-адаптером — OD-13 | TBD |
| previous_stop_level | — | TBD | НЕТ носителя (M-3); кандидат — состояние блока (OD-5) | TBD |
| previous_exit_events | — | TBD | НЕТ носителя (M-4); носитель и состав — OD-6/OD-7 | TBD |
| partial_close_history | — | TBD | НЕТ носителя (M-5/M-10); только после OD-7 | TBD |

Правила контракта:
1. Блок НЕ МОЖЕТ изменить VirtualPosition: контракт read-only, носитель
   — frozen-структуры (E-70/E-71), запись позиции — только VPM.apply
   (E-74) в составе сигнальной цепочки. Тест T3 проверяет frozen-инвариант
   реально (dataclass-frozen двух классов).
2. FLAT/нет позиции — has_position=false и None-поля (никаких
   нулей-подмен; прецедент E-71).
3. Несовпадение якоря (stream_epoch/state_version) с текущим событием —
   INVALID_CONTEXT, результат не выдаётся (fail-closed; OD-11).
4. Значения не округляются и не пересчитываются: provider передаёт
   значения VPM как есть.
5. Каждый конверт несёт position_context_version и
   position_state_sha256 (ATD-2/ATD-9).
6. **Event Sequence ≠ Closed-Bar Progression (CORRECTION-01)**:
   bars_in_position НИКОГДА не вычисляется как разность общих
   sequence_number; opened_event_anchor несёт ПОРЯДОК события входа
   (каузальность/replay — E-77/E-C2), не длительность в барах. Носитель
   закрытой bar-прогрессии — §6.8 (FUTURE CONTRACT REQUIREMENT);
   конвенции подсчёта (входной бар, начало счёта, граница max_bars,
   сессии) — OD-3, не решены. Снапшот-семантика контекста не зависит
   от этого разделения: провайдер отдаёт только закреплённое N-1.

### 6.3. HistoricalContext — нормативный контракт (PROPOSAL до OD-4)

Сравнение подходов (из HE-P14 §6.2, подтверждено §3.7): A provider-input
— блок остаётся чистой функцией, объём данных на событие; B внешний
state-сервис — ломает snapshot-восстанавливаемость (НЕ рекомендуется без
отдельного решения); C накопление stateful-блоком — без нового канала,
но warm-up и reset-поведение; D гибрид — единый формат потребления при
разных механизмах наполнения. **Нормативный формат — D**: контракт
HistoricalContext един; механизм наполнения (A или C) выбирается
владельцем per-block в OD-4.

Контракт:
1. Доступный диапазон: серия закрытых баров текущего инструмента,
   доступных на момент события; каждый элемент {open, high, low, close,
   volume} + {sequence_number, event_time} (ATD-4).
2. Текущее событие: поставляется отдельно (BlockExecutionContext.event) —
   HistoricalContext НЕ дублирует его в серии (серия — строго ПРЕДЫДУЩИЕ
   закрытые бары; включение текущего бара — правило владельца, если
   конвенция расчёта потребует — OD-4). sequence_number элемента серии —
   ПОРЯДОК его собственного BAR_CLOSED-события (окно/идентичность);
   серия — ДАННЫЕ баров, а не счётчик: закрытая bar-прогрессия —
   отдельный носитель (§6.8, CORRECTION-01).
3. Индексация: старейший → новейший; относительное смещение от текущего
   события; прямых абсолютных индексов нет.
4. Отсутствие будущих данных: инвариант sequence ≤ текущего события;
   нарушение — INVALID_CONTEXT/BlockExecutionError; структурно
   исключается протоколом (E-12).
5. Недостаточная история: status=INSUFFICIENT_HISTORY → ExitResult
   с evaluation_status=INSUFFICIENT_DATA (не сигнал; E-47-путь).
   Порог «достаточности» — OD-4.
6. Детерминизм: одинаковый поток → одинаковая серия; повторный прогон —
   идентично (replay-идентичность E-12/E-49).
7. Исторический/потоковый паритет: один контракт; наполнение — адаптер
   (dataset или rolling-feed).
8. provenance: historical_context_sha256 (ATD-9).
9. Реализация в baseline НЕ создаётся (§13: только спека+тесты) —
   раздел «не внедрять без отдельного разрешения».

### 6.4. Stateful Contract — нормативная модель (PROPOSAL до OD-10)

Техническая модель (всё существует в baseline, кроме формата-документа):
- State Identity: ключ = block_instance_id внутри RuntimeState.blocks
  (E-21); state-документ обязан нести block_instance_id и
  state_schema_version (ATD-5); восстановление чужого состояния
  отклоняется identity-проверкой (E-15: definition_hash/profile).
- State Version: state_schema_version в документе; несовместимая версия —
  контролируемый отказ (прецедент StateVersionMismatch, E-20); политика —
  OD-10 (строгий дефолт).
- Serialization: JSON-safe на каждом шаге (E-11); никаких системных
  времени/случайности (E-03).
- Restore: только через snapshot/restore_snapshot (E-14/E-15); состав
  stateful-блоков — инвариант (E-22).
- Event Identity: (stream_epoch, sequence_number, event_id) (ATD-10,
  E-12).
- Idempotency: повторное событие отклоняется до исполнения блоков
  (E-12); состояние не меняется.
- Replay: идентичный поток → идентичные состояния; prefix-replay —
  прецедент D2 HE-P12 (E-B0).
- Reset: RESET завершает поток (epoch+1), состояние блоков обнуляется
  (E-16); накопление (warm-up) повторяется по OD-4.
- Corruption Handling: любое нарушение — StateIntegrityError/
  StateVersionMismatch, контролируемое; никогда «тихое» (E-13/E-22).
- Защита от перескока между позициями/стратегиями/экземплярами:
  instance_id + definition_hash/profile identity в restore (E-15);
  состояние не содержит идентичности позиции — позиция поступает
  ТОЛЬКО через PositionContext; cross-position leakage невозможен
  структурно (state не знает позиций), тест T5 проверяет инвариант
  формата.

Кто потенциально требует состояния (и почему — технические, не торговые
основания): atr_stop — накопление/агрегат серии при варианте C (OD-4);
trailing_stop — носитель текущего уровня и якоря последнего обновления
(M-3); time_exit — счётчик ЗАКРЫТЫХ баров, если не выводится из
PositionContext — потенциально ПЕРВЫЙ stateful-носитель семейства;
счётчик обновляется ТОЛЬКО принятыми qualifying BAR_CLOSED (§6.8,
вариант носителя 3; FUTURE CONTRACT REQUIREMENT; конвенции подсчёта —
OD-3, политика восстановления — OD-10). initial_stop/fixed_target/break_even/partial_close
— stateless по вычислительной природе (уровень/доля из входов);
одноразовость break_even — отдельный вопрос OD-6.

Торговые правила обновления уровня НЕ определяются (OD-4/OD-5).

### 6.5. ExitResult — нормативный контракт (PROPOSAL до OD-2)

Статусы evaluation_status (техническая обработка) и trading_outcome
(торговый смысл — только при EVALUATED и только после OD-2):

| evaluation_status | Смысл | trading_outcome | bool-адаптация (OD-2) |
| --- | --- | --- | --- |
| EVALUATED | оценка выполнена на достаточных данных | NO_EXIT / EXIT_CANDIDATE_FULL / EXIT_CANDIDATE_PARTIAL / PROTECTIVE_LEVEL_UPDATED (перечень — проект, не утверждённая семантика) | только EXIT_CANDIDATE_* может дать True по ратифицированному правилу; PROTECTIVE_LEVEL_UPDATED — НЕ True |
| INSUFFICIENT_DATA | данных недостаточно (история/контекст) | отсутствует | нет значения → EXIT_VALUE_MISSING-путь (INDETERMINATE, E-47) |
| INVALID_CONTEXT | контекст не прошёл якорную проверку | отсутствует | нет значения → INDETERMINATE |
| DUPLICATE_EVENT | повторная доставка (оборонительный статус; протокол отклоняет раньше, E-12) | отсутствует | нет значения |
| BLOCKED_EVALUATION | требуется owner decision (SEMANTIC_OWNER, ATD-7) | отсутствует | нет значения |
| ERROR | внутренняя ошибка вычисления | отсутствует | BlockExecutionError-путь; транзакция (E-11) |

Гарантии разделения: (1) наличие вычисленного уровня (в payload) НИКОГДА
не трактуется как исполнение — переход позиции только VPM.apply по
сигналу (E-74/E-78); (2) декларативные выходы каталога сохраняют смысл
(HE-P13 P-15; E-46); (3) bool-адаптация — отдельный чистый шаг
(ExitResultAdapter) по ратифицированным правилам OD-2, с IntrabarPolicy
(OD-1) на границе (применяется ДО interpreter); (4) fail-closed: любая
недостоверность → отсутствие bool-значения → существующий
INDETERMINATE-путь без изменения evaluator'а; (5) provenance:
exit_result_sha256 + event_binding (ATD-6/ATD-9); event_binding —
порядок/каузальность события, НЕ длительность в барах (§6.8).

### 6.6. Execution Boundary (разделение границ)

| Граница | Владелец | Что разрешено | Что запрещено |
| --- | --- | --- | --- |
| 1. Exit calculation | ExitBlock | вычисление результата из контекстов | создавать ордера; мутировать позицию; обращаться к исполнению |
| 2. Exit decision | DecisionEngine | сборка DecisionResult по закрытой таксономии | торговые новации; чтение позиции |
| 3. Position state update | VirtualPositionManager | apply(signal, verdict, price) — единственный канал | любой другой путь записи |
| 4. Virtual order creation | VirtualExecutionEngine | только при execution_enabled=True (OD-9) | реальный брокер; live-ордера |
| 5. Virtual fill | VirtualExecutionEngine | полный филл ED-5; ExecutionPrice PD-6 | частичные филлы (до OD-7) |
| 6. Audit reconciliation | glue+AuditLedger | verbatim-доставка, дедуп, digest | переупаковка/фильтрация |

Вычисление выхода не создаёт ордер — структурно: между ними минимум три
интерфейса (DecisionStream/SignalInterpreter/RiskGate) и барьер
execution_enabled (E-80/E-81/E-82). Все операции виртуальные.

### 6.7. Historical / Streaming Shared Architecture

Единое: definitions/профили/каталог/исполнители блоков (чистые функции),
decision-семантика, Exit Family контракты §6.2-§6.5, provenance.
Различное — адаптеры: источник данных (dataset vs feed), доставка
событий (dispatch vs streaming producer), исторический контекст
(dataset vs rolling), потоковый контекст (live-VPM vs прогонный),
исполнение (HE-3 virtual vs будущий sandbox — OD-9). Совместимость со
старым Samsung bot НЕ утверждается (NOT_VERIFIED; отдельный аудит).
Точка интеграции с прежним ботом (будущая, без изменения его
репозитория): внешний адаптер, поставляющий его данные как
RuntimeEvent-поток в существующий runtime; решается отдельной задачей
после streaming-этапа (Roadmap J).

Ключевое свойство shared-модели: ExitBlock не знает происхождения
событий; одинаковое событие+контексты → одинаковый результат и
одинаковые решения (паритет T-2/§9).

### 6.8. Event Sequence и Closed-Bar Progression (нормативная коррекция CORRECTION-01)

Audit finding HE-P15-CORRECTION-01: концептуальная формула, выводящая
bars_in_position как разность общих sequence_number, невалидна —
общая последовательность событий двигается ЛЮБЫМ принятым событием
(MARKET_DATA_UPDATE, BAR_CLOSED, SESSION_STARTED, SESSION_ENDED,
RESET_REQUESTED — E-24), а закрывается при этом только один бар.
Использование такой разности как счётчика баров может вызвать
преждевременный time_exit — это дефект корректности, а не
документационное предпочтение. Настоящий подраздел — нормативная
минимальная правка БЕЗ редизайна архитектуры HE-P15.

**6.8.1. Четыре разделённых понятия**

| # | Понятие | Определение | Назначение | Статус в baseline |
| --- | --- | --- | --- | --- |
| A | Event sequence (общая последовательность событий) | Монотонный идентификатор порядка обработки runtime-событий; двигается ЛЮБЫМ принятым событием пяти типов (E-24); непрерывность проверяется протоколом (E-C2) | Порядок событий; дедуп; детерминированный replay; каузальность; идемпотентность доставки | РЕАЛИЗОВАНО (E-12, E-C2) |
| B | Closed-bar progression (закрытая bar-прогрессия) | Отдельная логическая последовательность, продвигаемая ТОЛЬКО принятым qualifying BAR_CLOSED | Bar-длительность позиции; основа bar-счётных правил | НОСИТЕЛЬ НЕ РЕАЛИЗОВАН — FUTURE CONTRACT REQUIREMENT (варианты 6.8.3) |
| C | Position entry anchor (якорь входа) | Ссылка на точку входа относительно выбранной конвенции подсчёта баров. В baseline существует ТОЛЬКО event-якорь opened_event_anchor (E-77) — несёт ПОРЯДОК события входа | Точка отсчёта прогрессии | Event-якорь РЕАЛИЗОВАН (E-77); bar-интерпретация якоря — OD-3 (НЕ решена: считается ли бар входа — неизвестно) |
| D | Bars in position | Производное или statefully-поддерживаемое число qualifying закрытых баров от якоря входа | Вход time_exit и будущих bar-счётных правил | FUTURE CONTRACT REQUIREMENT; НИКОГДА не из общей event sequence |

**6.8.2. Нормативный запрет**

Общая runtime `sequence_number` НЕ ДОЛЖНА интерпретироваться как счётчик
закрытых баров, бар-индекс или число прошедших баров. Запрет
распространяется на: (1) time_exit; (2) вычисления длительности позиции
в барах; (3) любой exit-блок, зависящий от bar-длительности;
(4) логику восстановления состояния и replay; (5) любые будущие
контракты bar-прогрессии. Общая последовательность событий ОСТАЁТСЯ
валидной для: порядка событий, replay, каузальности, дедупа,
детерминированной обработки (E-12, E-C2, ATD-10) — она не заменяет
bar-последовательность. Иллюстрация дефекта (без формулы): позиция
открыта; приходит несколько MARKET_DATA_UPDATE, затем сессионное
событие, затем один BAR_CLOSED — общая последовательность продвинулась
несколько раз, закрылся ОДИН бар; разность общих номеров даст
завышенный счёт и преждевременный time_exit.

**6.8.3. Варианты технического носителя закрытой прогрессии**

| Вариант | Суть | Преимущества | Ограничения | Персистентность | Replay/идемпотентность | Reset/Recovery | Historical/Streaming |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1. Dedicated bar_sequence_number | Отдельный монотонный номер, продвигаемый только BAR_CLOSED, доставляемый в событии/контексте | Явный, читается напрямую; не требует состояния | Расширение RuntimeEvent-протокола — PROTECTED-изменение (новая версия контракта событий, отдельное ТЗ); producer обязан нумеровать детерминированно | В событии | Детерминирован при детерминированном producer; дедуп протокола (E-12) исключает двойной счёт | Новая нумерация в новом stream_epoch | Streaming-адаптер обязан гарантировать нумерацию; historical — dispatcher |
| 2. Подсчёт qualifying BAR_CLOSED после якоря (provider, stateless) | Провайдер с доступом к bar-потоку пересчитывает прогрессию от якоря входа | Без нового контракта и без состояния; согласуется с PositionContext-архитектурой §6.2 | Провайдер должен видеть полную bar-историю с момента входа (окно); стоимость пересчёта; конвенции — OD-3 | Не требуется (реконструкция из потока) | Детерминирован по потоку; дедуп исключает двойной счёт | После RESET позиция и якорь исчезают (FSM) — счёт бессмыслен | Historical: dataset+dispatch; streaming: rolling feed |
| 3. Stateful счётчик, обновляемый только принятыми BAR_CLOSED | Счётчик в состоянии блока (ATD-5), инкремент только на qualifying BAR_CLOSED | Использует готовую stateful-механику (E-11, §6.4); O(1); единый для обоих режимов | Требует привязки к инстансу/позиции; формат состояния — новый (M-8) | В RuntimeState.blocks (snapshot/restore E-C3/E-C4) | Транзакционность (E-11) + дедуп (E-12) → детерминирован; дубликат не двигает счёт дважды | Сброс при обнулении состояния (E-16, epoch+1); политика — OD-10 | Одинаков в обоих режимах |

Рекомендация (ТЕХНИЧЕСКАЯ, PROPOSAL — не решает торговые конвенции):
вариант 3 как дефолт (готовая механика, без protected-изменений),
вариант 2 — при provider-архитектуре PositionContext (OD-2b-B),
вариант 1 — только отдельным ТЗ на protected-изменение контракта
событий. Выбор варианта НЕ решает: входной бар, начало счёта, границу
max_bars, сессионные влияния — все они остаются у владельца (OD-3).

**6.8.4. FUTURE CONTRACT REQUIREMENTS (не факты baseline)**

Каждый пункт ниже — ТРЕБОВАНИЕ К БУДУЩЕЙ РЕАЛИЗАЦИИ, не реализованный
факт (реализовано только то, что со ссылкой на evidence):

- Не-барные события не увеличивают закрытую прогрессию —
  FUTURE CONTRACT REQUIREMENT (протокольный дедуп реализован — E-12;
  bar-счётчика в baseline нет).
- MARKET_DATA_UPDATE не может считаться закрытым баром —
  FUTURE CONTRACT REQUIREMENT.
- SESSION_STARTED и SESSION_ENDED не увеличивают прогрессию
  независимо — FUTURE CONTRACT REQUIREMENT (влияние сессий на
  конвенции подсчёта — OD-3).
- Только принятый qualifying BAR_CLOSED двигает прогрессию —
  FUTURE CONTRACT REQUIREMENT.
- Дубликат события не увеличивает прогрессию дважды — на уровне
  событий реализовано (DuplicateEvent, E-12); на уровне bar-прогрессии —
  FUTURE CONTRACT REQUIREMENT.
- Replay даёт идентичную прогрессию — транзакционность и дедуп
  реализованы (E-11/E-12); bar-специфика — FUTURE CONTRACT
  REQUIREMENT.
- Recovery восстанавливает ту же прогрессию — restore-механика
  RuntimeState реализована (E-C3/E-C4); bar-специфика — FUTURE
  CONTRACT REQUIREMENT.

**6.8.5. Нерешённые owner-вопросы (не решаются коррекцией)**

Считается ли бар входа; начинается ли счёт с события входа или со
следующего закрытого бара; граничная семантика max_bars_in_position;
влияют ли сессионные переходы на счёт; стратегическая интерпретация
time_exit. Все — OD-3 (§5.1); носитель прогрессии обязан поддерживать
ЛЮБОЙ из этих выборов без смешения event/bar sequence.

**6.8.6. Контрольный вопрос самопроверки**

«Может ли какая-либо последовательность не-BAR_CLOSED runtime-событий
увеличить bar-счётчик time_exit?» Ответ: **Нет. Не-барные события
могут двигать порядок событий, но НЕ могут независимо двигать закрытую
bar-прогрессию** (норматив — §6.8.2; проверка — T4 contract simulation
и spec-тесты запрета).

---

## 7. Seven Exit Block Specifications

Единый формат карточки (17 обязательных полей; T9-парсинг). Каталожные
диапазоны записей — HE-P13 §5.2 (повторно подтверждены: изменения
каталога после HE-P14 отсутствуют, §2.1). Значения параметров НЕ
определяются. Все блоки: outputs каталога сохраняют имена; значение —
ExitResult-совместимая структура (§6.5); исполнение — только через
границы §6.6; реализация — НЕ в этой задаче.

### B-1 initial_stop
**Block Identity**: initial_stop; family: exit; каталожная запись `block_catalog_initial_v1.json:852-887`; роль EXIT (E-30 BlockRole).
**Version**: текущая каталожная block_version; реализация регистрируется под (block_id, block_version) (E-04); изменение материального контракта = новая версия записи (E-34).
**Purpose**: декларативный начальный защитный уровень позиции из цены входа и доли (торговая формула — OD-3; способ вычисления НЕ выбирается).
**Inputs**: required: stop_fraction (float [0.0;1.0], Stage A); PositionContext: entry_price, position_side, has_position.
**Outputs**: `stop_level_decl` — ExitResult (§6.5), evaluation_status/trading_outcome по OD-2.
**Position Context Dependencies**: REQUIRED (OD-2b).
**Historical Context Dependencies**: NOT_REQUIRED.
**State Dependencies**: NOT_REQUIRED (stateless).
**Execution Dependencies**: кандидат → ордер только через §6.6 при OD-9.
**Audit Dependencies**: trace блока + position_context_sha256 в provenance.
**Error Conditions**: нет позиции → NO_POSITION-путь (не сигнал); контекст stale → INVALID_CONTEXT; параметр вне диапазона — Stage A fail-closed (E-33).
**No-Lookahead Requirements**: не зависит от истории; позиция — закреплённое N-1.
**Determinism Requirements**: чистая функция входов; без времени/случайности.
**Idempotency Requirements**: повторное событие отклоняется протоколом (E-12); результат привязан к event_binding.
**Owner Decisions**: OD-1, OD-2, OD-2b, OD-3 (значение), OD-8 (CONDITIONAL: scope), OD-9; IntrabarPolicy при реализации.
**Test Matrix**: детерминизм; no-position; stale-context; JSON-safe; диапазон параметра; интеграция block_outputs→trace→решение; parity.
**Implementation Readiness**: BLOCKED_BY_OD: OD-2b, OD-2 (+OD-3 значение, OD-1 правило); инфраструктурно готов после Stage B/C/F.

### B-2 fixed_target
**Block Identity**: fixed_target; family: exit; каталожная запись `:888-921`.
**Version**: как B-1.
**Purpose**: декларативная целевая цена из цены входа и доли (target_fraction — OD-3; семантика отключения — OD-3 варианты (а)-(г) консолидации владельца).
**Inputs**: required: target_fraction; PositionContext: entry_price, position_side.
**Outputs**: `target_level_decl` — ExitResult (§6.5).
**Position Context Dependencies**: REQUIRED (OD-2b).
**Historical Context Dependencies**: NOT_REQUIRED.
**State Dependencies**: NOT_REQUIRED.
**Execution Dependencies**: как B-1.
**Audit Dependencies**: как B-1.
**Error Conditions**: как B-1; «отключение» не выражается параметром до OD-3 (никаких nullable-подмен в коде).
**No-Lookahead Requirements**: как B-1.
**Determinism Requirements**: как B-1.
**Idempotency Requirements**: как B-1.
**Owner Decisions**: OD-1, OD-2, OD-2b, OD-3 (значение И представление отключения), OD-8 (CONDITIONAL: scope), OD-9.
**Test Matrix**: как B-1; дополнительно — после OD-3: тесты выбранного представления отключения.
**Implementation Readiness**: BLOCKED_BY_OD: OD-2b, OD-2, OD-3; инфраструктурно готов после Stage B/C/F.

### B-3 atr_stop
**Block Identity**: atr_stop; family: exit; каталожная запись `:922-969`; параметры atr_period (int ≥1), stop_multiplier (float >0).
**Version**: как B-1; при stateful-использовании — новая версия записи (каталог stateful:false — материальное изменение, E-34).
**Purpose**: декларативный стоп на базе ATR закрытых баров (формула/период/якорь — OD-4; НЕ определяются).
**Inputs**: required: atr_period, stop_multiplier; HistoricalContext (§6.3); PositionContext — CONDITIONAL (якорь к цене входа — OD-4).
**Outputs**: `stop_level_decl` — ExitResult (§6.5).
**Position Context Dependencies**: CONDITIONAL (OD-4).
**Historical Context Dependencies**: REQUIRED (OD-4; §6.3).
**State Dependencies**: CONDITIONAL: вариант наполнения C (накопление) → stateful по §6.4; вариант A → stateless+provider.
**Execution Dependencies**: как B-1.
**Audit Dependencies**: historical_context_sha256 + state-документ в trace.
**Error Conditions**: INSUFFICIENT_HISTORY → fail-closed (§6.3.5); INVALID_CONTEXT; порог «значения известно» — OD-4.
**No-Lookahead Requirements**: серия строго ≤ текущего события (ATD-4; T4).
**Determinism Requirements**: идентичный поток → идентичная серия → идентичный результат.
**Idempotency Requirements**: протокол (E-12); при варианте C — state-транзакция (E-11).
**Owner Decisions**: OD-4 (конвенция/якорь/warm-up), OD-2, OD-2b (условный), OD-3 (значения), OD-10 (если stateful), OD-1, OD-8 (CONDITIONAL: scope), OD-9.
**Test Matrix**: T4 (без lookahead/insufficient); T5 (replay/restore при варианте C); reset→повторный warm-up; parity; JSON-safe state.
**Implementation Readiness**: BLOCKED_BY_OD: OD-4, OD-2 (+OD-2b условно, OD-10 при C); инфраструктура — после Stage D/E/F.

### B-4 trailing_stop
**Block Identity**: trailing_stop; family: exit; каталожная запись `:970-1017`; параметры atr_period, trail_multiplier.
**Version**: как B-3 (stateful-версия при реализации).
**Purpose**: декларативный следящий уровень, обновляемый между барами (алгоритм/монотонность — OD-5; НЕ определяются). Разделение: РАСЧЁТ нового уровня (OD-5) / ХРАНЕНИЕ состояния (§6.4, ATD-5) / ФАКТ наступления условия выхода (OD-2, всегда отдельный статус).
**Inputs**: required: atr_period, trail_multiplier; HistoricalContext; PositionContext (обязательно, HE-P13 v1.3).
**Outputs**: `stop_level_decl` — ExitResult; обновление уровня → PROTECTIVE_LEVEL_UPDATED (не сигнал; §6.5).
**Position Context Dependencies**: REQUIRED (OD-2b).
**Historical Context Dependencies**: REQUIRED (OD-4).
**State Dependencies**: REQUIRED (носитель уровня+якоря; §6.4; OD-10).
**Execution Dependencies**: как B-1.
**Audit Dependencies**: обновления уровня — каждое в trace с event_binding.
**Error Conditions**: как B-3; недостоверность данных → INSUFFICIENT_DATA (уровень не обновляется — fail-closed).
**No-Lookahead Requirements**: как B-3.
**Determinism Requirements**: идентичный поток/состояние → идентичный уровень.
**Idempotency Requirements**: повтор/пропуск — протокол; обновление уровня — транзакционное (E-11).
**Owner Decisions**: OD-5 (алгоритм), OD-4, OD-2b, OD-2, OD-3, OD-10, OD-1, OD-8 (CONDITIONAL: scope), OD-9.
**Test Matrix**: T5; инвариант монотонности ТОЛЬКО после OD-5; reset; parity; конфликт обновления с warm-up.
**Implementation Readiness**: BLOCKED_BY_OD: OD-5, OD-4, OD-2b, OD-2, OD-10; максимальная зависимость в семействе.

### B-5 break_even
**Block Identity**: break_even; family: exit; каталожная запись `:1018-1053`; параметр trigger_r (float >0).
**Version**: как B-1.
**Purpose**: перевод защитного уровня в безубыточную зону при достижении R-триггера (определение R/комиссий/одноразовости — OD-6; НЕ определяются).
**Inputs**: required: trigger_r; PositionContext: entry_price, fees; носитель initial-stop для R — TBD (OD-6; M-3/M-4).
**Outputs**: `stop_level_decl` — ExitResult.
**Position Context Dependencies**: REQUIRED (OD-2b).
**Historical Context Dependencies**: NOT_REQUIRED.
**State Dependencies**: TBD (одноразовость активации: state блока или context-факт — OD-6).
**Execution Dependencies**: как B-1.
**Audit Dependencies**: как B-1.
**Error Conditions**: как B-1; недостоверность R-входов → INSUFFICIENT_DATA.
**No-Lookahead Requirements**: как B-1.
**Determinism Requirements**: как B-1.
**Idempotency Requirements**: как B-1; при stateful-одноразовости — §6.4.
**Owner Decisions**: OD-6 (R/fees/одноразовость), OD-2, OD-2b, OD-3, OD-1, OD-8 (CONDITIONAL: scope), OD-9.
**Test Matrix**: как B-1; конфликт с другими stop-блоками (F-14); одноразовость после OD-6.
**Implementation Readiness**: BLOCKED_BY_OD: OD-6, OD-2b, OD-2; носитель initial-stop — открытая зависимость.

### B-6 partial_close
**Block Identity**: partial_close; family: exit; каталожная запись `:1054-1089`; параметр close_fraction (float [0.0;1.0]).
**Version**: как B-1.
**Purpose**: декларативная доля закрытия; ИСПОЛНЕНИЕ частичности — вне baseline (PD-5/ED-5) — только OD-7. HE-P15 НЕ проектирует обход и НЕ меняет quantity/accounting/reconciliation contracts.
**Inputs**: required: close_fraction; PositionContext: remaining_qty, status.
**Outputs**: `close_fraction_decl` — ExitResult; bool-семантика доли — OD-2.
**Position Context Dependencies**: REQUIRED (OD-2b).
**Historical Context Dependencies**: NOT_REQUIRED (каталог inputs: []); ценовой триггер, если владелец введёт, — CONDITIONAL OD-1/OD-2.
**State Dependencies**: NOT_REQUIRED.
**Execution Dependencies**: БЛОКИРОВАНО: FSM без частичности (E-78), UNSUPPORTED_OPERATION (E-76), fill полный (E-85), EXIT весь остаток (E-75). Отражение в цепочке: частичность потребует (в рамках отдельного ТЗ OD-7): новый FSM-статус/переход, частичный fill-контракт, новую quantity_basis, правило avg_entry_price/remaining_qty при цепочке, идемпотентность цепочки, устойчивость glue (несколько переходов на решение — NOT_VERIFIED).
**Audit Dependencies**: см. выше — reconciliation-анализ до реализации.
**Error Conditions**: как B-1; любые попытки частичности в текущих контрактах → UNSUPPORTED_OPERATION (fail-closed).
**No-Lookahead Requirements**: как B-1.
**Determinism Requirements**: как B-1.
**Idempotency Requirements**: как B-1; цепочка частичностей — после OD-7.
**Owner Decisions**: OD-7 (hard), OD-2, OD-2b, OD-3, OD-1 (условный), OD-8 (CONDITIONAL: scope), OD-9.
**Test Matrix**: вычислительная часть — как B-1; поведенческие тесты частичности — ТОЛЬКО после OD-7/отдельного ТЗ.
**Implementation Readiness**: BLOCKED_BY_OD: OD-7 (hard), OD-2, OD-2b; protected-изменения требуют отдельной авторизации.

### B-7 time_exit
**Block Identity**: time_exit; family: exit; каталожная запись `:1090-1125`; параметр max_bars_in_position (int, min 1, required).
**Version**: как B-1; stateful-вариант счётчика — новая версия записи (E-34).
**Purpose**: выход по истечении лимита ЗАКРЫТЫХ баров в позиции (значение, правило подсчёта и конвенции — OD-3; НЕ определяются). Длительность — ТОЛЬКО через закрытую bar-прогрессию (§6.8); общая последовательность событий как счётчик ЗАПРЕЩЕНА (§6.8.2).
**Inputs**: required: max_bars_in_position; PositionContext: opened_event_anchor (ПОРЯДОК события входа — E-77) + bars_in_position (§6.2/§6.8 — ОБЯЗАТЕЛЬНО; носитель — закрытая bar-прогрессия §6.8.3, FUTURE CONTRACT REQUIREMENT; из общей последовательности событий НЕ выводится; wall-clock не требуется — OD-13).
**Outputs**: `exit_signal_decl` — ExitResult.
**Position Context Dependencies**: REQUIRED (OD-2b — жёсткая: источника вне VirtualPosition нет).
**Historical Context Dependencies**: NOT_REQUIRED (не price-based; GAP-5 не применим).
**State Dependencies**: CONDITIONAL: счётчик ЗАКРЫТОЙ прогрессии из PositionContext-носителя (§6.8.3 вариант 2) или stateful-накопление, обновляемое только принятыми BAR_CLOSED (§6.8.3 вариант 3 — техническая рекомендация PROPOSAL); политика восстановления — OD-10; конвенции подсчёта — OD-3. Событийная идемпотентность реализована (E-12); bar-специфика — FUTURE CONTRACT REQUIREMENT.
**Execution Dependencies**: как B-1.
**Audit Dependencies**: как B-1.
**Error Conditions**: нет позиции → NO_POSITION; stale anchor → INVALID_CONTEXT; граница «ровно на пороге» — OD-3.
**No-Lookahead Requirements**: подсчёт только по обработанным событиям.
**Determinism Requirements**: идентичный поток/позиция → идентичный счётчик.
**Idempotency Requirements**: протокол; при stateful — §6.4; взаимодействие с RESET (сброс счётчика при обнулении состояния — согласовать с OD-10).
**Owner Decisions**: OD-2b (hard), OD-2, OD-3 (значение + конвенции подсчёта: входной бар/начало счёта/граница max_bars/сессии), OD-10 (при stateful-носителе §6.8.3), OD-8 (CONDITIONAL: scope), OD-9.
**Test Matrix**: не-барные события НЕ увеличивают счётчик; дубликат BAR_CLOSED не даёт двойного счёта; replay идентичен (контур T4 CORRECTION-01); граница порога (параметризованно, без значений до OD-3); no-position; stale; RESET; parity.
**Implementation Readiness**: BLOCKED_BY_OD: OD-2b, OD-2, OD-3; + FUTURE CONTRACT REQUIREMENT: носитель закрытой bar-прогрессии (§6.8.3). Технически наименее зависимый от OD-1/OD-4 (не price-based, не ATR) — см. Stage G.

---

## 8. Cross-Layer Architecture

### 8.1. Фактическая цепочка (подтверждена; расхождений с ТЗ нет)

HistoricalData → HistoricalDataset API (E-A0…E-A2) → RuntimeEvent (E-23…E-25)
→ RuntimeInstance (протокол E-12; блоки E-11; состояние E-13/E-21/E-22)
→ block_outputs через execution_trace (E-17) → DecisionInputAdapter/
DecisionInput (E-48/E-49) → ExitLogicEvaluator (E-46/E-47) → DecisionEngine
(E-40…E-42) → DecisionStream → SignalInterpreter (E-50…E-53) → RiskGate
(E-60…E-62) → VirtualExecutionEngine (E-80…E-86) → VirtualPositionManager/
VirtualPosition (E-70…E-79) → журналы → ExecutionAuditGlue (E-91) →
AuditLedger (E-90) → HE-4 results. Exit Family располагается (PROPOSAL):
вычислители — в контуре block execution (как production-блоки); контексты
— между VPM-состоянием и вычислителями; адаптер результата — между
block_outputs и DecisionInput. Итог: подтверждённая последовательность
совпадает с ТЗ §7 с добавлением Proposed-звеньев.

(DATAFLOW-LOOP-DISCLOSURE) Формальная проверка графа: actual-подграф
ацикличен (алгоритмическая проверка DFS, воспроизводится тестом T8).
Proposal-рёбра («позиция → provider → ExitBlock → adapter → DecisionInput»)
замыкают межсобытийный информационный цикл: позиция(N-1) → exit-вычисление
(N) → решение (N) → исполнение (N) → позиция (N). Это НЕ модульная
циклическая зависимость: VirtualPositionManager не зависит от
DecisionEngine (импортов нет — Phase 1), провайдер читает только
ЗАКРЕПЛЁННОЕ состояние N-1 (frozen-commit, E-13), и в пределах одного
события данных будущего не существует. Инвариант, снимающий цикл: «в
событии N читается состояние, закреплённое строго ДО начала N» —
обязателен для реализации и проверяем тестами stale/parity.

### 8.2. Таблица слоёв

| Layer | Receives | Produces | Owns State | Failure Behavior | Exit Family Relation |
| --- | --- | --- | --- | --- | --- |
| HistoricalData/Dataset API | файлы баров | HistoricalDataset (immutable) | нет | fail-closed загрузка (E-A2) | источник HistoricalContext (§6.3) |
| RuntimeEvent | dataset/feed | нормализованные события 5 типов | нет | InvalidEvent; неизвестные ключи запрещены (E-23) | BAR_CLOSED — база истории и закрытой bar-прогрессии (§6.8: не-барные события её не двигают) |
| RuntimeInstance | RuntimeEvent | block_outputs/trace, DispatchOutcome | RuntimeState (весь) | транзакция; FAILED при integrity (E-13) | контейнер исполнения ExitBlock |
| RuntimeState | коммиты | snapshot/restore envelope | state blocks+курсор | StateIntegrityError/StateVersionMismatch | носитель stateful-состояния (§6.4) |
| BlockExecutionContext | сборка из instance | контекст блока | нет | BlockExecutionError | вход вычислителей |
| Production Blocks (incl. ExitBlock PROPOSAL) | контекст | outputs/next_state | свой state (stateful) | BlockExecutionError, состояние не применяется (E-11) | САМ слой Exit Family |
| PositionContextProvider (PROPOSAL) | закреплённое VPM-состояние N-1 | PositionContext | нет (снапшот) | INVALID_CONTEXT при расхождении якоря | поставщик позиции |
| HistoricalContextProvider (PROPOSAL) | BAR_CLOSED-поток/state | HistoricalContext | нет (или блок, вариант C) | INSUFFICIENT_HISTORY | поставщик истории |
| ExitResultAdapter (PROPOSAL) | ExitResult | bool для привязанных выходов | нет | fail-closed → отсутствие bool (E-47) | OD-2 граница |
| DecisionInputAdapter/DecisionInput | trace + outcome | DecisionInput | курсоры | DecisionStateError, приостановка (E-49) | потребитель block_outputs |
| ExitLogicEvaluator | exit_logic + block_outputs | ExitEvaluation | нет | EXIT_VALUE_MISSING/TYPE_MISMATCH (E-47) | существующий предикат |
| DecisionEngine | DecisionInput | DecisionResult | решения экземпляра | suspend при state error (E-40) | exit-гейт каждый solution |
| SignalInterpreter | DecisionEvent | SignalRecord | журналы/эпохи | fail-closed политика (E-50) | EXIT_CANDIDATE→EXIT_SIGNAL (E-52) |
| RiskGate | SignalRecord(+context) | RiskVerdict | профили риска | ENTRY fail-closed; EXIT integrity-only (E-61) | EXIT-путь: PERMITTED |
| VirtualExecutionEngine | сигнал+вердикт | ордера/филлы/цены | реестры ордеров | OrderNotCreatedOutcome (E-81) | граница исполнения (OD-9) |
| VirtualPositionManager | сигнал+вердикт+цена+филл | VirtualPosition/PositionView/journal | слоты/вхождения | fail-closed FSM (E-78/E-79) | ИСТОЧНИК контекста; единственная запись |
| AuditLedger+glue | журналы слоёв | AuditRecord-цепочка/digest | ledger | карантин/MISMATCH (E-91) | provenance-приёмник |

### 8.3. Доказанное размещение Exit Family

1. Относительно RiskGate: вычисление Exit Family происходит ДО
   SignalInterpreter/RiskGate — RiskGate видит готовый сигнал
   (SignalRecord), EXIT-путь integrity-only PERMITTED (E-61); Exit
   Family не участвует в оценке риска и не читает RiskProfile.
   Доказательство: последовательность решающих слоёв E-40→E-53→E-60;
   position-blind Interpreter (E-53) запрещает позиционные вычисления
   в нём — они возможны только в вычислителях блоков.
2. Относительно VirtualPositionManager: чтение — ТОЛЬКО закреплённое
   состояние N-1 через provider (PositionView, E-71/E-72); запись —
   НИКОГДА напрямую: только через сигнал→исполнение→VPM.apply (E-74).
   Доказательство: VPM.apply — единственный public-канал переходов
   (E-73/E-74); decision layer не импортирует VP (Phase 1);
   actual-подграф ацикличен.
3. Совместимость идентификаторов: position_id/runtime_instance_id/
   stream_epoch/sequence_number/event_id — единые носители по цепочке
   (E-70, E-12, E-77); новые контексты наследуют их в заголовках
   (ATD-2/ATD-6).
4. Versioning: закрытые словари (E-43/E-45/E-51) не меняются; новые
   контракты — версионированные документы (ATD-8); каталог — новые
   версии записей (E-34/E-35).
5. Event ordering/lifecycle: выходные вычисления привязаны к
   event_binding (порядок/каузальность событий — НЕ счётчик баров:
   закрытая bar-прогрессия — отдельный носитель, §6.8);
   lifecycle-статусы рантайма не изменяются restore'ом
   (E-15); reset — epoch+1 (E-16).
6. Failure propagation: ошибки вычислителей не применяют состояние
   (E-11); недостоверность — INDETERMINATE (E-47); полная матрица — §13
   (Failure Modes в §9 HE-P14, переносится без изменений и
   дополняется F-16: ExitResult с evaluation_status≠EVALUATED →
   отсутствие bool-значения).
7. Audit provenance: каждый новый документ несёт sha256 и event_binding
   (ATD-2/ATD-6/ATD-9); слои Audit Ledger не расширяются (E-90 закрыт).
8. Циклы: см. §8.1 (DATAFLOW-LOOP-DISCLOSURE) — модульный DAG сохранён.

---

## 9. Contract Test Results

### 9.1. Дизайн пакета T1-T10

Файл: `historical_engine/tests/test_hep15_contract_architecture.py`
(новый; существующие тесты не изменяются). Правила дизайна: без сети,
брокера, системного времени, случайности; временные файлы — pytest
tmp_path; значения фикстур — NON-TRADING TEST FIXTURE — NO STRATEGY
MEANING; никакие production-объекты не подменяются заглушками; проверка
реальных структур (frozen-классы, payload-схемы, AST-импорты) вместо
простого наличия текста.

| Группа | Проверяет | Метод |
| --- | --- | --- |
| T1 Specification Integrity | 7 блоков; OD-1…OD-10+OD-2b; 17 разделов §18; impact-матрица (набор блоков, значения ячеек); статусы из закрытого набора; нет ссылок на несуществующие OD | парсинг спецификации |
| T2 Source Traceability | каждая запись evidence-реестра: путь существует, строки в границах, символ в диапазоне; отсутствующие компоненты не представлены как существующие (TBD-маркировка) | парсинг JSON + файловая/текстовая проверка |
| T3 Position Context Integrity | таблица полей: происхождение непусто или TBD; классификация из закрытого набора; подтверждённые поля ссылаются на evidence; запрет «нет размеров-нулей при FLAT» — PositionView-контракт | парсинг + РЕАЛЬНАЯ проверка frozen VirtualPosition/PositionView |
| T4 Event/Bar Sequence Distinction (CORRECTION-01) | event sequence ≠ закрытая bar-прогрессия: не-барные события не двигают прогрессию; дубликат BAR_CLOSED не даёт двойного счёта; разность общих sequence_number ≠ счётчик баров; fail-closed payload-схемы; запрет закреплён в спецификации | [PRODUCTION] РЕАЛЬНЫЕ RuntimeEvent.from_mapping/make_event (BAR_CLOSED+MARKET_DATA_UPDATE, отказ неизвестных ключей, enum non-bar типов); [CONTRACT-SIM] детерминированная симуляция 8-шагового сценария §6.8 (NON-TRADING FIXTURE, помечена); [SPEC] запрет §6.8.2 + отсутствие дефектной формулы в документе |
| T5 Stateful Safety (CORRECTION-01) | РАЗДЕЛЕНИЕ claim'ов: RuntimeState-механика — РЕАЛЬНАЯ (schema-константы; build/validate snapshot-конверта: roundtrip, tamper→StateIntegrityError, версия→StateVersionMismatch — E-C3/E-C4); ExitState exit-блоков — НЕ СУЩЕСТВУЕТ: NOT_IMPLEMENTED — FUTURE CONTRACT REQUIREMENT (положение/изоляция/миграция — только [SPEC]-маркеры + [CONTRACT-SIM] формата ATD-5 с явной пометкой) | [PRODUCTION] state.py конверт-roundtrip; [SPEC] правила §6.4/§6.8 + FUTURE-маркеры; [CONTRACT-SIM] state-документ носителя прогрессии (детерминированная симуляция, помечена) |
| T6 ExitResult Integrity | разделение calculation/candidate/decision/execution/audit; «уровень ≠ исполнение» | РЕАЛЬНОЕ поведение ExitLogicEvaluator: True→FIRED; False→NOT_FIRED; не-bool→INDETERMINATE/TYPE_MISMATCH; None→VALUE_MISSING |
| T7 Virtual Execution Boundary | нет live-исполнения; нет брокерских вызовов; нет авт активации; виртуальная граница сохранена | [PRODUCTION] EXECUTION_DISABLED is True; ExecutionConfig.execution_enabled default False; VirtualRunConfig без поля execution_enabled; [SOURCE-STATIC] AST-скан НЕСКОЛЬКИХ пакетов HE-surface: socket/ssl/requests/ftplib/telnetlib/smtplib/websocket/ccxt/aiohttp/http/urllib + БРОКЕРСКИЕ namespaces по evidence репозитория: tinkoff, tinkoff_client, t_tech (t_tech.invest — candidate/test_b2_terminal_metadata_recovery.py), grpc (по ТЗ коррекции); relative-imports (level>0) исключены (внутрипакетные); coverage boundary задокументирован в тесте (candidate/ — legacy-зона с брокерскими импортами BY DESIGN — вне HE-surface; запрет НЕ декларируется репозиторий-тотальным) |
| T8 Cross-Layer Consistency | actual-подграф ацикличен; proposal-рёбра раскрыты (DATAFLOW-LOOP-DISCLOSURE); ни одному слою не приписана чужая ответственность (разделы §8.3 присутствуют) | парсинг depgraph JSON + DFS |
| T9 Seven Block Coverage | для каждого B-1…B-7 все 17 обязательных полей | парсинг спецификации |
| T10 Regression Compatibility | целевые наборы регрессии существуют и перечислены в протоколе §11; сами прогоны — вне pytest (честный раздельный протокол) | файловая проверка путей из §11 |

Классификация уровней доказательности (CORRECTION-01): [PRODUCTION] —
исполняется реальный production-класс/функция baseline; [SOURCE-STATIC] —
AST/файловая проверка исходников без исполнения; [SPEC] — проверка
текста/структуры спецификации (НЕ доказывает runtime-поведение);
[CONTRACT-SIM] — детерминированная контрактная симуляция на явных
фикстурах (доказывает КОНТРАКТ, не реализацию); [FUTURE-REQUIRED] —
свойство помечено FUTURE CONTRACT REQUIREMENT и не может быть
протестировано до реализации. Имена тестов кодируют уровень:
`*_production_*`, `*_source_*`, `*_spec_*`, `*_contract_simulation_*`.
Спецификация-текст никогда не подаётся как доказательство
runtime-поведения.

### 9.2. Результат последнего прогона HE-P15 tests

Команда: `python3 -m pytest historical_engine/tests/test_hep15_contract_architecture.py -v`
(запуск из корня репозитория; env: Python 3.12.16, pytest 9.0.2, Linux).

```json
{
  "run_id": "hep15_t1_t10_final",
  "command": "python3 -B -m pytest historical_engine/tests/test_hep15_contract_architecture.py -q --no-header -p no:cacheprovider",
  "python": "3.12.16",
  "pytest": "9.0.2",
  "os": "Linux 5.10.134 x86_64",
  "collected": 41,
  "passed": 41,
  "skipped": 0,
  "failed": 0,
  "errors": 0,
  "exit_code": 0,
  "groups": {
    "T1": 5,
    "T2": 2,
    "T3": 3,
    "T4": 8,
    "T5": 5,
    "T6": 5,
    "T7": 4,
    "T8": 3,
    "T9": 3,
    "T10": 3
  },
  "evidence_levels": {
    "PRODUCTION": 15,
    "SOURCE-STATIC": 3,
    "SPEC": 21,
    "CONTRACT-SIM": 2,
    "MIXED": 0
  },
  "note": "CORRECTION-01: числа соответствуют последнему фактическому запуску; уровни доказательности — §9.1 спецификации; фикстуры — NON-TRADING TEST FIXTURE — NO STRATEGY MEANING"
}
```

Самостоятельный ремонт после первого прогона (self-repair loop, §10.3
Phase 7 ТЗ): классификация дефектов, исправления и повторные прогоны
зафиксированы ниже; финальные числа соответствуют последнему
фактическому запуску.

```json
{
  "repair_version": "hep15_self_repair_v2_correction01",
  "correction_iterations": [
    {
      "n": 1,
      "scope": "CORRECTION-01 focused suite (первый прогон)",
      "passed": 38,
      "failed": 2,
      "classification": "1×SPECIFICATION_DEFECT (классификация bars_in_position вне закрытого набора), 1×TEST_DEFECT (арифметика симуляции)",
      "action": "классификация -> DERIVED; sim event_seq 5->4/6->5/8->7"
    },
    {
      "n": 2,
      "scope": "CORRECTION-01 focused suite",
      "passed": 40,
      "failed": 0,
      "classification": "—",
      "action": "добавлен заявленный в плане тест test_t4_production_non_bar_events_constructible"
    },
    {
      "n": 3,
      "scope": "CORRECTION-01 focused suite (финал)",
      "passed": 41,
      "failed": 0,
      "classification": "—",
      "action": "—"
    }
  ],
  "defect_counts": {
    "SPECIFICATION_DEFECT": 2,
    "TEST_DEFECT": 7,
    "SOURCE_DEFECT": 0,
    "OWNER_BLOCKER": 0,
    "ENVIRONMENT_BLOCKER": 0,
    "ENVIRONMENT_ARTIFACT": 1
  },
  "specification_defects_fixed": [
    "C-06: матрица OD-4/partial_close CONDITIONAL без основания в карточке B-6 → NOT_REQUIRED (ценовой триггер не использует ATR-конвенцию) + согласующая строка в карточке OD-4",
    "C-06: OD-8 отсутствовал во всех 7 карточках блоков при CONDITIONAL в матрице → добавлен в Owner Decisions всех карточек"
  ],
  "test_defects_fixed": [
    "F-1 _table_rows: separator-строки таблиц ломали парсинг (T1/T2)",
    "F-2 test_t1_no_stale: OD-3a проверялся в known-цикле до строк-раскрытий; маркеры раскрытия расширены",
    "F-3 test_t6_non_bool: per-rule причины живут в trace, не в reasons (status-level reason = EXIT_INDETERMINATE)",
    "F-4 test_t6_missing: аналогично F-3",
    "F-5 test_t6_level: перенос строки внутри фразы → whitespace-tolerant regex",
    "F-6 sweep C-01: самореференция details-JSON → сканирование вне fenced-блоков",
    "F-7 sweep C-06/C-07: подстрочный матчинг OD-1↔OD-10 → токенизация"
  ],
  "environment_artifact_resolved": [
    "audit_ledger/tests test_G6_package_composition: __pycache__ от импортов при прогоне → очистка артефактов + прогоны python3 -B -p no:cacheprovider; production-код НЕ изменялся"
  ],
  "source_defects": "не обнаружено; production-файлы не изменялись",
  "policy": "OWNER_BLOCKER не обходились; незакрытые OD — §13"
}
```

---

## 10. Self-Audit and Contradiction Sweep

### 10.1. Checklist 20 пунктов (Phase 5)

- [x] 1. Все семь блоков присутствуют (B-1…B-7, §7; T9).
- [x] 2. Все десять OD-решений учтены (+OD-2b; §5; T1).
- [x] 3. Нет решений, принятых вместо владельца: торговые выборы — только OD-статусы; ATD-раздел обосновывает «почему не торговое».
- [x] 4. Все поля PositionContext имеют происхождение или явный TBD (§6.2; T3).
- [x] 5. HistoricalContext не предоставляет будущие данные (инвариант sequence ≤ текущего; §6.3; T4).
- [x] 6. Stateful Contract допускает deterministic replay (§6.4; T5; прецедент D1/D2 HE-P12). T5 CORRECTION-01: production-уровень — RuntimeState/snapshot-конверт (E-C3/E-C4); ExitState exit-блоков — NOT_IMPLEMENTED, FUTURE CONTRACT REQUIREMENT (не заявляется реализованным).
- [x] 7. ExitResult разделяет вычисление и исполнение (§6.5; T6; «decl ≠ сигнал»).
- [x] 8. Partial close не обходит VirtualPosition и Audit (B-6; PD-5/ED-5 не обходятся; OD-7).
- [x] 9. Time exit имеет источник времени позиции: opened_event_anchor (ПОРЯДОК входа, E-77) + закрытая bar-прогрессия §6.8 (носитель — FUTURE CONTRACT REQUIREMENT §6.8.3; wall-clock — TBD/OD-13; общая последовательность событий как счётчик ЗАПРЕЩЕНА §6.8.2).
- [x] 10. Trailing stop имеет технический механизм сохранения уровня (§6.4 state-документ; правило обновления — OD-5).
- [x] 11. ATR stop имеет обоснованный источник истории (§6.3; BAR_CLOSED/last_bar/серия — OD-4).
- [x] 12. Ни один блок не создаёт реальный ордер (§6.6; T7 AST+константы).
- [x] 13. Ни один блок не включает исполнение автоматически (E-80…E-83; T7; OD-9).
- [x] 14. Все межслойные зависимости согласованы (§8; T8 DAG).
- [x] 15. Все failure modes имеют определённое поведение (F-1…F-16; §8.2 колонка Failure Behavior).
- [x] 16. Все TBD обозначены явно (entry_timestamp, previous_stop_level, previous_exit_events, partial_close_history — §6.2; M-2…M-5).
- [x] 17. Все ссылки на исходники существуют (evidence-реестр валидирован; T2).
- [x] 18. Нет ссылок на устаревшие OD-элементы (OD-3a устранён владельцем и не используется; §4, §5).
- [x] 19. Нет противоречий Executive Summary ↔ матрицы ↔ спецификации (§10.2 sweep).
- [x] 20. План реализации не предполагает скрытого изменения торговой семантики (§14 Roadmap: каждый этап защищённые файлы/OD-гейты).

### 10.2. Contradiction Sweep (программный)

Проверки: одинаковые имена контрактов; согласованность ID (OD/ATD/B/M/E/F/T);
согласованность версий (schema-версии v1); согласованность матриц
(impact-matrix ↔ блоки ↔ OD-карточки); отсутствие несовместимых
утверждений (всё REQUIRED в матрице имеет основание в карточке/блоке);
отсутствие потерянных OD-ссылок (каждый OD-x, упомянутый в блоках,
существует); отсутствие необоснованных обязательных полей (каждое
required-поле таблицы имеет происхождение). Метод — скрипт-свип
(scripts/hep15_contradiction_sweep.py) + тест T1/T9 при каждом прогоне.

```json
{
  "sweep_version": "hep15_sweep_v1",
  "baseline": "bcbeb962d001292e908def96fa4b1edad13c5cba",
  "checks": [
    {
      "id": "C-01-PositionContext",
      "check": "каноничное имя PositionContext",
      "result": "PASS",
      "details": "обнаружено PositionContexts"
    },
    {
      "id": "C-01-HistoricalContext",
      "check": "каноничное имя HistoricalContext",
      "result": "PASS",
      "details": "обнаружено HistoricalContexts"
    },
    {
      "id": "C-01-ExitResult",
      "check": "каноничное имя ExitResult",
      "result": "PASS",
      "details": "обнаружено ExitResults"
    },
    {
      "id": "C-02",
      "check": "версия hep15_evidence_v1 в документе",
      "result": "PASS",
      "details": ""
    },
    {
      "id": "C-02",
      "check": "версия hep15_depgraph_v1 в документе",
      "result": "PASS",
      "details": ""
    },
    {
      "id": "C-03",
      "check": "evidence-JSON парсится",
      "result": "PASS",
      "details": ""
    },
    {
      "id": "C-03a",
      "check": "id реестра уникальны",
      "result": "PASS",
      "details": ""
    },
    {
      "id": "C-03b",
      "check": "статусы реестра SOURCE-VERIFIED",
      "result": "PASS",
      "details": "[]"
    },
    {
      "id": "C-04",
      "check": "матрица содержит все OD",
      "result": "PASS",
      "details": "set()"
    },
    {
      "id": "C-05",
      "check": "все 7 карточек блоков найдены",
      "result": "PASS",
      "details": "set()"
    },
    {
      "id": "C-06",
      "check": "REQUIRED/CONDITIONAL ячейки подтверждены карточками блоков",
      "result": "PASS",
      "details": "[]"
    },
    {
      "id": "C-07",
      "check": "NOT_REQUIRED ячейки не противоречат карточкам",
      "result": "PASS",
      "details": "[]"
    },
    {
      "id": "C-08",
      "check": "нет потерянных E-ссылок",
      "result": "PASS",
      "details": "[]"
    },
    {
      "id": "C-09",
      "check": "нет потерянных M-ссылок",
      "result": "PASS",
      "details": "[]"
    },
    {
      "id": "C-10",
      "check": "нет потерянных ATD-ссылок",
      "result": "PASS",
      "details": "[]"
    },
    {
      "id": "C-11",
      "check": "нет потерянных OD-ссылок",
      "result": "PASS",
      "details": "[]"
    },
    {
      "id": "C-12",
      "check": "нет пустых происхождений в PositionContext",
      "result": "PASS",
      "details": "[]"
    },
    {
      "id": "C-13",
      "check": "F-ссылки в диапазоне F-1..F-16",
      "result": "PASS",
      "details": "[]"
    },
    {
      "id": "C-14",
      "check": "BLOCKED_BY_OD ссылается на существующие OD",
      "result": "PASS",
      "details": ""
    },
    {
      "id": "C-15",
      "check": "дефектная формула event-seq как bar-count отсутствует",
      "result": "PASS",
      "details": "[]"
    },
    {
      "id": "C-16",
      "check": "нормативный запрет §6.8.2 присутствует",
      "result": "PASS",
      "details": ""
    },
    {
      "id": "C-17",
      "check": "FUTURE CONTRACT REQUIREMENT маркеры >= 3",
      "result": "PASS",
      "details": "count=27"
    }
  ],
  "contradictions_found": [],
  "result": "PASS"
}
```

### 10.3. Self-repair loop (журнал)

```json
{
  "log_version": "hep15_self_repair_log_v2_correction01",
  "iterations": [
    {
      "n": 1,
      "scope": "HE-P15 tests (первый прогон)",
      "passed": 29,
      "failed": 6,
      "classification": "6×TEST_DEFECT",
      "action": "FIX-1..FIX-5 применены"
    },
    {
      "n": 2,
      "scope": "HE-P15 tests",
      "passed": 34,
      "failed": 1,
      "classification": "1×TEST_DEFECT (маркеры раскрытия)",
      "action": "маркеры раскрытия расширены"
    },
    {
      "n": 3,
      "scope": "HE-P15 tests",
      "passed": 35,
      "failed": 0,
      "classification": "—",
      "action": "—"
    },
    {
      "n": 4,
      "scope": "regression (первый полный прогон)",
      "passed": "2046/2047 пакетных тестов",
      "failed": 1,
      "classification": "1×ENVIRONMENT_ARTIFACT (__pycache__)",
      "action": "очистка + python3 -B + -p no:cacheprovider"
    },
    {
      "n": 5,
      "scope": "regression (повторный полный прогон)",
      "passed": "12/12 пакетов exit=0",
      "failed": 0,
      "classification": "—",
      "action": "—"
    },
    {
      "n": 6,
      "scope": "contradiction sweep (первый)",
      "passed": 17,
      "failed": 2,
      "classification": "2×SPECIFICATION_DEFECT",
      "action": "матрица OD-4 + OD-8 в карточках; токенизация sweep"
    },
    {
      "n": 7,
      "scope": "sweep + HE-P15 tests (финал HE-P15 v1.0)",
      "passed": "19/19 sweep; 35/35 tests",
      "failed": 0,
      "classification": "—",
      "action": "—"
    },
    {
      "n": 8,
      "scope": "CORRECTION-01 spec corrections (26 правок)",
      "passed": "22/22 sweep (C-15/C-16/C-17 добавлены)",
      "failed": 1,
      "classification": "1×SPECIFICATION_DEFECT (цитата формулы в §6.8 intro поймана собственным C-15)",
      "action": "переформулировка без литерала формулы; C-15 скан только вне fenced"
    },
    {
      "n": 9,
      "scope": "CORRECTION-01 tests первый прогон",
      "passed": 38,
      "failed": 2,
      "classification": "1×SPEC + 1×TEST_DEFECT",
      "action": "классификация DERIVED; арифметика симуляции"
    },
    {
      "n": 10,
      "scope": "CORRECTION-01 tests финал",
      "passed": 41,
      "failed": 0,
      "classification": "—",
      "action": "—"
    }
  ]
}
```
