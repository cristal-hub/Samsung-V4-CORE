# SAMSUNG V4 — STAGE H.5
# IMPLEMENTATION REPORT — RUNTIME ASSEMBLY & EVENT ORCHESTRATION

**Дата:** 2026-12-01.
**Спецификация:** `H5_RUNTIME_ASSEMBLY_TZ_CORRECTED_FINAL.md` (редакция
4 + MICRO-CORRECTION T-2.1), матрица `H5_TEST_ACCEPTANCE_MATRIX_FINAL.md`.
**База:** CORE `7f69fba…`; H.2 `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/`
(66 файлов, якоря точны); H.3 `Samsung_V4_STAGE_H3/` (40 файлов, якоря
точны). Документационные коммиты до `48c1320` код H.2/H.3 не изменяли
(проверено diff-сверкой `7f69fba`↔`48c1320`: 0 изменений защищённых
каталогов).

---

## 1. Перечень реализованных компонентов

| Компонент | Раздел ТЗ | Файл | Строк |
|---|---|---|---|
| Иерархия ошибок (9 классов + причины dispatch) | §6.1 | `runtime_orchestration/errors.py` | 137 |
| InstrumentDirectory (1:1, fail-closed) | §6.2 | `runtime_orchestration/instrument_directory.py` | 147 |
| RunSpec + RunSpecBuilder + ExecutionRunRegistry (write-once, attach C-7, дамп) | §6.3 | `runtime_orchestration/run_registry.py` | 417 |
| RuntimeAssembler (шаги 1-9 §6.4; явный/выбор путь; защита глубины) | §6.4 | `runtime_orchestration/assembler.py` | 386 |
| RuntimeLifecycleController (activate/reinitialize, R-5) | §7 | `runtime_orchestration/lifecycle_controller.py` | 133 |
| EventDispatcher + DispatchOutcome (гейт ACTIVE, raise ADE) | §8.4 | `runtime_orchestration/dispatcher.py` | 228 |
| SequentialEventLoop + deterministic_stream_merge (T-1) + перехват (T-2/T-2.1) | §8.2/§8.3 | `runtime_orchestration/event_loop.py` | 294 |
| InMemoryBarSource (валидация баров средствами H.3) | §8.5 | `runtime_orchestration/bar_source.py` | 280 |
| Публичный API, bootstrapping путей баз H.2/H.3 | §10.1 | `runtime_orchestration/__init__.py` | 228 |

Итого нетестовый код: 9 модулей, ~2 250 строк. Только стандартная
библиотека Python. Все наружные структуры — deep-freeze (примитивы
H.2); write-once — через принятый `validators.persistence`.

Ключевые реализационные решения:

* **T-1 (§8.2):** `deterministic_stream_merge` — группировка по
  `S(e)`, G-сортировка очередей `(sequence_number, event_id)`,
  слияние по минимальной голове `M(h)` с fallback
  `canonical_json(event.as_dict())`. `parse_event_time` — ПРИНЯТАЯ
  функция H.3; порядок внутри потока не зависит от меток времени
  ВСЕГДА (G-1).
* **T-2/T-2.1 (§8.3 шаг 3):** единственная точка перехвата исключений
  доставки — цикл; порядок веток зафиксирован: сначала
  `except AmbiguousDispatchError` (РОВНО один исход
  `AMBIGUOUS_TARGET`), затем `except DispatchError` (`NO_INSTANCE_FOR_KEY`
  | `NO_ACTIVE_TARGET`); продолжение батча; AST-проверка порядка веток —
  сценарий 84(f).
* **C-7 attach:** `ExecutionRunRegistry.register` — идентичный spec под
  тем же run id = присоединение (без второй записи); расхождение
  любого hash/именного поля = `RunIdentityError`. `RunSpec` не зависит
  от `created_at_utc` (сценарии 12/13/16/17).
* **R-5:** `reinitialize()` — единственный документированный путь
  RESET→INITIALIZED в оркестрации; контроллер не выполняет start() в
  его составе; в нетестовом коде пакета ноль вызовов `.reset(`.
* **R-4/R-6:** отказ доставки несёт машиночитаемый `reason` и
  фактические статусы экземпляров в сообщении; `DispatchOutcome`
  принимает значения ТОЛЬКО из `EventProcessingResult`.

## 2. Соответствие разделам спецификации

