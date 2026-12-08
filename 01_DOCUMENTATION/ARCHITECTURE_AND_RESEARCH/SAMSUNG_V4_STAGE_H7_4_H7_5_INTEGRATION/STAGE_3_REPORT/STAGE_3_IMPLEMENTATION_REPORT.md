# SAMSUNG V4 CORE — H7.4 / H7.5 INTEGRATION — STAGE 3
# EXTERNAL EXECUTION AUDIT GLUE — ОТЧЁТ РЕАЛИЗАЦИИ
# (STAGE 3 IMPLEMENTATION REPORT)

**Проект:** SAMSUNG V4 CORE
**Стадия:** Stage 3 — внешний glue-канал доставки ExecutionJournal (H7.5)
→ AuditLedger (H7.4) под политикой `ap_v2_execution`
**Базовый commit:** `db780898080c7f576f5217923f1bdeb7bd456f01` (main;
родитель `ce944978…` — база Stage 2, дед `2f9bc449…` — база Stage 1;
результаты Stage 1 и Stage 2 входят в базовый commit Stage 3 и
считаются предварительно принятыми до окончательной приёмки всей
интеграции владельцем).
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY.
**Дата:** 2026-12-08.
**Среда исполнителя:** Linux x86_64, CPython **3.11.6**, pytest **9.2.0**
(в среде владельца команды эквивалентны `py -3.11 -B -m pytest …`).

**Главный принцип Stage 3 (ТЗ §1/§8):** glue СВЯЗЫВАЕТ два принятых
слоя внешним безопасным координатором, НЕ изменяя ни один из них и НЕ
создавая новых гарантий, которых архитектура пока не доказывает.
Восемь полноценных EI-GATE доказательств — Stage 4; в Stage 3 они НЕ
выполнялись и НЕ объявляются выполненными. EXECUTION в эксплуатации
НЕ включается: glue доставляет записи ВИРТУАЛЬНОГО журнала исполнения
в АУДИТ-цепочку; ни один вызов glue не инициирует и не влияет на
исполнение (см. §8.3).

---

## 1. Состав работ (исполнено ровно по ТЗ Stage 3)

| № ТЗ | Пункт | Статус |
|---|---|---|
| §1 | Отдельный glue-компонент вне H7.4/H7.5; только локальная интеграция и её собственные тесты; EI-GATE — Stage 4 | исполнено; контрактных изменений H7.4/H7.5 НЕТ (§7) |
| §2.1 | Новый пакет `execution_audit_glue/` в корне репозитория: `__init__.py`, `coordinator.py`, `errors.py`, `tests/`; главный публичный компонент — `ExecutionAuditCoordinator`; не размещён внутри `audit_ledger/` или `virtual_execution/` | исполнено (§3) |
| §2.2 | Направление зависимостей: ТОЛЬКО glue импортирует оба пакета; исключительно публичные API; H7.4↛H7.5, H7.5↛H7.4 | исполнено; AST-гейт №16 |
| §2.3 | Источник — реальный ExecutionJournal; потребитель — заранее созданный v2-AuditLedger; glue не создаёт engine/торговые объекты; конструктор проверяет совместимость; подмена v1→v2 «незаметно» и авто-создание цепочки исключены | исполнено (§3.2; тесты №1/№2/№15) |
| §2.4 | Протокол доставки: `all_records()` → `observe_many("EXECUTION", …)` → `reconcile(ej)` → проверка результата → только после успешной сверки обновление состояния; без собственной дедупликации; повторная доставка безопасна за счёт дедупа Ledger | исполнено (§3.4) |
| §2.5 | In-memory watermark на один связанный экземпляр EJ; watermark НЕ источник истины; replay по неопределённому результату; без долговременной базы/файла состояния; восстановление после перезапуска не обещается (H7.6) | исполнено (§3.5; тесты №6a/№6b) |
| §2.6 | Порядок/cadence: доставка владельцем после каждого run()/singleton/batch; повторный ручной вызов безопасен; glue не внутри ExecutionCompositionRoot; записи не сортируются (порядок record_index); кросс-журнальный порядок EJ↔PJ не доказывается | исполнено (тесты CAD1–CAD3, №12) |
| §2.7 | Reconcile после каждой успешной порции; успешное состояние — ТОЛЬКО RECONCILED; без таймеров/фоновых потоков/wall-clock | исполнено (§3.4; тест №7; AST-гейт №17) |
| §2.8 | Fail-closed и quarantine: останов доставки, состояние QUARANTINED, диагностическая причина, передача ошибки вызывающему коду, без авто-исправлений/авто-повторов; quarantine — только glue-канал, H7.5 не затрагивается; восстановления без владельца НЕТ | исполнено (§3.6; тесты №8–№10) |
| §2.9 | Неатомарность: атомарная транзакция не заявляется; replay опирается на существующую дедупликацию | исполнено (§3.5; тест №6b) |
| §3 | Разрешённые изменения: только новый пакет + его тесты + отдельная документация Stage 3 + отдельный manifest; запрещённые изменения (7 пакетов, корневой manifest, принятые документы) — НИ ОДНОГО | исполнено (§7) |
| §4 | 17 обязательных сценариев на РЕАЛЬНЫХ verbatim-записях H7.5 | исполнено — 25 тестов (§4) |
| §5 | Не входит: EI-GATE ×8; глобальная каузальность EJ/PJ; атомарность; persistence watermark; восстановление после полного перезапуска; изменение v2; боевая эксплуатация; оптимизация/изменение стратегии | ни один пункт не выполнен и не заявлен |
| §6 | Проверочные команды (Python 3.11.6; раздельные прогоны; очистка `__pycache__`; `git diff --check`; SHA-256 H7.4/H7.5) | исполнено (§5–§7) |
| §7 | Поставка: отчёт; `STAGE_3_SHA256_MANIFEST.txt`; полный diff; таблица тестов; описание состояний; описание replay/watermark; ограничения Stage 4/H7.6; ZIP без wrapper; без commit/push/PR | исполнено (§2, §4, §9–§11, §12) |
| §8 | Итоговый статус | **READY FOR STAGE 3 AUDIT** |

