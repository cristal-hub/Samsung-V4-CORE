# SAMSUNG V4 — STAGE H.7.3.1
# H7_3_1_OWNER_DECISIONS — РАЗРЕШЕНИЕ PD-1…PD-20 (RESOLVED) И КАРТА ВНЕДРЕНИЯ

**Дата:** 2026-12-02 (стадия H.7.3.1 — Architecture Decision Resolution &
Consistency Finalization; DOCUMENTATION ONLY / ARCHITECTURE ONLY —
только документы; ноль кода, ноль тестов).
**База:** коммит `1237f7e62176250809e82dee9fe887dfb92bdfdd`
(= H.7.2.3 `b5463a92` + ровно 20 файлов H.7.3.0; проверено: других
изменений в дереве нет).

> **АННОТАЦИЯ H.7.3.2 (Critical Architecture Corrections):** данный
> документ — ИСТОРИЧЕСКИЙ протокол разрешения H.7.3.1; формулировки
> решений PD-1…PD-20 сохраняют силу. Редакция H.7.3.2 устранила три
> блокирующих противоречия РЕАЛИЗАЦИИ (не пересматривая решения):
> (№1) watermark после RESET — baseline-модель
> (EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md §1, редакция H.7.3.2);
> (№2) циклическая зависимость ExecutionPrice — причинность по якорям
> сигнала + price_source_policy (EXECUTION_PRICE_PROVENANCE_CONTRACT.md
> §3, редакция H.7.3.2); (№3) entry fee в realized/period_pnl —
> accrued-модель (ACCOUNTING_AND_PNL_MODEL.md §2, редакция H.7.3.2).
> Актуальные редакции документов имеют приоритет над текстом H.7.3.1
> в этом файле там, где он описывает механику трёх блокеров. Полный
> протокол коррекции — `H7_3_2_CORRECTION_REPORT.md`; соответствие
> решений — `H7_3_2_OWNER_DECISION_RESOLUTION.md`.

**Статус:** все решения PD-1…PD-20 — **RESOLVED** (решения владельца
получены стадией H.7.3.1 как обязательные и внедрены во все документы
пакета). Настоящий документ — протокол разрешения: для каждого PD
зафиксированы решение, архитектурное внедрение (в каких документах и
каких структурах) и закрытые последствия. Рекомендации H.7.3.0,
НЕ подтверждённые владельцем, заменены решениями владельца и
пометкой v1 (H.7.3.0-recommendation) в тексте.

**Принцип H.7.3.1 (задание §1):** никаких скрытых решений, неявных
fallback-механизмов, автоматических предположений о цене, направлении,
количестве или свежести данных. Недостаток данных → явный отказ
(fail-closed) с диагностируемой причиной.

---

## 0. Сводная таблица RESOLVED

| PD | Тема | Решение (вердикт владельца) | Ключевое внедрение |
|---|---|---|---|
| PD-1 | Position identity | rid+epoch+seq+canonical_sha256; RESET-устойчивость | `DATA_CONTRACTS_H7_3.md` §3 (position_id формула) |
| PD-2 | Одна активная позиция; ENTRY@OPEN | 1 активная на slot; ENTRY@OPEN → диагностическое `ENTRY_IGNORED_POSITION_OPEN`, состояние не меняется | словарь §4.1; `POSITION_LIFECYCLE_MODEL.md` §2 |
| PD-3 | Направление | только явный OWNER_MAPPING {LONG, SHORT}; нет mapping → нет позиции | `policy.direction_policy` (OWNER_MAPPING обязателен) |
| PD-4 | Количество | только явная конфигурация: фиксированное значение или owner mapping; positive/finite | `policy.quantity_policy` |
| PD-5 | Частичное закрытие | v1: НЕ поддерживается; EXIT закрывает всю позицию; неподдерживаемые операции явно отклоняются | `DECREASED` → UNSUPPORTED_IN_V1 |
| PD-6 | Execution price | DIRECT + обязательный явно подтверждённый ExecutionPrice (OWNER_EXPLICIT provenance); никаких авто-выборов/fallback; look-ahead контроль | `EXECUTION_PRICE_PROVENANCE_CONTRACT.md` (новый) |
| PD-7 | Округление цены | ROUNDING_POLICY = NONE; отклонение либо явная нормализация доверенным upstream с отражением в provenance | §5 provenance-контракт; `precision_policy` |
| PD-8 | Комиссия/проскальзывание | PER_TRANSITION_AMOUNT, явный 0 допустим; отсутствие ≠ 0 при требовании явности; slippage не моделируется (только provenance-отражение) | `fees_policy` (единый режим) |
| PD-9 | Unrealized PnL | только диагностический snapshot; НЕ расширять Risk Gate schema; missing mark → явный unavailable | `PortfolioView.unrealized_pnl` + completeness |
| PD-10 | Exposure | mark-based; scope = один runtime_instance_id; FLAT⇒0 только при подтверждённых данных; кросс-инстанс НЕ реализуется | `RISK_CONTEXT_DATA_PROVIDER.md` §3 |
| PD-11 | RESET при открытой позиции | без фиктивного закрытия: RESET_CLEARING без цены/комиссии/PnL; pnl_unresolved=true; вне win/loss статистики; согласован с period PnL/streak/RiskContext | `POSITION_LIFECYCLE_MODEL.md` §7; `ACCOUNTING` §5 |
| PD-12 | Единицы/валюта | unitless-арифметика + явные units/currency в policy scope; без конвертации; несовместимые единицы → недоступно/отказ | `policy.units_policy` (новый блок) |
| PD-13 | Персистентность | v1: in-memory + append-only journals + replay-восстановление; snapshot restoration — H.7.6; до полного replay — fail-closed | `IDEMPOTENCY_REPLAY_AND_RESET.md` §4 |
| PD-14 | Period PnL / streak | период = stream_epoch; streak: только полные закрытия с realized<0 (+1), >0 (сброс), ==0 (без изменения); RESET_CLEARING вне статистики | `ACCOUNTING` §4; словарь исходов |
| PD-15 | Missing/stale data | переход отклоняется; fallback запрещены (ноль/last-known/авто-восстановление); причина диагностируема | `POSITION_DATA_UNAVAILABLE` (расширенный словарь причин) |
| PD-16 | RiskContext adapter | внешний glue-адаптер; VPM — состояние/переходы/учёт/snapshots/read-only views | `RISK_CONTEXT_DATA_PROVIDER.md` §1 |
| PD-17 | Идемпотентность | два реестра: state-changing (apply-once) и diagnostic dedup; ENTRY_IGNORED… не занимает state-slot; проверки до мутации | `IDEMPOTENCY_REPLAY_AND_RESET.md` §1-§3 |
| PD-18 | EXIT association | EXIT → единственная активная позиция slot; DC-5 не меняется; EXIT@FLAT → диагностический no-op | `POSITION_LIFECYCLE_MODEL.md` §2 |
| PD-19 | Hash/audit | собственные детерминированные hashes + append-only journal; БЕЗ глобальной цепочки (Ledger — будущая); ancestry transition→verdict→signal→decision; processing_ts вне identity | `AUDIT_AND_EVENT_MODEL.md` §3, §6 |
| PD-20 | Event ordering/freshness | строгая per-event advancement model; glue обязан явный последовательный протокол; F-1 (H7.2.3) НЕ ослабляется; watermark подтверждается только после применения перехода | `EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md` (новый) |

