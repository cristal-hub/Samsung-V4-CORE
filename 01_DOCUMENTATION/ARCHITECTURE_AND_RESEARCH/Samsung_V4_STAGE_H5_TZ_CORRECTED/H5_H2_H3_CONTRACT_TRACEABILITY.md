# SAMSUNG V4 — STAGE H.5
# H2/H3 CONTRACT TRACEABILITY — СООТВЕТСТВИЕ ТРЕБОВАНИЙ РЕАЛЬНЫМ КОНТРАКТАМ

**Дата:** 2026-11-30.
**База сверки:** репозиторий `cristal-hub/Samsung-V4-CORE`, ветка `main`,
commit `7f69fbac6c0dc6b762716010beb955f0f450b92e` («Initial commit»); код прочитан
напрямую при подготовке настоящей поставки (строки сверены; `git status` — чист).
**Статусы:** ФАКТ — подтверждено чтением кода; ВЫВОД — следствие фактов;
ТРЕБОВАНИЕ — правило исправленного ТЗ
(`H5_RUNTIME_ASSEMBLY_TZ_CORRECTED.md`, далее «ТЗ»).

Координаты: H.2 = `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/…`,
H.3 = `Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/…`.

---

## 1. Идентификация инструмента и выбор (CORRECTION C-1)

| # | Требование ТЗ | Реальный контракт | Координата | Сверка |
|---|---|---|---|---|
| 1.1 | Выбор профиля для инструмента — `current_for_instrument(figi, ticker)`, ДВА аргумента (ТЗ §6.4.3b) | `ActiveSelectionManager.current_for_instrument(self, figi: str, ticker: str) -> SelectionRecord` | H.2 `active_selection/manager.py:135-137` | ФАКТ |
| 1.2 | Сборщик НЕ вызывает `current_global()` (приоритет INSTRUMENT→GLOBAL уже внутри 1.1) | `current_global(self) -> SelectionRecord` — БЕЗ параметров; правило «точное INSTRUMENT → последнее GLOBAL → NoActiveSelectionError» реализовано в SelectionLog | H.2 `active_selection/manager.py:139-140`; `active_selection/log.py:58-81` | ФАКТ |
| 1.3 | Приоритет разрешения: INSTRUMENT (обе строки совпадают) → последнее GLOBAL → NoActiveSelectionError | Просмотр записей с конца: совпадение scope_type+figi+ticker; затем первая GLOBAL; иначе `NoActiveSelectionError` | H.2 `active_selection/log.py:60-72, 66-69, 74-81` | ФАКТ |
| 1.4 | `(figi, ticker)` — строки ≤ 64, непустые (ТЗ §5.1, §6.4.1) | `_validate_scope`: `require_str(scope["figi"], …, max_len=64)`, `require_str(scope["ticker"], …, max_len=64)`; GLOBAL без figi/ticker | H.2 `active_selection/model.py:59-81` | ФАКТ |
| 1.5 | SelectionRecord содержит strategy_id/version, profile_id/version, profile_hash, profile_content_sha256, config_hash — источник данных сборщика | frozen-запись, 13 полей; from_mapping строго валидирует все | H.2 `active_selection/model.py:84-98, 126-191` | ФАКТ |
| 1.6 | `instrument_id` строго snake_case `^[a-z][a-z0-9_]{2,63}$`; FIGI/ticker не проходят | `validate_instrument_id` (ID_PATTERN из validators.ids); `create_instance` вызывает его на входе | H.3 `strategy_runtime/identity.py:59-64, 25`; H.3 `manager.py:123` | ФАКТ |
| 1.7 | InstrumentDirectory: явная привязка 1:1, повторная идентичная — no-op, конфликтная — отказ | НОВЫЙ компонент H.5 (аналога в принятом коде нет: figi встречается только в scope active_selection); идемпотентность повторяет семантику H.2-хранилищ «дубликат без изменения = повторная регистрация» | H.5 ТЗ §6.2; прецедент H.2 stores | ТРЕБОВАНИЕ (новое) |
| 1.8 | Полная валидация профиля В МОМЕНТ СБОРКИ + сверка hash-полей записи выбора (защита глубины) | Прецедент: `activate()` выполняет полную validate_profile в момент активации; `profile_hash_of` = canonical_sha256(identity_payload) без created_at_utc/notes; config_hash — Stage A compute_config_hash | H.2 `active_selection/manager.py:99-106`; `parameter_profiles/validate.py:47-50, 121-131` | ФАКТ + ТРЕБОВАНИЕ |
| 1.9 | Отсутствие выбора — проброс NoActiveSelectionError без обёртки | `NoActiveSelectionError(SelectionError(H2Error))` | H.2 `validators/errors.py:49-53` | ФАКТ |

