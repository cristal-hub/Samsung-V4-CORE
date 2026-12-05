# SAMSUNG V4 — STAGE H.7.5 (PHASE 1: ARCHITECTURE SPECIFICATION)
# OWNER_DECISION_MATRIX — МАТРИЦА РЕШЕНИЙ ВЛАДЕЛЬЦА H.7.5 (НАСЛЕДОВАННЫЕ + ED-1…ED-20)

**Дата:** 2026-12-05. ARCHITECTURE ONLY / DOCUMENTATION ONLY.
**База:** `b111f384b1f95bef523d1d44a89f7aceb0d3b6fb` (main).
**Правила:** §1 — ТОЛЬКО унаследованные РАТИФИЦИРОВАННЫЕ/принятые
решения с точными источниками (не переоткрываются). §2 — НОВЫЕ
предложения H.7.5 (ED-x), КАЖДОЕ со статусом PROPOSED: НИ ОДНО не
принято владельцем; реализация не стартует без ратификации (критерий
— §11 задания). §3 — unresolved/blocked. Никакое предложение не
описывается как owner-approved; ни один открытый upstream-вопрос не
закрывается молча (§9 задания).

---

## 1. Унаследованные решения (INHERITED; источники — принятые документы базлайна)

### 1.1. H.6.2 (V-решения и N/S-конвенции)

| ID | Тема | Статус | Источник |
|---|---|---|---|
| V-8=A | Reader — отдельный package | ПРИНЯТО владельцем (H.6.2.1) | `OWNER_DECISIONS_H6_2_1.md` |
| V-9=B | event_time + processing_timestamp — раздельные не-identity поля | ПРИНЯТО владельцем (H.6.2.1) | там же; граница source-identity — OD-16 H7.4 [ФАКТ] |
| V-11=ACCEPT | имена пакетов (вкл. `virtual_execution/`) и Signal Dictionary | ПРИНЯТО владельцем (H.6.2.1) | там же; `DOWNSTREAM_ARCHITECTURE.md` §9 |
| V-12=A | DECISION_ERROR — аудит без авто-приостановки | ПРИНЯТО владельцем (H.6.2.1) | там же |
| V-2/V-3/V-4/V-6 | sizing/цена/комиссии/краевые — ЗАКРЫТЫ PD-4/PD-6/PD-8/PD-2+PD-5+PD-15+PD-17 | RESOLVED через H.7.3.1 | `DOWNSTREAM_INTEGRATION.md` §7 (H.7.3.4) |
| N-9 | Virtual Execution Engine: виртуальные ордера, НЕ брокер | ПРЕДЛОЖЕНИЕ H.6.2, обязательное для H.7.5 | `DOWNSTREAM_ARCHITECTURE.md` §4.5 |
| N-12 | Execution Permission Boundary (только H.7.5 создаёт order-like; явный флаг; default — запрещено, EXECUTION_NOT_PERMITTED) | ПРЕДЛОЖЕНИЕ H.6.2, обязательное для H.7.5 | там же §5.2 |
| N-14/N-15 | ключи с stream_epoch; полная родословная | [ФАКТ конвенций] | `SAFETY_AND_STATE_MODEL.md` §2 |
| N-20/N-21/N-22/N-23 | закрытые словари; append-only; `<layer>_config_sha256`; детерминизм replay | [ФАКТ конвенций] | `DATA_CONTRACTS.md` §1 |
| S-1…S-5 | запрет повторной обработки/дублирования действий/устаревших сигналов; родословная; изоляция | ПРЕДЛОЖЕНИЕ H.6.2, обязательные | `SAFETY_AND_STATE_MODEL.md` §2 |
| DC-8 | VirtualOrder/VirtualFill — поля-минимум, ровно-один-раз fill, RESET-отмена | КОНТРАКТ (форма потребления — ТЗ стадии) | `DATA_CONTRACTS.md` §10 |
| DC-9 | AuditRecord; слой EXECUTION зарезервирован | КОНТРАКТ | там же §11 |

### 1.2. H.7.2.5 (RiskVerdict)

