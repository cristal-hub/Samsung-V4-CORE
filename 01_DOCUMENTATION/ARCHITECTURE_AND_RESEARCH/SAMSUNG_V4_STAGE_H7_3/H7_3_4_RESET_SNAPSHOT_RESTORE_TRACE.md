# SAMSUNG V4 — STAGE H.7.3.4.2
# H7_3_4_RESET_SNAPSHOT_RESTORE_TRACE — ФАКТИЧЕСКАЯ ТРАССИРОВКА RESET / SNAPSHOT / RESTORE / START / RECOVERY В H.3 (CORRECTION-1, ред. 3 — каноническая последовательность)

**Дата:** 2026-12-03 (стадия H.7.3.4.2 — Final Targeted Documentation
Correction & Delivery Recovery: завершение H.7.3.4.1; DOCUMENTATION
ONLY / ARCHITECTURE ONLY — ноль кода, ноль тестов).
**База:** `d9aa32e4032a00f2758e1b4c3b320b1cbf757d0b` (фактический HEAD
origin/main; = интегрированная поставка H.7.3.4.1 — все 16 файлов
побайтово идентичны доставленному набору; коммит 2994634 идентичен
0d31d47/H.7.3.4 — проверено пустым git diff). Исходная архитектурная
база H.7.3.4: `0d31d474607f50c91c62e84302e3dee17f7d37d0`; предыдущая
версия H.7.3.3: `b8d7314d3ba01ba9b75c13edab6058009bc73b7f`.
**Назначение (ред. 3):** последовательность восстановления приведена к
КАНОНИЧЕСКОЙ модели H.7.3.4.2 (14 шагов; шаги 11-13 разделены:
восстановление VPM из СВОЕГО журнала → ОТДЕЛЬНОЕ восстановление
confirmed и applied watermark → RECOVERY_CONSISTENCY gate); таблица
fail-closed сценариев дополнена до полного перечня ТЗ (snapshot
отсутствует/повреждён; журнал VPM отсутствует/повреждён; instance не
достиг ACTIVE; пропуски/неподтверждённые события — явные строки).
Ред. 2 (H.7.3.4.1) исправила главное: restore НЕ активирует
экземпляр — явный start() обязателен; в ред. 3 это сохранено.

---

## 1. Метод исследования

1. Чтение кода принятых стадий на базе d9aa32e (код H.3/H.5 не
   менялся с 0d31d47 — координаты сохраняются; §2).
2. Динамическая трассировка: скрипт импортирует ПРИНЯТЫЙ H.3
   RuntimeInstance (фикстуры H.3), прогоняет полную
   lifecycle-последовательность сценария B и негативные случаи N1/N2,
   печатает (state_version, stream_epoch, lifecycle_status) после
   КАЖДОЙ операции; инварианты проверены assert'ами. Скрипт сохранён
   вне репозитория (scripts/h7341_trace.py у исполнителя; в поставку
   не входит — не документ стадии).

## 2. Факты lifecycle-кода (база d9aa32e; код идентичен 0d31d47)

Факты K-1…K-15 жизненного цикла и факты snapshot/restore S-1…S-10
(ред. 1/2) действуют. Ключевые snapshot-факты: конверт
{snapshot_schema_version, identity (8 иммутабельных полей),
lifecycle_status, state-payload} со штампом целостности [S-1];
restore ТОЛЬКО в INITIALIZED, identity побитово, состояние VERBATIM,
возвращает восстановленную версию [S-3]; trace не очищается и записи
restore не создаёт [S-4]; курсоры/processed_event_ids вербатимно —
дубликаты отклоняются H.3 [S-5]; cross-epoch restore откатывает эпоху
verbatim (опасный путь) [S-6]; restore не вызывается компонентами
H.5 — orchestration/владелец [S-7]. Lifecycle-факты (ред. 2):