## 1. Детальные протоколы разрешения

### PD-1 — Position identity [RESOLVED]

Решение: детерминированная идентичность из `runtime_instance_id`,
`stream_epoch`, последовательности создания позиции (`position_seq`)
и канонического SHA-256. Запрещены случайные UUID, системное время,
случайные счётчики. Требование RESET-устойчивости: позиция после
RESET не может получить идентичность предыдущей.

Внедрение: `position_id = canonical_sha256({runtime_instance_id,
execution_run_id, instrument_id, definition_sha256, profile_hash,
stream_epoch, position_seq})`. RESET-устойчивость обеспечена тремя
механизмами: (а) `stream_epoch` входит в payload идентичности —
эпохи различаются структурно; (б) `position_seq` монотонен внутри
(rid, stream_epoch) и перезапускается с 1 в новой эпохе, но пары
(rid, epoch) различают вхождения без ambiguity; (в) словарь
`position_id` никогда не переиспользуется: терминальное CLOSED
вхождение не может быть открыто повторно (новое вхождение — новый
seq → новый position_id). Формула дополняет slot-ключ (зеркало H.3
[ФАКТ manager.py:194-195]) идентичностью вхождения. Отличие от
H.7.3.0: `runtime_instance_id` ВКЛЮЧЁН в payload явно (решение
владельца называет его первым компонентом); H.7.3.0 предлагала
опосредованное включение через position_key.

### PD-2 — Одна активная позиция; ENTRY при открытой [RESOLVED]

Решение: v1 — только одна активная позиция на slot. ENTRY при
открытой позиции: не увеличивает, не создаёт вторую позицию, не
меняет среднюю цену; фиксируется как диагностическое событие
`ENTRY_IGNORED_POSITION_OPEN`. Пирамидинг/усреднение не
реализуются. Событие не меняет состояние.

Внедрение: `transition_kind` словарь v1: `OPENED`, `CLOSED`,
`RESET_CLEARING` (state-changing) + `ENTRY_IGNORED_POSITION_OPEN`,
`EXIT_IGNORED_NO_POSITION`, `EXECUTION_PRICE_REJECTED`,
`UNSUPPORTED_OPERATION` (диагностические). H7.3.0-имена
`REJECTED_ENTRY_OPEN_POSITION`/`REJECTED_SIGNAL_WITHOUT_POSITION`
переименованы в соответствии с решением владельца (точное имя из
решения PD-2). `INCREASED`/`DECREASED` исключены из v1-словаря и
объявлены UNSUPPORTED_IN_V1 (PD-5): передача downstream-компонентом
неподдерживаемой операции → `UNSUPPORTED_OPERATION` (диагностическое
отклонение) либо `PositionInputError` при структурной невалидности.
Дополнительная защита: повторная подача ENTRY-решения, уже
проигнорированного как ENTRY_IGNORED_POSITION_OPEN, НЕ создаёт
новую журнальную строку (diagnostic dedup, PD-17).

### PD-3 — Направление [RESOLVED]

Решение: только явный OWNER_MAPPING {LONG, SHORT}, привязанный к
runtime/instrument/config scope. Автопредположение LONG или вывод
направления из типа сигнала запрещены. Отсутствие/противоречивость/
невалидность mapping → позиция не открывается.