---

## 2. Изменённые файлы (РОВНО разрешённый перечень; все — НОВЫЕ)

| Файл | Тип | Строк | SHA-256 |
|---|---|---|---|
| `execution_audit_glue/__init__.py` | НОВЫЙ (публичный API пакета; bootstrap-прецедент audit_ledger) | 76 | `a39146efd9169eee32e9208dfea6fbcccd7a388000a8ea4acf71ec524075a42e` |
| `execution_audit_glue/coordinator.py` | НОВЫЙ (ExecutionAuditCoordinator + DeliveryResult) | 398 | `317ab016d44afa1a3beeeba4ce8a32c27f2be22d00ca274ca79caad09a264edb` |
| `execution_audit_glue/errors.py` | НОВЫЙ (закрытая модель ошибок glue) | 83 | `be1d896a80e1debc56f5402f09da5dc8613d13be33db31fc67871d71724cdd78` |
| `execution_audit_glue/tests/conftest.py` | НОВЫЙ (bootstrap + фикстура реальных прогонов H7.5) | 421 | `337aed1a8fa655a85efe475a37a5d3121fa4fe9de1ecea68b77666390e9372c0` |
| `execution_audit_glue/tests/test_glue_stage3_delivery.py` | НОВЫЙ (сценарии №1–№7, №11–№14 + cadence) | 488 | `a9dc4932af4ac8cc62ba1d5fe255ee0491fe1dc3794fdae02fc15e2de381ae38` |
| `execution_audit_glue/tests/test_glue_stage3_failclosed.py` | НОВЫЙ (сценарии №8–№10, №15–№17) | 506 | `f28ef25e535bdb5465b62b4092ae13f396323e6e394b2894d404ac1a6b11b056` |
| `STAGE_3_REPORT/STAGE_3_IMPLEMENTATION_REPORT.md` | НОВЫЙ (настоящий отчёт) | см. manifest | см. manifest |
| `STAGE_3_REPORT/STAGE_3_DIFF.patch` | НОВЫЙ (полный diff поставки) | — | см. manifest |
| `STAGE_3_REPORT/STAGE_3_SHA256_MANIFEST.txt` | НОВЫЙ (отдельный манифест Stage 3) | — | сам в перечень не входит |

`git status --porcelain` на базовом commit `db780898…` = РОВНО
`?? execution_audit_glue/` (+ добавленная папка отчёта
`STAGE_3_REPORT/`). НИ ОДНОГО изменения вне нового пакета и папки
отчёта: `audit_ledger/`, `virtual_execution/`, `virtual_position/`,
`risk_gate/`, `signal_interpretation/`, `decision_stream/`,
`runtime_orchestration/`, `decision_engine/`, корневой
`SHA256_MANIFEST.txt`, принятые архитектурные документы и предыдущие
отчёты — побитово без изменений (§7). `git diff --check` — пусто.
Пакета H7.6 в репозитории нет — изменений H7.6 нет.

---

## 3. Точное содержание изменений

### 3.1. Архитектура пакета (ТЗ §2.1/§2.2)

`execution_audit_glue/` — отдельный пакет в корне репозитория:

```
execution_audit_glue/
├── __init__.py      — публичный API: ExecutionAuditCoordinator,
│                      DeliveryResult, константы протокола, ошибки;
│                      import-порядок: audit_ledger РАНЬШЕ
│                      virtual_execution (bootstrap H.2 выполняет
│                      принятая сторона H7.4; собственных
│                      манипуляций sys.path пакет НЕ выполняет)
├── coordinator.py   — ExecutionAuditCoordinator (единственная
│                      операция deliver()) + frozen DeliveryResult
├── errors.py        — закрытая модель ошибок glue
└── tests/           — conftest.py + 2 test-модуля (25 тестов)
```

Направление зависимостей (проверено AST-гейтом теста №16):
`audit_ledger` не содержит ни одного импорта `virtual_execution`;
`virtual_execution` не содержит ни одного импорта `audit_ledger`;
импортируют оба пакета ТОЛЬКО модули `execution_audit_glue`. В
координаторе используются ИСКЛЮЧИТЕЛЬНО публичные API:
`virtual_execution.ExecutionJournal` (экспорт `__all__` H7.5),
`audit_ledger.AuditLedger` / `AuditOperationPolicy` /
`ReconciliationReport` (экспорт `__all__` H7.4),
`audit_ledger.dictionaries` (`V2_ENABLED_LAYERS`, `STATUS_RECONCILED`,
`RECOVERY_*` — ратифицированный доступ Stage 2, тест K3);
`validators` — только косвенно, через принятые пакеты.