| # | Факт | Координата |
|---|---|---|
| L-1 | Таблица переходов единственная и явная: `INITIALIZED --start--> ACTIVE`; любой переход вне таблицы — InvalidLifecycleTransition (неявные переходы запрещены) | strategy_runtime/lifecycle.py:5-25 |
| L-2 | Политика восстановления: restore ТОЛЬКО в подготовленный экземпляр RESTORE_TARGET_STATUS = INITIALIZED (CREATED→initialize()); снапшоты строго из {INITIALIZED, ACTIVE, PAUSED}; **после restore из ACTIVE/PAUSED-снапшота экземпляр ОСТАЁТСЯ в INITIALIZED, активация — явным start()** (для PAUSED start() эквивалентен resume; неявного изменения жизненного цикла НЕТ) | lifecycle.py:35-46 |
| L-3 | Обработка событий допускается ТОЛЬКО в статусе ACTIVE: process_event в INITIALIZED (в т.ч. сразу после restore) отклоняется InvalidLifecycleTransition | instance.py:405-407; трасса §4, N1 |
| L-4 | restore не выполняет скрытый переход в ACTIVE и не создаёт записей в execution_trace (статус после restore — INITIALIZED; вербатимно подменяется ТОЛЬКО state) | instance.py:688-756; трасса §3, шаг 7 |
| L-5 | Повторный start() (уже ACTIVE) — InvalidLifecycleTransition; «частично активированных» экземпляров не существует | lifecycle.py:13; instance.py:326-328; трасса §4, N2 |
| L-6 | H5-эквивалент явной активации — `RuntimeLifecycleController.activate()` (единственное место orchestration для start()): предусловие lifecycle_status == INITIALIZED, затем instance.start() (атомарный переход instance.py:326-328); ошибки H.3 InvalidLifecycleTransition пробрасываются БЕЗ обёртки (активация CREATED/PAUSED/FAILED/RESET и повторная активация — контролируемый отказ, статус не изменяется) | runtime_orchestration/lifecycle_controller.py:79-104 |

## 3. Каноническая последовательность восстановления (14 шагов; ред. 3)

Шаги 1-10 подтверждены динамической трассировкой кода H.3 (все
значения — фактический прогон); шаги 11-13 — контрактно-оркестрационные
(VPM-контракт H.7.3; orchestration requirement — runtime VPM в этой
документальной стадии не существует); шаг 14 подтверждён трассой
после шагов 1-10 и допускается ТОЛЬКО после успешного gate (шаг 13).

