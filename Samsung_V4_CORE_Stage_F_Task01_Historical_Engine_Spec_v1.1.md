# SAMSUNG-V4-CORE · STAGE F · TASK 01
# Разведка Historical Engine и техническая спецификация этапа F

**Stage F: Historical Engine Integration & Parity Validation — архитектура, точки интеграции, риски, план шагов, parity-матрица и критерии приёмки**

| Параметр | Значение |
|---|---|
| Репозиторий | cristal-hub/Samsung-V4-CORE (ветка `main`) |
| Версия документа | **v1.1 — исправленная (по замечаниям независимого аудита; заменяет v1.0)** |
| Базовый коммит (актуальный HEAD `main`) | `a19db52bead22d3584acbb5e11483bdd13f98f7c` («Add files via upload», 2026-12-16T14:39:57+03:00) |
| Базовый коммит исходной разведки (v1.0) | `6e3c53956b3db3b2cad1c2a98c59a1c9966f2d73` — использовался в v1.0; признан устаревшим аудитом |
| Дата проверки baseline | 16 декабря 2026 г. |
| Stage E | принят; Windows Regression #5 (прогон владельца): 23/23 selected suite PASS, 0 FAIL, 0 TIMEOUT, 0 INFRA, 1 ожидаемый legacy SKIP |
| Последний задокументированный полный прогон в репозитории | WRC-R2 §9 (POSIX, Python 3.12.16): 23/23 PASS, `historical_engine` 818 passed |
| Режим | READ ONLY · RESEARCH ONLY · VIRTUAL EXECUTION ONLY · NO LIVE ORDERS · NO REAL MONEY · NO BROKER EXECUTION |

**Статус коррекции:** настоящая версия — исключительно корректировка документации. Изменён только этот Markdown-файл; PDF, DOCX, обе архитектурные схемы (PNG) и все остальные файлы репозитория не изменялись. Реализация Stage F не начиналась.

---

## Сводка исправлений v1.1 (перечень по пунктам аудита)

Полный журнал — Приложение Б. Кратко:

1. **Baseline актуализирован**: все утверждения приведены к `main` @ `a19db52`; удалены утверждения v1.0, основанные на устаревшем состоянии рабочей копии песочницы (блок «1237 файлов в индексе / два содержательных файла runner» — П-1 v1.0 закрыт: упрочнение runner закоммичено сериями WRC-R1/WRC-R2 и W-коммитами).
2. **Исправлено количество parity-категорий в резюме**: было «Пять категорий (1–4, 6, 8а, 9, 10)» — фактически перечислено восемь; теперь «Восемь категорий (1, 2, 3, 4, 6, 8(а), 9, 10)» (соответствует F0 §8, `HE_P16_STAGE_F0_PREFLIGHT_REPORT.md:299-316`).
3. **Разделены обязательные результаты Stage F и отложенные решения**: Q-3 и OD-RT-2 явно выведены из обязательного объёма; устранено противоречие «Stage F закрывает Г-2…Г-5» против фактического статуса Г-5 (Г-5 = Q-3 — отложенное owner-решение, см. §7.1).
4. **Определены обязательные и допустимые статусы parity при приёмке** (§10.3).
5. **Разделены SHA-защищённые файлы и разрешённые точки интеграции** (§5.1a): 28 защищённых production-файлов, из них ровно два (`virtual_execution/composition.py`, `historical_engine/virtual_integration.py`) образуют allowlist D-F2-6/F0-OD-A — единственные разрешённые точки правки под TC-1, с SHA-протоколом.
6. **Согласованы SF-0…SF-5, таблица решений и критерии приёмки** (§7.2, §9, §11): SF-5 переопределён как контейнер отложенных работ вне обязательного Stage F.
7. **Проверены все ссылки**: исправлены устаревшие/ошибочные (runner-строки, `targets_for`, `REASON_*` провайдера, `test_he3_t06_*`, `test_hc_*`, «F0 §2» для объёмных утверждений, полные пути к документам); несуществующие доказательства не заменялись предположениями.
8. **Отражено фактическое состояние интеграции**: HE-P17 и HE-P18 F2 (provisioning HistoricalContext) закоммичены в `main` и изменили выводы v1.0 о «нуле production call-sites»; добавлены модуль `historical_engine/context_integration.py`, контур post-delivery provisioning, новые пробелы/риски/шаги.

---

## 1. Резюме для владельца

Настоящий документ — результат задачи Stage F / Task 01 «Historical Engine Reconnaissance & Implementation Specification» в исправленной версии v1.1 после независимого аудита. Разведка v1.0 выполнялась чтением; коррекция v1.1 выполнялась исключительно сверкой с деревом `origin/main` @ `a19db52`. Ни один файл production-кода не изменён. Цель документа — спецификация, по которой Stage F (Historical Engine Integration & Parity Validation) может быть реализован без архитектурных догадок и без перестройки работающей системы.

**Вывод 1. Historical Engine — полный замкнутый контур, соединённый с реальным производственным ядром.** Цепочка HE-1 (безопасная загрузка CSV в `HistoricalDataset`) → HE-2 (`HistoricalEventDriver`: детерминированный порядок `(event_time, FIGI)`, синглтон-батчи `BAR_CLOSED`) → HE-3 (`VirtualIntegrationBuilder.build`: сборка полного стека H.2 → H.3 → H.5 → H.6 → H.7.0 → H.7.1 → H.7.2.5 → H.7.3.1 → H.7.5 → H7.4 штатными публичными API) → HE-4 (детерминированный сбор результатов) реализована и покрыта тестами (`historical_engine/virtual_integration.py:496-703, 851-988`; suite `historical_engine` реестра — `scripts/run_regression.py:471-480`). Контур сертификации Stage F1 (`event_certification.py`, `carrier_integration.py`) добавляет доверенную ленту принятых событий и post-factum корреляцию (`historical_engine/carrier_integration.py:1555`).

**Вывод 2 (обновлён). Состояние контуров контекста после HE-P17 / HE-P18 F2.** В v1.0 утверждалось «ноль production call-sites» — это отражало устаревший baseline `6e3c539`. На актуальном `main` граница G01 (HE-P17 R1, `HE_P17_R1_G01_BOUNDARY.md`) устранена для provisioning-канала: поставка HE-P18 F2 добавила production-интеграционный компонент `historical_engine/context_integration.py` (1091 строка), который ПО ЗАВЕРШЁННОМУ успешному прогону выполняет provisioning каждого принятого события через СУЩЕСТВУЮЩИЙ Stage D wiring (`exit_glue/historical_context_wiring.py`) с тройной identity-цепочкой, per-bar no-lookahead proof и typed handoff в `HistoricalContextDeliveryLedger` (атомарный batch — коррекция `6c2beda`, тест S27). Статус поставки HE-P18 F2 — официально **PARTIAL — PROVISIONING INTEGRATED, CONSUMER NOT READY** (`HE_P18_F2_FINAL_DELIVERY_REPORT.md`): реального trading-потребителя контекста в архитектуре нет (BlockExecutionContext v1 — protected H.3; composition root — protected), фиктивный consumer не создавался. Граница G02 не затронута: `EXECUTION_DISABLED = True` (`virtual_integration.py:160`), orders/fills == 0, H7.5-стек отдельный. TC-1 PositionContext по-прежнему не подключён к композиции (F0-OD-A) — это остаётся обязательным шагом Stage F (SF-1).

**Вывод 3 (исправлен счёт). Parity-протокол спроектирован, харнесс отсутствует.** Контракт parity утверждён в F0 (`HE_P16_STAGE_F0_PREFLIGHT_REPORT.md:299-316`) — **десять категорий (1–10)**; детализирован в архитектурном черновике F3 (`HE_P16_STAGE_F3_PARITY_ARCHITECTURE_DRAFT.md`: 10 разделов отчёта, 8 статусов, `config_digest`, O(N)-слияние, per-instrument slices). Каталог `verification/he_p16_stage_f3/` не существует — F3 не реализован. **Восемь категорий (1, 2, 3, 4, 6, 8(а), 9, 10) уже доказуемы существующими тестами**; категория 5 (Position context) активируется шагом SF-1 (подключение TC-1); категория 7 (Exit-result) принципиально вне Stage F (семантика exit не ратифицирована — OD-2/OD-3); ветвь 8(б) (fills при включённом исполнении) — вне Stage F по границе G02. Доказательная база категорий расширена поставкой HE-P18 F2 (identity/no-lookahead/determinism: F2-S05/S06/S11/S24/S25).

**Вывод 4 (подтверждён). Главный системный пробел — отсутствие production BlockExecutor.** Исторический прогон по умолчанию исполняет принятый fixture-каталог H.3 и штатные тестовые исполнители (`virtual_integration.py:56-64, 501-512`); производственные исполнители блоков отсутствуют (gap G-01 master roadmap: `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/MASTER_ARCHITECTURE_RESEARCH_AND_IMPLEMENTATION_ROADMAP.md:896` — «7 catalog entries SPECIFIED; 0 executors»). Это не блокирует контекстную интеграцию и parity-харнесс (SF-1/SF-2 работают на любом исполнителе), но означает: end-to-end «настоящая стратегия» в Stage F недостижима и не требуется (объём Stage F — F0 §12: «Не требуется для Stage F»: `HE_P16_STAGE_F0_PREFLIGHT_REPORT.md:397`; состав F1/F2/F3 — F0 §14, `:413+`).

**Рекомендация.** Реализовывать Stage F по плану раздела 9: **SF-0 → SF-1 → SF-2 → SF-3 → SF-4** в каноническом порядке T-0 → F2(TC-1) → F3-A (`HE_P16_STAGE_F3_PARITY_ARCHITECTURE_DRAFT.md` §13; `HE_P16_R1_INTEGRATED_ROADMAP.md` §5). Provisioning-канал TC-2 уже реализован в HE-P18 F2 и принят как PARTIAL — SF-2 только использует готовые свидетельства, повторная реализация запрещена; обязательные шаги: SF-1 (TC-1 PositionContext), SF-2 (parity-харнесс F3-A), SF-3 (реестр), SF-4 (полная регрессия). Перед SF-1 требуется ратификация владельцем четырёх решений: F0-OD-A, OD-RT-3-A, OD-RT-1, Q-6 (§7.2). Q-3, OD-RT-2, OD-4, G-19, ExitResult wiring — отложенные решения ВНЕ объёма реализации Stage F (§7.1, §9.2 SF-5). При этом Q-3 остаётся ограничением приёмки: пока связанные разделы имеют NOT_COLLECTED, результат Stage F не может получить полный PASS (§10.3). Принцип доказанности сохраняется: предпочтение — честному PARTIAL/INCOMPLETE с конкретным блокером перед фиктивным PASS; механизм 8 статусов parity и запрет агрегированного VERIFIED встроены в спецификацию харнесса.

---

## 2. Методология коррекции и границы

### 2.1. Источники и ограничения метода (v1.1)

* **Первоначальная коррекция v1.1** выполнена только по дереву `origin/main` @ `a19db52` (чтение через `git show`/`git ls-tree`/`git grep`; `git fetch origin main` обновлял только remote-tracking-ссылку; рабочее дерево, локальные ветки и история не изменялись). Последующая точечная коррекция трёх замечаний выполнена отдельным документационным commit `7b9de10` в `main`; она не меняла код и другие файлы.
* Все ссылки вида `файл:строка` в настоящей версии соответствуют **`origin/main` @ `a19db52`**. Нумерация строк приведена для навигации и может сместиться после любых правок.
* pytest не запускался; количественные данные о тестах взяты из реестра регрессии и принятых отчётов (`scripts/run_regression.py:338-619`; `WRC_R2_CORRECTION_REPORT.md` §9; `HE_P18_F2_REGRESSION_REPORT.txt`; `HE_P16_R1_4_POSIX_REGRESSION_REPORT.md:35-36`), а не из нового прогона.
* Каждый якорь из v1.0 был перепроверен на `a19db52` (96 точек проверки); результаты — в Приложении Б. Ссылки, факт по которым на актуальном baseline отсутствует, помечены как открытые вопросы и НЕ заменены предположениями.
* Grep-аудиты (call-sites wiring, `EXECUTION_DISABLED`, `historical` в `candidate/`, MOEX-STRATEGY-LAB) выполнены по дереву `origin/main`.

### 2.2. Что исследовано

Ядро `historical_engine` (53 .py-файла, включая тесты; production-код без тестов — 15 модулей, 8 829 строк; с поставкой HE-P18 F2 включает `context_integration.py`); оркестрация `runtime_orchestration` (H.5); стек исполнения `virtual_execution` / `virtual_position` / `risk_gate`; контрактный слой `exit_contracts` и glue-слой `exit_glue`; аудит-связка `execution_audit_glue` + `audit_ledger`; цепочка решений `decision_engine` / `decision_stream` / `signal_interpretation`; базовые пакеты H.2 (`Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED`) и H.3 (`strategy_runtime`); `candidate/` (точки входа, режим песочницы); документация `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/*`, корневые отчёты `HE_P16_*`, `HE_P17_*`, `HE_P18_F2_*`, `WRC_R1/R2_*`; реестр и самотесты регрессии `scripts/`.

### 2.3. Что сознательно не входило в разведку

Динамическое поведение (запуски, профилирование); Windows-специфика сверх принятых отчётов серии R1.x/WRC; внутренняя логика `candidate/` legacy-runtime (кроме точек входа и режима песочницы); `durable_persistence` H7.6 (только точки связи с аудитом — `durable_persistence/recovery/crosslayer.py:100-101, 393-415`). Эти области не пересекаются с изменениями Stage F и не влияют на его спецификацию.

---

## 3. Базовое состояние (baseline)

### 3.1. Состояние git (актуализировано)