| Раздел ТЗ | Реализация | Сценарии |
|---|---|---|
| §5 (идентификация C-1) | `instrument_directory.py`; шаги 1-2 assembler | 1-8, 18-22 |
| §6.1 (ошибки) | `errors.py` | 84(a,e) |
| §6.2 (InstrumentDirectory) | `instrument_directory.py` | 1-8 |
| §6.3 (RunSpec/Registry C-7) | `run_registry.py` | 9-17 |
| §6.4 (Assembler) | `assembler.py` | 18-31 |
| §7 (lifecycle C-3/R-5) | `lifecycle_controller.py`; шаг 9 assembler | 32-39, 54(d,e) |
| §8.2 (слияние T-1) | `event_loop.py:deterministic_stream_merge` | 47-51, 75-79 |
| §8.3 (цикл, перехват T-2/T-2.1) | `event_loop.py:run` | 47-55, 80-84 |
| §8.4 (диспетчер R-4/R-6) | `dispatcher.py` | 40-46 |
| §8.5 (bar source) | `bar_source.py` | 56-62 |
| §8.6 (RESET-оркестрация R-1/R-3) | цикл+диспетчер+контроллер | 54, 55, 63, 64 |
| §9 (fixture policy C-4) | conftest + h5_test_fixtures | 26, 68, 74 |
| §11 J (AST-безопасность) | test_j | 69-74 |
| §12 (критерии) | отчёты + прогоны | — |

## 3. Список созданных файлов (23 .py, все — новые, без изменений принятых)

```
runtime_orchestration/__init__.py
runtime_orchestration/assembler.py
runtime_orchestration/bar_source.py
runtime_orchestration/dispatcher.py
runtime_orchestration/errors.py
runtime_orchestration/event_loop.py
runtime_orchestration/instrument_directory.py
runtime_orchestration/lifecycle_controller.py
runtime_orchestration/run_registry.py
runtime_orchestration/tests/__init__.py
runtime_orchestration/tests/conftest.py
runtime_orchestration/tests/h5_test_fixtures.py
runtime_orchestration/tests/test_a_instrument_directory.py
runtime_orchestration/tests/test_b_run_registry.py
runtime_orchestration/tests/test_c_assembler.py
runtime_orchestration/tests/test_d_activation.py
runtime_orchestration/tests/test_e_dispatcher.py
runtime_orchestration/tests/test_f_event_loop.py
runtime_orchestration/tests/test_g_bar_source.py
runtime_orchestration/tests/test_h_end_to_end.py
runtime_orchestration/tests/test_i_determinism.py
runtime_orchestration/tests/test_j_safety_ast.py
runtime_orchestration/tests/test_k_ordering_ambiguity.py
```

Изменённых/удалённых принятых файлов: **0** (см.
PREVIOUS_STAGES_IMMUTABILITY_REPORT_H5.txt).

## 4. Список тестов (84 сценария ТЗ §11; 85 тестовых функций)

* **A (test_a_instrument_directory.py):** 1-8 — roundtrip/deep-frozen;
  незнакомая пара; незнакомый id; конфликтные повторные привязки;
  идемпотентность; ID_PATTERN (в т.ч. FIGI/ticker-строки); пустые/длинные
  figi/ticker.
* **B (test_b_run_registry.py):** 9-17 (+14b) — register/require/has;
  snapshot frozen; дубликат run id; RunNotFoundError;
  run_spec_sha256 (независимость от created_at_utc; чувствительность к
  хешам); валидация id; write-once дамп + перезагрузка + PersistenceError;
  идемпотентный attach; конфликт attach; детерминизм генератора id.
* **C (test_c_assembler.py):** 18-31 — явный путь (5 хешей == артефактам);
  частичная явность; путь выбора (INSTRUMENT/GLOBAL через контракт H.2);
  NoActiveSelectionError проброс; обёртки ошибок хранилищ; защита глубины
  записи выбора; блок вне реестра; fixture без исполнителя →
  UnsupportedBlock; несовместимая конфигурация; RunIdentityError;
  InvalidRuntimeIdentity; 2×2 → 2 RunSpec; без мутаций и без активации.
* **D (test_d_activation.py):** 32-39 — activate/reinitialize;
  отказы (CREATED/ACTIVE/PAUSED); без частичного состояния; отказ
  доставки для INITIALIZED («INITIALIZED» в сообщении); полная цепочка
  статусов.
* **E (test_e_dispatcher.py):** 40-46 — поля исхода OK; отказы с
  reason/event_id; не-broadcast; ambiguous (конструирование через
  принятый API H.3 + RunIdentityError сборщика); H3_REJECTED
  (DuplicateEvent); fail-closed конструирование; targets_for sorted +
  гейт ACTIVE.
