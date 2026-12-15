# HE-P16 R1 — STAGE F3 PARITY ARCHITECTURE CLOSURE (Phase F)

**Статус результата:** PARTIAL DESIGN CLOSED FOR OWNER REVIEW. **НЕ** READY FOR PRODUCTION IMPLEMENTATION.
**Метод:** каждое утверждение проверено по коду HEAD; находки GLM-3 (D-F3-1..D-F3-5) проверены, одна опровергнута кодом; production-код не изменялся.

---

## 1. F1 (задания) — Разделение F3-A / F3-B

### 1.1. Ключевая находка R1: D-F3-2 red team частично опровергнут кодом

Обзор GLM-3 (§6.2 D-F3-2) утверждал: «сами механизмы (C04-A хвостовая сверка; C04-C run-binding; C04-D certificate↔carrier identity; C04-E EMPTY_PARITY_SET_REFUSED) в коде отсутствуют» — и выводил, что B-4..B-8 требуют правок защищённого `correlate_delivery_report` (конфликт с гейтом «только новые файлы»).

**Фактическая проверка R1 по коду HEAD (Correction 03R, интегрирована в защищённый baseline):**

| Механизм | Заявление red team | Фактическое состояние кода |
|---|---|---|
| C04-A/B-4: хвостовая сверка parity_records с живым журналом | «в коде отсутствуют» | **РЕАЛИЗОВАНО**: `carrier_integration.py:1952-1963` — tail-identity (`is` или бит-в-бит `as_dict`+digest), typed refusal `CORRELATION_PARITY_JOURNAL_MISMATCH` (код в закрытом словаре :289) |
| C04-D/B-7: certificate↔carrier identity | «в коде отсутствуют» | **РЕАЛИЗОВАНО**: `:1744+` — 4 identity-поля каждого сертификата против контура, `CORRELATION_CERTIFICATE_CARRIER_MISMATCH` (:288) |
| C04-E/B-8: ноль сравнений ≠ VERIFIED | «в коде отсутствуют» | **РЕАЛИЗОВАНО**: `:1736-1743` — пустой сравниваемый объём → `CORRELATION_NO_PARITY_COMPARISON` (:290) |
| C04-B/B-5/B-6: witness последнего бара корреляции | частично | **РЕАЛИЗОВАНО**: `:1970-2010` — last_observation vs `carrier.state_payload()["last_bar"]` и `instance.state_payload()["last_bar"]`, `CORRELATION_LAST_BAR_WITNESS_MISMATCH` |
| run-binding для харнесса | «требует правок» | `CORRELATION_RUN_MISMATCH` существует (:272); для F3-A харнесса достаточно существующих корреляционных отказов + собственной привязки источников по execution_run_id (read-only) |

**Следствие для архитектуры:** противоречие «read-only F3 ↔ изменения F1-owned файла» **острее, чем считалось** (D-F3-2 было основанием разделения — теперь наоборот): существующие F1-механизмы покрывают почти весь набор отказов, и F3-A (read-only harness) может строиться поверх них **без единой правки защищённых файлов**. Разделение сохраняется, но F3-B сужается.

### 1.2. Разделение объёмов

**F3-A — Read-only parity harness (будущая реализация, только новые файлы):**

* независимые новые модули (например, `verification/he_p16_stage_f3/harness/` по master-roadmap §16);
* чтение существующих артефактов: DeliveryReport (DELIVERED-гейт WIR:311-370), `carrier.certification_log`/`parity_log`/`progression_view`/`state_payload`, `instance.execution_trace()`/`state_payload()`, layer journals + RECONCILED, frozen конверты TC-1/TC-2;
* вызов `correlate_delivery_report` (публичный API F1) как одной из секций — отказы корреляции транслируются в статусы секций;
* собственные сравнения identity/order/config/детерминизм с индексированием (§4);
* классификация расхождений по reason-code taxonomy (§5) и статусы (§3);
* отчёт `parity_report` фиксированной схемы; AST-гейт read-only (не мутирует исследуемые объекты, не открывает сеть, не читает wall-clock);
* **никаких изменений production-компонентов.**

**F3-B — Возможные будущие F1-коррекции (отдельная работа):**