* **HEAD `main` = `a19db52bead22d3584acbb5e11483bdd13f98f7c`** («Add files via upload», дата коммита 2026-12-16T14:39:57+03:00); история линейная, 181 файл в корне; `git log` без переписываний.
* Утверждения v1.0 о незакоммиченном runner'е (раздел 3.1 v1.0: «1237 файлов; содержательные отличия — два файла runner») **устарели и удалены**: упрочнение regression runner закоммичено в `main` (WRC-R1: `scripts/run_regression.py` +165/−47 и `scripts/tests/test_run_regression.py` +254/−…; WRC-R2: `audit_ledger/tests/test_group_g_boundaries_ast.py`, `HE_P16_R1_1_PASS_FLOOR_POLICY.md`; далее W-серия самотестов `6281930…a2a5d9b`, калибровка floor `h7_6_r5` `bb5daad…cd577d1`, фикс `test_i_determinism` `ec58033`).
* Production-код между `6e3c539` и `a19db52` изменился **только** добавлением `historical_engine/context_integration.py` (1091 строка, HE-P18 F2) — все прочие отличия диапазона: новые тесты (`test_hep17_determinism.py` 170 строк, `test_hep17_end_to_end_integration.py` 1290 строк, `test_hep18_f2_context_integration.py` 1371 строка), тестовые правки (`audit_ledger`, `runtime_orchestration/tests/test_i_determinism.py`, `verification/h7_6_r5/test_correction_r5b/c/d.py`), runner/реестр и документация. Файлы `virtual_integration.py`, `event_driver.py`, `carrier_integration.py`, `composition.py`, `exit_glue/*`, `exit_contracts/*` — бит-в-бит идентичны v1.0-якорям.

### 3.2. Регрессия и Stage E (актуализировано)

* **Реестр регрессии** (`scripts/run_regression.py`, SCHEMA_VERSION=4 на `:212`; `REGISTRY` на `:338-619`): 24 suite, из них **23 в дефолтном прогоне**; `candidate_legacy` исключён как LEGACY (`:600-618`) с задокументированными 9 постоянными отказами окружения (549 passed + 35 skipped; никогда не объявляется зелёным). Дрейф реестра fail-closed: `EXIT_REGISTRY_DRIFT = 3` (`:217`; правила discovery/pruning — `:671-688`, `reviev-inbox-f1-c03` явно исключён на `:688`).
* **Классы floors** (политика — `HE_P16_R1_1_PASS_FLOOR_POLICY.md` §3/§5/§7/§10): STABLE — 20 наборов, сумма floors **ровно 3438**; PLATFORM_VARIABLE — три: `h7_6_r3` с картой `{nt: 257, posix: 259}` (WRC-R1 WS-A), `h7_6_r5` с картой `{nt: 126, posix: 128}` (калибровка `bb5daad`, тесты `eb0ca14`/`cd577d1`), `scripts_selftest` floor 119 (минимум; фактический счётчик вырос, рост floor не ограничивает — §7 политики). Полный реестр — Приложение А.
* **Stage E (принят)**: полный Windows Regression #5 — прогон владельца на целевой Windows-среде, результат по данным владельца: 23/23 selected PASS, 0 FAIL, 0 TIMEOUT, 0 INFRA, 1 ожидаемый legacy SKIP (candidate_legacy). Репозитарные якоря: чек-лист/ожидания Windows-приёмки R1.4 — `HE_P16_R1_4_WINDOWS_ACCEPTANCE_REPORT.md` (строка 29: «Полная regression — 23/23 PASS, exit 0»; сам отчёт исполнителя честно помечает Windows-приёмку NOT RUN — Linux-среда); POSIX-доказательства исполнителя — `HE_P16_R1_4_POSIX_REGRESSION_REPORT.md:35-36` (два прогона 23/23, счётчики бит-в-бит).
* **Последние полные прогоны на main** (POSIX, Python 3.12.16; Windows-команды не выполнялись): WRC-R1 §G1 (база `e647920` + поставка) — 23/23 PASS, `historical_engine` 818, `audit_ledger` 152; **WRC-R2 §9** (база `7dab275` + поставка) — 23/23 PASS, `historical_engine` **818**, `audit_ledger` **154**, `scripts_selftest` 170 passed + 36 skipped, exit 0. После WRC-R2 в `main` вошли только тестовые/реестровые изменения (см. §3.1); свежий полный прогон точного HEAD `a19db52` в репозитории не зафиксирован → обязателен на шаге SF-0 (риск R-13).
* **Historical Engine**: floor suite `historical_engine` = 766 (минимум); фактический счётчик после поставок HE-P17/HE-P18 F2: 791 → 817 (+26 тестов F2) → **818** (+S27 атомарной коррекции `6c2beda`). Рост floor не ограничивает (политика §3); перекалибровка — отдельное owner-решение.
* **Python/платформа (честно)**: фактическая среда исполнителей поставок — Linux/Python 3.12.16; Python 3.11 в среде отсутствовал (прогоны 3.11 и Windows-приёмка HE-P16/P17/P18 — NOT RUN, не подменялись).

### 3.3. Терминологический словарь (устранение коллизий имён)

В репозитории сосуществуют одноимённые понятия; смешение недопустимо.

| Термин | Значение | Не путать с |
|---|---|---|
| «Stage F» master roadmap | wiring ExitResult-адаптера (`MASTER_…ROADMAP.md:1071-1073`) — этап 5 плана «Этапы 6–10», НЕ текущая задача | задачей владельца «Stage F: Historical Engine Integration & Parity Validation» |
| F-серия HE-P16 | F0 (preflight), F1 (сертификация+носитель — реализована), **F2 (интеграция PositionContext/TC-1 в композицию — НЕ реализована)**, F3 (post-factum parity-харнесс — НЕ реализована) | — |
| «HE-P18 F2» | поставка Historical Context Production Integration (TC-2/Stage D provisioning; `context_integration.py`) — реализована, принята PARTIAL | F2 из F-серии (это РАЗНЫЕ работы) |
| G-01/G-02 master roadmap | gap-IDs (`MASTER_…ROADMAP.md:896-897`: G-01 — production BlockExecutor; G-02 — Position context channel) | HE-P17 R1 G01/G02 (границы интеграции контекста и исполнения) и тест-ID F3-G01 (`HE_P16_STAGE_F3_PARITY_ARCHITECTURE_DRAFT.md:160`), test_G01/test_G02 (`decision_engine/tests/test_g_params_profiles.py:28,52`) |
| Г-xx настоящей спецификации | реестр пробелов §7.1 (Г-1…Г-11) | указанными выше |
| SF-0…SF-4 | шаги реализации Stage F (§9.2) | SF-5 — контейнер отложенных работ ВНЕ Stage F |

Статус границ HE-P17 R1 на актуальном baseline: **G01** — закрыта для provisioning-канала (HE-P18 F2; потребителя контекста нет — см. Г-2c); **G02** — остаётся открытой границей по умолчанию (`HE_P18_F2_EXECUTION_BOUNDARY.md`; не входит в Stage F без отдельного задания).

---

## 4. Результат 1. Карта текущей архитектуры Historical Engine

### 4.1. Три банды и их связи

Архитектура делится на три банды (Рисунок 1; схема не перерисовывалась в рамках коррекции — фактическое добавление контура provisioning зафиксировано текстом §6.1a). Банда A — принятое защищённое ядро Samsung (H.2 → H.3 → H.5 → H.6 → H.7.x → H7.4), которое Stage F не изменяет. Банда B — пакет `historical_engine` (HE-1…HE-4, контур F1 и новый контур provisioning HE-P17/F2), собранный вокруг ядра штатными публичными API. Банда C — контрактный слой контекста (`exit_contracts`), wiring (`exit_glue`), parity-харнесс (отсутствует) и регрессионная инфраструктура. Связь B→A полностью реализована; связь C→B реализована для TC-2 в post-delivery режиме (HE-P18 F2) и остаётся предметом Stage F для TC-1 (in-stream, SF-1) и для F3-A харнесса.

### 4.2. Ядро пакета historical_engine

Линия наследования стадий: HE-1 → HE-2/HE-2-A → HE-3 → HE-4 → HE-P3…P9 → HE-P14/P15 → F0/F1 → HE-P17 (разведка/границы) → HE-P18 F2 (provisioning-интеграция).

Таблица 1. Модули `historical_engine`: публичный API и роль (размеры — `origin/main` @ `a19db52`)

| Модуль (строк) | Публичный API | Роль и ключевые гарантии |
|---|---|---|
| `data_source.py` (1022) | `HistoricalDataSource.load(specs, …)` → `HistoricalDataset`; `HistoricalDatasetManifest`; `HistoricalBar`; `DataSource*Error` | HE-1. Строгая загрузка CSV V1 (`time,open,high,low,close,volume[,is_complete]`; ISO-8601 UTC; без автоправок и пересортировок; отказ одного файла = отказ набора); per-file SHA-256 + детерминированный `dataset_sha256` (`:11-102, :679`) |
| `clock.py` (152) | `SimulationClock.advance_to(event_time)` | HE-1. Движение назад → `ClockBackwardAdvanceError`; время события = время доставки (`:119-152`) |
| `event_driver.py` (724) | `HistoricalEventDriver(dataset, clock, runtime_sink, instrument_directory, execution_run_id, stream_epoch, source_label).run()` → `DeliveryReport` | HE-2/HE-2-A. Порядок `(parse_event_time, FIGI)` (`:32-56`); синглтон-батчи (`:52-64`); контракт результата sink (`:93-118`); статусы `DELIVERED`, `STOPPED_CLOCK_ERROR`, `STOPPED_DELIVERY_ERROR`, `STOPPED_RUNTIME_REJECTION` (`:264-266`); SESSION-события отключены (`:486-487`) |
| `virtual_integration.py` (995) | `VirtualRunConfig`; `VirtualIntegrationBuilder.build()`; `VirtualIntegration`; `HistoricalExecutionSink`; `VirtualHistoryRunner`; `EXECUTION_DISABLED` | HE-3. Композиционный корень полного стека (`:496-703`); sink с 7-шаговым fail-closed контрактом (`__call__ :851-913`); runner с `finalize_audit` (`:926-988`); исполнение жёстко выключено (`:160, :205-212, :352-355, :627-634`) |
| `results.py` (1574) | `HistoricalRunSources.from_virtual_integration()`; `HistoricalRunResultsCollector.collect()` → `HistoricalRunResult` | HE-4. Девять разделов результата; `MetricValue`: measured/unavailable/not_applicable/not_collected; `result_sha256`, canonical_json (`:290-1001`); cross-consistency `execution_enabled` (`:1182-1208`) |
| `event_certification.py` (352) | `certify_accepted_bar_closed(event, outcome, instance)` → `CertifiedAcceptedEvent` | F1. Единственный доверенный производитель сертификатов принятых BAR_CLOSED (AST-монополия); принимает только реальные RuntimeEvent/DispatchOutcome/RuntimeInstance (`:170-310`) |
| `carrier_integration.py` (2069) | `BarProgressionCarrierRuntime.observe_accepted` (`:986`); snapshot `:1324` / restore_snapshot `:1332`; `AcceptedBarParity` `:424`; `CertifiedProgressionSink` `:1456`; `correlate_delivery_report` `:1555`; restore_trusted_parity `:697` | F1. Носитель bar-прогрессии; post-factum корреляция ленты с DeliveryReport; доверенные отказы B-4/B-7/B-8 (Correction 03R) |
| `context_integration.py` (1091) — НОВЫЙ (HE-P18 F2) | `HistoricalContextProductionPipeline` (`:1015`; `run` `:1047`); `HistoricalContextProductionIntegrator` (`:530`; `provision_all` `:574`); `HistoricalContextDeliveryLedger` (`:307`; атомарный `deliver_many` `:329`); `CONTEXT_INTEGRATION_REASON_CODES` — 22 причины (`:136-166`) | HE-P18 F2. Post-delivery provisioning TC-2/Stage D по завершённому DELIVERED-отчёту; witness rid↔event через DECISION_STREAM аудит (`:751-813`); identity-приёмка 8 полей (`:814-854`); per-bar provenance (`:855-900`); канонический отчёт + sha256 (`:948-1002`); execution-boundary guards (`:467-476`, `:1037-1040`) |
| `production_blocks/` (5 файлов) | bar_range, candle_body, candle_direction, volume_value, registration | HE-P3…P9. Вычислительные блоки; регистрация в BlockRegistry/ExecutiveBlockRegistry (`production_blocks/registration.py:47-48`); исполнители в дефолтной сборке — fixture (см. §7.1, Г-1) |

### 4.3. Композиционный корень HE-3 (точка интеграции TC-1)

`VirtualRunConfig` (`virtual_integration.py:205-355`) — неизменяемая конфигурация прогона: dataset, bindings (figi, ticker, instrument_id — покрытие ровно figi набора), definition_mapping/profile_mapping (`strategy_definition_v1` / `parameter_profile_v1`, совпадающий strategy_id), execution_run_id (валидация H.3), data_source_id, execution_policy_version, risk_constraints, risk_profile_id/risk_policy_version, decision_condition_bindings (`:243`), decision_scoring_threshold_param (`:247`), position_policy (`:250`), price_source_label (`:254`), instance_id_prefix (`:257`), stream_epoch (`:260`), source_label (`:261`), опциональные specification_registry / executive_registry (`:264/:268`). Критично: поля execution_enabled не существует (`:205-212`); финальный guard поднимает `VirtualIntegrationStateError` при `EXECUTION_DISABLED != True` (`:352-355`).

`VirtualIntegrationBuilder.build` (`:496-703`) — детерминированная сборка: реестры (дефолт — принятый fixture-каталог H.3, `:501-512`) → DefinitionStore/ProfileStore/ActiveSelectionManager → `InstrumentDirectory.bind` → ExecutionRunRegistry + RuntimeManager с детерминированными генераторами идентификаторов → `RuntimeAssembler.assemble` по каждому инструменту (сортировка по FIGI) → `RuntimeLifecycleController.activate` → контроль побитового совпадения RunSpec (`:574-581`) → EventDispatcher + SequentialEventLoop → DecisionEngine/DecisionInputAdapter → DecisionStreamReader → SignalInterpreter → RiskGate (+профиль каждому rid) → VPM + SlotIdentity через публичный `register_slot_identity` → ExecutionEngine с `ExecutionConfig(execution_enabled=False)` и повторной проверкой (`:627-641`) → ExecutionCompositionRoot со штатным `deterministic_stream_merge` (`:654`) → AuditLedger (ap_v2_execution + V2_ENABLED_LAYERS + verify_layer_record_sha256=True; `:670`) + ExecutionAuditCoordinator.

`HistoricalExecutionSink` (`:816-921`) — контракт из семи шагов (`__call__` `:851-913`): (0) ровно один RuntimeEvent в батче; (1-4) `composition.run(mode="interleaved")` с проверкой halted, наличия event_id в delivered и прироста delivery_failure в реальном DecisionJournal (fail-closed HE-2-A: rejection, не отражённый halted, останавливает прогон — `EventSinkRuntimeRejectionError`); (5-6) `observe_layer_records` (четыре слоя идемпотентно, processing_timestamp = исторический event_time) + `coordinator.deliver()` с требованием ровно RECONCILED/READY; (7) возврат фактического ExecutionEngineResult драйверу. `VirtualHistoryRunner` (`:926-988`) соединяет интеграцию с драйвером: run() → DeliveryReport; `finalize_audit()` — финальная сверка всех пяти слой-журналов с ledger (ровно RECONCILED по каждому). Повторный прогон того же набора требует новой сборки — состояние компонентов однопрогонное.

