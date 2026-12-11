# SAMSUNG V4 — H7.4 / H7.5 PHASE 1
# IMPLEMENTATION_SPECIFICATION — спецификация будущей реализации интеграции
# H7.4 Audit Ledger + H7.5 Virtual Execution

**Дата:** 2026-12-08. SPECIFICATION ONLY / DOCUMENTATION ONLY / NO CODE
CHANGES / NO TEST CHANGES / NO API CHANGES.
**CORRECTION A (2026-12-08; документальная коррекция по аудиту
спецификации):** A1 — каноническое определение `V2_ENABLED_LAYERS` исправлено
на ЯВНОЕ: кортеж РОВНО в порядке `AUDIT_LAYERS`
(`audit_ledger/dictionaries.py` L41-48) с включённым EXECUTION;
конкатенативное определение `V1_ENABLED_LAYERS + (LAYER_EXECUTION,)`
(даёт порядок `(…, POSITION, LEDGER, EXECUTION)`, противоречащий
`AUDIT_LAYERS`) устранено; `V1_ENABLED_LAYERS` не изменяется; новый
алгоритм нормализации не вводится; совместимость v1 сохранена. A2 —
однозначная граница Stage 3 / Stage 4: Stage 3 завершается СОБСТВЕННЫМИ
локальными unit/integration-тестами glue (включая негативные сценарии),
НЕ являющимися EI-GATE и не подменяющими его; Stage 4 — единственный
финальный acceptance-этап, содержащий ВСЕ восемь доказательств EI-GATE
(ни одно не исключается); согласованы основная архитектура этапов, карта
файлов, Acceptance Matrix, Regression Matrix, порядок будущих поставок,
rollback и критерии приёмки. Только документальная коррекция: код, тесты,
API и ратифицированные документы не меняются.
**Базовый commit CORRECTION A:** `d4f6669896f2b3897bf01a5d71ce5cce94691b48`
(main; HEAD на момент коррекции; прямой потомок `cedc76a0…` — применение
владельцем поставки спецификации; diff `cedc76a0..d4f66698` затрагивает
ТОЛЬКО файлы настоящей папки, исполняемый код не менялся — кодовые якоря
остаются действительными).
**Базовый commit исходной спецификации:**
`cedc76a049c76c47a0d571d3be41951c72872340` (main; HEAD на момент составления
исходного документа; база для всей будущей реализации Stage 1).
Отношение к базе ратифицированного пакета `f706678fe7d006c592c0790d58ddb75ed81be4df`:
diff `f706678f..cedc76a0` затрагивает ТОЛЬКО файлы настоящей папки
(применение владельцем поставки CORRECTION D + OWNER RATIFICATION);
исполняемый код обоих пакетов не менялся, поэтому все ссылки на строки кода
в ратифицированных документах остаются действительными. Ключевые кодовые
якоря выборочно перепроверены по исходникам базы `cedc76a0` (перечень — в
разделе «Самопроверка перед поставкой»).
**Статус документа:** `READY FOR SPECIFICATION RE-AUDIT` (после CORRECTION
A; исходная спецификация имела статус `READY FOR SPECIFICATION AUDIT`).
Реализация NOT STARTED. EXECUTION остаётся OFF. ACCEPTED не объявляется:
документ подлежит повторному аудиту владельцем и ChatGPT; только после его
аудита выдаётся отдельное задание на Stage 1 implementation.
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY.
**Python:** 3.11.6 — целевая среда реализации (IMPLEMENTATION_ROADMAP §1 п.4).

**Назначение.** Настоящий документ превращает ратифицированную архитектуру
интеграции (INTEGRATION_ARCHITECTURE.md и приложенные к нему 10 документов,
SHA256_MANIFEST.txt 11/11) в однозначную, проверяемую спецификацию будущей
реализации H7.4 Audit Ledger + H7.5 Virtual Execution. Это документирование
реализации, НЕ сама реализация: ни один Python-файл, ни один тест, ни один
публичный API, ни одна identity/digest-формула, ни одно ратифицированное
решение этим документом не изменяются и не исполняются.

**Протокол открытых вопросов.** Обнаруженные противоречия и недостающие
параметры зафиксированы в разделе 11 как OPEN ITEMS (OI-1…OI-5); ничего не
«угадывается», не додумывается и не закрывается молча. Каждый OI —
техническое уточнение ИСПОЛНЕНИЯ ратифицированной архитектуры, а не новое
архитектурное решение: строки матрицы решений владельца EI-1…EI-12,
EI-T1/EI-T1b/EI-T1c/EI-T1d, EI-Q1…EI-Q4, EI-ACT, EI-GATE, EI-API, EI-IDENT
и предварительные условия EI-PRE-1…EI-PRE-3 (OWNER_DECISION_MATRIX.md §2;
OWNER_RATIFICATION_RECORD.md §2) не переоткрываются и не переинтерпретируются.

---

## 1. Статус и границы (ТЗ §4.1)

| Параметр | Значение | Основание |
|---|---|---|
| Базовый commit | CORRECTION A: `d4f6669896f2b3897bf01a5d71ce5cce94691b48` (main); исходная спецификация: `cedc76a049c76c47a0d571d3be41951c72872340` | проверено: HEAD == база CORRECTION A; `d4f66698` — прямой потомок `cedc76a0` (применение владельцем поставки спецификации); diff `cedc76a0..d4f66698` затрагивает ТОЛЬКО файлы настоящей папки — исполняемый код не менялся, код идентичен коду базы ратифицированных документов `f706678f`/`cedc76a0`; база будущей Stage 1 — фактический main HEAD на момент старта этапа |
| Статус архитектуры | RATIFIED — все 24 строки OWNER_DECISION_MATRIX.md §2 + EI-PRE-1/EI-PRE-2; выбор по каждой строке дословно в OWNER_RATIFICATION_RECORD.md §2 | EI-PRE-1 = ACCEPTED WITH EXPLICIT LIMITATION (PI-2 NOT COVERED сохранено); EI-PRE-2 = RATIFIED (OD-1…OD-16 H7.4) |
| Статус реализации | **NOT STARTED** | EI-PRE-3; до аудита настоящей спецификации ни один Stage не начинается |
| EXECUTION | **OFF** | v1 fail-closed действует: `AuditRecord.__post_init__` ветка EXECUTION (`audit_ledger/model.py:614-618`, AL-TF-19); `observe("EXECUTION")` ветка (`audit_ledger/ledger.py:357-360`); v1-гейт политики (`model.py:320-324` — `set(layers) == set(V1_ENABLED_LAYERS)`); снять эти барьеры можно ТОЛЬКО в составе Stage 1/Stage 2 настоящей спецификации, под контролем политики (EI-9/EI-11/EI-2/EI-10), и Stage 4 не активирует EXECUTION автоматически (EI-ACT — отдельное решение владельца) |
| Режим данных | READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY / NO LIVE ORDERS / NO REAL MONEY | шапка всех документов пакета; брокеры/live execution запрещены навсегда (IMPLEMENTATION_ROADMAP §3) |
| Python | 3.11.6 | IMPLEMENTATION_ROADMAP §1 п.4; все команды тестов раздела 8 исполняются на 3.11.6 |
| Граница фазы | Документ — ТОЛЬКО спецификация | не создаёт код, тесты, glue, persistence; не включает EXECUTION; не меняет H7.5; не меняет исходную owner decision matrix H7.4; не меняет ранее ратифицированные документы (единственные разрешённые изменения поставки CORRECTION A — сам документ и обновление его хеша в SHA256_MANIFEST.txt этой папки) |
| H7.6 | ВНЕ этой фазы | persistence, файловые базы, дисковые журналы, snapshots, recovery после перезапуска процесса, экспорт chain — самостоятельная будущая стадия (DOWNSTREAM_INTEGRATION §5; OWNER_RATIFICATION_RECORD.md §4 п.10; IMPLEMENTATION_ROADMAP §3) |

Дополнительные границы, наследуемые дословно из ратифицированного пакета:

1. **Никаких изменений identity/digest-формул** ни в H7.4, ни в H7.5
   (EI-IDENT = A; IDENTITY_AND_DIGEST_COMPATIBILITY §4): совместимость
   достигается ДОБАВЛЕНИЯМИ значений в закрытые per-layer отображения и
   снятием двух v1 fail-closed веток — без правки какой-либо формулы.
2. **Никаких изменений публичного API** обоих пакетов (EI-API = A):
   сигнатуры observe/observe_many/reconcile/audit_summary/verify_chain/
   checkpoint/recover и публичная поверхность H7.5
   (`audit_ledger/__init__.py:152-220`; `virtual_execution/__init__.py:122-156`)
   не меняются; новых имён экспорта не требуется (EXECUTION_LAYER_CONTRACT §2.5) —
   новые значения живут ВНУТРИ существующих экспортируемых констант.
3. **Импорт-изоляция обоюдная** — свойство принятой системы
   (INTEGRATION_ARCHITECTURE §2: `virtual_execution/__init__.py:17-27` ED-19 —
   audit_ledger не импортируется; `audit_ledger/__init__.py:23-30` — ядро
   Ledger импортирует только stdlib + validators H.2). Единственное место
   встречи H7.4 и H7.5 — glue-слой владельца вне обоих пакетов.
4. **«Включение EXECUTION одной строкой» невозможно** — поверхность касания
   15 точек в ядре H7.4 (EXECUTION_LAYER_CONTRACT §2; INTEGRATION_AUDIT_REPORT §2 п.5);
   полный реестр точек воспроизведён в разделе 3 настоящей спецификации.
5. **Валидность кодовых ссылок:** строки `ledger.py`/`model.py`/
   `dictionaries.py`/`reconcile.py`/`journal.py`/`identity.py`/`engine.py`/
   `composition.py` ниже процитированы по базе `cedc76a0` и совпадают с
   цитатами ратифицированного пакета (база `f706678f`/`546c326`), потому что
   код между этими базами не менялся. Перед стартом каждого Stage база
   перепроверяется заново (раздел 9, «условия остановки»).

---

## 2. Целевая структура реализации (ТЗ §4.2)

Реализация делится на четыре самостоятельных этапа (ZIP-поставки — раздел 9).
Соответствие ратифицированному плану: Stage 1 = IMPLEMENTATION_ROADMAP §2
«Этап 1», Stage 2 = «Этап 2», Stage 3 = «Этап 3» (glue-доставка; гейт
уточнён CORRECTION A2 — см. ниже), Stage 4 — отдельный финальный
acceptance-этап перед будущей активацией (мониторинг-гейт «Этапа 4»
IMPLEMENTATION_ROADMAP §2 остаётся гейтом активации; «Этап 0 —
ратификация» уже RATIFIED; «Этап 5 — завершение» вне этой спецификации).
Каждый этап стартует ТОЛЬКО после отдельного задания владельца
и завершается проверяемым гейтом; ни один гейт не считается PASSED без
реального выполнения тестов на Python 3.11.6 (прецедент: PHASE 1.8 H7.5,
TOBL-гейты). Результаты будущих прогонов в настоящей спецификации НЕ
заявляются и не выдумываются — для каждого этапа указаны команды и критерии,
фактические результаты фиксируются отчётом этапа.

**Граница Stage 3 / Stage 4 (CORRECTION A2 — однозначная, без исключений):**
Stage 3 завершается СОБСТВЕННЫМИ локальными unit/integration-тестами glue
(протокол раздела 6: watermark-семантика, непрерывный суффикс/дыра/порядок,
идемпотентность/дедуп, дефекты хеша/структуры, недоступность Ledger,
fail-closed/эскалация/карантин), ВКЛЮЧАЯ негативные сценарии —
воспроизведение негативов №2/№3/№4 матрицы сбоев; эти локальные проверки
НЕ являются EI-GATE, НЕ объявляются полным EI-GATE и НЕ подменяют Stage 4.
Stage 4 — единственный финальный acceptance-этап (Full acceptance EI-GATE),
содержащий ВСЕ восемь доказательств EI-GATE (GATE9_TO_INTEGRATION_GAP §3,
пункты 1-8 — полный набор, EI-GATE = A): ни одно из восьми доказательств
не исключается и не переносится в Stage 3; Stage 4 проводится ТОЛЬКО после
Stage 1, Stage 2 и Stage 3; прохождение Stage 4 НЕ включает EXECUTION
автоматически — активация требует отдельного решения владельца с соблюдением
EI-ACT. Отношение к ратифицированному плану: выбор EI-GATE = A (полный набор
восьми живых тестов) сохранён дословно — уточнение CORRECTION A2 переносит
исполнение всех восьми пунктов в выделенный финальный acceptance-этап
(формулировка гейта «Этапа 3» IMPLEMENTATION_ROADMAP §2, помещавшая пункты
1-8 в гейт glue-доставки, уточняется настоящей коррекцией владельца; сам
ратифицированный документ IMPLEMENTATION_ROADMAP.md не изменяется, ни один
выбор EI/OD не переинтерпретируется).

### Stage 1 — H7.4 EXECUTION schema support

**Ратифицированные основания:** EI-1, EI-3, EI-4, EI-5, EI-6, EI-7, EI-9,
EI-11, EI-12 (EXECUTION_LAYER_CONTRACT §2.1–§2.4; OWNER_RATIFICATION_RECORD §2).

**Состав работ (ровно):**
1. Словари: `SOURCE_LAYERS` += `LAYER_EXECUTION` пятым элементом [EI-1];
   `LAYER_RECORD_KINDS[LAYER_EXECUTION]` = РОВНО 11 kind из
   `EXECUTION_RECORD_KINDS` (`virtual_execution/dictionaries.py:44-56`)
   дословно, без переименований [EI-3];
   `LAYER_STRUCTURAL_PROFILE[LAYER_EXECUTION] = STRUCTURAL_PROFILE_SIX_FIELD` [EI-4];
   `LAYER_SOURCE_COMPOSITION[LAYER_EXECUTION] = SOURCE_COMPOSITION_SIX_FIELD` [EI-5];
   `LAYER_DIGEST_COMPOSITION[LAYER_EXECUTION] = DIGEST_COMPOSITION_POSITION_SIX_FIELD` [EI-6];
   `ANCHOR_EXTRACTION` += 11 ключей `(EXECUTION, kind)` с честными None по
   таблице раздела 4 [EI-7].
2. Модель: удаление безусловной fail-closed ветки EXECUTION в
   `AuditRecord.__post_init__` (`model.py:614-618`) — EXECUTION-записи
   проходят общее правило hex64 `record_sha256` (`model.py:619-622`) [EI-9].
3. Ledger: удаление безусловной fail-closed ветки EXECUTION в
   `_validate_observe_layer` (`ledger.py:357-360`) [EI-11]; запрет
   `observe("LEDGER")` (`L352-356`) и общий disabled-layer контроль
   (`L361-364`) сохраняются без изменений.
4. Реестр: `REAL_JOURNAL_CLASS_NAMES` += `"ExecutionJournal": LAYER_EXECUTION`
   (`reconcile.py:47-52`) [EI-12]; разрешение побочного барьера per-record
   проверки согласованности — ТОЛЬКО через OI-1 (раздел 11), с сохранением
   ратифицированного отказа от структурного fallback-атрибуции EXECUTION.
