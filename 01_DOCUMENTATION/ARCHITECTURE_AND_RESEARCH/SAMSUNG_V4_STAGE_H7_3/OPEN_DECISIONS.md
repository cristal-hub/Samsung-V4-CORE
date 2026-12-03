# SAMSUNG V4 — STAGE H.7.3.1
# OPEN_DECISIONS — АРХИВ АНАЛИТИКИ PD-1…PD-20 (ВСЕ РЕШЕНИЯ ПОЛУЧЕНЫ)

**Дата:** 2026-12-02 (редакция H.7.3.1 — Architecture Decision
Resolution & Consistency Finalization; DOCUMENTATION ONLY).
**База:** `1237f7e62176250809e82dee9fe887dfb92bdfdd`.

> **АННОТАЦИЯ H.7.3.2:** архив аналитики H.7.3.0 сохранён без
> изменений; статусы всех PD — по-прежнему RESOLVED. Редакция
> H.7.3.2 устранила три блокера РЕАЛИЗАЦИИ (watermark/RESET —
> baseline-модель; циклическая зависимость цены — причинность по
> якорям сигнала; entry fee — accrued-модель), не пересматривая
> решения. Протоколы — `H7_3_2_CORRECTION_REPORT.md` (историческая редакция)
и `H7_3_3_CORRECTION_REPORT.md` (актуальная).

**Статус:** ВСЕ решения PD-1…PD-20 — **RESOLVED** (решения владельца
получены и внедрены; действующие формулировки и карта внедрения —
`H7_3_1_OWNER_DECISIONS.md` и `OWNER_DECISION_MATRIX.md`). Настоящий
документ — АРХИВ аналитического обоснования H.7.3.0 (варианты,
последствия, рекомендации, на основе которых владелец принимал
решения). Рекомендации H.7.3.0, подтверждённые владельцем, отмечены
[ПОДТВЕРЖДЕНО]; заменённые иными решениями — [ЗАМЕНЕНО РЕШЕНИЕМ].

---

## 0. Итоговая таблица (H.7.3.0-анализ → решение владельца)

| PD | Тема | Рекомендация H.7.3.0 (PROPOSED) | Решение владельца (H.7.3.1) |
|---|---|---|---|
| PD-1 | position identity | slot+seq+hash (без явного rid в payload) | RESOLVED: rid+epoch+seq+canonical_sha256 — rid ВКЛЮЧЁН явно [ЗАМЕНЕНО РЕШЕНИЕМ в части состава payload] |
| PD-2 | одна/несколько; ENTRY@OPEN | diag-ignore v1 | RESOLVED: подтверждено; kind=ENTRY_IGNORED_POSITION_OPEN [ПОДТВЕРЖДЕНО] |
| PD-3 | направление | OWNER_MAPPING (LONG_ONLY — частный случай) | RESOLVED: только OWNER_MAPPING; LONG_ONLY удалён как автопуть [ЗАМЕНЕНО РЕШЕНИЕМ] |
| PD-4 | quantity | OWNER_FIXED_VALUE/OWNER_MAPPING | RESOLVED: подтверждено + явный запрет-словарь источников [ПОДТВЕРЖДЕНО] |
| PD-5 | частичное закрытие | v1 без partial; avg-cost | RESOLVED: v1 без partial; INCREASED/DECREASED — UNSUPPORTED_IN_V1; явное отклонение неподдерживаемых [ПОДТВЕРЖДЕНО] |
| PD-6 | модель исполнения/цена | DIRECT + CURRENT_BAR_CLOSE/LAST_PRICE | RESOLVED: DIRECT + ТОЛЬКО OWNER_EXPLICIT ExecutionPrice от доверенного provider; авто-базисы удалены; look-ahead контроль [ЗАМЕНЕНО РЕШЕНИЕМ] |
| PD-7 | точность | NONE v1 | RESOLVED: ROUNDING_POLICY=NONE; отклонение или явная upstream-нормализация с provenance [ПОДТВЕРЖДЕНО] |
| PD-8 | комиссия/slippage | явная модель (3 режима) | RESOLVED: единственный PER_TRANSITION_AMOUNT; обязательные суммы; slippage — только provenance [ЗАМЕНЕНО РЕШЕНИЕМ в части режимов] |
| PD-9 | unrealized/mark | диагностическое поле; mark из view | RESOLVED: подтверждено; ReferencePrice-контракт; schema H.7.2.3 не расширяется [ПОДТВЕРЖДЕНО] |
| PD-10 | экспозиция/scope | mark-notional, instance-scope | RESOLVED: подтверждено; FLAT⇒0 при подтверждении; кросс-инстанс — будущая задача [ПОДТВЕРЖДЕНО] |
| PD-11 | RESET оценка | WITHOUT_REALIZATION | RESOLVED: подтверждено + отдельный статус CLEARED; вне win/loss статистики [ПОДТВЕРЖДЕНО] |
| PD-12 | валюты/единицы | unitless + метка | RESOLVED: подтверждено + структурная units_policy; несовместимость → недоступно [ПОДТВЕРЖДЕНО] |
| PD-13 | персистенция | in-memory + журналы v1 | RESOLVED: подтверждено + fail-closed UNRECOVERED до полного replay [ПОДТВЕРЖДЕНО] |
| PD-14 | серии/период | исход=полное закрытие; период=epoch; ноль — не менять | RESOLVED: подтверждено полностью (LOSS/WIN/BREAKEVEN/RESET_CLEARING) [ПОДТВЕРЖДЕНО] |
| PD-15 | missing/stale | отказ+диагностика | RESOLVED: подтверждено; расширенный словарь причин [ПОДТВЕРЖДЕНО] |
| PD-16 | адаптер RiskContext | glue v1 | RESOLVED: подтверждено (внешний glue-адаптер) [ПОДТВЕРЖДЕНО] |
| PD-17 | идемпотентность | state-changing в реестре; StateError | RESOLVED: подтверждено + обязательный второй diagnostic dedup-реестр [ПОДТВЕРЖДЕНО] |
| PD-18 | EXIT→позиция | slot-связь | RESOLVED: подтверждено; kind=EXIT_IGNORED_NO_POSITION [ПОДТВЕРЖДЕНО] |
| PD-19 | аудит-модель | v1-набор kinds; плоские хеши; цепочка в Ledger | RESOLVED: подтверждено [ПОДТВЕРЖДЕНО] |
| PD-20 | watermark строгость | epoch+carry-forward v1; advance — опция | RESOLVED: строгая per-event advancement ОБЯЗАТЕЛЬНА; advance+confirm-протокол [ЗАМЕНЕНО РЕШЕНИЕМ] |

