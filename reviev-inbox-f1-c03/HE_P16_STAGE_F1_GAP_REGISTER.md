# HE-P16 — STAGE F1 GAP REGISTER
# РЕГИСТР ГЭПОВ STAGE F1 (введён Correction 01; обновлён Correction 02)

**HEAD-контекст:** записи заведены на baseline Correction 01
`a747ab68dcf0587df845b9db629cc23011b76a26`; обновление статусов —
Correction 02, проверка выполнена на текущем HEAD
`237f82df03a3c8516d63807ad1766741adfdf70e` (владелец закоммитил
поставку Correction 01 коммитами `2b43e68` + `237f82d`).
**Принципы регистра:** честность превыше полноты заявления; каждый gap —
это то, что НЕ обеспечивается и НЕ может быть обеспечено в границах
этапа без изменения защищённой архитектуры или без owner decision.
Workaround'ы не создаются и не именуются «исправлениями» (инструкция
владельца Correction 01). Статусы: OPEN / RESOLVED / ACCEPTED-LIMITATION
(принято владельцем ранее как документированное ограничение).

---

## GAP-F1-C01-01 — Окно двух коммитов (runtime → carrier) неатомарно

| Поле | Значение |
|---|---|
| **Статус** | **ACCEPTED-LIMITATION — РЕШЕНО РЕШЕНИЕМ ВЛАДЕЛЬЦА** `OD-F1-C01-01 — ACCEPTED, ВАРИАНТ A` (Correction 02, 2026-12-14; реестр `HE_P16_STAGE_F1_OWNER_DECISION_REGISTER.md` §2; отдельный документ `HE_P16_STAGE_F1_CORRECTION_02_OWNER_DECISION.md`). Неатомарность ПРИНЯТА владельцем как архитектурная граница Stage F1; crash-window — допустимый; strict restore обязан обнаруживать рассогласование и завершаться fail-closed (реализовано, доказано); автоматическое восстановление/исправление/догоняющее продвижение carrier и молчаливое принятие несовпадающих состояний ЗАПРЕЩЕНЫ (доказано тестами `test_stage_f1_correction02_decision_a.py`: DA-03…DA-06); будущий durable persistence обязан сохранять пару (RuntimeInstance, carrier state) одной согласованной durable-записью |
| **Обнаружен** | Correction 01 (замечание 1 владельца); подтверждён собственным аудитом F1 |
| **Компонент** | `historical_engine/carrier_integration.py`: `CertifiedProgressionSink.__call__` → `BarProgressionCarrierRuntime.observe_accepted` |
| **Суть** | Коммит реального `RuntimeInstance` (внутри `SequentialEventLoop.run` → `process_event` → `self._state = new_state`, `instance.py:519`) и коммит контура (`observe_accepted` → `with_committed_event` → `self._state = new_state`) — ДВА отдельных коммита разных контейнеров. Атомарность МЕЖДУ ними не обеспечивается и НЕ заявляется |
| **Точное поведение при терминации в окне** | Экземпляр продвинут ровно на одно событие (trace-запись есть); контур побитово на предыдущей точке; сертификат события и parity-наблюдение не существуют. Направление единственно возможно «экземпляр впереди». Живой процесс синхронизируется завершением `observe_accepted` (дизайн-точка, доказательство-гейтованная — DA-06). Доказательства: `test_c01_commits_are_separate…`, `test_c01_termination_in_window_runtime_ahead_carrier_unchanged`, `test_da02_termination_in_window_exact_pair_state` |
| **Смягчение, встроенное в F1 (НЕ устранение)** | На границе долговечности рассогласование пары снапшотов владельца обнаруживается fail-closed зеркалом курсора строгого restore — `CONTOUR_RESTORE_CURSOR_MISMATCH`, оба направления; согласованная пара рестартует с побитовым паритетом непрерывного прогона. Доказательства: `test_c01_termination_in_window_consistent_pair_restart_resumes` (исход A), `…_desynced_pair_restore_refused` (исход B), `…_misalignment_reverse_direction_refused` (reverse), `test_da03_strict_restore_fails_closed_on_desynced_pair` |
| **Почему не устраняется в F1** | (а) обращение порядка невозможно: сертификация F0-OD-B требует записи append-only журнала, появляющейся только после коммита экземпляра; (б) встраивание коммита контура в коммит экземпляра требует изменения Definition (identity-hash) и production block executor'а — защищённая архитектура H.3 |
| **Влияние (после принятия решения A)** | Отсутствует на корректность одного живого прогона (пара синхронна вне окна). Долговечность — протокол владельца: пара сохраняется одной согласованной записью; рассогласованная каденция снапшотов → рестарт невозможен (fail-closed) до owner-действия — ПРИНЯТОЕ поведение |
| **Запрещённые «решения» (не применялись; запрещены решением A)** | Скрытый ремонт/догоняющий observe без доказательства принятия; авто-«откат» экземпляра (нет API в границах контрактов); смягчение зеркала курсора; признание пары атомарной без обеспечения; repair fallback любого вида |