5. **Удаление старого fail-closed запрета — только в рамках будущей
   совместимой политики:** в Stage 1 v1-гейт политики
   (`model.py:320-324`) НЕ трогается. Следствие (проверяемое): после
   Stage 1 ни одна допустимая политика не содержит EXECUTION, поэтому
   `observe("EXECUTION", …)` под v1-политикой остаётся fail-closed через
   общий disabled-layer контроль (`ledger.py:361-364`) и
   `reconcile(<ExecutionJournal>)` под v1-политикой остаётся fail-closed
   (AuditInputError — из per-record проверки согласованности либо из
   доингеста, в обоих случаях ноль побочных эффектов: отклонение происходит
   до первой мутации). Реальная доступность EXECUTION появится
   только с политикой v2 (Stage 2).

**Явно НЕ в Stage 1:** политика v2 (EI-2/EI-10); glue; активация; любые
изменения `virtual_execution/`; любые изменения публичного API.

**Гейт Stage 1 (проверяемый, EXECUTION_LAYER_CONTRACT §4 + IMPLEMENTATION_ROADMAP §2 Этап 1):**
(а) все существующие тесты `audit_ledger/tests` проходят БЕЗ изменения
защищаемого поведения принятых слоёв — исключение составляет ТОЛЬКО
минимальная правка утверждений, фиксирующих v1-placeholder-состояние
EXECUTION, по списку OI-2 (раздел 11) с одобрения владельца;
(б) новые unit-тесты: verbatim-запись EJ КАЖДОГО из 11 kind проходит
`validate_layer_record`; пересчёт `record_sha256` по SOURCE_SIX_FIELD
совпадает с заявленным; expected digest по DIGEST_POSITION_SIX_FIELD
совпадает с `ej.digest()`; `AuditRecord` слоя EXECUTION с hex64
`record_sha256` конструируется [EI-9];
(в) регрессия границы: `observe("EXECUTION", …)` под v1-политикой →
AuditInputError; `AuditOperationPolicy` v1-метки с EXECUTION в
enabled_layers → AuditConfigError; `observe("LEDGER", …)` → AuditInputError;
(г) H7.5 не изменён: SHA-256 всех файлов `virtual_execution/` идентичен
базе; `git diff` по `virtual_execution/` пуст (раздел 8).
Тест уровня observe («observe("EXECUTION") создаёт корректный AuditRecord»)
из Гейта 1 IMPLEMENTATION_ROADMAP §2 исполняем только при наличии политики,
включающей EXECUTION, — он закреплён за Stage 2 (OI-3, конкретное
предложение; не замалчивается).

### Stage 2 — Policy v2

**Ратифицированные основания:** EI-2, EI-10 (OWNER_DECISION_MATRIX §2;
EXECUTION_LAYER_CONTRACT §2.1 строка V1_ENABLED_LAYERS, §2.2 строка
AuditOperationPolicy; IMPLEMENTATION_ROADMAP §2 Этап 2).

**Состав работ (ровно):**
1. Новая константа `V2_ENABLED_LAYERS` рядом с `V1_ENABLED_LAYERS`
   (`dictionaries.py`, состав и порядок — раздел 5) [EI-2].
2. Новый идентификатор версии политики (метка-строка; конкретное
   предложение и проверка совместимости с действующим контрактом —
   OI-4/раздел 5) [EI-2/EI-10].
3. Версионно-осведомлённый гейт в `AuditOperationPolicy.__post_init__`
   (`model.py:320-324`): для метки v2 — требование
   `set(layers) == set(V2_ENABLED_LAYERS)`; для ВСЕХ остальных меток —
   текущее требование `set(layers) == set(V1_ENABLED_LAYERS)` без изменений
   (v1-семантика и сообщение об ошибке сохраняются дословно) [EI-10].
4. `verify_layer_record_sha256` остаётся True; запрет False
   (`model.py:329-333`) сохраняется для ВСЕХ версий политики (roadmap
   Этап 2: «verify_layer_record_sha256 остаётся True (без изменений)»).
5. `audit_config_sha256` — формула не меняется (`model.py:339-351`):
   новая версия получает новый детерминированный хеш за счёт новых входов.
6. Активация ТОЛЬКО на новой chain: смена конфигурации при непустом журнале
   запрещена (OD-14; `ledger.py:156-207` — genesis-привязка
   `audit_policy_version` и проверка совместимости enabled_layers с фактами
   chain); существующие v1-chain продолжают проходить прежнюю проверку
   bit-for-bit (ELI/verify_chain не затрагиваются — EXECUTION_LAYER_CONTRACT §3 п.2).

**Явно НЕ в Stage 2:** включение EXECUTION в эксплуатацию; glue; любые
изменения вне `audit_ledger/`.

**Гейт Stage 2 (проверяемый):**
(а) регрессия v1: вся v1-политическая поверхность проходит как прежде;
смена конфигурации на непустом журнале по-прежнему AuditConfigError
(прецедент `test_I5_config_change_rules`);
(б) v2-политика принимает EXECUTION-записи: observe-уровень — теперь
исполним, включая перенесённый тест Гейта 1 (OI-3): observe("EXECUTION")
создаёт корректный AuditRecord с честными якорями;
(в) несовместимость: v2-политика на непустой v1-chain → AuditConfigError
(genesis); v2-метка с v1-набором слоёв → AuditConfigError; v1-метка с
v2-набором → AuditConfigError (сохранение текущего поведения);
(г) `audit_config_sha256` v2 детерминирован и верифицируется
(повторное конструирование → тот же хеш; несовпадающий provided →
AuditConfigError);
(д) `observe("EXECUTION")` под v1-политикой по-прежнему fail-closed
(регрессия границы EI-11).

### Stage 3 — Owner glue

**Ратифицированные основания:** EI-T1 = D (B+A), EI-T1b = A (in-memory
watermark + replay), EI-T1d = A (порядок доставки внутри одного EJ),
EI-Q1 = A (quarantine glue-канала), EI-Q2 = A (останов доставки + эскалация),
EI-Q3 = C (настраиваемая политика, default fail-closed), EI-Q4 = A
(существующий протокол дедупликации/доингеста/reconcile)
(OWNER_RATIFICATION_RECORD §2-§3; T1_ORDERING_ANALYSIS §4-§6;
FAILURE_AND_RECOVERY_MATRIX; OWNER_DECISION_MATRIX §2).

**Состав работ (ровно):**
1. Отдельный модуль glue ВНЕ `audit_ledger/` и `virtual_execution/`
   (точный путь — OI-5, конкретное предложение в разделе 11);
   никаких взаимных импортов H7.4/H7.5 (они запрещены архитектурой как
   свойство системы — INTEGRATION_ARCHITECTURE §2); glue импортирует оба
   пакета ТОЛЬКО по их публичной поверхности.
2. Единственный источник записей — `ExecutionJournal.all_records()`
   (`virtual_execution/journal.py:110-112`); передача verbatim — никаких
   GLUE-объектов, переупаковок, фильтрации (glue-обязательство №4;
   `ledger.py:414-419` — observe_many требует форму all_records());
   сервисные записи (в т.ч. `recovery_ack`, rid=None) НЕ отфильтровываются.
3. In-memory watermark (последний доставленный `record_index`) — состояние
   glue, по одному на каждый экземпляр EJ; НЕ persistence; после сбоя
   доставки glue повторно читает `all_records()` и повторно доставляет —
   безопасно за счёт дедупа (`ledger.py:456-461`); восстановление после
   перезапуска всего процесса — H7.6, вне фазы (EI-T1b границы,
   OWNER_RATIFICATION_RECORD §3).
