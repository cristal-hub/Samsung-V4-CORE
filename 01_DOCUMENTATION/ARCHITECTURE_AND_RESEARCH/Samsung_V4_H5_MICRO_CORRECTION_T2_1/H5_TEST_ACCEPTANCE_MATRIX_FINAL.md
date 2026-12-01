# SAMSUNG V4 — STAGE H.5
# TEST ACCEPTANCE MATRIX — FINAL (редакция 4)

**Дата:** 2026-12-01.
**Источник сценариев:** `H5_RUNTIME_ASSEMBLY_TZ_CORRECTED_FINAL.md` §11
(редакция 4; 84 сценария: 1-74 — нумерация редакции 3 сохранена, 75-84 —
новая группа K, CORRECTION T-1/T-2; строка 84 дополнена T-2.1).
**Изменения относительно редакции 3:** сохранены без изменений все правки
редакции 3 (строки 54, 55, 63, 64 — RESET-семантика; 73 — запрет скрытых
lifecycle-переходов; уточнения 40, 44, 46, 52, 65, 66; критерий приёмки №10);
добавлена группа **K** (test_k_ordering_ambiguity.py, сценарии 75-84 —
детерминированное слияние потоков T-1 и перехват AmbiguousDispatchError
T-2); уточнены строки 41, 43, 48, 51 (механизм перехвата/слияния — T-1/T-2);
добавлен критерий приёмки №11. Остальные строки без изменений.
**Дополнение MICRO-CORRECTION T-2.1 (редакция 4, адресное):** строка 84
расширена статическими проверками (e)-(f) ПОРЯДКА ПЕРЕХВАТА исключений
доставки — специальная ветка `AmbiguousDispatchError` обрабатывается
РАНЬШЕ общей ветки `DispatchError` (ADE — подкласс DE, ТЗ §6.1; иначе
общий обработчик перехватил бы подкласс первым, и специальная ветка стала
бы недостижимой), плюс cross-проверка (g) с динамикой строк 80-82;
критерий приёмки №8 дополнен пунктом о порядке перехвата. Остальные строки
и все решения T-1/T-2/серии R — без изменений.
**Колонки:** № — номер сценария ТЗ; Ожидаемый результат; Проверяемый контракт
(координаты — `H5_H3_RESET_LIFECYCLE_TRACEABILITY.md`); Покрываемое требование
ТЗ. Все тесты — инфраструктурные (маркер `infrastructure`; fixture-политика
§9 ТЗ); реальные рыночные данные/сеть/брокер/системное время запрещены.

Легенда ошибок: IIE=InstrumentIdentityError; AE=AssemblyError;
RIE=RunIdentityError; RNF=RunNotFoundError; DE=DispatchError;
ADE=AmbiguousDispatchError; BSE=BarSourceError; OSE=OrchestrationStateError;
Проброс=ошибка H.2/H.3 в исходном классе (NoActiveSelectionError,
InvalidRuntimeIdentity, UnsupportedBlock, InvalidLifecycleTransition,
DuplicateEvent, OutOfOrderEvent, PersistenceError и др.).
Reason-коды исходов (R-6): OK / H3_REJECTED / NO_ACTIVE_TARGET /
NO_INSTANCE_FOR_KEY / AMBIGUOUS_TARGET (ТЗ §8.6.4).

---

## A. InstrumentDirectory (test_a_instrument_directory.py)

| № | Ожидаемый результат | Проверяемый контракт |
|---|---|---|
| 1 | bind→require_instrument_id→require_instrument_ref roundtrip без ошибок; bindings() deep-frozen (мутация → TypeError) | ТЗ §6.2; deep_freeze H.2 (validators/immutability) |
| 2 | незнакомая пара (figi, ticker) → IIE | ТЗ §5.4 |
| 3 | незнакомый instrument_id (обратный поиск) → IIE | ТЗ §5.4 |
| 4 | повторная привязка пары к ДРУГОМУ instrument_id → IIE; снимок не изменился | ТЗ §6.2 (конфликт) |
| 5 | привязка занятого instrument_id к другой паре → IIE | ТЗ §6.2 |
| 6 | идентичная повторная привязка — идемпотентный no-op | ТЗ §6.2 |
| 7 | instrument_id вне ID_PATTERN (в т.ч. FIGI "BBG000BL9H11", ticker "SBER") → IIE; использована validate_instrument_id H.3 | H.3 identity.py:59-64 |
| 8 | пустой/длинный figi/ticker → IIE | H.2 model.py:76-79 (правила scope) |