## 1. Архив аналитических обоснований (H.7.3.0)

Ниже сохранён аналитический материал H.7.3.0 (варианты/последствия),
на основе которого принимались решения. Формулировки «PENDING» в
этом архиве — исторические; действующий статус всех PD — RESOLVED.

### PD-1 (архив): факты и варианты

Slot-ключ = (execution_run_id, instrument_id, definition_sha256,
profile_hash) — зеркало H.3 [ФАКТ manager.py:194-195]; slot переживает
множество вхождений FLAT→OPEN→CLOSED→OPEN; без occurrence-номера
вхождения неразличимы (ломает учёт закрытий/серии). Варианты:
(a) slot+seq+hash; (b) строковый составной ключ; (c) id на slot.
Рассмотрены последствия для идемпотентности/учёта/аудита.
Решение владельца подтвердило подход (a) с явным включением rid.

### PD-2 (архив): ENTRY@OPEN

DC-7: «ENTRY при открытой позиции — политика владельца [ОТКРЫТО
V-6]». Варианты: diag-ignore / PYRAMID / diagnostic-reject /
мульти-позиции. Последствия: active_positions_count (группа H.7.2.3),
семантика INCREASED, риск-лимиты. Решение: одна позиция;
ENTRY_IGNORED_POSITION_OPEN.

### PD-3 (архив): направление

[ФАКТ] side отсутствует в DecisionResult/DC-5/DC-6; SignalDirection
Stage A не потребляется H.2+. Варианты: LONG_ONLY / OWNER_MAPPING /
upstream-поле (коррекционная стадия). Решение: только OWNER_MAPPING.

### PD-4 (архив): quantity

Sizing не определён upstream [ФАКТ]. Варианты: OWNER_FIXED_VALUE /
OWNER_MAPPING / sizing-слой / volume-бара (отвергнут — скрытая
политика). Решение: только явная конфигурация.

### PD-5 (архив): частичное закрытие

DC-7 содержит DECREASED; close_fraction H.2-блоков не доставляется
downstream [ФАКТ]. Варианты: без partial / partial+avg-cost /
FIFO-LIFO / из H.2. Решение: v1 без partial; явное отклонение.

### PD-6 (архив): execution price

[ФАКТ] цены в DC-5/DC-6 нет; публичный источник — state_payload
(last_price только от MARKET_DATA_UPDATE; в бар-прогонах None).
H.7.3.0 предлагала базисы CURRENT_BAR_CLOSE/LAST_PRICE с осознанным
same-bar-close bias. Решение владельца устранило авто-выбор: только
OWNER_EXPLICIT от доверенного provider с причинной валидацией
(look-ahead контроль) — см. EXECUTION_PRICE_PROVENANCE_CONTRACT.md.

### PD-7..PD-20 (архив)

Аналитические таблицы вариантов/последствий H.7.3.0 по точности,
комиссиям, unrealized, экспозиции, RESET, валютам, персистенции,
периодам/streak, missing data, адаптеру, идемпотентности, EXIT-связи,
аудиту, watermark — сохранены в редакции H.7.3.0 настоящего файла в
истории git (коммит 1237f7e); действующие реализации —
H7_3_1_OWNER_DECISIONS.md §1.

## 2. Открытые вопросы, НЕ являющиеся PD (выходят за H.7.3)

| Вопрос | Куда относится |
|---|---|
| реализация Risk Gate (пакет risk_gate/) | стадия H.7.2 (реализация) |
| execution-price provider (правила next-bar-open/tick) | glue/H.7.5 (PD-6) |
| кросс-инстансный портфельный агрегатор | будущая задача (PD-10) |
| snapshot restoration | H.7.6 (PD-13) |
| единая глобальная audit chain | Ledger H.7.4 (PD-19) |
| формальное снятие V-1…V-7/V-10 | реестр владельца (H.6.2) |

Ни один из них не требуется для реализации H.7.3 v1 (кроме
реализации H.7.2 — предусловие ROADMAP §1).