---

## GAP-F1-C01-02 — Заявлена «payload parity», не обеспеченная реализацией (обнаружено в Correction 02) — РЕШЕНО

| Поле | Значение |
|---|---|
| **Статус** | **RESOLVED** — Correction 02 (2026-12-14) |
| **Обнаружен** | Correction 02 (задание владельца: «заявлена проверка payload parity через DeliveryReport, но фактическое содержимое свечи OHLCV не сравнивается») |
| **Суть** | В поставке Correction 01 `correlate_delivery_report()` сравнивал ТОЛЬКО identity-поля (event_id, sequence_number, instrument_id, stream_epoch, event_type); OHLCV-содержимое не сравнивалось, при этом документация (комментарий producer'а event_certification.py, формулировки отчётов) создавала впечатление проверенного payload-паритета. Сравнение метаданных не является проверкой OHLCV |
| **Разрешение (Correction 02)** | Payload parity РЕАЛЬНО реализована через существующие публичные API БЕЗ изменения защищённых контрактов: (1) `AcceptedBarParity` — иммутабельное наблюдение payload ПРИНЯТОГО BAR_CLOSED события, снимается ТОЛЬКО в `observe_accepted` ПОСЛЕ успешного DispatchOutcome и успешной сертификации с объекта события, фактически обработанного runtime; (2) `correlate_delivery_report(..., parity_records=…)` сравнивает ВСЕ ПЯТЬ OHLCV-полей каждой записи отчёта с наблюдением — строго (типы, конечность, точное равенство), БЕЗ округления/допусков/нормализации; (3) неполная/перепутанная лента наблюдений — fail-closed `CORRELATION_PARITY_COVERAGE_MISMATCH`; (4) доказательная цепочка и тесты — `HE_P16_STAGE_F1_CORRECTION_02_PAYLOAD_PARITY_AUDIT.md` + `test_stage_f1_correction02_payload_parity.py` (30 тестов: позитив с четырьмя свидетельствами, per-field негативы, одинаковые метаданные при различном OHLCV, missing/malformed payload, coverage, мульти-сегментный рестарт) |
| **Урок для регистра** | Заявление свойства и реализация свойства проверяются раздельно: заявление без реализованного механизма — дефект документации (данный gap); формально зелёный тест, не доказывающий заявленное свойство, не приемлем (инструкция владельца) |

---

## ACCEPTED-LIMITATION — учтённые ограничения (не новые gap'ы; унаследованы и приняты)

| ID | Ограничение | Где закреплено | Статус |
|---|---|---|---|
| L-1 | Лента сертификации контура после restore начинается заново (payload несёт счётчик/provenance последнего инкремента, но не runtime-объекты прежних сертификатов); корреляция логического прогона — по конкатенации лент сегментов | Поставка F1, IMPLEMENTATION_REPORT §6.3; докстринг `certification_log` и `correlate_delivery_report` | ACCEPTED (принято в поставке F1) |
| L-2 | `DeliveryRecord` не несёт `runtime_instance_id` — поуровневая сверка поля по run-level `execution_run_id` отчёта; привязка сертификатов к экземпляру доказана в момент сертификации | Докстринг `correlate_delivery_report` («ОГРАНИЧЕНИЯ») | ACCEPTED (принято в поставке F1) |
| L-3 | Certification — контракт доверия, НЕ криптография: побитовая подделка `DispatchOutcome` под реальный коммит неотличима; payload-различия ловятся пост-фактум parity-сравнением корреляции (Correction 02: реализовано — `AcceptedBarParity` + все пять OHLCV-полей) | Шапка producer'а; IMPLEMENTATION_REPORT §3; GAP-F1-C01-02 | ACCEPTED (F0-OD-B; механизм реализован Correction 02) |
| L-4 | Контур ведёт собственный контейнер `RuntimeState` (один block_instance_id); живое состояние экземпляра не модифицируется | Шапка `carrier_integration.py` (F0-AR-3) | ACCEPTED (граница F1; связано с GAP-F1-C01-01) |
| L-5 | Лента parity-наблюдений (`parity_log`) — сегментная семантика как у `certification_log`: строгий restore начинает ленту заново; корреляция мульти-сегментного прогона — по явной конкатенации лент сегментов (`parity_records`); корреляция с восстановленным контуром без явных наблюдений — fail-closed `CORRELATION_PARITY_COVERAGE_MISMATCH` (никакой подмены «пустая лента = пустая проверка») | Докстринги `parity_log`/`correlate_delivery_report`; тесты `test_c02_parity_restored_carrier_has_empty_segment_tape`, `test_c02_parity_multi_segment_restart_correlated` | ACCEPTED (Correction 02; симметрично L-1) |

---

## RESOLVED — дефекты, устранённые Correction 01 (для полноты истории)

| ID | Дефект | Разрешение |
|---|---|---|
| R-1 | `correlate_delivery_report()` сравнивал ленту со ВСЕМИ записями инструмента (ложный «пропущенный сертификат» на принятых non-BAR записях) | Исправлено: сравнение только с принятыми BAR_CLOSED записями инструмента; non-BAR виден в сводке (`non_bar_closed_records_skipped`); тесты: mixed-report + отрицательный контроль |
| R-2 | Дефект пути в baseline защищённых файлов: строка-артефакт «`sha256sum: providers/position_context_provider.py: …`» (без префикса `exit_contracts/`) | Baseline исправлен (строка-артефакт удалена; файл покрыт корректной записью с тем же SHA); аудит 26 PASS / 0 FAIL / 0 SKIP |
| R-3 | Недостаточная явность формулировок об атомарности (воспринималось как атомарность пары коммитов) | Переформулировано честно (шапка модуля + докстринги); атомарность заявляется только ВНУТРИ контура; окно задокументировано как GAP-F1-C01-01 |
| R-4 | Недокументированное разграничение «H.3 stream / H.3 container / Stage E progression» для sequence-условия контура | Разграничение задокументировано в коде (комментарий на месте проверки) и в `API_AND_ARCHITECTURE_MAP` §4; Stage E не изменялся |

---

## RESOLVED — GAP-F1-C02-01 (наследование Correction 03) + остаточные B-4/B-5/B-6/B-8: Correction 03R (2026-12-14)

| Поле | Значение |
|---|---|
| **Статус** | **RESOLVED** — Correction 03R (2026-12-14) |
| **Обнаружен** | Независимый red-team аудит Correction 03 (reviev-inbox) + воспроизведение PoC исполнителем 03R: B-1/B-2/B-3 закрыты C03; B-4 (авторитетный журнал), B-5 (runtime witness — главный), B-6 (межпрогонный перенос), B-8 (VERIFIED при нуле сравнений) — остаточные |
| **Разрешение (Correction 03R)** | (1) RUNTIME WITNESS: observe BAR_CLOSED обязан быть подтверждён committed-состоянием привязанного экземпляра (last_event=событие, cursor, last_bar==payload по 5 OHLCV) — PARITY_RUNTIME_WITNESS_MISMATCH; не-барные события — bind last_event/cursor; корреляция сверяет последнее наблюдение с last_bar носителя и живого экземпляра — CORRELATION_LAST_BAR_WITNESS_MISMATCH. (2) АВТОРИТЕТНЫЙ ЖУРНАЛ: parity_log — единственный источник истины; охрана __setattr__ 11 защищённых полей контура; явный parity_records обязан соответствовать живому журналу хвостом (identity/бит-в-бит as_dict) — CORRELATION_PARITY_JOURNAL_MISMATCH. (3) IDENTITY СЕРТИФИКАТОВ: per-position cert↔carrier по 4 полям — CORRELATION_CERTIFICATE_CARRIER_MISMATCH. (4) НОЛЬ СРАВНЕНИЙ: пустой объём — CORRELATION_NO_PARITY_COMPARISON (typed refusal). (5) Hardening: гварды реальных типов в фабрике; точный тип наблюдения; getattr-устойчивые чтения (обход object.__new__ — typed refusal). Закрытый словарь 31→36 |
| **Доказательства** | historical_engine/tests/test_stage_f1_correction03r_trusted_parity.py (31 тест); red-team 57 кейсов: 49 DETECTED / 7 CONTROL_OK / 1 DOCUMENTED / 0 BYPASS; полная регрессия 3843 passed / 36 skipped (1 предсуществующий audit_ledger-отказ, доказан на stash); protected SHA 26/26 до и после; отчёты HE_P16_STAGE_F1_CORRECTION_03R_* |
| **Урок для регистра** | Свидетельство подлинно, только если связано с НЕЗАВИСИМЫМ источником: содержательные сверки артефактов вызывающего не доказывают факт обработки — обязателен witness стороны runtime; внешний «журнал» не может быть источником истины без соответствия живому журналу |

## OPEN — GAP-F1-C03R-01..04 (остаточные границы; см. HE_P16_STAGE_F1_CORRECTION_03R_REMAINING_GAPS.md)

* **GAP-F1-C03R-01 (OPEN, вне зоны 03R — защищённая Stage E StateDocument):** durable-персистентность parity-журнала сегмента в согласованной записи пары (RuntimeInstance, carrier) — направление уже зафиксировано OD-F1-C01-01.
* **GAP-F1-C03R-02 (OPEN, граница):** при побитово совпадающих identity-строках и идентичных данных перенос ленты между прогонами содержимо эквивалентен истине и не различим (детерминированный event_id/генератор runtime id); дивергентные данные отказываются (JOURNAL/WITNESS).
* **GAP-F1-C03R-03 (OPEN, платформа):** слой 3 (полный контроль процесса) не заявляется защищённым; часть Layer-3 атак детектируется (RT-15/21/22/46/47/48), что повышает стоимость.
* **GAP-F1-C03R-04 (OPEN, структурное):** payload-witness недоступен для «исторической» головы мульти-сегментной ленты (живое состояние хранит последний бар); голова покрыта trace-сертификацией, provenance, дайджестом, позиционной привязкой.
