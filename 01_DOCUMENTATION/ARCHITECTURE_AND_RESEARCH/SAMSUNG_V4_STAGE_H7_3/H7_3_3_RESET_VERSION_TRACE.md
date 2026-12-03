# SAMSUNG V4 — STAGE H.7.3.3
# H7_3_3_RESET_VERSION_TRACE — ФАКТИЧЕСКАЯ ТРАССИРОВКА STATE_VERSION/ЭПОХ ЧЕРЕЗ RESET (CORRECTION-1)

**Дата:** 2026-12-02 (стадия H.7.3.3 — Targeted Critical Corrections &
Protocol Consistency Verification; DOCUMENTATION ONLY).
**База:** `b90e2f79d41c9dc7e6d95ddc282854a5f90b43c8` (H.7.3.2).

> **АННОТАЦИЯ H.7.3.4:** документ — ИСТОРИЧЕСКАЯ трассировка редакции H.7.3.3 (факты кода K-1…K-15 и трасса действуют). УТОЧНЕНИЕ H.7.3.4: правило «первое событие новой эпохи == A+2» действует ТОЛЬКО для сценария A (обычный RESET без snapshot-восстановления; первый OPEN→подтверждение переход эпохи); формулировка факта (д) о «любом снапшоте этой же эпохи с версией только A+1» верна только для окна ДО первого события — после начала событийной цепочки эпохи снапшоты легально несут версии K > A+1, restore заменяет состояние verbatim, и следующее событие == K+1 от ВОССТАНОВЛЕННОГО watermark (сценарий B). Актуальный протокол — H7_3_4_CROSS_RECOVERY_CONSISTENCY_PROTOCOL.md; трассировка snapshot/restore — H7_3_4_RESET_SNAPSHOT_RESTORE_TRACE.md.

**Назначение:** ответ на CORRECTION-1 ТЗ H.7.3.3 — фактическая
последовательность state_version для всех операций жизненного цикла
H.3/H.5, установленная ПО РЕАЛЬНОМУ КОДУ, ТЕСТАМ ПРИНЯТЫХ СТАДИЙ И
ДИНАМИЧЕСКОЙ ТРАССИРОВКЕ (не по названиям методов), и доказательство
детерминированного правила baseline новой эпохи. Реализация — только
чтение/импорт кода; ноль изменений репозитория.

---

## 1. Метод исследования

1. Чтение кода принятых стадий (координаты — §2).
2. Чтение тестов принятых стадий (§3) с прямыми утверждениями версий.
3. Динамическая трассировка: скрипт импортирует ПРИНЯТЫЙ H.3
   `RuntimeInstance` (фикстуры H.3), прогоняет полный жизненный цикл
   и печатает (state_version, stream_epoch, статус) после каждой
   операции; все инварианты проверены assert'ами. Скрипт сохранён
   вне репозитория (scripts/h733_reset_trace.py у исполнителя;
   в поставку не входит — не документ стадии).

## 2. Факты кода (база b90e2f79)

