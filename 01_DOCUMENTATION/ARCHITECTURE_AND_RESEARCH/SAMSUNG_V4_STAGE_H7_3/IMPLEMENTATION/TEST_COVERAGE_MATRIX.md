# SAMSUNG V4 — STAGE H.7.3 IMPLEMENTATION
# TEST_COVERAGE_MATRIX — МАТРИЦА ТЕСТОВОГО ПОКРЫТИЯ

**Дата:** 2026-12-03. **Среда запуска:** Python 3.12.16 / pytest 9.0.2
(локальная среда исполнения; версия интерпретатора задокументирована —
ТЗ §12 не фиксирует версию). **Команда:** `python3 -m pytest
virtual_position/tests -q` → **179 passed** (≈2.2 c; без сети/брокера/
секретов — только stdlib + принятые пакеты).

---

## 1. Файлы тестов по группам

| Группа | Файл | Тестов | Что покрывает |
|---|---|---:|---|
| A | test_group_a_dictionaries_errors.py | 10 | закрытость словарей (точный состав всех 20+ реестров); документальный порядок; forbidden-словари присутствуют и недостижимы; неизменяемость tuple; неизвестные значения → контролируемый отказ (kind/journal/source/reason); иерархия исключений точно; StateError.reason ∈ закрытый словарь; исключения принятых пакетов без маскировки |
| B | test_group_b_policy.py | 12 | полная валидная политика + frozen; детерминизм position_config_sha256 (одинаковые данные → одинаковый hash; изменение → другой); fail-closed неверный sha; все 11 обязательных блоков (отсутствие → ConfigError, никаких дефолтов); ОБЕ fees-суммы обязательны (отсутствие ≠ 0; явный 0 легален); некорректные типы/значения (13 негативных кейсов); OWNER_MAPPING-резолюция direction/quantity (отсутствие → None→диагностика); NQ-5 provider-регистрация (пустой список/дубликаты/не-lex запрещены); смена конфигурации при непустом реестре → ConfigError (PD-17); окно после RESET при пустом реестре (NQ-8); повтор той же политики → no-op; смена при UNRECOVERED запрещена |
| C | test_group_c_pricing.py | 20 | валидные ExecutionPrice/ReferencePrice + frozen + identity; структурная валидация §2.2 (price≤0/NaN/time_policy/sha-подмена); неверный provider (NQ-5) → PRICE_VALIDATION_FAILED + retry; пустой список provider невозможен; provider из чужого списка; SAME_EVENT_LATER_POINT (легальный/чужое событие); LATER_EVENT (легальный/не-последующее); look-ahead (state_version < S) → PRICE_CAUSALITY_REJECTED; PRICE_EPOCH_MISMATCH; PRICE_SIGNAL_MISMATCH; stale-семантика через причинность; forbidden fallbacks недостижимы (отсутствие цены → диагностика, MarketDataView не источник); precision: tick_size/price_precision → PRICE_PRECISION_MISMATCH без округления; units: пустые метки → ConfigError; диагностика цены не занимает state-слот и не двигает applied |
| D | test_group_d_model_journal.py | 12 | immutable model; PD-1 identity (детерминизм, epoch/seq различают, прямая сверка canonical payload); инварианты VirtualPosition (remaining≤opened; CLOSED/CLEARED/OPEN-правила; NaN/bool/FLAT); record_sha256 воспроизводим (БЕЗ processing_timestamp); digest/digest_for + независимость от меток владельца; append-only (frozen; попытка мутации отклоняется); RESET журнал не очищает (нет API очистки); verify_digest/verify_record выявляют подмену; дыры record_index → fail-closed; transition_sha256 стабильность (processing вне identity); некорректные kinds/нарушения инвариантов сборки; полная родословная N-15 в переходе и журнале |
| E | test_group_e_state_machine.py | 22 | каноническая FSM-таблица (3 state-changing + 5 diagnostic); небылицы отсутствуют в словарях; все 4 ветвления signal_kind × статус; 14 ситуаций (1,2,3/4 FSM-уровень+unreachable-обоснование, 5,6,7,8,9,11-путь, 13,14); guard 0 UNRECOVERED; guard 1 класс A ноль эффектов; guard 2 связка пары; guard 3 allowed=False + PREFIX_NOT_CONFIRMED; guard 4 EPOCH_MISMATCH; терминальность/запрет переоткрытия (новый seq → новый id); отсутствие частичных мутаций после серии отказов; атомарность перехода (журнал↔состояние); все 8 kinds зарегистрированы; UNSUPPORTED_OPERATION недостижим через публичный apply |
| F | test_group_f_manager_protocols.py | 17 | bootstrap v≥2; A+2 РОВНО (сценарий A; A/A+1 → GAP); последовательность +1; no-op повторов БЕЗ записей журнала; confirmed == якорь сигнала РОВНО; сценарии 1/2/5/6/7/10/11 матрицы; два реестра не смешиваются; event_id ≠ ключ идемпотентности; INDETERMINATE не доходит до apply; сценарий B (K+1; дубль K no-op; K+2 GAP); glue-гейт RECOVERY_CONSISTENCY на публичных API (K==J; identity; RECOVERED≠PASSED); read-API (все методы) |
| F2 | test_group_f2_accounting_pd10.py | 14 | числовые примеры A–E точно (A: 95/5/0-streak/unrealized 95; B: −55; C: SHORT +95 с GROSS-экспозицией 1000; D: нулевые комиссии; E: RESET — все денежные поля None, fees сохранены, replay бит-в-бит); BREAKEVEN −5 и запрет двойного списания; PD-10 §6: 4 утверждённых числовых примера; LONG+SHORT без взаимозачёта; формула без sign(direction) (AST-проверка кода); FLAT⇒0 при подтверждении; отсутствующий/чужой-эпохи/устаревший mark → None+причина (никогда ноль); ExecutionPrice не заменяет mark; направление в PnL и НЕ в экспозиции; UNITS_INCOMPATIBLE зарезервирован (v1-недостижимость документирована); scope=один rid (нет кросс-instance API) |
| F3 | test_group_f3_reset_recovery.py | 23 | S-1…S-5, S-6/S-9, S-7 (multi-epoch replay бит-в-бит), S-8 (дыра), S-10 (подмена hash), S-11 (api-RESET без якоря + лечение смежным RESET), S-13/S-14 (CONFLICTING_RESET/смежность); 14-шаговый restore trace РОВНО (A+2..K → snapshot → restore → start → recover → раздельные watermark'и → гейт → K+1; дубль K no-op; K+2 GAP); R4/R5/R6/R7/R9/R10/R11/R12/R13/R17/R18 через публичные API |
| G | test_group_g_boundaries_ast.py | 35 | AST-гейты запрещённых импортов (22 модуля-запрета по всем 11 модулям ядра); decision_engine только bare-bootstrap; без RiskContext-конструирования; без реализации Risk Gate внутри VPM; без записи DC-9; без FORCE_TRADE/брокеров/LIVE; без времени/случайности (модули запрещены целиком); без сетевых/файловых вызовов; направление зависимостей (принятые пакеты НЕ импортируют VPM); только разрешённые импорты; ацикличность графа (DFS); негативная валидация гейтов (инъекция нарушений детектируется; чистый модуль не детектируется — гейты НЕ «всегда зелёные»); изоляция защищённых компонентов; без потоков/async; stdlib-only |
| G2 | test_group_g2_audit_determinism.py | 14 | матрица аудита ERROR_MODEL §6 — все 10 строк таблицы как проверяемые исходы; детерминизм N-23: два независимых прогона одинаковых входов → идентичные журналы/digest/записи бит-в-бит; recover() воспроизводит состояние бит-в-бит; processing_timestamp вне identity (V-9=B); отсутствие wall-clock в выходах |

**ИТОГО: 179 тестов, 179 passed, 0 failed, 0 skipped.**

## 2. Покрытие обязательных свойств тестирования (ТЗ §12)

| Требование ТЗ | Покрытие |
|---|---|
| 1. Каждая группа A–G — отдельный набор | §1 (10 файлов; группа F в трёх файлах по предмету) |
| 2. Каждый инвариант — тест или обоснование невозможности | AI-1…AI-17 покрыты (см. PD_TRACEABILITY §2); обоснования: ситуации 3/4 (E9/E22 — нет канала частичных операций в v1); LIMIT-1 (окно подтверждений без записей журнала — fail-closed через гейт C-5) |
| 3. PD-1…PD-20 трассируемы | PD_TRACEABILITY_MATRIX (таблица PD→модуль→тест) |
| 4. Все ошибки имеют тесты | Группа A (иерархия) + AUD1–AUD5 + E12–E19 (каждый класс с эффектами) |
| 5. Все fail-closed сценарии имеют тесты | GAP/EPOCH/BASELINE/PREFIX/CONFLICTING_RESET/UNRECOVERED/дефекты журнала/цена/протокол — F, F3, AUD, E |
| 6. Числовые accounting-сценарии A–E | ACC1…ACC6 (точные значения из ACCOUNTING_AND_PNL_MODEL §11) |
| 7. Advance/apply сценарии | 12 строк матрицы H7_3_3 §2 — F5–F11 (+2/3/4/6/7/9 полные; остальные через эквивалентные пути) |
| 8. Restore-сценарии | 14-шаговый trace РОВНО + S-1…S-16 + R1…R18 (достижимые через публичные API) |
| 9. Повтор → журнал/digest бит-в-бит | DET1/DET2 |
| 10. Без брокера/сети/секретов | тесты используют только принятые in-memory фабрики; G1/G8/G15 |
| Регрессия принятых стадий раздельно | IMPLEMENTATION_TEST_REPORT §3 (93/53/62/180/85/150/159+1 — все совпали) |

## 3. Что НЕ тестируется автоматически и почему (ТЗ §12.2)

| Пункт | Обоснование |
|---|---|
| Сценарии 3/4 матрицы (увеличение/частичное закрытие через apply) | В v1 НЕТ публичного канала частичных операций (PD-5: EXIT закрывает всё; PD-2: ENTRY@OPEN → ENTRY_IGNORED); kind/reasons поддержаны закрытым словарём и FSM-таблицей — покрыты E9 (FSM-уровень) и E22 (недостижимость через apply) |
| Управление lifecycle H.3 (start/activate) | VPM не управляет lifecycle H.3 (протокол §6); R17/R18 покрыты контрактно (G-тест отсутствия методов + docking-контракт) |
| Сетевые/брокерские отказы | Компонент в принципе не содержит сетевых путей (G1/G8) |
| Внешняя персистентность журнала | v1: журнал in-memory (PD-13); персистентность — H.7.6 |
| RECOVERY_CONSISTENCY с реальным H.3 RuntimeInstance | Гейт исполняется glue на публичных API обеих сторон; тест F16/RESTORE использует публичный state_snapshot() VPM и синтетический конверт H.3-стороны (полный интеграционный прогон с H.3 — будущая docking-стадия владельца) |
