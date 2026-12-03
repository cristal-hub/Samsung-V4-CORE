# SAMSUNG V4 — STAGE H.7.3.1
# OWNER_DECISION_MATRIX — МАТРИЦА РЕШЕНИЙ ВЛАДЕЛЬЦА (PD-1…PD-20) — RESOLVED

**Дата:** 2026-12-02 (редакция H.7.3.1 — Architecture Decision
Resolution & Consistency Finalization; DOCUMENTATION ONLY).
**База:** `1237f7e62176250809e82dee9fe887dfb92bdfdd`.
**Правила:** решения владельца PD-1…PD-20 ПОЛУЧЕНЫ стадией H.7.3.1
как обязательные и внедрены во все документы пакета; все статусы —
**RESOLVED**; формулировки решений — verbatim-суть задания владельца
H.7.3.1 (полный протокол внедрения — `H7_3_1_OWNER_DECISIONS.md`).
Открытые решения V-1…V-7/V-10 (H.6.2) закрыты в части H.7.3
соответствующими PD; формальное снятие V-x — в реестре владельца
(документы принятых стадий не изменяются).

---

## 1. Сводная матрица RESOLVED

| ID | Вопрос | Решение владельца (RESOLVED) | Внедрение | Статус |
|---|---|---|---|---|
| PD-1 | Position identity: схема идентичности | Детерминированная идентичность: runtime_instance_id + stream_epoch + последовательность создания + канонический SHA-256; без UUID/системного времени/случайных счётчиков; RESET-устойчивость (позиция после RESET не получает идентичность предыдущей) | position_id = canonical_sha256({rid, run, instrument, definition_sha256, profile_hash, epoch, seq}); терминальность + эпоха в payload | RESOLVED |
| PD-2 | Одна/несколько активных позиций; ENTRY при открытой | v1: только одна активная на slot; ENTRY@OPEN — не увеличивает, не создаёт вторую, не меняет среднюю цену; диагностическое событие ENTRY_IGNORED_POSITION_OPEN; без пирамидинга/усреднения; состояние не меняется | open_position_policy=ENTRY_IGNORED_POSITION_OPEN; словарь kinds | RESOLVED |
| PD-3 | Направление позиции | Только явный OWNER_MAPPING {LONG, SHORT} по runtime/instrument/config scope; автопредположение LONG и вывод из типа сигнала запрещены; отсутствие/противоречивость/невалидность mapping → позиция не открывается | direction_policy (OWNER_MAPPING; LONG_ONLY удалён); DIRECTION_UNAVAILABLE-диагностика | RESOLVED |
| PD-4 | Количество позиции | Только явная конфигурация: фиксированное значение или owner mapping; скрытые sizing-алгоритмы запрещены (объём свечи, баланс, % капитала, риск на сделку, ATR, волатильность, размер стопа, расчётные показатели); положительное, конечное, валидируемое | quantity_policy + FORBIDDEN_QUANTITY_SOURCES | RESOLVED |
| PD-5 | Частичное закрытие | v1: НЕ поддерживается; EXIT закрывает всю активную позицию; без DECREASED/частичного выхода/исполнения/распределения количества; неподдерживаемая операция — явное отклонение | kinds без INCREASED/DECREASED (UNSUPPORTED_IN_V1); UNSUPPORTED_OPERATION + reasons | RESOLVED |
| PD-6 | Execution price model | DIRECT + обязательная явно подтверждённая execution price (OWNER_EXPLICIT) от доверенного orchestration/execution-price provider (валидированный объект: цена, basis, source, timestamp/явное отсутствие, epoch, state version, связь с сигналом, причинная последовательность); VPM не выбирает цену; fallback запрещены (last known, previous/current candle close, произвольная из view, ноль, предыдущая операция); look-ahead контроль; без pending orders/fill engine; next-bar-open/tick — provider/H7.5 | ExecutionPrice (VP-5); FORBIDDEN_PRICE_FALLBACKS; причинная валидация; EXECUTION_PRICE_PROVENANCE_CONTRACT.md | RESOLVED |
| PD-7 | Price rounding | Автоматическое округление запрещено; ROUNDING_POLICY=NONE; несоответствие точности/tick size → отклонение либо явная нормализация доверенным upstream с отражением в provenance; VPM незаметно цену не меняет | precision_policy (NONE; проверка без округления); PRICE_PRECISION_MISMATCH; normalization-provenance | RESOLVED |
| PD-8 | Комиссия и проскальзывание | Комиссия явная на уровне перехода; PER_TRANSITION_AMOUNT; явный 0 допустим; отсутствующее значение ≠ 0 при требовании явности; slippage сам не моделируется (только provenance отражение); без скрытых ставок/тарифов/автомоделей | fees_policy (обязательные entry/exit суммы; None→ConfigError); slippage-поле provenance | RESOLVED |
| PD-9 | Unrealized PnL | Только диагностическое значение/snapshot; НЕ новая группа Risk Gate; НЕ расширение H.7.2.3 schema; не для автоматических решений; missing/stale mark → явный unavailable/indeterminate, не ноль | PortfolioView.unrealized_pnl (None+причина); вне RISK_CONTEXT_SECTIONS | RESOLVED |
| PD-10 | Exposure scope | На основе mark price; scope = один runtime_instance_id; total_exposure — совокупность внутри инстанса (не глобальный счёт/приложение); мульти-инструмент — только в пределах инстанса и при совместимых единицах; кросс-инстанс — не реализуется (отдельная будущая задача); FLAT ⇒ 0 при подтверждённых данных; missing ≠ 0 | valuation_policy (MARK_PRICE/RUNTIME_INSTANCE/ZERO_WHEN_CONFIRMED); UNITS_INCOMPATIBLE | RESOLVED |
| PD-11 | RESET при открытой позиции | Без фиктивного закрытия: позиция → состояние очистки/сброса по lifecycle; без искусственной цены/фиктивной комиссии/вымышленного realized PnL; pnl_unresolved=true; диагностическая информация о незавершённой позиции сохраняется; не обычная закрытая сделка; вне win/loss статистики; согласовано с period PnL/streak/RiskContext | RESET_CLEARING → статус CLEARED; price/fees/delta=None; pre-reset снимок в payload; вне streak/period_pnl | RESOLVED |
| PD-12 | Units and currency | Арифметика unitless; единицы/валюта явно определены в policy/config scope; автоконвертация запрещена; суммирование несовместимых валют/единиц запрещено (агрегат недоступен/indeterminate либо отклонение); без новых полей в принятых upstream-контрактах (units-метаданные — в policy/adapter contract) | units_policy {quantity_unit, price_currency, value_unit}; UNITS_INCOMPATIBLE | RESOLVED |
| PD-13 | Persistence | v1: in-memory state + append-only journals + детерминированное восстановление через replay; snapshot restoration — H.7.6; при перезапуске нельзя притворяться, что состояние сохранилось; до полного корректного replay — fail-closed | recover(); статус UNRECOVERED до завершения; position_recovery_completed | RESOLVED |
| PD-14 | Period PnL and loss streak | Период = stream_epoch; RESET разделяет эпохи, PnL не смешиваются; streak: +1 только после полного закрытия с realized<0; положительный — сброс по явному правилу; нулевой — не увеличивает и не сбрасывает; RESET_CLEARING — не обычный торговый результат, вне streak; история — в append-only journal; без wall-clock (если не предусмотрен отдельным контрактом) | period_policy (STREAM_EPOCH; LOSS/WIN/BREAKEVEN/RESET_CLEARING-правила) | RESOLVED |
| PD-15 | Missing/stale data | Отсутствие/устаревание обязательной цены/данных → переход отклоняется; fallback к нулю/последней известной/авто-восстановление/молчаливое принятие неполного view запрещены; причина диагностируема | POSITION_DATA_UNAVAILABLE-словарь (9 причин); EXECUTION_PRICE_REJECTED | RESOLVED |
| PD-16 | RiskContext adapter ownership | RiskContext формирует внешний glue/orchestration adapter; VPM — состояние позиций, переходы, учёт, snapshots, read-only views; VPM не владеет построением RiskContext; Risk Gate остаётся независимым проверяющим | RCP §1 (таблица ролей); адаптер — glue | RESOLVED |
| PD-17 | Idempotency | Чёткое разделение state-changing и diagnostic/no-op исходов; повтор state-changing не меняет состояние повторно (PositionStateError — согласованно с контрактом); ENTRY_IGNORED… не занимает state-slot; диагностические события — собственная защита от дублирования (детерминированный diagnostic dedup key); реестры не смешивать; ошибочная операция не занимает успешный slot; все проверки до мутации и записи успешного перехода | Два реестра: state-registry (rid, epoch, decision) + diag dedup (rid, epoch, decision, kind); стражи 0–9 до мутаций | RESOLVED |
| PD-18 | EXIT association | EXIT относится к единственной активной позиции slot; без дополнительного position_id в DC-5 (контракт не меняется); EXIT при отсутствии позиции — без создания позиции/фиктивной сделки, диагностический no-op/rejection по lifecycle policy | slot-связь (PD-2 гарантирует единственность); EXIT_IGNORED_NO_POSITION | RESOLVED |
| PD-19 | Hash and audit model | Собственные детерминированные hashes + append-only journal; без конкурирующих глобальных audit hash chains (единая — будущий Ledger stage); ancestry transition→verdict→signal→decision с чётким scope/составом полей каждого хеша; processing timestamp вне identity | transition_sha256/record_sha256/execution_price_sha256; плоские хеши + digest; PD-19-составы | RESOLVED |
| PD-20 | Event ordering and freshness | Строгая per-event advancement model; VPM не предполагает обработку всех предыдущих событий; glue обязан явный последовательный протокол; H7.2.3 F-1 (строгое равенство epoch/state_version) НЕ ослабляется; нельзя присваивать контексту state_version сигнала без фактического соответствия состояния; шаги 1–8 (сигнал → подтверждение префикса → контекст → вердикт → применение → watermark); gap/out-of-order/epoch mismatch/duplicate/incomplete replay/watermark-несогласованность → без ложного подтверждения свежести, контекст недоступен/INDETERMINATE, fail-closed, причина в диагностику | EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md (advance/confirm; два watermark'а; сплошной префикс; failure cases F-1…F-8) | RESOLVED |

## 2. Статус реализации решений

Все 20 решений внедрены в архитектуру H.7.3.1 (карта «решение →
документы» — `H7_3_1_OWNER_DECISIONS.md` §1). Ни одно решение не
осталось без архитектурного воплощения; противоречия между
матрицей и остальными документами устранены (проверка —
ARCHITECTURE_REVIEW_REPORT §4).

## 3. Связь с V-1…V-12 (H.6.2)

| V-x | Закрыто решением | Статус |
|---|---|---|
| V-1 | PD-1 | закрыто в части H.7.3 |
| V-2 | PD-4 | закрыто в части H.7.3 |
| V-3 | PD-6 | закрыто в части H.7.3 |
| V-4 | PD-8 | закрыто в части H.7.3 |
| V-6 | PD-2/PD-5/PD-15/PD-17 | закрыто в части H.7.3 |
| V-7 | PD-13 | закрыто в части H.7.3 (H.7.6 — будущее) |
| V-10 | PD-10 | подтверждено отложенным (кросс-инстанс — будущая задача) |
| V-5/V-8/V-9/V-11/V-12 | не переоткрывались; действуют принятые значения [ФАКТ] | — |

## 4. Оставшиеся ограничения v1 (осознанные; не решения, а границы)

Кросс-инстансный портфель; partial close/пирамидинг; pending
orders/fill engine; slippage-моделирование; snapshot restoration;
unrealized в Risk Gate schema; конвертация валют; глобальная audit
chain в VPM; wall-clock периоды. Реализация `virtual_position/` —
следующая стадия (DOCUMENTATION ONLY в H.7.3.x).