Внедрение: `policy.direction_policy = {mode: OWNER_MAPPING,
mappings: {(scope-key) → LONG | SHORT}, direction_policy_version}`.
Scope-key = (runtime_instance_id, instrument_id, definition_sha256,
profile_hash) — полный slot-scope. Валидация при конструировании
политики: непустые mappings, значения из закрытого словаря, уникальность
scope-ключей; противоречивый mapping (несколько значений на один
scope) → `PositionConfigError`. На apply: отсутствие значения для
scope → `POSITION_DATA_UNAVAILABLE / DIRECTION_UNAVAILABLE`
(диагностическое отклонение, состояние не меняется, позиция не
открывается — точно по решению). LONG_ONLY-режим H7.3.0 удалён как
невалидированный автопуть (решение владельца запрещает «автоматически
предполагать LONG»; допустим только явный mapping на LONG).

### PD-4 — Количество [RESOLVED]

Решение: только явная конфигурация — фиксированное значение или
явный owner mapping. Запрещены скрытые sizing-алгоритмы: объём
свечи, баланс, процент капитала, риск на сделку, ATR, волатильность,
размер стопа, другие расчётные показатели. Количество положительное,
конечное, валидируемое.

Внедрение: `policy.quantity_policy = {mode: OWNER_FIXED_VALUE |
OWNER_MAPPING, fixed_value | mappings, quantity_policy_version}`.
Валидация: конечное float > 0, bool запрещён (NaN/±Infinity
запрещены конвенциями [ФАКТ]); при mode=OWNER_FIXED_VALUE значение
обязательно; при OWNER_MAPPING — полнота scope-ключей как PD-3.
Запрещённые источники перечислены в политике как закрытый
`FORBIDDEN_QUANTITY_SOURCES` (документируемый запрет: candle volume,
balance, capital percent, risk-per-trade, ATR, volatility, stop
size, любые расчётные показатели) — реализация обязана не содержать
ни одного из них (AST/тест-группы ROADMAP F). Недоступность значения
→ `POSITION_DATA_UNAVAILABLE / QUANTITY_UNAVAILABLE` (PD-15).

### PD-5 — Частичное закрытие [RESOLVED]

Решение: v1 не поддерживается. EXIT закрывает всю активную позицию.
Не создавать DECREASED/частичный выход/частичное исполнение/
распределение количества. Неподдерживаемая операция от downstream —
явное отклонение.

Внедрение: (а) словарь transition_kind v1 без DECREASED/INCREASED;
(б) новые журнальные правила: если вход содержит маркер частичной
операции (future-контракт H.7.5 или ошибка glue) →
`UNSUPPORTED_OPERATION` (диагностическое отклонение с reason из
словаря: `PARTIAL_CLOSE_UNSUPPORTED`, `PARTIAL_EXECUTION_UNSUPPORTED`,
`QUANTITY_DISTRIBUTION_UNSUPPORTED`, `INCREASE_UNSUPPORTED`);
(в) accounting v1: формулы без partial-ветвей (§2 ACCOUNTING);
(г) инвариант закрытия упрощён: CLOSED ⇒ remaining_qty == 0 и
realized_pnl == результат полного цикла (без Σ-частичных членов).
DC-7 H.6.2 словарь-заготовка (INCREASED/DECREASED) детализируется
владельцем в этой редакции как UNSUPPORTED_IN_V1 — расширение
будущей версии останется аддитивным (закрытые словари расширяются
только решением владельца).

### PD-6 — Execution price model [RESOLVED]

Решение: модель DIRECT с обязательной передачей явно подтверждённой
execution price. Источник — OWNER_EXPLICIT: не произвольное число от
вызывающего кода, а валидированный объект цены от доверенного
orchestration/execution-price provider. Объект содержит минимум:
цену; price basis; source; timestamp (или явное отсутствие, если
контракт допускает); stream epoch; state version; связь с исходным
сигналом; информацию для проверки причинной последовательности.
VPM не выбирает цену сам («последняя доступная» запрещена). Запрещены
fallback: last known price, previous candle close, current candle
close, произвольная цена из MarketDataView, нулевая цена, цена из
предыдущей операции. Цена отсутствует/устарела/чужая эпоха/
недопустимая последовательность/невалидна → переход отклоняется.
Look-ahead bias: нельзя автоматически использовать close свечи,
породившей сигнал, если это создаёт использование недоступной в
момент исполнения информации; VPM только потребляет проверенную
цену; next-bar-open/tick-правила — будущий execution-price provider
/H7.5; pending orders/fill engine в H.7.3 не создаются.

Внедрение: новый контракт `ExecutionPrice` (frozen dataclass) —
`EXECUTION_PRICE_PROVENANCE_CONTRACT.md` (полная спецификация полей,
валидация, четыре типа цен). Ключевые правила: (а) `apply()`
принимает `execution_price: ExecutionPrice` — обязательный аргумент
для state-changing переходов; (б) `MarketDataView` понижен до
диагностического/справочного контекста: VPM НЕ выбирает из него цену
(устраняет H7.3.0-двусмысленность «базис CURRENT_BAR_CLOSE»);
(в) связка обязательна: `execution_price.stream_epoch ==
signal.stream_epoch` И `execution_price.state_version` — в
допустимой причинной последовательности с сигналом (точные правила —
протокол PD-20: цена подтверждает префикс событий до сигнала
включительно, но не «использует» состояние после сигнала —
look-ahead контроль); (г) все запрещённые fallback перечислены как
закрытый словарь `FORBIDDEN_PRICE_FALLBACKS` и отражены в
SAFETY-обзорах; (д) `price_basis=OWNER_EXPLICIT` — единственный
допустимый v1-базис перехода; CURRENT_BAR_CLOSE/LAST_PRICE удалены
из допустимых базисов перехода (остаются справочными типами цен —
см. provenance-контракт).