| # | Факт | Координата |
|---|---|---|
| K-1 | process_event допускается ТОЛЬКО в ACTIVE | strategy_runtime/instance.py:405-407 |
| K-2 | initialize() из CREATED: version=1, epoch=1 | instance.py:312-314 |
| K-3 | initialize() из RESET: version=prev+1, epoch СОХРАНЯЕТСЯ | instance.py:307-311 |
| K-4 | api reset(): version=prev+1 (ЯКОРЬ A), epoch=prev_epoch+1, статус RESET, trace-запись с state_version_after | instance.py:379-390 |
| K-5 | RESET_REQUESTED: with_reset(version+1, epoch+1), статус RESET, EventProcessingResult(kind="reset", state_version_after=A, stream_epoch=E+1) | instance.py:575-596 |
| K-6 | docstring _process_reset_event: «экземпляр переходит в статус RESET…; продолжение — initialize() + start()» | instance.py:552-553 |
| K-7 | ЕДИНСТВЕННЫЙ выход из RESET — initialize() (таблица переходов; «допускает ровно один выход — initialize()») | strategy_runtime/lifecycle.py:33-34, 70-71 |
| K-8 | RESET→reset, INITIALIZED→initialize, RESET→restore запрещены таблицей | lifecycle.py:70-90, 37-40 |
| K-9 | start/pause/resume/snapshot состояние НЕ меняют; fail() состояние сохраняет | lifecycle.py:42-49 |
| K-10 | restore_snapshot: состояние заменяется VERBATIM из снапшота (версия/эпоха снапшота), БЕЗ потребления версии; разрешён только в INITIALIZED; снапшоты INITIALIZED/ACTIVE/PAUSED (RESET/FAILED/COMPLETED/CREATED запрещены) | instance.py:688-755; lifecycle.py:36-57 |
| K-11 | H.5 R-5: «RESET -> reinitialize() -> INITIALIZED -> activate() -> ACTIVE»; reinitialize = ЕДИНСТВЕННЫЙ документированный путь RESET→INITIALIZED в orchestration | runtime_orchestration/lifecycle_controller.py:35-36, 106-135 |
| K-12 | ReinitializeResult — ПУБЛИЧНЫЙ dataclass: state_version_after (A+1), stream_epoch_after (E+1 — «СОХРАНЁН увеличенный при сбросе») | lifecycle_controller.py:55-69 |
| K-13 | EventProcessingResult/DispatchOutcome несут state_version_after; DispatchOutcome.state_version_after=None только при несостоявшейся доставке | runtime_orchestration/dispatcher.py:68-74 |
| K-14 | ResetNotice.state_version_after: Optional[int]; заполняется из DispatchOutcome | decision_stream/notices.py:108-115; reader.py:961-968 |
| K-15 | reset_record H.6 несёт state_version_after/stream_epoch_after | decision_engine/decision_journal.py:84-106 |

## 3. Факты тестов принятых стадий

| # | Утверждение теста | Координата |
|---|---|---|
| T-1 | «init=1, событие=2, reset=3»; reset: epoch 1→2; initialize из RESET: version=4, epoch=2 («поток сохраняется»); ПЕРВОЕ событие новой эпохи: version=5 | H.3 tests/test_b_lifecycle.py:88-152 (внутри: строки 105-107, 125-133, 137-146) |
| T-2 | reset_record["state_version_after"] == 5 («1 + 3 события + reset») | H.3 tests/test_b_lifecycle.py:187; test_c_events.py:411 |
| T-3 | RESET_REQUESTED: result.kind=="reset", state_version == version_before+1, epoch+1, статус RESET | H.3 tests/test_c_events.py:324-346 |
| T-4 | reinitialize: from RESET, to INITIALIZED, **state_version_after == pre_reset+2**, stream_epoch_after == увеличенный epoch | H.5 runtime_orchestration/tests/test_f_event_loop.py:393-398 |
| T-5 | События старой эпохи после сброса отклоняются (OutOfOrderEvent) | H.3 tests/test_b_lifecycle.py:147-152 |

## 4. Динамическая трассировка (фактические переходы версий)

Результат прогона scripts/h733_reset_trace.py (все assert'ы пройдены;
позиции E — «эпоха»):