## B. RunRegistry (test_b_run_registry.py)

| № | Ожидаемый результат | Проверяемый контракт |
|---|---|---|
| 9 | register/require/has; snapshot read-only (мутация → TypeError) | ТЗ §6.3; deep-freeze H.2 |
| 10 | дубликат execution_run_id с разными хешами → RIE | ТЗ §6.3.1 |
| 11 | неизвестный run → RNF | ТЗ §6.3 |
| 12 | run_spec_sha256 детерминирован; created_at_utc не влияет | Прецедент profile_hash (H.2 validate.py:47-50) |
| 13 | изменение любого хеш-поля меняет run_spec_sha256 | ТЗ §6.3 (identity_payload) |
| 14 | невалидный execution_run_id (не snake_case) → RIE | H.3 identity.py:67-72 (тот же ID_PATTERN) |
| 15 | write-once дамп + перезагрузка; повторный дамп → PersistenceError | H.2 validators/persistence (write_document_once) |
| 16 | идентичный spec под тем же run id — присоединение без второй записи (C-7) | ТЗ §6.3.2 |
| 17 | тот же run id с отличающимся хеш-полем → RIE | ТЗ §6.3.2 |

## C. Assembler (test_c_assembler.py)

| № | Ожидаемый результат | Проверяемый контракт |
|---|---|---|
| 18 | явный путь: статус INITIALIZED; RunSpec зарегистрирован; 5 хешей == артефактам (definition_sha256, profile_hash, config_hash, passport_sha256, catalog_sha256) | H.3 manager.py:80-217; H.2 хеши (traceability редакции 2 §2.4) |
| 19 | частичная явность (2 из 3 идентификаторов) → AE | ТЗ §6.4.3a |
| 20 | путь выбора: current_for_instrument вызывается ровно с (figi, ticker); профиль/стратегия из записи; instrument_id из каталога | H.2 manager.py:135-137; ТЗ §5 |
| 21 | GLOBAL-выбор (нет INSTRUMENT-записи) работает через контракт H.2 внутри current_for_instrument; отдельных вызовов current_global() в assembler нет | H.2 log.py:66-72; AST-сценарий 70 |
| 22 | полное отсутствие выбора → проброс NoActiveSelectionError | H.2 log.py:69-72; errors.py:53 |
| 23 | неизвестная стратегия/профиль/версия → AE (причина сохранена) | H.2 stores require; обёртка слоя |
| 24 | подменённые profile_hash/config_hash в записи выбора → AE (защита глубины) | ТЗ §6.4.5; сверка с validated.* |
| 25 | definition ссылается на блок вне spec-реестра → AE (RegistryError внутри) | H.2 build_passport/verify → RegistryError |
| 26 | fixture-блок в spec-реестре без исполнителя в executive-реестре → проброс UnsupportedBlock (без 31-блочного каталога) | H.3 manager.py:171-174; C-4 |
| 27 | значение параметра вне диапазона Stage A → AE (обёртка ProfileError) | H.2 validate_profile (6 шагов, Stage A-валидация) |
| 28 | явный повтор run id с другим составом → RIE (на уровне сборщика) | ТЗ §6.4.8 + §6.3.2 |
| 29 | повторная сборка того же (definition, profile, instrument, run) → проброс InvalidRuntimeIdentity | H.3 manager.py:194-206 |
| 30 | 2 инструмента × 2 прогона → 4 экземпляра, РОВНО 2 RunSpec (присоединение) | C-7 + H.3 4-составный ключ |
| 31 | сборщик не мутирует артефакты (deep-freeze до/после); возвращает INITIALIZED, не ACTIVE; initialize() — только на СВОЁМ свежесозданном CREATED-экземпляре | ТЗ §6.4.9; C-3; R-5 |

## D. Активация (test_d_activation.py)