| ID | Тема | Статус | Источник |
|---|---|---|---|
| DC-6 | RiskVerdict: allowed/verdict_status/reason_code закрытые словари | УТВЕРЖДЕНО владельцем (H.7.2.4); реализовано H.7.2.5 | `risk_gate/verdict.py:147-190` |
| PERMITTED ≠ приказ | вердикт не создаёт позицию/ордер | [ФАКТ] | `verdict.py` docstring; ARCHITECTURE_H7_2 §1 |
| F-1 | строгое равенство context↔signal якорей | [ФАКТ] | `DATA_CONTRACTS_H7_2.md` §F-1 |
| Идемпотентность risk-слоя | повтор signal_sha256 с финальным вердиктом → RiskGateStateError | [ФАКТ] | `risk_gate/gate.py:294-310` |

### 1.3. H.7.3.1 (PD-1…PD-20 — RESOLVED)

| ID | Тема (критичное для H.7.5) | Источник |
|---|---|---|
| PD-2/PD-5/PD-18 | одна позиция/слот; EXIT закрывает всё; ENTRY@OPEN/EXIT@FLAT — диагностики | `H7_3_1_OWNER_DECISIONS.md` §0/§1 |
| PD-3/PD-4 | направление/количество — только явная owner-политика | там же |
| PD-6/PD-7/PD-8 | DIRECT + обязательный ExecutionPrice (OWNER_EXPLICIT); без округления; fees PER_TRANSITION_AMOUNT | там же; `EXECUTION_PRICE_PROVENANCE_CONTRACT.md` |
| PD-11/PD-13 | RESET_CLEARING без цены/комиссии; in-memory+replay, UNRECOVERED до recover() | там же |
| PD-15/PD-17 | missing-data отказы без fallback; два реестра идемпотентности | там же |
| PD-19/PD-20 | собственные хеши слоёв; advance-only протокол, watermark'ы | там же; `EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md` |

### 1.4. H.7.4 (OD-1…OD-16 + границы)

| ID | Тема (критичное для H.7.5) | Статус | Источник |
|---|---|---|---|
| OD-13=B | v1-сводки — только audit_summary | направление утверждено корректировкой PHASE 1.1 №2 | `OWNER_DECISION_MATRIX.md` (H7.4) §1 |
| OD-15 | ledger_operation_id — идемпотентность LEDGER-операций | PROPOSED (H7.4 PHASE 1.1) | там же |
| Граница EXECUTION | слой зарезервирован; v1 observe("EXECUTION")→AuditInputError; активация = расширение enabled_layers владельцем + per-kind таблица (order_sha256/fill_sha256) | [ФАКТ] | `DATA_CONTRACTS_H7_4.md` §7/§8; `DOWNSTREAM_INTEGRATION.md` §4; `AUDIT_RECORD_MODEL.md` §5 |
| Требование к журналу H.7.5 | per-record record_sha256 + digest()/digest_for() как условие приёмки источника | [ФАКТ — зафиксировано в H7.4] | `DOWNSTREAM_INTEGRATION.md` §4 п.2 |
| Открытый вопрос №8 (H7.4 §3) | требования per-record identity к журналу EXECUTION | ОТКРЫТ (для будущей фазы H7.4) | там же §3 |

## 2. Предложения H.7.5 (ED-1…ED-20 — PROPOSED)

