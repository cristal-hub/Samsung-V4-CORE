# STRATEGY ARCHITECTURE & SELECTOR — ОТЧЁТ О ВЫПОЛНЕНИИ

Стадия: STRATEGY ARCHITECTURE & SELECTOR (полный аудит + реализация +
интеграция + регрессионное тестирование).

Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY. Никакой сети, никакого брокера,
никакого реального исполнения — по построению и по проверкам.

Базовый коммит main: `f9c55b79b84e34839a79007d0eee94f3f04a3580`
(проверен фактически перед началом работы; совпадает с указанным в
постановке задачи). Ветка: `feature/strategy-architecture-selector`.
PR #3 (`correction/owner-01-fixed`) и PR #4
(`integration/correction-01-main-2026-12-18`) не слиты и не изменены.

---

## 1. АРХИТЕКТУРНЫЙ АУДИТ (Этап A)

### 1.1. Что найдено в «старой Stage G» (Strategy Profiles & Registry)

Поставка Strategy Profiles & Registry существует в репозитории как
каталог `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/` (обозначение
стадии в текущем дереве — H.2) и полностью работоспособна:

| Компонент | Файлы | Состояние |
|---|---|---|
| Definition документов стратегии | `strategy_definitions/` (model/store/validate) | реализован, 868 строк модели, строгий from_mapping |
| Профилей параметров | `parameter_profiles/` (model/store/validate) | реализован; `validate_profile` — полная проверка против definition и реестра; `profile_hash_of` — детерминированный fingerprint (created_at/notes исключены) |
| Реестра блоков | `block_registry/` (model/registry/catalog) | реализован; block_catalog_v1; fixture-gating; promote-механика |
| Активного выбора | `active_selection/` (manager/model/log) | реализован; `ActiveSelectionManager.activate` — fail-closed цепочка (существование definition → профиля → совпадение версии → полная валидация → запись с отпечатками); отсутствие выбора = `NoActiveSelectionError` |
| Паспортов | `strategy_passports/` | реализован (verify-контур) |
| Валидаторов | `validators/` (canonical/ids/persistence/immutability/materiality) | реализован; content_sha256-штампы, write-once, канонический JSON |
| Тестов | `tests/` (10 файлов) | 159 passed + 1 skipped на текущем main (проверено в этой работе) |

Мост к историческому движку существует: `strategy_runtime`
(`Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/`) —
RuntimeInstance/ExecutiveBlockRegistry/BlockExecutor; bэктестер
(`historical_backtest/runtime_wiring.py`) уже собирал стек из
DefinitionStore/ProfileStore/ActiveSelectionManager/RuntimeAssembler.

**Вывод аудита**: механизм артефактов стратегии существует и
интегрирован, НО только для ОДНОЙ стратегии, жёстко зашитой в код.

### 1.2. Фактический архитектурный пробел (что отсутствовало)

1. **Реестра стратегий не было.** Знание «какие стратегии могут
   запускаться» было зашито: `SUPPORTED_STRATEGY_IDS = ("sma_cross",)`
   в `config.py`, сборка definition/profile — только в
   `strategy_adapter.py` под SMA-cross, блоки — только SMA в
   `strategy_blocks.py`.
2. **Выбора через CLI не было.** Единственная команда — `run --config`.
   Команд `strategies list/show`, параметров `--strategy-id`/`--profile`
   не существовало.
3. **Загрузки профиля из файла не было.** Профиль всегда
   синтезировался из `strategy.parameters` JSON-конфигурации; владелец
   не мог передать явный документ профиля (parameter_profile_v1).
4. **Отпечатки стратегии не попадали в отчёты.** `profile_hash`/
   `config_hash` вычислялись внутри DecisionEngine, но в
   `backtest_summary.json` и `backtest_run_meta.json` не писались;
   раздел `strategy` отчёта жёстко форматировал `{sma_fast, sma_slow}`.
5. **Сигнальный выход был захардкожен.** `runner.py` читал выход
   `cross_down` экземпляра `sma_cross_exit` напрямую из константы
   `EXIT_INSTANCE_ID` — runner не был стратегически-агностичным.

### 1.3. Где движок получает сигналы (зафиксировано аудитом)

