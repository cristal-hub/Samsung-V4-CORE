# HE-P16 — INDEPENDENT RED TEAM REVIEW: F1 / F2 / F3 / T-0

**Статус:** READ ONLY / RESEARCH ONLY / NO CODE CHANGES / NO GIT WRITES — соблюдено.
**Дата:** 2026-12-15. Роль: независимый red team; выводы основного исполнителя не принимались на веру — каждый ключевой тезис перепроверен по коду, тестам и собственным прогонам.

---

## 0. Baseline и фактическое состояние HEAD

| Параметр | Значение |
|---|---|
| Ожидаемый baseline (задание) | `644e58c9753b98855bd98285e73cdd8d92a25267` — **существует в истории** (`Normalize HE-P12 inventory paths across platforms`) |
| Фактический HEAD `origin/main` на момент проверки | `9e326b49139755b3016178dc816bbe652d8b53eb` (`Add files via upload`) |
| Соотношение | `9e326b4` — прямой потомок `644e58c`; ровно **одна** коммит-дистанция |
| Дельта `644e58c → 9e326b4` | РОВНО 9 новых файлов, **0 модификаций, 0 удалений** (2311 вставок): `scripts/run_regression.py`, `scripts/tests/test_run_regression.py`, `HE_P16_T0_REGRESSION_RUNNER_REPORT.md`, `HE_P16_STAGE_F2_PREFLIGHT_AND_DECISION_DOSSIER.md`, `HE_P16_STAGE_F3_PARITY_ARCHITECTURE_DRAFT.md`, `HE_P16_NEXT_STAGE_ROADMAP_UPDATE.md`, `HE_P16_WORK_PACKAGE_{SHA256_MANIFEST.txt,REGRESSION_LOG.txt,SELF_AUDIT.md}` — т.е. дельта == поставка work package T-0/F2/F3 |

**Следствие:** весь F1-объём (код, тесты, регистры) побайтно идентичен ожидаемому baseline; расхождение ожидаемого и фактического HEAD — исключительно добавление артефактов основного исполнителя. Все F0/F1-документы, на которые ссылаются досье F2 и проект F3, проверены на актуальном дереве.

Проверка выполнена в отдельном клоне репозитория (read-only; клонирование — чтение, не git-запись). Собственные результаты прогонов сохранены вне репозитория.

---

## 1. Методика

1. Полное чтение первичных документов: F0 (preflight, decision register, test matrix), F1 (API map, implementation report, gap register, owner decision register, Corrections 01/02/03R/03R1, Correction 04 stop report), F2 dossier, F3 draft, T-0 report, Next Stage Roadmap Update, work package self-audit/manifest, master roadmap §12.4/§16/§17.
2. Сверка каждого проверяемого утверждения с кодом по точным позициям файл:строка (grep/sed; негативные проверки — grep-отрицания).
3. Собственное независимое исполнение: полный per-package regression через `scripts/run_regression.py`; self-test runner'а не запускался отдельно (входит в regression — suite `scripts` отсутствует в реестре, самотест прогоняется отдельно, см. RT-01/D-x); candidate legacy запущен вручную из `candidate/`.
4. Криптографическая верификация: пересчёт SHA-256 манифестов (work package 8/8; F1 protected audit 26/26; 03R1 protected audit 52/52) и сравнение исторических манифестов с текущим деревом.
5. AST-сравнение интегрированной корневой версии `carrier_integration.py` с inbox-версией 03R1.
6. Целевые негативные исследования: N-1/точка вызова, fill-before-advance, lookahead, bootstrap-окно VPM, reset-события, Windows-специфика runner'а, пути активации исполнения.

Ограничения методики: Python 3.12.16 (3.11 в среде отсутствует — тот же факт, что и в принятых логах); Windows не исполнялась.

---

## 2. Проверенные файлы (полный список фактического чтения)

**Код:** `historical_engine/carrier_integration.py` (2069 строк; observe_accepted, _verify_runtime_witness, CertifiedProgressionSink, correlate_delivery_report, reason codes), `historical_engine/event_certification.py` (352, полностью), `virtual_execution/composition.py` (ключевые области: `__init__` :277-291, `run` :373-414, `_run_interleaved` :458-469, `_walk_event` :471-528, `_window_phase` :561-594, `_execute_apply` :597-638, `_downstream_items`/`_reset_protocol` :636-759, `_advance_event` :786-804, `_risk_phase` :806-867), `historical_engine/virtual_integration.py` (sink :816-918, VirtualHistoryRunner.run :948-969, EXECUTION_DISABLED :149-160, VirtualRunConfig :206-227), `exit_glue/position_context_wiring.py` (:1-120 шапка+N-1 докстринг, :280-500 валидаторы/provision), `exit_glue/historical_context_wiring.py` (:305-375 DELIVERED-gate), `exit_contracts/providers/position_context_provider.py` (:272-300 pinned_from, :435-470 facade failure, :775-800 exact anchor), `strategy_runtime/instance.py` (:490-540, :565-600, :773, :790), `strategy_runtime/state.py` (:145-170 payload), `virtual_position/manager.py` (:1735-1745), `scripts/run_regression.py` (911, полностью), `scripts/tests/test_run_regression.py` (424, полностью).

**Документы:** все перечисленные в §1.1 + `HE_P16_STAGE_F1_{TEST_MATRIX,IMPLEMENTATION_REPORT}.md`, `HE_P16_STAGE_F1_CORRECTION_02_{OWNER_DECISION,REPORT}.md` (выборочно), inbox `reviev-inbox-f1-c03/` (Correction 04 stop report, манифесты 03R/03R1), `01_DOCUMENTATION/.../MASTER_ARCHITECTURE_RESEARCH_AND_IMPLEMENTATION_ROADMAP.md` (§12.4, §16.0-16.3, §17, G-19).

---

## 3. Фактические доказательства (собственные прогоны и пересчёты)