| ID | Вопрос | Рекомендация | Последствия при принятии | Риск при отклонении | Зависимости |
|---|---|---|---|---|---|
| ED-1 | Компоновка `virtual_execution/` (model/dictionaries/journal/engine/errors) | как в ARCHITECTURE §3 | зеркальные прецеденты VPM/Ledger; тестируемость | минимальный | V-11 имя пакета [ФАКТ] |
| ED-2 | Значения side: ORDER_SIDE_VALUES={BUY, SELL} + детерминированный маппинг (ENTRY LONG→BUY; ENTRY SHORT→SELL; EXIT LONG→SELL; EXIT SHORT→BUY) | принять | конкретизация DC-8 «side (закрытый набор)» — значения ратифицируются впервые | альтернативные словари возможны до реализации; после — переименование = смена identity | DC-8; PD-3 |
| ED-3 | Автомат: PENDING→FILLED→APPLIED / PENDING→CANCELLED; без FILLED→CANCELLED; fill-level VOIDED для окон сбоев | принять (как предложено заданием §6.2) | fail-closed заморозка FILLED-ордеров в аномальных окнах (LIFECYCLE §1.3) | добавление FILLED→CANCELLED ослабляет семантику обязательства | §6.2 задания |
| ED-4 | Идемпотентность: content-dedup (тот же order_sha256 → no-op) + конфликт ключа (ExecutionStateError) | принять | зеркала OD-4/PD-17 [ФАКТ] | шум журнала при B-варианте | PD-17 |
| ED-5 | Кардинальность v1 + ≤1 outstanding-ордер на (rid, instrument_id); решение при outstanding → order_not_created(OUTSTANDING_ORDER_EXISTS) | принять | сериализация филлов; предотвращение двойного apply; расхождение с DIRECT при отменённом филле — честно задокументировано (ARCHITECTURE §12) | второй outstanding-ордер ведёт к fail-closed блокировкам на fill-фазе | PD-2/PD-5/PD-17 |
| ED-6 | Элигибильность цены v1: ELIGIBLE_PRICE_EVENT_KINDS={BAR_CLOSED}; определение допустимого бара (P §2.2 п.1-5); не-accepted события — skip (не cancel) | принять | опора на [ФАКТ] словарь H.3; тики — вне v1 | альтернатива cancel-on-unaccepted — владелец | H.3 events; PD-6 |
| ED-7 | NEXT_BAR_OPEN: price=bar.open; price_source_policy=LATER_EVENT; price_time=event_time события T (EVENT_TIME_PROVIDED) | принять (альтернатива price_time=None+ABSENT_DECLARED) | согласовано с LATER_EVENT [ФАКТ контракт §3.4]; конфликтов с принятыми контрактами НЕ обнаружено | выбор price_time влияет на provenance-форму (identity различается) | PD-6/PD-7 |
| ED-8 | Отказ цены допустимого бара → ORDER_CANCELLED (без fallback, без skip к следующему бару; in-bar retry — политика владельца) | принять | строго PD-15-направление; различие с DIRECT-retry задокументировано (P §4) | ретрай-семантика потребовала бы нового состояния ордера | PD-6/PD-15; §6.5 задания |
| ED-9 | Количество: ENTRY=policy.quantity_for(); EXIT=position_view().remaining_qty; quantity_basis={POLICY_FIXED_VALUE, POLICY_MAPPING, EXIT_REMAINING_POSITION}; запись-доказательство | принять | конкретизация DC-8 quantity_basis; VPM остаётся авторитетом (INV-9) | DC-8-поле остаётся неоконченным без ратификации | PD-4/PD-5 |
| ED-10 | Протокол двух журналов glue-исполняемый (fill_created → vpm.apply → fill_applied); append-before-state; верификация якорей | принять | glue-прецеденты PD-20/C-1…C-10 [ФАКТ]; VPM не меняется | H.7.5-драйвер apply связал бы слои сильнее (отклонено в архитектуре) | PD-20; N-12 |
| ED-11 | Recovery: UNRECOVERED→recover(свой EJ)→RECOVERY_ACK; кросс-журнальный гейт EXG-1…EXG-6; K1-правило по умолчанию fail-closed | принять | PD-13-зеркало; «никаких притворных восстановлений» | альтернатива auto-void — владелец | PD-13; §6.8 задания |
| ED-12 | RESET-порядок: отмены ДО vpm.on_reset; RESET_CANCELLED; fill_voided для K-окон; verify после | принять | DC-8 RESET-правило [ФАКТ]; инвариант INV-10 | нарушение порядка = применение старо-эпохального филла (запрещено §6.9 задания) | DC-8; PD-11 |
| ED-13 | ExecutionJournal: композиция-зеркало PositionJournal; 11 kind'ов (≥6 обязательных §6.7); API JournalDigestSource+verify_* | принять | выполняет [ФАКТ]-требование H7.4 DOWNSTREAM §4 п.2 заранее | иначе источник не будет принят будущей фазой H7.4 | OD-8(H7.4 §3 №8) |
| ED-14 | H.7.5 не пишет в H.7.4; активация EXECUTION — отдельная будущая фаза H7.4 (enabled_layers + per-kind таблица order/fill-якорей) | принять | ядро Ledger не меняется [ФАКТ] | досрочная активация = изменение принятых контрактов H7.4 (запрещено) | DC-9; OD-§3 №8 |
| ED-15 | FILL-конвейер (E §3): fill-фаза до advance; PD-20 не расшатывается; RiskContext post-fill | принять | INV-4; F-1 сохранён | нарушение = PREFIX_NOT_CONFIRMED [ФАКТ] | PD-20 |
| ED-16 | H5 singleton-run — ТОЛЬКО как гипотеза с TOBL-H5-1…6; обязательное использование публичного merge; api-RESET на границах батчей | принять как условие реализации | честная фиксация гипотезы (§6.6 задания) | старт без TOBL = недоказанная семантика | §5.7 E-документа |
| ED-17 | Приостановка H.6: филлы уже созданных ордеров ПРОДОЛЖАЮТ; новых ордеров нет (структурно) | рекомендация (требует ратификации) | DC-3 не нарушается (действия по ордеру ≠ по решению) | альтернатива freeze → отложенная массовая отмена после RESET | DC-3; P-24 |
| ED-18 | Наблюдаемость отказа: glue направляет КАЖДЫЙ allowed-вердикт в движок; execution_enabled=False → order_not_created(EXECUTION_NOT_PERMITTED) audit-only | принять | N-12 fail-closed наблюдаем (§6.1 задания) | замалчивание glue = невидимый отказ | N-12 |
| ED-19 | Импорт-белый список: из virtual_position — только {ExecutionPrice, MarketDataView, PositionOperationPolicy, validate_execution_price_causality, execution_price_sha256_of}; НЕ manager | принять | type-следование принятому шву (BOUNDARIES §1.2) | дубль-тип цены = рассинхрон контрактов | N-11 |
| ED-20 | Pre-flight полный (LIFECYCLE §6) ДО fill_created; VPM-отказ после pre-flight = протокольное нарушение → fail-closed | принять | машина ордера сохраняется без FILLED→CANCELLED | «оптимистичный» филл потребовал бы нового перехода | PD-17; §6.2 задания |