* отдельный scope/allowlist/SHA-проверка/разрешение владельца;
* содержимое после R1-аудита: **существенно сузилось**. Единственные кандидаты, которые R1 подтвердил как осмысленные: (а) частичное усиление witness для MARKET_DATA_UPDATE (Phase G — отдельная спецификация, H.3 не трогается, файл F1-owned); (б) расширение reason-кодов корреляции, если владельцем будет принято решение о per-segment рефлексии в корреляторе (сейчас сегментная семантика — обязанность харнесса, F3-A).
* F3-A не тайно зависит от F3-B: каждый сценарий F3-A специфицирован на существующих API.

## 2. F2 (задания) — Полная система статусов

### 2.1. Замечание к T-19 (D-F3-1 подтверждено)

T-19 прошлой поставки («полный прогон → все разделы VERIFIED, позиционные NOT_COLLECTED») недостижим для production-сборки: F1-контур не подключён к HE-3-композиции (Q-3 не решён) ⇒ ленты контура отсутствуют ⇒ секции `payload_ohlcv`/`progression` не могут быть VERIFIED. Формулировка T-19 пересмотрена (§7).

### 2.2. Статусы (расширение системы проекта: VERIFIED/PARTIAL/UNAVAILABLE/NOT_COLLECTED)

| Статус | Критерий | Правила |
|---|---|---|
| `VERIFIED` | сравнение фактически выполнено на полном заявленном объёме; 0 расхождений; источник refuse-проверен | объявляется ТОЛЬКО после фактических сравнений; 0 сравнений ≠ VERIFIED (B-8) |
| `MISMATCH` | сравнение выполнено; найдено расхождение в заявленном объёме | всегда с reason_code и минимальным воспроизводимым входом; runner-итог FAIL |
| `PARTIAL` | сравнение на подмножестве объёма с ЯВНЫМ перечнем непроверенного и причиной (L-1/L-2, «историческая голова» tail-witness) | запрещён без перечня и причины |
| `UNAVAILABLE` | источник существует, но precondition не выполнен (не DELIVERED / не RECONCILED / контур несогласован) | сравнение не начиналось; NOT_DEFECT, но блокирует итоговый PASS |
| `NOT_COLLECTED` | источник не собирался данным прогоном по конструктивной причине (F1-контур не подключён — Q-3) | честный статус; НЕ автоматически MISMATCH |
| `NOT_APPLICABLE` | секция неприменима к данному прогону/событию (bootstrap-MISSING, reset-NOT_APPLICABLE, одноинструментальный прогон для multi-instrument-срезов) | отличие от NOT_COLLECTED: неприменимость доказуема пер-событийными данными |
| `BLOCKED` | секция не может начаться из-за отказа другой секции (например, identity MISMATCH делает payload-сравнение бессмысленным) | с reason_code блокирующей секции |
| `ERROR` | сам харнесс столкнулся с внутренней ошибкой/мусором источника (malformed evidence) | никогда не маскируется в другой статус |

### 2.3. Переходы и итоговый статус

```
источник → [precondition] ──нет──→ UNAVAILABLE
                 │да
                 ▼
          [собираемость] ──нет (конструктивно)──→ NOT_COLLECTED
                 │да
                 ▼
          [применимость] ──нет (доказуемо)──────→ NOT_APPLICABLE
                 │да
                 ▼
          [зависимости] ──отказ соседней секции──→ BLOCKED
                 │ок
                 ▼
          [сравнение] ──расхождение──→ MISMATCH
                 │выполнено частично──→ PARTIAL (перечень+причина)
                 │внутренняя ошибка──→ ERROR
                 │полный объём, 0 расхождений──→ VERIFIED
```

Итоговый статус отчёта: `PASS` ⇔ все секции VERIFIED или NOT_APPLICABLE (применимость доказана); иначе `FAIL` (любой MISMATCH/ERROR), `INCOMPLETE` (есть UNAVAILABLE/NOT_COLLECTED/PARTIAL/BLOCKED — неполная проверка не выглядит как полная сертификация). **Запрещены:** агрегированный «общий VERIFIED»; превращение NOT_COLLECTED/UNAVAILABLE в VERIFIED; автопревращение отсутствия данных в MISMATCH. Тест T-19 переформулирован: *«production-сборка: identity/order/acceptance/audit/determinism VERIFIED; payload_ohlcv/progression/position_context NOT_COLLECTED (контур не подключён, Q-3); итог INCOMPLETE»*; полный-VERIFIED вариант достижим только на сборке с подключённым контуром (тестовая конфигурация).