4. Доставка суффикса `record_index > watermark` СТРОГО в порядке
   `record_index`, НЕПРЕРЫВНЫМ суффиксом (без пропусков — CORRECTION A.1
   ситуация A': дыра в середине даёт перманентный MISMATCH_DIGEST),
   после каждого события/батча `composition.run` (механизм B);
   порядок chain = порядок доставки (EI-T1d; T1_ORDERING_ANALYSIS §6.3).
5. Периодический `reconcile(ej)` (механизм A): доингест хвоста + полнота +
   digest (`ledger.py:563-683`); периодичность/триггеры — решение
   владельца (OD-8-прецедент; OI-5).
6. Dedup и do-ingest — силами существующих API Ledger'а: повторная доставка
   → no-op (возврат РОВНО ранее записанной AuditRecord); пропущенный
   суффикс закрывается доингестом сверки.
7. Fail-closed и эскалация: EI-Q3=C — настраиваемая политика glue с
   дефолтом fail-closed: при недоступности Ledger'а исполнение не
   продолжается в обход аудита; EI-Q2=A — останов доставки + эскалация;
   EI-Q1=A — карантин glue-канала (перестать доставлять, зафиксировать
   локально, эскалировать); EI-Q4=A — восстановление ТОЛЬКО протоколом
   дедуп/доингест/reconcile, БЕЗ повторных исполнений операций движка
   (`fill_outstanding_orders`/`apply`/`on_reset`/`recover` glue-циклом
   не повторяются — FAILURE_AND_RECOVERY_MATRIX «Замечания» п.4);
   никаких «тихих продолжений» (glue-обязательство №5). Существующие
   fail-closed примитивы H7.5 (`composition.py:1088-1096`: `_halt` →
   `delivery_stopped`; `resume_delivery_after_owner_review()` — явное
   владельческое разрешение) не изменяются и не обходятся; glue не
   выполняет скрытый автоповтор run() после halt.

**Явно НЕ в Stage 3:** активация (EI-ACT не выполнен — после Stage 3
интеграция ещё НЕ включена в эксплуатацию, IMPLEMENTATION_ROADMAP §2 Этап 3);
persistence/файловое хранение; любые изменения обоих пакетов; буферизация
доставки (EI-Q2=B отклонён ратификацией).

**Гейт Stage 3 (проверяемый; CORRECTION A2):** СОБСТВЕННЫЕ локальные
unit/integration-тесты glue (протокол раздела 6: watermark-семантика,
непрерывный суффикс/дыра/порядок, идемпотентность/дедуп, дефекты
хеша/структуры, недоступность Ledger, fail-closed/эскалация/карантин),
включая негативные сценарии — воспроизведение негативов №2/№3/№4 матрицы
сбоев (IMPLEMENTATION_ROADMAP §2 Этап 3). Эти локальные проверки — НЕ
EI-GATE: они НЕ объявляются полным EI-GATE и НЕ подменяют Stage 4.
ВСЕ восемь доказательств EI-GATE (GATE9_TO_INTEGRATION_GAP §3, пункты 1-8 —
полный набор, EI-GATE = A) выполняются ТОЛЬКО в Stage 4; матрица
доказательств — раздел 7 настоящей спецификации.

### Stage 4 — Acceptance и разрешение будущей активации

**Ратифицированные основания:** EI-GATE = A (полный набор из восьми
доказательств), EI-ACT = A (только будущая поэтапная активация после
отдельного ТЗ и acceptance gate; выбор EI-ACT НЕ разрешает включение
EXECUTION сейчас — OWNER_RATIFICATION_RECORD §2 «Важно», §4 п.8-9;
IMPLEMENTATION_ROADMAP §2 Этапы 4-5).

**Состав работ (ровно):**
1. ВСЕ восемь доказательств EI-GATE (GATE9_TO_INTEGRATION_GAP §3, пункты
   1-8 — полный набор, EI-GATE = A) выполняются как финальная acceptance-
   процедура (раздел 7) — ТОЛЬКО здесь и ТОЛЬКО после успешных тестов
   Stage 1, Stage 2 и Stage 3 и отдельного решения владельца; ни одно из
   восьми доказательств не исключается и не переносится в Stage 3;
   локальные unit/integration-тесты Stage 3 (гейт Stage 3) доказательную
   силу acceptance EI-GATE не имеют и его не подменяют (CORRECTION A2).
2. Новая chain создаётся с политикой v2 (EI-10; OD-14 запрещает
   использование существующей непустой v1-chain).
3. EXECUTION не активируется автоматически после прохождения тестов:
   положительный acceptance — это ОСНОВАНИЕ для отдельного решения
   владельца о включении (EI-ACT), а не само включение; эксплуатационный
   мониторинг reconcile-статусов EXECUTION = RECONCILED и отсутствие
   непреднамеренных инцидентов за согласованный владельцем период —
   гейт Этапа 4 IMPLEMENTATION_ROADMAP §2.
4. Все результаты — реальные прогоны на Python 3.11.6; результаты
   фиксируются отчётом acceptance; ни один статус не объявляется без
   реального выполнения.

---

## 3. Точная карта файлов (ТЗ §4.3)

Легенда: строки кода — по базе `cedc76a0` (совпадают с цитатами
ратифицированного пакета; EXECUTION_LAYER_CONTRACT §2 — ратифицированный
реестр «15 точек касания»). «Тесты-защита» — существующие тесты, защищающие
неизменность окружающих контрактов, плюс обязательные новые тесты этапа.
Имена новых тестовых файлов — конкретные предложения (владелец может
переименовать при выдаче ТЗ этапа; число и содержание тестов фиксируются
ТЗ этапа, не этой спецификацией).

### 3.1 Stage 1 — точки изменения

| № | Файл | Точка изменения (что именно) | Почему требуется | EI-ID | Что должно остаться неизменным | Тесты-защита |
|---|---|---|---|---|---|---|
| 1 | `audit_ledger/dictionaries.py` | `SOURCE_LAYERS` (L53-58): добавить `LAYER_EXECUTION` 5-м элементом. Следствие: `is_source_layer("EXECUTION")` → True | без этого слой не источник; EXECUTION навсегда fail-closed (EI-1=B несовместим с приёмкой H7.5 по DOWNSTREAM §4 п.2) | **EI-1** | `AUDIT_LAYERS` (L41-48 — EXECUTION уже там), `V1_ENABLED_LAYERS` (L163-169), все LEDGER_* константы, `RECONCILE_SCOPE/EVIDENCE_FIELDS` (L356-394), `ledger_operation_id` (L419-431) | `test_A1_closed_dictionaries_exact_values` (правка утверждения — OI-2), `test_I1_public_api_signatures`, `test_group_g_boundaries_ast` |
| 2 | `audit_ledger/dictionaries.py` | `LAYER_RECORD_KINDS[LAYER_EXECUTION]` (L214: `()`): заполнить РОВНО 11 kind из `EXECUTION_RECORD_KINDS` (`virtual_execution/dictionaries.py:44-56`) дословно | без этого легальная запись EJ → AuditInputError «kind вне закрытого набора» (`model.py:443-446`); расхождение kind-наборов H7.4/H7.5 недопустимо | **EI-3** | kind-наборы 4 принятых слоёв (L174-207) и LEDGER (L76-82) — ни один не удаляется и не переозначивается; комментарий N-20 | `test_A2_per_layer_kinds_mirror_accepted_journals` (правка утверждения L104 — OI-2), `test_A1`, `test_group_b_journal` (union-гейт — следствие EI-3, `audit_ledger/journal.py:95-103`, код не меняется) |
| 3 | `audit_ledger/dictionaries.py` | `LAYER_STRUCTURAL_PROFILE` (L309-314): добавить `LAYER_EXECUTION: STRUCTURAL_PROFILE_SIX_FIELD` | без записи → KeyError в `validate_layer_record` (`model.py:447`); состав записи EJ == `SIX_FIELD_REQUIRED_FIELDS` (`model.py:388-391` == `journal.py:92-103`) доказан (IDENTITY §2, §3.вопрос1) | **EI-4** | профили 4 принятых слоёв (L310-313); сами константы профилей (L306-307); `validate_layer_record` — БЕЗ изменений кода (следствие EI-4: проверки source/event_time общие для SIX_FIELD, `model.py:456-467`) | новые per-kind тесты Stage 1 (раздел 4); `test_A1` |
| 4 | `audit_ledger/dictionaries.py` | `LAYER_SOURCE_COMPOSITION` (L327-332): добавить `LAYER_EXECUTION: SOURCE_COMPOSITION_SIX_FIELD` | неверная композиция → ложные LAYER_RECORD_SHA_MISMATCH на валидных записях; композиция EJ дословно совпадает (`identity.py:69-76` == `model.py:485-493`) | **EI-5** | композиции 4 принятых слоёв (L328-331); `recompute_source_record_sha256` — БЕЗ изменений кода (следствие EI-5) | новые per-kind тесты (пересчёт == record_sha256); `test_group_a_identity_chain` (P-ID-инварианты) |
| 5 | `audit_ledger/dictionaries.py` | `LAYER_DIGEST_COMPOSITION` (L344-349): добавить `LAYER_EXECUTION: DIGEST_COMPOSITION_POSITION_SIX_FIELD` | неверная композиция → ложные MISMATCH_DIGEST; digest EJ дословно совпадает (`journal.py:144-148` == `reconcile.py:74-81`) | **EI-6** | композиции 4 принятых слоёв (L345-348); `record_identity_for_digest`/`expected_layer_digest` (`reconcile.py:55-91`) — БЕЗ изменений кода (следствие EI-6) | новые per-kind тесты (expected digest == `ej.digest()`); `test_group_b_reconcile` |
| 6 | `audit_ledger/dictionaries.py` | `ANCHOR_EXTRACTION` (L249-296): добавить 11 ключей `(LAYER_EXECUTION, kind)` — таблица значений раздела 4 (10 × форма «все None»; `order_not_created` — извлечение верхнеуровневых ключей `decision_sha256`/`event_id`/`stream_epoch`) | без записи → KeyError в `extract_anchors` (`model.py:513`) на КАЖДОЙ записи EXECUTION; честный None — инвариант None ≠ 0 (`model.py:509-511`) | **EI-7** | 27 существующих per-(layer,kind) записей (L252-295); типовые формы `_ANCHOR_*` (L223-247); nested-path extraction НЕ вводится (EI-8 = B, отложено) | новые per-kind тесты якорей (честные None; типы hex64/str/int); `test_A1` |
| 7 | `audit_ledger/model.py` | `AuditRecord.__post_init__` (L614-618): удалить безусловную ветку «слой EXECUTION не конструируется» → EXECUTION-записи уходят в общий `elif not is_hex64(record_sha256)` (L619-622) | без снятия AuditRecord слоя EXECUTION не конструируется вовсе; EI-1/EI-11 несовместимы с сохранением ветки | **EI-9** | v1-гейт политики (L320-324 — НЕ трогается до Stage 2); запрет verify=False (L329-333); нормализация enabled_layers (L334-338); `audit_config_sha256` (L339-351); P-ID/`compute_audit_sha256` (L60-83); LEDGER-ветка record_sha256==None (L608-613); остальные проверки AuditRecord (L623+) | `test_A19_audit_record_field_validation_fail_closed` (правка кейса L484 — OI-2), `test_I3_frozen_models`, `test_I7_no_partial_changes_on_errors` |
| 8 | `audit_ledger/ledger.py` | `_validate_observe_layer` (L357-360): удалить безусловную ветку EXECUTION; общий disabled-layer контроль (L361-364) сохраняется | без снятия ингест невозможен; активация контролируется политикой EI-2/EI-10, а не «одной строкой» | **EI-11** | запрет observe("LEDGER") (L352-356, AL-TF-10); unknown-layer проверка (L347-351); disabled-layer проверка (L361-364); observe/observe_many (L385-427); дедуп (L456-461); LEDGER-операции (L493-534); reconcile (L563-683); audit_summary (L915+); verify_chain (L967+); genesis (L145-154); OD-14-привязка (L156-207); recover (L211-218) | `test_E2_execution_layer_fail_closed` (проходит БЕЗ правок: observe("EXECUTION") под v1-политикой отклоняется disabled-layer контролем), `test_E3_disabled_layer_error_not_silent`, `test_G10_observe_ledger_forbidden`, `test_I1`, `test_group_c_idempotency` (дедуп), `test_group_b_reconcile` |
| 9 | `audit_ledger/reconcile.py` | `REAL_JOURNAL_CLASS_NAMES` (L47-52): добавить `"ExecutionJournal": LAYER_EXECUTION` | без записи reconcile(EXECUTION-журнал) неатрибутируем → AuditInputError (`reconcile.py:156-162`); структурная классификация по записям НЕ надёжна для части kind — ратифицирован явный отказ от fallback для EXECUTION | **EI-12** | структурный fallback `_classify_record`/`infer_source_layer` fallback-путь (L94-117, L156-177) — атрибуция EXECUTION по записям по-прежнему ЗАПРЕЩЕНА (ратифицированный отказ сохраняется дословно); `record_identity_for_digest` (L55-81); `expected_layer_digest` (L84-91) | `test_group_b_reconcile` (атрибуция по имени класса, негативы неатрибутируемых источников — L401/L503-контексты), новый негатив: источник, НЕ названный `ExecutionJournal`, с EXECUTION-kind-записями — неатрибутируем (fail-closed) |
| 10 | `audit_ledger/reconcile.py` | Побочный барьер per-record проверки согласованности в registry-пути `infer_source_layer` (L147-154): каждая запись источника, атрибутируемого по имени класса, обязана классифицироваться `_classify_record` (L94-117), который знает ТОЛЬКО kind-наборы DECISION_STREAM/POSITION/SIGNAL/RISK → для EXECUTION-записей возвращает None → AuditInputError (`L150-154`) на КАЖДОЙ записи. Разрешение — ТОЛЬКО через OI-1 (вариант A/B в разделе 11); выбор варианта — владелец в ТЗ Stage 1 | EI-12 как «включение одной строки» НЕ делает reconcile(ej) работоспособным: per-record проверка согласованности — отдельный кодовый путь, НЕ перечисленный в ратифицированном реестре 15 точек касания (недостающий параметр — зафиксирован, не «угадывается») | **OI-1** (исполнение EI-12) | ратифицированный отказ от структурной атрибуции EXECUTION вне реестра имён; `infer_source_layer` для 4 принятых слоёв — поведение побитово неизменно; атрибуция EXECUTION — РОВНО по имени класса | новые тесты Stage 1: reconcile(ej) под v2-политикой (Stage 2+) → RECONCILED; негатив EI-12 (fallback не принимает EXECUTION); `test_group_b_reconcile` (регрессия 4 слоёв) |
| 11 | `audit_ledger/journal.py` | **Код НЕ меняется.** Union kind-гейт `AuditJournal.append` (L95-103) расширяется АВТОМАТИЧЕСКИ после EI-3 (объединение `LAYER_RECORD_KINDS` по `AUDIT_LAYERS`) | следствие EI-3; факт фиксируется: union растёт на 11 значений, прежние kind остаются в наборе | следствие EI-3 | append-only (L12-14); форма записи AuditJournal (L45-62); record_sha256 с P-ID (L90-91,135-136); digest (L170-176); verify_* | `test_group_b_journal` |
| 12 | `audit_ledger/__init__.py` | **Код НЕ меняется.** Новых имён экспорта не требуется: все новые значения — внутри уже экспортируемых констант (`SOURCE_LAYERS`, `LAYER_RECORD_KINDS`, `ANCHOR_EXTRACTION`, `LAYER_EXECUTION` уже в `__all__`, L152-220) | EI-API; EXECUTION_LAYER_CONTRACT §2.5 | — | `__all__` (без добавлений); сигнатуры всех публичных классов/методов | `test_I1_public_api_signatures`, `test_group_i_public_api` |
| 13 | `virtual_execution/**` | **НЕ изменяется ВОВСЕ.** EJ уже несёт все контрактные поля; композиции H7.5 (`identity.py:36-76`) не знают H7.4 (ED-19, `virtual_execution/__init__.py:17-27`) | EI-API; инвариант интеграции «H7.5 не меняется вовсе» (EXECUTION_LAYER_CONTRACT §4 п.6) | — | весь пакет, бит-в-бит | SHA-256-манифест базы + `virtual_execution/tests` (21 файл) проходят без изменений |

Итого точек изменения кода Stage 1: 6 словарных значений (№1-6), 2 снятые
fail-closed ветки (№7-8), реестр имён (№9) + разрешение побочного барьера
(OI-1, №10) = 9 изменяемых файлов-точек в 4 файлах; union kind-гейт —
следствие без правки кода; публичный API и H7.5 — без изменений.

### 3.2 Stage 2 — точки изменения

| № | Файл | Точка изменения | Почему требуется | EI-ID | Что должно остаться неизменным | Тесты-защита |
|---|---|---|---|---|---|---|
| 1 | `audit_ledger/dictionaries.py` | Добавить `V2_ENABLED_LAYERS` рядом с `V1_ENABLED_LAYERS` (L163-169): РОВНО явное определение `(LAYER_DECISION_STREAM, LAYER_SIGNAL, LAYER_RISK, LAYER_POSITION, LAYER_EXECUTION, LAYER_LEDGER)` — канонический порядок `AUDIT_LAYERS` (L41-48) с включённым EXECUTION; НЕ как `V1_ENABLED_LAYERS + (LAYER_EXECUTION,)` (конкатенация даёт порядок `(…, POSITION, LEDGER, EXECUTION)`, противоречащий `AUDIT_LAYERS` — устранено CORRECTION A1); новый алгоритм нормализации не вводится | без константы v2-набор не фиксируем закрыто (N-20); нормализация enabled_layers (`model.py:334-338`) приводит вход к каноническому порядку автоматически | **EI-2** | `V1_ENABLED_LAYERS` — дословно; порядок `AUDIT_LAYERS`; константа НЕ добавляется в `__all__` (ратифицировано: «новых имён экспорта не требуется» — EXECUTION_LAYER_CONTRACT §2.5; доступ через `audit_ledger.dictionaries`) | `test_A1` (v1-константа без изменений), новые тесты v2 (раздел 5) |
| 2 | `audit_ledger/dictionaries.py` (или `model.py` — место фиксирует владелец в ТЗ Stage 2; предложение — рядом с `V2_ENABLED_LAYERS`) | Константа метки версии v2 (значение — OI-4; предложение `"ap_v2_execution"`) | гейт политики должен однозначно различать v1/v2; значение метки — решение владельца, совместимость с контрактом проверена (раздел 5) | **EI-2/EI-10** | контракт метки: произвольная непустая строка (`model.py:298-302`); метка участвует в `audit_config_sha256` (L339-351) и genesis (`ledger.py:145-154`) | новые тесты v2 (детерминизм хеша; несовместимость меток) |
| 3 | `audit_ledger/model.py` | `AuditOperationPolicy.__post_init__` (L320-324): гейт становится версионно-осведомлённым — метка v2 → требовать РОВНО `V2_ENABLED_LAYERS`; ВСЕ остальные метки → текущее требование РОВНО `V1_ENABLED_LAYERS` (текст ошибки v1 сохраняется) | текущий гейт безусловен и отвергнет ЛЮБОЙ набор вне v1-константы — без правки ни одна v2-политика не сконструируется; правка минимальна и сохраняет v1-семантику дословно | **EI-10** | состав `POLICY_FIELDS`/`from_mapping`/`as_dict` (L353-379 — форма Mapping не меняется: EI-API); запрет verify=False (L329-333) для ВСЕХ версий; нормализация (L334-338); формула `audit_config_sha256` (L339-351) | `test_A8_policy_invalid_config_fail_closed` (проходит БЕЗ правок: v1-метка + EXECUTION → AuditConfigError сохраняется), `test_I5_config_change_rules`, `test_I1`, новые тесты v2 (раздел 5) |
| 4 | `audit_ledger/ledger.py` | **Код НЕ меняется.** OD-14-привязка (L156-207) уже отклоняет v2-политику на непустой v1-chain через genesis-несовпадение (L187-194: `audit_policy_version` привязан genesis) и проверяет совместимость enabled_layers с фактами chain (L195-207) | механика изоляции v1/v2 уже существует; достаточно тестов | EI-10/OD-14 | всё | `test_I5` + новые негативные тесты несовместимости (раздел 5) |
| 5 | `audit_ledger/tests` | Новые тесты v2 (файл-предложение: `test_group_k_policy_v2.py`) | гейт Stage 2 | EI-2/EI-10 | — | — |

### 3.3 Stage 3 — точки изменения

| № | Файл | Точка изменения | Почему требуется | EI-ID | Что должно остаться неизменным | Тесты-защита |
|---|---|---|---|---|---|---|
| 1 | НОВЫЙ модуль glue вне обоих пакетов — путь OI-5 (предложение: `execution_audit_glue.py` в корне репозитория) | Весь протокол раздела 6: watermark, суффикс-доставка, reconcile, fail-closed/эскалация | единственное место встречи H7.4/H7.5; импорт-изоляция — свойство принятой системы; glue-обязательства №1-№5 (INTEGRATION_ARCHITECTURE §3) | EI-T1=D, EI-T1b=A, EI-T1d=A, EI-Q1/Q2/Q3/Q4 | `audit_ledger/**` и `virtual_execution/**` — НОЛЬ изменений (любое требование правки = BLOCKED-отчёт); glue не импортирует приватные модули обоих пакетов | новые glue-тесты (раздел 6, 8); `test_group_g_boundaries_ast` обоих пакетов (изоляция ядер не затрагивается — glue вне пакетов) |
| 2 | Новые тесты glue (путь OI-5, предложение: каталог тестов glue по конвенциям репозитория) | СОБСТВЕННЫЕ локальные unit/integration-тесты протокола: идемпотентность, суффикс/дыра/порядок, дефекты хеша/структуры, недоступность Ledger, watermark-семантика; включая негативные сценарии (негативы №2/№3/№4 матрицы сбоев); НЕ EI-GATE и не его замена — восемь доказательств EI-GATE закреплены за Stage 4 (CORRECTION A2) | гейт Stage 3 (локальные проверки) | EI-T1/EI-T1b/EI-T1d/EI-Q1/EI-Q2/EI-Q3/EI-Q4 | оба пакета — без изменений | — |

### 3.4 Stage 4 — точки изменения

| № | Файл | Точка изменения | Почему требуется | EI-ID | Что должно остаться неизменным | Тесты-защита |
|---|---|---|---|---|---|---|
| 1 | Новый пакет acceptance-тестов (только тесты, БЕЗ производственного кода; путь фиксирует владелец в ТЗ Stage 4) | 8 доказательств раздела 7 как исполняемые тесты | EI-GATE = A: «каждый пункт — живой тест будущей реализации» (GATE9_TO_INTEGRATION_GAP §3) | EI-GATE | оба пакета — НОЛЬ изменений; конфигурация — только новая chain с политикой v2 | все предыдущие этапы + сами acceptance-тесты |
| 2 | Отчёт acceptance (документ; путь и форма — ТЗ Stage 4) | фактические результаты, статусы PASS/FAIL, дата, среда | запрет выдуманных результатов; EI-ACT — отдельное решение владельца на основании отчёта | EI-ACT | — | — |

### 3.5 Сводный реестр «неизменно» (все этапы)

- `audit_ledger/`: формулы P-ID/`compute_audit_sha256` (`model.py:60-83`),
  композиции источников (`model.py:471-501` после Stage 1 — код не меняется),
  digest источников (`reconcile.py:55-91`), genesis (`ledger.py:145-154`),
  `ledger_operation_id` (`dictionaries.py:419-431`), дедуп (`ledger.py:456-461`),
  LEDGER-операции и их идемпотентность (`ledger.py:493-534`; OD-15),
  reconcile-последовательность «доингест → count → digest» (`ledger.py:563-683`),
  verify_chain (`ledger.py:967+`), checkpoint, recover (`ledger.py:211-218`),
  audit_summary (`ledger.py:915+`), ошибки (`audit_ledger/errors.py:10-33` —
  новые классы вверх по стеку не вводятся);
- `virtual_execution/` — весь пакет бит-в-бит;
- публичные поверхности и сигнатуры обоих пакетов (EI-API);
- принятые слои H7.0/H7.1/H7.2.5/H7.3.1 и их identity/digest-контракты
  (EXECUTION_LAYER_CONTRACT §4 — доказательство: все расширения — ДОБАВЛЕНИЯ
  в per-layer отображения, индексированные именем слоя);
- H7.4 audit_ledger — документация DATA_CONTRACTS/AUDIT_RECORD_MODEL/
  HASH_CHAIN/PUBLIC_API (ратифицированные документы не изменяются);
- исходная owner decision matrix H7.4 (OD-1…OD-16) — не переоткрывается
  (EI-PRE-2).

---

## 4. Контракт 11 ExecutionJournal kinds (ТЗ §4.4)

Источник истины по payload/якорям — ратифицированный
EXECUTION_RECORD_MAPPING.md (§1-§4, SHA-верифицирован в манифесте пакета);
его таблица ниже воспроизводится как НОРМАТИВНАЯ для реализации.
**Ни один kind не придуман и не переименован**: РОВНО тот же список дословно
переиспользуется в `LAYER_RECORD_KINDS[EXECUTION]` (EI-3) из
`EXECUTION_RECORD_KINDS` (`virtual_execution/dictionaries.py:44-56`).

### 4.1 Общие свойства всех 11 kind (без исключений)

| Свойство | Значение (доказано ратифицированным пакетом, перепроверено по коду) |
|---|---|
| Структурный профиль записи | **SIX_FIELD** — каждая запись EJ несёт РОВНО 8 полей `SIX_FIELD_REQUIRED_FIELDS` = `{record_index, kind, source, runtime_instance_id, event_time, payload, record_sha256, processing_timestamp}` (`model.py:388-391` == фактический состав append, `virtual_execution/journal.py:92-103`) |
| Источник identity (`record_sha256`) | `canonical_sha256({record_index, kind, source, runtime_instance_id, event_time, payload})` — payload VERBATIM; `RECORD_IDENTITY_FIELDS` (`virtual_execution/identity.py:69-76`), `record_sha256_of` (`identity.py:142-144`), применение — `journal.py:92-100` |
| Digest-композиция элемента | 6-полевая форма БЕЗ `record_sha256` и БЕЗ `processing_timestamp` (`identity.py:128-139`) == `DIGEST_POSITION_SIX_FIELD` (`reconcile.py:74-81`) |
| Digest последовательности | `canonical_sha256(список identity-форм)` в порядке `record_index` (`journal.py:144-148`) == `expected_layer_digest` по порядку chain (`reconcile.py:84-91`); при доставке в record_index-порядке — bit-for-bit |
| Канонизация | принятая база H.2 `validators.canonical` — ОДИН канонизатор, пере-реализаций нет (AL-10) |
| `processing_timestamp` | вне ВСЕХ identity-форм (V-9=B); поле записи существует; None допустим; метку ставит владелец (`ledger.py:367-373`) |
| `event_time` | None допустим для любого kind (V-9=B; `journal.py:74-79`; валидация допускает None — `model.py:462-467`) |
| `runtime_instance_id` | непустая строка; **None — ТОЛЬКО у `recovery_ack`** (сервисная запись без экземпляра, `journal.py:71-76`; EXECUTION_RECORD_MAPPING §1); валидация Ledger — None-семантика verbatim (`model.py:410-415`) |
| `source` | РОВНО `"EXECUTION"` (`EXECUTION_JOURNAL_SOURCES`, `virtual_execution/dictionaries.py:58`) |
| Внутренние хеши H7.5 | `order_sha256`/`fill_sha256`/`execution_price_sha256`/`transition_sha256` — зона H7.5 (PD-19); Ledger НЕ пересчитывает и не владеет ими — потребляет РЕЗУЛЬТАТЫ verbatim (DOWNSTREAM §1:64-68; IDENTITY §3.вопрос4) |
| Требования verbatim | glue доставляет ТОЛЬКО элементы `all_records()` без переупаковки/фильтрации/декора; Ledger пересчитывает `record_sha256` по доставленному payload VERBATIM (`model.py:471-501`) и при несовпадении фиксирует `ledger_integrity_violation` БЕЗ попадания записи в chain (`ledger.py:436-455`); `observe_many` требует форму all_records() (`ledger.py:414-419`) |
| Вложенные якоря | nested-path extraction НЕ вводится: **EI-8 = B, отложено** (OWNER_RATIFICATION_RECORD §4 п.6); DC-8-якоря (`order_sha256`/`fill_sha256`/`transition_sha256`) сохраняются в chain verbatim ВНУТРИ payload — никакой потери якорей нет; вопрос лишь в плоских колонках AuditRecord (EXECUTION_RECORD_MAPPING §3) |

### 4.2 Таблица 11 kind (нормативная; якорные колонки — значения таблицы
`ANCHOR_EXTRACTION` для `(EXECUTION, kind)`, EI-7: только payload-ключи
ВЕРХНЕГО уровня, `extract_anchors` `model.py:504-536`; «None» = честный None)