## 2. Сборка экземпляра (Assembler)

| # | Требование ТЗ | Реальный контракт | Координата | Сверка |
|---|---|---|---|---|
| 2.1 | Сборка ТОЛЬКО через `RuntimeManager.create_instance` со всеми 5 проверками | Сигнатура: `(*, definition, profile, passport, specification_registry, executive_registry, instrument_id, execution_run_id, runtime_instance_id=None)` | H.3 `manager.py:80-88` | ФАКТ |
| 2.2 | Паспорт строится заново (`build_passport`), `verify_passport` обязателен | `build_passport(document, registry)`; `verify_passport(passport, definition, registry)` — побитовая пересборка; `create_instance` повторно верифицирует (шаг 2) | H.2 `strategy_passports/builder.py:108`; `verify.py:22`; H.3 `manager.py:126-150` | ФАКТ |
| 2.3 | Полная validate_profile в момент сборки | `validate_profile(profile, definition, registry) -> ValidatedProfile(profile, profile_hash, config_hash, normalized_params)`; 6 фиксированных шагов | H.2 `parameter_profiles/validate.py:53-131`; модель — `model.py:40-44` | ФАКТ |
| 2.4 | Хеши RunSpec ТОЛЬКО из артефактов | `definition.definition_sha256()`; `validated.profile_hash`; `validated.config_hash`; `passport.passport_sha256`; `specification_registry.catalog_sha256()` | H.2 `strategy_definitions/model.py:223`; `parameter_profiles/validate.py:129-130`; `strategy_passports/builder.py:59`; `block_registry/registry.py:173-180` | ФАКТ |
| 2.5 | SPECIFIED ONLY / отсутствие исполнителя → UnsupportedBlock (проброс) | Шаг 4 create_instance: `executive_registry.require(block_id, block_version)` на каждый блок definition | H.3 `manager.py:171-174`; `blocks.py:204-214` | ФАКТ |
| 2.6 | Конфликт identity (повторное сочетание definition/profile/instrument/run) → InvalidRuntimeIdentity | Ключ уникальности `(execution_run_id, instrument_id, definition_hash, profile_hash)`; повторное сочетание запрещено с явным текстом | H.3 `manager.py:194-206` | ФАКТ |
| 2.7 | Несколько экземпляров на одном (run, instrument) с разными definition/profile — ЛЕГАЛЬНО (основа AmbiguousDispatchError) | Уникальность именно 4-составного ключа; `find(run, instrument)` возвращает ВСЕ подходящие, сортированные по runtime_instance_id | H.3 `manager.py:194-206, 233-247` | ФАКТ |
| 2.8 | Прогон = группа экземпляров; присоединение к RunSpec при идентичных хешах (CORRECTION C-7) | Следствие 2.7 (H.3 допускает много экземпляров прогона); уникальность execution_run_id в реестре — контракт H.5 (реестра прогонов в H.2/H.3 нет — grep-доказательство аудита H.4 §4.1/§6.1) | H.5 ТЗ §6.3 | ВЫВОД + ТРЕБОВАНИЕ |
| 2.9 | Сборщик останавливается на initialize() | `instance.initialize()` — единственный разрешённый переход сборщика; start() запрещён в assembler (AST-сценарий 73) | H.3 `instance.py:285-324` | ФАКТ + ТРЕБОВАНИЕ |

## 3. Явная активация (CORRECTION C-3)