| № | Ожидаемый результат | Проверяемый контракт |
|---|---|---|
| 32 | activate(INITIALIZED) → ACTIVE; ActivationResult("INITIALIZED"→"ACTIVE") | H.3 lifecycle.py:114; instance.py:326-328 |
| 33 | после assemble() экземпляр НЕ активирован (INITIALIZED) | C-3; AST-сценарий 73 |
| 34 | activate(CREATED) → проброс InvalidLifecycleTransition; статус остался CREATED | H.3 lifecycle.py:130-148 |
| 35 | повторная активация ACTIVE → InvalidLifecycleTransition | H.3 таблица переходов |
| 36 | activate(PAUSED) → InvalidLifecycleTransition (resume — отдельный H.3-переход) | H.3 lifecycle.py:115-116 |
| 37 | отказ активации не оставляет частичного состояния (статус/состояние до==после) | атомарность start() (instance.py:326) |
| 38 | событие для INITIALIZED-экземпляра с совпадающим (instrument, run): диспетчер исключает не-ACTIVE → DE; сообщение содержит фактический статус "INITIALIZED" (R-4); состояние не изменилось | ТЗ §8.4/§8.6.4; H.3 instance.py:405-409 |
| 39 | полная цепочка SELECTED→BUILT→INITIALIZED→ACTIVE→EVENT PROCESSING с фиксацией статусов | ТЗ §7 |

## E. Dispatcher (test_e_dispatcher.py)

| № | Ожидаемый результат | Проверяемый контракт |
|---|---|---|
| 40 | единственный ACTIVE-адресат: accepted==True; reason_code=="OK"; state_version_after==2; kind=="event"; stream_epoch_after==текущий поток | H.3 process_event; EventProcessingResult; R-6 |
| 41 | чужой instrument/run → DE с event_id в сообщении; атрибут reason="NO_INSTANCE_FOR_KEY" (§6.1, T-2); исход NO_INSTANCE_FOR_KEY формирует ЦИКЛ (перехват на уровне события — §8.3 шаг 3) | ТЗ §8.4 (fail-closed); §6.1; §8.3/§8.6.4 (T-2) |
| 42 | run_a-события не достигают run_b и наоборот (не-broadcast) | ТЗ §8.4; H.3 ExecutionRunMismatch-семантика |
| 43 | 2 экземпляра на одном (instrument, run) с разными definition/profile → ADE при dispatch (точка raise — диспетчер, §8.4); сообщение содержит event_id и отсортированный кортеж обоих кандидатов; РОВНО один исход AMBIGUOUS_TARGET формирует цикл (§8.3 шаг 3, T-2) | H.3 manager.py:194-206 (легальность) + ТЗ §8.4/§8.3/§8.6.4 (T-2) |
| 44 | отказ process_event (DuplicateEvent) → исход failed, reason_code=H3_REJECTED, error содержит класс H.3-ошибки; состояние не изменилось | H.3 instance.py:447-452; R-6 |
| 45 | конструирование: ключ != runtime_instance_id / не-RuntimeInstance → OSE | ТЗ §8.4 |
| 46 | targets_for/instance_ids сортированы; не-ACTIVE (RESET/INITIALIZED/…) не входят в targets_for | ТЗ §8.4 + гейт C-3; R-4 |

## F. SequentialEventLoop (test_f_event_loop.py)

