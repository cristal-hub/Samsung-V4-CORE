# SAMSUNG V4 — STAGE H.7.3.4.1
# H7_3_4_RESET_SNAPSHOT_RESTORE_TRACE — ФАКТИЧЕСКАЯ ТРАССИРОВКА RESET / SNAPSHOT / RESTORE / START / RECOVERY В H.3 (CORRECTION-1, ред. 2)

**Дата:** 2026-12-02 (стадия H.7.3.4.1 — Targeted Correction:
Snapshot-Restore Lifecycle Trace, Change Report & Cross-Document
Consistency; DOCUMENTATION ONLY / ARCHITECTURE ONLY — ноль кода, ноль
тестов).
**База:** `0d31d474607f50c91c62e84302e3dee17f7d37d0` (H.7.3.4; =
b8d7314 + ровно 23 файла поставки H.7.3.4 — 18 изменённых + 5 новых,
проверено по git diff). Предыдущая архитектурная база: b8d7314
(H.7.3.3).
**Назначение (CORRECTION-1 H.7.3.4.1):** трассировка приведена в
соответствие с фактическим lifecycle H.3: `restore_snapshot()`
восстанавливает состояние, но **НЕ запускает экземпляр** — после
успешного restore экземпляр ОСТАЁТСЯ в INITIALIZED; продолжение
обработки требует **явного start()** (INITIALIZED→ACTIVE), и только
после подтверждённого перехода в ACTIVE допускается следующее обычное
событие. Редакция 1 (H.7.3.4) показывала обработку K+1 после restore,
но не показывала обязательный start() — замечание аудита устранено.

---

## 1. Метод исследования

1. Чтение кода принятых стадий на базе 0d31d47 (координаты — §2).
2. Динамическая трассировка: скрипт импортирует ПРИНЯТЫЙ H.3
   RuntimeInstance (фикстуры H.3), прогоняет полную
   lifecycle-последовательность сценария B и негативные случаи N1/N2,
   печатает (state_version, stream_epoch, lifecycle_status) после
   КАЖДОЙ операции; инварианты проверены assert'ами. Скрипт сохранён
   вне репозитория (scripts/h7341_trace.py у исполнителя; в поставку
   не входит — не документ стадии).

## 2. Факты lifecycle-кода (база 0d31d47)

Факты K-1…K-15 жизненного цикла и факты snapshot/restore S-1…S-10
(ред. 1, база b8d7314) действуют — код идентичен. Ключевые
snapshot-факты: конверт {snapshot_schema_version, identity (8
иммутабельных полей), lifecycle_status, state-payload} со штампом
[S-1]; restore ТОЛЬКО в INITIALIZED, identity побитово, состояние
VERBATIM, возвращает восстановленную версию [S-3]; trace не очищается
и записи restore не создаёт [S-4]; курсоры/processed_event_ids
вербатимно — дубликаты отклоняются H.3 [S-5]; cross-epoch restore
откатывает эпоху verbatim (опасный путь) [S-6]; restore не вызывается
компонентами H.5 — orchestration/владелец [S-7]. Новые/уточнённые
lifecycle-факты (CORRECTION-1 ред. 2):