Historical CSV → `HistoricalDataSource` → `HistoricalEventDriver`
(BAR_CLOSED, порядок (event_time, FIGI), без look-ahead) →
`ExecutionCompositionRoot` → блоки H.3 выбранной стратегии →
`DecisionEngine` (условия definition по block-outputs) →
`SignalInterpreter` → `RiskGate` → виртуальный ордер
`ExecutionEngine` → NEXT_BAR_OPEN вход; сигнальный/защитный выход —
glue-слой бэктестера поверх публичного API `VirtualPositionManager`.
Точка внедрения выбора стратегии — сборка стека
(`BacktestStack`), без изменения самого движка.

### 1.4. Что переиспользовано (не дублировано)

* вся artifact-система H.2 (definition/profile/registry/selection/
  validators/passports) — без единой строки изменений;
* H.3 `strategy_runtime` — без изменений;
* H.5/H.6/H.7.0-7.5 (`runtime_orchestration`, `decision_engine`,
  `decision_stream`, `signal_interpretation`, `risk_gate`,
  `virtual_position`, `virtual_execution`) — без изменений;
* SMA-блоки и структура definition/profile SMA-cross — переиспользованы
  1:1 (байт-идентичный catalog_sha256 закреплён тестом
  `test_production_registry_composition_preserved`).

### 1.5. Что разработано заново

| Файл | Назначение |
|---|---|
| `historical_backtest/strategy_registry.py` | Единый контракт `StrategyAdapter` (расширяемый интерфейс создания артефактов: definition/profile-билдеры, блоки, привязки выходов решений, контракт сигнального выхода), реестр `StrategyCatalog` (fail-closed: дубликат id запрещён, неизвестный id — `StrategySelectionError`, БЕЗ fallback), `StrategyDescriptor`, универсальный `build_catalog_entry` |
| `historical_backtest/strategy_catalog.py` | `SmaCrossStrategyAdapter` (первый адаптер; статус `AVAILABLE_TECHNICAL_DEMO`, честная пометка «НЕ прибыльная, НЕ рекомендована»), `build_production_catalog()`, сборка спецификационного реестра и регистрация исполнителей из каталога |
| `historical_backtest/profile_loader.py` | `load_strategy_profile()` — загрузка профиля parameter_profile_v1 из файла с проверкой content_sha256 (fail-closed на отсутствующий файл/не-JSON/повреждение) |
| `historical_backtest/selection.py` | `resolve_selection()` — центральная функция явного выбора: подтверждение `--strategy-id`, согласование профиля (strategy_id/strategy_version/profile_id ТОЧНО), конфликт параметров — ошибка, ранняя валидация профиля H.2, сборка `BacktestConfig` |
| тест-контур `tests/strategy_test_support.py` | TEST_ONLY стратегия `test_price_level` (два блока-вычислителя порогов) — существует ТОЛЬКО в тестовом каталоге; на ней доказаны переключение и изоляция |
| тесты (3 файла, 60 тестов) | матрица Stage H |

Изменённые существующие файлы (минимально, поведение для sma_cross
сохранено байт-в-байт — закреплено 95 историческими тестами):

| Файл | Изменение и причина |
|---|---|
| `config.py` | список strategy_id из производственного каталога (единый источник истины, `supported_strategy_ids()`); валидация параметров делегирована адаптеру (сообщения сохранены); поле `strategy_parameters` (в config_sha256 НЕ входит); `sma_fast/sma_slow` → Optional[int]; `load_raw_config()` |
| `runtime_wiring.py` | BacktestStack берёт адаптер из каталога, принимает переданный профиль, АКТИВИРУЕТ выбор через `ActiveSelectionManager.activate` (фиксированный activated_at_utc — детерминизм), публикует `strategy_identity()` и `signal_exit` |
| `runner.py` | сигнальный выход читает контракт выбранного адаптера (`stack.signal_exit`); BacktestRunner принимает profile/selection_mode/catalog |
| `cli.py` | команды `strategies list` / `strategies show`; `run --strategy-id/--profile`; guard `python -m historical_backtest.cli`; идентификация стратегии в консольном выводе |
| `report.py` | раздел `strategy`: profile_version/selection_mode/definition_sha256/profile_hash/profile_config_hash/profile_content_sha256/selection_id + параметры из strategy_parameters (для sma_cross — прежний вид); Markdown-шапка дополнена отпечатками |
| `trade_journal.py` | `backtest_run_meta.json`: блок `strategy` с отпечатками (аддитивно, прежние поля сохранены) |
| `strategy_adapter.py` | билдеры принимают явные параметры прогона + strategy_id/version (обезличены от BacktestConfig); артефакты байт-идентичны прежним |
| `strategy_blocks.py` | `_catalog_entry` делегирует форму записи универсальному `build_catalog_entry` (выход байт-идентичен) |
| `configs/backtest/profiles/sma_cross_default.profile.json` | НОВЫЙ ДЕМО-пример профиля: создан принятым API H.2 (`stamp_document`/`write_document_once`), проверен `validate_profile`, помечен как демонстрационный |