| # | Операция | state_version | Эпоха | Статус |
|---|---|---|---|---|
| 1 | создан (CREATED) | 0 | — | CREATED |
| 2 | initialize() [CREATED] | 1 | 1 | INITIALIZED |
| 3 | start() | 1 | 1 | ACTIVE |
| 4 | обычное событие seq=1 | 2 | 1 | ACTIVE |
| 5 | обычное событие seq=2 | 3 | 1 | ACTIVE |
| 6 | обычное событие seq=3 | 4 | 1 | ACTIVE |
| 7 | **api reset() — ЯКОРЬ A=5** | **5** | 2 | RESET |
| 8 | **initialize() [RESET] — ОБЯЗАТЕЛЬНЫЙ, потребляет A+1** | **6** | 2 | INITIALIZED |
| 9 | start() | 6 | 2 | ACTIVE |
| 10 | **первое обычное событие новой эпохи = A+2** | **7** | 2 | ACTIVE |
| 11 | обычное событие seq=2 | 8 | 2 | ACTIVE |
| 12 | обычное событие seq=3 | 9 | 2 | ACTIVE |
| 13 | **RESET_REQUESTED — якорь A=10** | **10** | 3 | RESET |
| 14 | initialize() [RESET] | 11 | 3 | INITIALIZED |
| 15 | первое событие эпохи 3 = A+2 | 12 | 3 | ACTIVE |
| 16 | api reset #1 (без событий между) | 13 | 4 | RESET |
| 17 | initialize #1 | 14 | 4 | INITIALIZED |
| 18 | **api reset #2 — якорь A=15** | **15** | 5 | RESET |
| 19 | initialize #2 | 16 | 5 | INITIALIZED |
| 20 | первое событие эпохи 5 = A+2 | 17 | 5 | ACTIVE |
| 21 | [новый «прогон»] первое событие | 2 | 1 | ACTIVE |
| 22 | обычное событие seq=2 | 3 | 1 | ACTIVE |
| 23 | snapshot снят (ACTIVE) | 3 | 1 | ACTIVE |
| 24 | повторное создание + initialize() | 1 | 1 | INITIALIZED |
| 25 | **restore_snapshot() — версия VERBATIM (= снапшоту)** | **3** | 1 | INITIALIZED |
| 26 | первое событие после restore = restored+1 | 4 | 1 | ACTIVE |
| 27 | fail() (состояние сохранено) | 4 | 1 | FAILED |
| 28 | **reset из FAILED — якорь A=5** | **5** | 2 | RESET |
| 29 | initialize() [RESET] | 6 | 2 | INITIALIZED |
| 30 | первое событие = A+2 | 7 | 2 | ACTIVE |

## 5. Выводы: детерминированное правило baseline (CORRECTION-1 — РЕШЕНИЕ)

### 5.1. Пост-reset эпоха (якорь есть)

**Первый ОБЫЧНЫЙ event/DecisionEvent новой эпохи несёт
state_version_after = A + 2, где A = ResetNotice.state_version_after.**

Доказательство: (а) сброс потребляет A (K-4/K-5); (б) единственный
выход из RESET — initialize(), потребляющий ровно A+1 и сохраняющий
эпоху (K-3/K-7/K-12); (в) start() не меняет состояние (K-9); (г)
события только в ACTIVE (K-1) и потребляют +1; (д) никакая иная
операция не потребляет версию, оставаясь в эпохе E+1: restore
заменяет состояние verbatim (K-10), а любой снапшот этой же эпохи
может иметь версию только A+1 (снимается после обязательного
initialize; снапшоты RESET запрещены), поэтому restore не меняет
арифметику первого события; снапшот ЧУЖОЙ эпохи меняет эпоху →
ловится проверкой эпохи (fail-closed); (е) подтверждено T-1/T-4 и
трассировкой (шаги 7-10, 13-15, 18-20, 28-30). Правило «A+2» — не
«константа без доказательства»: это СЛЕДСТВИЕ публичного контракта
жизненного цикла H.3 (таблица переходов) и публичного контракта H.5
R-5.

Версии A (сброс) и A+1 (initialize) НЕ порождают DecisionEvent —
DecisionEvent-цепочка эпохи начинается с A+2 (обоснование
CORRECTION-1 ТЗ: «версия RESET не обязательно является версией
первого обычного DecisionEvent» — подтверждено; более того,
инициализация добавляет ЕЩЁ один потреблённый шаг).

### 5.2. Начальная эпоха (эпоха 1, сброса не было)