### PD-7 — Price rounding [RESOLVED]

Решение: автоматическое округление запрещено. ROUNDING_POLICY =
NONE. Цена, не соответствующая допустимой точности/tick size →
отклонение ЛИБО предварительная нормализация доверенным upstream-
компонентом с явным отражением факта. VPM незаметно цену не меняет.

Внедрение: `policy.precision_policy = {rounding: NONE,
tick_size: float>0 | None, price_precision: int | None,
precision_policy_version}`. При tick_size/price_precision заданных:
VPM проверяет соответствие цены ExecutionPrice; несоответствие →
`EXECUTION_PRICE_REJECTED / PRICE_PRECISION_MISMATCH` (переход
отклонён, причина диагностируема). Нормализация upstream — только
вне VPM: если provider нормализовал цену, факт фиксируется в
provenance (`normalization: {applied: true, method, upstream_version}`)
— VPM принимает только уже нормализованную цену и НЕ повторяет
нормализацию. Никакого молчаливого round()/quantize() в VPM.

### PD-8 — Commission and slippage [RESOLVED]

Решение: комиссия задаётся явно на уровне перехода.
PER_TRANSITION_AMOUNT. Явный 0 допустим. Отсутствующее значение не
интерпретируется как 0, если контракт требует явности. Slippage в
H.7.3 сам не моделируется; если цена скорректирована провайдером на
slippage — отражается в price provenance. Никаких скрытых ставок/
тарифов/автомоделей издержек.

Внедрение: `fees_policy = {mode: PER_TRANSITION_AMOUNT,
fee_policy_version}` + в политике — обязательные явные суммы:
`entry_fee_amount: float ≥ 0`, `exit_fee_amount: float ≥ 0` (v1:
переходы только OPENED/CLOSED; RESET_CLEARING — без комиссии по
PD-11). Требование явности: значения обязаны присутствовать в
политике (None запрещён); `None ≠ 0` — отсутствие поля в конфигурации
→ `PositionConfigError` (fail-closed), а не молчаливый 0. На
переходе: `fees_amount` = соответствующая сумма (копируется из
политики; является данными владельца, не расчётом VPM). Slippage:
`ExecutionPrice.slippage` — provenance-поле (provider обязан
пометить скорректированную цену); VPM не применяет и не вычисляет
slippage.

### PD-9 — Unrealized PnL [RESOLVED]

Решение: unrealized PnL — только диагностическое значение/snapshot.
НЕ становится новой группой Risk Gate. НЕ расширяет H7.2.3 schema.
НЕ используется для автоматического изменения позиции/торговых
решений. Отсутствие/устаревание mark → явный unavailable/indeterminate,
не ноль.

Внедрение: `PortfolioView.unrealized_pnl: float | None` —
вычисляется ТОЛЬКО при явно переданном валидном mark (тип
REFERENCE_PRICE — см. provenance-контракт); иначе None с
completeness-причиной {MARK_NOT_PROVIDED | MARK_STALE |
MARK_EPOCH_MISMATCH | NO_OPEN_POSITION}. RISK_CONTEXT_SECTIONS
(H7.2.3) НЕ расширяются [ФАКТ — шесть групп фиксированы]; unrealized
не входит ни в один provided_section. Никакой автоматической связи
unrealized → переходы (VPM не принимает решений).

### PD-10 — Exposure scope [RESOLVED]

Решение: exposure на основе mark price; область — один
runtime_instance_id; total_exposure — совокупность внутри инстанса,
не глобальный счёт/приложение. Мульти-инструментный инстанс —
агрегирование только в пределах инстанса и при совместимых единицах.
Кросс-инстансное агрегирование не реализуется (отдельная будущая
задача). FLAT ⇒ exposure = 0, если состояние подтверждает отсутствие
активной позиции и все данные валидны. Отсутствующие данные нулём
не подменяются.

Внедрение: `instrument_exposure = Σ (remaining_qty × mark ×
direction_sign)` по открытым позициям инстанса — только при
валидном mark на требуемых якорях (PD-20-протокол); иначе None.
`total_exposure` (scope=instance) = Σ instrument_exposure по
инструментам инстанса — вычисляется ТОЛЬКО если все инструменты
имеют валидный mark И совместимые единицы (units_policy, PD-12);
при несовместимости единиц → None + причина UNITS_INCOMPATIBLE
(не ноль). FLAT: `active_positions_count == 0` (подтверждённое
состояние) И валидность состояния (watermark-протокол) ⇒ exposure
= 0 как ИСТИННОЕ значение (не подстановка). Кросс-инстанс —
вне v1 (V-10 остаётся отложенным; PD-10 подтверждает как отдельную
будущую задачу).