## 3. F3 (задания) — Segmented vs continuous parity

### 3.1. Требование идентичности запусков (принимается находка D-F3-3)

Сравнение `concat(сегментов) == непрерывный прогон` имеет смысл ТОЛЬКО при побитовой идентичности релевантной конфигурации:

| Поле | Источник | Правило |
|---|---|---|
| `execution_run_id` | VirtualRunConfig (caller-provided) | точное равенство во всех сегментах и в непрерывном прогоне (frozen config — `virtual_integration.py:21-22,206-209`) |
| `stream_epoch` | H.3/notice | сегменты нумеруются последовательно; сравнивается семантика epoch-переходов, не «равенство числа» |
| полный релевантный config | VirtualRunConfig + dataset_sha256 | canonical-digest сравнение: `config_digest` в parity-отчёте; расхождение → `CONFIG_MISMATCH`, сравнение BLOCKED |
| dataset | dataset_sha256 (HE-1 immutability) | точное равенство |

Дополнительно (R1): `runtime_instance_ids` (множество, sorted), версия протокола паритета; **запрещено** объявлять эквивалентность по совпадению итоговых чисел (задание §8 F3).

### 3.2. Определения

* **continuous run:** один запуск драйвера, одна лента контура, без restore-рестартов в середине (restore в конце прогона — не сегментация).
* **segmented run:** прогон, разбитый строгими restore-рестартами; каждый сегмент — legitimate лента с нуля (L-1/L-5); идентичность логического прогона доказывается ЯВНОЙ конкатенацией лент + identity-гейтами каждой позиции.
* **допустимые reset/segment semantics:** сегментация только через штатный strict restore пары (OD-F1-C01-01); reset-события потока — НЕ сегментация (F1-контур отказывается следовать сбросам — `CONTOUR_RESET_NOT_SUPPORTED`).
* **когда сравнение имеет смысл:** config_digest идентичен; обе стороны завершены (DELIVERED/RECONCILED).
* **когда BLOCKED:** расхождение config_digest/execution_run_id/dataset_sha256; недоступен любой обязательный источник (§6).
* **исключение сравнения разных запусков:** identity-гейт каждой позиции (event_id/sequence/instrument/epoch + execution_run_id) + run-binding отчёта; чужая genuine-лента → `RUN_BINDING_MISMATCH`/`CERTIFICATE_CARRIER_MISMATCH` (существующие отказы корреляции).
* **provenance-учёт конфигурации:** `config_digest` вычисляется харнессом read-only из VirtualRunConfig + dataset manifest; включается в parity-отчёт (изменение конфигурации между сегментами обнаруживается дайджест-сравнением).

## 4. F4 (задания) — Сложность: отказ от O(N²)

**Проблема (D-F3-4):** per-event HistoricalContext provisioning уже исполняет полный provenance-пайплайн (F0 §9.3 риск 4; кэш запрещён P-11); наивный parity «для каждой позиции искать запись в каждой ленте» — O(N²).

**Алгоритм F3-A (спецификация для будущего харнесса):**

1. **Индексирование по ключам идентичности.** Однопроходное построение хеш-индексов: `dict[key] → list[position]` для каждой ленты: сертификаты, parity-наблюдения, записи отчёта (per-instrument). Ключ: `(event_id, sequence_number)` — уникален (DuplicateEvent отказывается в H.3); вторичный: `(sequence_number)`; мульти-инструментальный индекс: `(instrument_id, event_id, sequence_number)`.
2. **Сравнение линейными merge-обходами.** Ленты отсортированы по построению (порядок сертификации == порядок отчёта, доказано Correction 01/02); сравнение — позиционный zip + контроль длины; расхождения (missing/unexpected/duplicate/reordered) — через индекс (поиск O(1) на позицию) → суммарно O(N).
3. **Дубликаты:** при построении индекса повтор ключа → `IDENTITY_DUPLICATE` с перечнем позиций (дубликат невозможен по контракту H.3 — его появление и есть находка).
4. **Отсутствующие записи:** после merge — сверка счётчиков длины (O(1)) + перечни missing/unexpected из индекса (O(разности)).
5. **Детерминизм:** порядок обхода — порядок лент (никаких итераций по множествам в выходе; все перечни сортируются).
6. **Коллизии:** ключи уникальны; «коллизия» возможна только как дубликат (п.3) — не теряется и не схлопывается.
7. **Память:** O(N) — индексы держат ссылки на существующие frozen-объекты (без копирования payload).
8. **Вычислительная сложность:** O(N) построение + O(N) сравнения = **O(N)**; не противоречит контрактам (никаких сокращений объёма сравнения — точность provenance сохраняется полностью).
9. **Мульти-сегмент:** конкатенация лент — O(N); tail-check корреляции — O(tail); позиционные привязки головы — O(N) (существующая семантика correlate).