## 3. Неразрешённые и блокирующие позиции (UNRESOLVED / BLOCKED)

| # | Позиция | Статус | Кто решает / когда |
|---|---|---|---|
| U-1 | Ратификация ED-1…ED-20 (РОВНО этот список — prerequisite ТЗ реализации H.7.5) | UNRESOLVED | владелец, до ТЗ реализации |
| U-2 | TOBL-H5-1…6 (эквивалентность singleton-run) — гипотеза НЕ доказана | UNRESOLVED → при провале БЛОКИРУЕТ реализацию (BLOCKED) | доказывается интеграционными тестами группы E-T11 до старта остальных групп |
| U-3 | price_time-вариант (ED-7: EVENT_TIME_PROVIDED vs ABSENT_DECLARED) | UNRESOLVED | владелец |
| U-4 | skip-vs-cancel для не-accepted допустимого бара (ED-6 альтернатива) | UNRESOLVED | владелец |
| U-5 | in-bar provider retry (ED-8) | UNRESOLVED (операционная политика) | владелец |
| U-6 | Политика приостановки ED-17 | UNRESOLVED | владелец |
| U-7 | Источник и форма конфигурации прогона (где живёт execution_enabled в run-config владельца) | UNRESOLVED (владельческая run-config вне контрактов пакета) | владелец |
| U-8 | Активация слоя EXECUTION H7.4 (перечень EXECUTION-якорей per-kind таблицы) | UNRESOLVED — будущая ОТДЕЛЬНАЯ фаза H7.4 (наследованный открытый вопрос №8 H7.4 §3) | владелец после приёмки H.7.5 |
| U-9 | Мульти-слотовость (слот-селектор view) | UNRESOLVED — вне v1 [ФАКТ] | владелец |
| U-10 | Экспирация/тайм-аут pending-ордеров (нет wall-clock домена) | UNRESOLVED — вне v1 | владелец |
| B-1 | Изменение принятых пакетов/контрактов под нужды H.7.5 | BLOCKED постоянно (§4 задания) | не запрашивается; все потребности закрыты glue/composition |

**Явное отсутствие выдуманных ратификаций:** ни один ED не помечен
approved/accepted; ссылки на [ФАКТ] — только на фактически принятые
документы базлайна `b111f384…`.