---

## 2. КАК ПОЛЬЗОВАТЬСЯ (владельцу)

### 2.1. Выбрать стратегию

```bat
:: список зарегистрированных стратегий
py -3.11 -m historical_backtest strategies list

:: паспорт стратегии: статус, параметры, профильные параметры
py -3.11 -m historical_backtest strategies show sma_cross
```

### 2.2. Переключить стратегию / запустить бэктест

Выбор ВСЕГДА явный — `strategy.strategy_id` в конфигурации прогона
(обязательное поле, дефолта нет). Два эквивалентных способа:

```bat
:: способ 1 (исторический, совместим): стратегия указана в config
py -3.11 -m historical_backtest run --config configs/backtest/sma_cross.json

:: способ 2 (явный выбор + профиль из файла)
py -3.11 -m historical_backtest run ^
    --config configs/backtest/sma_cross.json ^
    --strategy-id sma_cross ^
    --profile configs/backtest/profiles/sma_cross_default.profile.json
```

Правила (все покрыты тестами, все fail-closed):

* `--strategy-id` обязан совпадать с `strategy.strategy_id`
  конфигурации; расхождение — ошибка `ambiguous_strategy_selection`
  (молчаливая замена стратегии невозможна);
* `--profile` обязан иметь тот же strategy_id, strategy_version и
  profile_id, что конфигурация; несовпадение —
  `profile_strategy_mismatch` / `profile_version_mismatch` /
  `profile_id_mismatch`;
* параметры профиля и `strategy.parameters` конфигурации обязаны
  совпадать; конфликт — `conflicting_parameters` (ни один источник не
  «перешибает» другой молча); если параметры в конфигурации не заданы,
  их берут из профиля (явно);
* неизвестная стратегия — `strategy_unknown`, доступные перечислены в
  сообщении; автоматический выбор другой стратегии отсутствует.

### 2.3. Создать новый профиль

Формат — принятая схема H.2 `parameter_profile_v1` со штампом
целостности `content_sha256` (пересчёт при каждой загрузке; правка
задним числом обнаруживается). Готовый ДЕМО-образец:
`configs/backtest/profiles/sma_cross_default.profile.json`
(параметры 10/30 — совпадают с дефолтом конфигурации; в notes помечен
как демонстрационный, НЕ прибыльный). Смена хотя бы одного параметра
меняет `profile_hash` и `config_hash` (закреплено тестами).

### 2.4. Идентификация в отчётах

Каждый прогон пишет в `backtest_summary.json`/`.md` и
`backtest_run_meta.json`: strategy_id, strategy_version, profile_id,
profile_version, selection_mode, definition_sha256, profile_hash,
profile_config_hash, profile_content_sha256, selection_id. Перепутать
результаты двух разных стратегий/профилей невозможно (закреплено
тестом `test_strategy_identified_in_report`).

### 2.5. Подключить будущую стратегию из MOEX-STRATEGY-LAB

Ядро бэктестера не меняется. Новый адаптер:

1. реализовать `StrategyAdapter` (strategy_registry.py):
   `descriptor()` + `build_definition_mapping()` +
   `build_profile_mapping()` + `block_executors()` +
   `block_catalog_entries()` + `decision_output_bindings()` +
   `signal_exit_spec()` + `validate_config_parameters()` +
   `run_parameters_from_profile_params()`;
2. блоки — исполнители контракта H.3 `BlockExecutor`
   (чистые детерминированные функции, семантика SMA-блоков —
   прецедент `strategy_blocks.py`);
3. `catalog.register(MyAdapter())` в `build_production_catalog()` —
   стратегия появляется в `strategies list/show` и становится
   выбираемой. `SUPPORTED_STRATEGY_IDS` config.py обновится
   автоматически (производится от каталога).

---

## 3. ОГРАНИЧЕНИЯ (честно, все закреплены тестами)

1. **Exit-периоды профиля** обязаны совпадать с entry-периодами
   (`profile_exit_periods_unsupported`): схема прогона v1 выражает
   одну пару периодов; молчаливая подмена запрещена. Обход — только
   отдельным решением владельца.