Прогон-регресс сложности: тест большой вход (N=10⁵ синтетических записей) с бюджетом времени (линейный рост, отношение T(2N)/T(N) < 2.5) — в F7.

## 5. F5 (задания) — Multi-instrument parity

Факты кода: конверты одноинструментальны (HC:269); per-instrument сверка живёт в wiring (:466-470, :518-524); тест `test_f1_two_instrument_run_each_carrier_correlates_own_stream` существует (`test_stage_f1_delivery_correlation.py:109`); `correlate_delivery_report` фильтрует записи отчёта per-carrier (`carrier_integration.py:1713-1721`).

**Требования к F3-A (без изменения production):**

* **per-instrument slices:** каждая секция (identity/order/payload/progression) строится per-instrument; срез — обязательное поле схемы отчёта (D-F3-5 red team принят);
* **изоляция:** события разных инструментов не смешиваются — сравнение выполняется в рамках (instrument, carrier) пары; кросс-инструментальная подмена ловится identity-гейтом (`instrument_id` в ключе индекса);
* **последовательности:** per-instrument ленты сравниваются независимо; общий порядок отчёта (merge event_time,FIGI) — отдельная секция order (инструмент в tie-break);
* **временная семантика:** не изменяется (никаких пересортировок);
* **диагностика:** расхождение помечается (instrument_id, position, reason_code);
* **агрегация:** секция агрегирует по срезам: VERIFIED ⇔ все срезы VERIFIED; один MISMATCH-срез → MISMATCH секции с перечнем;
* **пример (спецификация теста F3-MI):** два инструмента A/B; подмена payload события инструмента B в отчёте → срез B: MISMATCH (PAYLOAD_FIELD_MISMATCH), срез A: VERIFIED, секция: MISMATCH; итог FAIL.

## 6. F6 (задания) — F3 data contract

| Источник | Что читаем | Идентификатор | Обязательность | Если отсутствует | Защищён |
|---|---|---|---|---|---|
| A1 DeliveryReport | status, счётчики, event_records, stop-артефакты | execution_run_id + DELIVERED-гейт | **обязателен** | секции identity/order/acceptance → UNAVAILABLE; итог INCOMPLETE | нет (результат прогона) |
| A2 execution_trace | факты принятия H.3 | runtime_instance_id | обязателен для acceptance-секции | UNAVAILABLE | да (H.3) |
| A3 certification_log | лента сертификатов (конкатенация сегментов) | carrier rid + execution_run_id | обязателен для payload/progression | NOT_COLLECTED (контур не подключён, Q-3) | да (F1) |
| A4 parity_log | AcceptedBarParity лента | carrier rid | обязателен для payload-секции | NOT_COLLECTED | да (F1) |
| A5 progression_view/state_payload | счётчик + last_bar контура | carrier rid | обязателен для progression | NOT_COLLECTED | да (F1/Stage E) |
| A6 VPM watermark + PositionJournal | курсоры, RECONCILED-журналы | rid + execution_run_id | обязателен для state/replay-секций | UNAVAILABLE | да (H7.3.1) |
| A7 state_payload()["last_bar"/"last_price"] | независимый witness H.3 | instance | обязателен для payload-witness | секция PARTIAL (tail-only) | да (H.3) |
| A8 AuditLedger layer journals | append-only + RECONCILED | run | обязателен для audit-секции | UNAVAILABLE | да (H7.4) |
| A9 TC-1/TC-2 конверты + provenance | per-event PositionContext / HistoricalContext | context_id | **необязателен** (после F2) | NOT_COLLECTED (до F2) / NOT_APPLICABLE (bootstrap/reset) | нет |
| A10 HistoricalRunResultsCollector | итоги прогона | run | необязателен | NOT_COLLECTED | нет |
| VirtualRunConfig + dataset manifest | config_digest, dataset_sha256 | run | **обязателен** (identity сравнения) | сравнение BLOCKED | нет (frozen) |
| run-store/comparator (TC-7) | persistence прогонов | — | НЕ входит в F3-A (явное НЕ-пересечение §2.5.6 master-roadmap) | — | — |

