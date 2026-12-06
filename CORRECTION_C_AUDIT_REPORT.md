# SAMSUNG V4 — H7.5 PHASE 2 — CORRECTION C — CORRECTION AUDIT REPORT

**Дата:** 2026-12-06.
**Исполнитель:** GLM (корректирующая поставка ZIP владельцу; commit/push/PR НЕ выполняются).
**Репозиторий:** `cristal-hub/Samsung-V4-CORE`, ветка `main`.
**Характер поставки:** УЗКАЯ корректировка H7.5 Virtual Execution Engine по ТЗ H7.5 PHASE 2 — CORRECTION C (строгая свежесть Position View / корректная классификация отказов / систематическая политика отказа источника + завершение проверки WindowEventAnchors и fill_evidence). H7.5 НЕ переписан; несвязанного рефакторинга НЕТ; утверждённая архитектура (ED-1…ED-31) НЕ изменена; защищённые стадии — НОЛЬ изменений.
**Статус:** корректирующая поставка для ПОВТОРНОГО аудита. Принятие H7.5 НЕ заявляется; GATE-9 POST НЕ объявляется пройденным.

---

## 1. Baseline и итоговый commit

| Параметр | Значение |
|---|---|
| Baseline ТЗ (первоначальный implementation) | `768b0aed45198f02bffd075d6302a53ae0970313` |
| Correction A (интегрирована владельцем) | `d1845d72cf5515fd4917e4dcac35c86addcb1442` |
| Актуальный HEAD origin/main после fetch | `d1845d72cf5515fd4917e4dcac35c86addcb1442` — РОВНО Correction A; «Add files via upload»; более новых коммитов нет |
| Рабочее дерево | приведено к HEAD checkout'ом (`git checkout -qf d1845d7…`; статус по H7.5-поверхности — 0); все правки поверх РОВНО Correction A |
| История | `d1845d7 → 768b0ae → baadaa3 → …` — фактический HEAD совпал с указанной в ТЗ Correction A точкой; расхождений с ТЗ нет |

## 2. Список изменённых файлов (НИЧЕГО вне периметра H7.5)

| Файл | Статус | Суть изменения |
|---|---|---|
| `virtual_execution/engine.py` | ИЗМЕНЁН | C-A: строгая свежесть в `_capture_snapshot` (точное равенство watermark↔S, OPEN fail-closed, envelope/INVALID, null-epoch INVALID); C-A §2.4: RESET-якорная сверка capture↔использование в pre-flight (`_order_creation_view_snapshot`); C-B: `_safe_position_view` → типизированное `_read_view_typed`; C-C: per-rid счётчик `note_position_view_success/note_position_view_failure` + `view_read_failure_counts`, инкремент из `record_risk_phase_view_failure`; pre-flight — один набор чтений источника на шаг |
| `virtual_execution/composition.py` | ИЗМЕНЁН | C-B: `VpmPositionStateSource.position_view/portfolio_freshness` — нормативная таблица (`PositionInputError` → AMBIGUOUS; неожиданное исключение → UNAVAILABLE); C-A §2.2 п.1: сверка `PortfolioView.runtime_instance_id` (INVALID при чужом envelope); C-A §2.3/§2.5: точное равенство `confirmed == (S.epoch, S.state_version_after)` + OPEN fail-closed в `_open_positions_count` + null-epoch INVALID; C-C: счётчик перенесён в движок (публичные note-методы), glue halt при карантине |
| `virtual_execution/tests/test_correction_c.py` | НОВЫЙ | 32 теста: C-A (11 сценариев §2.7), C-B (6), C-C (7), §5, §6 |
| `virtual_execution/tests/test_position_view_fail_closed.py` | ИЗМЕНЁН | 1 тест выровнен под нормативную таблицу C-B (неожиданное исключение RuntimeError → `POSITION_VIEW_UNAVAILABLE`, был единый маппинг в AMBIGUOUS) |
| `virtual_execution/tests/test_execution_config.py` | ИЗМЕНЁН | Сценарий 21: эмуляция cut `>1 открытых слотов` через РЕАЛЬНЫЙ тип отказа VPM `PositionInputError` (был ValueError — по C-B неожиданное исключение ≠ неоднозначность слота) |
| `virtual_execution/tests/test_order_lifecycle.py` | ИЗМЕНЁН | PD-3 тест: убрана искусственная подмена `state_version_after=5` (нарушала точное равенство §2.3; уникальность решения обеспечивается decision_sha256) |
| `IMPLEMENTATION_REPORT.md` | ИЗМЕНЁН | раздел 0.1 «PHASE 2 — CORRECTION C» |
| `IMPLEMENTATION_CHANGELOG.md` | ИЗМЕНЁН | секция CORRECTION C |
| `…/IMPLEMENTATION/PUBLIC_API_REFERENCE.md` | ИЗМЕНЁН | §3.8 счётчик систематического отказа (note-методы, view_read_failure_counts) |
| `SHA256_MANIFEST.txt` | ИЗМЕНЁН | пересчитан (CORRECTION C); +1 запись (test_correction_c.py) |