| Kind | Фактический payload (сборщик, ратифицированная таблица EXECUTION_RECORD_MAPPING §1) | rid | Категория | `decision_sha256` | `event_id` | `stream_epoch` | Допустимые None (сверх общих) | Тест ingestion+reconcile (обязательный минимум) |
|---|---|---|---|---|---|---|---|---|
| `order_created` | `{order: <21 поле: 19 ORDER_IDENTITY_FIELDS + state + order_sha256>, position_snapshot: <10 полей>}` | да | изменение состояния (PENDING создан; append-before-state) | None (влож.: `order.decision_sha256`) | None (влож.: `order.event_id`) | None | — | S1: validate/recompute/digest; S2: observe+якоря; S3: reconcile RECONCILED |
| `fill_created` | `{fill: <9 полей>, execution_price: <15 полей>, recovery_inputs: {signal, verdict, execution_price}, position_snapshot: <10>, before_advance: true, window_confirmed: [epoch, state_version]}` | да | изменение состояния (PENDING→FILLED; обязательство vpm.apply у glue) | None (влож.: `fill.decision_sha256`) | None (влож.: `execution_price.event_id`) | None | — | как выше |
| `fill_applied` | `{fill_sha256, order_sha256, transition_binding: <10 полей: applied_watermark, decision_sha256, execution_price_sha256, position_id, signal_sha256, state_version_after, stream_epoch, transition_kind, transition_sha256, verdict_sha256>}`; recovery-вариант дополнительно `{recovery: true, classification, k2a}` | да | изменение состояния (FILLED→APPLIED; EXG-3) | None (влож.: `transition_binding.decision_sha256`) | None | None | top-level `order_sha256`/`fill_sha256` присутствуют, но НЕ являются якорными ключами (EI-8=B) | как выше; дополнительно негатив: missing/tampered `transition_binding` — дефекты ловятся ВНУТРИ H7.5 (EXG-гейты), Ledger фиксирует только факт доставки |
| `order_cancelled` | `{order_sha256, cancellation_reason ∈ CANCELLATION_REASONS, state: "CANCELLED", reset_anchors: {stream_epoch_after, state_version_after, trigger, event_id, sequence_number}}` | да | изменение состояния / отказ; RESET-связан при reason=RESET | None | None (влож.: `reset_anchors.event_id` — только для RESET) | None | — | как выше; RESET-вариант — сквозняк EI-GATE п.5 |
| `reset_cancelled` | `{runtime_instance_id, stream_epoch_after, state_version_after, trigger, cancelled_orders: [order_sha256…], voided_fills: [fill_sha256…], applied_fills_recovery: [fill_sha256…], digest: <digest_for(rid) EJ>}` | да | RESET-запись (сводная DC-2(а)) | None | None (ключ `stream_epoch_after` ≠ контрактный якорный ключ `stream_epoch`) | None | — | как выше; входит в RESET-сквозняк EI-GATE п.5 |
| `recovery_ack` | `{recovery_status ∈ {RECOVERED_EMPTY, RECOVERED}, replayed_records, orders, fills, blocked_rids: […], note}` | **None** | audit-only маркер replay (ED-11) | None | None | None | rid=None → попадает в `count_without_instance` audit_summary; `digest_for(rid)` его НЕ покрывает; `ej.digest()` покрывает (все записи) | как выше + проверка `audit_summary()["count_without_instance"]`; входит в Recovery-сквозняк EI-GATE п.6 |
| `order_not_created` | стандарт: `{reason ∈ EXECUTION_REASON_CODES, decision_sha256, signal_sha256, position_snapshot: <10>, detail}`; risk-фаза: `{reason ∈ POSITION_VIEW_REASONS, decision_sha256, signal_sha256, stream_epoch, state_version_after, event_id, sequence_number, stage, detail}` | да | отказ/блокировка (audit-only) | **`"decision_sha256"`** — ОБА варианта | **`"event_id"`** (risk-вариант; стандарт — честный None через `.get()`) | **`"stream_epoch"`** (risk-вариант; стандарт — честный None) | отсутствие ключа в конкретном варианте → None (инвариант None ≠ 0); типы валидируются (`model.py:517-535`) | как выше; ОБА варианта payload тестируются отдельно |
| `fill_voided` | `{fill_sha256, order_sha256, reason: "VERIFIED_NON_APPLICATION", evidence: <джоинт-доказательства>, classification, note: "ордер заморожен FILLED (LIFECYCLE §1.3; ED-3)"}` | да | отказ (Outcome 2 трёх-исходного протокола; CREATED→VOIDED) | None (контекстно в evidence) | None | None | — | как выше |
| `execution_blocked` | `{runtime_instance_id, reason, anchors: <контекстный Mapping>}` | да | отказ/блокировка (fail-closed; карантин экземпляра INV-20) | None (контекстно в `anchors`) | None | None | содержимое `anchors` контекстное и НЕ является якорным ключом | как выше |
| `execution_protocol_violation` | `{reason: "PROTOCOL_VIOLATION", operation, detail: <Mapping>}` | да | отказ/блокировка (audit-only; нарушение протокола glue/движка) | None (контекстно в `detail`) | None | None | — | как выше |
| `execution_evaluation_error` | `{stage, detail: <Mapping>}` | да | отказ/блокировка (audit-only; дефект сборки/ошибка provider'а, ED-8/U-5) | None (контекстно) | None | None | — | как выше |

Итог для `ANCHOR_EXTRACTION` [EI-7]: 10 ключей со значением-формой «все три
якоря → None» и 1 ключ (`(EXECUTION, "order_not_created")`) с извлечением
`decision_sha256`/`event_id`/`stream_epoch` по верхнеуровневым ключам.
Основание выбора РОВНО этих ключей — ратифицированная таблица
EXECUTION_RECORD_MAPPING §1 («decision_sha256 верхний уровень — ОБА
варианта»; «event_id верхнего уровня — только risk-вариант») и инвариант
честного None: отсутствующий ключ → `.get()` → None без подмены (`model.py:516/522/529`).

### 4.3 Вариантность payload внутри kind (N-20-совместимо)

Новые kind НЕ создаются для вариантов (EXECUTION_RECORD_MAPPING §4):
`fill_applied` (норма/`recovery: true`), `order_not_created`
(стандарт/risk-фаза), `order_cancelled` (RESET/штатные причины). Для
`LAYER_RECORD_KINDS` влияния нет (11 kind остаются 11); будущий анализ chain
учитывает вариант ПО ПОЛЯМ payload, не по kind. Каждый вариант payload
покрывается отдельным тестовым кейсом раздела 4.2.

### 4.4 Требования к тестам «ingestion + reconcile» (обязательный минимум)

Для КАЖДОГО из 11 kind один сквозной тест (или параметризованный кейс) с
реальными записями — payload'ы берутся ТОЛЬКО из реальных прогонов движка
(composition/engine через публичный API) или из зафиксированных verbatim
дампов таких прогонов; рукописные «похожие» payload'ы запрещены
(«не подменять реальные интеграционные тесты тестами заглушек»):
1. Stage 1: `validate_layer_record("EXECUTION", rec)` проходит;
   `recompute_source_record_sha256("EXECUTION", rec) == rec["record_sha256"]`;
   для полного журнала `expected_layer_digest("EXECUTION", payloads) ==
   ej.digest()`.
2. Stage 2: `observe("EXECUTION", rec)` под v2-политикой создаёт корректный
   AuditRecord (layer=EXECUTION, kind=rec.kind, record_sha256=recomputed,
   якоря по таблице 4.2, честные None).
3. Stage 3 (локальная проверка glue; CORRECTION A2: НЕ EI-GATE и не его
   замена — все восемь доказательств EI-GATE выполняются ТОЛЬКО в Stage 4):
   `reconcile(ej)` → RECONCILED (observed_count == source_count,
   digest совпал) на журнале, содержащем данный kind; повтор → no-op.
4. `recovery_ack` — дополнительно п.4.2 (count_without_instance).
5. Негативы (общие, не per-kind): неизвестный kind → AuditInputError
   ноль эффектов; дефект хеша → инцидент + AuditEvaluationError, записи в
   chain нет (см. раздел 6, кейсы 5/6).

---

## 5. Политика v1/v2 (ТЗ §4.5)

### 5.1 Точная граница v1/v2

| Параметр | v1 (сегодня, без изменений) | v2 (Stage 2) |
|---|---|---|
| Метка `audit_policy_version` | произвольная непустая строка владельца (например `"ap_v1_demo"`); валидация — `model.py:298-302` | РОВНО одна зарезервированная метка v2 — OI-4, конкретное предложение **`"ap_v2_execution"`** (раздел 11; совместимость с контрактом проверена в 5.6) |
| `enabled_layers` | РОВНО `V1_ENABLED_LAYERS` = `(DECISION_STREAM, SIGNAL, RISK, POSITION, LEDGER)` (`dictionaries.py:163-169`); гейт `set(layers) == set(V1_ENABLED_LAYERS)` (`model.py:320-324`) | РОВНО `V2_ENABLED_LAYERS` = `(LAYER_DECISION_STREAM, LAYER_SIGNAL, LAYER_RISK, LAYER_POSITION, LAYER_EXECUTION, LAYER_LEDGER)` — ЯВНОЕ определение кортежем реальных констант `dictionaries.py`; значения `("DECISION_STREAM", "SIGNAL", "RISK", "POSITION", "EXECUTION", "LEDGER")`; порядок == канонический порядок `AUDIT_LAYERS` (L41-48) с включённым EXECUTION; НЕ конкатенация `V1_ENABLED_LAYERS + (LAYER_EXECUTION,)` (CORRECTION A1 — примечание под таблицей); гейт: метка v2 → `set(layers) == set(V2_ENABLED_LAYERS)`; ЛЮБАЯ иная метка → прежний v1-гейт |
| `verify_layer_record_sha256` | True; False запрещён (`model.py:329-333`) | True; запрет False СОХРАНЯЕТСЯ для v2 (roadmap Этап 2: «остаётся True (без изменений)») |
| `audit_config_sha256` | `canonical_sha256({audit_policy_version, enabled_layers, verify_layer_record_sha256})` (`model.py:339-351`) | ТА ЖЕ формула; новый детерминированный хеш за счёт новых входов |
| Genesis | `canonical_sha256({genesis, run_identity_sha256, audit_policy_version})` (`ledger.py:145-154`) | ТА ЖЕ формула; метка v2 ⇒ РАЗНЫЙ genesis ⇒ механическая невозможность смешения v2-политики с v1-chain |
| Chain | существующие v1-chain продолжают проходить прежнюю проверку bit-for-bit (verify_chain/ELI не затрагиваются) | ТОЛЬКО новая chain (OD-14; EI-10) |
| observe("EXECUTION") | fail-closed (AuditInputError через disabled-layer контроль `ledger.py:361-364` после EI-11; до EI-11 — безусловная ветка) | разрешён (слой в enabled_layers) |

**CORRECTION A1 — каноническое определение `V2_ENABLED_LAYERS` (явное,
без конкатенации):** константа определяется в `audit_ledger/dictionaries.py`
РОВНО как `V2_ENABLED_LAYERS = (LAYER_DECISION_STREAM, LAYER_SIGNAL,
LAYER_RISK, LAYER_POSITION, LAYER_EXECUTION, LAYER_LEDGER)` — реальными
именами констант (значения: `"DECISION_STREAM", "SIGNAL", "RISK",
"POSITION", "EXECUTION", "LEDGER"`), в каноническом порядке `AUDIT_LAYERS`
(L41-48) с включённым EXECUTION. Определение НЕ является конкатенацией
`V1_ENABLED_LAYERS + (LAYER_EXECUTION,)`: такая конкатенация даёт порядок
`(DECISION_STREAM, SIGNAL, RISK, POSITION, LEDGER, EXECUTION)` — LEDGER
раньше EXECUTION — и НЕ соответствует `AUDIT_LAYERS`; конкатенативная
формулировка устранена CORRECTION A1. Новый алгоритм нормализации НЕ
вводится: кортеж задаётся сразу в каноническом порядке; существующая
нормализация enabled_layers (`model.py:334-338`) остаётся без изменений
и лишь подтверждает порядок. `V1_ENABLED_LAYERS` (L163-169) не
переозначивается и не изменяется; `AUDIT_LAYERS` не изменяется;
ратифицированная архитектура (EI-2/EI-10) не меняется.

### 5.2 Как сохраняется v1

1. Гейт `__post_init__` остаётся версионно-осведомлённым МИНИМАЛЬНО: ветка
   для метки v2 добавляется; ветка для ВСЕХ остальных меток остаётся
   дословно текущей (`set(layers) != set(D.V1_ENABLED_LAYERS)` →
   AuditConfigError, текст ошибки сохраняется). Прецедент защиты:
   `test_A8_policy_invalid_config_fail_closed` (v1-метка + EXECUTION в
   enabled_layers → AuditConfigError) проходит БЕЗ правок.
2. `V1_ENABLED_LAYERS` не переозначивается; `AUDIT_LAYERS` не меняется
   (EXECUTION уже в нём с v1 — закрытый словарь слоёв шире набора
   ВКЛЮЧЁННЫХ слоёв).
3. Публичная форма политики (`POLICY_FIELDS`/`from_mapping`/`as_dict`,
   `model.py:353-379`) не меняется: v2-политика конструируется тем же
   публичным конструктором с той же Mapping-формой (EI-API).
4. Существующие v1-chain: recover/verify_chain/checkpoint/audit_summary
   работают как прежде; EXECUTION-записей в них нет по построению
   (EI-10: активация только на новой chain).

### 5.3 Как создаётся v2

`AuditOperationPolicy(audit_policy_version=<метка v2>,
enabled_layers=<V2_ENABLED_LAYERS — РОВНО кортеж
(LAYER_DECISION_STREAM, LAYER_SIGNAL, LAYER_RISK, LAYER_POSITION,
LAYER_EXECUTION, LAYER_LEDGER), заданный ЯВНО в каноническом порядке
AUDIT_LAYERS (CORRECTION A1)>,
verify_layer_record_sha256=True)` — далее `AuditLedger(run_identity=…,
policy=<v2>, journal=<новый пустой AuditJournal>)`. Genesis новой chain
привязывает метку v2; последующие смены конфигурации на этой chain
запрещены OD-14 как и прежде. На непустой v1-журнал v2-политика НЕ
применяется: `AuditLedger(..., journal=<v1-журнал>, policy=<v2>)` →
AuditConfigError (genesis-несовпадение, `ledger.py:187-194`; порядок
проверок: run_identity → genesis → совместимость enabled_layers L195-207).

### 5.4 Как исключается случайное включение EXECUTION в старую chain

Три механических барьера, ни один из которых не является «строкой-переключателем»:
1. **v1-гейт метки:** любая политика с меткой ≠ v2-метки требует РОВНО
   v1-набор слоёв — включить EXECUTION «через старую метку» невозможно
   (AuditConfigError при конструировании).
2. **Genesis-привязка:** v2-политика на непустой v1-журнал → AuditConfigError
   (OD-14; `ledger.py:187-194`); привязка audit_policy_version к genesis
   делает смешение конфигураций бит-в-бит невозможным.
3. **Disabled-layer контроль:** после EI-11 observe("EXECUTION") под
   v1-политикой → AuditInputError (`ledger.py:361-364`); reconcile(ej) под
   v1-политикой → AuditInputError из доингеста (ноль эффектов — валидация
   слоя до первой мутации; `observe_many` L411-427 валидирует ДО append).

### 5.5 Поведение при попытке изменить конфигурацию непустой chain

Без изменений (OD-14, `ledger.py:156-207`; прецедент `test_I5_config_change_rules`):
другая версия политики на непустом журнале → AuditConfigError; сужение
enabled_layers (слой имеет записи, но выключен) → AuditConfigError;
РОВНО та же конфигурация при рестарте легальна (UNRECOVERED → recover()).
Для v2-chain действует та же семантика OD-14 без исключений.

### 5.6 Детерминированность `audit_config_sha256` и совместимость предложения OI-4

- Формула не меняется (`model.py:339-351`); хеш вычисляется при
  конструировании; provided-хеш сверяется (несовпадение → AuditConfigError);
  повторное конструирование той же политики → побитово тот же хеш
  (детерминизм; без времени/случайности).
- Совместимость предложения метки `"ap_v2_execution"` с действующим
  контрактом: (а) метка — произвольная непустая строка владельца
  (`model.py:298-302`), закрытого словаря версий НЕ существует → введение
  одной резервируемой метки не нарушает ни одного валидатора; (б) метка
  входит в `audit_config_sha256` и genesis → новая метка порождает новый
  genesis (требуемая изоляция); (в) метка не совпадает и не префиксно
  пересекается с v1-метками, используемыми тестами/эксплуатацией
  (`"ap_v1_demo"`, `"ap_v1_other"`); (г) константа метки НЕ добавляется в
  `__all__` (EXECUTION_LAYER_CONTRACT §2.5: новых имён экспорта не требуется).
  Выбор конечного значения — владелец (OI-4); механизм от значения не зависит.

### 5.7 Тесты несовместимости и регрессии (обязательный минимум Stage 2)

1. v1-метка + EXECUTION в enabled_layers → AuditConfigError (регрессия —
   существующий `test_A8` без правок).
2. v2-метка + РОВНО v1-набор → AuditConfigError.
3. v2-метка + набор без РОВНО одного из 6 слоёв → AuditConfigError
   (закрытость v2-набора).
4. v2-метка + дубликат слоя / неизвестный слой / не-tuple → AuditConfigError
   (общие валидаторы без изменений).
5. v2-политика на непустом v1-журнале → AuditConfigError (genesis).
6. v1-политика: `observe("EXECUTION")` → AuditInputError (регрессия EI-11);
   v2-политика: `observe("EXECUTION")` валидной записи EJ → AuditRecord.
7. `verify_layer_record_sha256=False` при v2-метке → AuditConfigError.
8. Детерминизм: дважды сконструированная v2-политика → идентичный
   `audit_config_sha256`; `from_mapping(as_dict(policy))` → идентичная
   политика.
9. OD-14-регрессия на v2-chain: смена политики на непустом журнале →
   AuditConfigError.
10. Полная v1-регрессия `audit_ledger/tests` без правок защищаемых
    утверждений (кроме списка OI-2, относящегося к Stage 1).
11. Канонический порядок v2-набора (CORRECTION A1): константа
    `V2_ENABLED_LAYERS` равна (tuple equality) явному кортежу
    `(LAYER_DECISION_STREAM, LAYER_SIGNAL, LAYER_RISK, LAYER_POSITION,
    LAYER_EXECUTION, LAYER_LEDGER)`; порядок элементов == порядок
    `AUDIT_LAYERS`; `V1_ENABLED_LAYERS` при этом не изменяется
    (tuple equality с константой `dictionaries.py` L163-169).

---

## 6. Glue protocol (ТЗ §4.6)

Glue — единственный контакт H7.4↔H7.5; реализует РАТИФИЦИРОВАННЫЙ протокол
EI-T1 = D (B+A): механизм B (пассивное наблюдение суффикса после каждого
события/батча) как основной канал доставки + механизм A (bulk-сверка
`reconcile(ej)`) как механизм сверки и восстановления. Водяной знак —
EI-T1b = A: in-memory, НЕ persistence (OWNER_RATIFICATION_RECORD §3).

### 6.1 Пошаговый алгоритм (нормативный)

| Шаг | Действие | API (только существующая публичная поверхность) | Правило |
|---|---|---|---|
| 0 | Инициализация | `ledger` v2-политики + RECOVERED; для каждого экземпляра EJ — in-memory watermark, стартово −1 | watermark — состояние glue; НЕ журналируется, НЕ персистентно; процесс перезапустился → watermark потерян → полная повторная доставка (дедуп съедает повторы); полноценный restart-recovery — H7.6 |
| 1 | Получить записи | `records = ej.all_records()` (`journal.py:110-112`) | источник — РОВНО и ТОЛЬКО all_records(); отказ вызова → EI-Q1/Q2 (6.3 кейс 7); glue НЕ кеширует записи между шагами как источник истины |
| 2 | Определить непрерывный суффикс | суффикс = записи с `record_index > watermark`, взятие ПО ПОРЯДКУ all_records() | доставляется ТОЛЬКО НЕПРЕРЫВНЫЙ суффикс (пропуск внутри суффикса запрещён контрактом — CORRECTION A.1 A': дыра в середине → перманентный MISMATCH_DIGEST); если наблюдаемый список не непрерывен (дефект источника) — НЕ доставлять, эскалация |
| 3 | Передать verbatim в порядке record_index | `ledger.observe_many("EXECUTION", suffix)` (`ledger.py:402-427`) | порядок элементов суффикса == порядок record_index; элементы — РОВНО объекты all_records() без переупаковки/фильтрации (в т.ч. `recovery_ack` с rid=None доставляется); T-1-порядок: порядок chain = порядок доставки (EI-T1d) |
| 4 | Обновить watermark | watermark = record_index последней записи УСПЕШНО доставленного суффикса | ТОЛЬКО после подтверждённой доставки (observe_many вернулся без исключения); при исключении watermark НЕ двигается |
| 5 | Сбой → replay | повторно `ej.all_records()`; повторная доставка суффикса/всех записей | безопасно: дедуп `(layer, record_sha256)` → no-op (`ledger.py:456-461`); EI-Q4=A; НИКАКИХ повторных исполнений операций движка (никаких fill_outstanding_orders/apply/on_reset/recover со стороны glue) |
| 6 | Периодическая сверка | `report = ledger.reconcile(ej)` (`ledger.py:563-683`) | доингест хвоста встроен (закрывает пропуск доставки молча — RECONCILED при суффикс-пропуске); периодичность/триггеры — решение владельца (OD-8-прецедент; OI-5); результат сверки — эскалация при MISMATCH_*/SOURCE_UNAVAILABLE |
| 7 | Недоступность Ledger | останов доставки + эскалация | EI-Q2=A: никакой буферизации (EI-Q2=B отклонён ратификацией), никакой подмены пустым набором; EI-Q1=A: карантин glue-канала — перестать доставлять, зафиксировать локально факт карантина, эскалировать |
| 8 | Fail-closed политика исполнения | EI-Q3=C: настраиваемая политика glue, ДЕФОЛТ fail-closed | при недоступности аудита исполнение НЕ продолжается в обход аудита: glue не инициирует новые `composition.run(...)` до владельческого разбора; существующие halt-примитивы H7.5 (`composition.py:1088-1096`: `_halt` → `delivery_stopped`; `resume_delivery_after_owner_review()` — явное владельческое разрешение) не обходятся и не заменяются; конфигурация EI-Q3 (fail-closed / продолжение без аудита НЕ допускается как «тихий дефолт») фиксируется настройкой glue владельцем при развёртывании |

Инварианты протокола (наследуются дословно из glue-обязательств
INTEGRATION_ARCHITECTURE §3): №1 T-1-порядок (EI-T1d); №2 полнота (повторы
легальны; пропуск доставки закрывается доингестом — с семантикой CORRECTION
A.1/CORRECTION D); №3 processing_timestamp — метка владельца, None допустим
(`ledger.py:367-373`); №4 только verbatim; №5 эскалация инцидентов
владельцу — никакого «тихого продолжения».

### 6.2 Разбор отказов (нормативный; основа — FAILURE_AND_RECOVERY_MATRIX
15 сценариев + CORRECTION A.1/A.2/A.3 + INTEGRATION_AUDIT_REPORT §5a.3)

| Кейс | Фактическое поведение системы (существующие API) | Наблюдаемый результат | Действие glue | Действие владельца |
|---|---|---|---|---|
| duplicate delivery | дедуп `(layer, record_sha256)` → no-op, возврат РОВНО ранее записанной AuditRecord; chain не растёт (`ledger.py:456-461`; сценарий 2; проба D) | идемпотентность | продолжить; watermark не откатывать | нет |
| пропуск суффикса (отставание доставки) | доингест сверки ингестирует недоставленное ДО сравнений → счётчики и digest сходятся (`ledger.py:607-620`; CORRECTION A.1 ситуация A; проба A) | **RECONCILED** (не MISMATCH_COUNT) | продолжить; при следующей сверке хвост закроется | нет (легальное отставание) |
| пропуск записи В СЕРЕДИНЕ | доингест ингестирует запись позже → порядок chain [.., k+1, .., k, ..] ≠ record_index; счётчики могут сойтись, digest — нет; append-only chain НЕ переставляется никаким API (`reconcile.py:84-91`; `ledger.py:629,660-683`; CORRECTION A.1 A'/A.2; пробы B/H) | **MISMATCH_DIGEST перманентно** (воспроизводится при каждом повторе) | остановить суффикс-доставку этого EJ, зафиксировать факт, эскалация | разбор протокола доставки; chain не ремонтируется — предотвращение (непрерывный суффикс, EI-T1) остаётся единственной защитой |
| out-of-order delivery | валидация per-record пропускает; count может совпасть, digest расходится (сценарий 4; проба H) | MISMATCH_DIGEST + `ledger_digest_mismatch` | как выше | как выше; никакой автоматической перестановки |
| structural defect (неполный payload/kind вне набора) | `AuditInputError`, НОЛЬ побочных эффектов (в observe_many структурная валидация ВСЕХ элементов ДО первого append — `ledger.py:421-422`; сценарий 6/7; пробы F) | исключение, chain нетронута | исправить caller/источник; повтор после исправления легален | разбор дефекта доставки/копирования |
| hash defect (record_sha256 не сходится с пересчётом) | инцидент `ledger_integrity_violation` (LAYER_RECORD_SHA_MISMATCH) + `AuditEvaluationError`; запись НЕ в chain; ключ дедупа НЕ занят; в пакетной доставке батч ПРЕРЫВАЕТСЯ на дефектном элементе (записи до него — факты; после — не ингестируются) (`ledger.py:424-426,436-455`; сценарий 5; пробы E) | исключение + инцидент в chain | остановить батч; НЕ двигать watermark за дефектный элемент; после исправления ИСТОЧНИКА (зона H7.5) повтор доставки идемпотентно завершает пакет | расследование источника (H7.5-владелец); повтор после исправления |
| source unavailable | `reconcile`: отказ `all_records()` у РЕАЛЬНОГО журнала → SOURCE_UNAVAILABLE ПОСЛЕ атрибуции, отказ НЕ подменяется пустым набором (`ledger.py:579-605`); отказ count/digest → SOURCE_UNAVAILABLE (`ledger.py:620-628,640-649,662-670`) | отчёт без исключения (observed_count реальный, source_count=None — None ≠ 0) | EI-Q2=A: останов доставки + эскалация; EI-Q3=C (дефолт fail-closed): не инициировать новые run() до разбора; карантин канала EI-Q1=A | разбор доступности; явное владельческое возобновление |
| MISMATCH_COUNT | возникает ТОЛЬКО ПОСЛЕ успешного доингеста при `source_count != observed_count` (`ledger.py:630-659`); причина по условию ОДНОЗНАЧНО НЕ ОПРЕДЕЛЯЕТСЯ: возможен дефицит источника (chain содержит записи, которых нет в текущем источнике — проба C: observed=7, source=2) или расхождение счётчика источника с содержимым (ратифицированный комментарий `ledger.py:631-639`; CORRECTION B/D; сценарий 9) | MISMATCH_COUNT + `ledger_completeness_violation`; дайджесты фиксируются честно; персистентно при повторах | эскалация; НЕ трактовать как однозначный диагноз причины; НЕ предпринимать «автоматическое лечение» ни в одну сторону | расследование источника и chain; Ledger не снимает сигнал (не владеет содержимым источника) |
| MISMATCH_DIGEST | при равных счётчиках и разном порядке/содержимом (`ledger.py:660-683`; `reconcile.py:25-26` — никакого «тихого исправления») | MISMATCH_DIGEST + `ledger_digest_mismatch` | эскалация | разбор порядка доставки (см. кейсы «дыра в середине»/out-of-order) |
| неопределённый результат операции доставки | пара «EJ append успешен / chain не знает» НЕ атомарна; сходимость через идемпотентную повторную доставку, НЕ атомарность (CORRECTION A.3; сценарий 14) | — | трактовать как «доставка не подтверждена»: повторно прочитать all_records() и повторно доставить; watermark не двигать до подтверждения; НИКАКИХ повторных исполнений движка | разбор точки сбоя glue |
| повторная доставка после ошибки | идемпотентна: дедуп возвращает ранее записанную AuditRecord; доингест закрывает суффикс-пропуск (пробы A/D) | — | повторять ТОЛЬКО ЧТЕНИЕ и доставку | — |

### 6.3 Явные запреты glue

1. Не фильтровать, не переупаковывать, не «улучшать» записи; не опускать
   сервисные записи (`recovery_ack`).
2. Не сравнивать `record_index` разных журналов; не утверждать
   кросс-журнальный порядок EJ↔PJ (PI-2 NOT COVERED — T1 §3).
3. Не вести глобальный порядок между разными экземплярами EJ: watermark —
   на каждый экземпляр; взаимный порядок в chain = факт доставки
   (T1 §6.3; EI-T1b/T1d).
4. Не повторять операции, меняющие состояние H7.5 (FAILURE «Замечания» п.4);
   не использовать wm_trace как межжурнальное свидетельство (T1 §2 —
   диагностический артефакт композиции, в EJ не входит).
5. Не хранить watermark/записи на диске; не создавать persistence (H7.6).
6. Не обходить аудит (EI-Q3 — настраиваемая политика, дефолт fail-closed) и
   halt-примитивы H7.5; не делать скрытых автоповторов run().
7. Не импортировать приватные модули обоих пакетов; использовать только
   публичную поверхность (EI-API).

### 6.4 Статусные границы (честно фиксируются в документации glue)

- in-memory watermark — НЕ долговременное хранилище; полный process restart
  recovery — H7.6 (EI-T1b границы).
- Атомарность между EJ и Audit Ledger ОТСУТСТВУЕТ и не заявляется:
  согласование — идемпотентная доставка + сверка (CORRECTION A.3).
- Смерть процесса в окне «после journal.append, до commit» Ledger —
  NOT PROVEN (fault-injection доказательств нет; сценарий 15(в)); линия
  защиты — recover() из СОБСТВЕННОГО AuditJournal; протокол сверения
  журнала/chain при старте glue — элемент EI-Q4, детали — ТЗ Stage 3.
- PI-2 cross-journal global ordering EJ↔PJ = NOT COVERED — сохранено
  дословно; никакая часть протокола не заявляет глобальную каузальность
  между независимыми журналами.
- Гипотеза H5 singleton-run — NOT PROVEN (TOBL-гейты не пройдены): glue
  документирует порядок chain ТОЛЬКО как «порядок доставки в порядке
  record_index одного журнала» (EI-T1d), не как «порядок потока событий».

---

## 7. Acceptance matrix — восемь доказательств EI-GATE (ТЗ §4.7)

Состав РАТИФИЦИРОВАН: EI-GATE = A — полный набор из восьми доказательств
(GATE9_TO_INTEGRATION_GAP §3; OWNER_RATIFICATION_RECORD §2). Ни один пункт
не заменяется тестами-заглушками: каждый — живой тест на реальных прогонах
(реальные payload'ы, реальные журналы). Все строки ниже — ТРЕБОВАНИЯ к
будущему Stage 4 — единственному финальному acceptance-этапу (CORRECTION
A2: все восемь доказательств выполняются ТОЛЬКО в Stage 4, после принятых
Stage 1, Stage 2 и Stage 3; локальные unit/integration-тесты Stage 3
доказательную силу EI-GATE не имеют и ни один пункт не заменяют);
фактические результаты НЕ выдумываются и фиксируются отчётом acceptance. Ограничение сохраняется дословно:
**PI-2 cross-journal global ordering EJ↔PJ = NOT COVERED** — не заявляется
глобальная каузальность между независимыми журналами, ни в одном пункте.

| № | Доказательство | Сценарий | Предусловия | Реальный путь выполнения | Проверяемые журналы/артефакты | Ожидаемый результат | Негативная мутация | Критерий PASS / FAIL |
|---|---|---|---|---|---|---|---|---|
| 1 | Доставка = журнал (полнота/порядок) | случайный реальный прогон entry+exit (BUY/SELL) в обоих режимах драйвера | Stage 1-3 приняты (CORRECTION A2); новая chain с политикой v2; glue развёрнут | `composition.run(batch, mode)` → движок пишет EJ → glue доставляет непрерывный суффикс в record_index-порядке → периодический `reconcile(ej)` | последовательность `record_sha256` EXECUTION-записей chain vs последовательность `record_sha256` из `ej.all_records()`; `ej.count()` vs observed_count; отчёты reconcile | побитовое равенство последовательностей; счётчики равны; статус RECONCILED; повтор доставки → no-op | исключить/переставить одну запись при контролируемой доставке | PASS: равенство + RECONCILED + идемпотентный повтор; FAIL: любое расхождение, ложный RECONCILED, необнаруженный пропуск |
| 2 | Дефект хеша | инъекция повреждённого `record_sha256` в контролируемую доставку | как п.1; источник с инъекцией готовится вне H7.5 (тестовый контур) | `observe_many("EXECUTION", records)` с одним дефектным элементом | chain; инциденты Ledger; дедуп-реестр | `ledger_integrity_violation` (LAYER_RECORD_SHA_MISMATCH) + AuditEvaluationError; дефектная запись НЕ в chain; батч прерван на дефектном элементе; записи до дефекта — факты; ключ дедупа свободен; повтор после исправления — идемпотентно завершается | обратный: дефект «маскируется» тихим пропуском | PASS: инцидент зафиксирован, chain не содержит дефектной записи, повтор после исправления легален; FAIL: запись в chain / нет инцидента / занятый дедуп-ключ |
| 3 | Порядок-негатив | доставка в перемешанном порядке | как п.1 | `observe_many` с перемешанным суффиксом → `reconcile(ej)` | отчёт reconcile: expected vs actual digest | MISMATCH_DIGEST + `ledger_digest_mismatch` при равных счётчиках; воспроизводится при повторе (append-only chain не переставляется) | «порядок маскируется» (ложный RECONCILED при перемешанной доставке) | PASS: MISMATCH_DIGEST обнаружен и воспроизводим; FAIL: ложный RECONCILED |
| 4 | Idempotent restart | повтор `observe_many(ej.all_records())` и повтор `reconcile(ej)` | после выполнения п.1 | повторные вызовы тех же API | длина chain; реестр LEDGER-операций (OD-15) | ноль новых записей chain; повтор reconcile с идентичным содержанием → no-op (op_scope сверки без checked_at); новые LEDGER-записи появляются ТОЛЬКО для РАЗЛИЧАЮЩИХСЯ результатов сверок | мутация: повтор создаёт дубликаты/новые инциденты | PASS: идемпотентность (OD-4/OD-15); FAIL: рост chain/дубликаты |
| 5 | RESET-сквозняк | полный RESET-прогон через публичный RESET-протокол H7.5 | как п.1; активный экземпляр с PENDING-ордером | RESET → `order_cancelled`(reason=RESET) + `reset_cancelled` в EJ → glue доставляет → reconcile | chain (verbatim обеих записей); отчёт reconcile; audit_summary | обе записи в chain verbatim; digest-сверка RECONCILED после RESET; EJ НЕ очищен (RESET не трогает журналы) | инъекция «RESET очищает журнал» → нарушение контракта | PASS: verbatim + RECONCILED; FAIL: неполнота/ложный статус/мутация журналов |
| 6 | Recovery-сквозняк | recovery-прогон H7.5 (replay СОБСТВЕННОГО EJ) | как п.1; непустой EJ | recover() движка → `recovery_ack` (rid=None) в конец EJ → glue доставляет → reconcile | chain (recovery_ack verbatim); `audit_summary()["count_without_instance"]`; отчёт reconcile | recovery_ack в chain; count_without_instance отражает его; RECONCILED | «rid=None отбрасывается glue» / «recovery_ack не доставляется» | PASS: доставка + счётчик + RECONCILED; FAIL: фильтрация сервисной записи, расхождение |
| 7 | Границы (негативы изоляции) | (а) v1-конфигурация: observe("EXECUTION") → fail-closed; (б) структурный fallback-классификатор НЕ принимает EXECUTION-журнал; (в) формулы принятых слоёв не изменились | Stage 1-3 приняты (CORRECTION A2); исходная v1-политика доступна | (а) observe под v1-политикой; (б) reconcile источника с EXECUTION-kind-записями, имя класса которого НЕ в реестре; (в) байт-сравнение композиций принятых слоёв с базой | ошибки/отчёты; композиции `LAYER_SOURCE_COMPOSITION`/`LAYER_DIGEST_COMPOSITION`/`record_identity_for_digest` | (а) AuditInputError; (б) неатрибутируем → AuditInputError (ратифицированный отказ EI-12); (в) побитовое совпадение с базой | мутация «fallback принимает EXECUTION по записям» / «формула изменена» | PASS: все три границы держатся; FAIL: любой обход |
| 8 | Гипотеза H5 (условный пункт) | заявляется ли «chain = порядок потока событий» | ТОЛЬКО если владелец заявляет каузальность потока событий | TOBL-гейты §5.7.1/§5.7.2 EVENT_ORDERING_AND_VPM_INTEGRATION | гейтовые артефакты | до прохождения TOBL — пункт НЕ ЗАЯВЛЯЕТСЯ: все утверждения порядка формулируются в терминах «порядок доставки» (EI-T1d) | попытка заявить каузальность без TOBL | PASS (для acceptance интеграции): пункт корректно НЕ ЗАЯВЛЯЕТСЯ — это НЕ PASS по существу гипотезы, а PASS по дисциплине формулировок; FAIL: каузальность заявлена без TOBL |

Пункт 8 не подменяет PI-2: PI-2 (кросс-журнальный порядок EJ↔PJ) остаётся
NOT COVERED дословно и не «закрывается» ни одним из восьми доказательств —
интеграция в кросс-журнальном порядке не нуждается (GATE9_TO_INTEGRATION_GAP
§2.1; T1_ORDERING_ANALYSIS §3, §6).

## 8. Регрессионная матрица (ТЗ §4.8)

Правила: (а) тесты НЕ изменяются в защищаемом поведении — единственное
исключение: минимальные правки утверждений, фиксирующих v1-placeholder
EXECUTION, по списку OI-2 с одобрения владельца; (б) каждая строка
исполняется РЕАЛЬНО на Python 3.11.6 в соответствующем Stage; фактические
результаты фиксируются отчётом этапа — **настоящая спецификация НЕ заявляет
и не выдумывает ни одного результата ещё не выполненных тестов**; в колонке
«Ожидаемый результат» указан КРИТЕРИЙ приёмки, не факт; (в) пакеты
запускаются НЕЗАВИСИМЫМИ командами (известные межмодульные конфликты
импорта — прецедент регрессионных прогонов проекта).

| # | Suite | Команда (из корня репозитория, Python 3.11.6) | Что защищает | Стадия | Ожидаемый результат (критерий) |
|---|---|---|---|---|---|
| 1 | audit_ledger/tests (12 файлов) | `python3.11 -m pytest audit_ledger/tests -q` | v1-семантика, identity/digest принятых слоёв, дедуп (group C), reconcile (group B), reset-события (group D), восстановление (group F), AST-границы (group G), публичный API (group I) | все | PASS без изменения ожидаемого поведения принятых слоёв; правки — только список OI-2 |
| 2 | virtual_execution/tests (21 файл) | `python3.11 -m pytest virtual_execution/tests -q` | НЕИЗМЕННОСТЬ H7.5 (все стадии; подтверждение неизменности — совокупно с SHA-256-контролем п.10) | все | PASS без изменений suite'а |
| 3 | virtual_position/tests (15 файлов) | `python3.11 -m pytest virtual_position/tests -q` | слой POSITION и EJ-прецедент | все | PASS |
| 4 | risk_gate/tests (11 файлов) | `python3.11 -m pytest risk_gate/tests -q` | защищённая регрессия RISK | все | PASS |
| 5 | signal_interpretation/tests (8 файлов) | `python3.11 -m pytest signal_interpretation/tests -q` | защищённая регрессия SIGNAL | все | PASS |
| 6 | decision_stream/tests (10 файлов) | `python3.11 -m pytest decision_stream/tests -q` | защищённая регрессия DECISION_STREAM | все | PASS |
| 7 | runtime_orchestration/tests (14 файлов) | `python3.11 -m pytest runtime_orchestration/tests -q` | защищённая регрессия оркестрации | все | PASS |
| 8 | decision_engine/tests (18 файлов) | `python3.11 -m pytest decision_engine/tests -q` | защищённая регрессия decision engine | все | PASS |
| 9 | НОВЫЕ тесты Stage 1 (файл-предложение `audit_ledger/tests/test_group_j_execution_schema.py`) | `python3.11 -m pytest audit_ledger/tests/test_group_j_execution_schema.py -q` | словари/профили/композиции/якоря EXECUTION; 11 kind: validate/recompute/digest; снятие двух веток; реестр имён; негативы EI-11/EI-12; v1-гейт политики без изменений | Stage 1 | PASS (гейт Stage 1) |
| 10 | НОВЫЕ тесты Stage 2 (файл-предложение `audit_ledger/tests/test_group_k_policy_v2.py`) | `python3.11 -m pytest audit_ledger/tests/test_group_k_policy_v2.py -q` | v2-политика: гейт меток, закрытость v2-набора, детерминизм `audit_config_sha256`, изоляция OD-14, observe-уровень EXECUTION | Stage 2 | PASS (гейт Stage 2) |
| 11 | НОВЫЕ тесты glue (путь — OI-5) | команда фиксируется ТЗ Stage 3 | протокол раздела 6: идемпотентность, суффикс/дыра/порядок, дефекты хеша/структуры, недоступность Ledger, watermark-семантика | Stage 3 | PASS (гейт Stage 3: локальные тесты glue, включая негативы №2/№3/№4 матрицы сбоев; НЕ EI-GATE и не его замена — CORRECTION A2) |
| 12 | НОВЫЕ acceptance-тесты EI-GATE (п.1-8 раздела 7) | команда фиксируется ТЗ Stage 4 | восемь доказательств EI-GATE | Stage 4 | PASS по каждому пункту (или корректное НЕ-ЗАЯВЛЕНИЕ п.8); единственный acceptance-этап — выполняется ТОЛЬКО здесь, после Stage 1-3 (CORRECTION A2) |
| 13 | Тесты identity/digest — в составе п.1 и п.9 | — | побитовая неизменность композиций принятых слоёв + корректность новых EXECUTION-композиций (SOURCE_SIX_FIELD/DIGEST_POSITION_SIX_FIELD) | все | PASS |
| 14 | Тесты дедупликации — `test_group_c_idempotency.py` (в составе п.1) | — | идемпотентность observe/LEDGER-операций | все | PASS |
| 15 | Тесты reconcile — `test_group_b_reconcile.py` (в составе п.1) | — | атрибуция по имени класса, доингест, MISMATCH-семантика для 4 принятых слоёв | все | PASS |
| 16 | Подтверждение неизменности H7.5 | `git diff --stat HEAD -- virtual_execution/` (пусто) + сверка SHA-256 всех файлов `virtual_execution/` против значений, зафиксированных в манифесте базы поставки | неизменность H7.5 бит-в-бит | все | diff пуст; все хеши совпадают |

Дополнительно: (а) до старта каждого Stage — перепроверка базового commit
и кодовых якорей (раздел 1); (б) отчёт каждого этапа фиксирует версии
Python/pytest, фактические команды, counts (passed/failed/skipped), exit
codes и дату — формат прецедента CORRECTION A (CORRECTION_AUDIT_REPORT.md);
(в) если среда Python 3.11.6 у исполнителя отсутствует — статус этапа
BLOCKED/NOT RUN по этому пункту; подмена 3.12-прогоном запрещена
(прецедент честного отчёта CORRECTION A).

## 9. Порядок поставок (ТЗ §4.9)

Четыре отдельные ZIP-поставки — по одной на Stage. Объединять этапы в один
ZIP запрещено. Общие правила для всех поставок: исполнитель НЕ коммитит, НЕ
пушит, НЕ создаёт PR; ZIP распаковывается в корень репозитория БЕЗ
wrapper-папки; пути в ZIP — относительно корня репозитория; каждый ZIP
содержит актуальный SHA256_MANIFEST.txt (в корне репозитория, по прецеденту
поставок проекта) со SHA-256 всех изменённых/новых файлов; базовый commit
каждой поставки — фактический main HEAD на момент старта этапа (обязан быть
потомком `cedc76a0…`; если владелец продвинул main — ссылки на строки кода
перепроверяются ДО старта, расхождение → условие остановки).

### Поставка Stage 1

| Параметр | Значение |
|---|---|
| Базовый commit | `cedc76a049c76c47a0d571d3be41951c72872340` (или фактический потомок на момент старта) |
| Разрешённые пути | `audit_ledger/dictionaries.py`; `audit_ledger/model.py` (только ветка AuditRecord L614-618); `audit_ledger/ledger.py` (только ветка `_validate_observe_layer` L357-360); `audit_ledger/reconcile.py` (только реестр L47-52 + разрешение OI-1); `audit_ledger/tests/` (новый `test_group_j_execution_schema.py` + правки списка OI-2); `CORRECTION_*-стиль отчёт этапа` + `IMPLEMENTATION_REPORT.md`/`IMPLEMENTATION_CHANGELOG.md` (прецедент репозитория) + корневой `SHA256_MANIFEST.txt` |
| Запрещённые пути | `virtual_execution/**`; `runtime_orchestration/**`; `decision_stream/**`; `signal_interpretation/**`; `risk_gate/**`; `virtual_position/**`; `decision_engine/**`; `verification/**`; все ратифицированные документы (в т.ч. вся папка интеграции, кроме случаев, прямо разрешённых ТЗ этапа); публичные сигнатуры любого пакета |
| Тесты | матрица раздела 8, строки 1-9, 13-16 |
| SHA256 manifest | корневой, по прецеденту; + отдельный перечень изменённых файлов в отчёте |
| Критерии приёмки | гейт Stage 1 (раздел 2); защита принятых слоёв (EXECUTION_LAYER_CONTRACT §4); H7.5 бит-в-бит |
| Условия остановки | (а) любой тест принятых слоёв падает не из-за OI-2; (б) требуется правка вне разрешённых путей (например OI-1 потребует большего касания reconcile.py) → BLOCKED-отчёт; (в) базовый commit не потомок `cedc76a0` или кодовые якоря не совпадают; (г) среда Python 3.11.6 недоступна → NOT RUN/BLOCKED по пунктам верификации, не PASS |

### Поставка Stage 2

| Параметр | Значение |
|---|---|
| Базовый commit | фактический main HEAD = потомок базового commit Stage 1-поставки |
| Разрешённые пути | `audit_ledger/dictionaries.py` (только добавление V2-констант); `audit_ledger/model.py` (только версионно-осведомлённый гейт L320-324); `audit_ledger/tests/` (новый `test_group_k_policy_v2.py`); отчёт/ченджлог/манифест |
| Запрещённые пути | те же, что Stage 1 + повторное касание файлов Stage 1 сверх указанных точек; `ledger.py` — БЕЗ изменений (механика OD-14 уже существует) |
| Тесты | матрица раздела 8, строки 1-2, 10, 13-16 (+ регрессия Stage 1 suite'а) |
| SHA256 manifest | по прецеденту |
| Критерии приёмки | гейт Stage 2 (раздел 2); v1-регрессия дословно; EXECUTION доступен ТОЛЬКО в v2 |
| Условия остановки | те же + любая необходимость трогать `ledger.py`/`reconcile.py`/`journal.py` → BLOCKED-отчёт |

### Поставка Stage 3

| Параметр | Значение |
|---|---|
| Базовый commit | потомок базового commit Stage 2-поставки |
| Разрешённые пути | НОВЫЙ модуль glue (путь — OI-5, предложение `execution_audit_glue.py`); НОВЫЕ тесты glue; отчёт/ченджлог/манифест |
| Запрещённые пути | `audit_ledger/**` и `virtual_execution/**` — ЛЮБОЕ изменение → BLOCKED-отчёт; все принятые пакеты; ратифицированные документы |
| Тесты | матрица раздела 8, строки 1-2, 11, 13-16 (+ регрессия Stage 1-2 suite'ов) |
| SHA256 manifest | по прецеденту |
| Критерии приёмки | гейт Stage 3: СОБСТВЕННЫЕ локальные unit/integration-тесты glue (протокол раздела 6) проходят, включая негативные сценарии — негативы №2/№3/№4 матрицы сбоев воспроизведены; локальные проверки НЕ объявляются EI-GATE и НЕ подменяют Stage 4 (CORRECTION A2); восемь доказательств EI-GATE в Stage 3 НЕ выполняются и НЕ сокращаются — все восемь закреплены за Stage 4 |
| Условия остановки | (а) любое требование правки обоих пакетов → BLOCKED-отчёт (EI-API); (б) недоступность реальных прогонов (заглушки запрещены) → NOT RUN; (в) невоспроизводимость какого-либо негатива из матрицы сбоев → BLOCKED-отчёт (расхождение с ратифицированной матрицей) |

### Поставка Stage 4 (acceptance)

| Параметр | Значение |
|---|---|
| Базовый commit | потомок базового commit Stage 3-поставки |
| Разрешённые пути | НОВЫЙ пакет acceptance-тестов (ТОЛЬКО тесты, БЕЗ производственного кода); отчёт acceptance; ченджлог/манифест |
| Запрещённые пути | оба пакета; glue-производственный код (только тесты); ратифицированные документы |
| Тесты | матрица раздела 8, строки 12 + полная регрессия строк 1-11 |
| SHA256 manifest | по прецеденту |
| Критерии приёмки | ВСЕ восемь доказательств EI-GATE (раздел 7, пункты 1-8 — полный набор; ни одно не исключается и не переносится в Stage 3) исполнены реально ТОЛЬКО здесь, после принятых Stage 1, Stage 2 и Stage 3 (CORRECTION A2); отчёт содержит фактические статусы; PI-2 NOT COVERED не назван PASS; пункт 8 — дисциплина формулировок; прохождение Stage 4 НЕ включает EXECUTION автоматически — активация требует отдельного решения владельца (EI-ACT) |
| Условия остановки | (а) любой пункт FAIL → acceptance НЕ пройден, EXECUTION не активируется; (б) попытка «смягчить» критерий → BLOCKED-отчёт; (в) активация (EI-ACT) — отдельное решение владельца ПОСЛЕ acceptance, вне этой поставки |

## 10. Rollback и fail-closed (ТЗ §4.10)

Принцип: rollback — это возврат КОДА/КОНФИГУРАЦИИ, никогда — правка
audit-истории. Append-only chain не удаляется, не переписывается и не
переставляется никаким API (`audit_ledger/journal.py:12-14`;
FAILURE A.2 п.3) — и никакой rollback этого не требует.

| Ситуация | Действия | Сохранение v1 | Запрет частичной активации | Защита истории |
|---|---|---|---|---|
| Провал Stage 1 (гейт не пройден) | поставка не принимается; файлы остаются у владельца вне main; исправление — новая поставка с теми же границами | v1 не тронут: все правки Stage 1 аддитивны, кроме двух веток — при откате обе ветки восстанавливаются из исходника базы | EXECUTION не активируется (политика v1 не допускает; ветка AuditRecord/observe возвращены) | chain не затрагивается (Stage 1 не пишет chain) |
| Провал Stage 2 | откат версионного гейта и V2-констант | v1-гейт дословно сохранялся на протяжении всего Stage 2 — откат тривиален; существующие v1-chain работают в любом случае | v2-политика без гейта не конструируется → включение EXECUTION механически невозможно | chain не затрагивается |
| Провал Stage 3 (glue) | glue не разворачивается/останавливается; EI-Q1 карантин канала; эскалация | оба пакета НЕ изменялись вовсе — rollback сводится к удалению glue-модуля | glue без v2-политики не может доставлять (observe fail-closed) — частичная активация исключена механически | EJ и chain не изменяются glue (только чтение+доставка) |
| Провал Stage 4 (acceptance FAIL) | EXECUTION не активируется (EI-ACT — отдельное решение владельца; положительный acceptance — основание, не включение); новый отчёт с разбором | не затрагивается | активация без пройденного acceptance запрещена ратификацией (EI-ACT; OWNER_RATIFICATION_RECORD §4 п.8-9) | chain v2, созданная в тестах acceptance, остаётся как audit-история или архивируется владельцем БЕЗ удаления/правки |
| Недоступность Ledger в эксплуатации (после будущей активации) | EI-Q2=A: останов доставки + эскалация; EI-Q1=A: карантин glue-канала; EI-Q3=C: дефолт fail-closed — исполнение не продолжается в обход аудита | — | — | записи EJ не теряются: journal append-only; после восстановления — повторная доставка (дедуп) + reconcile доингест |
| Сбой glue между событиями | повторное чтение `all_records()`; повторная доставка идемпотентна; watermark не двигается до подтверждения (EI-Q4=A; EI-T1b=A) | — | — | неопределённый результат трактуется повтором ДОСТАВКИ, не исполнением движка (сценарий 14) |
| Дыра в середине / out-of-order | останов суффикс-доставки; эскалация | — | — | chain append-only: расхождение фиксируется (MISMATCH_DIGEST), не «чинится»; никакой перестановки/удаления записей |
| MISMATCH_COUNT | эскалация; условие не трактуется как однозначный диагноз (CORRECTION D); расследование источника и chain владельцем | — | — | сигнал персистентен и не снимается Ledger'ом |
| Исключение повторного исполнения решений | glue НИКОГДА не повторяет state-changing операции H7.5; повторяется только чтение и доставка (FAILURE «Замечания» п.4; EI-Q4=A) | — | — | дедуп + append-before-state EJ гарантируют «ровно один раз» фактически |

## 11. Open Items (ТЗ §4.11)

**Не переоткрываются** (ратифицированы дословно, OWNER_RATIFICATION_RECORD
§2-§4): PI-2 (cross-journal ordering, NOT COVERED); EI-8 (nested anchors,
отложено); EI-T1b (in-memory watermark); EI-T1d (порядок доставки внутри
одного EJ); EI-Q1/EI-Q2/EI-Q3/EI-Q4; EI-API; EI-IDENT; EI-ACT; а также все
прочие строки матрицы (EI-1…EI-12, EI-T1, EI-T1c, EI-GATE) и EI-PRE-1/2.
Ни один OI ниже не отменяет и не переинтерпретирует ни один ратифицированный
выбор; каждый — техническое уточнение исполнения, требующее фиксации
владельцем в ТЗ соответствующего Stage.

### OI-1 — побочный барьер per-record согласованности в `infer_source_layer`
(блокирует reconcile(ej) даже после EI-12) — Stage 1

- **Факт (проверено по коду базы cedc76a0):** `REAL_JOURNAL_CLASS_NAMES`
  содержит 4 имени (`reconcile.py:47-52`). Для источника, атрибутируемого
  по имени класса, `infer_source_layer` выполняет per-record проверку
  согласованности: каждая запись обязана классифицироваться
  `_classify_record` (`reconcile.py:94-117`) иначе AuditInputError
  (`reconcile.py:147-154`). `_classify_record` знает ТОЛЬКО kind-наборы
  DECISION_STREAM/POSITION (six-field ветка) и SIGNAL/RISK (four-field);
  EXECUTION-kind-запись возвращает None → AuditInputError на КАЖДОЙ записи.
  Следствие: добавление `"ExecutionJournal"` в реестр (EI-12) само по себе
  НЕ делает `reconcile(ej)` работоспособным — reconcil-путь прервётся
  раньше доингеста.
- **Статус в ратифицированном пакете:** реестр 15 точек касания
  (EXECUTION_LAYER_CONTRACT §2) НЕ перечисляет этот кодовый путь;
  ратифицировано лишь «атрибуция ТОЛЬКО по имени класса, структурный
  fallback для EXECUTION отклонён» — недостающий параметр исполнения.
- **Варианты разрешения (выбор за владельцем в ТЗ Stage 1; оба сохраняют
  ратифицированный отказ от fallback-атрибуции EXECUTION):**
  - **Вариант A (минимальный; предложение):** в registry-пути
    `infer_source_layer` для `class_layer == LAYER_EXECUTION` выполнять
    прямую проверку формы записи (kind ∈ `LAYER_RECORD_KINDS[EXECUTION]` и
    six-field-конверт) ВМЕСТО вызова `_classify_record`; `_classify_record`
    и fallback-путь не меняются вовсе → структурная атрибуция EXECUTION
    вне реестра имён остаётся невозможной (EI-12 отказ сохранён дословно);
    поведение 4 принятых слоёв побитово неизменно.
  - **Вариант B:** расширить `_classify_record` распознаванием
    EXECUTION-kind-набора И одновременно исключить EXECUTION-кандидатов из
    fallback-пути (`reconcile.py:163-177`) — большее касание reconcile.py,
    тот же внешний контракт.
- **Не является:** переоткрытием EI-12 (атрибуция остаётся по имени класса);
  изменением публичного API; изменением формул.

### OI-2 — существующие тесты, фиксирующие v1-placeholder-состояние
EXECUTION (требуют минимальных правок в Stage 1, с одобрения владельца)

Эти утверждения фиксируют СОСТОЯНИЕ, которое ратифицированные EI-1/EI-3/EI-9
изменяют; правка — следствие ратификации, НЕ изменение защищаемого
поведения принятых слоёв:

| Тест (файл:строка) | Текущее утверждение | Что меняет Stage 1 | Предлагаемая правка (фиксирует владелец) |
|---|---|---|---|
| `test_A1_closed_dictionaries_exact_values` (`test_group_a_identity_chain.py:65`) | `SOURCE_LAYERS == ("DECISION_STREAM","SIGNAL","RISK","POSITION")` | EI-1 добавляет EXECUTION пятым | ожидать 5-элементный кортеж с `"EXECUTION"` |
| `test_A2_per_layer_kinds_mirror_accepted_journals` (`test_group_a_identity_chain.py:104`) | `layer_record_kinds("EXECUTION") == ()` | EI-3 заполняет 11 kind | ожидать РОВНО `EXECUTION_RECORD_KINDS` дословно |
| `test_A19_audit_record_field_validation_fail_closed` (`test_group_a_identity_chain.py:484`) | `AuditRecord(layer="EXECUTION", …)` → AuditInputError («слой зарезервирован») | EI-9 снимает ветку | кейс EXECUTION с hex64 record_sha256 — конструируется успешно; fail-closed-негатив остаётся на observe-уровне под v1-политикой (`test_E2`, без правок) |
| `test_E2_execution_layer_fail_closed` (`test_group_e_v1_independence.py:47-63`) | observe("EXECUTION") → AuditInputError; v1-политика с EXECUTION → AuditConfigError | проходит БЕЗ правок: после EI-11 отклонение происходит через disabled-layer контроль; v1-гейт метки сохраняется Stage 2 | пересмотреть комментарий теста (причина отклонения меняется с «безусловной ветки» на «disabled в v1-политике») — опционально |

Все прочие тесты `audit_ledger/tests` (identity/digest принятых слоёв,
journal, reconcile, idempotency, reset, recovery, AST-границы, публичный API,
детерминизм) проходят БЕЗ правок. Проверено по исходникам: pytest.raises без
match= в затронутых кейсах (тексты ошибок не пинятся, кроме сохраняемого
v1-сообщения гейта политики).

### OI-3 — последовательность гейтов: observe-тест Гейта 1 требует политики v2

- **Факт:** IMPLEMENTATION_ROADMAP §2 (Этап 1, Гейт 1) включает пункт
  «observe("EXECUTION") создаёт корректный AuditRecord». После Stage 1
  (без EI-2/EI-10) ни одна допустимая политика не содержит EXECUTION
  (v1-гейт `model.py:320-324` нетронут) — пункт неисполним на уровне
  observe до Stage 2.
- **Предложение (фиксирует владелец в ТЗ Stage 1/Stage 2):** Stage 1
  выполняет модульные проверки (validate_layer_record /
  recompute_source_record_sha256 / expected_layer_digest / конструирование
  AuditRecord) + регрессию v1-границы; observe-уровень EXECUTION
  закрепляется за гейтом Stage 2 (пункт 6(б) раздела 5.7). Содержание
  доказательств не сокращается — переносится только момент исполнения.
- **Не является:** пересмотром гейтов ратифицированного плана по существу.

### OI-4 — значение метки версии политики v2

- **Недостающий параметр:** ратифицировано «новая `audit_policy_version` с
  enabled_layers ⊇ EXECUTION» (EI-2/EI-10), само значение метки владельцем
  не зафиксировано.
- **Предложение:** `"ap_v2_execution"`; совместимость с действующим
  контрактом проверена (раздел 5.6: метка — произвольная непустая строка;
  участвует в `audit_config_sha256` и genesis; не пересекается с
  используемыми v1-метками). Механизм гейта от конкретного значения не
  зависит; владелец вправе утвердить иное значение в ТЗ Stage 2.

### OI-5 — путь/имя glue-модуля и периодичность reconcile

- **Недостающие параметры:** (а) точный путь нового модуля glue вне обоих
  пакетов; (б) периодичность/триггеры `reconcile(ej)`.
- **Предложение (а):** одноимённый модуль в корне репозитория
  `execution_audit_glue.py` (+ каталог тестов по конвенциям репозитория);
  обоснование: glue не входит ни в один пакет (изоляция ядер), корневой
  модуль наследует прецедент верхнеуровневой оркестрации.
- **(б):** периодичность — решение владельца (OD-8-прецедент:
  «периодичность сверки — владелец»; ратифицированный протокол
  периодический reconcile не задаёт численного значения). Оба параметра
  фиксируются ТЗ Stage 3; спецификация протокола (раздел 6) от них не
  зависит.

Более открытых вопросов, блокирующих исполнение ратифицированной
архитектуры, при составлении спецификации не обнаружено
(INTEGRATION_AUDIT_REPORT §6: «технических блокеров для составления
будущего ТЗ на реализацию не обнаружено» — с двумя уточнениями исполнения,
внесёнными настоящим документом: OI-1 и OI-2/OI-3).

---

## Самопроверка перед поставкой (ТЗ §5)

1. **Все ссылки на существующие файлы и функции проверены** — по исходникам
   базы `cedc76a0` выборочно открыты и сверены: `audit_ledger/dictionaries.py`
   (SOURCE_LAYERS L53-58; V1_ENABLED_LAYERS L163-169; LAYER_RECORD_KINDS
   L209-216; ANCHOR_EXTRACTION L249-296; LAYER_STRUCTURAL_PROFILE L309-314;
   LAYER_SOURCE_COMPOSITION L327-332; LAYER_DIGEST_COMPOSITION L344-349;
   RECONCILE_SCOPE_FIELDS L356-374; ledger_operation_id L419-431);
   `audit_ledger/model.py` (гейт политики L320-324; verify-запрет L329-333;
   нормализация L334-338; config-hash L339-351; SIX_FIELD_REQUIRED_FIELDS
   L388-391; validate_layer_record L431-468; recompute L471-501;
   extract_anchors L504-536; ветка EXECUTION AuditRecord L614-618;
   hex64-ветка L619-622); `audit_ledger/ledger.py` (AuditLedger L75-86;
   genesis L145-154; OD-14-привязка L156-207; recover L211-218;
   _validate_observe_layer L343-365; observe L385; observe_many L402-427;
   хеш-контроль L436-455; дедуп L456-461; append/commit L479-488;
   LEDGER-операции L493-534; reconcile L563-683 вкл. ратифицированный
   комментарий L631-639; audit_summary L915; verify_chain L967);
   `audit_ledger/reconcile.py` (реестр L47-52; record_identity_for_digest
   L55-81; expected_layer_digest L84-91; _classify_record L94-117;
   registry/fallback пути infer_source_layer L141-177);
   `audit_ledger/journal.py` (kind-гейт L95-103); `audit_ledger/errors.py`
   (L10-33); `audit_ledger/__init__.py` (__all__ L152-220);
   `virtual_execution/dictionaries.py` (EXECUTION_RECORD_KINDS L44-56);
   `virtual_execution/journal.py` (append L55-106; протокол L110+);
   `virtual_execution/identity.py` (ORDER/FILL/RECORD_IDENTITY_FIELDS
   L36-76; record_identity_payload L128-139; record_sha256_of L142-144);
   `virtual_execution/engine.py` (сборщики payload всех 11 kind — сверены
   формы: order_not_created L405-415/L505-535; fill_created L1885-1899;
   fill_applied L2180-2190/L2801-2809; order_cancelled L2263-2277;
   reset_cancelled L2318-2332; fill_voided L2818-2826; recovery_ack
   L3018-3030; execution_blocked/protocol_violation/evaluation_error
   L340-372); `virtual_execution/composition.py` (halt/resume L1080-1096,
   L380-395); `virtual_execution/__init__.py` (ED-19 L17-27); тесты
   `audit_ledger/tests` (A1/A2/A8/A19/E2/E3/G10/I1/I5 — сверены дословно).
2. **Соответствие OWNER_RATIFICATION_RECORD.md:** каждый EI-ID, упомянутый
   в разделах 2-10, процитирован с тем же выбором варианта, что в записи
   (EI-1…EI-12 = A c EI-8=B; EI-T1=D; EI-T1b=A; EI-T1c=B — manifest не
   вводить; EI-T1d=A; EI-Q1/Q2/Q4=A; EI-Q3=C; EI-ACT=A; EI-GATE=A;
   EI-API=A; EI-IDENT=A); обязательные оговорки §4 записи воспроизведены в
   разделах 1, 6.4, 7, 10 (PI-2; H5; EI-T1d; watermark≠persistence; EI-8;
   API; EXECUTION сейчас выключен; отдельный ТЗ+acceptance; H7.6 отдельно).
3. **Противоречия с IMPLEMENTATION_ROADMAP.md:** обнаружено ровно два,
   оба не замалчиваются: (1) observe-пункт Гейта 1 требует политики v2 —
   зафиксировано как OI-3 с конкретным предложением; (2) формулировка
   гейта «Этапа 3» roadmap помещала доказательства EI-GATE п.1-8 в гейт
   glue-доставки — CORRECTION A2 (решение владельца) переносит исполнение
   всех восьми пунктов в выделенный финальный acceptance-этап Stage 4,
   сохраняя EI-GATE = A дословно (граница — раздел 2); сам ратифицированный
   IMPLEMENTATION_ROADMAP.md не изменяется, ни один выбор EI/OD не
   переинтерпретируется. Остальные этапы/гейты спецификации соответствуют
   плану.
4. **Ни один ратифицированный вариант не переинтерпретирован** — проверка
   по каждой строке ODM §2 (см. п.2); новые механизмы (версионный гейт
   политики, разрешение OI-1, table ANCHOR_EXTRACTION для EXECUTION,
   протокол glue) — ИСПОЛНЕНИЕ ратифицированных выборов, а не новые
   архитектурные решения; все новые значения (метка v2, путь glue,
   правки тестов) помечены как конкретные предложения и вынесены в OI.
5. **EXECUTION остаётся OFF** — раздел 1 (v1 fail-closed действует);
   спецификация не активирует и не разрешает активацию до Stage 4 +
   отдельного решения владельца (EI-ACT).
6. **H7.5 не изменяется** — разделы 3.1 (№13), 3.5, 8 (строка 16):
   бит-в-бит контроль на всех стадиях; ни одна точка изменения Stage 1-4
   не находится в `virtual_execution/`.
7. **H7.6 не включён** — разделы 1, 6.1 (шаг 0), 6.4, 9 (запреты glue):
   persistence/файловое хранение/restart-recovery исключены.
8. **PI-2 NOT COVERED нигде не назван PASS** — разделы 6.3 (п.2), 7
   (преамбула и пункт 8), 6.4; формулировки «порядок доставки» вместо
   «порядок событий» (EI-T1d).
9. **Тестовые результаты не выдуманы** — раздел 8: указаны команды и
   критерии приёмки; факт-статусы отсутствуют; требование Python 3.11.6
   зафиксировано; подмена среды запрещена. CORRECTION A — документальная:
   код и тесты не менялись и как часть коррекции не запускались; никаких
   результатов прогонов коррекция не заявляет.
10. **CORRECTION A1:** порядок v2-константы сверен с реальным `AUDIT_LAYERS`
    (`audit_ledger/dictionaries.py` L41-48; имена констант
    `LAYER_DECISION_STREAM`/`LAYER_SIGNAL`/`LAYER_RISK`/`LAYER_POSITION`/
    `LAYER_EXECUTION`/`LAYER_LEDGER` и `V1_ENABLED_LAYERS` L163-169
    перепроверены по исходникам базы `d4f66698`): `V2_ENABLED_LAYERS`
    определён ЯВНО кортежем в порядке `AUDIT_LAYERS` с включённым
    EXECUTION; конкатенативное определение
    `V1_ENABLED_LAYERS + (LAYER_EXECUTION,)` устранено из документа;
    `V1_ENABLED_LAYERS` не изменяется; новый алгоритм нормализации не
    вводится; v1-совместимость сохранена (v1-гейт — дословно).
11. **CORRECTION A2:** все упоминания Stage 3 и Stage 4 в документе
    согласованы и противоречий не содержат (проверено полным перечнем
    вхождений «Stage 3»/«Stage 4»/«EI-GATE»: разделы 1, 2, 3.3, 3.4, 4.4,
    6.4, 7, 8, 9, 10, 11): Stage 3 — СОБСТВЕННЫЕ локальные
    unit/integration-тесты glue, включая негативные сценарии, НЕ EI-GATE
    и не его замена; Stage 4 — ВСЕ восемь доказательств EI-GATE
    (пункты 1-8; ни одно не исключено), проводится после Stage 1-3;
    прохождение Stage 4 не включает EXECUTION автоматически (EI-ACT).
12. **PI-2 NOT COVERED / EXECUTION OFF / H7.5 и H7.6 не затронуты** —
    повторно проверено ПОСЛЕ правок CORRECTION A (пункты 5-8 выше остаются
    в силе; правки не касаются формулировок ограничения в 6.3/6.4/7).
13. **Diff поставки CORRECTION A — ровно два разрешённых файла:**
    IMPLEMENTATION_SPECIFICATION.md (документальная коррекция A1+A2) и
    SHA256_MANIFEST.txt (обновление хеша спецификации); ни один Python-
    файл, тест, публичный API и ратифицированный документ не изменён.

## Финальный статус (ТЗ §7 CORRECTION A)

**READY FOR SPECIFICATION RE-AUDIT.**

CORRECTION A внесена ТОЛЬКО в два разрешённых файла:
IMPLEMENTATION_SPECIFICATION.md (документальная коррекция A1 — каноническое
определение `V2_ENABLED_LAYERS`; A2 — однозначная граница Stage 3/Stage 4)
и SHA256_MANIFEST.txt (обновление хеша спецификации). Реализация NOT
STARTED (Stage 1 НЕ начинается); EXECUTION OFF; H7.5 не изменён; H7.6 вне
фазы; ни один ратифицированный документ не изменён; ни один Python-файл и
тест не изменён. После загрузки в GitHub спецификация подлежит повторному
аудиту владельцем и ChatGPT; только после его аудита выдаётся отдельное
задание на Stage 1 implementation. Статус ACCEPTED не объявляется.