| # | Проверка | Результат |
|---|---|---|
| P-1 | Полный production regression runner'ом (`python3 scripts/run_regression.py`, независимый прогон, JSON вне репозитория) | **22/22 PASS, 3825 passed + 36 skipped + 0 failed, exit 0**; per-suite счётчики **бит-в-бит совпали** с `HE_P16_T0_REGRESSION_RUNNER_REPORT.md` §4.2 (150/159+1/445/85/85/312/207/180/62/53/93/145/54/766/89/108+9/259+11/218+5/128+7/106+2/82+1/39) |
| P-1a | Самотест runner'а (`python3 -m pytest scripts/tests/test_run_regression.py`, независимый прогон; suite НЕ входит в REGISTRY — покрытость через основной regression отсутствует, см. D-T0-4) | **21 passed in 0.22s** — совпадает с заявлением T-0 отчёта |
| P-1b | Повторность и кеш-политика: все `__pycache__`/`.pytest_cache` удалены из дерева, runner запущен повторно | **второй полный прогон: 22/22 PASS, exit 0; после прогона 0 новых кеш-каталогов** — заявление runner'а «новые .pytest_cache/__pycache__ прогоном не создаются» подтверждено экспериментом |
| P-2 | Арифметика эволюции объёма | 3825 = 3699 (F1 baseline) + 87 (C02) + 39 (C03 trusted parity) — сходится точно |
| P-3 | candidate legacy (вручную, `cd candidate && python3 -m pytest -q -p no:cacheprovider tests`) | **9 failed, 549 passed, 35 skipped** — бит-в-бит как в T-0 отчёте §4.3 |
| P-4 | SHA-256 work package manifest | **8/8 OK** |
| P-5 | SHA-256 `HE_P16_STAGE_F1_PROTECTED_FILES_AUDIT.txt` (26 защищённых файлов Stage B-E) | **26/26 PASS на текущем HEAD** — защищённые файлы побайтно идентичны baseline |
| P-6 | SHA-256 03R1 protected audit | **52/52 PASS** (26 до + 26 после) |
| P-7 | Исторический F1-манифест (C01) против текущего дерева | 16/20 mismatch — **ожидаемо**: манифест шапкой привязан к C01; все mismatch — файлы, изменённые C02/03R/03R1. Не дефект |
| P-8 | Корневой `carrier_integration.py` (интеграция 03R1) vs inbox 03R1 | **AST равен при игнорировании docstrings**; diff — только документационные правки GAP-AUD-01. Исполняемая логика идентична |
| P-9 | grep-отрицания | `exit_glue`/`Wiring` в `virtual_integration.py`: **0**; `.provision(` вне `exit_glue`: **0**; `__main__.py` движка: 0 (прецедент F0 §5.1) |
| P-10 | Причина-коды | certification: **14** (совпадает с докстрингом/API map); carrier: **36** фактических (см. D-F1-3: документация заявляет 25) |

---

## 4. Раздел A — F1: независимая проверка

### 4.1. GAP-AUD-01 — честность статуса: ПОДТВЕРЖДЕНА (с одним уточнением объёма)

Код `carrier_integration.py:_verify_runtime_witness` (:1175-1322) в точности соответствует описанию регистра: (1)-(2) связка пяти журнальных полей `last_event` + `events_processed == sequence_number` для ВСЕХ событий; (3) для BAR_CLOSED — сверка `last_bar` по всем пяти OHLCV; для non-BAR `bar_payload=False`, payload-сверка отсутствует, и это **честно задокументировано в докстринге** (включая границу «не подпись, слой 3 вне модели доверия»). Статус OPEN / KNOWN LIMITATION соответствует реальности. Тесты witnesses существуют (`test_stage_f1_correction03r1_nonbar_witness.py`).

**Находка D-F1-1 (MEDIUM, объём заявления):** регистр и self-audit (A-10) утверждают, что «устранение требует хранения payload не-барных событий в committed-состоянии — изменение защищённого H.3». Для ПОЛНОГО закрытия это верно. Но для **частичного** закрытия — ровно того кейса, который приведён в регистре как эмпирическое доказательство (подмена `price` в MARKET_DATA_UPDATE) — изменение H.3 НЕ требуется: `state_payload()` уже содержит `last_price`, закоммиченный из реального payload (`state.py:163`; `instance.py:494-495`), witness уже читает `state_payload()`. Сверка `event.payload["price"] == witness["last_price"]` для MARKET_DATA_UPDATE реализуема целиком в F1-owned `carrier_integration.py` (типизированный отказ, тот же паттерн, что last_bar для BAR_CLOSED). Формулировка «требует изменения H.3» может ошибочно убедить владельца, что инкрементальное усиление без защищённых файлов невозможно. Решение — за владельцем (см. §8, OD-RT-2); предложение НЕ меняет H.3 и не предлагает торговых параметров.

### 4.2. GAP-F1-C01-01 / OD-F1-C01-01 — честность статуса: ПОДТВЕРЖДЕНА

Независимо воспроизведена вся цепочка: коммит №1 — `self._state = new_state` (`instance.py:519`, внутри `process_event`); коммит №2 — `object.__setattr__(self, "_state", new_state)` в `observe_accepted` (`carrier_integration.py:1169`); окно между ними неатомарно и задокументировано в шапке модуля (:137-180, «РЕШЕНИЕ ВЛАДЕЛЬЦА OD-F1-C01-01 — ACCEPTED, ВАРИАНТ A»). Strict restore с зеркалом курсора в обоих направлениях реализован; шесть тестов `test_da*` существуют в `test_stage_f1_correction02_decision_a.py` (включая `test_da03_strict_restore_fails_closed_on_desynced_pair`, `test_da06_window_completion_is_proof_gated`); c-тесты окна — `test_stage_f1_correction01_audit.py:131/169/227`. Запрещённые решения (auto-repair/dogonjajuščee/silent acceptance) в коде отсутствуют. Условия 1-6 решения владельца соблюдены.

**Находка D-F1-2 (LOW, точность ссылок):** досье F2 трижды указывает коммит №1 как `instance.py:504`; фактически строка коммита — **:519** (:504 — строка аргумента `new_state_version=...`). GAP register (Correction 02) указывает :519 корректно. Аналогично шапка `event_certification.py` ссылается на `instance.py:756-788` для `execution_trace`, тогда как `def execution_trace` — :773 (диапазон частично неточен); ссылка `instance.py:520-530` на запись trace и `instance.py:790` на `state_payload` — точны. На выводы не влияет, но в документе уровня owner-decision досье неточность референсов нежелательна (см. также D-F1-3).

**Находка D-F1-3 (LOW, устаревание документации):** `HE_P16_STAGE_F1_API_AND_ARCHITECTURE_MAP.md` §1.2 (актуализирован Correction 02) и досье F2 (§1.3, строка F1-контура) указывают «25 reason codes» контура; фактический `CARRIER_INTEGRATION_REASON_CODES` = **36** (C03/03R/03R1 добавили witness/trust/restore-коды). Аналогично F1 SHA-манифест шапкой «(CORRECTION 01)» — исторический, и для финального интегрированного состояния F1-owned файлов (`carrier_integration.py` = `bd1527c9…`, `event_certification.py` = `333a2b94…`) **не существует ни одного манифеста** (grep по репозиторию — 0 вхождений). Цепочка custody реконструируется (P-8: интеграция 03R1 документационная), но последнее звено нигде не закреплено. Для F2 это не блокер (оба F2-файла — в 26-файловом защищённом baseline, P-5), но перед стартом F2 рекомендуется зафиксировать SHA текущих F1-owned файлов отдельной записью.

### 4.3. Прочие кросс-проверки F1