| # | Факт | Координата |
|---|---|---|
| L-1 | Таблица переходов единственная и явная: `INITIALIZED --start--> ACTIVE`; любой переход вне таблицы — InvalidLifecycleTransition (неявные переходы запрещены) | strategy_runtime/lifecycle.py:5-25 |
| L-2 | Политика восстановления: restore ТОЛЬКО в подготовленный экземпляр RESTORE_TARGET_STATUS = INITIALIZED (CREATED→initialize()); снапшоты строго из {INITIALIZED, ACTIVE, PAUSED}; **после restore из ACTIVE/PAUSED-снапшота экземпляр ОСТАЁТСЯ в INITIALIZED, активация — явным start()** (для PAUSED start() эквивалентен resume; неявного изменения жизненного цикла НЕТ) | lifecycle.py:35-46 |
| L-3 | Обработка событий допускается ТОЛЬКО в статусе ACTIVE: process_event в INITIALIZED (в т.ч. сразу после restore) отклоняется InvalidLifecycleTransition | instance.py:405-407; трасса §4, N1 |
| L-4 | restore не выполняет скрытый переход в ACTIVE и не создаёт записей в execution_trace (статус после restore — INITIALIZED; вербатимно подменяется ТОЛЬКО state) | instance.py:688-756; трасса §3, шаг 11 |
| L-5 | Повторный start() (уже ACTIVE) — InvalidLifecycleTransition; «частично активированных» экземпляров не существует | lifecycle.py:13; instance.py:326-328; трасса §4, N2 |
| L-6 | H5-эквивалент явной активации — `RuntimeLifecycleController.activate()` (единственное место orchestration для start()): предусловие lifecycle_status == INITIALIZED, затем instance.start() (атомарный переход instance.py:326-328); ошибки H.3 InvalidLifecycleTransition пробрасываются БЕЗ обёртки (активация CREATED/PAUSED/FAILED/RESET и повторная активация — контролируемый отказ, статус не изменяется) | runtime_orchestration/lifecycle_controller.py:79-104 |

## 3. Обязательная последовательность восстановления (14 шагов; CORRECTION-1 ред. 2)

Число шагов пересчитано против ред. 1: включены подготовка RESTORE_
TARGET, явный start(), подтверждение ACTIVE и оркестрационные шаги
VPM. Шаги 1-10 подтверждены динамической трассировкой кода H.3 (все
значения — фактический прогон); шаги 11-13 — контрактно-оркестрационные
(VPM-контракт H.7.3; orchestration requirement — runtime VPM в этой
документальной стадии не существует); шаг 14 подтверждён трассой
после шагов 1-10.

| Шаг | Операция | state_version | Эпоха | Статус | Уровень |
|---|---|---|---|---|---|
| 1 | RESET в старой эпохе: RESET_REQUESTED при эпохе 1 (версия 5) → якорь A, статус RESET | 5 (A) | 2 | RESET | [ФАКТ, трасса] |
| 2 | Новая эпоха создана (смежность +1: 1→2); VPM on_reset: confirmed:="OPEN", applied:=None, якорь A | — | 2 | RESET | [ФАКТ + контракт] |
| 3 | initialize() — обязательный, потребляет A+1 | 6 | 2 | INITIALIZED | [ФАКТ, трасса] |
| 4 | Обработка событий новой эпохи: первое == A+2 = 7 (сценарий A до точки восстановления), далее 8, 9, 10 | 7→10 | 2 | ACTIVE | [ФАКТ, трасса] |
| 5 | Snapshot на версии K: конверт {schema, identity (8 полей), lifecycle_status=ACTIVE, state{state_version=10, эпоха 2, курсоры, processed_event_ids}} | 10 (K) | 2 | ACTIVE | [ФАКТ, трасса] |
| 6 | Подготовка целевого H3 instance: CREATED→initialize() → RESTORE_TARGET (INITIALIZED) | 1 | 1 | INITIALIZED | [ФАКТ, трасса] |
| 7 | restore_snapshot(): восстановление версии K=10 VERBATIM; возвращает 10; **статус ОСТАЁТСЯ INITIALIZED — скрытой активации НЕТ** [L-2/L-4] | 10 | 2 | INITIALIZED | [ФАКТ, трасса] |
| 8 | Проверка восстановленного состояния и identity: identity конверта побитово == identity экземпляра (проверена самим restore — StateIntegrityError при чужом [S-3]); state_payload == payload конверта; return == K == 10 | 10 | 2 | INITIALIZED | [ФАКТ, трасса] |
| 9 | **Явный start()** (INITIALIZED→ACTIVE; H5-эквивалент — activate() [L-6]) | 10 | 2 | ACTIVE | [ФАКТ, трасса] |
| 10 | Подтверждение lifecycle status == ACTIVE (без него — N1: событие отклоняется) | 10 | 2 | ACTIVE | [ФАКТ, трасса] |
| 11 | Независимое восстановление VPM из СВОЕГО PositionJournal: recover() → RECOVERED; confirmed=(2, 10), applied=(2, 8) — НЕЗАВИСИМО (applied < confirmed допустимо; иллюстративные значения); H3 snapshot не источник/доказательство; подтверждённые OPENED/CLOSED/RESET_CLEARING повторно не применяются | — | 2 | — | [контракт, orchestration requirement] |
| 12 | RECOVERY_CONSISTENCY gate (после восстановления ОБЕИХ сторон): identity 8 полей; epoch (2 == 2); **K == J (10 == 10) точно**; оба recovery завершены; нет пропусков/конфликтных RESET/незавершённых операций → результат **RECOVERY_CONSISTENCY_PASSED** | 10 | 2 | — | [контракт, orchestration requirement] |
| 13 | Проверка всех условий допуска (§5) — все 11 условий выполнены | — | — | ACTIVE | [контракт + ФАКТ] |
| 14 | Обработка следующего обычного события: **K+1 = 11** (НЕ A+2 = 7); до явного start() событие отклонено (N1) | 11 | 2 | ACTIVE | [ФАКТ, трасса] |