| # | Требование ТЗ | Реальный контракт | Координата | Сверка |
|---|---|---|---|---|
| 3.1 | Реальные статусы: CREATED/INITIALIZED/ACTIVE/… (новых состояний нет) | `LifecycleStatus` — 7 значений | H.3 `lifecycle.py:89-98` | ФАКТ |
| 3.2 | INITIALIZED --start--> ACTIVE — единственный путь активации | Таблица LIFECYCLE_TRANSITIONS (15 пар); недопустимый переход → InvalidLifecycleTransition с перечнем допустимых операций | H.3 `lifecycle.py:111-127, 130-148` | ФАКТ |
| 3.3 | Атомарность активации (нет «частично активированных») | `start()`: `_require_transition(OP_START)` → присваивание статуса; либо переход, либо исключение; состояние не затрагивается | H.3 `instance.py:254-256, 326-328` | ФАКТ |
| 3.4 | Гейт диспетчера: адресаты только lifecycle_status == ACTIVE | `process_event` проверяет статус ПЕРВЫМ (проверка №1); свойство `lifecycle_status` публичное read-only | H.3 `instance.py:405-409, 241-243` | ФАКТ |
| 3.5 | Запрет обработки до ACTIVE; отказ без повреждения состояния | Проверка №1 process_event; транзакционность: любое отклонение оставляет state/trace/state_version прежними | H.3 `instance.py:395-410, 519-541` | ФАКТ |
| 3.6 | Restore НЕ активирует; после restore — явный start() | `RESTORE_TARGET_STATUS = INITIALIZED`; restore НИКОГДА не меняет lifecycle_status; допустимые источники INITIALIZED/ACTIVE/PAUSED | H.3 `lifecycle.py:151-181`; `instance.py:688-754` | ФАКТ |

## 4. Единый детерминированный event loop (CORRECTION C-2)

| # | Требование ТЗ | Реальный контракт | Координата | Сверка |
|---|---|---|---|---|
| 4.1 | События несут instrument_id, execution_run_id, stream_epoch, sequence_number, event_time, event_id — все компоненты ключа K(e) из события | RuntimeEvent — frozen, 9 полей; сборка только from_mapping | H.3 `events.py:182-205, 224-355` | ФАКТ |
| 4.2 | Сортировка по event_time через принятый разбор | `parse_event_time(value) -> datetime` (UTC, timezone-aware) — публичная функция H.3 | H.3 `events.py:103-115` | ФАКТ |
| 4.3 | Равные метки времени внутри потока легальны | Проверка №9: только `event_time < previous` отклоняется; равенство допускается (MARKET_DATA_UPDATE и BAR_CLOSED одного шага) | H.3 `events.py:44-48`; `instance.py:462-471` | ФАКТ |
| 4.4 | Непрерывность sequence_number внутри потока (порядок потока = sequence) | Проверка №8: `sequence_number == last+1`, иначе OutOfOrderEvent | H.3 `instance.py:453-461` | ФАКТ |
| 4.5 | Дубли: вердикт только H.3; повторная доставка после устранения причины разрешена | Проверка №7 DuplicateEvent по processed_event_ids; событие не «сгорает» | H.3 `instance.py:447-452`; преамбула instance.py | ФАКТ |
| 4.6 | Устаревший stream_epoch → OutOfOrderEvent; после сброса epoch+1, курсор с 1 | Проверка №6: `event.stream_epoch == state.event_stream_epoch`; RESET_REQUESTED — _process_reset_event | H.3 `instance.py:435-446, 543-599` | ФАКТ |
| 4.7 | Ошибка одного экземпляра не повреждает другие; отказ не прерывает батч | Транзакционность process_event («либо всё, либо ничего»); изоляция состояний — тесты H.3 test_f_isolation (interleaved == solo) | H.3 `instance.py:509-519`; `tests/test_f_isolation.py`; `tests/test_g_determinism.py` | ФАКТ |
| 4.8 | Без потоков/async | threading/multiprocessing запрещены AST-тестом H.3; конкурентное поведение не специфицировано | H.3 `tests/test_h_safety.py`; STATE_AND_LIFECYCLE_SPECIFICATION | ФАКТ |
| 4.9 | Ключ K(e) как единый формальный порядок | НОВОЕ правило H.5 (в H.3 оркестрации нет); не противоречит 4.3-4.6: сортировка сохраняет порядок внутри потока и делает межпоточный порядок безразличным для результата | H.5 ТЗ §8.2 | ТРЕБОВАНИЕ (новое) |

## 5. Тестовые fixtures (CORRECTION C-4)