* `correlate_delivery_report`: DELIVERED-гейт, счётчики, payload parity (5 полей, строго), coverage-mismatch, tail-witness `CORRELATION_LAST_BAR_WITNESS_MISMATCH` (:287) — реализованы, соответствуют API map.
* `R-1` (сравнение только с принятыми BAR_CLOSED) — подтверждено кодом; non-BAR сводка `non_bar_closed_records_skipped` присутствует.
* L-1/L-5 (сегментная семантика лент) — подтверждено докстрингами и тестами (`test_c02_parity_restored_carrier_has_empty_segment_tape` в наборе historical_engine, 766 тестов зелёные).
* Дезинформация о «payload parity» (GAP-F1-C01-02) честно признана дефектом документации и реально устранена (AcceptedBarParity снимается только в observe_accepted с объекта, обработанного runtime — код :1105-1123).
* Итог A: **статусы GAP честные; несоответствий «код ↔ регистр» по существу не найдено**; найдены три документационных дрейфа (D-F1-1/2/3), из которых D-F1-1 имеет техническое значение.

---

## 5. Раздел B — F2: независимое исследование A1/A2

### 5.1. Воспроизведение фактической базы досье (всё подтверждено)

* `_walk_event` (:471-528): шаг 0 delivered → шаг 1 intake → шаг 2 fill-фаза (`_window_phase`, ДО advance) → шаги 3-5 reader/RESET → шаг 6 advance (`_advance_event` :786-804, единственный `vpm.advance`) → шаг 7 risk. **Fill-before-advance подтверждён**; VPM-мутации только `vpm.apply` (:607) и `vpm.advance` (:790).
* HE-3 sink вызывает `composition.run(events, mode="interleaved")` (`virtual_integration.py:866-867`).
* Три «часа» из §1.4 досье подтверждены независимо: H.3 уже N к моменту `_walk_event` (коммит внутри `process_event`); VPM watermark == N-1 в интервале [начало walk, fill); провайдер сверяет якорь с `confirmed_watermark` на точное равенство (`position_context_provider.py:779-795`) → подвариант S-C (живое состояние N) механически неработоспособен, как и утверждает досье.
* N-1-докстринг wiring'а (:35-41) описывает точку вызова, которой в композиции не существует (блоки исполняются внутри `process_event`) — центральный аргумент досье воспроизведён и верен.
* Дублирование A2: `run()`/`_walk_event` монолитны, публичного расширения между intake и fill нет; объём повторения — `_walk_event` + `_window_phase` + `_execute_apply` + `_downstream_items`/`_reset_protocol` + `_advance_event` + `_risk_phase` + halt/report-механика (сотни строк) — оценка досье верна.

### 5.2. Мои дополнительные аргументы в сравнение A1/A2 (не повторяют досье)

1. **F3-перспектива усиливает A1.** Паритет F3 опирается на `DeliveryReport.event_records` как авторитетный источник per-event данных (категории identity/order). A1 помещает provenance provisioning прямо в `record["position_context"]` канонического отчёта — один источник. A2 создаёт ВТОРОЙ per-event протокол со своим отчётом: F3 пришлось бы сверять и его (расширение поверхности parity, разделение доверия между двумя протоколами, удвоение reason-code таксономии). Это стоимость A2, не упомянутая в досье.
2. **Дифференциальный тест A2 («побитовая эквивалентность навсегда») имеет скрытый дефект структуры:** wrapper с вырезанным provisioning'ом сравнивается с каноном, но сам факт «вырезания» — ещё одна ручная модификация копии протокола; любая будущая коррекция H7.5 (прецеденты Correction A/C/D/E/F меняли именно эти области) требует ЗЕРКАЛИРОВАНИЯ И ВЫРЕЗАНИЯ одновременно. Вероятность расхождения не «низкая», а мультипликативная.
3. **Аргумент за A2 (откат дешевле) слабее, чем кажется:** откат A1 — revert двух диффов с SHA-контролем (метод Stage E C01 §7, прецедент существует, P-5 показывает, что метод работает и воспроизводим); откат A2 — удаление файлов, но после того, как часть конвейера уже могла начать зависеть от wrapper'а (Q-5/этап 5), что дешевле только на бумаге.

### 5.3. Находки F2, которых нет в досье

**D-F2-1 (MEDIUM, bootstrap-окно).** Первое событие прогона: VPM `confirmed_watermark(rid)` возвращает `None` до первого advance (сентинел «эпоха открыта», `manager.py:1735-1739`). Провайдер классифицирует `STATE_WATERMARK_UNAVAILABLE` → **MISSING** (`position_context_provider.py:444-451` — никогда не FLAT). Следствие: provisioning на первом событии (шаг 1b события 1 — до его же advance на шаге 6) **принципиально не может дать валидный конверт** — независимо от подварианта S-A/S-B. Досье не обсуждает bootstrap-окно. Требуется: (а) тест T-13..T-18 обязан включать сценарий «первое событие → MISSING, конверта нет, report не содержит position_context» (или явное решение владельца об иной семантике); (б) раздел F3 `position_context` должен заранее определить ожидаемый статус для bootstrap-событий, чтобы MISSING не считался дефектом паритета. Это же окно возникает после restore, если VPM восстановлен без подтверждённого watermark — проверить в F2-тестах.

**D-F2-2 (MEDIUM, reset-события).** A1-блок досье гейтится `outcome.accepted and outcome.kind == "event"`. Но decision intake в `_walk_event` исполняется и для `kind == "reset"` (шаг 1, `composition.py:490-496` — `decide()` вызывается). Значит, на reset-событии будущее exit-решение (этап 5-6 roadmap) получит сигнал БЕЗ конверта PositionContext. Досье не определяет семантику provisioning на reset (провижинить? осознанно не провижинить с пометкой в record? NOT_COLLECTED в F3?). Дополнительный нюанс: H.3 на reset коммитит version+1 и epoch+1 ДО `_walk_event`, а `vpm.on_reset` исполняется позже (шаги 3-5) — в интервале [начало walk, on_reset) якорь по epoch разошёлся бы, т.е. provisioning на reset с якорем «текущей эпохи» гарантированно дал бы INVALID/stale. Это нужно зафиксировать явным решением (кандидат Q-7), а не умолчанием.