Значения A=5/K=10 — фактический прогон на принятом коде; в
H7_3_4_CROSS_RECOVERY_CONSISTENCY_PROTOCOL §5 приведена эквивалентная
последовательность с иллюстративными числами A=100…K=104…K+1=105 (не
реальные значения H3). Дубликат event_id после восстановления
отклоняется H.3 (курсоры verbatim [S-5]; сценарий C ред. 1,
воспроизведён на базе 0d31d47).

## 4. Негативные lifecycle-случаи (фактические результаты прогона)

| # | Случай | Результат | Обоснование |
|---|---|---|---|
| N1 | Обычное событие ПОСЛЕ restore, ДО явного start() | **Отклонено**: InvalidLifecycleTransition «process_event: обработка событий допускается только в статусе ACTIVE; текущий статус INITIALIZED» | [L-3]: instance.py:405-407 |
| N2 | Повторный start() (статус уже ACTIVE) | **Отклонено**: InvalidLifecycleTransition «переход запрещён: ACTIVE --start-->?» | [L-5]: lifecycle.py:13; instance.py:326-328 |
| N3 | restore успешен, но start() не выполнен (активация пропущена) | События не допускаются (N1); orchestration обязан выполнить start()/activate() [L-6]; условие 4 §5 не доказано → fail-closed | §5 |
| N4 | start() неуспешен (из неподдерживаемого статуса) | Контролируемый отказ, статус НЕ изменяется (InvalidLifecycleTransition; activate() пробрасывает без обёртки); восстановление повторяется с корректной подготовкой RESTORE_TARGET | [L-6]: lifecycle_controller.py:88-99 |

## 5. Условия допуска после восстановления (§3.2 ТЗ H.7.3.4.1)

Обработка K+1 допускается ТОЛЬКО при ОДНОВРЕМЕННОМ выполнении всех
условий; любое недоказанное условие → fail-closed (доставка
запрещена; никаких автоматических переходов watermark, подмены
PositionJournal H3 snapshot или обхода lifecycle):