Источники, которые нельзя модифицировать: A2-A8 (защищённые стадии) — F3-A только читает. Данные, которые должны собираться в будущем: A9 (после F2), потенциально per-segment refлексия коррелятора (F3-B, если владелец решит).

## 7. F7 (задания) — Тестовая матрица будущего F3 harness (спецификация; production не реализуется)

| ID | Сценарий | Ожидание |
|---|---|---|
| F3-T01 (T-19', production-сборка) | полный прогон без контура | identity/order/acceptance/audit/determinism VERIFIED; payload/progression/position_context NOT_COLLECTED; итог INCOMPLETE |
| F3-T02 (T-19'', тестовая сборка с контуром) | полный прогон с контуром | все секции VERIFIED; итог PASS |
| F3-T03 | exact parity | все секции VERIFIED |
| F3-T04 | mismatch payload (BAR_CLOSED, поле OHLCV) | payload MISMATCH + PAYLOAD_FIELD_MISMATCH; итог FAIL |
| F3-T05 | missing source (нет certification_log) | NOT_COLLECTED + INCOMPLETE |
| F3-T06 | partial source (журнал не RECONCILED) | UNAVAILABLE + SOURCE_LEDGER_NOT_RECONCILED |
| F3-T07 | duplicate provenance | IDENTITY_DUPLICATE (индекс ловит) |
| F3-T08 | reordered events | ORDER_INVERSION / SEGMENT_REORDERED |
| F3-T09 | wrong execution_run_id | RUN_BINDING_MISMATCH / CONFIG_MISMATCH → BLOCKED |
| F3-T10 | wrong stream_epoch | IDENTITY_MISMATCH (позиционно) |
| F3-T11 | config mismatch (сегменты) | CONFIG_MISMATCH → сравнение BLOCKED |
| F3-T12 | segmented vs continuous mismatch | SEGMENT_CONCAT_MISMATCH |
| F3-T13 | multi-instrument mismatch | per-instrument срез: MISMATCH только инструмента B (§5) |
| F3-T14 | restore mismatch | RESTORE_CURSOR_MISMATCH / CONTOUR_RESTORE_CURSOR_MISMATCH |
| F3-T15 | deterministic replay mismatch | DETERMINISM_RUNS_DIVERGE |
| F3-T16 | unsupported source | SECTION_NOT_COLLECTED + перечень |
| F3-T17 | malformed evidence (мусор вместо ленты) | ERROR + SOURCE_READ_FAILED; никогда не PARTIAL/VERIFIED |
| F3-T18 | empty input | EMPTY_PARITY_SET_REFUSED (B-8) — не VERIFIED |
| F3-T19 | large input | O(N): N и 2N — линейный рост времени (бюджет-тест) |
| F3-T20 | complexity regression | отношение T(2N)/T(N) < 2.5 |
| F3-T21 | bootstrap-MISSING в position_context | NOT_APPLICABLE-семантика (после F2; связка с T-F2-BST) |
| F3-T22 | reset-событие | NOT_APPLICABLE @reset (связка с T-F2-RST) |
| F3-T23 | harness read-only AST-гейт | HARNESS_MUTATION_ATTEMPTED при попытке мутации |

## 8. F8 — Owner decisions (см. `HE_P16_R1_F3_OWNER_DECISIONS.md`)

D-F3-6 (разделение F3-A/F3-B с сужением F3-B), D-F3-7 (система статусов + переформулировка T-19), D-F3-8 (config-identity для concat), D-F3-9 (алгоритм O(N)), D-F3-10 (multi-instrument срезы), D-F3-11 (data contract и границы с TC-7).

## 9. Связь с Phase G

GAP-AUD-01 в parity: проектируемое partial witness-усиление для MDU (Phase G) сократило бы limitation-площадь секции payload для non-BAR событий БЕЗ изменения H.3 — вынесено владельцу как OD-RT-2 (не реализуется в R1).