### PD-11 — RESET при открытой позиции [RESOLVED]

Решение: RESET не создаёт фиктивного закрытия. Позиция переводится
в состояние очистки/сброса по lifecycle; не создаётся искусственная
цена/комиссия/вымышленный realized PnL; фиксируется
`pnl_unresolved = true`; сохраняется диагностическая информация о
незавершённой позиции. Позиция не считается обычной закрытой
сделкой, не входит в win/loss статистику. Явно определить очистку
активного состояния и сохранение исторического факта unresolved
position. Согласовать с period PnL, loss streak и RiskContext.

Внедрение: `RESET_CLEARING` — state-changing служебный переход:
(а) состояние вхождения → CLEARED (новый терминальный статус — см.
ниже); (б) `pnl_unresolved=true`, `exit_price=None`,
`fees_amount=None` на переходе (никакой цены/комиссии/PnL);
(в) история: запись журнала содержит полный pre-reset снимок
вхождения (remaining_qty, avg_entry_price, opened-якоря,
родословная) — «диагностическая информация о незавершённой
позиции» сохраняется навсегда; (г) статистика: RESET_CLEARING не
входит в streak (PD-14) и не меняет period_pnl (realized не
начисляется); (д) RiskContext после RESET: счётчики новой эпохи
начинаются с нуля (активных позиций нет, exposure=0 при
подтверждённом FLAT, period_pnl=0 новой эпохи, streak=0); (е)
статусная модель v1: `POSITION_STATUS_VALUES = {FLAT, OPEN,
CLOSED, CLEARED}` — CLEARED отличает сброшенную незавершённую
позицию от штатно закрытой CLOSED (требование «не считать обычной
закрытой сделкой»); оба статуса терминальны для вхождения.
Очистка активного состояния: мутабельное состояние экземпляра
(реестры, счётчики, watermark) очищается DC-2(а) [ФАКТ]; append-only
журнал сохраняется DC-2(б) [ФАКТ]; новые ключи — с stream_epoch_after
DC-2(в) [ФАКТ].

### PD-12 — Units and currency [RESOLVED]

Решение: значения unitless на уровне арифметики; единицы и валюта
явно определены в policy/config scope. Автоконвертация запрещена.
Запрещено суммировать несовместимые валюты/единицы. Агрегат с
несовместимыми единицами — недоступен/indeterminate либо операция
отклоняется. Новых полей в принятые upstream-контракты не добавлять;
units-метаданные — в подходящем policy/config/adapter contract.

Внедрение: `policy.units_policy = {quantity_unit: str (непустая),
price_currency: str (непустая), value_unit: str (непустая),
units_policy_version}` — метаданные живут в PositionOperationPolicy
(H7.3-контракт), НЕ в DC-5/DC-6/RiskContext (принятые схемы не
меняются; RiskContext.units объявляет единицы владелец контекста —
прецедент H7.2.3 уже позволяет это через risk_context_version).
Правила: (а) VPM проверяет совместимость единиц позиций при
агрегировании exposure (все позиции инстанса — одна price_currency/
value_unit из политики инстанса; по построению slot-scope они
идентичны, поэтому проверка — контроль целостности конфигурации);
(б) при несовместимости → total_exposure=None + UNITS_INCOMPATIBLE;
(в) никакой конвертации (нет курсов в контрактах [ФАКТ]); (г)
арифметика остаётся float (unitless), единицы — только метки
валидации и отчётности.

### PD-13 — Persistence [RESOLVED]

Решение: v1 — in-memory state, append-only journals,
детерминированное восстановление через replay. Snapshot restoration
— будущая H.7.6. При перезапуске нельзя притворяться, что прежнее
состояние сохранилось, если оно не восстановлено. До полного
корректного replay — fail-closed.

Внедрение: (а) ядро VPM — in-memory + PositionJournal (append-only);
(б) восстановление = детерминированный replay записей журнала
(§4 IDEMPOTENCY_REPLAY_AND_RESET.md): state-changing переходы
применяются в record_index-порядке с перепроверкой хешей и
инвариантов; диагностические записи восстанавливают диагностические
реестры; (в) fail-closed перезапуск: `VirtualPositionManager`
стартует в статусе `UNRECOVERED` — все apply()/advance()-вызовы
возвращают `PositionStateError` до успешного завершения
`recover(journal)`; успешный recovery фиксируется записью
`position_recovery_completed` (kind=RECOVERY) с digest-якорем;
«притворяться, что состояние сохранилось» структурно невозможно
(нет snapshot-механизма); (г) snapshot restoration — H.7.6 (вне v1).

### PD-14 — Period PnL and loss streak [RESOLVED]

Решение: Period PnL ограничен stream_epoch; RESET начинает новую
эпоху, PnL разных эпох не смешиваются. Streak: +1 только после
полного закрытия с отрицательным realized; положительный результат
— сброс по явному правилу; нулевой PnL не увеличивает и не сбрасывает;
RESET_CLEARING — не обычный торговый результат, в streak не входит.
История прошлой эпохи — в append-only journal. Без wall-clock.