| # | Условие | Уровень проверки |
|---|---|---|
| 1 | H3 restore завершён успешно (restore_snapshot() вернул версию без исключения) | H3 API |
| 2 | H3 identity совпадает с требуемой (8 полей) | H3 restore (StateIntegrityError) + glue |
| 3 | H3 state_version == K (return value restore) | H3 API |
| 4 | **H3 lifecycle status == ACTIVE** (после ЯВНОГО start(); restore сам статус не меняет) | [L-2/L-6] |
| 5 | VPM recover завершён успешно из СВОЕГО PositionJournal (RECOVERED) | [контракт] |
| 6 | VPM recovery status допускает дальнейшую проверку (RECOVERED/RECOVERED_EMPTY; UNRECOVERED → stop) | [контракт] |
| 7 | VPM confirmed watermark == (epoch, K) | [контракт] |
| 8 | VPM applied watermark восстановлен НЕЗАВИСИМО (≤ confirmed; приравнивание запрещено) | [контракт] |
| 9 | Runtime identity, execution_run_id, instrument_id, definition/profile hashes и stream_epoch согласованы между H3 и VPM | glue |
| 10 | Нет пропущенных, неподтверждённых или конфликтующих событий (сплошность эпохи; CONFLICTING_RESET отсутствует) | glue + VPM |
| 11 | RECOVERY_CONSISTENCY gate завершился успешным результатом (**RECOVERY_CONSISTENCY_PASSED**) | glue (orchestration requirement) |

RECOVERED (VPM восстановлен из журнала) ≠ RECOVERY_CONSISTENCY_PASSED
(согласованность обеих сторон доказана) — РАЗНЫЕ статусы разных
уровней; восстановление не даёт права на обработку без гейта.
restore_snapshot() ≠ start(): восстановление подменяет состояние,
активация — отдельный явный переход [L-2/L-6].

## 6. Сценарии проверки (§3.3 ТЗ H.7.3.4.1)

| Сценарий | Следующее событие | Допуск |
|---|---|---|
| snapshot после нескольких событий (K=10) + restore + start + recover + gate PASSED | K+1 = 11 | **ДА** (§3, шаги 1-14) |
| restore в INITIALIZED (RESTORE_TARGET) | — | штатный путь [L-2] |
| явный start перед событием | K+1 | **ДА** (§3, шаги 9-10) |
| VPM восстановлен (RECOVERED), watermark'и совпадают | K+1 | **ДА** (при gate PASSED) |
| applied < confirmed при корректно восстановленной истории (applied=(2,8), confirmed=(2,10)) | K+1 | **ДА** — при confirmed==K и остальных условиях; приравнивание запрещено |
| VPM journal отсутствует | — | **НЕТ** — fail-closed (R4) |
| state_version не совпадает (J≠K) | — | **НЕТ** — fail-closed (R5/R6; без автоподгонки) |
| epoch не совпадает | — | **НЕТ** — fail-closed (R7) |
| identity не совпадает | — | **НЕТ** — H3 restore отклоняет (StateIntegrityError); glue fail-closed (R8) |
| restore успешен, но start() НЕ выполнен | K+1 | **НЕТ** — N1: InvalidLifecycleTransition (INITIALIZED); условие 4 §5 не выполнено |
| start() неуспешен | — | **НЕТ** — N4: отказ, статус не изменён; условия 4/11 не выполнены |
| восстановление VPM не завершено (UNRECOVERED/не выполнялось) | K+1 | **НЕТ** — fail-closed (R12; условия 5/6/11) |

## 7. Связь с другими документами

* Полный протокол согласования — H7_3_4_CROSS_RECOVERY_CONSISTENCY_
  PROTOCOL.md (ред. 2: RECOVERY_CONSISTENCY_PASSED, lifecycle-цепочка
  restore→start→ACTIVE); матрица сценариев — H7_3_4_RECOVERY_SCENARIO_
  MATRIX.md (ред. 2); сводка коррекций H.7.3.4.1 —
  H7_3_4_1_CORRECTION_REPORT.md; аудит согласованности —
  H7_3_4_CROSS_DOCUMENT_AUDIT.md (ред. 2).
* Факты ред. 1 (база b8d7314) сохраняются: код идентичен; правило
  A+2 действует ТОЛЬКО для сценария A (первый OPEN→подтверждение
  переход эпохи без snapshot-восстановления; H7_3_3_RESET_VERSION_
  TRACE.md, аннотация H.7.3.4).