| № | Ожидаемый результат | Проверяемый контракт |
|---|---|---|
| 47 | N инструментов × M экземпляров: полная доставка; processed_count == len(батч) (каждое событие даёт РОВНО один исход, включая отказы доставки) | ТЗ §8.3; §8.6.2 P-7 |
| 48 | фактический порядок обработки == порядку слияния потоков §8.2 (T-1; для согласованных по времени входов == прежней сортировке K(e) — G-6) (по state_version_after/trace) | ТЗ §8.2 (алгоритм слияния, T-1) |
| 49 | равные event_time разных инструментов → детерминированный tie-break; обратный порядок входа → тот же результат | ТЗ §8.2 (tie-break) |
| 50 | равные метки в одном потоке (MARKET_DATA_UPDATE + BAR_CLOSED) → оба приняты, порядок по sequence_number | H.3 events.py:47-48; instance.py:462-471 |
| 51 | N перестановок батча → идентичные per-instance state_sha256 и execution_trace | ТЗ §8.2 (T-1: группировка+G-сортировка+слияние по M — нет зависимости от порядка поступления) |
| 52 | дубль event_id в батче → 1-й принят, 2-й → failed, reason_code=H3_REJECTED (DuplicateEvent); состояние не изменилось | H.3 instance.py:447-452; R-6 |
| 53 | разрыв sequence → failed (OutOfOrderEvent, H3_REJECTED); батч продолжается; каскад отказов детерминирован и ограничен данным экземпляром | H.3 instance.py:453-461 |
| 54 | **RESET-цепочка в цикле (R-1/R-3):** (a) RESET_REQUESTED старого потока в ACTIVE-батче: принят в общем порядке слияния (§8.2, T-1); kind="reset"; accepted=True; reason_code="OK"; статус RESET сразу после обработки; state_version_after==prev+1; stream_epoch_after==prev+1; events_processed==0/last_event==None (новый курсор); (b) события НОВОЙ эпохи (seq=1..) в том же батче: НЕ обрабатываются — reason_code=NO_ACTIVE_TARGET, error содержит фактический статус "RESET" и event_id; состояние не изменилось; (c) события старого потока, доставленные ДО сброса (ACTIVE): H3_REJECTED OutOfOrderEvent/DuplicateEvent — вердикт H.3; (d) явный reinitialize() → INITIALIZED (НЕ ACTIVE), epoch сохранён, state_version+1; попытка доставки до активации → NO_ACTIVE_TARGET ("INITIALIZED"); (e) явный activate() → ACTIVE; новая эпоха seq=1 принята (после старого seq=N); событие старой эпохи → H3_REJECTED OutOfOrderEvent; trace append-only: запись reset (trigger="event") в конце, история сохранена | H.3 instance.py:405-409, 440-446, 453-461, 473-474, 543-599 (582), 285-324, 326-328, 756-788; lifecycle.py:111-127; ТЗ §8.6.1-8.6.2 |
| 55 | **Изоляция при отказе и RESET (R-1/R-3):** (a) RESET одного экземпляра в общем батче: остальные продолжают обработку согласно общей очереди (исходы OK; state_sha256/trace == solo); сброшенный не останавливает остальных (P-5); (b) отказ одного экземпляра не меняет state_sha256/trace остальных (P-6); (c) скрытых lifecycle-переходов нет: статусы всех экземпляров до/после соответствуют только явным операциям (сброшенный — RESET, остальные — ACTIVE) + AST 73; (d) пустой батч → OSE | H.3 manager.py:263-265; транзакционность instance.py:509-541; test_f_isolation H.3; ТЗ §8.6.2 P-5/P-6; AST 73 |

## G. BarSource (test_g_bar_source.py)

| № | Ожидаемый результат | Проверяемый контракт |
|---|---|---|
| 56 | 5 баров → ровно 7 событий (SESSION_STARTED + 5 BAR_CLOSED + SESSION_ENDED), sequence 1..7 | ТЗ §8.5 |
| 57 | побитовая повторяемость events() | ТЗ §8.5 (детерминизм) |
| 58 | нарушенная OHLC-геометрия → BSE | H.3 events.py:137-174 (validate_bar_payload) |
| 59 | немонотонное время баров → BSE | ТЗ §8.5 |
| 60 | пустой набор → BSE | ТЗ §8.5 |
| 61 | open_session=False/close_session=False → только BAR_CLOSED | ТЗ §8.5 |
| 62 | события валидны для RuntimeEvent.from_mapping (9 полей); отрицательный volume → BSE (бар не «чинится»); stream_epoch — явный аргумент конструктора (не «подгоняется» под экземпляр — R-3) | H.3 events.py:224-355; ТЗ §8.5 |

## H. End-to-end (test_h_end_to_end.py)