2. **Risk/Execution не входят в профиль**: SL/TS/BE/TP и политика
   исполнения остаются в разделе risk/execution конфигурации прогона
   (защищённая владельческая политика; переносить их в стратегию
   запрещено постановкой задачи). Профиль несёт параметры
   вычислительных блоков стратегии (Entry/Exit-сигналы).
3. **BacktestConfig.sma_fast/sma_slow** — исторические поля
   демонстрационной sma_cross (Optional[int]); параметры других
   стратегий живут в `strategy_parameters`. Устранение этой
   sma-специфики dataclass — отдельная задача (не требуется для
   подключения новых стратегий).
4. **Одна производственная стратегия**: каталог готов к многим, но
   производственных стратегий ровно одна (`sma_cross`,
   `AVAILABLE_TECHNICAL_DEMO`). Вторая стратегия существует только в
   тестовом контуре (`TEST_ONLY`) и недоступна как рабочая.
5. **Новые стратегии из MOEX-STRATEGY-LAB** требуют нового адаптера
   (это архитектурная возможность, а не автоматическая загрузка
   произвольного кода).

---

## 4. ТЕСТЫ (фактические результаты)

Окружение: Linux-песочница, Python 3.11.18, pytest 9.2.0
(`/home/z/my-project/work/venv311`). Windows-прогонов НЕ выполнялось —
**Windows acceptance НЕ заявляется** (см. §5).

### 4.1. Команды и результаты

```bash
python -m pytest historical_backtest/tests -q
# 155 passed in 11s   (95 исторических + 60 новых)

python -m pytest historical_engine/tests -q
# 831 passed          (= базовый уровень f9c55b7)

python -m pytest Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests -q
# 159 passed, 1 skipped  (= базовый уровень)

python -m pytest runtime_orchestration/tests -q     # 85 passed
python -m pytest decision_engine/tests -q           # 180 passed
python -m pytest virtual_execution/tests -q         # 312 passed
python -m pytest virtual_position/tests -q          # 207 passed
python -m pytest risk_gate/tests -q                 # 93 passed
python -m pytest signal_interpretation/tests -q     # 53 passed
python -m pytest decision_stream/tests -q           # 62 passed
```

Все соседние наборы НЕ ухудшены (совпадают с базовыми значениями
f9c55b7, замеренными до изменений).

### 4.2. Новые тесты → матрица Stage H (25 пунктов)

| № | Требование | Тест(ы) |
|---|---|---|
| 1 | Регистрация стратегии | test_registration_adds_strategy; test_duplicate_registration_rejected |
| 2 | Список стратегий | test_list_returns_all_strategies_sorted; CLI strategies list |
| 3 | Информация о стратегии | test_show_descriptor_fields; test_show_descriptor_test_only_status; CLI strategies show |
| 4 | Выбор по ID | test_select_by_known_id; test_selection_strategy_confirmation_mode |
| 5 | Переключение между двумя стратегиями | test_switch_between_two_strategies_changes_signals |
| 6 | Загрузка профиля | test_load_profile_from_file; test_selection_profile_mode |
| 7 | Проверка параметров профиля | test_profile_invalid_value_rejected; test_profile_unknown_param_rejected_by_h2_validation |
| 8 | Несовместимый профиль | test_incompatible_profile_strategy_mismatch / _version_mismatch; test_profile_id_mismatch_rejected |
| 9 | Неизвестный strategy_id | test_unknown_strategy_id_fail_closed_no_fallback; CLI exit 2 |
| 10 | Отсутствующий обязательный параметр | test_missing_required_parameter_rejected; test_profile_missing_required_param_rejected |
| 11 | Неизвестный параметр | test_unknown_parameter_rejected; test_profile_unknown_param_rejected_by_h2_validation |
| 12 | Неверный тип параметра | test_wrong_type_parameter_rejected; test_wrong_type_parameter_bool_rejected |
| 13 | Повреждённая конфигурация | test_load_profile_damaged_config_rejected; test_load_profile_damaged_stamp_rejected |
| 14 | Изменение профиля после запуска | test_profile_mutation_after_build_rejected; test_profile_store_write_once; test_config_immutable_after_start |
| 15 | Изоляция параметров | test_parameter_isolation_between_strategies; test_strategy_isolation_in_full_path |
| 16 | Отсутствие неявного fallback | test_unknown_strategy_id_fail_closed_no_fallback; test_unknown_strategy_in_selection_no_fallback; test_unknown_strategy_id_in_config_rejected |
| 17 | Идентификация в отчёте | test_strategy_identified_in_report; test_cli_e2e_run_with_profile |
| 18 | Fingerprint и его изменение | test_fingerprint_changes_with_parameter_change; test_fingerprint_stable_for_identical_parameters |
| 19 | Полный CLI E2E | test_cli_e2e_run_with_profile; test_cli_e2e_run_config_only_compatible; test_cli_module_entry_point_strategies |
| 20 | Полный путь до Historical Engine | test_engine_receives_selected_strategy_signals (ENTRY_FILLED + ENTRY_CANDIDATE) |
| 21 | Отсутствие lookahead | test_no_lookahead_signal_executes_next_bar (известный ряд: сигнал на закрытии бара 15 → вход по OPEN бара 16) |
| 22 | NEXT_BAR_OPEN | test_no_lookahead_signal_executes_next_bar (exec 129.83 = open 129.80 + slip) |
| 23 | Виртуальное исполнение | test_virtual_execution_only_no_real_orders; 312 тестов virtual_execution не изменены |
| 24 | Отсутствие реальных ордеров | test_virtual_execution_only_no_real_orders; run_meta no_live_orders/no_real_money; EXECUTION_DISABLED is True |
| 25 | Регрессия существующих тестов | 95/95 исторических + все соседние наборы (см. §4.1) |