### 4.4. Контур F1 (сертификация и носитель прогрессии)

Параллельный доверенный путь поверх основной доставки: `CertifiedProgressionSink` принимает принятые события, `certify_accepted_bar_closed` строит иммутабельный сертификат (только реальные типы; outcome.accepted==True; reason_code==OK; kind==event; перекрёстная сверка identity с instance и execution_trace — `event_certification.py:170-310`), носитель фиксирует parity-наблюдение RAW OHLCV (Correction 02), двигает codec и атомарно коммитит в `RuntimeState.blocks`. Snapshot/restore строгие; `correlate_delivery_report` (`:1555`) сопоставляет завершённый DeliveryReport с лентой сертификатов, лентой parity-наблюдений и состоянием носителя. Граница доверия задокументирована: сертификация — контракт доверия, а не криптография (побитовая подмена DispatchOutcome неотличима; payload-подмена ловится post-factum — `HE_P16_STAGE_F1_IMPLEMENTATION_REPORT.md` §3). Отказы B-4/B-7/B-8 реализованы в Correction 03R. Примечание: соединение F1-контура с композицией — отложенное решение Q-3 (§7.1, Г-5) — ВНЕ обязательного Stage F.

### 4.5. Контракты контекста (exit_contracts + exit_glue)

TC-2 HistoricalContext: `exit_contracts/historical_context.py` — frozen-конверт (`ClosedBarRecord`, `BoundEvent`, `historical_context_sha256`); единственный производитель — `HistoricalContextFactory.build` (`:418-539`; создание извне фабрики запрещено `_creation_token`, `:279-283`); доступ к барам только относительным offset, `bar(offset ≥ 0)` → `HistoricalContextLookaheadError` (`:321-346`); недостаток истории → typed `INSUFFICIENT_HISTORY` (`:511-515`). Провайдер `exit_contracts/providers/historical_context_provider.py` строит окно строго из записей с `sequence_number < bound_sequence` (`:452-459`) — текущий/будущий бар структурно недостижим; словарь причин `REASON_*` (`:110-125`). Wiring: `exit_glue/historical_context_wiring.py` — `HistoricalContextWiring(dataset, report).provision(runtime_instance_id, execution_run_id, instrument_id, stream_epoch, bound_event_id, bound_event_sequence, min_bars_required)` (`:659-664`); принимает ТОЛЬКО завершённый отчёт со статусом DELIVERED и prepared == delivered == len(events) (`_verify_acceptance_provenance`, `:311-370`); проверяет подлинность bound-события ДО провайдера (`_verify_bound_event_authenticity`, `:733-856`); 11 типизированных причин отказа до провайдера + 2 после (`:105-125`); при приёме пересчитывает `historical_context_sha256` (`:872-891`); `min_bars_required=None` — безопасный режим без порога (`:638-639`).

TC-1 PositionContext: `exit_contracts/position_context.py` + `providers/position_context_provider.py` + `exit_glue/position_context_wiring.py` — `provision(identity, state, event)` с N-1 семантикой (докстринг точки вызова `:35-41`; provижининг после начала события N и до исполнения блоков; VPM мутируется только в fill-пути), 6-компонентным якорем и exact-equality проверкой свежести `verify_fresh` (класс B приём, `:417-441`); конверт возвращается в outcome, никогда не встраивается в BlockExecutionContext v1 (`:463-468`).

Оба wiring-файла — PROTECTED blobs (`r1_2_protected_audit.py:44-45`); они ВЫЗЫВАЮТСЯ, но не изменяются (см. §5.1a).

### 4.6. Контур provisioning HistoricalContext (реализован; HE-P17/HE-P18 F2)

Компонент `historical_engine/context_integration.py` (принят в составе HE-P18 F2, статус PARTIAL) — production-интеграция TC-2/Stage D БЕЗ изменения какого-либо существующего файла:

1. `HistoricalContextProductionPipeline` (`:1015`) композирует существующий production путь как есть: build → run → finalize_audit → HE-4 collect, затем — новая стадия provisioning. Guards: `EXECUTION_DISABLED is True` (`:1037-1040`), пара (dataset, report) — DELIVERED + согласованность (`_validate_report_pair`, `:484`), `min_bars_required` — только контрактные значения, без выбора порога (`:512`).
2. `HistoricalContextProductionIntegrator.provision_all` (`:574`) для каждого `DeliveryRecord` в порядке отчёта: `_resolve_instance` (`:751`) + `_verify_runtime_witness` (`:771` — сверка с production-аудитом DECISION_STREAM, DC-1 payload, ровно одна запись на событие) → вызов СУЩЕСТВУЮЩЕГО `HistoricalContextWiring.provision` → `_accept_context` (identity-приёмка 8 полей, `:814`) → `_verify_bar_provenance` (каждый бар окна доказан принятой записью, `:855`).
3. `HistoricalContextDeliveryLedger` (`:307`) — typed handoff consumer-канал: валидация конверта/identity/self-hash (`:379`), отказ дубликату и stale-контексту, append-only детерминированное свидетельство, digest (`:447-453`); **атомарный batch** `deliver_many` (`:329`; коррекция «Make HE-P18 F2 context handoff atomic», тест F2-S27 `test_hep18_f2_context_integration.py:1337`) — отказ любого элемента batch отменяет публикацию целиком (ноль частичных поставок).
4. Отказы: закрытый словарь 22 reason-кодов (`:136-166`); причина Stage D сохраняется verbatim; частичная поставка невозможна (F2-S17/S18).
5. Тесты: `historical_engine/tests/test_hep18_f2_context_integration.py` — F2-S01…F2-S27 (27; LEVEL A–E; REAL_INTEGRATION на реальных dataset/report); детерминизм — `test_hep17_determinism.py` (D1–D5) и F2-S24/S25 (два прогона — бит-в-бит, повторный provisioning — идентичные хеши); AST-запрет wall-clock/random/network/env — F2-S26.
6. Ограничение (честная граница поставки): реального downstream trading-потребителя нет и не создано — BlockExecutionContext v1 (protected H.3) канала контекста не несёт, composition root (protected) не потребляет (D-F2-03). Торговое использование — отдельный этап и владельческие решения (Г-2c, §7.1).

### 4.7. Защитные механизмы (сводка)

Таблица 2. Защитные механизмы, релевантные Stage F

| Механизм | Где закреплён | Гарантия |
|---|---|---|
| Трёхуровневое отключение исполнения | `virtual_integration.py:160` (EXECUTION_DISABLED=True); `:205-212` (нет поля execution_enabled); `:627-634` (ExecutionConfig.execution_enabled=False); `virtual_execution/engine.py:496-519` (INV-1 → OrderNotCreatedOutcome(EXECUTION_NOT_PERMITTED), audit-only order_not_created); + guards F2-модуля `context_integration.py:467-476, :1037-1040` | В HE-3 VirtualOrder/VirtualFill не создаются; новых переходов позиций нет; включение исполнения через конфигурацию конструктивно невозможно; G02 не затронут (S15/F2) |
| Fail-closed доставка | `event_driver.py:93-118`; `virtual_integration.py:851-913` | Успешный возврат из sink ≠ успешная обработка; rejection останавливает прогон; повторов нет |
| No-lookahead контекста | `historical_context_provider.py:452-459`; `historical_context.py:321-346`; `historical_context_wiring.py:733-856` + per-bar proof F2 (S06/S24/S25) | Текущий и будущий бары не входят в окно; окно bit-equal принятому префиксу отчёта с sequence<bound |
| No-lookahead исполнения | `virtual_execution/engine.py:1237-1288` (confirmed_watermark == якорь ордера); `virtual_position/pricing.py:411-416` (LATER_EVENT — цена строго позже сигнала) | Fill только в собственном окне события; цена — open позднего квалифицирующего события |
| Детерминизм | canonical_sha256 (H.2 validators) повсюду; dataset_sha256/run_spec_sha256/result_sha256; AST-запреты wall-clock/random/network/env (`test_clock.py:127,163`; `test_event_driver_safety.py`; `runtime_orchestration/tests/test_j_safety_ast.py`; F2-S26) | Повторный прогон одинакового набора — побитово одинаковые отчёты/ленты; parity-харнесс наследует свойство |
| Владение объектами | F0 §10.1 (`HE_P16_STAGE_F0_PREFLIGHT_REPORT.md:361-375`): VirtualOrder/Fill — только ExecutionEngine; HistoricalContext — только HistoricalContextFactory; PositionContext — только PositionContextFactory; DeliveryReport — только драйвер | Никакой компонент Stage F не создаёт чужих объектов — wiring только провижинит и возвращает конверты |
| Аудит-целостность | `audit_ledger`: append-only, RunIdentity AL-1, политика ap_v2_execution с verify_layer_record_sha256=True; reconcile по каждому слою; `execution_audit_glue/coordinator.py:17-35, :45-56` (5-шаговый протокол, QUARANTINE без автоснятия) | Tamper журналов обнаруживается; подмена не проходит reconcile; delivery_failure не маскируется; witness-отказы F2 типизированы (S20) |

---

## 5. Результат 2. Файлы и компоненты, участвующие в интеграции

### 5.1. Классификация A–F

(A) принятое, не подлежащее изменению; (B) реализованная точка подключения TC-2 и планируемая точка TC-1; (C) контур F1 + модуль F2 — используются как есть; (D) новые файлы — единственная разрешённая форма расширения; (E) инфраструктура регрессии — отдельное owner-видимое изменение реестра; (F) явно вне Stage F.

Таблица 3. Реестр файлов/компонентов интеграции