Внедрение: `period_pnl` = Σ realized_pnl_delta переходов CLOSED
текущей эпохи ( RESET_CLEARING НЕ входит; unrealized не входит —
PD-9). Streak-правила (закрытый словарь исходов): `LOSS`
(realized<0 на CLOSED) → streak+1; `WIN` (realized>0 на CLOSED) →
streak=0; `BREAKEVEN` (realized==0 на CLOSED) → без изменения;
`RESET_CLEARING` → без изменения (не торговый результат). Streak
считается по текущей эпохе; история — в журнале. Wall-clock
отсутствует (event-time якоря только из данных [ФАКТ конвенций]).

### PD-15 — Missing/stale data [RESOLVED]

Решение: отсутствие/устаревание обязательной цены/данных → переход
отклоняется. Запрещены fallback к нулю, к последней известной цене,
авто-восстановление пропущенных данных, молчаливое принятие
неполного MarketDataView. Причина отказа диагностируема.

Внедрение: `POSITION_DATA_UNAVAILABLE`-словарь причин расширен:
{PRICE_UNAVAILABLE (нет ExecutionPrice), PRICE_STALE (нарушена
причинная последовательность якорей), PRICE_EPOCH_MISMATCH,
PRICE_SIGNAL_MISMATCH (нет связи с сигналом), PRICE_VALIDATION_FAILED,
PRICE_PRECISION_MISMATCH (PD-7), DIRECTION_UNAVAILABLE (PD-3),
QUANTITY_UNAVAILABLE (PD-4), MARK_UNAVAILABLE (снимки)}. Все
диагностические отклонения: состояние не меняется, реестр
state-changing не занимается (PD-17), повтор после исправления
допустим (кроме уже применённых решений). Молчаливое принятие
неполного view: `MarketDataView` стал справочным — его неполнота
фотографируется в диагностику, но НИКОГДА не заполняется значениями.

### PD-16 — RiskContext adapter ownership [RESOLVED]

Решение: RiskContext формирует внешний glue/orchestration adapter.
VPM отвечает за состояние позиций, переходы, учёт, snapshots,
read-only views. VPM не владеет построением RiskContext. Risk Gate
остаётся независимым проверяющим.

Внедрение: граница зафиксирована в `RISK_CONTEXT_DATA_PROVIDER.md`
§1 (таблица ролей): VPM → PortfolioView/PositionView (+freshness-
якоря); адаптер glue → RiskContext (DC-6 H7.2.3) под каждый сигнал
после PD-20-подтверждения префикса; Risk Gate → только проверка
переданного контекста (класс A/B, F-1). VPM не импортирует
risk_gate для построения контекста (зависимость — только чтение
RiskVerdict-типа для apply()).

### PD-17 — Идемпотентность: два реестра [RESOLVED]

Решение: чёткое разделение state-changing и diagnostic/no-op
исходов. Повтор обработанного state-changing решения не меняет
состояние повторно; поведение повторной подачи детерминировано и
явно описано; использовать согласованную ошибку PositionStateError,
если соответствует принятому контракту. ENTRY_IGNORED_POSITION_OPEN
не занимает state-changing slot. Диагностические события имеют
собственную защиту от дублирования — повторная доставка одного
события не создаёт бесконечных одинаковых строк журнала; отдельный
детерминированный diagnostic deduplication key. Реестры не смешивать.
Ошибочная операция, не изменившая состояние, не занимает успешный
idempotency slot. Все проверки — до мутации состояния и записи
успешного перехода.

Внедрение: (а) **state-registry**: ключ `(rid, stream_epoch,
decision_sha256)` — только для {OPENED, CLOSED, RESET_CLEARING};
повтор → `PositionStateError` (громкий отказ, зеркало H7.2.3
RiskGateStateError — «соответствует принятому контракту»); (б)
**diagnostic dedup registry**: ключ `(rid, stream_epoch,
decision_sha256, diagnostic_kind)` — первый приход диагностики по
решению+виду пишет журнальную запись; повторная доставка ТОГО ЖЕ
(решение+вид) → no-op БЕЗ новой журнальной строки (защита от
бесконечных дублей при повторной доставке); НО если по тому же
решению приходит ДРУГОЙ вид диагностики (например, сначала
PRICE_UNAVAILABLE, после исправления данных — ENTRY_IGNORED) — это
новый ключ, новая запись (диагностика не «пожизненно» привязана к
решению); (в) порядок: ВСЕ проверки (структура → связка → протокол →
guard-ы состояния → цена → политика) выполняются ДО мутации и ДО
записи успешного перехода (инвариант побочных эффектов
POSITION_LIFECYCLE_MODEL §3); (г) ошибочная операция, не изменившая
состояние, не занимает state-slot (state-registry занимается только
успешным state-changing переходом).

### PD-18 — EXIT association [RESOLVED]

Решение: EXIT относится к единственной активной позиции slot. Не
требовать от upstream SignalRecord дополнительного position_id. Не
изменять DC-5. Если активной позиции нет — EXIT не создаёт позицию/
фиктивную сделку; зафиксировать диагностический no-op/rejection по
lifecycle policy.

Внедрение: slot-связь (единственная активная позиция slot — PD-2
гарантирует однозначность). EXIT при FLAT → `EXIT_IGNORED_NO_POSITION`
(диагностическое; переименование REJECTED_SIGNAL_WITHOUT_POSITION →
имя, отражающее PD-2/PD-18-стиль; семантика V-6 H.6.2 сохранена:
«не ошибка, а фиксируемая диагностическая категория» [ФАКТ DC-7]).
DC-5 не расширяется.