Дополнительно: `test_production_registry_composition_preserved`
(каталог-хеш производственного реестра байт-идентичен историческому —
защита от REGISTRY DRIFT механизмом); `test_supported_strategy_ids_
single_source_of_truth`; `test_cli_reproducible_artifacts` (повторный
прогон → байт-идентичные артефакты).

### 4.3. Что НЕ запускалось

* тесты на Windows/NTFS (песочница Linux; Windows acceptance не
  заявляется);
* прогоны на реальных MOEX CSV (реальных данных нет; стратегия —
  «REAL_DATA_RUN» подготовка — отдельная стадия);
* тесты смежных каталогов `verification/*`, `candidate/*`,
  `audit_ledger/*` (вне области задачи; их защищённые исходники не
  изменены — см. §5).

---

## 5. ЗАЩИЩЁННЫЕ КОМПОНЕНТЫ

**Изменений защищённых стадий НЕТ.** Проверка выполнена побайтовым
сравнением SHA-256 всех файлов следующих пакетов с базовым коммитом
`f9c55b79`: Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/,
Samsung_V4_STAGE_H3/, historical_engine/, virtual_execution/,
virtual_position/, risk_gate/, signal_interpretation/,
decision_engine/, decision_stream/, runtime_orchestration/,
exit_contracts/, exit_glue/, execution_audit_glue/, audit_ledger/,
durable_persistence/. Результат: **0 изменённых, 0 удалённых**.

Не тронуты также: EXECUTION_DISABLED (проверяется runner'ом при
каждом импорте), FORCE_TRADE (не возвращался), торговые пороги,
правила ценообразования/комиссий/проскальзывания, политика
NEXT_BAR_OPEN/CONSERVATIVE_STOP_FIRST, SMA-стратегия и её параметры.
PR #3 и PR #4 не слиты и не изменены. REGISTRY DRIFT не исправлялся.

Изменённые файлы — исключительно пакет `historical_backtest`
(область задачи) + один новый ДЕМО-конфиг профиля. Полный список —
в `STRATEGY_ARCHITECTURE_SHA256_MANIFEST.txt`.

---

## 6. ИНСТРУКЦИЯ ПРОВЕРКИ ВЛАДЕЛЬЦЕМ (Windows + NTFS, Python 3.11)

```bat
:: 0) ветка применена поверх f9c55b79 (merge/checkout feature-ветки PR)

:: 1) регрессия (из корня репозитория)
py -3.11 -m pytest historical_backtest\tests -q
:: ожидание: 155 passed

py -3.11 -m pytest historical_engine\tests -q
:: ожидание: 831 passed

:: 2) выбор стратегии
py -3.11 -m historical_backtest strategies list
py -3.11 -m historical_backtest strategies show sma_cross
py -3.11 -m historical_backtest strategies show no_such_strategy
:: ожидание: CONFIG ERROR ... strategy_unknown, код возврата 2

:: 3) явный запуск с профилем (синтетические данные из теста или ваш CSV)
py -3.11 -m historical_backtest run ^
    --config configs\backtest\sma_cross.json ^
    --strategy-id sma_cross ^
    --profile configs\backtest\profiles\sma_cross_default.profile.json
:: без реального data\sber_5m.csv ожидание: DATA ERROR (код 3) —
:: это корректный fail-closed, а не сбой

:: 4) попытка несогласованного выбора (проверка fail-closed)
::    в config поставить strategy.strategy_id = "other", запустить с
::    --strategy-id sma_cross
:: ожидание: CONFIG ERROR ambiguous_strategy_selection (код 2)

:: 5) контроль отпечатков
:: reports\backtest\<run_id>\backtest_run_meta.json — блок "strategy"
:: содержит definition_sha256/profile_hash/profile_config_hash;
:: повторный прогон с теми же входами даёт байт-идентичные артефакты.
```