| Кат. | Файл / компонент | Роль в Stage F | Статус и ограничения |
|---|---|---|---|
| A | `exit_contracts/` (historical_context.py, position_context.py, providers/*, carriers/bar_progression.py, errors.py, state_document.py, exit_result.py, exit_result_adapter.py, versioning.py) | Контракты TC-1/TC-2, провайдеры окон, носитель прогрессии, ExitResult-адаптер | ACCEPTED; изменять запрещено; AST-границы закреплены тестами (`exit_contracts/tests/test_import_boundaries.py`) |
| A | `exit_glue/historical_context_wiring.py` (987 строк); `exit_glue/position_context_wiring.py` (524 строки) | Готовые provisioning-компоненты: TC-2 по завершённому отчёту; TC-1 по N-1 состоянию | ACCEPTED as infrastructure; PROTECTED blobs (`r1_2_protected_audit.py:44-45`); вызываются, НЕ изменяются (FILE_MAP: «в F2/F3 только ВЫЗЫВАЕТСЯ» — `HE_P16_STAGE_F0_FILE_MAP.md:40`) |
| A | `historical_engine/context_integration.py` (1091 строка) | Реализованная production-точка provisioning TC-2 (post-delivery) | ACCEPTED (HE-P18 F2, PARTIAL); не меняется в Stage F; проявляется в parity как источник provisioning-свидетельств |
| A | `runtime_orchestration/*` (H.5) | Сборка/диспетчеризация; `EventDispatcher.targets_for` (`dispatcher.py:134-143`) — штатный read-only источник якоря S-B | ACCEPTED; менять запрещено; функциональная связность с historical_engine — ноль (единственные упоминания — purity-тесты `test_i_determinism.py:267-280`) |
| A | Пакеты H.2, H.3, H.6, H.7.0, H.7.1, H.7.2.5, H.7.3.1, H7.4 (audit_ledger), execution_audit_glue, virtual_execution (кроме composition.py), virtual_position, decision_stream | Downstream-цепочка и аудит прогона | ACCEPTED; не меняются; изменения защищённых пакетов ядра запрещены (F0-OD-A) |
| B | `historical_engine/virtual_integration.py` | Планируемая точка TC-1: import exit_glue, конструирование PositionContextWiring и передача композиции; план — `HE_P16_R1_F2_ARCHITECTURE_CLOSURE.md:192` | Единственный композиционный корень; изменение семантики EXECUTION_DISABLED (`:160, :352`) запрещено; объём правки ~5-10 строк; правка ТОЛЬКО по ратифицированному F0-OD-A (§5.1a) |
| B | `virtual_execution/composition.py` | Планируемая точка TC-1: duck-typed параметр wiring; захват маркера S-B в той же итерации `_run_interleaved` (`:458-460`) перед `loop.run`; вызов provision в интервале [начало walk (`_walk_event` `:471`), fill); отказ batch_post_pass + S-B | Вариант F0-OD-A A1: правка без изменения контрактов; wiring=None → бит-в-бит (T-F2-NOOP); объём правки ~10-15 строк; правка ТОЛЬКО по F0-OD-A (§5.1a) |
| C | `historical_engine/event_certification.py`; `historical_engine/carrier_integration.py` | Контур сертификации и носителя: источник разделов parity «progression» и «payload_ohlcv» | ACCEPTED (Stage F1 + Corrections 01/02/03/03R/03R1); не меняется; соединение контура с композицией — отложенное решение Q-3 (вне Stage F) |
| D | `historical_engine/tests/test_stage_f2_*.py` (новые) | Тесты SF-1 (TC-1): bootstrap/reset/S-B/индекс/ключ/no-op/adversarial (T-F2-BST, RST, SB1-SB3, IDX, KEY, NOOP) | Только новые файлы; входят в suite historical_engine (floor пересчитывается на шаге SF-3) |
| D | `verification/he_p16_stage_f3/**` (новые) | SF-2 parity-харнесс F3-A: сборщик 10 разделов, 8 статусов, config_digest, O(N)-слияние, per-instrument slices; тесты F3-T01..T23 | Только новые файлы (F3 draft §12); read-only AST-гейт HARNESS_MUTATION_ATTEMPTED |
| E | `scripts/run_regression.py` — REGISTRY + floors | Добавление suite `verification/he_p16_stage_f3`; калибровка floors по `HE_P16_R1_1_PASS_FLOOR_POLICY.md` §3/§5/§7/§10 | Отдельное owner-видимое изменение; дрейф реестра → exit 3 (`:217`), поэтому шаг обязателен до первого полного прогона после SF-2 |
| F | `exit_glue/exit_result_wiring.py`; production BlockExecutor; streaming adapter; durable_persistence (H7.6) | ExitResult-интеграция (мастер Stage F / этап 5), exit-блоки (этапы G/H), streaming parity T-2 (Gate F), персистентность | Явно вне Stage F; G-19 (docs micro-stage) — отдельно |

### 5.1a. SHA-защищённые файлы и разрешённые точки интеграции (разделение по требованию аудита)

Аудит защищённых файлов `r1_2_protected_audit.py` покрывает **28 защищённых production-файлов** (WRC-R2 §10: OK=26, F1-owned=2, MISMATCH=0 — PROTECTED_AUDIT_EXIT=0). Правовая шкала для Stage F:

1. **Защищённые файлы, правка которых в Stage F ЗАПРЕЩЕНА** — 26 файлов, включая wiring (`exit_glue/historical_context_wiring.py`, `exit_glue/position_context_wiring.py` — `r1_2_protected_audit.py:44-45`), контрактный слой `exit_contracts/*`, `carrier_integration.py`, `event_certification.py`, `event_driver.py`, `engine.py` и весь остаток ядра. Эти файлы только ВЫЗЫВАЮТСЯ.
2. **Разрешённые точки интеграции (allowlist D-F2-6 / F0-OD-A)** — ровно два файла: `virtual_execution/composition.py` и `historical_engine/virtual_integration.py`. Они тоже входят в защищённый manifest (`r1_2_protected_audit.py:49-50`), поэтому их правка допускается ТОЛЬКО после ратификации F0-OD-A владельцем, с SHA-протоколом до/после, побитовой сверкой всех остальных защищённых файлов и доказательством нейтральности при wiring=None (T-F2-NOOP). Источник плана правки — `HE_P16_R1_F2_ARCHITECTURE_CLOSURE.md:192` (§6, таблица границ зависимостей).
3. **Новые файлы (категория D)** — единственная форма расширения без касания защищённых (F3-A харнесс, тесты SF-1, реестр SF-3).

### 5.2. Кто в интеграции не участвует

`runtime_orchestration` не имеет ни одной функциональной ссылки на `historical_engine`: единственные два упоминания — отрицательные purity-проверки каталога фикстур (`historical_engine_compatibility.supported == false`, `runtime_orchestration/tests/test_i_determinism.py:267-280`). `candidate/` содержит ровно три содержательных упоминания historical — все относятся к получению свечей у брокера (`candidate/tinkoff_client.py:240`, `candidate/main.py:3295`) и не связаны с Historical Engine. MOEX-STRATEGY-LAB: repo-wide grep по паттернам `moex[-_]?strategy[-_]?lab` / `strategy_lab` — ноль вхождений; ограничение «не интегрировать» соблюдено по построению.

---

## 6. Результат 3. Схема предполагаемого потока данных

### 6.1. Основной контур (реализован)

Формат входа — CSV V1 (§4.2); формат выхода — DeliveryReport + HistoricalRunResult + паритет-ленты. Все переходы — публичные API принятых пакетов; каждая стадия fail-closed (Рисунок 2; таблица декомпозиции ниже).

Таблица 4. Декомпозиция потока: шаг → контракт → fail-closed поведение

| Шаг | Компонент:место | Контракт (вход → выход) | Fail-closed поведение |
|---|---|---|---|
| 1-2 | `data_source.py:679` | CSV-файлы + InstrumentFileSpec → HistoricalDataset (manifest, dataset_sha256) | Отказ одного файла/строки → отказ всего набора; никаких автоправок и пересортировок |
| 3 | `virtual_integration.py:205-355` | Владелец → VirtualRunConfig (без поля execution_enabled) | Некорректная конфигурация не существует (`VirtualIntegrationConfigError`); guard EXECUTION_DISABLED |
| 4 | `virtual_integration.py:496-703` | VirtualRunConfig → VirtualIntegration (полный стек H.2→H7.4) | Расхождение RunSpec между инструментами → отказ; не-ACTIVE активация → отказ |
| 5-6 | `event_driver.py:524-724` | Dataset → синглтон-батчи RuntimeEvent BAR_CLOSED в порядке (event_time, FIGI); SimulationClock.advance_to | ClockBackwardAdvanceError; нарушение порядка/валидации → STOPPED_* |
| 7 | `virtual_integration.py:851-913`; `composition.py:372-437` | Синглтон-батч → composition.run(mode="interleaved") → ExecutionEngineResult | halted / event_id не в delivered / прирост delivery_failure → останов без подтверждения доставки |
| 7а | `composition.py:471-867` (`_walk_event` `:471`; `_window_phase` `:560`) | Внутри события N: window (fill_outstanding_orders) → apply/confirm (двухжурнальный протокол ED-10) → downstream (interpret → RiskGate.check → process_allowed_decision) → advance (PD-20) | EXECUTION_NOT_PERMITTED — нормальный исход HE-3 (audit-only); apply-отказ после pre-flight → halt; view-ошибки не маскируются под FLAT |
| 8 | `virtual_integration.py:895-908`; `coordinator.py:17-35` | Слой-журналы → observe_many (4 слоя) + coordinator.deliver() (EXECUTION) | Не-RECONCILED/не-READY → отказ подтверждения; QUARANTINE не снимается автоматически |
| 9 | `event_driver.py:257-282` | Накопление DeliveryReport; финал: DELIVERED либо один из STOPPED_* | STOP-артефакты запрещают статус DELIVERED |
| 10 | `virtual_integration.py:976-988`; `results.py:1001` | finalize_audit (5 × RECONCILED) → HistoricalRunSources → collect() → HistoricalRunResult (result_sha256) | Любой не-RECONCILED слой → исключение; результат не собирается при неполноте источников |

### 6.1a. Контур provisioning HistoricalContext (реализован; HE-P18 F2)

Post-delivery стадия ПОСЛЕ шага 10 (контракт Stage D требует завершённый DELIVERED-отчёт — `historical_context_wiring.py:311-370`; in-run вариант доказанно невозможен без ослабления fail-closed — D-F2-01). Поток (`context_integration.py`):

```
[существующий прогон: HE-1 → HE-3 build → HE-2 run → sink → finalize_audit → HE-4 collect]
  → HistoricalContextProductionPipeline.run (:1047)
      guards: EXECUTION_DISABLED (:1037-1040) · report DELIVERED + dataset pair (:484) · min_bars_required без порога (:512)
      → для каждого DeliveryRecord (порядок отчёта):
          _resolve_instance (:751) + _verify_runtime_witness (:771, DECISION_STREAM DC-1)
          → HistoricalContextWiring.provision (exit_glue, Stage D, :659-664)
          → _accept_context: identity 8 полей (:814) → _verify_bar_provenance (:855)
          → HistoricalContextDeliveryLedger.deliver_many — атомарный batch (:329; S27)
      → evidence rows + HistoricalContextIntegrationReport (canonical_json, sha256; :948-1002)
```

Отказ любого звена → typed отказ из 22 reason-кодов (`:136-166`), ноль доставок, исключение наружу (S17/S19/S21); причина Stage D сохраняется verbatim. Содержимое окна для события N идентично доступному в момент принятия N (строго `<`, append-only поток — доказано S06/S24/S25). G02 не затронут: orders/fills == 0, EXECUTION_DISABLED без изменений (`HE_P18_F2_EXECUTION_BOUNDARY.md`).

### 6.2. Планируемые контуры Stage F

**SF-1 (in-stream, PositionContext/TC-1).** Точка вызова — интервал [начало walk события N, fill): в этой точке VPM гарантированно находится в состоянии N-1 (центральный технический факт — `HE_P16_STAGE_F2_PREFLIGHT_AND_DECISION_DOSSIER.md:91` §1.4). Захват маркера S-B — в той же итерации `_run_interleaved` (`composition.py:458-460`) перед `loop.run`, через штатный read-only `EventDispatcher.targets_for` (`runtime_orchestration/dispatcher.py:134-143`); количество активных целей ≠ 1 → fail-closed без провижининга (`HE_P16_R1_F2_ARCHITECTURE_CLOSURE.md` §4). Bootstrap (нет закоммиченного состояния) → provider возвращает MISSING с маркером bootstrap_window (рекомендация OD-RT-3-A); событие RESET → запись NOT_APPLICABLE с reason_code RESET_EVENT_NO_PROVISIONING (OD-RT-1); batch_post_pass + S-B → типизированный отказ POSITION_WIRING_SB_MODE_UNSUPPORTED до обработки любых событий (Q-6). Конверт TC-1 возвращается в outcome отдельным каналом — НЕ встраивается в BlockExecutionContext v1.

**SF-2 (post-factum, HistoricalContext + parity; F3-A).** Режим выбран владельцем — вариант C1 (F0-OD-C): окно контекста строится ПО ЗАВЕРШЁННОМУ прогону, что точно соответствует контракту wiring. TC-2 не выполняется и не повторяется харнессом: SF-2 только читает и проверяет уже созданные HE-P18 F2 evidence rows, HistoricalContextIntegrationReport и записи HistoricalContextDeliveryLedger для выбранных событий. Семь идентификаторов и min_bars_required=None — свойства уже реализованного F2-контура; SF-2 не вызывает HistoricalContextWiring.provision, не запускает повторный provisioning и не изменяет historical_engine/context_integration.py. Паритет-харнесс читает A1 DeliveryReport, A2 execution_trace, A3/A4/A5 ленты носителя, A6 VPM watermark + PositionJournal, A7 независимый свидетель last_bar, A8 AuditLedger, A9 frozen-конверты TC-1/TC-2, A10 HistoricalRunResult; слияние лент — O(N) по (event_id, sequence_number); все разделы агрегируются per-instrument; конфигурационная привязка — config_digest; расхождение → CONFIG_MISMATCH → BLOCKED (`HE_P16_R1_F3_ARCHITECTURE_CLOSURE.md` §3-§6). Примечание: для TC-2 харнесс может опираться на уже реализованный F2-контур (§6.1a) как на источник свидетельств; дублирование provisioning-логики в харнессе запрещено.

---

## 7. Результат 4. Отсутствующие компоненты и интерфейсы

### 7.1. Реестр пробелов (со статусами)

Ключевой принцип (исправлен по замечанию аудита): **обязательный Stage F закрывает Г-2b, Г-3, Г-4, Г-7** (шаги SF-0…SF-4); **Г-5, Г-6, Г-8, Г-9, Г-10, Г-2c — отложенные решения ВНЕ обязательного Stage F** (F0 §12 «Не требуется для Stage F»: `HE_P16_STAGE_F0_PREFLIGHT_REPORT.md:397`; §14 — состав F1/F2/F3, `:413+`). Г-1 остаётся системным пробелом вне Stage F (этапы G/H).

Таблица 5. Отсутствующие компоненты/интерфейсы, статус и чем закрываются

| ID | Пробел | Доказательство | Статус | Чем закрывается |
|---|---|---|---|---|
| Г-1 | Production BlockExecutor для каталога блоков стратегии отсутствует (7 записей SPECIFIED, 0 исполнителей) | `MASTER_…ROADMAP.md:896` (G-01); `virtual_integration.py:56-64, :501-512` | Вне Stage F | Этапы G/H master roadmap; в Stage F — только передача владельческих реестров через VirtualRunConfig.specification_registry/executive_registry (интерфейс существует, `:264/:268`) |
| Г-2a | ~~TC-2 wiring call-site отсутствует~~ | `historical_engine/context_integration.py` (production call-site существует с `6c2beda`); `HE_P18_F2_FINAL_DELIVERY_REPORT.md` | **ЗАКРЫТО** (HE-P18 F2; PARTIAL — provisioning integrated, consumer not ready) | — (не требует действий Stage F) |
| Г-2b | TC-1 PositionContextWiring не вызывается ни одним production-компонентом | Grep: единственные импортеры — тесты; F0 §5.3 («Точка вызова в композиции не существует»); carrier_integration.py:177-179 | **ОТКРЫТ — обязательный Stage F** | Шаг SF-1: правка ровно 2 защищённых файлов по F0-OD-A A1 (§5.1a) |
| Г-2c | Реальный downstream trading-consumer HistoricalContext отсутствует | BlockExecutionContext v1 — protected H.3, канала контекста не несёт; composition root не потребляет (D-F2-03; `HE_P18_F2_FINAL_DELIVERY_REPORT.md` §17(7)) | Вне Stage F | Отдельное owner-решение (расширение orchestration-модели или новый канал) — не в этом документе |
| Г-3 | Ратификации владельца для SF-1: F0-OD-A (A1+S-B+точка 1b), OD-RT-3-A (bootstrap), OD-RT-1 (reset), Q-6 (batch+S-B) | `HE_P16_R1_F2_OWNER_DECISIONS.md:92-102` (сводная таблица) | ОТКРЫТ — обязательный Stage F | Подпись владельца до шага SF-1 (§7.2) |
| Г-4 | F3-A parity-харнесс отсутствует (каталог `verification/he_p16_stage_f3/` не существует) | Glob repo-wide; `HE_P16_NEXT_STAGE_ROADMAP_UPDATE.md:28` (Этап 3 — READY design/не реализован) | ОТКРЫТ — обязательный Stage F | Шаг SF-2: новые файлы по черновику F3 + решения D-F3-6..11 (`HE_P16_R1_F3_OWNER_DECISIONS.md:66-78`) |
| Г-5 | Q-3: соединение контура носителя F1 с композицией (лента носителя в in-stream пути) | `HE_P16_R1_F2_OWNER_DECISIONS.md:100` (Q-3 — «вне R1; влияет на F3 NOT_COLLECTED-статусы») | **ОТЛОЖЕНО — вне объёма реализации Stage F; ограничение приёмки** | Отдельное owner-решение. До его закрытия харнесс честно помечает связанные разделы NOT_COLLECTED, а Stage F остаётся INCOMPLETE и не получает полный PASS (§10.3) |
| Г-6 | Q-5: канал доставки конверта контекста до exit-оценки | `HE_P16_R1_F2_OWNER_DECISIONS.md:101` (Q-5 — этап 5) | Отложено | Этап 5 (ExitResult wiring) |
| Г-7 | Реестр регрессии не знает новых тестовых деревьев Stage F | `scripts/run_regression.py:217` (drift → exit 3), `:671-688` | ОТКРЫТ — обязательный Stage F | Шаг SF-3: REGISTRY-запись + калибровка floors по политике |
| Г-8 | OD-4: порог min_bars_required не определён | `historical_context_wiring.py:638-639` (None = безопасный режим); `01_DOCUMENTATION/…/HE_P16_STAGE_D_HISTORICAL_CONTEXT_PROVIDER_REPORT.md:213` | Вне Stage F (owner decision) | Stage F не вводит порогов; F2-контур передаёт None без изменений (`context_integration.py:512`) |
| Г-9 | G-19: устаревшая документационная метка `__stage__="HE-1"` | `historical_engine/__init__.py:53`; `HE_P16_R1_G19_ROADMAP_CORRECTION.md` §2 | Отложено (docs micro-stage) | Отдельный docs micro-stage с SHA-протоколом |
| Г-10 | ExitResult-адаптер (мастер Stage F) и streaming-адаптер + parity T-2 (Gate F) | `MASTER_…ROADMAP.md:1071-1087, :1261`; HE_P15 (T-2) | Вне Stage F | Этап 5 и Gate F соответственно |
| Г-11 | Windows-приёмка актуального дерева не выполнялась (R1.4-чек-лист + HE-P16/P17/P18; прогон 3.11 на целевой Windows) | `HE_P16_R1_4_WINDOWS_ACCEPTANCE_REPORT.md` (статус NOT RUN у исполнителя); `HE_P18_F2_FINAL_DELIVERY_REPORT.md` §17(14б); WRC-R1/R2 — POSIX-only | Обязателен перед объявлением Stage F принятым на Windows | Шаг SF-4: Windows Regression #6 выполняет владелец |

### 7.2. Owner-решения: обязательные для Stage F и отложенные (разделено по требованию аудита)

Таблица 6a. Решения, блокирующие реализацию/приёмку Stage F (требуются ДО SF-1)

| ID | Суть | Источник |
|---|---|---|
| F0-OD-A = D-F2-1 + D-F2-2 + D-F2-6 | Вариант A1 (правка двух защищённых файлов composition.py + virtual_integration.py), захват S-B, точка записи 1b (в той же итерации перед loop.run) | `HE_P16_STAGE_F2_PREFLIGHT_AND_DECISION_DOSSIER.md` §3.3-3.4; `HE_P16_R1_F2_OWNER_DECISIONS.md` (D-F2-1/2/6) |
| OD-RT-3-A (D-F2-3) | Bootstrap-окно: provider возвращает MISSING с маркером bootstrap_window:true; FLAT не подставляется | `HE_P16_R1_F2_ARCHITECTURE_CLOSURE.md` §2.4 |
| OD-RT-1 (D-F2-4) | Reset-события: провижининг не выполняется; всегда пишется запись NOT_APPLICABLE с reason_code RESET_EVENT_NO_PROVISIONING | там же, §3 |
| Q-6 (D-F2-5) | batch_post_pass + S-B: типизированный отказ POSITION_WIRING_SB_MODE_UNSUPPORTED до начала обработки; S-A в batch остаётся легальным | там же, §5 (`:161-186`) |
| D-F3-6…D-F3-11 | Параметры харнесса: разделение F3-A/F3-B, 8-статусная система (T-19′/T-19″), config_digest, O(N)-алгоритм, per-instrument slices, непересечение с TC-7 | `HE_P16_R1_F3_OWNER_DECISIONS.md:66-78` |

Таблица 6b. Отложенные решения — ВНЕ обязательного Stage F (не блокируют SF-0…SF-4)

| ID | Суть | Почему вне Stage F | Когда допустимо |
|---|---|---|---|
| **Q-3** | Соединение контура носителя F1 с композицией (лента в in-stream пути) | Разделы parity `progression`/`payload_ohlcv` честно получают NOT_COLLECTED. Это не блокирует выполнение работ SF-0…SF-4, но по §10.3 даёт INCOMPLETE, а не PASS: полный PASS Stage F невозможен, пока эти обязательные разделы остаются NOT_COLLECTED. Для PASS требуется отдельное решение владельца и фактическое устранение причины либо отдельно ратифицированное изменение критериев; статус NOT_COLLECTED не переопределяется. | Отдельное owner-решение после SF-1/SF-2 (`HE_P16_R1_F2_OWNER_DECISIONS.md:100`) |
| **OD-RT-2** | MDU-witness (свидетель многопользовательского дизайна) | Отдельный защищённый дифф; канонический запрет объединения диффов (`HE_P16_R1_INTEGRATED_ROADMAP.md:78`) | После приёмки F3-A (F3-B) |
| OD-4 | Значение min_bars_required | Механизм порога существует; выбор значения — стратегический параметр (запрещено менять в Stage F) | Отдельное решение владельца |
| G-19 | Документационная метка `__stage__` | docs-микроэтап, не влияет на интеграцию | В удобный момент (`HE_P16_R1_INTEGRATED_ROADMAP.md` §5) |
| ExitResult wiring / Gate F | Этап 5 / streaming | Другой этап master roadmap | После Stage F |

---

## 8. Результат 5. Матрица рисков

Оценка Вероятность/Влияние — качественные. Для каждого риска указан механизм изоляции. Ни один риск не является основанием отказаться от этапа; все управляемы при соблюдении плана §9.

Таблица 7. Матрица рисков Stage F (v1.1)

| ID | Риск | Механика / доказательство | Вер. | Влияние | Изоляция / митигация |
|---|---|---|---|---|---|
| R-1 | Нарушение защищённых файлов при правке точки подключения | Правка затрагивает два PROTECTED-файла (`r1_2_protected_audit.py:49-50`); остальные 26 защищённых (`:44-45` и др.) не входят в allowlist | Средняя | Высокое | Жёсткий allowlist ровно 2 файла (§5.1a); побитовый SHA-аудит всех остальных; wiring=None → бит-в-бит (T-F2-NOOP) |
| R-2 | Нарушение N-1 семантики: провижининг после advance/блоков | Центральный temporal-риск SF-1 (`HE_P16_STAGE_F2_PREFLIGHT_AND_DECISION_DOSSIER.md:91` §1.4) | Средняя | Критическое | Точка вызова в [walk start, fill); exact anchor equality против committed watermark (`position_context_wiring.py:417-441`); тесты T-F2-*/T-NL-1 |
| R-3 | Ложная совместимость S-B с batch-режимом | В batch_post_pass батч коммитится до walk — захват N-1 невозможен (F2 closure §5) | Низкая | Среднее | Типизированный отказ POSITION_WIRING_SB_MODE_UNSUPPORTED до обработки любых событий; HE-3 всегда использует interleaved |
| R-4 | Неверная семантика bootstrap/reset → ложный FLAT или провижининг по reset | Bootstrap: confirmed_watermark == None — «нет состояния», не FLAT (F2 closure §2); reset: intake идёт, fill/advance нет (§3) | Средняя | Высокое | OD-RT-3-A (MISSING + маркер) и OD-RT-1 (NOT_APPLICABLE + явная запись); запрет молчаливого пропуска |
| R-5 | Дрейф реестра / потеря тестов в регрессии | Drift → exit 3 (`run_regression.py:217, :671-688`); floors STABLE суммой 3438 | Средняя | Среднее | Шаг SF-3: явная REGISTRY-запись + калибровка floors владельцем по политике (§3/§5/§7/§10) |
| R-6 | Ложный PASS parity (подменённые/пустые ленты, чужие сертификаты) | B-4..B-8 и GAP-AUD-01 задокументированы (F3 draft §3; GAP-регистр F1:21-60) | Средняя | Критическое | 8-статусная система; EMPTY_PARITY_SET_REFUSED; авторитетный журнал (CORRELATION_PARITY_JOURNAL_MISMATCH); проверка подлинности каждой позиции; запрет агрегированного VERIFIED (§10.3) |
| R-7 | Квадратичная стоимость provenance на больших датасетах | Полная проверка отчёта на КАЖДОЕ чтение окна; кэш запрещён контрактом P-11 (F0 `:353`, `:462`) | Средняя | Среднее | Не обходить без владельца; SF-2 проверяет уже созданные F2-свидетельства TC-2; повторный provisioning запрещён. Полный перебор только для лент (O(N)) |
| R-8 | Неатомарное окно двух коммитов (instance ↔ contour) | GAP-F1-C01-01 / OD-F1-C01-01: коммиты раздельны; направление краха — «instance впереди» | Низкая | Среднее | Stage F не усугубляет: restore строго instance → contour; протокол парных снапшотов задокументирован (F1 API map §2) |
| R-9 (обновлён) | Дрейф «документ ↔ код» после коррекции спецификации | Спецификация привязана к `a19db52`; любые последующие коммиты смещают строки/счётчики | Средняя | Низкое | Дата проверки зафиксирована (16.12.2026); шаг SF-0 перепроверяет HEAD, SHA-манифесты и счётчики; расхождение фиксируется как блокер SF-0 |
| R-10 | Windows-специфика нового кода | История: R1.2-R1.4 + WRC-R1/R2 — отдельные аудиты runner; Windows-приёмка текущего дерева NOT RUN (Г-11) | Средняя | Среднее | Stage F не добавляет процессов/файлов/сетей; платформенные карты floors уже введены (r3/r5); финальный Windows Regression #6 выполняет владелец (SF-4) |
| R-11 | Путаница терминов (два Stage F; два «F2»; G-01/G-02 vs G01/G02 vs F3-G01) | §3.3; коллизии подтверждены grep | Высокая | Низкое | Терминологический словарь §3.3; в новых тестах/доках использовать ID F2-*/F3-*/SF-* |
| R-12 | Случайное редактирование/импорт копий `reviev-inbox-f1-c03/**` | Копии `historical_engine/carrier_integration.py` и F1-C03 пакетов в inbox (проверено ls-tree) | Низкая | Среднее | Inbox — артефакт review, не runtime-путь; drift-скан исключает его (`run_regression.py:688`); не импортировать и не править |
| R-13 (новый) | Свидетельство полной регрессии отстаёт от HEAD: WRC-R2 §9 выполнен на `7dab275`+поставка; после — 12+ тестовых/реестровых коммитов без нового полного прогона | §3.2; git log `7dab275..a19db52` | Средняя | Среднее | SF-0 требует свежий полный прогон точного HEAD до любых шагов; расхождение счётчиков → PARTIAL с блокером |

---

## 9. Результат 6. План реализации Stage F по проверяемым шагам

### 9.1. Правила последовательности

Канонический порядок — T-0 → F2(TC-1) → F3-A (`HE_P16_STAGE_F3_PARITY_ARCHITECTURE_DRAFT.md` §13; `HE_P16_R1_INTEGRATED_ROADMAP.md` §5, §4). SF-1 и SF-2 допустимо вести параллельно: множества файлов не пересекаются (SF-1 — 2 защищённых файла + тест; SF-2 — `verification/he_p16_stage_f3/**`), единственная точка контакта — раздел parity «position_context», который до приёмки SF-1 честно остаётся NOT_COLLECTED (`HE_P16_R1_INTEGRATED_ROADMAP.md` §4). Точка записи (1b) и формат parity-записи фиксируются ДО старта обоих шагов. Категорически запрещено объединять дифф SF-1, MDU-witness (OD-RT-2) и G-19 — три отдельных allowlist/SHA-протокола (`HE_P16_R1_INTEGRATED_ROADMAP.md:78`). Provisioning-канал TC-2 (HE-P18 F2) уже принят — шагов по нему в Stage F НЕТ (запрет повторной реализации/расширения без отдельного owner-решения). SF-2 использует только готовые evidence rows/отчёт/ledger HE-P18 F2; запрещены вызов `HistoricalContextWiring.provision`, повторный post-delivery provisioning, дублирование TC-2-логики и любые изменения `historical_engine/context_integration.py`.

### 9.2. Шаги SF-0…SF-4 (+SF-5 вне обязательного объёма)

Таблица 8. Шаги Stage F: содержание и объём (v1.1)

| Шаг | Содержание | Файлы (объём) | Проверки внутри шага |
|---|---|---|---|
| SF-0 Preflight и фиксация baseline | Фиксация HEAD и SHA защищённых файлов; свежий полный прогон точного HEAD (закрытие R-13); ратификация F0-OD-A, OD-RT-3-A, OD-RT-1, Q-6; фиксация D-F3-6..11 и формата записи (1b); подтверждение актуальности счётчиков (Приложение А) | 0 файлов (только решения и манифесты) | SHA-манифест = baseline; реестр решений подписан; свежий полный прогон без drift; parity-статусы acceptance (§10.3) согласованы |
| SF-1 Интеграция PositionContext (TC-1) | composition.py: duck-typed параметр wiring; захват маркера S-B через targets_for (`dispatcher.py:134-143`) в той же итерации `_run_interleaved` перед loop.run; вызов provision в [walk start, fill); отказ batch+S-B; virtual_integration.py: import exit_glue, конструирование wiring и передача; без изменения семантики EXECUTION_DISABLED | 2 защищённых файла (~15-25 строк) + 1 новый тест-файл | T-F2-BST/RST/SB1/SB2/SB3/IDX/KEY/NOOP; adversarial: двойной provisioning, вызов до acceptance, подмена отчёта между вызовами; AST-границы зелёные; wiring=None → бит-в-бит; побитовая сверка 26 остальных защищённых файлов |
| SF-2 Parity-харнесс (F3-A) | `verification/he_p16_stage_f3/`: сборщик 10 разделов из источников A1-A10; 8 статусов; config_digest; O(N)-слияние лент; per-instrument slices; словарь причин (аддитивно); чтение и проверка готовых TC-2-свидетельств HE-P18 F2 (F0-OD-C C1); без вызова provisioning и без изменения F2-кода | Только новые файлы (харнесс + тесты F3-T01..T23) | F3-T01..T23; adversarial B-4..B-8; F3-G01 (лимитация не-BAR payload); T-19′/T-19″ (production build → INCOMPLETE честно; Q-3 NOT_COLLECTED не даёт полного PASS); T23 read-only AST (HARNESS_MUTATION_ATTEMPTED); два идентичных прогона → побитово идентичные parity-отчёты |
| SF-3 Регистрация в регрессии и калибровка полов | REGISTRY-запись для `verification/he_p16_stage_f3`; пересчёт floor suite historical_engine (новые SF-1 тесты); обновление самотеста реестра при необходимости | `scripts/run_regression.py` (+~10-20 строк реестра) | `--list`/`--dry-run` без drift; selftest scripts_selftest зелёный; новые floors зафиксированы в отчёте с обоснованием (политика §7) |
| SF-4 Полная регрессия и пакет доказательств | Windows Regression #6: 23/23 + новые suite (владелец, целевая Windows-среда, Python 3.11); два побитово идентичных POSIX-прогона; SHA-манифесты до/после; побитовый аудит защищённых файлов (только разрешённый дифф); закрытие Г-11 | 0 файлов кода | 23/23 PASS ×2 (POSIX бит-в-бит) + Windows-приёмка владельца; сумма floors = объявленной после SF-3; parity-отчёты идентичны |
| SF-5 | **ВНЕ обязательного Stage F** — контейнер отложенных решений: Q-3 (контур→композиция), OD-RT-2 (MDU-свидетель), OD-4, G-19, ExitResult wiring (этап 5), exit-блоки G/H, streaming Gate F, реальный consumer HistoricalContext (Г-2c) | — | Каждое — отдельным этапом с собственным allowlist и решением владельца; критерии приёмки определяются при ратификации соответствующего решения, НЕ этим документом |

Принцип доказанности: если на любом шаге критерий приёмки не достигается — шаг фиксируется как PARTIAL с конкретным блокером (файл:строка, статус, причина); перевод в PASS возможен только после устранения блокера. Имитировать PASS (подсовывать харнессу пустые ленты, снижать полы без калибровки, маскировать NOT_COLLECTED под VERIFIED) запрещено — это прямо поддержано механизмами 8 статусов (§10.3) и drift-защитой (`run_regression.py:217`).

---

## 10. Результат 7. Матрица parity-тестирования

### 10.1. Определение parity

Parity = доказуемое совпадение поведения исторического воспроизведения с разрешённой виртуальной механикой в границах уже принятых контрактов (`HE_P16_STAGE_F0_PREFLIGHT_REPORT.md:299-316`). Parity НЕ означает совпадения с «эталонной торговой реализацией», прибыльности, трактовки неоднозначных событий (OD-1/OD-3) или активации исполнения. Там, где механика ещё не определена (exit-семантика), категория фиксируется как «не определено — проверяется консервативный инвариант», а не выдумывается.

### 10.2. Десять категорий parity и их покрытие

Таблица 9. Категории parity (F0 §8) → источники → покрытие → действие Stage F

| # | Категория | Источники | Доказуемо сейчас? | Существующее покрытие | Действие Stage F |
|---|---|---|---|---|---|
| 1 | Event identity parity | A1 DeliveryReport; A3 сертификация; F2 evidence | Да | `test_event_driver_determinism.py`; `test_stage_f1_delivery_correlation.py` (лента == отчёт); F2-S05/S11/S24/S25 | F3: полный перебор ленты по (event_id, sequence_number); повторы — побитовая идентичность |
| 2 | Event ordering parity | A1 + правило M(h) H.5 | Да | `test_event_ordering.py`; `runtime_orchestration/tests/test_k_ordering_ambiguity.py` | F3: сверка порядков отчёта, ленты сертификации и merge-правила |
| 3 | Event acceptance parity | A1/A2 DispatchOutcome | Да | `test_he2_a_fail_closed_delivery.py`; wiring acceptance provenance (`historical_context_wiring.py:311-370`) | F3: prepared == delivered == len(events); stop-артефакты запрещают DELIVERED |
| 4 | State snapshot parity | H.3 snapshot/state_sha256 | Да | H.3-тесты; Stage E S-23 (`test_bar_progression.py:860-927` — round-trip носителя) | F3: round-trip повторов; content_sha256 write-once |
| 5 | Position context parity | A9 TC-1 конверты; A6 watermark | Только после SF-1 | `test_position_context_provider.py`/`test_position_context_wiring.py` (standalone) | SF-1 тесты T-F2-*; после SF-1 раздел харнесса — VERIFIED; до — NOT_COLLECTED |
| 6 | Bar progression parity | A3/A4/A5 ленты носителя | Да | 84 (сбор) теста носителя (`test_bar_progression.py`; Stage E Correction 01 §4); `test_stage_f1_correction02_payload_parity.py` (RAW OHLCV) | F3: correlate_delivery_report как источник; лента ↔ отчёт; при отложенном Q-3 — честный NOT_COLLECTED |
| 7 | Exit-result parity | ExitResult (производителя нет) | Нет (семантика OD-2/OD-3 не ратифицирована) | — | Вне Stage F; консервативный инвариант; без auto-mapping в bool |
| 8 | Virtual execution parity | A1/A6/A8 журналы | (а) да; (б) только после owner-решения | `historical_engine/tests/test_he3_virtual_integration.py` (T06-сценарии); `virtual_execution/tests/test_gate9_post.py` (в т.ч. execution disabled → no orders/fills); F2-S15 | F3: (а) детерминизм disabled-прогона; (б) не активировать (граница G02) |
| 9 | Audit/provenance parity | A8 AuditLedger | Да | `audit_ledger/tests/test_group_h_determinism.py`; `execution_audit_glue/tests/test_glue_stage3_delivery.py` | F3: RECONCILED по каждому слою; консистентность provenance wiring против ленты |
| 10 | Restore/restart parity | Снапшоты + ленты | Да (unit/contract); интеграционно — F3 | H.3 restore-тесты; `virtual_execution/tests/test_recovery.py`; `virtual_position/tests/test_group_f3_reset_recovery.py`; S-23 | F3: interrupted/repeated replay; concat(segments) == continuous run |

Справочно: провижининг-контур TC-2 (HE-P18 F2) даёт дополнительные свидетельства для категорий 1/2/3 и для раздела `historical_context` отчёта харнесса (A9): F2-S05-S13 (identity/изоляция/рост окон), F2-S06/S24/S25 (no-lookahead/детерминизм), F2-S27 (атомарность handoff).

### 10.3. Формат отчёта, статусы и запреты; обязательные и допустимые статусы приёмки

Отчёт — JSON `parity_protocol = he_p16_f3_parity_v1` с разделами `event_identity, event_order, event_acceptance, payload_ohlcv, progression, position_context, historical_context, restore_restart, audit_provenance, determinism` (F3 draft §7) и флагами `wall_clock_used=false, random_used=false, network_used=false`. Статусная система — 8 значений: `VERIFIED / MISMATCH / PARTIAL / UNAVAILABLE / NOT_COLLECTED / NOT_APPLICABLE / BLOCKED / ERROR` (F3 draft §6; R1_F3_ARCHITECTURE_CLOSURE §2).

**Правила приёмки parity (установлено по замечанию аудита):**

* **Обязательные (единственные дающие PASS)**: `VERIFIED` — сравнение фактически выполнено на полном заявленном объёме, 0 расхождений, источник refuse-проверен (0 сравнений ≠ VERIFIED — B-8); `NOT_APPLICABLE` — неприменимость доказуема per-событийными данными (bootstrap-MISSING, reset-NOT_APPLICABLE, одноинструментальный прогон для multi-instrument-срезов).
* **Допустимые с обоснованием (дают INCOMPLETE, не PASS)**: `PARTIAL` (сравнение выполнено частично с зафиксированной причиной), `UNAVAILABLE` (источник существует, но не собран данным прогоном), `NOT_COLLECTED` (конструктивное отсутствие источника — например, отложенный Q-3). Каждый такой статус обязан иметь причину из закрытого словаря; молчаливое отсутствие статуса запрещено. Документированное ограничение (F3-G01 и аналогичные) фиксируется маркером LIMITATION (F3 draft §5 «Допустимое ограничение vs дефект») при соответствующем статусе — LIMITATION не является девятым статусом системы. **Специальное правило Q-3:** пока Q-3 отложен, разделы `progression` и `payload_ohlcv`, зависящие от ленты носителя в композиции, получают `NOT_COLLECTED` с причиной и маркером LIMITATION. Это честное отражение ограничения, но оно сохраняет итог SF-2 `INCOMPLETE`; полный PASS Stage F запрещён до устранения ограничения или отдельной явной ратификации владельцем изменения критериев приёмки. Никакое такое решение не может задним числом менять `NOT_COLLECTED` на `VERIFIED` без фактической проверки.
* **Запрещающие (приёмка невозможна, FAIL)**: `MISMATCH`, `BLOCKED` (в т.ч. CONFIG_MISMATCH), `ERROR`, любой severity=DEFECT.
* **Глобальный запрет**: агрегированный «overall VERIFIED» запрещён; итог этапа SF-2 — PASS ⇔ все разделы VERIFIED или доказуемо NOT_APPLICABLE, иначе INCOMPLETE; FAIL — при любом severity=DEFECT. Если из-за отложенного Q-3 обязательные разделы остаются NOT_COLLECTED, Stage F может завершить технические работы SF-0…SF-4, но не может быть объявлен полностью принятым с результатом PASS.
* Причины отказов — закрытый словарь (`SOURCE_*, IDENTITY_*, PAYLOAD_*, ORDER_*, SEGMENT_*, DETERMINISM_*, EMPTY_PARITY_SET_REFUSED, CONFIG_MISMATCH, HARNESS_MUTATION_ATTEMPTED`), расширяемый только аддитивно.

### 10.4. Уровни тестирования и связь с реестром

Таблица 10. Уровни parity-тестов и их размещение в suites

| Уровень | Что проверяет | Suite (floor) | Примеры |
|---|---|---|---|
| CONTRACT | Контракты TC-1/TC-2, identity, временные семантики, типизированные отказы | exit_contracts (445) | `test_historical_context.py` (32 теста), `test_position_context_provider.py` |
| INTEGRATION | Реальные dataset/driver/отчёты/wiring на публичных API | exit_glue (85; 23+62 теста), historical_engine (766; фактически 818) | `test_integration_*` wiring; `test_stage_f1_driver_end_to_end.py`; F2-S05…S11 |
| COMPONENT/DOWNSTREAM | Композиция, окно исполнения, протоколы apply/advance, audit-glue | virtual_execution (312), virtual_position (207), execution_audit_glue (54), audit_ledger (145) | `test_engine_integration`, `test_glue_stage3_delivery` |
| SAFETY | No-lookahead, fail-closed, no-execution, AST-границы | historical_engine (`test_safety`, `test_stage_f1_import_boundaries.py:444-454`), runtime_orchestration `test_j_safety_ast` | AST-монополия сертификации; запрет импортов; F2-S26 |
| REPLAY | Детерминизм повторов, стабильность provenance | historical_engine (`test_determinism`, `test_event_driver_determinism`), h7_5_gate2_pre (89) | побитовые повторы прогонов; F3 determinism-раздел; F2-S24/S25 |

---

## 11. Результат 8. Критерии приёмки каждого шага

Критерии измеримы: каждый проверяется командой или артефактом (тест/манифест/отчёт). Шаг принимается только при выполнении всех критериев; частичное выполнение фиксируется как PARTIAL с блокером (§9.2).

Таблица 11. Критерии приёмки SF-0…SF-4 (v1.1)

| Шаг | Измеримые критерии приёмки | Артефакты доказательства |
|---|---|---|
| SF-0 | (1) Реестр решений подписан: F0-OD-A (A1+S-B+1b), OD-RT-3-A, OD-RT-1, Q-6, D-F3-6..11; (2) SHA-манифест защищённых файлов идентичен baseline (28/28, WRC-R2 §10 — прецедент); (3) baseline HEAD `a19db52` (или новее, зафиксированный в отчёте SF-0) подтверждён свежим полным прогоном: 23/23 PASS, drift = 0, счётчики = Приложению А (если разошлись — сначала SF-3-калибровка, затем прогон); (4) parity-статусы приёмки (§10.3) согласованы владельцем | Подписанный реестр решений; SHA-манифест; JSON-отчёт регрессии (вне репо) |
| SF-1 | (1) Все тесты T-F2-BST/RST/SB1/SB2/SB3/IDX/KEY/NOOP зелёные; (2) T-F2-NOOP: прогон с wiring=None бит-в-бит идентичен baseline-прогону (DeliveryReport, журналы, result_sha256); (3) git diff — ровно 2 защищённых файла + 1 новый тест-файл; побитовая сверка остальных 26 защищённых — идентична; (4) полный регресс 23/23 PASS без пересмотра полов; (5) EXECUTION_DISABLED-гварды и AST-границы зелёные (`test_stage_f1_import_boundaries.py:444-454`); (6) adversarial-сценарии провалены так, как задумано (отказы типизированы) | Тест-отчёт suite historical_engine; побитовая сверка прогонов; SHA-дифф |
| SF-2 | (1) В diff только новые файлы `verification/he_p16_stage_f3/**`; (2) F3-T01..T23 зелёные, включая adversarial B-4..B-8 и F3-G01; (3) два идентичных прогона → побитово идентичные parity-отчёты; (4) каждый раздел со статусом не VERIFIED имеет статус-обоснование из закрытого словаря (PARTIAL/UNAVAILABLE/NOT_COLLECTED/NOT_APPLICABLE; документированное ограничение — маркер LIMITATION), ни один не замаскирован под PASS; итог = INCOMPLETE честно, если NOT_APPLICABLE недоказуем; (5) read-only AST-гейт зелёный | Каталог харнесса + тесты; parity-отчёты (×2); лог AST-гейта |
| SF-3 | (1) REGISTRY дополнен, `--list`/`--dry-run` зелёные, drift = 0; (2) floors откалиброваны и зафиксированы отдельным owner-видимым изменением с обоснованием (политика §7); (3) scripts_selftest зелёный | Обновлённый реестр; отчёт калибровки |
| SF-4 | (1) Два POSIX-прогона: 23/23 + новые suite PASS, побитово идентичные счётчики; (2) Windows Regression #6 владельца на целевой среде: 23/23 PASS, платформенные карты floors соблюдены (r3 {nt:257}, r5 {nt:126}); (3) производственная сумма floors сходится с объявленной после SF-3; (4) пакет доказательств (SHA-манифесты до/после, JSON-отчёты вне репо, parity-отчёты) собран | Отчёты регрессии ×2 + Windows-отчёт владельца; манифесты; parity-отчёты |
| SF-5 | n/a — вне обязательного Stage F; критерии определяются при ратификации соответствующего отложенного решения (§7.2, Таблица 6b) | — |

---

## 12. Обнаруженные проблемы и наблюдения (без исправлений)

Согласно задаче: проблемы описываются с доказательствами, но не исправляются самостоятельно. Статусы обновлены по состоянию `a19db52`.

Таблица 12. Реестр проблем/наблюдений (v1.1)

| ID | Проблема / наблюдение | Доказательство | Статус / рекомендация владельцу |
|---|---|---|---|
| П-1 | ~~Незакоммиченные содержательные изменения runner~~ | WRC-R1/R2 + W-серия закоммичены в main (§3.1) | **ЗАКРЫТО** (было в v1.0; устарело) |
| П-2 | Устаревшая стадийная метка `__stage__="HE-1"` | `historical_engine/__init__.py:53`; G-19 (`HE_P16_R1_G19_ROADMAP_CORRECTION.md` §2) | Открыта; закрыть отдельным docs micro-stage; не включать в Stage F |
| П-3 | Дефолт HE-3 исполняет fixture-блоки, а не производственные исполнители | `virtual_integration.py:56-64, :501-512`; G-01 `MASTER_…ROADMAP.md:896` | Открыта; осознанный пробел (задокументирован); решение — этапы G/H; в Stage F не компенсировать |
| П-4 | candidate_legacy: 9 постоянных отказов окружения | `scripts/run_regression.py:600-618` (suite вне дефолта; 549+35, причина — заглушка pandas_ta_classic; F0 §4.6 `:172-206`) | Открыта; не маскировать и не поднимать в дефолт; держать в честном LEGACY-статусе |
| П-5 | Копии delivery-пакетов в `reviev-inbox-f1-c03/**` (включая копию `historical_engine/carrier_integration.py`) | `reviev-inbox-f1-c03/historical_engine/carrier_integration.py`; `…/SAMSUNG_V4_CORE_STAGE_F1_CORRECTION_03_TRUSTED_PARITY/**`; pruned в drift-скане (`run_regression.py:688`) | Открыта; не импортировать/не править; при необходимости — архивировать вне рабочей копии |
| П-6 | Коллизии имён: G-01/G-02 (gap-IDs) vs G01/G02 (границы HE-P17 R1) vs F3-G01 (тест-ID) vs test_G01/test_G02 (параметры) | `MASTER_…ROADMAP.md:896-897`; `HE_P17_R1_G01_BOUNDARY.md`; F3 draft `:160`; `test_g_params_profiles.py:28,52` | Открыта; использовать словарь §3.3 в коммуникации Stage F |
| П-7 | O(N²) provenance-конвейера HistoricalContextWiring на чтениях окон | Полная проверка отчёта на каждое чтение; кэш запрещён P-11 (F0 `:353`; wiring) | Открыта; для больших датасетов — решение владельца о масштабе; не обходить без него |
| П-8 | Артефакт `scripts/tests/__pycache__/` наблюдался в рабочей копии-песочнице исполнителя (untracked) | git status песочницы; в дереве `main` отсутствует | Снижена; запускать тесты с PYTHONDONTWRITEBYTECODE=1 / `-p no:cacheprovider`; к дереву main отношения не имеет |
| П-9 | Exit-семантика не ратифицирована (OD-2/OD-3) — parity-категория 7 не определена | F0 §8 категория 7 (`:311`); F0 §12 (`:397` — время-выход G блокирован до OD-2/OD-3) | Открыта; не закрывать категорию 7 в Stage F; консервативный инвариант только |
| П-10 | Полный прогон точного HEAD `a19db52` не зафиксирован в репозитории (последний — WRC-R2 §9 на `7dab275`+поставка; далее 12+ тестовых/реестровых коммитов) | §3.2; `git log 7dab275..a19db52` | Открыта; закрыть на SF-0 свежим полным прогоном (риск R-13) |
| П-11 | Платформо-версионная честность: фактические прогоны поставок — Linux/Python 3.12.16; Python 3.11 и Windows-приёмка HE-P16/P17/P18 — NOT RUN | `HE_P18_F2_REGRESSION_REPORT.txt` (шапка); `HE_P16_R1_4_WINDOWS_ACCEPTANCE_REPORT.md` (статус NOT RUN); WRC-R1 §G1 | Открыта; закрыть на SF-4 (Windows Regression #6, py -3.11); не подменять версии/платформы |

---

## 13. Соблюдение обязательных ограничений

Проверка ограничений задачи коррекции (и исходной разведки) по фактическому состоянию:

* **Только один файл изменён данной задачей** — `Samsung_V4_CORE_Stage_F_Task01_Historical_Engine_Spec_v1.1.md` (этот документ). PDF, DOCX, `stage_f_architecture_map.png`, `stage_f_data_flow.png` и все остальные файлы не изменялись и не пересоздавались.
* **Никаких изменений production-кода** — подтверждено: диапазон `6e3c539..a19db52` содержит в production-пакетах единственное добавление (`historical_engine/context_integration.py`, принятая поставка HE-P18 F2, внесённая ДО настоящей коррекции); сама коррекция кода не касалась вовсе (изменения только в этом MD).
* **Git write-операции в рамках дополнительной коррекции** — последовательные документационные commits непосредственно в `main`; каждый изменял только этот Markdown-файл. Не выполнялись merge, pull, rebase, reset, checkout или force-push; production-код, тесты, PDF, DOCX, PNG и прочие файлы не изменялись.
* **Торговая логика, стратегические параметры и пороги** — не изменялись (коррекция документационная).
* **Контракты H.2–H.7 и существующие контракты TC-1/TC-2** — не изменялись; спецификация опирается на контрактные точки (wiring provisioning, targets_for, DeliveryReport, ledger handoff) как есть.
* **EXECUTION_DISABLED / sandbox-only / virtual execution only** — сохранено: `EXECUTION_DISABLED = True` — единственное определение (`virtual_integration.py:160`, подтверждено F2-сканом `HE_P18_F2_REGRESSION_REPORT.txt`); три уровня защиты (§4.7); candidate/ остаётся sandbox-only (`candidate/config.py:162-163` — USE_SANDBOX с RuntimeError-запретом отключения; `candidate/main.py:5655-5660` — install_order_guard).
* **MOEX-STRATEGY-LAB не интегрируется** — repo-wide grep: 0 вхождений; интегрировать нечего и не нужно.
* **Stage E не изменялся** — baseline 23/23 не затронут; план SF-3 явно резервирует owner-видимую калибровку полов, а не тихое изменение.
* **Объём Stage F не расширен** — напротив, уточнён: provisioning TC-2 (HE-P18 F2) уже принят; обязательные шаги SF-0…SF-4; отложенные решения вынесены из объёма (§7.2, SF-5).

---

## 14. Реестр ключевых источников

Основные файлы, на которых построены выводы спецификации (строки соответствуют `origin/main` @ `a19db52`).

Таблица 13. Реестр источников (выборка, v1.1)

| Источник | Место | Что подтверждает |
|---|---|---|
| `historical_engine/virtual_integration.py` | `:160, :205-212, :352-355, :496-703, :627-641, :654, :662-685, :816-921, :851-913, :926-988` | EXECUTION_DISABLED (3 уровня); VirtualRunConfig; сборка стека; sink 7 шагов; runner/finalize_audit |
| `historical_engine/event_driver.py` | `:32-64, :93-118, :237-282, :257-282, :264-266, :486-487, :524, :715-724` | Порядок (event_time, FIGI); синглтон-батчи; контракт результата sink; DeliveryReport; run(); SESSION отключены |
| `historical_engine/data_source.py` | `:11-102, :679` | CSV V1; fail-closed загрузка; dataset_sha256 |
| `historical_engine/results.py` | `:290-1001, :1182-1208` | HistoricalRunSources/Collector/Result; MetricValue-статусы; cross-consistency execution_enabled |
| `historical_engine/event_certification.py` | `:170-310` | Доверенный производитель сертификатов; причины отказов |
| `historical_engine/carrier_integration.py` | `:177-179, :424, :804, :986, :1324/:1332, :1456, :1555` | «Wiring не подключен (F0-OD-A)» (TC-1); носитель; snapshot/restore; correlate_delivery_report |
| `historical_engine/context_integration.py` | `:63-64, :136-166, :307, :329, :467-476, :512, :530, :574, :751-813, :814-854, :855-900, :948-1002, :1015, :1037-1040, :1047` | Production provisioning TC-2; 22 reason-кода; ledger атомарный batch; guards; witness; identity; отчёт |
| `exit_glue/historical_context_wiring.py` | `:105-125, :311-370, :638-639, :659-664, :733-856, :872-891` | Причины отказов (11+2); только DELIVERED; provision (7 идентификаторов); подлинность bound-события; пересчёт sha256; None-порог |
| `exit_glue/position_context_wiring.py` | `:35-41, :312-468, :417-441, :463-468` | N-1 семантика; verify_fresh (класс B); отдельный канал конверта |
| `exit_contracts/historical_context.py` | `:279-283, :321-346, :418-539, :511-515` | Фабричный токен; LookaheadError; HistoricalContextFactory.build; INSUFFICIENT_HISTORY |
| `exit_contracts/providers/historical_context_provider.py` | `:110-125, :452-459` | Окно строго sequence_number < bound; REASON_* словари |
| `virtual_execution/composition.py` | `:372-437, :458-460, :471-867, :560` | Корень композиции; режимы run; `_run_interleaved`; фазы события |
| `virtual_execution/engine.py` | `:91-123, :167-234, :496-519, :1185, :1237-1288` | Протокол PositionStateSource; INV-1 EXECUTION_NOT_PERMITTED; fill; window gate |
| `runtime_orchestration/dispatcher.py` | `:134-143` | targets_for — read-only источник якоря S-B |
| `runtime_orchestration/tests/test_i_determinism.py` | `:267-280` | Нулевая связность H.5 с historical_engine (purity) |
| `execution_audit_glue/coordinator.py` | `:17-35, :45-56, :171-211` | 5-шаговый протокол доставки; QUARANTINE; EI-GATE совместимость |
| `scripts/run_regression.py` | `:212, :296-334, :338-619, :600-618, :621, :675-688, :217` | SCHEMA v4; Suite/REGISTRY (24/23); candidate_legacy; resolve_suite_floor; pruning; drift exit 3 |
| `r1_2_protected_audit.py` | `:44-45, :49-50` | PROTECTED pins wiring-файлов; pins composition/virtual_integration (allowlist) |
| `HE_P16_STAGE_F0_PREFLIGHT_REPORT.md` | §8 `:299-316`, §9 `:320-354`, §10 `:357-376` (§10.1 `:361-375`), §12 `:393-405` (`:397, :399`), §14 `:413+` | Parity-категории 1-10; no-lookahead; владение объектами; границы Stage F; состав F1/F2/F3 |
| `HE_P16_STAGE_F2_PREFLIGHT_AND_DECISION_DOSSIER.md` | §1.4 `:91`, §3.3 `:206`, §3.4 `:220`, §5 `:243`, §7 `:274` | N-1 семантика; варианты A1/A2; TC-2 трассировка; Q-1..Q-6 |
| `HE_P16_R1_F2_ARCHITECTURE_CLOSURE.md` | `:192` (§6), §2 (`:20-66`), §3, §4 (`:97-160`), §5 (`:161-186`) | План правки 2 файлов; bootstrap/reset; S-B; batch-отказ |
| `HE_P16_R1_F2_OWNER_DECISIONS.md` | `:92-102` | Сводная таблица блокирующих решений; Q-3/Q-5 |
| `HE_P16_STAGE_F3_PARITY_ARCHITECTURE_DRAFT.md` | §1-§9, §12 `:182`, §13 `:194`, `:160` | A1-A10; схема отчёта; причины; приёмка F3; F3-G01; зависимость от F2 |
| `HE_P16_R1_F3_ARCHITECTURE_CLOSURE.md` | §2 `:44-59`, §3-§6 | B-4/B-7/B-8 реализованы; 8 статусов; config_digest; O(N); slices |
| `HE_P16_R1_F3_OWNER_DECISIONS.md` | `:66-78` | D-F3-6..11 |
| `HE_P16_R1_INTEGRATED_ROADMAP.md` | §1 `:7`, §4 `:55`, §5 `:70` (`:78`) | Матрица состояний; параллелизация F2/F3-A; запрет слияния диффов |
| `HE_P16_R1_4_POSIX_REGRESSION_REPORT.md` | `:35-36` | Два прогона 23/23 PASS (Stage E, POSIX) |
| `HE_P16_R1_4_WINDOWS_ACCEPTANCE_REPORT.md` | `:29` | Чек-лист/ожидания Windows-приёмки (23/23); статус исполнителя NOT RUN |
| `WRC_R1_CORRECTION_REPORT.md` | §A `:10`, §G1 `:142+` | Полный прогон после атомарной коррекции: 23/23, historical_engine 818; платформенная карта r3 |
| `WRC_R2_CORRECTION_REPORT.md` | §9 `:206+`, §10 | Последний полный прогон на main: 23/23, historical_engine 818, audit_ledger 154, selftest 170; protected SHA 28/28 |
| `HE_P17_R1_G01_BOUNDARY.md`; `HE_P17_R1_G02_BOUNDARY.md` | §1-§6 | Границы G01/G02 на `3d8b3e6`; подтверждение «не подключено» до F2 |
| `HE_P18_F2_FINAL_DELIVERY_REPORT.md` | СВОДКА, §17, СТАТУС | PARTIAL — PROVISIONING INTEGRATED, CONSUMER NOT READY; 817→S27; NOT RUN честно |
| `HE_P18_F2_REGRESSION_REPORT.txt` | шапка, таблица | 791→817; дважды 23/23; скан запрещённых импортов |
| `HE_P18_F2_EXECUTION_BOUNDARY.md` | — | G02 не затронут; orders/fills == 0 |
| `MASTER_ARCHITECTURE_RESEARCH_AND_IMPLEMENTATION_ROADMAP.md` | `:896-897, :1071-1087, :1261` | G-01/G-02; мастер-Stage F (ExitResult); Gate F/J |
| `HE_P16_NEXT_STAGE_ROADMAP_UPDATE.md` | `:28, :32` | Этап 3 (F3-харнесс) — READY design, не реализован |
| `HE_P16_STAGE_F0_FILE_MAP.md` | `:29, :40` | TC-2 provider/wiring строки; статус «вызывается, не изменяется» |
| `HE_P16_R1_1_PASS_FLOOR_POLICY.md` | §3 `:36`, §5 `:63`, §7 `:108`, §10 `:121` | Политика полов; актуальный REGISTRY (WRC-R2 WS-B); процедуры |
| `HE_P16_STAGE_D_HISTORICAL_CONTEXT_PROVIDER_REPORT.md` | `:213` | OD-4: min_bars_required=None — безопасный режим |

---

## Приложение А. Реестр suites регрессии (`scripts/run_regression.py:338-619`, SCHEMA v4)

Таблица 14. Полный реестр suites (24 записи; 23 в дефолтном прогоне; `origin/main` @ `a19db52`)

| # | suite_id | target (pytest-путь) | Роль | В дефолте | floor | Класс |
|---|---|---|---|---|---|---|
| 1 | h3_strategy_runtime | Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests | CORE | да | 150 | STABLE |
| 2 | h2_integrated_verified | Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests | CORE | да | 159 | STABLE |
| 3 | exit_contracts | exit_contracts/tests | CORE | да | 445 | STABLE |
| 4 | exit_glue | exit_glue/tests | CORE | да | 85 | STABLE |
| 5 | runtime_orchestration | runtime_orchestration/tests | CORE | да | 85 | STABLE |
| 6 | virtual_execution | virtual_execution/tests | CORE | да | 312 | STABLE |
| 7 | virtual_position | virtual_position/tests | CORE | да | 207 | STABLE |
| 8 | decision_engine | decision_engine/tests | CORE | да | 180 | STABLE |
| 9 | decision_stream | decision_stream/tests | CORE | да | 62 | STABLE |
| 10 | signal_interpretation | signal_interpretation/tests | CORE | да | 53 | STABLE |
| 11 | risk_gate | risk_gate/tests | CORE | да | 93 | STABLE |
| 12 | audit_ledger | audit_ledger/tests | CORE | да | 145 | STABLE |
| 13 | execution_audit_glue | execution_audit_glue/tests | CORE | да | 54 | STABLE |
| 14 | historical_engine | historical_engine/tests | CORE | да | 766 | STABLE |
| 15 | h7_5_gate2_pre | verification/h7_5_gate2_pre/tests | VERIFICATION | да | 89 | STABLE |
| 16 | h7_6_r2 | verification/h7_6_r2 | VERIFICATION | да | 108 | STABLE |
| 17 | h7_6_r3 | verification/h7_6_r3 | VERIFICATION | да | 257 (min; карта **nt:257 / posix:259**) | PLATFORM_VARIABLE |
| 18 | h7_6_r4 | verification/h7_6_r4 | VERIFICATION | да | 218 | STABLE |
| 19 | h7_6_r5 | verification/h7_6_r5 | VERIFICATION | да | 126 (min; карта **nt:126 / posix:128**) | PLATFORM_VARIABLE |
| 20 | h7_6_r6 | verification/h7_6_r6 | VERIFICATION | да | 106 | STABLE |
| 21 | h7_6_r7 | verification/h7_6_r7 | VERIFICATION | да | 82 | STABLE |
| 22 | h7_6_r8 | verification/h7_6_r8 | VERIFICATION | да | 39 | STABLE |
| 23 | scripts_selftest | scripts/tests | VERIFICATION | да | 119 (минимум по платформам; фактический счётчик 170+36 skipped) | PLATFORM_VARIABLE |
| 24 | candidate_legacy | tests (cwd=candidate) | LEGACY | нет | 1 | LEGACY (9 известных отказов окружения) |

**Сумма floors STABLE (20 производственных/верификационных наборов) — ровно 3438**; сумма минимальных floors PLATFORM_VARIABLE — 502 (r3 257 + r5 126 + selftest 119); floor каждой платформы r3/r5 — точное число passed её принятого прогона (WRC-R1 §C; калибровка r5 — коммиты `bb5daad…cd577d1`). Любое изменение состава тестов требует явной калибровки владельцем (`HE_P16_R1_1_PASS_FLOOR_POLICY.md` §3/§5/§7/§10). После SF-3 сумма обновляется одной owner-видимой правкой. Изменение против v1.0: v1.0 фиксировал «STABLE 3825» — устарело (r3 и r5 переведены в PLATFORM_VARIABLE; audit_ledger/selftest/historical_engine выросли фактическими счётчиками при неизменных floors-минимумах).

---

## Приложение Б. Журнал коррекции v1.1 (по замечаниям независимого аудита)

**База коррекции:** исходная версия v1.1 в `main`; дата дополнительной коррекции 2026-12-16. Изменён только этот Markdown-файл.

### Б.1. Актуализация baseline (пункт 1 аудита)

| # | Было (v1.0) | Стало (v1.1) |
|---|---|---|
| 1 | Baseline HEAD `6e3c539`; «Разведка выполнена по состоянию рабочей копии» | Baseline `main` @ `a19db52` (2026-12-16T14:39:57+03:00); все проверки по дереву origin/main; дата проверки зафиксирована |
| 2 | §3.1: «в индексе 1237 файлов; содержательные отличия — два файла runner; остальные — только режим доступа» | Удалено как утверждение об устаревшей рабочей копии; фикс: runner-изменения закоммичены (WRC-R1/R2, W-серия); production-дельта `6e3c539..a19db52` = только `context_integration.py` + тесты/документация |
| 3 | §3.2: «Реестр содержит 24 suite…; полы STABLE 3825» без классов/карт | Реестр с классами: STABLE 3438 (20 наборов), r3/r5 PLATFORM_VARIABLE с картами {nt/posix}, selftest 119 (минимум); SCHEMA v4 |
| 4 | §3.2: «Stage E: официальный результат 23/23…» без разделения доказательств | Разделено: Windows Regression #5 — прогон владельца (по данным владельца 23/23); POSIX-доказательства исполнителя (R1.4 ×2; WRC-R1 §G1; WRC-R2 §9 — последний полный прогон, historical_engine 818); Windows-приёмка актуального дерева NOT RUN (Г-11, П-11) |
| 5 | «Historical Engine ранее прошёл 818 тестов (данные владельца)» | Цепочка подтверждена: 791 → 817 (F2, +26) → 818 (+S27 атомарной коррекции; WRC-R1 §G1 и WRC-R2 §9) |
| 6 | Выводы v1.0 о «нуле production call-sites» контекста | Обновлены: HE-P17/HE-P18 F2 закоммичены; provisioning TC-2 реализован (PARTIAL); Г-2 разделён на Г-2a (закрыто) / Г-2b (открыт, SF-1) / Г-2c (вне Stage F) |

### Б.2. Устранение противоречий (пункт 2 аудита)

| # | Замечание | Исправление |
|---|---|---|
| 7 | «Ошибочное количество категорий parity в резюме» («Пять категорий (1–4, 6, 8а, 9, 10)») | Исправлено: «Восемь категорий (1, 2, 3, 4, 6, 8(а), 9, 10)» из десяти (F0 §8); ветвь 8(б) и категория 7 — вне Stage F с причинами |
| 8 | Не разделены обязательные результаты Stage F и отложенные решения Q-3, OD-RT-2 | Введены Таблицы 6a/6b (§7.2): обязательные решения (F0-OD-A, OD-RT-3-A, OD-RT-1, Q-6, D-F3-6..11) vs отложенные (Q-3, OD-RT-2, OD-4, G-19, ExitResult/Gate F); SF-5 переопределён как контейнер отложенных работ вне Stage F |
| 9 | Противоречие «Stage F закрывает Г-2…Г-5» vs фактический статус Г-5 (Q-3 — отложено) | §7.1 переформулирован: обязательный Stage F закрывает Г-2b, Г-3, Г-4, Г-7; Г-5/Г-6/Г-8/Г-9/Г-10/Г-2c — вне обязательного объёма, со ссылками на F0 §12 (`:397`) и §14 |
| 10 | Не определены обязательные/допустимые статусы parity при приёмке | §10.3: обязательные — VERIFIED / доказуемо NOT_APPLICABLE; допустимые с обоснованием (INCOMPLETE) — PARTIAL/UNAVAILABLE/NOT_COLLECTED (документированное ограничение — маркер LIMITATION при статусе); запрещающие — MISMATCH/BLOCKED/ERROR/DEFECT; агрегированный VERIFIED запрещён |
| 11 | Не разделены SHA-защищённые файлы и разрешённые точки интеграции | Введён §5.1a: 28 защищённых файлов; 26 — правка запрещена; ровно 2 (composition.py, virtual_integration.py, pins `r1_2_protected_audit.py:49-50`) — allowlist D-F2-6/F0-OD-A с SHA-протоколом; wiring-файлы — только вызываются |
| 12 | SF-0…SF-5 / таблица решений / критерии приёмки несогласованы | §9.2 (SF-0…SF-4 + SF-5 вне объёма), §7.2 (6a/6b), §11 (критерии SF-0…SF-4; SF-5 — n/a) приведены в соответствие; критерии обновлены под актуальные счётчики (floors 3438, historical_engine 818, свежий прогон SF-0) |

### Б.3. Проверка ссылок (пункт 3 аудита)

96 якорей v1.0 проверены на `a19db52`. Исправленные ссылки:

| # | Было | Стало | Причина |
|---|---|---|---|
| 13 | `scripts/run_regression.py:292-551, :534-550, :563-584, :260-289` | `:338-619` (REGISTRY), `:600-618` (candidate_legacy), `:217` (drift exit 3), `:675-688` (pruning), `:212` (SCHEMA v4), `:296-334` (Suite), `:621` (resolve_suite_floor) | runner изменён (+1803 строк: WRC-R1/R2, W-серия, r5 калибровка) |
| 14 | «EventDispatcher.targets_for (:139-143)»; в §6.2 v1.0 — «(virtual_execution/composition.py:139-143)» | `runtime_orchestration/dispatcher.py:134-143`; ошибочная атрибуция файлу composition.py устранена | фактическое положение функции |
| 15 | провайдер TC-2 «причины :582-605» | `:110-125` (REASON_*) | :582-605 — блок `__all__`, не определения причин |
| 16 | `position_context_wiring.py:421-440` (verify_fresh) | `:417-441` | точные границы блока класс B |
| 17 | `test_he3_t06_*` | `historical_engine/tests/test_he3_virtual_integration.py` (T06-сценарии) | файла с именем test_he3_t06_* не существует |
| 18 | «test_hc_* (32 теста)» | `exit_contracts/tests/test_historical_context.py` — 32 теста | уточнение имени файла |
| 19 | «F0 §2 — НЕ ТРЕБУЕТСЯ ДЛЯ STAGE F»; «F0 §2 (OD-2/OD-3 — до этапа G)» | F0 §12 `:397` («Не требуется для Stage F…») и `:399` («Требуется owner decision ДО…»); состав этапа — F0 §14 `:413+` | F0 §2 — «Audited Repository HEAD», объёмных утверждений не содержит |
| 20 | Короткие имена `MASTER_…ROADMAP.md`, `HE_P16_STAGE_D_HISTORICAL_CONTEXT_PROVIDER_REPORT.md` без путей | Полные пути `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/…` | однозначность |
| 21 | Размеры модулей (data_source 1023, event_driver 725, virtual_integration 996, results 1575, wiring 988/525; «63 файла, ~7,7 тыс. строк») | 1022/724/995/1574/352/2069/1091; wiring 987/524; пакет: 53 .py (15 production, 8829 строк) | пересчёт по `a19db52` |
| 22 | pricing.py:360 (LATER_EVENT) | `virtual_position/pricing.py:411-416` | фактическое положение ветки LATER_EVENT |
| 23 | F0 §8 heading «:301» | `:299` | точная строка заголовка |
| 24 | П-5 inbox (каталоги) | Точный состав: `reviev-inbox-f1-c03/historical_engine/carrier_integration.py`, `…/SAMSUNG_V4_CORE_STAGE_F1_CORRECTION_03_TRUSTED_PARITY/**` (59 файлов); pruning `run_regression.py:688` | уточнено по ls-tree |

Не заменялись предположениями (честные открытые позиции): факт «Windows Regression #5 = 23/23» — данные владельца (репозитарный якорь — чек-лист `:29`; отчёт исполнителя честно NOT RUN); полный прогон точного HEAD — не зафиксирован (П-10, закрывается SF-0); OD-4 — открытое owner-решение (Г-8); реальный consumer контекста — отсутствует (Г-2c).

### Б.4. Сохранение архитектурных ограничений (пункт 4 аудита)

Не изменены и не могут быть изменены данной коррекцией: торговая логика; стратегические параметры и пороги; контракты H.2–H.7; `EXECUTION_DISABLED` (единственное определение `virtual_integration.py:160`, True); sandbox-only / virtual execution only; Stage E; production-код Historical Engine (коррекция не трогала ни одного файла кода); интеграционные границы MOEX-STRATEGY-LAB. Объём Stage F не расширен (уточнён в сторону уменьшения: TC-2 provisioning уже принят). Реализация Stage F не начиналась.

### Б.4a. Дополнительная точечная коррекция по итогам повторной проверки

1. Q-3 остаётся вне объёма реализации, но `NOT_COLLECTED` в `progression`/`payload_ohlcv` явно сохраняет `INCOMPLETE`; полный PASS Stage F невозможен без фактического устранения ограничения либо отдельной явной ратификации владельцем изменения критериев.
2. SF-2 только читает и проверяет уже созданные HE-P18 F2 evidence rows, `HistoricalContextIntegrationReport` и `HistoricalContextDeliveryLedger`; повторный provisioning, дублирование логики и изменение `historical_engine/context_integration.py` запрещены.
3. В §13 исправлено имя документа на `Samsung_V4_CORE_Stage_F_Task01_Historical_Engine_Spec_v1.1.md`.

### Б.5. Оставшиеся нерешённые вопросы (для владельца)

1. Ратификация обязательных решений до SF-1: F0-OD-A, OD-RT-3-A, OD-RT-1, Q-6; фиксация D-F3-6..11 до SF-2 (§7.2/6a).
2. Свежий полный прогон точного HEAD (закрытие П-10/R-13) на SF-0.
3. Отложенные решения (вне Stage F): Q-3, OD-RT-2, OD-4 (min_bars_required), G-19, ExitResult wiring (этап 5), streaming Gate F, реальный downstream trading-consumer HistoricalContext (Г-2c).
4. Windows-приёмка актуального дерева (R1.4-чек-лист + HE-P16/P17/P18; Python 3.11) — SF-4/Г-11/П-11.
5. Перекалибровка floor `scripts_selftest` (119 → фактический уровень) и при необходимости других floors — только по процедуре §7 политики, отдельным owner-видимым изменением (SF-3).

### Б.6. Окончательные критерии допуска к реализации Stage F

Допуск к SF-1 открывается при одновременном выполнении: (1) свежий полный прогон baseline — 23/23 PASS, drift 0, счётчики сходятся с Приложением А; (2) SHA-манифест 28 защищённых файлов = baseline (28/28, MISMATCH=0); (3) подписаны F0-OD-A, OD-RT-3-A, OD-RT-1, Q-6; (4) D-F3-6..11 зафиксированы; (5) parity-статусы приёмки §10.3 согласованы; (6) подтверждено отсутствие изменений production-кода относительно `a19db52` (побитово для защищённых). Любое невыполнение → этап не открывается; фиксируется PARTIAL с конкретным блокером.