| # | Требование ТЗ | Реальный контракт | Координата | Сверка |
|---|---|---|---|---|
| 5.1 | Только fixture-каталог H.3: `runtime_test_fixture_catalog_v1.json` | `catalog_kind: "test_fixtures"`; 3 записи; `fixture: true`; usage_constraints: ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC / NOT_A_PROFITABLE_STRATEGY | H.3 `runtime_test_blocks/data/runtime_test_fixture_catalog_v1.json` | ФАКТ |
| 5.2 | Три исполнителя: CONST_OUTPUT_EXECUTOR, LINEAR_COUNTER_EXECUTOR, LAST_PRICE_DELTA_EXECUTOR | `RUNTIME_TEST_EXECUTORS` (кортеж 3); BlockExecutor-реализации без торговой логики | H.3 `runtime_test_blocks/technical.py:50-165` | ФАКТ |
| 5.3 | Явный allow_fixtures=True; без него fixture-запись отклоняется | `BlockRegistry(*, allow_fixtures=False)`; `register`: fixture и не allow_fixtures → RegistryError; catalog_kind=test_fixtures принимается только таким реестром | H.2 `block_registry/registry.py:39-53`; `catalog.py:72-76` | ФАКТ |
| 5.4 | Не смешивать тестовый и рабочий каталоги; 31 блок не изменять | Рабочий каталог: `block_catalog_initial_v1.json` — 31 блок, все SPECIFIED, fixture=false (загрузка через register_initial_catalog — отдельная операция) | H.2 `block_registry/catalog.py:121-127`; `data/block_catalog_initial_v1.json` | ФАКТ |
| 5.5 | Definition из fixture-блоков (прецедент сборки) | `RUNTIME_TEST_DEFINITION` (runtime_pipeline_demo; const_value/counter/price_delta; роли entry_confirmation/entry_filter) + `RUNTIME_TEST_PARAMS`; среда conftest: spec-реестр с allow_fixtures=True + ExecutiveBlockRegistry с 3 исполнителями | H.3 `tests/h3_test_fixtures.py:23-47, 110-138`; `tests/conftest.py:154-171` | ФАКТ |
| 5.6 | Нецелевость доказывается без рабочего каталога | В H.5: fixture-блок в spec-реестре БЕЗ исполнителя в executive-реестре → UnsupportedBlock (шаг 4 create_instance) | H.3 `manager.py:171-174` | ВЫВОД (проверено контрактом) |

## 6. Инфраструктурные гарантии (сквозные)

| # | Требование ТЗ | Реальный контракт | Координата | Сверка |
|---|---|---|---|---|
| 6.1 | canonical_sha256 / deep_freeze / write-once / require-примитивы — только переиспользование | validators: canonical, immutability (H.2.1), persistence (write-once, tempfile+os.replace), require, ids | H.2 `validators/*.py` | ФАКТ |
| 6.2 | Иерархии ошибок не маскируются | H.2: 12 классов (errors.py:21-71); H.3: 15 классов (errors.py:28-144) | H.2/H.3 errors.py | ФАКТ |
| 6.3 | conftest H.5: трёхраскладочный поиск базы + SHA-гейт 41da2575…0871090 | Прецедент: _find_h2_root (3 layouts, до 8 уровней) + SHA-проверка strategy_definitions/model.py | H.3 `tests/conftest.py:41-139` | ФАКТ |
| 6.4 | События собираются только через from_mapping/make_event; payload-схемы строгие | BAR_CLOSED {bar}; BAR_KEYS ровно {open,high,low,close,volume}; validate_bar_payload — публичная функция (используется и состоянием) | H.3 `events.py:84-100, 137-174` | ФАКТ |
| 6.5 | state_payload без runtime_instance_id (случайные id не влияют на результат) | `payload()` сознательно исключает идентификатор экземпляра; детерминизм подтверждён test_g_determinism | H.3 `state.py:150-160` | ФАКТ |
| 6.6 | RunSpec-реестр write-once | Прецедент write_document_once (SelectionLogStore, SnapshotStore) | H.2 `validators/persistence.py`; `active_selection/log.py:93-133`; H.3 `persistence.py:48-101` | ФАКТ |
| 6.7 | Интеграционного стыка H.2↔H.3 до H.5 не существует | В H.2 нет импортов strategy_runtime; в H.3 нет обращений к ActiveSelection/Store; candidate не импортирует оба пакета (grep 0) | H.4 ARCHITECTURE_AUDIT §4.1, §6.1 | ФАКТ (аудит) |

## 7. Что НЕ существует в принятом коде (H.5 не должен «находить» несуществующее)

1. `current_for_instrument(instrument)` с одним аргументом — не существует
   (только `(figi, ticker)`).
2. `current_global(scope=…)` с параметром — не существует (без параметров).
3. Реестра execution-run / RunSpec — не существует (создаётся в H.5).
4. Компонента маршрутизации событий между экземплярами — не существует
   (создаётся в H.5).
5. Точка вызова start() вне тестов H.3 — не существует (создаётся
   lifecycle_controller).
6. Правила преобразования figi/ticker → instrument_id — не существует
   (фиксируется InstrumentDirectory).
7. Оркестрация lifecycle выше initialize() — не существует (фиксируется §7 ТЗ).