| Шаг | Операция | state_version | Эпоха | Статус | Уровень |
|---|---|---|---|---|---|
| 1 | RESET принят (RESET_REQUESTED при эпохе 1, версия 5) → якорь A, статус RESET | 5 (A) | 2 | RESET | [ФАКТ, трасса] |
| 2 | Создана новая stream_epoch (смежность +1: 1→2); VPM on_reset: confirmed:="OPEN", applied:=None, якорь A | — | 2 | RESET | [ФАКТ + контракт] |
| 3 | Выполнен initialize() — обязательный; получен state_version A+1 | 6 | 2 | INITIALIZED | [ФАКТ, трасса] |
| 4 | Обработаны события новой эпохи: первое == A+2 = 7 (сценарий A до точки восстановления), далее 8, 9, 10 | 7→10 | 2 | ACTIVE | [ФАКТ, трасса] |
| 5 | Сформирован H3 snapshot на версии K: конверт {schema, identity (8 полей), lifecycle_status=ACTIVE, state{state_version=10, эпоха 2, курсоры, processed_event_ids}} | 10 (K) | 2 | ACTIVE | [ФАКТ, трасса] |
| 6 | Подготовлен target H3 RuntimeInstance в состоянии INITIALIZED: CREATED→initialize() | 1 | 1 | INITIALIZED | [ФАКТ, трасса] |
| 7 | Выполнен restore_snapshot(): восстановление версии K=10 VERBATIM; возвращает 10; **статус ОСТАЁТСЯ INITIALIZED — restore НЕ вызывает start() и скрытой активации НЕТ** [L-2/L-4] | 10 | 2 | INITIALIZED | [ФАКТ, трасса] |
| 8 | Проверены runtime identity, instrument identity, execution identity, definition/profile identity (8 иммутабельных полей: runtime_instance_id, strategy_id, strategy_version, definition_hash, profile_id, profile_version, instrument_id, execution_run_id — побитово; StateIntegrityError при чужом [S-3]) и восстановленный state_version K (return == 10) | 10 | 2 | INITIALIZED | [ФАКТ, трасса] |
| 9 | **Явно вызван start()** (INITIALIZED→ACTIVE; H5-эквивалент — activate() [L-6]) | 10 | 2 | ACTIVE | [ФАКТ, трасса] |
| 10 | **Подтверждено состояние ACTIVE** (lifecycle_status == ACTIVE; без него событие отклоняется — N1) | 10 | 2 | ACTIVE | [ФАКТ, трасса] |
| 11 | VPM восстанавливает СОБСТВЕННОЕ состояние ИСКЛЮЧИТЕЛЬНО из СВОЕГО append-only PositionJournal: recover() → позиционные переходы, диагностики, реестры, якорь A, статус эпохи → RECOVERED (подтверждённые OPENED/CLOSED/RESET_CLEARING повторно не применяются; H3 snapshot не источник/доказательство) | — | 2 | — | [контракт, orchestration requirement] |
| 12 | ОТДЕЛЬНО восстановлены confirmed watermark и applied watermark из того же журнала: confirmed=(2, 10), applied=(2, 8) — НЕЗАВИСИМЫЕ значения (applied ≤ confirmed; иллюстративные значения; приравнивание запрещено) | — | 2 | — | [контракт, orchestration requirement] |
| 13 | Выполнен RECOVERY_CONSISTENCY (gate): identity 8 полей; epoch (2 == 2); **state_version: K == J РОВНО (10 == 10)**; оба watermark согласованы с H3 (confirmed == (эпоха, K)); оба recovery завершены; нет пропусков/конфликтных RESET/незавершённых операций → успешный результат **RECOVERY_CONSISTENCY_PASSED** (полный перечень условий допуска — §5) | 10 | 2 | — | [контракт, orchestration requirement] |
| 14 | **Только после успешного прохождения gate** разрешается обработка следующего обычного события: **K+1 = 11** (НЕ A+2 = 7); до явного start() событие отклонено (N1) | 11 | 2 | ACTIVE | [ФАКТ, трасса] |

Значения A=5/K=10 — фактический прогон на принятом коде; в
H7_3_4_CROSS_RECOVERY_CONSISTENCY_PROTOCOL §5 приведена эквивалентная
последовательность с иллюстративными числами A=100…K=104…K+1=105 (не
реальные значения H3). Дубликат event_id после восстановления
отклоняется H.3 (курсоры verbatim [S-5]; сценарий C ред. 1).

## 4. Негативные lifecycle-случаи (фактические результаты прогона)

| # | Случай | Результат | Обоснование |
|---|---|---|---|
| N1 | Обычное событие ПОСЛЕ restore, ДО явного start() | **Отклонено**: InvalidLifecycleTransition «process_event: обработка событий допускается только в статусе ACTIVE; текущий статус INITIALIZED» | [L-3]: instance.py:405-407 |
| N2 | Повторный start() (статус уже ACTIVE) | **Отклонено**: InvalidLifecycleTransition «переход запрещён: ACTIVE --start-->?» | [L-5]: lifecycle.py:13; instance.py:326-328 |
| N3 | restore успешен, но start() не выполнен (активация пропущена) | События не допускаются (N1); orchestration обязан выполнить start()/activate() [L-6]; условие 4 §5 не доказано → fail-closed | §5; матрица R17 |
| N4 | start() неуспешен (из неподдерживаемого статуса) | Контролируемый отказ, статус НЕ изменяется (InvalidLifecycleTransition; activate() пробрасывает без обёртки); восстановление повторяется с корректной подготовкой RESTORE_TARGET | [L-6]: lifecycle_controller.py:88-99; матрица R18 |