**D-F2-3 (LOW, S-B: интервал capture).** S-B требует capture pre-dispatch маркера в `_run_interleaved` до `loop.run([event])`. Досье фиксирует ограничение режима (Q-6), но не уточняет: маркер обязан захватываться РОВНО в той же итерации цикла, что и `_walk_event`, и передаваться через параметр (не через состояние root'а) — иначе в будущих коррекциях H7.5 возможен дрейф «кто первым мутировал version». Также `_require_int_attr(state, "state_version")` требует ≥1: pre-dispatch версия первого события = 1 (после initialize, `lifecycle.py:66`) — нижняя граница соблюдается (проверено; в досье этот краевой случай не разобран, но не нарушается).

**D-F2-4 (INFO, Q-1).** Эквивалентность точек 0a/1b верна для VPM-состояния, но не идентична для наблюдаемости: в 0a provenance provisioning появляется в record до `decision_input`/`decision` — порядок ключей record меняется в отчёте. При wiring=None это неактивно, но при ратификации точку стоит зафиксировать вместе с правилом детерминированного порядка ключей record (для побитового детерминизма отчётов F3).

### 5.4. Вердикт по B

**Рекомендую A1 с подвариантом S-B** — согласен с рекомендацией досье, независимо и по собственным аргументам (§5.2). Условия, без которых A1 не принимать: bootstrap-тест (D-F2-1), явное решение по reset (D-F2-2), typed refusal в `batch_post_pass` для S-B (Q-6 досье — поддерживаю закрепление требованием, не документацией), SHA-фиксация текущих F1-owned файлов до диффа (D-F1-3). A2 не рекомендую: дублирование протокола подтверждено фактическим объёмом, плюс дополнительная стоимость для F3 (§5.2.1).

---

## 6. Раздел C — F3: post-run parity без изменения защищённых контрактов

### 6.1. Осуществимость — ДА (в предложенном объёме), при условии правки трёх мест

Post-run parity реализуем поверх публичных API без защищённых диффов: все 10 авторитетных источников A1-A10 доступны публично (выборочно верифицированы: `DeliveryReport` + DELIVERED-гейт wiring'а :311-370; `execution_trace` :773; `certification_log`/`parity_log` :937-960; `progression_view` :970; `confirmed_watermark` :1735; `state_payload()["last_bar"]` :790 + `state.py:164`; ledger RECONCILED-гейт sink'а :896-906; TC-1/TC-2 конверты self-hash; `HistoricalRunResultsCollector`). Статусная модель VERIFIED/PARTIAL/UNAVAILABLE/NOT_COLLECTED с запретом агрегированного VERIFIED — корректна и нормативно подкреплена master roadmap §12.4 (обработка `processing_timestamp`). Reason-code словарь закрывает B-1..B-8 и сегментные сценарии.

### 6.1a. Разделение категорий parity (identity / payload / state / replay) — собственная проверка разделимости

Задание требует разделить четыре категории. Проверка показывает: проект F3 разделяет их ПО СЕКЦИЯМ непоследовательно — часть категорий слита в одну секцию, часть размазана. Красная команда фиксирует корректное разделение «категория → источник → что доказуемо → слабость»:

| Категория | Определение | Единственный достаточный источник | Что доказуемо пост-фактум | Слабость / риск |
|---|---|---|---|---|
| **Identity parity** | correspondence identity-наборов между всеми уровнями (отчёт ↔ сертификаты ↔ контур ↔ audit) | A1 (`DeliveryReport.events` + DELIVERED-гейт) как ось; сверка с A3 (certification_log) и audit-проводкой | состав, порядок, дубликаты, пропуски принятых событий; инверсии порядка | L-2 (нет `runtime_instance_id` в DeliveryRecord) — привязка по run-level; D-F3-1: в production-сборке лента A3 отсутствует → NOT_COLLECTED |
| **Payload parity** | OHLCV-содержимое принятых BAR_CLOSED: отчёт == parity-наблюдение == witness H.3 | A4 (`parity_log`) + A7 (`state_payload()["last_bar"]`) | полная подмена payload при совпадающих metadata — поимка по всем 5 полям; хвостовая сверка (V7) | только BAR_CLOSED (GAP-AUD-01 для non-BAR); A4 — сегментная лента: без подключённого контура категория NOT_COLLECTED (D-F3-1); witness — не подпись (L-3) |
| **State parity** | согласованность контейнеров состояния: курсор H.3 ↔ контур ↔ VPM watermark ↔ RECONCILED-журналы | A6 (VPM watermark + PositionJournal record_sha256), A5 (progression_view), A8 (ledger RECONCILED) | согласованность курсоров в момент снапшота/рестарта; целостность журналов после RECONCILED | окно двух коммитов (OD-F1-C01-01) — между коммитами state-паритет не определён по построению: категория обязана проверяться ТОЛЬКО на согласованном rest-состоянии (иначе ложный FAIL); O(N²) provenance для исторического окна (D-F3-4) |
| **Replay parity** | повторяемость: restore-рестарт и второй прогон дают побитово идентичные ленты/отчёты | детерминизм: два прогона + concat(сегментов) vs непрерывный | побитовая идентичность DeliveryReport/журналов/лент (без `processing_timestamp`, master §12.4) | D-F3-3: требуется идентичный config/execution_run_id между прогонами — в проекте не зафиксировано; идемпотентность повтора последнего события — через H.3/FR-4 (существующая, не F3-зона) |

**Вывод:** четыре категории разделимы без защищённых изменений; но в схеме отчёта §7 проекта секция `event_acceptance` смешивает identity и счётчики, а `restore_restart` смешивает state- и replay-пarity. Рекомендация к спецификации F3 (F0-AR-4): каждая секция отчёта помечает свою категорию явно, и NOT_COLLECTED для payload/identity в production-сборке (до Q-3) не может маскироваться зелёным status других секций (уже запрещено «агрегированным VERIFIED» — сохранить без ослабления).

### 6.2. Слабые места проекта F3 (не найденные в проекте)

**D-F3-1 (MEDIUM, T-19 недостижим для production-сборки).** Схема отчёта §7 и тест T-19 предполагают «полный нормальный прогон → все разделы VERIFIED (позиционные — NOT_COLLECTED до F2)». Но разделы `payload_ohlcv` и `progression` построены на лентах контура (`certification_log`/`parity_log`), а **F1-контур не подключён к production HE-3-сборке** (Q-3; проверено: `CertifiedProgressionSink` вне тестов/inbox не используется; `VirtualHistoryRunner` использует `HistoricalExecutionSink`). Для production-прогона эти разделы тоже `NOT_COLLECTED` — T-19 в формулировке «все разделы VERIFIED» достижим только на F1-fixture-сборке (`assemble_f1_driver`). T-19 обязан быть параметризован типом сборки, иначе приёмочный гейт либо невыполним, либо провоцирует «догонку» лент фикстурой вместо production-прогона.

**D-F3-2 (MEDIUM, B-4..B-8 — только проекты).** Остаточные риски признаны честно, и reason-коды для них определены, НО сами механизмы (C04-A: хвостовая сверка `parity_records` с живым журналом; C04-C: run-binding; C04-D: certificate↔carrier identity; C04-E: EMPTY_PARITY_SET_REFUSED) в коде **не существуют** — Correction 04 остановлена легитимно, C03 интегрирована только с документационными правками. Проверка текущего кода: `EMPTY_PARITY_SET_REFUSED` в reason-кодах отсутствует; пустые ленты при B-8 в текущем `correlate_delivery_report` действительно дают VERIFIED при 0 сравнений (подтверждено по структуре сводки). Следствие: разделы F3 §3.2-3.3 описывают желаемое пост-фактум поведение, но часть отказов должна быть реализована в корреляторе (F1-owned файл) — это РАСШИРЕНИЕ F3 за границу «только новые файлы», заявленную в §12 acceptance gate 1. Досье/roadmap должен явно развести: (а) отказы, реализуемые внутри read-only харнесса F3 (новые файлы); (б) отказы, требующие правки `correlate_delivery_report`/`carrier_integration.py` (коррекция F1-owned файла по прецеденту C03R1 — отдельный allowlist). Иначе acceptance gate F3 «только новые файлы» противоречит собственному списку обязательных кейсов F3-B4..B8.

**D-F3-3 (MEDIUM, concat-сравнение сегментов — недоопределённая идентичность).** §4 требует `concat(сегментов) == лента непрерывного прогона`. Для cross-run идентичности `execution_run_id` должен совпадать — он берётся из `VirtualRunConfig` (caller-provided, `virtual_integration.py:322/:531`), т.е. детерминизм достижим, но проект не фиксирует требование «сегментные и непрерывный прогоны исполняются с идентичным config (включая execution_run_id и stream_epoch)»; при разных run-id всё легально разойдётся по run-binding (RUN_BINDING_MISMATCH) и сравнение деградирует в ложный FAIL. Требование нужно в §4 явно. (Позитив: identity payload'ов без wall-clock — подтверждено master §12.4 и G-5.)

**D-F3-4 (LOW, стоимость provenance-конвейера O(N²)).** F0 §9.3 (риск 4) и §16 (риск 5) фиксируют: каждое provisioning HistoricalContext прогоняет полный provenance-пайплайн отчёта (кэш запрещён P-11). Проект F3 в разделе `historical_context` предполагает per-event привязку (после F2) — на больших датасетах это квадратичное время; проект не переносит ограничение в accepted limitations / evidence (пропущен унаследованный риск). Рекомендация: зафиксировать в `accepted_limitations_applied` + ограничить per-event полноту выборкой или объёмом датасета решением владельца (без обхода P-11).

**D-F3-5 (LOW, GAP-AUD-01 в parity).** Проект (F3-G01) корректно маркирует non-BAR payload-подмену как LIMITATION. Дополнение из D-F1-1 применимо и здесь: partial witness-усиление (MDU last_price) сократило бы площадь limitation без изменения H.3 — решение владельца, не F3.

### 6.3. Многосегментный restore и multi-instrument

* Мульти-сегмент: L-1/L-5 подтверждены в коде и тестами; отказ «восстановленный контур без явных наблюдений» (`CORRELATION_PARITY_COVERAGE_MISMATCH`) реализован. Сегментные reason-коды (FOREIGN/REORDERED/DUPLICATED/REMOVED) — проект, реализация в харнессе. Риски см. D-F3-1/D-F3-3.
* Multi-instrument: конверты одноинструментальны (HC:269), per-instrument сверка в wiring (:466-470, :518-524), тест `test_f1_two_instrument_run_each_carrier_correlates_own_stream` существует (`test_stage_f1_delivery_correlation.py:109`). Для F3: parity-отчёт обязан иметь per-instrument срезы identity/order/payload — в схеме §7 поле `run.runtime_instance_ids` есть, но per-instrument среза секций нет (одна агрегированная лента). Рекомендация: секции identity/order/payload — с группировкой по instrument_id (иначе mixed-поток маскирует инверсии внутри инструмента).

### 6.4. Adversarial matrix F3 (моя; ✓ = существующий механизм/тест, ◇ = проект без реализации, ✚ = добавлено red team)

| ID | Сценарий | Ожидание | Статус |
|---|---|---|---|
| AM-01 | Payload подменён при совпадающих metadata (BAR_CLOSED) | поимка пост-фактум: parity_log 5 полей + last_bar witness | ✓ (C02/03R1, 30+ тестов) |
| AM-02 | Payload подменён (non-BAR, MDU price) | witness не ловит (GAP-AUD-01); зеркальный last_price расходится | ✚ частичное закрытие возможно без H.3 (D-F1-1); сейчас LIMITATION |
| AM-03 | Подмена `parity_records` произвольной лентой | typed refusal B-4 | ◇ (F3-B4 проект; кода нет) |
| AM-04 | Прямой observe с подменённым payload | RUNTIME_WITNESS_MISMATCH до ленты | ✓ (witness B-5 закрыт для BAR) / ◇ для non-BAR |
| AM-05 | Genuine-лента чужого прогона | RUN_BINDING_MISMATCH | ◇ (F3-B6) |
| AM-06 | Certificates чужого контура | CERTIFICATE_CARRIER_MISMATCH | ◇ (F3-B7) |
| AM-07 | Пустой DELIVERED-отчёт + пустые ленты → VERIFIED@0 | EMPTY_PARITY_SET_REFUSED | ◇ (F3-B8; текущий код даёт VERIFIED@0 — подтверждено структурой) |
| AM-08 | Подмена наблюдения после создания evidence | PARITY_INTEGRITY_MISMATCH | ✓ (B-2/B-3 закрыты 03R1: digest + setattr-гейт) |
| AM-09 | Reset-событие: конверт/сертификат отсутствуют | отсутствие — НЕ дефект паритета; явный статус | ✚ (D-F2-2: семантика не определена — нужно решение) |
| AM-10 | Bootstrap: первое событие до первого advance | MISSING watermark (не FLAT, не валидный конверт) | ✚ (D-F2-1: должен стать явным ожиданием T-13/F3) |
| AM-11 | Мульти-сегмент: чужой/переставленный/дублированный/удалённый сегмент | SEGMENT_* refusal; concat == непрерывный | ◇ + ✚ D-F3-3 (требование идентичного config) |
| AM-12 | Restore на рассогласованной паре / чужой эпохе | cursor mirror / codec refusal, оба направления | ✓ (test_da03, test_f1_restore_wrong_stream_epoch_state_refused) |
| AM-13 | Повтор последнего события после restore | идемпотентный no-op | ✓ (FR-4, test_f1_t11) |
| AM-14 | Multi-instrument: перекрёстная подмена потоков | per-instrument изоляция | ✓ (wiring :466-470/:518-524 + тест); ✚ F3-отчёту нужен per-instrument срез |
| AM-15 | Lookahead: текущий/будущий бар в окне | 3-слойный строгий `<` | ✓ (PROV:452-459, HC:478-485, HC:333-339) |
| AM-16 | Stale PositionContext (N вместо N-1) | exact anchor equality → INVALID stale | ✓ (provider :779-795; S-C неработоспособен — подтверждено) |
| AM-17 | Двойной provisioning на событии | идентичный fresh конверт (без кэша P-11) | ✓ (провайдер без кэша) |
| AM-18 | Два прогона детерминизм | побитово идентичные отчёты (без processing_timestamp) | ✓ механизм; ✚ требование идентичного config как в D-F3-3 |
| AM-19 | Пропуск/дубль/перестановка события | merge-порядок + H3_REJECTED + DuplicateEvent | ✓ (event_loop.py:124-178, instance дедуп) |
| AM-20 | Незавершённый/чужой отчёт как источник окна | DELIVERED-gate + dataset_sha256 | ✓ (WIR:311-370) |

Итог C: паритет строится без защищённых изменений; ИЗ критичных — D-F3-1 (T-19), D-F3-2 (B-4..B-8 выходят за «только новые файлы»), D-F3-3 (config идентичность).

---

## 7. Раздел D — T-0: независимая проверка regression runner

### 7.1. Подтверждения

Классификация **только по exit code** (`run_regression.py:695`); NOT RUN для отсутствующей цели (:647-658) и после прерывания; `all_passed = fail==0 and not_run==0 and selected>0` (:735) — ложный PASS структурно исключён на уровне набора. Скрытых фильтров нет (base args :340; self-test `test_pytest_base_args_have_no_hidden_skips`). Сбор продолжается после отказа. JSON пишется всегда, включая interrupt. Pytest exit 5 (no tests collected) → FAIL — «пустой набор» не проходит зелёным. `PYTHONDONTWRITEBYTECODE=1` + `-p no:cacheprovider`; находка про order-зависимость `test_G6` от `__pycache__` воспроизводимо обоснована (мой прогон: audit_ledger 145 PASS зелёный). **Кеш-политика проверена экспериментально** (P-1b): после полной очистки кеш-каталогов прогон runner'а не создаёт ни одного нового `__pycache__`/`.pytest_cache` — заявление отчёта T-0 подтверждено, и мой контрольный второй прогон дал те же 22/22 PASS. Корневой guard и `--list/--dry-run` работают (проверено фактическим прогоном). Windows-квотирование: argv-массив без shell (безопасно), display через `list2cmdline` — корректный подход; `os.replace` атомарен на Windows; путей через конкатенацию строк нет.

### 7.2. Риски ложного PASS / SKIP / NOT RUN

**D-T0-1 (MEDIUM, реальный subprocess-путь не тестируется).** Все 21 self-теста используют инъекцию `exec_fn`; `default_exec_fn` (Popen/communicate/terminate/returncode) не покрыт вообще. Заявление T-0 отчёта «exit-code/Ctrl+C/NOT RUN семантика доказана тестами» верно для оркестрационного слоя, но НЕ для реального пути исполнения. Специфично для Windows: `KeyboardInterrupt` во время `communicate()` на Windows доставляется отложенно (блокирующее чтение не прерывается; сигнал получает и дочерний процесс); реалистичный исход — KeyboardInterrupt не возникает до завершения ребёнка, ветка `except KeyboardInterrupt` (:678-691) не срабатывает, «текущий+оставшиеся NOT RUN, exit 130» может не выполниться, и runner продолжит следующие наборы с записанным кодом смерти ребёнка (на Windows STATUS_CONTROL_C_EXIT). На POSIX ветка сработает (communicate прерываем). Это не опровергает классификацию (FAIL/NOT RUN всё равно не PASS), но протокол Ctrl+C, заявленный в §2 п.16, на Windows не доказан. Отчёт честно оговаривает «Windows не исполнялась» (§5.2), однако формулировка «доказана тестами» без уточнения слоя вводит в заблуждение.

**D-T0-2 (MEDIUM, нет watchdog).` default_exec_fn` вызывает `communicate()` без таймаута: зависший pytest-процесс (deadlock в тесте, сетевой диск, антивирус) подвешивает весь прогон неопределённо; NOT RUN/SKIP-семантика не сработает никогда. Для runner'а, который является обязательным gate всех последующих этапов, стоит per-suite timeout с классификацией TIMEOUT→FAIL (не PASS) — решение владельца.

**D-T0-3 (MEDIUM, внутри-наборная потеря тестов не детектируется).** Runner классифицирует набор по exit code и не сверяет счётчики с baseline. Патологический случай: conftest, который skip'ит весь набор (exit 0) → PASS при 0 фактических прогонов; или тихая потеря части тестов при рефакторинге. Сейчас защита — ручное сравнение итогов в отчётах (3699→3825 и т.д.), но в runner это не встроено и в последующих этапах не требуется явным правилом. Рекомендации (на выбор владельца): per-suite expected-counts в Suite (с допустимым диапазоном), или пост-run сверка totals с манифестом этапа, или обязательный пункт «обновить REGISTRY+baseline» в acceptance gate каждого этапа.

**D-T0-4 (MEDIUM, REGISTRY не знает о будущих этапах).** Реестр заморожен (frozen dataclass, 22+1). F3 создаст новое тестовое дерево (`verification/he_p16_stage_f3/` по roadmap); F2 — новый файл ВНУТРИ `historical_engine/tests` (покрыто). Пока REGISTRY не расширен, «полный regression PASS» не покрывает новые деревья, и механизма, который предупреждал бы о незарегистрированных тестовых каталогах, нет. Roadmap/F3-gate ссылается на runner, но нигде не требует «расширить REGISTRY» как критерий приёмки. Рекомендация: правило в §16.3-подобном шаблоне «этап, добавляющий дерево тестов, обязан обновить REGISTRY + self-test счётчики» + опциональная проверка «незарегистрированные каталоги tests/» в runner (warn, не fail).

**D-T0-5 (LOW, SKIP/NOT RUN семантика).** SKIP (candidate) с явной причиной — корректно, SKIP не входит в all_passed ни как успех, ни как провал (:716-735) — семантика честная. Тонкость: `--include-legacy` при прерывании даст exit 130 с частичным candidate — приемлемо. Смешанная классификация «NOT RUN = запрещено считать PASS» соблюдена; риск остаётся только операционный (D-T0-2).

**D-T0-6 (LOW, парсер).** `parse_pytest_summary` берёт последнюю непустую строку stdout; если плагин напечатает что-то после summary-строки, счётчики будут неполными (на классификацию не влияет — только диагностика). JSON по умолчанию создаёт `scripts/artifacts/` в репозитории (untracked-артефакт; для чистоты рабочих деревьев владельцу стоит явно передавать `--json-out`).

### 7.3. Windows-совместимость: итог

Базово совместимо (argv без shell, pathlib, os.replace, list2cmdline, NTFS-набор h7_6_r2 зелёный в Linux-прогоне по прецеденту). Два реальных Windows-риска: D-T0-1 (Ctrl+C через Popen.communicate) и D-T0-2 (без таймаута — на Windows зависание безопаснее детектировать внешне). Никаких блокирующих несовместимостей не найдено.

---

## 8. Раздел E — Безопасность

| Проверка | Результат |
|---|---|
| Live/broker/network путь в проверяемых зонах | **Отсутствует**: в production-модулях HE/F1/F2/F3-зон нет `socket/requests/urllib/websocket/broker`-импортов (grep — только документальные запреты в шапках; AST-тесты границ закрепляют) |
| Активация исполнения | `EXECUTION_DISABLED = True` (`virtual_integration.py:160`, guard :352); `VirtualRunConfig` **не содержит** поля `execution_enabled` (:21-22, :206-209) — незаметное включение через конфиг невозможно; движок: `execution_enabled=False` дефолт, `EXECUTION_NOT_PERMITTED` (`engine.py:497-504`) |
| Runnable entry | `__main__.py` движка нет; `candidate/main.py` — легаси без импортов движка (прецедент F0 §5.1 подтверждён grep) |
| T-0 runner | Только локальные subprocess к pytest; сети нет; JSON локальный |
| Мои рекомендации | Ни одна не требует изменения execution enablement, H.3, торговых порогов/стратегических параметров; D-F1-1/RT-рекомендации ограничены F1-owned файлом и документами. Protected H.3 не предлагается изменять нигде |

---

## 9. Сводка найденных дефектов

| ID | Серьёзность | Суть | Раздел |
|---|---|---|---|
| D-F1-1 | MEDIUM | GAP-AUD-01: «требует изменения H.3» — верно только для полного закрытия; частичное (MDU last_price) реализуемо в F1-owned файле | §4.1 |
| D-F1-2 | LOW | Досье F2 указывает коммит H.3 как `instance.py:504` — фактически :519; `event_certification.py` ссылается :756-788 — `def` на :773 | §4.2 |
| D-F1-3 | LOW | Причина-коды контура: документы заявляют 25, фактически 36; финальные SHA F1-owned файлов не закреплены ни одним манифестом | §4.2, §3 P-10 |
| D-F2-1 | MEDIUM | Bootstrap-окно: первое событие → VPM watermark None → provider MISSING; валидный конверт невозможен; в досье/тестах не отражено | §5.3 |
| D-F2-2 | MEDIUM | Reset-события: decision intake исполняется, provisioning — нет; семантика не определена (кандидат Q-7); provisioning в окне до on_reset дал бы epoch-stale | §5.3 |
| D-F2-3 | LOW | S-B: требования к capture-точке маркера и порядок ключей record (0a vs 1b) недоопределены | §5.3 |
| D-F3-1 | MEDIUM | T-19 «все разделы VERIFIED» недостижим для production-сборки (контур не подключён — Q-3); нужна параметризация по типу сборки | §6.2 |
| D-F3-2 | MEDIUM | B-4..B-8: часть отказов требует правок `correlate_delivery_report` (F1-owned) — противоречит гейту F3 «только новые файлы»; нужно развести объёмы | §6.2 |
| D-F3-3 | MEDIUM | Concat-сравнение сегментов: не зафиксировано требование идентичного config/execution_run_id между сегментными и непрерывным прогонами | §6.2 |
| D-F3-4 | LOW | O(N²) provenance-пайплайн (F0 §9.3/§16-5) не перенесён в accepted limitations F3 | §6.2 |
| D-F3-5 | LOW | F3-отчёту нужен per-instrument срез секций identity/order/payload | §6.3 |
| D-T0-1 | MEDIUM | Self-тесты не покрывают `default_exec_fn`; Windows Ctrl+C-протокол не доказан для реального пути (отложенный KeyboardInterrupt) | §7.2 |
| D-T0-2 | MEDIUM | Нет per-suite таймаута — зависший набор подвешивает весь gate | §7.2 |
| D-T0-3 | MEDIUM | Нет baseline-сверки счётчиков: внутри-наборная потеря тестов (в т.ч. all-skip → PASS) не детектируется | §7.2 |
| D-T0-4 | MEDIUM | REGISTRY не расширяем процессно: новые деревья будущих этапов не покрываются и не обнаруживаются | §7.2 |
| D-T0-5 | LOW | SKIP/NOT RUN: семантика корректна; операционный риск только через D-T0-2 | §7.2 |
| D-T0-6 | LOW | Парсер last-line-only; JSON по умолчанию пишет в дерево репозитория | §7.2 |
| D-DOC-1 | MEDIUM | Roadmap Update: «T-0 ЗАВЕРШЁН, остаточное: ни одного» — при том, что master roadmap §16.1/G-19 относит к T-0 обновление `__stage__`/conftest pin, не выполненное и не переприсвоенное | §10 |

---

## 10. Ложные / неподтверждённые заявления (что не подтвердилось или подтвердить не удалось)

1. **«Ctrl+C семантика доказана тестами» (T-0 §2 п.16, §3)** — доказана для инъекционного exec_fn; реальный subprocess-путь не покрыт (D-T0-1). Сам факт «Windows не исполнялась» отчёт признаёт, но формулировка «доказано» без оговорки о слое — завышение.
2. **«Устранение GAP-AUD-01 требует изменения защищённого H.3»** (gap register, self-audit A-10) — завышение объёма; частичное закрытие без H.3 возможно (D-F1-1).
3. **«Остаточное: ни одного» для этапа T-0** (Next Stage Roadmap Update, Этап 1) — не подтвердилось: G-19 master roadmap (§16.1: «conftest pin + __stage__ bump in one authorized micro-stage»; строка G-19 «Resolve by: T-0») не выполнен; `historical_engine/__init__.py:53` — по-прежнему `__stage__ = "HE-1"`; переприсвоение G-19 в roadmap update отсутствует (D-DOC-1).
4. **«25 reason codes» контура** (API map §1.2, досье §1.3) — фактически 36 (D-F1-3).
5. **`instance.py:504` как точка коммита H.3** (досье §1.1/§1.3/§1.4) — фактически :519 (D-F1-2).
6. **T-19 «полный прогон → все разделы VERIFIED»** (F3 §9) — не подтвердилось для production-сборки (D-F3-1).
7. **Не удалось проверить независимо** (не дефект, фиксация границы): ссылки досье Q-5 на «G-1/G-2» wiring-границы (спецификационные идентификаторы, в коде не грепаются); корневые причины 9 candidate-отказов ( воспроизведён счёт 9/549/35, но глубина «pandas_ta-заглушка» принята по документации F0 §4.6 без побитового расследования каждого); утверждение досье «312 тестов virtual_execution / 766 historical_engine» — подтверждено моим прогоном (совпало), выведено из листинга.

---

## 11. Сравнение A1/A2 (сводная позиция red team)

| Критерий | A1 (дифф 2 защищённых файлов) | A2 (wrapper) | Оценка |
|---|---|---|---|
| Изменяемые файлы | 2 защищённых (allowlist, SHA до/после; оба в 26-файловом baseline — метод проверен P-5) | 0 защищённых | A2 формально чище |
| Дублирование протокола | нет | сотни строк, включая journal/watermark-механику; монолит run() без точек расширения (подтверждено) | решающее против A2 |
| Drift-риск | будущие коррекции H7.5 наследуются автоматически | зеркалирование каждой коррекции + «вырезание» provisioning | решающее против A2 |
| Стоимость для F3 | provenance в каноническом report — один источник | второй per-event протокол = вторая поверхность parity | ✚ новый аргумент против A2 |
| N-1-семантика | точка до fill/advance гарантирует VPM N-1 (подтверждено) | так же, но корректность зависит от корректности копии | паритет |
| Независимость якоря | S-B: pre-dispatch H.3 маркер ≠ VPM watermark → равенство доказывает H.3↔VPM согласованность | та же опция технически | паритет; поддерживаю S-B |
| Откат | revert 2 диффов + SHA (прецедент работает) | удаление файлов, но после появления зависимостей — дороже | паритет-А1 |
| Не решено вне A1/A2 | bootstrap-окно (D-F2-1) и reset (D-F2-2) — общие для обоих | те же | требует отдельного решения владельца |

**Вердикт: A1 + S-B + Q-6 (typed refusal в batch_post_pass) + обязательные F2-тесты bootstrap/reset.** Это совпадает с рекомендацией досье, но теперь она подкреплена независимой проверкой всех механических предпосылок и двумя новыми обязательными условиями (D-F2-1, D-F2-2), без которых реализацию начинать нельзя.

---

## 12. Owner decisions (рекомендации red team — полная сводка)

| ID | Решение | Источник | Блокирует |
|---|---|---|---|
| F0-OD-A (Q-1/Q-2/Q-4) | A1 + S-B; allowlist: `composition.py` + `virtual_integration.py` | досье §3/§7; подтверждено | F2 |
| Q-6 | typed refusal S-B в batch_post_pass (не документация) | досье; поддержано | приёмка F2 |
| OD-RT-1 (новый, аналог Q-7) | Семантика provisioning на reset-событиях (не провижинить + явная пометка в record; статус в F3) | D-F2-2 | приёмка F2; этап 6 |
| OD-RT-2 (новый) | Включить ли в F3-подготовку частичное усиление witness для MARKET_DATA_UPDATE (F1-owned коррекция; H.3 не трогается) — или подтвердить GAP-AUD-01 как полное ограничение | D-F1-1 | объём F3/C04 |
| OD-RT-3 (новый) | Bootstrap: признать MISSING на событиях до первого advance ожидаемым поведением (тест + F3-статус) или определить иную семантику | D-F2-1 | приёмка F2 |
| Схема parity (F0-AR-4) | Схема отчёта + reason-коды + per-instrument срезы + требование идентичного config для concat (D-F3-3) + параметризация T-19 по типу сборки (D-F3-1) | F3 draft + D-F3-* | F3 |
| Разделение объёмов F3 | Развести: read-only харнесс (новые файлы) vs правки коррелятора для B-4..B-8 (отдельный allowlist F1-owned) | D-F3-2 | гейт F3 |
| T-0-hardening | per-suite timeout (D-T0-2); политика расширения REGISTRY + baseline-счётчики (D-T0-3/4); уточнение формулировки о покрытии Ctrl+C | D-T0-* | качество gate будущих этапов |
| G-19 | Переприсвоить (T-0 формально завершён без него) или выполнить отдельным docs-микроэтапом с owner visibility | D-DOC-1 | чистота roadmap |
| Q-3/Q-5 | Из досье (подключение контура к композиции; канал конверта) — влияют на то, какие разделы F3 будут NOT_COLLECTED в production | досье | F3-приёмка, этап 6 |
| OD-2 final / OD-3 / OD-4/5/6/7 | Как в roadmap update (не пересматриваются red team) | F0/roadmap | этапы 5-7 |

---

## 13. Собственный вердикт

1. **Достоверность поставки основного исполнителя — высокая.** Все проверяемые факты подтвердились: независимый полный regression (22/22, 3825+36, exit 0) воспроизведён бит-в-бит; SHA-манифесты сходятся (8/8, 26/26, 52/52); ключевые структурные утверждения досье F2 (три «часа», N-1-интервал, fill-before-advance, отсутствие точек вызова wiring, монолитность протокола) и проекта F3 (источники A1-A10, статусная модель, §12.4-норматив) верны. Регистры GAP/OD честны по существу: GAP-AUD-01 и OD-F1-C01-01 описаны точно, статусы не завышены, запрещённые решения в коде отсутствуют.
2. **Главное, что мог быть упущено основным исполнителем:** bootstrap-окно VPM (первое событие → MISSING, D-F2-1), семантика reset-событий (D-F2-2), недостижимость T-19 на production-сборке из-за неподключённого контура (D-F3-1), выход части B-4..B-8-отказов за границу «только новые файлы» F3 (D-F3-2), непокрытие реального subprocess/Ctrl+C пути self-тестами T-0 (D-T0-1), отсутствие защиты от внутри-наборной потери тестов (D-T0-3), и незакрытый G-19 при заявлении «остаточное: ни одного» (D-DOC-1).
3. **Порядок T-0 → F2 → F3** корректен и не оспаривается; параллельность F3-подготовки с F2 — допустима при решении OD-RT-* и разделении объёмов D-F3-2.
4. **Рекомендуемое действие владельца:** ратифицировать F0-OD-A в конфигурации A1+S-B **вместе с** OD-RT-1/OD-RT-2/OD-RT-3 и T-0-hardening пунктами — это минимальный набор, при котором следующий этап не воспроизведёт найденные пробелы.
5. **Границы этой проверки:** Python 3.12.16 (не 3.11), Windows не исполнялась, самотест runner'а прогонялся в составе regression-косвенно (в реестре отсутствует как набор — сам по себе факт D-T0-4); спецификационные документы HE-P15/спецификация §15-§19 приняты как нормативные без полного перечитывания (проверялись только те пункты, на которые ссылаются проверяемые утверждения). Утверждения, которые проверить не удалось, перечислены в §10.7 — они не заменены предположениями.

---

## Приложение A. Точные команды воспроизведения собственных проверок

```bash
# 1. Клон и baseline (read-only)
git clone https://github.com/cristal-hub/Samsung-V4-CORE.git && cd Samsung-V4-CORE
git checkout 9e326b49139755b3016178dc816bbe652d8b53eb   # фактический HEAD
git diff --stat 644e58c9753b98855bd98285e73cdd8d92a25267 9e326b4

# 2. Полный regression (независимый прогон; JSON вне репозитория)
python3 scripts/run_regression.py --json-out /tmp/regression_independent.json

# 3. Candidate legacy
cd candidate && python3 -m pytest -q -p no:cacheprovider tests   # 9 failed, 549 passed, 35 skipped

# 4. SHA-верификации
sha256sum scripts/run_regression.py scripts/tests/test_run_regression.py  # против WORK_PACKAGE manifest
awk '/^PASS/ {print $3"  "$2}' HE_P16_STAGE_F1_PROTECTED_FILES_AUDIT.txt | sha256sum -c   # 26 файлов

# 5. Негативные проверки
grep -n "exit_glue\|Wiring" historical_engine/virtual_integration.py      # 0
grep -rn "\.provision(" --include="*.py" . | grep -v exit_glue | grep -v inbox   # 0
grep -n "EXECUTION_DISABLED" historical_engine/virtual_integration.py     # :160 True, guard :352
```

*Конец отчёта. Файл создан в корне репозитория единственным файлом; другие файлы не изменялись, код не создавался, git-операций не выполнялось.*