### 3.2. Связывание и проверка совместимости (ТЗ §2.3)

Конструктор `ExecutionAuditCoordinator(*, execution_journal, ledger)`
получает УЖЕ созданные объекты и fail-closed проверяет:

1. `execution_journal` — `isinstance` РЕАЛЬНОГО публичного класса
   `virtual_execution.ExecutionJournal` (произвольные подмены,
   duck-typing stub'ы и двойники с подменённым `__name__` класса
   отклоняются — тест №15);
2. `ledger` — `isinstance` РЕАЛЬНОГО публичного класса
   `audit_ledger.AuditLedger`;
3. политика Ledger'а — РОВНО `ap_v2_execution` + `V2_ENABLED_LAYERS` +
   `verify_layer_record_sha256=True`: `ledger.config_sha256`
   сравнивается с `audit_config_sha256` РЕФЕРЕНСНОЙ v2-политики,
   собранной тем же публичным конструктором `AuditOperationPolicy`.
   Детерминизм формулы N-22 доказан Stage 2 (тест K8): одинаковые
   (версия, слои, verify) дают РОВНО одинаковый hash; v1/произвольные
   метки/иные наборы/`verify=False` — РАЗНЫЙ. Равенство discriminирует
   РОВНО v2-совместимость через публичный API — без изменения
   `audit_ledger` и без дублирования формулы в glue. Подменить v1 на
   v2 «незаметно» невозможно (тесты №2, №15);
4. `ledger.recovery_status ∈ {RECOVERED_EMPTY, RECOVERED}` —
   UNRECOVERED-гейт H7.4 обязан быть снят владельцем ДО связывания;
   glue `recover()` САМ НЕ вызывает и новую цепочку НЕ создаёт.

Glue не создаёт H7.5 engine, не создаёт торговые объекты, не включает
исполнение, не встраивается в `ExecutionCompositionRoot` (AST-гейт
запрещённых вызовов — тест №17).

### 3.3. Публичная поверхность координатора

| Элемент | Тип | Семантика |
|---|---|---|
| `deliver()` | метод | единственная операция протокола доставки (§3.4); повторные вызовы безопасны (ТЗ §2.6) |
| `state` | property (read-only) | РОВНО `READY` \| `QUARANTINED` (§9) |
| `watermark` | property (read-only) | in-memory watermark (стартово −1; НЕ источник истины) |
| `quarantine_reason` | property (read-only) | диагностическая причина карантина или None |
| `last_reconcile_status` | property (read-only) | статус последней УСПЕШНОЙ сверки (`RECONCILED` или None) |
| `execution_journal`, `ledger` | properties (read-only) | связанные РЕАЛЬНЫЕ объекты (диагностика владельца) |
| `DeliveryResult` | frozen dataclass | `delivered_records`, `journal_count`, `watermark_after`, `reconcile_status` (РОВНО `RECONCILED`), `reconcile_report` (verbatim `ReconciliationReport` H7.4), `state` |

Модель ошибок glue (`errors.py`, закрытая иерархия, корень
`ExecutionAuditGlueError`): `GlueCompatibilityError` (отказ
связывания), `GlueStateError` (доставка в QUARANTINED),
`GlueProtocolError` (нарушение протокола, выявленное glue),
`GlueReconcileStatusError` (сверка вернула статус ≠ RECONCILED).
Исключения публичных API H7.4/H7.5 (`AuditInputError`,
`AuditEvaluationError`, `AuditStateError`, …) НЕ оборачиваются и НЕ
подменяются — распространяются к вызывающему коду КАК ЕСТЬ (ТЗ §2.8
«передать ошибку вызывающему коду»).

### 3.4. Протокол доставки (ТЗ §2.4/§2.7; IMPLEMENTATION_SPECIFICATION §6)

`deliver()` — ровно ратифицированный протокол, без собственных
реализаций дедупликации и без собственных правил содержимого записей:

1. `records = execution_journal.all_records()` — ЕДИНСТВЕННЫЙ источник
   истины, fresh-чтение при КАЖДОМ вызове; glue не кеширует записи;