## 4a. Полный перечень fail-closed сценариев восстановления (§4 ТЗ H.7.3.4.2)

**Ни один из перечисленных сценариев не приводит к автоматическому
разрешению K+1** — доставка запрещена до устранения причины (никаких
автоматических переходов watermark, подмены PositionJournal H3
snapshot или обхода lifecycle):

| # | Сценарий | Поведение (fail-closed) | Источник/ссылка |
|---|---|---|---|
| F-1 | start() не вызван после restore | Экземпляр остаётся INITIALIZED; любое событие → InvalidLifecycleTransition (N1); гейт не проходит (условие 4 §5) | instance.py:405-407; матрица R17 |
| F-2 | start() завершился ошибкой | InvalidLifecycleTransition; статус НЕ изменён; восстановление повторяется с корректной подготовкой RESTORE_TARGET | lifecycle.py:13; lifecycle_controller.py:88-99; матрица R18 |
| F-3 | instance не достиг ACTIVE | Условие 4 §5 (lifecycle_status == ACTIVE) не доказано → RECOVERY_CONSISTENCY_UNPROVEN; доставка запрещена (F-12 протокола) | [L-2/L-6]; PROTOCOL §2 C-7 |
| F-4 | H3 snapshot отсутствует | Восстановление невозможно (нет конверта) — H3-сторона BLOCK (матрица, случай 8); K недостижим; delivery ждёт корректный snapshot | матрица, случай 8 |
| F-5 | H3 snapshot повреждён | restore отклоняется контролируемой ошибкой (StateIntegrityError при несоответствии identity/штампа; валидация схемы конверта) — матрица, случай 11; без изменения статуса target | instance.py:688-756; матрица, случай 11 |
| F-6 | VPM PositionJournal отсутствует | recover невозможен → UNRECOVERED (RECOVERED_EMPTY только для legitimately-пустого журнала с якорем эпохи); доставка запрещена (R4) | матрица, случай 1; IDEMPOTENCY §4 |
| F-7 | VPM PositionJournal повреждён | recover невозможен → UNRECOVERED (дефект журнала; digest-несоответствие); «додумывание» запрещено (PD-13) | матрица, случай 2; IDEMPOTENCY §4 |
| F-8 | identity mismatch (любое из 8 полей) | H3 restore отклоняет (StateIntegrityError, побитовая проверка [S-3]); glue fail-closed (R8) | instance.py:688-756; матрица, случай 6 |
| F-9 | epoch mismatch (snapshot ≠ VPM / ≠ stream) | EPOCH_MISMATCH — контролируемый отказ; событие не допускается (R7) | матрица, случаи 5/9/15 |
| F-10 | state_version mismatch | J < K или K < J → RECOVERY_CONSISTENCY_UNPROVEN; БЕЗ автоподгонки/автоотката watermark (R5/R6) | матрица, случаи 3/4 |
| F-11 | confirmed watermark ≠ восстановленный H3 state_version | J ≠ K точно → RECOVERY_CONSISTENCY_UNPROVEN (fail-closed; R5/R6; F-10 — та же проверка со стороны watermark) | PROTOCOL §2 C-4/C-5 |
| F-12 | Пропуски или неподтверждённые события | Сплошность эпохи нарушена: GAP_DETECTED (первый advance после восстановления ≠ confirmed+1) или holes в journal → RECOVERY_CONSISTENCY_UNPROVEN (условие 10 §5) | матрица, случай 14; IDEMPOTENCY §4 |

## 5. Условия допуска после восстановления (§3.2 ТЗ H.7.3.4.1; без изменений в ред. 3)