Первое событие эпохи 1: **2** при свежем bootstrap (initialize
потребляет 1 — трассировка, шаги 2-4) или **snapshot_version + 1**
при bootstrap через restore (трассировка, шаги 24-26). Точное
значение из публичных downstream-контрактов НЕВЫВОДИМО (bootstrap —
решение владельца) → протокол VPM: first-observation-anchoring для
эпохи 1 с доказуемой нижней границей v ≥ 2; зависимость
зафиксирована честно (не «замаскирована формулой»): окно между
началом эпохи 1 и первым подтверждённым событием опирается на
T-1-гарантию glue (та же доверенная граница, что и весь PD-20).
Рекомендация glue: фиксировать bootstrap-версию состояния (публичный
state_payload H.3 до первого события) для аудита.

### 5.3. Примеры корректной и некорректной последовательности

Корректно (эпоха 2 после сброса с A=5, из трассировки):

```
reset:            5  (epoch 2)   ← ResetNotice.state_version_after = 5
initialize:       6  (epoch 2)   ← обязательный шаг (единственный выход из RESET)
start:            6
event seq=1:      7  (epoch 2)   ← ПЕРВОЕ обычное событие: A+2 = 7  ✓
event seq=2:      8              ← confirmed+1  ✓
```

Некорректно (что VPM обязан отклонить):

```
advance(v=5):  версия сброса; DecisionEvent с ней невозможен → отказ (GAP-класс)
advance(v=6):  версия initialize; DecisionEvent с ней невозможен → отказ
advance(v=7):  КОРРЕКТНО (первое событие, A+2)
advance(v=9):  пропуск версии 8 (реальное событие не подтверждено) → GAP_DETECTED
advance(v=7) повторно: идемпотентный no-op (повторная доставка)
advance(epoch=1, v=…): событие старой эпохи → EPOCH_MISMATCH
```

H.7.3.2-правило («первый advance == A», т.е. baseline = A−1, «первый
= baseline+1») было НЕВЕРНЫМ: ожидало версию 5 как первое обычное
событие, тогда как фактическое первое событие — 7 → ложный
GAP_DETECTED на каждом открытии эпохи. H.7.3.3 исправляет.

### 5.4. Особые пути и их обработка

| Путь | Фактическое поведение | Обработка VPM |
|---|---|---|
| последовательные сбросы без событий | каждая пара reset+initialize потребляет 2 версии; якорь последнего сброса действует | правило A+2 для КАЖДОГО notice своей эпохи (трассировка C) |
| fail → reset | reset из FAILED — обычный сброс (K-4) | то же правило (трассировка E) |
| restore из снапшота ЧУЖОЙ эпохи после сброса | эпоха состояния меняется в обход notice | события придут с чужой эпохой → EPOCH_MISMATCH (fail-closed); путь вне протокола, зависимость владельца задокументирована |
| restart из снапшота (ACTIVE/INITIALIZED/PAUSED) | версия восстанавливается verbatim (K-10; трассировка D) | VPM recover() восстанавливает watermark из СВОЕГО журнала; событийная цепочка продолжается confirmed+1; для открытия НОВОЙ эпохи нужен новый RESET |
| api-сброс без state_version_after | якорь недоступен | BASELINE_UNRESOLVED (fail-closed); зависимость glue (передавать якорь) — не изменение контракта |

### 5.5. Архитектурные зависимости (честная фиксация)

1. **Правило A+2 опирается на публичные контракты принятых стадий**:
   таблица переходов H.3 (lifecycle.py), семантика initialize()
   (instance.py:307-314 + docstrings), R-5 H.5
   (lifecycle_controller.py). Если владелец когда-либо изменит
   жизненный цикл H.3 (новый выход из RESET или другой шаг
   потребления версии), правило подлежит ПЕРЕОПРЕДЕЛЕНИЮ по той же
   методике (трассировка + тесты) — H.3 в границах H.7.3.3 не
   меняется.
2. **Bootstrap-версия эпохи 1** не выводится из downstream-контрактов
   (решение владельца: свежий init или restore) — first-observation с
   нижней границей v ≥ 2; окно до первого подтверждённого события —
   на T-1-гарантии glue.
3. **Api-ResetNotice без якоря** — BASELINE_UNRESOLVED; рекомендуемое
   обязательство glue: передавать state_version_after (поле
   существует; данные есть в DispatchOutcome).