2. структурная проверка glue: форма ответа (Sequence of Mapping; None
   НЕ трактуется как пустой журнал) и непрерывность `record_index`
   0..n-1 — доставляется ТОЛЬКО непрерывный суффикс; дыра/смещение →
   GlueProtocolError ДО первого append (предотвращение перманентного
   MISMATCH_DIGEST — CORRECTION A.1 A'; EI-T1);
3. суффикс (`record_index > watermark`) передаётся VERBATIM, без
   переупаковки/фильтрации/сортировки, В ПОРЯДКЕ `all_records()`:
   `ledger.observe_many("EXECUTION", suffix)` (включая `recovery_ack`
   с `rid=None`; порядок суффикса == порядок `record_index` == порядок
   chain — T-1/EI-T1d);
4. `report = ledger.reconcile(execution_journal)` — после КАЖДОЙ (в т.ч.
   пустой) порции; доингест хвоста и полнота — принятый механизм H7.4,
   НЕ glue;
5. `report.status` обязан быть РОВНО `RECONCILED` (ТЗ §2.7); любой
   иной статус (`MISMATCH_DIGEST` / `MISMATCH_COUNT` /
   `SOURCE_UNAVAILABLE`) — проблема целостности канала → quarantine +
   GlueReconcileStatusError без интерпретации причины и без
   «автоматического лечения»;
6. ТОЛЬКО после успешной сверки: `watermark = len(records) − 1`
   (после RECONCILED chain отражает РОВНО полный журнал:
   `source_count == observed_count == len(records)`); пустой журнал →
   watermark остаётся −1.

Таймеров, фоновых потоков, wall-clock и повторов по расписанию НЕТ
(AST-гейты: запрещённые импорты `threading`/`asyncio`/`sched`/
`datetime`/`time`/`random` — тест №17).

### 3.5. Watermark и replay (ТЗ §2.5/§2.9)

- watermark — in-memory переменная экземпляра координатора, РОВНО ОДНА
  на связанный экземпляр ExecutionJournal, стартово −1;
- watermark НЕ источник истины: источник — `all_records()`, который
  glue перечитывает при каждом `deliver()`; watermark двигается ТОЛЬКО
  после подтверждённой успешной сверки; при любой ошибке watermark НЕ
  двигается;
- повторная доставка уже наблюдавшихся записей безопасна благодаря
  СУЩЕСТВУЮЩЕЙ дедупликации H7.4 `(layer, record_sha256)` → no-op
  (возврат РОВНО ранее записанной AuditRecord; chain не растёт) —
  собственная реализация дедупликации в glue ОТСУТСТВУЕТ;
- неопределённый результат доставки (Ledger успел принять часть
  записей, glue получил ошибку до обновления watermark) закрывается
  повторной доставкой: повторное чтение `all_records()` + суффикс от
  несдвинутого watermark; дедуп «съедает» уже принятые записи —
  exactly-once семантика chain доказана тестом №6b (hash-дефект копии
  в середине пакета → инцидент H7.4 → replay РЕАЛЬНОГО журнала →
  последовательность chain РОВНО (r0, r1, r2) без дублей, RECONCILED);
- перезапуск процесса → watermark потерян → полная повторная доставка
  при первом `deliver()` нового координатора над той же парой (EJ,
  Ledger) — дедуп делает её no-op (тест №6a);
- никакой долговременной базы, файла состояния или manifest НЕТ;
  восстановление после перезапуска НЕ обещается (H7.6);
- атомарная транзакция EJ↔Ledger НЕ заявляется и видимость атомарности
  НЕ создаётся (§2.9); согласование — идемпотентная доставка + сверка.

### 3.6. Fail-closed и quarantine (ТЗ §2.8)

При ЛЮБОЙ ошибке структурной проверки (форма ответа, непрерывность
`record_index`), доставки (`observe_many`) или сверки (`reconcile`,
статус ≠ RECONCILED), а также при отказе `all_records()`:

1. дальнейшая доставка через ДАННЫЙ экземпляр прекращается —
   состояние РОВНО `QUARANTINED` (терминальное для экземпляра);
2. диагностическая причина сохраняется (`quarantine_reason` — строка с
   типом/сообщением ошибки или статусом и честными дайджестами/
   счётчиками);
3. ошибка передаётся вызывающему коду: исключения H7.4/H7.5 — КАК ЕСТЬ
   (`raise` без обёртывания), собственные — GlueProtocolError /
   GlueReconcileStatusError;
4. НЕТ: авто-исправления журнала, изменения записей источника,
   авто-повторов, автоматического восстановления/снятия карантина;
5. quarantine касается ТОЛЬКО glue-канала: H7.5 и его движок не
   затрагиваются (glue не вызывает ни одной мутирующей операции H7.5 —
   тест №17); состояние связанного Ledger'а не откатывается
   (записи-факты, принятые до ошибки, остаются валидными фактами
   chain);
6. восстановление канала — ТОЛЬКО отдельное действие владельца после
   диагностики: новый экземпляр координатора над той же парой (EJ,
   Ledger); автоматической процедуры снятия карантина НЕ существует
   (тест №10 фиксирует и запрет доставки карантинного экземпляра, и
   владельческий путь восстановления новым экземпляром).

---

## 4. Тесты Stage 3 (ТЗ §4: 17 обязательных сценариев) и результаты

Источники записей: РЕАЛЬНЫЕ verbatim-записи ExecutionJournal из
РЕАЛЬНЫХ прогонов движка H7.5 — фикстура `h75_corpus`
(`execution_audit_glue/tests/conftest.py`) на задокументированных
тест-механизмах H7.5 (H75Stack/composition.run в обоих режимах
драйвера; публичный `record_risk_phase_view_failure`; настоящий свежий
RiskGate для ED-4; документированная реинъекция `journal._records` —
прецедент `virtual_execution/tests/test_recovery.py:141`; публичный
`recover()`). Синтетические записи, имитирующие реальные журналы, НЕ
создавались; негативные тесты используют КОНТРОЛИРУЕМЫЕ копии записей
(изменение kind/payload/record_index копии) только для проверки
отказов. Фикстура BTW-гейтом требует РОВНО все 11 kind — при недоборе
реальных записей соответствующие доказательства фиксировались бы
BLOCKED/NOT RUN.

| Тест (файл::имя) | Сценарий ТЗ §4 | Результат |
|---|---|---|
| test_glue_stage3_delivery::test_T01_binding_accepts_real_ej_and_v2_ledger | №1 | **PASSED** |
| test_glue_stage3_delivery::test_T01b_v2_compatibility_check_is_exact | №1/§2.3 | **PASSED** |
| test_glue_stage3_delivery::test_T02_binding_rejects_v1_ledger | №2 | **PASSED** |
| test_glue_stage3_delivery::test_T03_real_records_delivered_verbatim | №3 | **PASSED** |
| test_glue_stage3_delivery::test_T04_all_11_kinds_pass_delivery | №4 | **PASSED** |
| test_glue_stage3_delivery::test_T05_repeated_delivery_no_duplicates | №5 | **PASSED** |
| test_glue_stage3_delivery::test_T06a_replay_after_restart_safe | №6 | **PASSED** |
| test_glue_stage3_delivery::test_T06b_replay_after_partial_acceptance_safe | №6/§2.9 | **PASSED** |
| test_glue_stage3_delivery::test_T07_full_reconcile_reconciled | №7 | **PASSED** |
| test_glue_stage3_delivery::test_T11_source_journal_unchanged | №11 | **PASSED** |
| test_glue_stage3_delivery::test_T12_no_sorting_original_order_preserved | №12 | **PASSED** |
| test_glue_stage3_delivery::test_T13_repeated_reconcile_chain_intact | №13 | **PASSED** |
| test_glue_stage3_delivery::test_T14_empty_journal_handled | №14 | **PASSED** |
| test_glue_stage3_delivery::test_CAD1_interleaved_singleton_delivery_after_each_run | §2.6 interleaved | **PASSED** |
| test_glue_stage3_delivery::test_CAD2_batch_post_pass_delivery_after_batch | §2.6 batch | **PASSED** |
| test_glue_stage3_delivery::test_CAD3_repeated_manual_delivery_safe | §2.6 повтор | **PASSED** |
| test_glue_stage3_failclosed::test_T08_digest_mismatch_quarantines | №8 | **PASSED** |
| test_glue_stage3_failclosed::test_T09a_structural_defect_quarantines | №9 | **PASSED** |
| test_glue_stage3_failclosed::test_T09b_index_discontinuity_quarantines | №9 | **PASSED** |
| test_glue_stage3_failclosed::test_T09c_source_response_form_quarantines | №9 | **PASSED** |
| test_glue_stage3_failclosed::test_T10_delivery_forbidden_after_quarantine | №10 | **PASSED** |
| test_glue_stage3_failclosed::test_T15_no_binding_with_substituted_source_or_ledger | №15 | **PASSED** |
| test_glue_stage3_failclosed::test_T16_no_direct_dependencies_between_h74_h75 | №16 | **PASSED** |
| test_glue_stage3_failclosed::test_T17_no_automatic_execution_no_live_api | №17 | **PASSED** |
| test_glue_stage3_failclosed::test_T17b_glue_state_machine_closed_and_manual | §2.6/§2.7/§2.8 | **PASSED** |

**Итого: 25/25 PASSED, 0 FAILED, 0 SKIPPED, 0 BLOCKED.** Каждый из
17 обязательных сценариев покрыт минимум одним тестом (№9 — тремя
путями: дефект копии записи, дыра record_index, форма ответа
источника; №6 — двумя путями: потеря watermark при перезапуске и
частичное принятие до ошибки). BLOCKED/NOT RUN-пунктов НЕТ.

Ключевые содержательные результаты (кроме статусов):
- **№3/№4**: каждая из 11 kind закрытого словаря
  `EXECUTION_RECORD_KINDS` H7.5 проходит полную glue-доставку
  (observe_many → reconcile RECONCILED → verify VERIFIED) на пяти
  РЕАЛЬНЫХ журналах прогонов; payload AuditRecord — бит-в-бит
  verbatim; `recovery_ack` (rid=None) доставлен с сохранением
  None-семантики;
- **№5/№13**: повторные `deliver()` и повторные reconcile — НОЛЬ роста
  chain (дедуп H7.4 + no-op реестра LEDGER-операций OD-15);
- **№6b**: после hash-дефекта копии в середине пакета (Ledger принял
  r0, watermark не двинут, инцидент `ledger_integrity_violation`
  зафиксирован H7.4) replay РЕАЛЬНОГО журнала через новый координатор
  даёт РОВНО (r0, r1, r2) в chain — дедупликация обеспечивает
  exactly-once без какой-либо атомарности (§2.9);
- **№8**: MISMATCH_DIGEST при равных счётчиках (повреждение канала
  цепочкой в обращённом порядке из РЕАЛЬНЫХ записей) →
  GlueReconcileStatusError + QUARANTINED с честными дайджестами в
  причине; EJ не изменён;
- **№10**: три подряд `deliver()` карантинного экземпляра →
  GlueStateError, состояние/причина стабильны, Ledger и EJ не
  изменяются; восстановление — новый экземпляр (действие владельца);
- **№12**: порядок EXECUTION-записей chain == порядок `all_records()`
  EJ бит-в-бит (по record_sha256 и kind); корпус фикстуры ЕСТЕСТВЕННО
  неупорядочен по kind (гейт «корпус обязан быть неупорядочен»
  исключает вырожденный тест);
- **№16/№17**: AST-гейты по всем модулям ядер H7.4/H7.5 (обоюдное
  отсутствие импортов — ED-19) и по всем производственным модулям
  glue (разрешённые import-корни; запрет сети/брокеров/persistence/
  времени/потоков; запрет вызовов run/apply/recover/halt/append/
  ордеров); негатив-инъекции обнаруживаются теми же гейтами.

---

## 5. Среда и команды запуска

| Параметр | Значение |
|---|---|
| Python | **3.11.6** (CPython 3.11.6 — целевая версия ТЗ §6; отдельный venv) |
| pytest | **9.2.0** |
| Платформа | Linux x86_64 (среда исполнителя; в среде владельца эквивалент `py -3.11 …`) |
| Флаги | `-B` (без .pyc) + `-p no:cacheprovider` (без .pytest_cache) |

Команды (из корня репозитория; каждая — НЕЗАВИСИМЫЙ процесс; весь
репозиторий одной pytest-командой НЕ запускался — известные
межмодульные конфликты импортов):

```
python3.11 -B -m pytest -p no:cacheprovider execution_audit_glue/tests/ -q
python3.11 -B -m pytest -p no:cacheprovider audit_ledger/tests/ -q
python3.11 -B -m pytest -p no:cacheprovider virtual_execution/tests/ -q
python3.11 -B -m pytest -p no:cacheprovider virtual_position/tests -q
python3.11 -B -m pytest -p no:cacheprovider risk_gate/tests -q
python3.11 -B -m pytest -p no:cacheprovider signal_interpretation/tests -q
python3.11 -B -m pytest -p no:cacheprovider decision_stream/tests -q
python3.11 -B -m pytest -p no:cacheprovider runtime_orchestration/tests -q
python3.11 -B -m pytest -p no:cacheprovider decision_engine/tests -q
python3.11 -B -m pytest -p no:cacheprovider audit_ledger/tests/test_group_j_execution_schema.py -q
python3.11 -B -m pytest -p no:cacheprovider audit_ledger/tests/test_group_k_policy_v2.py -q
```

---

## 6. Результаты прогонов (фактические; exit code каждого прогона = 0)

| Suite (§6 ТЗ) | passed | failed | skipped | Примечание |
|---|---|---|---|---|
| `execution_audit_glue/tests` (НОВЫЙ) | **25** | 0 | 0 | T01–T17b + CAD1–CAD3; §4 ТЗ |
| └ отдельный прогон Stage 1-гейта | **15** | 0 | 0 | `test_group_j_execution_schema.py` (J1–J15) |
| └ отдельный прогон Stage 2-гейта | **14** | 0 | 0 | `test_group_k_policy_v2.py` (K1–K14) |
| `audit_ledger/tests` (14 test-файлов) | **145** | 0 | 0 | H7.4 НЕ изменён; suite без изменений (включая J и K) |
| `virtual_execution/tests` | **312** | 0 | 0 | H7.5 НЕ изменён; suite без изменений |
| `virtual_position/tests` | **207** | 0 | 0 | защищённая регрессия |
| `risk_gate/tests` | **93** | 0 | 0 | защищённая регрессия |
| `signal_interpretation/tests` | **53** | 0 | 0 | защищённая регрессия |
| `decision_stream/tests` | **62** | 0 | 0 | защищённая регрессия |
| `runtime_orchestration/tests` | **85** | 0 | 0 | защищённая регрессия |
| `decision_engine/tests` | **180** | 0 | 0 | защищённая регрессия |
| **Итого (без двойного счёта J/K)** | **1162** | 0 | 0 | 25 + 145 + 312 + 207 + 93 + 53 + 62 + 85 + 180 |

Результаты каждого нового теста — таблица раздела 4. Ни один статус
не объявлен без реального выполнения. Пост-проверки §6 ТЗ — см. §7.

---

## 7. Доказательства неизменности принятых слоёв и чистоты поставки

1. **SHA-256 H7.4/H7.5 до/после (ТЗ §6):** все файлы `audit_ledger/`
   и `virtual_execution/` (53 файла, исключая `__pycache__`)
   поименованы и хешированы ДО начала изменений (база `db780898…`) и
   ПОСЛЕ завершения всех работ: побитовая идентичность — **53/53 OK**
   (`sha256sum`-манифесты до/после идентичны; манифест-файл контроля
   сохранён в материалах исполнителя). Прочие запрещённые к
   изменению пакеты (`virtual_position/`, `risk_gate/`,
   `signal_interpretation/`, `decision_stream/`,
   `runtime_orchestration/`, `decision_engine/`) — без изменений по
   `git status --porcelain`.
2. **`git status --porcelain`** на базовом commit `db780898…` = РОВНО
   `?? execution_audit_glue/` (+ `STAGE_3_REPORT/`): ни одного
   изменённого/удалённого файла принятых поставок; корневой
   `SHA256_MANIFEST.txt` НЕ перезаписывался; принятые архитектурные
   документы и предыдущие отчёты (в т.ч. STAGE_1_REPORT/,
   STAGE_2_REPORT/) — без изменений.
3. **`git diff --check`** — пусто.
4. **`__pycache__` / `.pytest_cache`** — отсутствуют в репозитории
   после прогонов (флаги `-B` + `-p no:cacheprovider`; проверено
   `find` по всем деревьям; в ZIP не включаются).
5. **AST-гейты изоляции (тест №16):** `audit_ledger/**` — 0 импортов
   `virtual_execution`; `virtual_execution/**` — 0 импортов
   `audit_ledger` (скан по всем .py ядрам обоих пакетов; тесты
   пакетов не сканируются — запрет действует на ядра).

---

## 8. Совместимость и границы активации

### 8.1. v1/v2-совместимость (наследие Stage 2 — не тронуто)

- v1-семантика H7.4 не изменилась: glue связывается ТОЛЬКО с
  РОВНО `ap_v2_execution` + `V2_ENABLED_LAYERS`; v1-Ledger и любая
  иная метка отклоняются на связывании (тесты №2/№15) — ДО любых
  операций доставки, с НУЛЁМ побочных эффектов;
- glue не вводит третьей политики, не меняет формулу
  `audit_config_sha256` и не добавляет новых имён экспорта в принятые
  пакеты; референсная v2-политика собирается публичным конструктором
  `AuditOperationPolicy` (без дублирования формулы N-22).

### 8.2. Изоляция старых цепочек

- glue не создаёт AuditLedger и не привязывается к непустой чужой
  цепочке молча: совместимость pre-existing chain с источником
  доказывает первая сверка — любое расхождение (записи chain, которых
  нет в источнике; иной порядок) → MISMATCH_*/QUARANTINED (fail-closed);
- повторный ручной вызов доставки и рестарт-канал над той же парой
  (EJ, Ledger) легальны и не создают ни дублей, ни новой цепочки
  (тесты №5/№6a/CAD3).

### 8.3. EXECUTION не включён в эксплуатацию; live API нет

- glue доставляет записи ВИРТУАЛЬНОГО ExecutionJournal в АУДИТ-цепочку
  (audit-наблюдение); ни один путь glue не инициирует исполнение:
  AST-гейт №17 запрещает вызовы `run`/`fill_outstanding_orders`/
  `resolve_incomplete_fill`/`process_allowed_decision`/`apply`/
  `on_reset`/`recover`/halt-resume-примитивов/ордерных операций во
  ВСЕХ производственных модулях glue;
- запрещены импорты сети/брокеров (`socket`/`ssl`/`urllib`/`http`/
  `requests`/`ccxt`/`alpaca`/`ibapi`/`binance`/…), процессов,
  файловой персистентности, времени/случайности (тест №17);
- режимные маркеры (`VIRTUAL EXECUTION ONLY`, `NO LIVE ORDERS`)
  присутствуют в каждом производственном модуле glue;
- никаких торговых вычислений, оптимизации стратегии и изменения
  параметров — glue не содержит ни одного такого пути.

---

## 9. Все состояния координатора (ТЗ §7)

Закрытый словарь состояний — РОВНО два значения (`STATE_READY` /
`STATE_QUARANTINED`); третьих состояний НЕТ (никакого «частичного
карантина» и никакого «авто-восстановления»):

| Состояние | Переходы | Доступные операции | Семантика |
|---|---|---|---|
| `READY` | стартовое после успешного связывания; сохраняется после каждой успешной `deliver()` | `deliver()`; read-only диагностика | канал доставляет; watermark — индекс последней успешно сверенной порции; `quarantine_reason` = None; `last_reconcile_status` = `RECONCILED` после первой успешной сверки, до этого None |
| `QUARANTINED` | из `READY` при ЛЮБОЙ ошибке структурной проверки/доставки/сверки (терминальное для экземпляра) | НЕТ доставки (`deliver()` → `GlueStateError`); read-only диагностика | канал остановлен; `quarantine_reason` содержит диагностическую причину (тип/сообщение ошибки или статус сверки с честными дайджестами/счётчиками); Ledger/EJ не изменяются отказами доставки; восстановление — ТОЛЬКО отдельное действие владельца после диагностики (новый экземпляр координатора над той же парой (EJ, Ledger)); автоматического снятия карантина НЕ существует |

Инвариант перехода: `READY → QUARANTINED` возможен в любой момент
доставки; обратных переходов НЕТ. Состояние не зависит от времени
(никаких таймеров) — только от фактов операций.

---

## 10. Протокол replay и watermark (ТЗ §2.5/§2.6/§2.7/§2.9 — сводка)

1. **watermark** — in-memory, per-экземпляр координатора, стартово −1;
   НЕ источник истины (источник — `all_records()`, перечитывается при
   каждом `deliver()`); НЕ журналируется, НЕ персистентен; glue не
   создаёт файла состояния/manifest/базы.
2. **Обновление watermark** — ТОЛЬКО после `deliver()`, завершившегося
   РОВНО `RECONCILED`: watermark := len(records) − 1 (индекс последней
   записи журнала; −1 для пустого журнала). При любой ошибке watermark
   НЕ двигается.
3. **Порция доставки** — непрерывный суффикс `record_index > watermark`
   в порядке `all_records()`, VERBATIM; сортировка/фильтрация/
   переупаковка запрещены; `recovery_ack` (rid=None) доставляется.
4. **Reconcile cadence** — после КАЖДОЙ порции (включая пустую):
   `ledger.reconcile(execution_journal)`; РОВНО `RECONCILED` —
   единственное успешное состояние; любой иной статус — QUARANTINED +
   GlueReconcileStatusError.
5. **Replay при неопределённом результате** — неопределённый исход
   (ошибка после частичного принятия Ledger'ом) не отличим glue от
   чистого отказа; защита — идемпотентность: повторное чтение
   `all_records()` и повторная доставка суффикса от несдвинутого
   watermark; существующая дедупликация H7.4 `(layer, record_sha256)`
   делает повтор no-op (exactly-once chain — тест №6b); НИКАКИХ
   повторных исполнений операций движка H7.5 (glue не вызывает
   `fill_outstanding_orders`/`apply`/`on_reset`/`recover` — тест №17).
6. **Replay после перезапуска процесса** — watermark потерян; первый
   `deliver()` нового координатора над той же парой (EJ, Ledger)
   доставляет весь журнал повторно; дедуп «съедает» повторы; результат
   — RECONCILED, НОЛЬ роста chain (тест №6a). Долговременное
   восстановление НЕ обещается — H7.6.
7. **Cadence владельца (ТЗ §2.6)** — glue не самодеятелен: доставку
   вызывает внешний владелец после завершения каждого `run()`
   (interleaved — после каждого singleton `run([event])`;
   batch_post_pass — после завершения batch); повторный ручной вызов
   разрешён и безопасен; glue не встроен в `ExecutionCompositionRoot`;
   порядок между независимыми EJ/PJ не доказывается (PI-2 NOT COVERED
   — сохранён дословно).

---

## 11. Ограничения, остающиеся для Stage 4 и H7.6 (честно, дословно)

**Stage 4 (восемь EI-GATE доказательств — НЕ выполнены в Stage 3 и не
объявлены выполненными):**

1. Доставка = журнал (полнота/порядок) на случайном реальном прогоне
   entry+exit в обоих режимах драйвера;
2. Дефект хеша — полный acceptance-сценарий с контролируемой инъекцией;
3. Порядок-негатив (перемешанная доставка → воспроизводимый
   MISMATCH_DIGEST);
4. Idempotent restart (повторы observe_many/reconcile как
   acceptance-доказательство);
5. RESET-сквозняк (полный RESET-прогон через glue);
6. Recovery-сквозняк (recovery-прогон H7.5 через glue);
7. Границы изоляции (v1-негативы, fallback-классификатор,
   бит-сравнение формул принятых слоёв);
8. Гипотеза H5 — пункт НЕ ЗАЯВЛЯЕТСЯ до прохождения TOBL-гейтов
   (формулировки порядка — только «порядок доставки», EI-T1d).

Локальные тесты Stage 3 доказательную силу EI-GATE не имеют и ни один
пункт не заменяют (CORRECTION A2).

**Архитектурные ограничения, сохраняющиеся после Stage 3:**

- PI-2 cross-journal global ordering EJ↔PJ = NOT COVERED дословно;
  watermark — per-экземпляр; взаимный порядок в chain = факт доставки;
- атомарность между ExecutionJournal и AuditLedger ОТСУТСТВУЕТ и не
  заявляется; смерть процесса в окне «после journal.append, до commit»
  Ledger — NOT PROVEN (fault-injection доказательств нет; сценарий
  15(в)); линия защиты — recover() из СОБСТВЕННОГО AuditJournal
  (действие владельца);
- in-memory watermark — НЕ долговременное хранилище; полный
  process-restart recovery (протокол сверения журнала/chain при
  старте, персистентность watermark) — H7.6;
- один координатор связан с РОВНО одним экземпляром ExecutionJournal;
  reconcile — whole-layer сверка принятого H7.4 протокола; агрегация
  нескольких EJ на один Ledger (per-rid сверка/мультиканал) — за
  границами Stage 3 и должна быть решена владельцем отдельно, если
  потребуется;
- восстановление после QUARANTINED — только владельческое (новый
  экземпляр координатора после диагностики); авто-снятия нет;
- EXECUTION остаётся аудируемым слоём: боевая эксплуатация, live
  orders и real money — ЗАПРЕЩЕНЫ (не входит ни в Stage 3, ни в
  последующие EI-GATE пункты).

---

## 12. Итоговый статус

**READY FOR STAGE 3 AUDIT**

Основания: (а) РОВНО разрешённый состав изменений — новый пакет
`execution_audit_glue/` (6 файлов, 1972 строки) + папка отчёта
Stage 3; (б) H7.4/H7.5 побитово не изменены (53/53 SHA-256 до/после);
(в) 25/25 новых тестов PASSED на РЕАЛЬНЫХ verbatim-записях H7.5,
17/17 обязательных сценариев ТЗ §4 покрыты; (г) вся защищённая
регрессионная матрица зелёная (1162 passed / 0 failed / 0 skipped);
(д) `git diff --check` пуст; `__pycache__` отсутствует; корневой
manifest не перезаписан; (е) EI-GATE (Stage 4) не выполнялся и не
объявляется выполненным; интеграция НЕ объявляется окончательно
принятой.

Не писать ACCEPTED. Не заявлять, что Stage 4 пройден. Не заявлять,
что интеграция окончательно принята.