### PD-19 — Hash and audit model [RESOLVED]

Решение: собственные детерминированные hashes и append-only journal;
без конкурирующих глобальных audit hash chains (единая цепочка —
будущий Ledger stage). Ancestry: transition_sha256 → verdict_sha256
→ signal_sha256 → decision_sha256. Каждый hash — чёткий scope и
состав полей. Processing timestamp не входит в identity/hash.

Внедрение: `transition_sha256 = canonical_sha256(payload транзишна
минус сам хеш минус processing_timestamp)` — состав полей
зафиксирован в DATA_CONTRACTS §4.2 (scope: переход уровня вхождения
внутри (rid, epoch)); `record_sha256 = canonical_sha256({record_index,
kind, source, runtime_instance_id, event_time, payload})` (scope:
запись журнала VPM; прецедент ReaderJournal [ФАКТ journal.py:121-129]);
`position_id` — identity вхождения (PD-1); глобальная цепочка
prev_audit_sha256 — только DC-9 Ledger [ФАКТ], VPM её не создаёт.
processing_timestamp — не-identity (V-9=B [ПРИНЯТО ВЛАДЕЛЬЦЕМ]).

### PD-20 — Event ordering and freshness [RESOLVED]

Решение: строгая per-event advancement model. VPM не предполагает
обработку всех предыдущих событий. Glue обязан обеспечивать явный
последовательный протокол. Совместимость с H7.2.3 (F-1 строгое
равенство context.epoch==signal.stream_epoch И
context.state_version==signal.state_version_after) — НЕ ослаблять.
Нельзя присваивать RiskContext текущий state_version сигнала, если
внутреннее состояние VPM не соответствует необходимой
последовательности. Логика: (1) glue получает следующий SignalRecord;
(2) до Risk Gate evaluation подтверждается обработка всех предшествующих
релевантных событий эпохи в правильном порядке; (3) VPM state
отражает полный подтверждённый префикс; (4) адаптер формирует контекст
только после подтверждения полноты префикса; (5) контекст получает
строго соответствующие epoch/state_version сигнала только при
доказанной причинной корректности; (6) текущий сигнал не применяется
к позиции до Risk Gate evaluation; (7) после RiskVerdict VPM применяет
допустимый переход; (8) watermark продвижения подтверждается только
после успешного применения перехода. Gap/out-of-order/epoch mismatch/
duplicate/incomplete replay/watermark-несогласованность → без ложного
подтверждения freshness, без фиктивно свежего RiskContext; контекст
недоступен/INDETERMINATE; fail-closed; причина — в диагностику.

Внедрение: новый документ
`EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md` — полная спецификация:
двухфазный watermark (`applied_watermark` — последний применённый
переход; `confirmed_watermark` — последний полностью обработанный
event-префикс), метод `advance(rid, epoch, state_version_after)`
(подтверждение обработки события БЕЗ позиции), метод
`confirm_transition_applied(...)` (шаг 8), последовательность
вызовов glue (получить сигнал → advance до signal.state_version_after
-эквивалента → build_context → risk_gate.check → apply → confirm),
семантика «префикс подтверждён ⇔ адаптер может строить контекст»,
все failure cases (GAP_DETECTED, OUT_OF_ORDER, EPOCH_MISMATCH,
DUPLICATE_EVENT, REPLAY_INCOMPLETE, WATERMARK_INCONSISTENT) с
детерминированными исходами, и модель восстановления. Ключевой
инвариант против ослабления F-1: адаптер НЕ строит контекст с
state_version == signal.state_version_after, если
`confirmed_watermark < signal.state_version_after - 1` (т.е. VPM не
подтвердил обработку всех событий, предшествующих сигналу) —
точная арифметика префикса в протоколе; F-1 остаётся строгим
равенством как в H7.2.3 [ФАКТ].
[H.7.3.3: приведённая арифметика «−1» — ИСТОРИЧЕСКАЯ формулировка
H.7.3.1, ПРЕВЗОЙДЕНА: подтверждение события выполняется advance(S)
ДО контекста, и предусловие — точное равенство
confirmed == (S.stream_epoch, S.state_version_after); якорь эпохи —
reset_version_anchor = ResetNotice.state_version_after, первое
событие эпохи == A+2 — см. H7_3_3_RESET_VERSION_TRACE.md и
EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md (редакция H.7.3.3).]

---

## 2. Изменения против H.7.3.0 (сводка противоречий, устранённых решениями)