* **F (test_f_event_loop.py):** 47-55 — полный батч; формальный порядок
  (G-6); tie-break; равные метки внутри потока; независимость от
  перестановок; дубли; каскад разрывов; ПОЛНАЯ RESET-цепочка 54(a-e);
  изоляция 55(a-d); пустой батч.
* **G (test_g_bar_source.py):** 56-62 — 7 событий из 5 баров; побитовая
  повторяемость; OHLC/время/пустота/отрицательный volume →
  BarSourceError; session-флаги; совместимость с from_mapping; явный
  stream_epoch.
* **H (test_h_end_to_end.py):** 63 — сквозной прогон с RESET-
  продолжением (2 инструмента × 2 прогона; явный+выбор путь; фазы 1-2;
  append-only trace); 64 — snapshot/restore + RESET-негатив.
* **I (test_i_determinism.py):** 65 — побитовая повторяемость полного
  состава исходов; 66 — interleaved == solo (включая RESET-вариант);
  67 — детерминированные id и дампы; 68 — инфраструктурная чистота.
* **J (test_j_safety_ast.py):** 69-74 — запрещённые импорты/вызовы/
  FORCE_TRADE; дубликаты контрактов и current_global; единственная
  точка datetime.now; ордерные символы; запрет скрытых lifecycle-
  переходов (73: `.start(` — только lifecycle_controller; `.initialize(`
  — assembler/lifecycle_controller; `.reset(` и `.resume(|.pause(
  |.complete(|.fail(` — ноль в нетестовом коде); fixture-only среда.
* **K (test_k_ordering_ambiguity.py):** 75-84 — инверсия времени (G-1);
  пересекающиеся метки двух потоков (G-2/G-6 + interleaved==solo);
  tie-break равных меток (два варианта, 12 перестановок); таблица
  нарушений входных инвариантов (78a-c); воспроизводимость с инверсией
  (79); ambiguous → РОВНО один исход (80); продолжение батча (81);
  РОВНО один исход на событие (82); без произвольного выбора, кандидаты
  не изменены (83); словарь + иерархия + ПОРЯДОК except-веток (84a-g,
  T-2.1).

Все тесты — реальные проверки поведения (реальные H.2/H.3 контракты,
реальные экземпляры, реальные сбои), не «наличие классов»; mock-
объекты не используются нигде, где сценарий требует настоящих
контрактов (единственная обёртка — RecordingDispatcher в тестах F/I/K,
ДЕЛЕГИРУЮЩАЯ реальному диспетчеру и только фиксирующая порядок).

## 5. Результаты проверок

| Прогон | Python 3.11.6 | Python 3.12.16 |
|---|---|---|
| H.5 (runtime_orchestration/tests/) | 85 passed | 85 passed |
| H.2 (эталон 159+1) | 159 passed, 1 skipped | 159 passed, 1 skipped |
| H.3 (эталон 150) | 150 passed | 150 passed |

Полные протоколы — `TEST_RESULTS_H5.txt`. Прогоны выполнены в
раскладке репозитория (runtime_orchestration рядом с базами H.2/H.3).

Дополнительные проверки: `import runtime_orchestration` и все 9
подмодулей — без циклических зависимостей; `python -m compileall` —
OK; `git status` — только `?? runtime_orchestration/`; защищённые
файлы 277/277 байт-идентичны blob'ам базового коммита до и после
реализации; якоря `strategy_api.py = 94330280…d3ee` и
`strategy_definitions/model.py = 41da2575…1090` совпадают точно.

## 6. Известные ограничения

1. Персистентность InstrumentDirectory не входит в H.5 (ТЗ §6.2);
   каталог живёт в памяти и задаётся конфигурацией владельца.
2. Дамп реестра прогонов (`save_directory`) требует существующий
   каталог (write_document_once не создаёт структуру молча —
   fail-closed H.2).
3. Метаданные `created_at_utc` RunSpec — единственная точка системного
   времени (metadata_now_utc, ТЗ §3 правило 4); в run_spec_sha256 не
   входит и в исполнении не участвует.
4. Тест 84(b) читает принятые документы спецификации из раскладки
   репозитория (`01_DOCUMENTATION/…/Samsung_V4_H5_MICRO_CORRECTION_T2_1/`);
   приёмка выполняется в этой раскладке (как и SHA-гейт conftest).
5. Смешанные переводы строк 10 diff/patch-артефактов Stage A делают
   невозможной побайтовую сверку их исходных (до нормализации git)
   копий с манифестом базового коммита; каноническое содержимое —
   blob'ы git (подробный разбор — в отчёте неизменности). Код H.2/H.3
   и исполняемые файлы Stage A сверены точно.