| № | Ожидаемый результат | Проверяемый контракт |
|---|---|---|
| 63 | **Сквозной прогон с RESET-продолжением (R-1/R-3):** ФАЗА 1 — 2 инструмента ("sber", "gazp") × 2 прогона; сборка через выбор/явный путь; ЯВНАЯ активация обоих; 2 независимых bar-набора (по M=7 событий: SESSION_STARTED+5 BAR_CLOSED+SESSION_ENDED); единый батч → у обоих: ACTIVE, state_version==1+M==8, trace длины M (только event-записи; init-записей нет), block_outputs соответствуют fixture-блокам. ФАЗА 2 — батч: RESET_REQUESTED A (seq=8, старый epoch) + события новой эпохи A (seq=1.., новый epoch): RESET_REQUESTED принят (kind="reset"); события новой эпохи → NO_ACTIVE_TARGET (статус "RESET"); B в том же батче продолжает обработку без изменений (P-5); reinitialize() → INITIALIZED (epoch сохранён; state_version+1); событие до активации → NO_ACTIVE_TARGET ("INITIALIZED"); activate() → ACTIVE; финальный батч: новая эпоха A seq=1..K принята; событие старой эпохи A → H3_REJECTED OutOfOrderEvent; итог A: state_version==(1+M)+1+1+K, trace содержит запись reset trigger="event" В КОНЦЕ (append-only); итог B не изменён фазой 2 | Вся цепочка §5-§8 ТЗ; H.3 lifecycle.py:111-127; instance.py:543-599, 582, 285-324, 326-328, 756-788; ТЗ §8.6 |
| 64 | **Snapshot/restore с RESET-политикой (R-3):** (a) snapshot обоих экземпляров до dispatch → restore в подготовленные копии (CREATED→initialize→INITIALIZED) → restore НЕ активирует (статус INITIALIZED) → ЯВНАЯ активация → продолжение dispatch → идентичные результаты; (b) RESET-негатив: snapshot статуса RESET (lifecycle_status="RESET") → restore в подготовленную копию → InvalidLifecycleTransition (RESET вне SNAPSHOT_STATUSES_RESTORE_ALLOWED); restore В RESET-экземпляр → InvalidLifecycleTransition (RESTORE_TARGET_STATUS); статусы/состояния целей не изменены; после reinitialize() snapshot INITIALIZED восстанавливается штатно (без активации) | H.3 lifecycle.py:151-181 (155, 158-162, 174-177); instance.py:674-754; ТЗ §8.6.1 |

## I. Детерминизм (test_i_determinism.py)

| № | Ожидаемый результат | Проверяемый контракт |
|---|---|---|
| 65 | повтор того же набора событий → побитово идентичные: порядок, runtime states, traces, итоговые state_sha256, полный состав outcomes (включая reason_code) | ТЗ §11 (E); H.3 test_g_determinism-прецедент; R-6 |
| 66 | interleaved == solo на уровне оркестрации; в варианте с RESET: совместный прогон с RESET одного экземпляра == комбинация solo-прогонов | H.3 test_f/test_g; ТЗ §8.6.2 P-5/P-6 |
| 67 | с детерминированными генераторами id — идентичные идентификаторы и run_spec_sha256 (без created_at_utc) | H.3 SequentialIdGenerator; ТЗ §6.3 |
| 68 | инфраструктурная чистота среды (нет реальных данных/сети/брокера/системного времени) | C-4; ТЗ §0 |

## J. Safety AST (test_j_safety_ast.py)

| № | Ожидаемый результат | Проверяемый контракт |
|---|---|---|
| 69 | AST runtime_orchestration/: нет сети/процессов/брокера/pandas/numpy/threading/asyncio; нет open/eval/exec/system/popen/environ; нет FORCE_TRADE | Прецедент H.3 test_h_safety |
| 70 | ни один контракт H.2/H.3 не переопределён в новом пакете | Прецедент test_no_duplicate_contract_classes_in_h3_sources |
| 71 | datetime.now — максимум 1 точка (метаданные RunRegistry); ноль в assembler/dispatcher/event_loop/lifecycle_controller/instrument_directory/bar_source | ТЗ §3.4 |
| 72 | API без ордерных символов (order/sell/buy/position) | Прецедент H.3 test_h_safety |
| 73 | **Запрет скрытых lifecycle-переходов (R-5):** `\.start\(` — только lifecycle_controller.py и тесты; `\.initialize\(` — только assembler.py (шаг 9, свой CREATED-экземпляр), lifecycle_controller.py и тесты; `\.reset\(` — НОЛЬ в нетестовом коде пакета; `\.resume\(|\.pause\(|\.complete\(|\.fail\(` — НОЛЬ в нетестовом коде пакета | C-3 + R-5 enforcement; ТЗ §7.10/§8.6.5 |
| 74 | в tests/ нет register_initial_catalog (fixture-only среда) | C-4 enforcement |