Обработка K+1 допускается ТОЛЬКО при ОДНОВРЕМЕННОМ выполнении всех
условий; любое недоказанное условие → fail-closed (см. §4a):

| # | Условие | Уровень проверки |
|---|---|---|
| 1 | H3 restore завершён успешно (restore_snapshot() вернул версию без исключения) | H3 API |
| 2 | H3 identity совпадает с требуемой (8 полей: runtime/instrument/execution/definition-profile identity) | H3 restore (StateIntegrityError) + glue |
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

## 6. Сценарии проверки (§3.3 ТЗ H.7.3.4.1; дополнены ред. 3)

| Сценарий | Следующее событие | Допуск |
|---|---|---|
| snapshot после нескольких событий (K=10) + restore + start + recover + gate PASSED | K+1 = 11 | **ДА** (§3, шаги 1-14) |
| restore в INITIALIZED (RESTORE_TARGET) | — | штатный путь [L-2] |
| явный start перед событием | K+1 | **ДА** (§3, шаги 9-10) |
| VPM восстановлен (RECOVERED), watermark'и совпадают | K+1 | **ДА** (при gate PASSED) |
| applied < confirmed при корректно восстановленной истории (applied=(2,8), confirmed=(2,10)) | K+1 | **ДА** — при confirmed==K и остальных условиях; приравнивание запрещено |
| VPM journal отсутствует | — | **НЕТ** — fail-closed (F-6/R4) |
| VPM journal повреждён | — | **НЕТ** — fail-closed (F-7; матрица, случай 2) |
| H3 snapshot отсутствует | — | **НЕТ** — fail-closed (F-4; матрица, случай 8) |
| H3 snapshot повреждён | — | **НЕТ** — fail-closed (F-5; матрица, случай 11) |
| state_version не совпадает (J≠K) | — | **НЕТ** — fail-closed (F-10/R5/R6; без автоподгонки) |
| epoch не совпадает | — | **НЕТ** — fail-closed (F-9/R7) |
| identity не совпадает | — | **НЕТ** — H3 restore отклоняет (StateIntegrityError); glue fail-closed (F-8/R8) |
| restore успешен, но start() НЕ выполнен | K+1 | **НЕТ** — N1: InvalidLifecycleTransition (INITIALIZED); условие 4 §5 не выполнено (F-1/R17) |
| start() неуспешен | — | **НЕТ** — N4: отказ, статус не изменён; условия 4/11 не выполнены (F-2/R18) |
| instance не достиг ACTIVE | K+1 | **НЕТ** — F-3: условие 4 §5 не доказано → RECOVERY_CONSISTENCY_UNPROVEN |
| восстановление VPM не завершено (UNRECOVERED/не выполнялось) | K+1 | **НЕТ** — fail-closed (F-6/F-7/R12; условия 5/6/11) |
| пропуски/неподтверждённые события | K+1 | **НЕТ** — fail-closed (F-12; GAP_DETECTED; условие 10) |

## 7. Связь с другими документами

* Полный протокол согласования — H7_3_4_CROSS_RECOVERY_CONSISTENCY_
  PROTOCOL.md (ред. 2: RECOVERY_CONSISTENCY_PASSED, lifecycle-цепочка
  restore→start→ACTIVE); матрица сценариев — H7_3_4_RECOVERY_SCENARIO_
  MATRIX.md (ред. 2); сводка коррекций H.7.3.4.1 (доставка H.7.3.4.2) —
  H7_3_4_1_CORRECTION_REPORT.md; аудит согласованности —
  H7_3_4_CROSS_DOCUMENT_AUDIT.md (ред. 3).
* Факты ред. 1/2 (базы b8d7314/0d31d47) сохраняются: код идентичен;
  правило A+2 действует ТОЛЬКО для сценария A (первый OPEN→
  подтверждение переход эпохи без snapshot-восстановления;
  H7_3_3_RESET_VERSION_TRACE.md, аннотация H.7.3.4).