Замечание по кодировке консоли Windows: существующий CLI уже выводит
русские сообщения; при необходимости выполните `chcp 65001` перед
запуском (поведение не ново для этой стадии).

---

## 7. КРИТЕРИИ ГОТОВНОСТИ (§13) — статус

| Критерий | Статус |
|---|---|
| Архитектура стратегий существует в основном ядре | да (historical_backtest: контракт+каталог+выбор) |
| Реестр стратегий работает | да (стратегический каталог; тесты §4.2 п.1-3) |
| Профили загружаются и валидируются | да (файл → content_sha256 → H.2 validate_profile, дважды: рано + при активации) |
| Выбор через CLI | да (strategies list/show; run --strategy-id/--profile) |
| Переключение реально работает | да (test_switch_between_two_strategies_changes_signals) |
| Движок получает сигналы выбранной стратегии | да (test_engine_receives_selected_strategy_signals) |
| Entry/Exit не смешаны с исполнением | да (блоки — вычислители; исполнение — прежний glue/ExecutionEngine) |
| Параметры стратегий изолированы | да (тесты п.15) |
| Неизвестная стратегия без fallback | да (тесты п.16) |
| Fingerprint сохраняется | да (summary + run_meta + selection) |
| Отчёты идентифицируют стратегию | да (тесты п.17) |
| Полный E2E проходит | да (CLI → ... → отчёт; тесты п.19-20) |
| Регрессия не ухудшена | да (§4.1 — все значения совпадают с базой) |
| Отдельный Draft PR | подготовлен (ветка + поставка; merge не выполнялся) |
| Защищённые стадии не изменены | да (§5 — 0 файлов) |


---

## 8. CORRECTION 01 — HARDENING ПРОИЗВОДСТВЕННОГО РЕЕСТРА

Дата: 2026-12-18. Исправление по итогам независимого ревью PR #5.

### 8.1. Что изменено

1. StrategyCatalog(production=True) включает производственные ограничения.
2. build_production_catalog() теперь создаёт именно такой каталог.
3. Производственный каталог отклоняет адаптеры со статусом TEST_ONLY.
4. Производственный каталог отклоняет адаптеры с executable=False.
5. Производственный каталог требует собственной реализации validate_config_parameters(); базовая реализация теперь завершает работу через NotImplementedError, а не молча пропускает проверку.
6. Дескриптор адаптера проверяется на корректный тип и совпадение strategy_id; ограничения повторно проверяются при получении адаптера из production-каталога.
7. Добавлены три регрессионных теста на запрет TEST_ONLY, запрет executable=False и обязательную валидацию параметров.

Обычный изолированный StrategyCatalog() оставлен доступным тестовым контурам, чтобы TEST_ONLY-адаптеры могли проверяться в тестах и не попадали в production-каталог.

### 8.2. Статус Windows-проверки

До Correction 01 владелец независимо выполнил на Windows:
- historical_backtest/tests: 155 passed;
- historical_engine/tests: 831 passed;
- Stage H2: 159 passed, 1 skipped;
- Stage H3: 150 passed;
- выбранные H7-наборы: 1039 passed, 25 skipped;
- exit_contracts, exit_glue, risk_gate, virtual_position, virtual_execution: сообщено владельцем как зелёные.

Эти результаты относятся к ревизии ДО Correction 01. Повторный Windows acceptance после Correction 01 обязателен и пока не заявляется. Полный прогон на реальных MOEX CSV также не выполнялся.

### 8.3. Ограничения остаются прежними

- sma_cross — только AVAILABLE_TECHNICAL_DEMO, не подтверждена как прибыльная.
- test_price_level — только тестовый адаптер.
- FORCE_TRADE не возвращался; EXECUTION_DISABLED, торговые пороги, комиссии, проскальзывание и правила исполнения не менялись.
- Изменения Correction 01 ограничены historical_backtest/strategy_registry.py, historical_backtest/strategy_catalog.py и тестом historical_backtest/tests/test_strategy_registry.py.