## K. Детерминированное слияние потоков и неоднозначная доставка
## (test_k_ordering_ambiguity.py, сценарии 75-84; CORRECTION T-1/T-2)

| № | Ожидаемый результат | Проверяемый контракт |
|---|---|---|
| 75 | один поток, инверсия времени (seq=1 @10:01; seq=2 @10:00): порядок обработки == sequence-порядку (НЕ порядку времени; нет молчаливой перестановки — G-1); исход seq=1 == OK; исход seq=2 == failed, H3_REJECTED, error содержит OutOfOrderEvent (проверка №9 H.3); порядок доказуем по state_version_after/trace; состояние осталось на seq=1 | ТЗ §8.2 (G-1, T-1); H.3 instance.py:462-471 (№9); ТЗ §11.K (H.5 не меняет семантику H.3) |
| 76 | два независимых потока с пересекающимися timestamp: порядок обработки == слиянию §8.2 (для согласованных входов == прежней сортировке K(e) — G-6); interleaved == solo; обратный порядок входа → тот же порядок/исходы | ТЗ §8.2 (G-2, G-6); H.3 test_f_isolation |
| 77 | одинаковые timestamps в разных потоках ((a) разные инструменты; (b) один инструмент, два прогона): stable tie-break по M = (instrument_id, execution_run_id, stream_epoch, sequence_number, event_id); обратный порядок входа и N перестановок → идентичный порядок и исходы | ТЗ §8.2 (tie-break M, G-2) |
| 78 | нарушения входных инвариантов — fail-closed с учётом H.3 (таблица §8.2): (a) повтор sequence: второй → H3_REJECTED (OutOfOrderEvent, №8), состояние не изменилось; (b) пропуск sequence: seq=3 → H3_REJECTED (№8: ожидается 2), НО кросс-батчевое продолжение 1,2→3,4 принимается (слияние не отвергает «дыры» заранее — G-3); (c) нарушение epoch: старая эпоха в ACTIVE → H3_REJECTED (OutOfOrderEvent, №6); до активации → NO_ACTIVE_TARGET (гейт); ни один случай не молчит; все вердикты — H.3 или гейт (G-7) | ТЗ §8.2 (таблица нарушений, G-3/G-4/G-7); H.3 instance.py:440-446 (№6), 453-461 (№8) |
| 79 | воспроизводимость: повтор того же входного набора → идентичные порядок и полный состав исходов (включая reason_code); N перестановок → идентичные порядок, исходы, state_sha256, trace (включая вариант с инверсией времени из 75 — G-2) | ТЗ §8.2 (G-2); усиление 51/65 |
| 80 | два ACTIVE-экземпляра на одном (instrument, run) (конструирование как в 43): одно событие через цикл → РОВНО один исход: reason_code="AMBIGUOUS_TARGET", accepted=False, runtime_instance_id=None, kind=None, state_version_after=None, stream_epoch_after=None; error содержит event_id и отсортированный кортеж ОБОИХ кандидатов | ТЗ §8.3 шаг 3, §8.4, §8.6.4 (T-2) |
| 81 | продолжение после ambiguous: батч [ambiguous X; независимое событие Y с единственным адресатом] → исход X == AMBIGUOUS_TARGET; Y обработан успешно (OK, state_version вырос, trace дополнен); батч не прерван; processed_count == 2 | ТЗ §8.3 шаг 3 (T-2: отказ одного события не прерывает батч); P-7 |
| 82 | батч из K событий, одно ambiguous: processed_count == K; len(outcomes) == K; РОВНО один исход AMBIGUOUS_TARGET; остальные — по своим доставкам; ни одного дубликата исхода и ни одной потери; порядок исходов == слиянию §8.2 | ТЗ §8.3 (T-2), §8.6.2 P-7; §8.2 (T-1) |
| 83 | отсутствие случайного выбора: после ambiguous-события state_version/trace/state_sha256 ОБОИХ кандидатов НЕ изменились; targets_for возвращает обоих (сортированный кортеж); повторный прогон → идентичный исход и идентичный кортеж кандидатов (детерминизм, не «первый побеждает») | ТЗ §8.4 (raise-only, T-2), §8.6.5 (запрет произвольного выбора) |
| 84 | словарная согласованность и ПОРЯДОК ПЕРЕХВАТА (статическая, стиль J; порядок перехвата — T-2.1): ADE.reason == "AMBIGUOUS_TARGET"; DE.reason ∈ {"NO_INSTANCE_FOR_KEY","NO_ACTIVE_TARGET"} (§6.1); ТЗ §8.6.4 содержит все пять кодов; матрица содержит строки 80-84; ни одного reason_code вне словаря в компонентах пакета; (e) AmbiguousDispatchError — ПОДКЛАСС DispatchError (issubclass по errors.py — объявление §6.1); (f) в event_loop.py специальная ветка перехвата ADE стоит РАНЬШЕ общей ветки DE (структурная проверка порядка except-веток — T-2.1); (g) cross-проверка с динамикой: ambiguous-событие — РОВНО один исход AMBIGUOUS_TARGET с event_id и кортежем кандидатов (80), следующие события батча продолжаются (81-82) | ТЗ §6.1, §8.3 шаг 3 (T-2.1), §8.6.4 (T-2); закрытый словарь A-10 |

