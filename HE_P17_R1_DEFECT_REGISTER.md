# HE-P17 R1 — DEFECT REGISTER (найдено → исправлено → зарегистрировано)

**Задание:** HE-P17 R1 — EVIDENCE CORRECTION. **База:** `3d8b3e6f0db377e0f0c7a8ab97cf65651eb56c5c`.
**Правило R1:** основной объём исправлений — тесты и документация; production-контракты не изменялись (0 production-файлов в diff — проверено git).

---

## 1. Исправленные дефекты доказательной базы (тесты HE-P17)

| ID | Место | Тип | Описание дефекта | Исправление | Проверка |
|---|---|---|---|---|---|
| D-R1-01 | S18 (`test_hep17_end_to_end_integration.py:896-897` до правки) | always-true assertion (критический) | `assert context.status == ec.HistoricalContextStatus.COMPLETE if False else True` — конструкция всегда True; статус пустого контекста не проверялся | Статус выводится ИЗ КОНТРАКТА фабрики (None-порог → COMPLETE при любой длине серии, включая пустую — документировано в `HistoricalContextFactory.build`); прямой assert + ветка с заявленным порогом (INSUFFICIENT_HISTORY + require_complete() → HistoricalContextInsufficientError) + полный конверт поле-за-полем (identity/bound event/версия/None-границы/self-hash ATD-9) + typed отказы bar(-1) и пустой event_id | 25/25 PASS после правки; ожидание следует из docstring контракта, не из наблюдаемого результата |
| D-R1-02 | S11 (:641-643 до правки) | мёртвый код | `empty = build_dataset(source, data_dir / "empty", rows=0) if False else None` — присваивание никогда не исполнялось; мёртвый локальный импорт HistoricalDataset | Удалено. Пустой dataset создаётся предусмотренным способом: write_csv(rows=[]) → source.load → фактический production-отказ DataSourceRecordError(reason_code='empty_dataset') с проверкой кода | тест исполняет реальный отказ источника (data_source.py:1021) |
| D-R1-03 | S06 (:482-491 до правки) | широкое исключение | `pytest.raises(Exception)` + строковый поиск "STREAM_EPOCH_MISMATCH" | `pytest.raises(HistoricalContextProvisioningError)` + точное `reason == WIRING_STREAM_EPOCH_MISMATCH` (закрытый словарь wiring) + локализация в detail + счётчик провайдера == 0 + outcome не существует | PASS; отказ до провайдера доказан счётчиком |
| D-R1-04 | S07 (:505-515 до правки) | широкое исключение + строковая дизъюнкция | `pytest.raises(Exception)` + `("AUTHENTICITY" in str) or ("BOUND_EVENT" in str)` — допускал ложный PASS при произвольном сообщении | typed `reason == WIRING_BOUND_EVENT_NOT_FOUND` + forged_id в detail + счётчик провайдера == 0 | PASS |
| D-R1-05 | S08 (:528-536 до правки) | широкое исключение, неполнота | `pytest.raises(Exception)` БЕЗ reason; обратная подмена (чужой ID + sequence исходного) не проверялась | оба направления подмены (в пределах одного инструмента); точный `reason == WIRING_BOUND_EVENT_SEQUENCE_MISMATCH` для каждого; счётчик провайдера == 0 | PASS |
| D-R1-06 | S11 (:629-639 до правки) | широкое исключение + неполнота ветвей | `pytest.raises(Exception)` ×2; ветви «чужая epoch записи» и «чужой инструмент» отсутствовали; провайдер/частичный context/side effects не проверялись | 6 ветвей: NOT_FOUND / SEQUENCE_MISMATCH / чужая epoch записи → провайдер вызван ровно 1 раз, typed INVALID (SOURCE_PROVENANCE_INVALID + RECORD_EPOCH_MISMATCH в detail), context is None / INSTRUMENT_MISMATCH / пустая история → DataSourceRecordError 'empty_dataset' / ветвь 6 = ветви 1–2; side-effect гейт (журналы/ledger не изменились) | PASS |
| D-R1-07 | S05 (:445-470 до правки) | слабое доказательство provenance | принадлежность баров инструменту доказывалась только figi-множеством report.events и фильтром instrument_id; РЕАЛЬНЫЙ HistoricalContext не проверялся; данные A/B неразличимы по значениям | полный аудит РЕАЛЬНОГО конверта: provider_status/identity/bound event/sequence-префикс принятых записей INST_A/совпадение значений каждого бара с барами FIGI_A и несовпадение с FIGI_B (набор с разными ценовыми уровнями, общие метки сетки)/отсутствие отражения записей INST_B; архитектурное ограничение (TC-2 не несёт FIGI) зафиксировано в докстринге — защищённый контракт НЕ расширялся | PASS |
| D-R1-08 | импорты S-файла (:80-81 до правки) | мёртвый код | `import audit_ledger as al`, `import execution_audit_glue as eag` не использовались | удалены (с комментарием) | PASS |

