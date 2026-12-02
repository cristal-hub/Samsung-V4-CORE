# SAMSUNG V4 — STAGE H.6.2
# PROTECTED_BASELINE_REPORT — ОТЧЁТ О ЗАЩИЩЁННОЙ БАЗЕ

**Дата:** 2026-12-02.
**Назначение:** зафиксировать исходную базу исследования H.6.2,
метод её верификации (включая честное описание ограничений),
изученные файлы и подтверждение того, что исследование НЕ изменило
ни одного принятого компонента.

---

## 1. Фиксация исходного HEAD

Заданием H.6.2 зафиксирован исходный HEAD:

```
93e8f10b7bc334817949759887819b0b9b6bcc82   (ветка main, репозиторий cristal-hub/Samsung-V4-CORE)
```

Это состояние репозитория после приёмки и публикации владельцем
коррекции H.6.1.3 (коммит коррекции H.6.1.2 опубликован 2026-12-01;
коррекция H.6.1.3 доставлена ZIP-пакетом
`SAMSUNG_V4_STAGE_H6_1_3_FINAL_STATE_ERROR_ORDERING.zip` и применена
владельцем — см. README_STAGE_H6.md, шапка).

## 2. Метод верификации рабочей копии (честное описание)

Исполнитель работает в изолированной песочнице БЕЗ доступа к
сетевому Git и без git-метаданных репозитория владельца
(`.git` отсутствует в рабочей копии песочницы — прямой запуск
`git rev-parse` невозможен). Поэтому эквивалентность рабочей копии
состоянию HEAD `93e8f10b…` установлена КОСВЕННО, тремя независимыми
проверками:

1. **Побитовое совпадение с принятой поставкой H.6.1.3.** Рабочая
   копия собрана из зафиксированной эталонной базы H.6.1.1 + дельта
   H.6.1.2 + дельта H.6.1.3; все 11 файлов дельты H.6.1.3 побитово
   совпали с содержимым принятого ZIP
   `SAMSUNG_V4_STAGE_H6_1_3_FINAL_STATE_ERROR_ORDERING.zip`
   (проверено sha256 каждого файла).
2. **Совпадение SHA-256 якорей с опубликованными значениями:**
   `decision_engine/decision_engine.py` =
   `a4e3f529cc7f5ec716d3b65b0f9a3d742e250a067681e0d82031a4cab82a404d`
   (CHANGE_REPORT_H6.md §11.4, H.6.1.3); якоря H.2/H.3/H.5 из
   H6_SOURCE_CONTRACT_MAP.md §7 (strategy_api.py =
   `94330280…`, model.py = `41da2575…0871090`, instance.py =
   `f614a0d3…`, events.py = `d0d6d119…`, dispatcher.py =
   `f2701953…`, event_loop.py = `5e412a27…`) — все совпали.
3. **Тестовые эталоны H.6.1.3 воспроизведены ровно:** H.6 = 180
   passed; H.2 = 159 passed + 1 skipped; H.3 = 150 passed; H.5 =
   85 passed (Python 3.12.16; фактические прогоны в песочнице,
   pytest).

**Ограничение:** косвенная верификация не заменяет `git rev-parse`.
Если владелец обнаружит расхождение HEAD в своём репозитории —
настоящая поставка подлежит перепроверке против фактического
дерева (все выводы H.6.2 опираются только на контракты кода, чьи
SHA-256 зафиксированы ниже; расхождение в ПОЧТОВЫХ/служебных
файлах на выводы не влияет).

## 3. Изученные файлы (исследование читало исходники, не только README)

**Документация:**
* `SAMSUNG_V4_STAGE_H6_ARCHITECTURE/` — все 9 документов
  (README_H6_ARCHITECTURE, TZ_DRAFT, SEMANTICS_MATRIX,
  ACCEPTANCE_MATRIX, GAP_AND_RISK_REGISTER, SOURCE_CONTRACT_MAP,
  PROTECTED_BASELINE_REPORT, H6_0_1_CHANGE_REPORT,
  H6_0_2_FINAL_CORRECTION_REPORT);
* `SAMSUNG_V4_STAGE_H6_IMPLEMENTATION/` — README_STAGE_H6,
  CHANGE_REPORT_H6 (включая §8/§10/§11 — H.6.1.1/1.2/1.3),
  IMPLEMENTATION_REPORT_H6, H6_1_2_FINAL_CORRECTION_REPORT,
  H6_1_3_FINAL_CORRECTION_REPORT, TEST_RESULTS_H6,
  TEST_RUN_INSTRUCTIONS, PREVIOUS_STAGES_IMMUTABILITY_REPORT,
  SHA256_MANIFEST;
* `SAMSUNG_V4_STAGE_H5_IMPLEMENTATION/README_STAGE_H5.md` (границы
  H.5, T-1, T-2/T-2.1, fixture policy);