**Добавлен:** `CORRECTION_C_AUDIT_REPORT.md` (настоящий документ).
**Изменений вне периметра НЕТ:** virtual_position/, risk_gate/, audit_ledger/, virtual_position.manager, decision_engine/, decision_stream/, signal_interpretation/, runtime_orchestration/, strategy_runtime (H3), H2, GATE-2 harness — НОЛЬ (`git status --short`: только перечисленные файлы).

## 3. Fail-closed freshness policy (CORRECTION C-A)

Нормативное правило (ARCHITECTURE_H7_5 §4.7.5 + ТЗ §2). При КАЖДОМ использовании Position View проверяются:

1. **runtime_instance_id** — чтение РОВНО `position_view(rid)`; glue дополнительно сверяет публичное `PortfolioView.runtime_instance_id == rid` (расхождение → `POSITION_VIEW_INVALID` — envelope чужого экземпляра). PositionView не несёт rid как поле [ФАКТ model.py:594-660] — новые поля в защищённый тип НЕ вводились.
2. **instrument_id** — привязка обеспечивается композицией: ED-28-реестр движка (`_instruments_by_rid`) + snapshot.instrument_id из ИСХОДНОГО сигнала (S-4); сверка instrument_id view-поля невозможна без изменения защищённого PositionView (осознанное свойство принятого API — §4.7.8).
3. **stream_epoch** — `view.stream_epoch == epoch_floor(rid) == сигнальная эпоха`; `view.stream_epoch is None` при обязательной привязке → `POSITION_VIEW_INVALID` (никакой молчаливой подмены epoch_floor'ом).
4. **confirmed_watermark** — ТОЧНОЕ равенство: `confirmed_watermark == (S.stream_epoch, S.state_version_after)`. Равенство НЕ заменяется сравнением `<=`; более новая версия НЕ принимается за эквивалентную старой; более старая отклоняется. Проверяется в ОБОИХ местах использования: glue `_open_positions_count` (risk-фаза) и движок `_capture_snapshot` (создание ордера). Проверено на всех трёх исходах §2.7 п.2/п.3/п.4: stale-версия → STALE; newer-версия → STALE; неверная эпоха → STALE.
5. **state_version_binding** — snapshot binding создаётся из подтверждённого watermark'а; сверка живого значения против binding — §4.7.5 п.4(i).
6. **reset_version_anchor** — фиксируется при capture (snapshot `order_created`); сверка с живым значением при использовании (pre-flight fill-фазы): расхождение → `POSITION_VIEW_STALE` + отказ ДО `fill_created`.
7. **reset_seen** — аналогично п.6 (bool-сверка capture↔использование).
8. **Соответствие снимка сигналу и ордеру** — lineage-якоря ордера (S-4/S-5), ED-28, exact-equality п.4, пер-шаговый повторный запрос якорей.

**OPEN (§2.5):** `confirmed_watermark == "OPEN"` НЕ считается валидным для операций, требующих подтверждённой версии сигнала S (создание ордера, fill-фаза): fail-closed `POSITION_VIEW_STALE` с явной формулировкой причины. OPEN остаётся допустимой формой freshness только там, где это прямо разрешено контрактом (после RESET — verify_reset_consistency ожидает отсутствие подтверждённой версии).

**Неизвестные значения (§2.6):** не-PositionView envelope, не-Mapping freshness, форма confirmed вне `("OPEN" | [epoch, version])`, отказ `as_dict()` → `POSITION_VIEW_INVALID`; никакой эвристической нормализации.

**Один протокольный шаг — один набор чтений источника (§4.3):** pre-flight выполняет РОВНО по одному вызову каждого геттера (`position_view`, `portfolio_freshness`, `applied_watermark`, `reset_version_anchor`, `epoch_floor`) и переиспользует значения при сборке snapshot; НИКАКИХ скрытых повторных запросов, retry-циклов, wall-clock таймаутов и случайных задержек (доказано тестом `test_no_hidden_repeated_requests` — счётчик вызовов прокси).

## 4. Failure classification table (CORRECTION C-B)

Нормативная таблица ТЗ §3.1 — реализована в ОБОИХ слоях (glue-источник `VpmPositionStateSource` и движок `_capture_snapshot`/`_read_view_typed`/pre-flight):

| Ситуация | Причина | Место реализации |
|---|---|---|
| `position_view(rid) is None` | `POSITION_VIEW_UNAVAILABLE` | glue + движок |
| Источник недоступен | `POSITION_VIEW_UNAVAILABLE` | glue + движок |
| Неожиданное исключение источника (RuntimeError и пр.) | `POSITION_VIEW_UNAVAILABLE` | glue + движок (исправлено: Correction A маппил всё в AMBIGUOUS) |
| `PositionInputError` из-за неоднозначного слота (>1 открытых слотов [ФАКТ manager.py:1747-1751/1769-1772]) | `POSITION_VIEW_AMBIGUOUS` | glue (typed-перехват публичного `PositionInputError`; произвольный слот НЕ выбирается — ED-28/U-9 DEFERRED) |
| Невалидный тип/структура (не PositionView/PortfolioView, чужой rid, не-Mapping freshness, сломанный `as_dict`, статус вне {FLAT, OPEN}, нарушенный FLAT/OPEN-инвариант) | `POSITION_VIEW_INVALID` | glue + движок |
| Устаревший watermark (точное равенство §2.3; epoch_floor; null-epoch) | `POSITION_VIEW_STALE` | glue + движок |
| Несовпадение RESET-якорей (capture↔использование) | `POSITION_VIEW_STALE` | движок pre-flight |
| Неизвестная ошибка проверки контракта | `POSITION_VIEW_INVALID` либо `EXECUTION_BLOCKED` согласно месту | движок (структурные — INVALID; композиционные/протокольные — EXECUTION_BLOCKED карантин) |

**Соблюдение правил §3.2:** (1) исключения не сваливаются в одну причину — три отдельных except-ветки (PositionStateSourceUnavailable re-raise / PositionInputError / Exception); (2) диагностика сохраняется — `detail` несёт класс исключения и текст, исходное исключение — в `__cause__`; (3) исходное исключение НЕ передаётся как payload — только нормализованная строка; (4) новых reason codes НЕТ — РОВНО ратифицированный закрытый набор `POSITION_VIEW_REASONS ⊂ EXECUTION_REASON_CODES` (N-20); (5) словари VPM/Risk Gate НЕ тронуты.

**Импорт `PositionInputError`** (публичный экспорт `virtual_position/__init__.py:40-46`) — минимальное расширение шва ED-19 по ПРЯМОМУ предписанию ТЗ §3.1 (классификация по типу ошибки VPM); read-only импорт ТИПА ошибки; класс VirtualPositionManager и модуль virtual_position.manager по-прежнему НЕ импортируются; словари VPM не меняются. Прецедент расширения шва: `PriceRejection`/`EVENT_TIME_ABSENT_DECLARED` (приняты в V1/GATE-2). Зафиксировано для повторного аудита: строка ED-19 матрицы решений не редактировалась (изменение ратифицированного решения — вне компетенции поставки).

**Тесты §3.3:** `PositionInputError → AMBIGUOUS`, `RuntimeError → UNAVAILABLE`, неизвестное исключение → `UNAVAILABLE`, `None → UNAVAILABLE`, wrong type → `INVALID`, stale watermark → `STALE`; в каждом сценарии ордер не создаётся, филл не создаётся, фиктивный ноль не появляется, диагностическая запись соответствует причине (`TestFailureClassificationTable`, `TestNoSideEffectsOnFailure` — 6 режимов × fail-closed asserts + причина).

## 5. Systematic failure policy (CORRECTION C-C)

Утверждённая владельцем операционная политика v1 (ТЗ §4) реализована НА СЛОЕ H7.5 (движок — наш компонент; изменение защищённого слоя НЕ потребовалось):

| Правило ТЗ | Реализация |
|---|---|
| Счётчик последовательных отказов Position View per rid | `ExecutionEngine._view_read_failures: dict` — изоляция экземпляров; инкремент только отказами `POSITION_VIEW_*` |
| Первый отказ | `order_not_created(POSITION_VIEW_*)` (диагностика, appended движком — единственным писателем); доставка продолжается; счётчик = 1 |
| Второй последовательный отказ | `EXECUTION_BLOCKED`: `execution_blocked` запись (reason `SYSTEMATIC_POSITION_VIEW_FAILURE`, `consecutive_failures=2`, `threshold=2`) + карантин rid (INV-20 `blocked_rids`) + fail-closed halt координатора (`delivery_stopped`); дальнейшие операции rid refuse-closed до вмешательства владельца |
| Успешное чтение между отказами | сброс счётчика в 0 (`note_position_view_success` — glue risk-фаза + движок capture/pre-flight) |
| Изоляция | отказ одного rid не блокирует независимый rid (тест `test_rid_isolation`: успех B до карантин A; B-ордер жив; счётчик B == 0) |
| Глобальные ошибки целостности/композиции | обрабатываются РОВНО существующими контрактами (§4.7.6 policy-binding → EXECUTION_BLOCKED; ED-26 halt) — не через счётчик |
| Запреты §4.3 | НИКАКОГО авто-восстановления, скрытых повторных запросов, retry-циклов, wall-clock timeout, случайных задержек, новых внешних зависимостей; один протокольный шаг — один вызов источника |
| Повторный запуск | `recover()` не сбрасывает защитное состояние: карантин восстанавливается из `execution_blocked` записей журнала (replay), `delivery_stopped` не сбрасывается сам — только явное `resume_delivery_after_owner_review()` |

**Тесты §4.4 (7/7):** первый отказ → доставка продолжается; второй последовательный → EXECUTION_BLOCKED; отказ→успех→отказ → блокировки нет; отказ rid A не блокирует rid B; после блокировки новые события A не обрабатываются (audit-only `order_creation_blocked` / `window_skips`); повторный запуск не сбрасывает защитное состояние; никаких скрытых повторных запросов (счётчик вызовов источника: РОВНО один `position_view` на отказное событие).

**Примечание по охвату счётчика:** счётчик охватывает отказы канала Position View risk-фазы (glue-чтение для RiskContext и движок-чтение при создании ордера) — семантика ТЗ §4.1 («order_not_created; доставка продолжается»). Отказы pre-flight fill-фазы (ордер уже создан) отрабатывают СУЩЕСТВУЮЩИМ более строгим исходом — `EVALUATION_ERROR` + halt (§4.7.7; ордер заморожен, никаких решений по отказу) — и в счётчик не входят (иначе двойной учёт одного канала с другой семантикой исхода). Зафиксировано как осознанное решение v1 для повторного аудита.

## 6. Полный audit call graph (ТЗ §7)

Путь данных от источника до Risk Gate и ExecutionEngine. Для каждого участка: вход → проверяемые якоря → ошибки → reason code → результат → журнальное событие.

**6.1. Risk-фаза (glue; composition `_risk_phase` → `_open_positions_count`)**

| Участок | Вход | Якоря/проверки | Ошибки → reason | Результат | Журнал |
|---|---|---|---|---|---|
| `_open_positions_count(signal, rid)` | rid, SignalRecord | `position_view(rid)` тип/статус/инварианты; `portfolio_freshness` форма + ТОЧНОЕ равенство `(epoch, version) == (S.epoch, S.version)`; `view.stream_epoch != None`; `epoch_floor == S.epoch`; rid-binding `PortfolioView.runtime_instance_id` | None/исключение → UNAVAILABLE; PositionInputError → AMBIGUOUS; envelope/структура → INVALID; watermark/эпоха/OPEN → STALE | подтверждённый count (0 FLAT / 1 OPEN) ИЛИ `PositionStateSourceUnavailable` | `order_not_created(POSITION_VIEW_*, stage=risk_context_position_view, risk_gate_invoked=False)` — appended движком |
| Position View source (`VpmPositionStateSource`) | rid | РОВНО публичные API VPM; typed-маппинг отказов | см. §4 таблицы | PositionView / Mapping / typed failure | — (источник не пишет) |
| PortfolioView freshness | rid | `confirmed_watermark` ∈ {"OPEN", [e,v]}; reset_version_anchor; reset_seen | форма → INVALID | freshness-маппинг | — |
| Risk Context construction (PD-16 фабрика) | подтверждённый count + lineage сигнала | F-1 СТРОГО (signal↔context) | отказ чтения → контекст НЕ строится | RiskContext ТОЛЬКО с подтверждённым значением | — |
| `gate.check(signal, context)` | RiskContext | — | Risk Gate self-contained | RiskVerdict | RiskJournal (не движок) |
| `process_allowed_decision(signal, verdict)` | allowed-вердикт | `require_allowed_verdict`; `validate_signal_verdict_pair` (12 полей lineage); INV-1 `execution_enabled`; INV-20 карантин; ED-4 дедуп; ED-28 | входные → ExecutionInputError; конфликт → ExecutionStateError | VirtualOrder / OrderNotCreatedOutcome | `order_created` / `order_not_created` |

**6.2. Движок: capture и создание ордера**

| Участок | Вход | Якоря/проверки | Ошибки → reason | Результат | Журнал |
|---|---|---|---|---|---|
| `_capture_snapshot(signal)` | SignalRecord | position_view(rid) envelope; null-epoch; freshness форма; ТОЧНОЕ равенство confirmed↔S; epoch_floor; фиксация reset_anchor/reset_seen | UNAVAILABLE/AMBIGUOUS/INVALID/STALE (§4 таблицы) | PositionSnapshot (frozen) | — (пишется вместе с order_created) |
| PositionSnapshot | view payload + binding | require_* структурные | → ExecutionInputError | включён в `order_created` payload | `order_created` (append-before-state INV-6) |
| order creation | signal+verdict+policy | direction/quantity по PD-3/PD-4/PD-5; eligible_bar_binding ED-27 | DIRECTION_UNAVAILABLE/QUANTITY_UNAVAILABLE | VirtualOrder (frozen, identity) | `order_created` |

**6.3. Fill-фаза (окно ED-27; движок)**

| Участок | Вход | Якоря/проверки | Ошибки → reason | Результат | Журнал |
|---|---|---|---|---|---|
| window gate (шаг 2.0) | rid, window_event | `confirmed == (order.epoch, order.version)` РОВНО (INV-17b); квалификация события ED-27; BAR_CLOSED/bar-payload ED-6/ED-8 | несовпадение → PROTOCOL_VIOLATION EXECUTION_WINDOW_ALREADY_CLOSED; не-бар → EXECUTION_WINDOW_EXPIRED; голый anchor → PRICE_EVIDENCE_UNAVAILABLE | гейт пропущен / ордер отменён / blocked | `order_cancelled` / `execution_blocked` / `execution_protocol_violation` |
| provider (ED-8/U-5) | BarEvidence | structure/causality/anchors | PriceEvidenceUnavailable → ORDER_CANCELLED; неожиданное → EVALUATION_ERROR + blocked | ExecutionPrice | `order_cancelled` / `execution_evaluation_error` |
| pre-flight (ED-20) | order + price + живые якоря | цена: доверие/базис/политика/causality/элигибильность; is_applied; `_read_view_typed` (UNAVAILABLE/AMBIGUOUS/INVALID); freshness; **RESET-якорная сверка capture↔использование (C-A §2.4)**; epoch_floor; структурные инварианты view; quantity authority INV-9 | PRICE_*; UNAVAILABLE/AMBIGUOUS/INVALID; STALE; QUANTITY_AUTHORITY_MISMATCH | fill_created ИЛИ cancel/eval-error ДО fill_created | `fill_created` / `order_cancelled` / `execution_evaluation_error` |
| `_preflight_and_fill` → snapshot | живые якоря (один набор чтений) | reset_anchor/reset_seen vs order_created snapshot; applied_watermark | STALE → EVALUATION_ERROR (note failure C-C) | VirtualFill CREATED + snapshot | `fill_created` |

**6.4. RESET-обработка (R §5; движок+glue)**

| Участок | Якоря/проверки | Ошибки → исход | Журнал |
|---|---|---|---|
| `on_reset(notice[, fill_evidence])` | DC-2; дедуп reset; отмена PENDING причиной RESET; Outcome-инспекция ДО vpm.on_reset | unresolved → ExecutionStateError (RK1 fail-closed) | `order_cancelled(RESET)` / `reset_cancelled` |
| resolve_incomplete_fill | совместное доказательство (реестры И PJ); ED-29 E4 → Outcome 3; K2a ED-30 | E6 → Outcome 3 | `fill_applied`/`fill_voided`/`execution_blocked` |
| verify_reset_consistency | reset_anchor == notice.version; confirmed без подтверждения; epoch_floor; отсутствие outstanding | mismatch → execution_blocked | `execution_blocked` |

**6.5. Systematic failure state (C-C)**

| Участок | Триггер | Действие | Журнал |
|---|---|---|---|
| `note_position_view_failure(rid, reason)` | ЛЮБОЙ отказ POSITION_VIEW_* в risk-фазе | counter+1; при ≥2 → `_block_instance` + glue halt | `execution_blocked(SYSTEMATIC_POSITION_VIEW_FAILURE)` |
| `note_position_view_success(rid)` | успешное чтение набора снимка | counter=0 | — |
| `view_read_failure_counts()` | аудит | read-only инспекция | — |

**Вывод:** ни один альтернативный путь не обходит строгую проверку: единственный канал позиционных данных движка — `PositionStateSource` (ED-21); glue читает только через `_position_source`; `_read_view_typed`/`_capture_snapshot` — единственные потребители в движке; `_safe_position_view` устранён; RiskContext строится ТОЛЬКО после подтверждённого чтения; fill-фаза повторно проверяет ВСЕ якоря (точное равенство confirmed↔S в window gate + RESET-сверка + structural). Проверено тестами `TestNoSideEffectsOnFailure` (6 режимов × 3 assert-группы) и существующими fail-closed suites.

## 7. WindowEventAnchors — conclusion (ТЗ §5)

**Оставлен как внутренний вспомогательный объект** (все условия ТЗ соблюдены):

1. **Полный OHLC доступен ТОЛЬКО через утверждённый BarEvidence** — provider `NextBarOpenPriceProvider.price_for` требует bar-payload (структурная валидация `bar` РОВНО {open, high, low, close, volume}); WindowEventAnchors не несёт OHLC и НЕ может произвести ExecutionPrice (тест `test_anchors_cannot_produce_execution_price` — типизированный отказ `INVALID_STRUCTURE`).
2. **Причинная связь с исходным сигналом сохраняется** — цена собирается РОВНО из bar["open"] квалифицирующего события (ED-7) с якорями T и проверяется публичной `validate_execution_price_causality` (та же функция guard 5 VPM) в pre-flight (тест `test_full_ohlc_only_via_barevidence_causality`).
3. **ExecutionPrice не создаётся без обязательных доказательств** — identity цены пересчитывается и верифицируется конструктором (pricing §2.2 п.9); FORBIDDEN_PRICE_FALLBACKS не задействованы.
4. **Публичный контракт BarEvidence не подменён** — движок принимает РОВНО два типа handoff (BarEvidence для BAR_CLOSED; WindowEventAnchors для не-баровых событий/голого anchor); не-баровое событие НЕ квалифицирует ордер (ED-6) и штатно отменяет его ДО advance; голый BAR_CLOSED anchor → отмена ED-8 без фабрикации OHLC (существующие тесты `TestWindowEventAnchorsContract` + движения `fill_outstanding_orders`).
5. **Внутренний тип не обходит валидацию и event ordering** — `WindowEventAnchors.__post_init__` валидирует все якоря; гейт окна выполняется ДО advance (INV-17a/17b); sequence-порядок проверяется provider'ом (строго после сигнала) и pre-flight (PRICE_ANCHOR_MISMATCH).

## 8. fill_evidence в on_reset() — conclusion (ТЗ §6)

**Оставлен** — все 7 условий выполнены:

1. Старый вызов `on_reset(notice)` корректен и без kwargs: при незавершённом филле → RK1 fail-closed raise (тест `test_legacy_on_reset_form_unchanged_rk1`).
2. Параметр НЕ создаёт альтернативного пути подтверждения Fill: разрешение ведёт РОВНО через публичный `resolve_incomplete_fill` (шести-состояный протокол §6; тест `test_fill_evidence_route_is_exactly_resolve_protocol` — E1 → Outcome 2 `fill_voided` тем же протоколом).
3. Ретроспективное применение Fill после RESET невозможно: `vpm.on_reset` выполняется glue ТОЛЬКО после разрешения исходов; apply после VOIDED невозможен (закрытый автомат ED-3); `fill_applied` записей при RESET-пути нет.
4. ED-29 не обходится: `reset_window_incomplete` → РОВНО Outcome 3 EXECUTION_BLOCKED (v1; существующие recovery-тесты + `_six_state_decision`).
5. E4 остаётся единственным Outcome 3 в v1 (ED-29 ратифицирован PHASE 1.7).
6. Публичный VPM API НЕ менялся (движок не вызывает vpm.on_reset — glue).
7. Семантика документирована (docstring `on_reset` §5.2; PUBLIC_API_REFERENCE §3.4) и покрыта тестами (существующие 4 + новые 2).

## 9. Python 3.11.6 status

| Пункт | Статус |
|---|---|
| Python владельца | 3.11.6 |
| Наличие 3.11.6 в окружении GLM | **ОТСУТСТВУЕТ** (доступны 3.12.16 и 3.13; `python3.11` отсутствует) |
| Честный статус | **BLOCKED** для вердикта «протестировано на 3.11.6» |
| Фактическое исполнение | Python **3.12.16** — ВСЕ тесты зелёные (см. §10/§11) |
| Заявление о 3.11.6 | НЕ заявляется; результаты 3.12 НЕ выдаются за доказательство 3.11.6 |

**Готовые PowerShell-команды для локальной проверки владельцем (Python 3.11.6):**

```powershell
# 1) версия интерпретатора
py -3.11.6 --version
# если установлен как python3.11:
python3.11 --version

# 2) из корня репозитория Samsung-V4-CORE (после распаковки ZIP в корень):
cd C:\path\to\Samsung-V4-CORE

# 3) H7.5 suite (включая 32 новых теста Correction C):
py -3.11.6 -m pytest -q virtual_execution/tests

# 4) GATE-2 PRE harness (не изменён):
py -3.11.6 -m pytest -q verification/h7_5_gate2_pre/tests

# 5) регрессия принятых стадий (раздельными командами):
py -3.11.6 -m pytest -q Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests
py -3.11.6 -m pytest -q Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests
py -3.11.6 -m pytest -q runtime_orchestration/tests
py -3.11.6 -m pytest -q decision_engine/tests
py -3.11.6 -m pytest -q decision_stream/tests
py -3.11.6 -m pytest -q signal_interpretation/tests
py -3.11.6 -m pytest -q risk_gate/tests
py -3.11.6 -m pytest -q virtual_position/tests

# 6) повторный прогон H7.5 (детерминизм):
py -3.11.6 -m pytest -q virtual_execution/tests

# 7) SHA-256 манифест (Git Bash/PowerShell 7):
sha256sum -c SHA256_MANIFEST.txt
```

## 10. Результаты всех тестов

| Suite | Результат |
|---|---|
| `virtual_execution/tests` (H7.5) | **220 passed** (188 существующих + 32 новых CORRECTION C; 2 существующих теста выровнены под нормативную таблицу C-B — см. §2) |
| из них `test_correction_c.py` | **32 passed** (TestStrictFreshnessExactWatermark 7; TestResetFreshnessBinding 2; TestNoSideEffectsOnFailure 6; TestFailureClassificationTable 6; TestSystematicFailurePolicy 7; TestWindowEventAnchorsConclusion 2; TestOnResetFillEvidenceConclusion 2) |
| `verification/h7_5_gate2_pre/tests` | **89 passed** (harness НЕ изменён) |
| Повторный прогон H7.5 | 220 passed (детерминизм) |

## 11. Регрессионные результаты (раздельные команды; Python 3.12.16)

| Suite | Результат |
|---|---|
| H2 (`Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests`) | 159 passed, 1 skipped |
| H3 (`Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests`) | 150 passed |
| H5 (`runtime_orchestration/tests`) | 85 passed |
| H6 (`decision_engine/tests`) | 180 passed |
| H7.0 (`decision_stream/tests`) | 62 passed |
| H7.1 (`signal_interpretation/tests`) | 53 passed |
| H7.2.5 (`risk_gate/tests`) | 93 passed |
| H7.3.1 (`virtual_position/tests`) | 207 passed |
| **Суммарно защищённые стадии** | **989 passed** — НОЛЬ регрессий |

Весь монорепозиторий одной командой НЕ запускался (известные конфликты модулей между stage-поставками — ТЗ §8; каждая стадия запущена РАЗДЕЛЬНО).

## 12. SHA-256 verification

| Проверка | Результат |
|---|---|
| `SHA256_MANIFEST.txt` пересчитан | ДА (32→34 записи: + `virtual_execution/tests/test_correction_c.py` + `CORRECTION_C_AUDIT_REPORT.md`; изменённые файлы — текущие хэши; неизменённые V1/A — сохранены) |
| Сам манифест исключён | ДА (конвенция) |
| `sha256sum -c SHA256_MANIFEST.txt` (из корня) | **34/34 OK** |
| `sha256sum -c` после распаковки ZIP в корень | **34/34 OK** (симуляция выполнена: ZIP(11 файлов) + существующие файлы репозитория) |
| SHA-256 итогового ZIP | см. финальный отчёт поставки (в чате) |

## 13. Protected-file verification

| Защищённая зона | Изменения |
|---|---|
| `virtual_position/` (H7.3.1 VPM — production/API/тесты/контракты) | НОЛЬ (`git status`) |
| `risk_gate/` (H7.2.5) | НОЛЬ |
| `audit_ledger/` (H7.4) | НОЛЬ |
| `decision_engine/`, `decision_stream/`, `signal_interpretation/`, `runtime_orchestration/` | НОЛЬ |
| `strategy_runtime` (H3), база H2 | НОЛЬ |
| `verification/h7_5_gate2_pre/` | НОЛЬ (89 passed) |
| Брокерские интерфейсы / реальное исполнение / disk persistence / Force Trade | ОТСУТСТВУЮТ (по построению; `execution_enabled` конфигурация не менялась) |
| Стратегические пороги/фильтры | НОЛЬ изменений |
| Словари VPM/Risk Gate | НОЛЬ изменений (N-20) |

## 14. Нерешённые вопросы и ограничения

1. **Python 3.11.6 — BLOCKED** в окружении GLM (см. §9): вердикт «все тесты на 3.11.6» остаётся за владельцем (готовые PowerShell-команды выданы).
2. **ED-19-шов:** импорт публичного `PositionInputError` — минимальное расширение по предписанию ТЗ §3.1; строка ED-19 матрицы решений НЕ редактировалась (изменение ратифицированного решения вне компетенции поставки). Для AST-гейта будущего — внести в whitelist отдельным решением владельца.
3. **Счётчик систематического отказа** охватывает отказы risk-фазы (семантика §4.1 «order_not_created + доставка продолжается»); отказы pre-flight fill-фазы отрабатывают существующим `EVALUATION_ERROR`+halt (осознанное решение v1 — см. §5 примечание). Альтернативный охват (все отказы канала) — возможен отдельным решением владельца.
4. **PositionView не несёт rid/instrument как поля** [ФАКТ §4.7.8] — привязка rid верифицируется через публичный `PortfolioView.runtime_instance_id`; привязка instrument — ED-28-реестром и lineage сигнала (новые поля в защищённый тип НЕ вводились — ТЗ §2.7).
5. **Counter in-memory:** счётчик последовательных отказов не переживает завершение процесса (in-memory по конструкции H7.5; durable persistence — H7.6). Карантин rid восстанавливается из журнала `recover()`.
6. **Не объявляется:** H7.5 принят владельцем; GATE-9 POST пройден. Финальное принятие и GATE-9 — после независимой проверки владельцем.