| # | H.7.3.0 (было) | H.7.3.1 (стало, по решениям владельца) |
|---|---|---|
| 1 | price_basis ∈ {CURRENT_BAR_CLOSE, LAST_PRICE, OWNER_EXPLICIT} — VPM выбирает цену из MarketDataView по политике | Единственный базис перехода — OWNER_EXPLICIT: обязательный валидированный объект ExecutionPrice от доверенного provider; MarketDataView — справочный/диагностический; авто-выбор и все fallback запрещены (PD-6) |
| 2 | CURRENT_BAR_CLOSE рекомендовался для бар-прогонов (same-bar-close bias допускался как явное допущение) | Same-bar-close как автоматическая практика устранена: VPM потребляет только проверенную цену; bias-контроль вынесен в provider/H7.5 (PD-6 look-ahead) |
| 3 | direction_policy режим LONG_ONLY допускался | Удалён: только явный OWNER_MAPPING; автопредположение LONG запрещено (PD-3) |
| 4 | transition_kind содержал INCREASED/DECREASED (частичное закрытие — опция PD-5) | INCREASED/DECREASED — UNSUPPORTED_IN_V1; EXIT закрывает всё; неподдерживаемые операции явно отклоняются (PD-2/PD-5) |
| 5 | REJECTED_ENTRY_OPEN_POSITION / REJECTED_SIGNAL_WITHOUT_POSITION | ENTRY_IGNORED_POSITION_OPEN / EXIT_IGNORED_NO_POSITION (имена из решений PD-2/PD-18) |
| 6 | fees: mode ∈ {NONE, PER_TRANSITION_AMOUNT, RATE_OF_NOTIONAL} | Единственный режим PER_TRANSITION_AMOUNT с обязательными явными суммами; None ≠ 0 (PD-8) |
| 7 | Статусы {FLAT, OPEN, CLOSED} | {FLAT, OPEN, CLOSED, CLEARED} — CLEARED distinguishes RESET-clearing (PD-11) |
| 8 | position_id без явного rid в payload | rid включён явно в identity payload (PD-1) |
| 9 | Идемпотентность: один реестр; диагностики реестр не занимают (PD-17 H.7.3.0-рекомендация) | Два разделённых реестра: state (apply-once, повтор→StateError) и diagnostic dedup (детерминированный ключ, защита от журнальных дублей) (PD-17) |
| 10 | Watermark: epoch+carry-forward (advance — опция PD-20 H.7.3.0) | Строгая per-event advancement model обязательна: advance() на каждый event + confirm после перехода (PD-20) |
| 11 | RESET_CLEARING → CLOSED (closed_by=RESET_CLEARING) | RESET_CLEARING → CLEARED (отдельный терминальный статус; не «обычная закрытая сделка») (PD-11) |
| 12 | Recovery: опционально описан | Обязательный fail-closed UNRECOVERED-статус до полного replay (PD-13) |
| 13 | PD-статусы PENDING_OWNER_DECISION; рекомендации PROPOSED | Все RESOLVED; рекомендации, не подтверждённые владельцем, аннотированы и заменены |

## 3. Что осталось ограничением (осознанные границы v1)

| Ограничение | Основание |
|---|---|
| Нет кросс-инстансного портфеля | PD-10 (отдельная будущая задача; V-10 подтверждён отложенным) |
| Нет частичного закрытия/пирамидинга | PD-2/PD-5 |
| Нет pending orders/fill engine; next-bar-open/tick-правила — вне VPM | PD-6 (provider/H7.5) |
| Нет slippage-моделирования; только provenance | PD-8 |
| Нет snapshot restoration | PD-13 (H7.6) |
| Нет unrealized в Risk Gate schema | PD-9 (H7.2.3 не расширяется) |
| Нет конвертации валют | PD-12 |
| Нет глобальной audit chain в VPM | PD-19 (Ledger) |
| Wall-clock периоды отсутствуют | PD-14 |
| Реализация `virtual_position/` не создаётся | задание §2 (DOCUMENTATION ONLY) |

## 4. Соответствие требованиям задания §7 (чеклист)

| Требование | Статус | Где |
|---|---|---|
| 1. PD-1…PD-20 RESOLVED | ✅ | §0-§1; OWNER_DECISION_MATRIX.md |
| 2. У каждого решения — конкретная реализация | ✅ | §1 (внедрение каждого PD) |
| 3. Нет противоречий Matrix ↔ документы | ✅ | CHANGE_REPORT §3; скан-проверки |
| 4. Нет неопределённых fallback | ✅ | §1 PD-6/PD-15; FORBIDDEN_*_словари |
| 5. Нет неявных нулей вместо missing | ✅ | §1 PD-9/PD-10/PD-15 |
| 6. Нет неоднозначности signal/mark/execution price | ✅ | EXECUTION_PRICE_PROVENANCE_CONTRACT.md |
| 7. Нет нарушения H7.2.3 freshness | ✅ | EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md §F-1 |
| 8. Нет нарушения event ordering | ✅ | тот же документ; failure cases |
| 9. Нет фиктивного PnL при RESET | ✅ | §1 PD-11; ACCOUNTING §5 |
| 10. Нет скрытого sizing | ✅ | §1 PD-4; FORBIDDEN_QUANTITY_SOURCES |
| 11. Нет partial close в v1 | ✅ | §1 PD-5 |
| 12. Нет пирамидинга | ✅ | §1 PD-2 |
| 13. Нет реального исполнения | ✅ | SAFETY §2 (VIRTUAL EXECUTION ONLY) |
| 14. Нет изменения upstream contracts | ✅ | COMPATIBILITY §2-§3 |
| 15. API и lifecycle согласованы | ✅ | PUBLIC_API; LIFECYCLE; сканы |
| 16. Roadmap отражает финальную архитектуру | ✅ | IMPLEMENTATION_ROADMAP.md |
| 17. Ограничения/protected files явные | ✅ | COMPATIBILITY §1; SAFETY §1 |

BLOCKER-позиции: отсутствуют (все противоречия разрешены в пределах
H7.3 без изменения принятых контрактов; см. ARCHITECTURE_REVIEW_REPORT).