* `SAMSUNG_V4_STAGE_H2_INTEGRATED_VERIFIED/` — README_STAGE_H2
  (структура, identity, якоря), перечни спецификаций
  (STRATEGY_DEFINITION_SCHEMA, PARAMETER_PROFILE_SCHEMA,
  BLOCK_REGISTRY_SPECIFICATION, ACTIVE_SELECTION_SPECIFICATION,
  STRATEGY_PASSPORT_SPECIFICATION);
* `SAMSUNG_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/` —
  README_STAGE_H3, RUNTIME_API_SPECIFICATION (snapshot/restore v2),
  STATE_AND_LIFECYCLE_SPECIFICATION, EVENT_PROCESSING_SPECIFICATION;
* `README_CORE_BASELINE.md` (правила проекта, FORCE_TRADE).

**Код (прочитан полностью или по ключевым контрактам):**
* `decision_engine/` — все 11 модулей + `__init__.py`
  (DecisionEngine.decide: полный порядок и три обработчика ошибок
  с порядком H.6.1.3; DecisionResult/модель; DecisionConfig;
  DecisionInputAdapter; DecisionState; DecisionJournal; errors);
* `runtime_orchestration/` — все 9 модулей (assembler: 9 шагов;
  lifecycle_controller: activate/reinitialize; dispatcher:
  DispatchOutcome и гейт ACTIVE; event_loop: T-1/T-2.1;
  run_registry: RunSpec 13 полей; bar_source; instrument_directory;
  errors; `__init__` — границы H.5);
* H.3 `strategy_runtime/` — instance.py (идентичность, 10 проверок,
  execution_trace, state_payload, snapshot/restore, RESET),
  events.py, manager.py (4-составный ключ), lifecycle.py, identity.py,
  blocks.py, errors.py;
* H.2 — strategy_definitions/model.py (схема Definition),
  parameter_profiles/ (validate.py → ValidatedProfile),
  block_registry/ (registry.py, BlockRegistration.outputs),
  strategy_passports/ (builder/verify), active_selection/ (manager,
  приоритет INSTRUMENT→GLOBAL), validators/ (canonical, immutability,
  ids, require);
* Stage A `candidate/strategy_api.py` (ParamSpec, normalize,
  config_hash, ActivationMode.REGRESSION_ONLY).

Все ссылки вида файл:строки в документах H.6.2 проверены на рабочей
копии (выборочно — повторным чтением диапазонов: dispatcher.py:64-87,
event_loop.py:89-97, run_registry.py:109-127, instance.py:185-199 и
756-790, decision_engine.py:428-592, decision_state.py:143-175,
decision_journal.py:37-134).

## 4. Подтверждённые публичные API, на которые опирается архитектура

| API | Источник | Использование в H.6.2 |
|---|---|---|
| `DecisionEngine.decide(DecisionInput) -> DecisionResult|None` | decision_engine.py:428-592 | единственная точка решений; downstream потребляет РЕЗУЛЬТАТ |
| `DecisionEngine.journal/.state/.decision_config_sha256/...` | decision_engine.py:210-254 | чтение журнала/состояния/identity |
| `DecisionResult.as_dict()` + 17 полей | decision_model.py:281-328 | основа DC-1/DC-5 |
| `DecisionJournal` (4 вида записей, digest, journal_for) | decision_journal.py | DC-1/DC-2/DC-4; replay |
| `DecisionState.snapshot()/is_suspended()/suspension_reason()/on_reset()` | decision_state.py:143-193 | DC-2/DC-3 |
| `DecisionInputAdapter.align/build_input/reset_cursor` | decision_input.py | glue-цикл поставки решений в Reader |
| `DispatchOutcome`, `EventLoopResult`, `deterministic_stream_merge` | dispatcher.py:64-87; event_loop.py:89-97, 100-178 | порядок потока downstream = порядок H.5 |
| `RuntimeLifecycleController.activate/reinitialize` | lifecycle_controller.py:78-132 | lifecycle — только владелец |
| `RunSpec` (13 полей) | run_registry.py:109-127 | run-identity в родословной DC-9 |
| `instance.execution_trace()/state_payload()` | instance.py:756-790 | прецеденты append-only и источника цены [V-3] |
| `canonical_sha256/deep_freeze/validate_json_value` | H.2 validators/ | конвенции DC |

## 5. SHA-256 якоря защищённых компонентов (зафиксированы ДО начала работ)

Полный базлайн — 354 файла (candidate/, H.2, H.3,
runtime_orchestration/, decision_engine/, документы H.6
ARCHITECTURE+IMPLEMENTATION, документы H.5 IMPLEMENTATION) зафиксирован
исполнителем до создания документов H.6.2. Ключевые якоря:

```
94330280e6c64c84aad8c75f1c4bd2099624b8b477e4e7682646ad266b33d3ee  candidate/strategy_api.py
41da257508c9867862f36947e54f93f9d095202a768cd3250cb3222020871090  H.2 strategy_definitions/model.py
f614a0d38be184595c2581559fb6f051b59f4e14a95e7832584b3c05bc1770fb  H.3 strategy_runtime/instance.py
d0d6d1197ea4e03f0a98dcee9a4237e814372ec72f129bf6e67a45d590b6df19  H.3 strategy_runtime/events.py
f27019535a5dbda06e2ae186f1aa6841208eb83181b866a2d26ba0a995578c2a  H.5 runtime_orchestration/dispatcher.py
5e412a27146086a8b15702a543b898d313df72bc11893da5e74dd7150abf237a  H.5 runtime_orchestration/event_loop.py
1191a54f946be1beb47f24ed25c521e3a55ccabd00f1c97fe168cbaf8460d9ef  H.5 runtime_orchestration/assembler.py
130bbccb01f7f2f594f071d0f3002ee7d5729fbf5f6077a196eb5caac7cd70bf  H.5 runtime_orchestration/lifecycle_controller.py
c05a5025f56964bdf57d16e06c960d610db16c8ede30b137120b86748e5ecfdc  H.5 runtime_orchestration/run_registry.py
a4e3f529cc7f5ec716d3b65b0f9a3d742e250a067681e0d82031a4cab82a404d  H.6 decision_engine/decision_engine.py
cab1bbd5635e990d4e5a04841bf18c83cb948161868a5cce01107ef5f8f5c45c  H.6 decision_engine/decision_model.py
3864b3bf74a62d6f57c5b3666c592d983187fd07b8d0fb0850cb061f1261b472  H.6 decision_engine/decision_state.py
94513b8c4bcdf6eb58c40692243bb1811d59e51c8da7b26baef6731cacd6c776  H.6 decision_engine/decision_journal.py
d09ab8f688a868545c4fa75dbc9f8e48227006f6351c1cd2905308327aacd8b2  H.6 decision_engine/decision_input.py
efd50e5bdd42323c3cec92032ac8c8863fff109d5cd1ca591e3fa774ac6b8d27  H.6 decision_engine/decision_config.py
db1a476dbf462f25dc9bd4442f9d7bcf89e4090f18d7fe6aa009f47b37afe375  H.6 decision_engine/errors.py
```

## 6. Подтверждение отсутствия изменений (итоговая проверка)

Метод: сравнение SHA-256 каждого файла защищённых компонентов ПОСЛЕ
завершения всех работ с базлайном раздела 5.

Результат: **354/354 файлов совпали побитово; 0 изменений.**

Единственное добавление в дерево репозитория — новая папка
`01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H6_2_ARCHITECTURE/`
с десятью документами настоящей поставки. Ни один другой путь не
создавался и не изменялся. Python-код не добавлялся и не изменялся;
зависимости не устанавливались; GitHub не затрагивался; коммитов/веток
не создавалось.

Проверка защищённых компонентов по списку задания §6:

| Компонент | Статус |
|---|---|
| `candidate/` | без изменений (SHA-256 сверка) |
| `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/` | без изменений |
| `Samsung_V4_STAGE_H3/` | без изменений |
| `runtime_orchestration/` | без изменений |
| `decision_engine/` | без изменений (включая принятый H.6.1.3) |
| Документы H.6.0 (SAMSUNG_V4_STAGE_H6_ARCHITECTURE/) | без изменений |
| Код/документы H.6.1 (SAMSUNG_V4_STAGE_H6_IMPLEMENTATION/) | без изменений |

## 7. Что будущие стадии обязаны сохранять неизменным

Stage A; H.2 (включая схему Definition и единственную систему
валидации профилей); H.3 (включая lifecycle-таблицу и append-only
execution_trace); H.5 (включая exactly-one-outcome-per-event и
порядок T-2.1); H.6.0–H.6.1.3 (включая acceptance-матрицу 146
сценариев и все регрессионные тесты); публичные API всех принятых
пакетов. Любое изменение — только отдельным согласованным ТЗ
владельца (README_CORE_BASELINE.md, правило 2).

## 8. Проверка после коррекции H.6.2.1 (Documentation Consistency Correction)

Коррекция H.6.2.1 (2026-12-02) выполняла ТОЛЬКО документационную
синхронизацию внутри
`01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H6_2_ARCHITECTURE/`:

* изменены: `README_H6_2_ARCHITECTURE.md`, `DOWNSTREAM_ARCHITECTURE.md`,
  `DATA_CONTRACTS.md`, `SAFETY_AND_STATE_MODEL.md`,
  `IMPLEMENTATION_ROADMAP.md`, `GAP_AND_RISK_REGISTER.md`,
  `OPEN_DECISIONS.md`, настоящий файл, `CHANGE_REPORT.md`,
  `SHA256_MANIFEST.txt`;
* добавлен: `OWNER_DECISIONS_H6_2_1.md` (итоговая фиксация решений
  владельца V-8=A, V-9=B, V-12=A, V-11=ACCEPT);
* повторная сверка защищённой базы ПОСЛЕ правок: **354/354 файлов
  побитово совпадают с базлайном раздела 5 — 0 изменений**;
* .py-файлы, тесты, контракты и acceptance-матрицы не изменялись
  и не добавлялись; существующие реализации H.2/H.3/H.5/
  H.6.0–H.6.1.3 не затронуты; H.7.0 не начиналась; никакие файлы
  вне указанного каталога H.6.2 не изменялись и не удалялись.