## 2. Зарегистрированные НАБЛЮДЕНИЯ (не исправлялись — предыдущие стадии/владелец)

| ID | Место | Описание | Решение R1 |
|---|---|---|---|
| I-R1-A1 | virtual_execution/tests/test_correction_c.py:409 | мёртвая строка `_no_order_no_fill(stack) if False else None` (никогда не исполняется; живые assert-ы сценария её покрывают; при исполнении противоречила бы им — скопирована из соседнего сценария) | зарегистрирована; НЕ исправлена: файл принадлежит принятой поставке H7.5 Correction C (защищённая предыдущая стадия §14); влияния на результат нет (код не исполняется). Рекомендация владельцу: удалить при следующем санкционированном касании suite |
| I-R1-A2 | exit_contracts/historical_context.py (контракт TC-2) | ClosedBarRecord/HistoricalContext не несут поля instrument provenance (FIGI) — принадлежность окна инструмента доказывается сопоставлением значений/sequence против dataset+report, а не полем конверта | архитектурное ограничение зафиксировано (S05 докстринг + G01); самостоятельное расширение защищённого контракта запрещено §2/§14 |
| I-R1-A3 | exit_glue wiring | WIRING_BOUND_EVENT_EPOCH_MISMATCH недостижим в живой связке (records отчёта всегда согласованы по epoch с report — provenance-конвейер fail-closed отрабатывает раньше); фактический typed исход «чужой epoch» — INVALID-результат провайдера | не дефект (защитная проверка); фактический typed исход задокументирован и покрыт тестом S11-ветвь 3 |
| I-R1-11 | среда поставки | Python 3.11 недоступен (интерпретатор 3.12.16); проверка на 3.11 — NOT RUN (честно) | зафиксировано в отчётах |
| I-R1-12 | платформа | Windows acceptance HE-P16 — NOT RUN (наследуется; не объявляется пройденным) | зафиксировано |

## 3. Production-дефекты

Не обнаружено. Production-контракты (TC-2, Stage D wiring, HE-1..HE-4, H7.4, H7.5) вели себя во всех 6 усиленных тестах РОВНО как задокументировано: каждый typed reason/статус, ожидаемый из контракта, подтвердился фактическим исполнением. Менять production-контракт ради тестов не потребовалось (§2 задания: «Запрещено изменять production-контракт ради прохождения S18» — соблюдено).

## 4. Открытые архитектурные позиции (наследуются; детально — G01/G02)

| ID | Позиция | Статус |
|---|---|---|
| G01 | TC-2/Stage D не подключены к production pipeline (осознанная граница; подключение — F2/владелец) | открыта, документирована |
| G02 | Virtual Execution fills — отдельный контур H7.5; исторический вход audit-only | открыта, документирована |
| Q-3 | carrier-контур → composition | открыта (вне R1) |