---

## Критерии приёмки пакета в целом (сводка §12 ТЗ, редакция 4)

1. 84/84 сценария зелёные (артефакт TEST_RESULTS_H5.txt: сценарии 1-74 и
   группа K 75-84; протоколы полные, обе версии Python, честная фиксация
   недоступности — OQ-05).
2. Регрессия неизменна: H.2 = 159 passed + 1 skipped; H.3 = 150 passed.
3. 0 изменённых/удалённых принятых файлов; PREVIOUS_STAGES_IMMUTABILITY_REPORT_H5.txt: 0 расхождений; якоря 94330280…/41da2575… не изменились.
4. Новый код — только из §10 ТЗ; runtime_orchestration/ в корне репозитория; только stdlib; deep-frozen наружные структуры; write-once соблюдён.
5. Fixture-политика §9 подтверждена (26, 68, 74); маркировка `infrastructure` на всех тестовых файлах.
6. README_STAGE_H5.md содержит таблицу «контракт → источник», алгоритм слияния потоков (§8.2, T-1) с обоснованием tie-break и таблицей нарушений входных инвариантов, lifecycle orchestration (§7), RESET-оркестрацию и политику недоставляемых событий (§8.6) и примечание о нумерации.
7. **(R-8, §12.10) RESET-согласованность:** §8.6 ↔ §7 ↔ фактический lifecycle H.3 непротиворечивы; сценарии 54/55/63/64 проверяют РЕАЛЬНЫЕ переходы; автоактивации/авто-реинициализации/скрытых переходов/межбатчевых буферов нет; каждый отказ доставки явен (reason_code §8.6.4).
8. **(T-серия, §12.11, T-1/T-2/T-2.1)** Ordering и error-handling согласованы: слияние §8.2 сохраняет sequence-порядок внутри потока всегда (75) и детерминировано между потоками (76/77/79); нарушения sequence/timestamp/epoch не обрабатываются молча (78); AmbiguousDispatchError → РОВНО один исход AMBIGUOUS_TARGET (80-82); после ambiguous независимые события продолжают обрабатываться (81/82); кандидаты не изменены, случайного выбора нет (83); AMBIGUOUS_TARGET — в словаре §8.6.4 и в матрице (84); порядок перехвата зафиксирован (T-2.1): специальная ветка ADE — раньше общей ветки DE, AMBIGUOUS_TARGET не попадает в общий обработчик как NO_INSTANCE_FOR_KEY/NO_ACTIVE_TARGET (84 (e)-(f)); решения редакции 3 (серия R) сохранены без изменений.
