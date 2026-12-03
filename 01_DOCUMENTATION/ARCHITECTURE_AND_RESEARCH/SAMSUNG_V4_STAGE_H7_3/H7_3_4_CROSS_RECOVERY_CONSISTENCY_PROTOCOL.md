# SAMSUNG V4 — STAGE H.7.3.4.1
# H7_3_4_CROSS_RECOVERY_CONSISTENCY_PROTOCOL — СОГЛАСОВАННОЕ ВОССТАНОВЛЕНИЕ H3 RUNTIME / VPM / EVENT STREAM (CORRECTION-2, ред. 2)

**Дата:** 2026-12-02 (стадия H.7.3.4.1 — Targeted Correction:
Snapshot-Restore Lifecycle Trace, Change Report & Cross-Document
Consistency; DOCUMENTATION ONLY / ARCHITECTURE ONLY).
**База:** `0d31d474607f50c91c62e84302e3dee17f7d37d0` (H.7.3.4).
Предыдущая архитектурная база: b8d7314 (H.7.3.3).
**Ред. 2 (H.7.3.4.1):** (а) явная lifecycle-цепочка —
restore_snapshot() НЕ активирует экземпляр (после restore —
INITIALIZED); обработка продолжается ТОЛЬКО после явного start()
(INITIALIZED→ACTIVE, [L-2/L-6] TRACE ред. 2) и подтверждения ACTIVE;
(б) успешный результат гейта получил явное имя
**RECOVERY_CONSISTENCY_PASSED**, отличённое от RECOVERED (восстановлен
VPM) — два разных статуса разных уровней.
**Назначение:** формальный протокол согласования трёх состояний после
восстановления — (1) H3 RuntimeInstance (восстановлен из snapshot),
(2) H7.3 VPM (восстановлен через recover() из собственного append-only
PositionJournal), (3) event stream, продолжающий поступать. Определяет
точные условия безопасного продолжения и fail-closed остановки.
НЕ новая архитектура VPM: исправление доказательства H.7.3.3 и
согласование существующих контрактов. Факты кода —
H7_3_4_RESET_SNAPSHOT_RESTORE_TRACE.md; матрица сценариев —
H7_3_4_RECOVERY_SCENARIO_MATRIX.md.

---

## 1. Два сценария (CORRECTION-1 — разделение)

### 1.1. Сценарий A — обычный RESET без восстановления snapshot

1. Текущая эпоха E; RESET создаёт эпоху E+1 [ФАКТ instance.py:575-596,
   379-390].
2. ResetNotice содержит state_version_after = A [ФАКТ notices.py:108-115].
3. VPM принимает notice (on_reset): epoch := E+1 (смежность +1);
   reset_version_anchor := A; confirmed := "OPEN"; applied := None.
4. H3 выполняет обязательный initialize() — потребляет A+1, эпоху
   сохраняет [ФАКТ instance.py:307-311; lifecycle.py:33-34/70-71].
5. Первое обычное событие получает **A+2** (правило сценария A)
   [ФАКТ; трассировка H7_3_4_RESET_SNAPSHOT_RESTORE_TRACE §4, шаги
   4-6].
6. VPM принимает его через advance() (первый OPEN→подтверждение
   переход эпохи); последующие события — строго confirmed+1.

**Формула H.7.3.3 «первое событие эпохи == A+2» действует ТОЛЬКО в
этом сценарии** — для первого подтверждения эпохи, у которой
confirmed == "OPEN" (ни одного подтверждённого обычного события).

### 1.2. Сценарий B — snapshot после нескольких событий новой эпохи

1. RESET (якорь A) → initialize → A+1 → обычные события
   A+2, A+3, …, K (все подтверждены VPM: journal confirmed = (E+1, K)).
2. H3 создаёт snapshot, содержащий фактическую версию K [ФАКТ S-1/S-2:
   конверт несёт state_version = K, эпоху, курсоры, блоки].
3. H3 восстанавливается из snapshot по публичному контракту:
   `restore_snapshot()` заменяет состояние VERBATIM и возвращает K
   [ФАКТ S-3]; эпоха сохраняется (снапшот этой же эпохи); **статус
   ОСТАЁТСЯ INITIALIZED — restore НЕ активирует экземпляр** [L-2/L-4].
3b. **Явный start()** (INITIALIZED→ACTIVE; H5-эквивалент — activate()
   [L-6]) и подтверждение lifecycle_status == ACTIVE — обязательное
   звено до обработки событий (событие в INITIALIZED отклоняется
   InvalidLifecycleTransition [L-3]; TRACE ред. 2 §4 N1/N2).
4. VPM восстанавливается через recover() из СВОЕГО append-only
   PositionJournal: переходы + диагностики + ОБА watermark'а
   (confirmed = (E+1, K), applied = (E+1, M), M ≤ K) + якорь A +
   статус эпохи — бит-в-бит [контракт IDEMPOTENCY §4; PD-13].
5. После восстановления ОБЕИХ сторон и прохождения гейта (§2, успех —
   RECOVERY_CONSISTENCY_PASSED) поступает следующее обычное событие.

**Главное правило (CORRECTION-1):** в этом сценарии НЕЛЬЗЯ требовать
A+2 от следующего события, если RuntimeInstance восстановлен на
версии K. Следующее событие проверяется относительно
**восстановленного подтверждённого watermark**, а не относительно
исходного RESET-якоря: следующее событие == **K+1** (K > A+1 —
штатно). A+2 остаётся правилом только сценария A (§1.1).

## 2. Каноническое условие восстановления (RECOVERY_CONSISTENCY gate)

Возобновление доставки/обработки событий после restore+recover
допустимо ТОЛЬКО при выполнении ВСЕХ условий (гейт выполняется
glue/оркестрацией на ПУБЛИЧНЫХ API до возобновления доставки;
[ФАКТ S-7 — restore не входит в orchestration H.5, это решение
владельца]):

| # | Условие | Источник проверки (публичные API) |
|---|---|---|
| C-1 | runtime_instance_id совпадает (H3 snapshot ↔ VPM slot) | H3: identity конверта/валидация restore [S-1/S-3(в)]; VPM: slot-ключ зеркалируется от manager [ФАКТ manager.py:194-195; PD-19] |
| C-2 | execution_run_id и instrument_id совпадают | те же поля identity [S-1]; VPM slot-ключ (rid, instrument, run) |
| C-3 | definition_hash и profile identity согласованы | H3 restore сам отклоняет чужой identity (StateIntegrityError) [S-3(в)]; glue сверяет определение прогона с определением, на котором строился VPM-экземпляр |
| C-4 | stream_epoch совпадает: H3 restored event_stream_epoch == VPM текущая эпоха | H3: state_payload()["event_stream_epoch"] / payload конверта [S-2/S-10]; VPM: state_snapshot() (freshness.stream_epoch) |
| C-5 | **H3 restored state_version == VPM confirmed watermark version — ТОЧНОЕ РАВЕНСТВО (K == J)** | H3: возвращаемое значение restore_snapshot() [S-3(д)] или state_payload()["state_version"]; VPM: state_snapshot() (confirmed watermark) |
| C-6 | VPM recover() завершён успешно (RECOVERED); журнал полон | recover() — контракт IDEMPOTENCY §4; до завершения — UNRECOVERED (fail-closed) |
| C-7 | H3 restore завершён без ошибки; экземпляр приведён в ACTIVE ЯВНЫМ start()/activate() (restore сам активации не выполняет — после restore статус INITIALIZED [L-2]) | restore_snapshot() возвращает версию без исключения; lifecycle_status == ACTIVE после start() [ФАКТ lifecycle.py:13/35-46; instance.py:326-328; lifecycle_controller.py:79-104] |
| C-8 | Нет пропущенного или неподтверждённого события внутри эпохи | сплошность журнала VPM (confirmed+1-цепочка от A+2 или от восстановления); частичность журнала → UNRECOVERED |
| C-9 | Нет конфликтующего RESET: якорь/эпоха журнала VPM согласованы с notice-цепочкой; повторный notice той же эпохи с ДРУГИМ якорем → CONFLICTING_RESET (fail-closed) | on_reset-правила (протокол §6/§5 F-11) |
| C-10 | Нет незавершённой операции, которая могла изменить позицию, но не попала в журнал | атомарность журналирования VPM: переход фиксируется ОДНОЙ записью вместе с применением; «половинного» применения не существует (PD-13; IDEMPOTENCY §4.4) |

**Способ сравнения C-5 (точный):** сравниваются ПАРЫ, а не числа:
(H3: state_version = K, event_stream_epoch = E+1, identity) ↔
(VPM: confirmed = (E+1, K), идентичность slot'а). Совпадение ТОЛЬКО
числа K при несовпадении эпохи/identity — НЕ считается
согласованностью (условия C-1/C-2/C-4 обязательны отдельно).

## 3. Правила несовпадения версий (без автоподгонки)

| Ситуация | Вердикт | Обоснование |
|---|---|---|
| K == J (H3 restored == VPM confirmed) | **ПРОДОЛЖЕНИЕ допустимо** (при выполнении C-1…C-10): следующее событие == K+1 | оба компонента отражают одну и ту же обработанную границу потока |
| K > J (snapshot впереди журнала: H3 обработал события J+1..K, VPM их не подтвердил) | **BLOCK — fail-closed; АВТОМАТИЧЕСКИЙ ПЕРЕСКОК VPM до K ЗАПРЕЩЁН** | подтверждения J+1..K утрачены; позиционные эффекты этих событий неизвестны VPM; «подгонка» watermark скрыла бы потерю |
| K < J (журнал впереди snapshot: VPM подтвердил до J, snapshot несёт K < J) | **BLOCK — fail-closed; АВТОМАТИЧЕСКИЙ ОТКАТ VPM до K ЗАПРЕЩЁН** | snapshot устарел относительно журнала: версии J..K+1 уже подтверждены и их позиционные эффекты в журнале; восстановление устаревшего H3-состояния создало бы повторную обработку подтверждённых версий |
| Противоречие любых сведений (identity/epoch/version) | **BLOCK — fail-closed (RECOVERY_CONSISTENCY_UNPROVEN)** | нельзя подменять отсутствие доказательства предположением |

Блокировка снимается ТОЛЬКО внешним RESET (даёт новую эпоху, якорь и
чистое открытие эпохи в VPM) либо новым полным согласованным
восстановлением (полный журнал + свежий согласованный snapshot).
Ни в одном fail-closed сценарии не допускается автоматическое
продолжение с потерей истории.

## 4. Первый event после restore (правило)

Если (i) восстановленный H3 state_version = K; (ii) H3 lifecycle
status == ACTIVE (после ЯВНОГО start() [L-2/L-6]); (iii) VPM confirmed
watermark = (та же эпоха, K); (iv) identity совпадает (C-1…C-3);
(v) recovery VPM завершён успешно (RECOVERED) и гейт C-1…C-10
завершён успешным результатом (**RECOVERY_CONSISTENCY_PASSED**) — то
следующий обычный event обязан иметь версию **K+1**:
advance(K+1) == confirmed+1 — штатная mid-epoch непрерывность.
Правило работает при любом K > A+1 (в т.ч. K ≫ A+2). Дубль K —
идемпотентный no-op (F-2); K+2 и далее — GAP_DETECTED (F-1).
A+2 остаётся правилом ТОЛЬКО сценария A.

Двухуровневая проверка: (уровень 1, glue) гейт C-1…C-10 до
возобновления доставки; (уровень 2, VPM) первый advance обязан быть
confirmed+1 — VPM проверяет это независимо от glue (собственный
журнал). Если glue не может выполнить гейт (недоступны публичные
данные какой-либо стороны) → RECOVERY_CONSISTENCY_UNPROVEN —
доставка запрещена; это явная архитектурная зависимость, а не
«формула по умолчанию». Статусы различаются: RECOVERED/RECOVERED_EMPTY
— восстановлен VPM (recover() завершён); **RECOVERY_CONSISTENCY_
PASSED** — гейт согласованности ОБЕИХ сторон пройден (право на
обработку); RECOVERY_CONSISTENCY_UNPROVEN — гейт не пройден/невыполним
(fail-closed). RECOVERED не даёт права на обработку без
RECOVERY_CONSISTENCY_PASSED и подтверждённого ACTIVE.

## 5. Кросс-recovery трасса (обязательный сценарий; иллюстративные числа)

Условные числа для иллюстрации протокола (не реальные значения H3):
RESET A = 100; initialize = 101; события = 102, 103, 104;
snapshot = 104; restore = 104; VPM recover = confirmed 104,
applied 102; следующий event = 105.

| Шаг | H3 lifecycle | H3 state_version | Эпоха | VPM confirmed | VPM applied | Ожидаемый результат |
|---|---|---|---|---|---|---|
| 1 | ACTIVE, эпоха E, версия 99 | 99 | E | (E, 99) | (E, 99) | штатный поток |
| 2 | RESET_REQUESTED обработан; статус RESET | **100 (=A)** | E+1 | «OPEN» (эпоха E+1), якорь 100 | None | on_reset: RESET_CLEARING при открытой позиции; журнал сохранён |
| 3 | initialize() [обязательный] | 101 | E+1 | «OPEN» | None | glue reinitialize (R-5) |
| 4 | activate() → ACTIVE | 101 | E+1 | «OPEN» | None | glue activate |
| 5 | обычное событие (первое эпохи) | **102 = A+2** | E+1 | (E+1, 102) | (E+1, 102) | advance(102): OPEN→подтверждение (сценарий A); apply OPENED → applied = 102 |
| 6 | обычное событие | 103 | E+1 | (E+1, 103) | **(E+1, 102)** | advance(103) OK; Risk Gate запретил / EXIT при FLAT → applied НЕ двигается |
| 7 | обычное событие | 104 | E+1 | (E+1, 104) | (E+1, 102) | advance(104) OK; без state-changing перехода |
| 8 | snapshot() снят (ACTIVE) | 104 | E+1 | (E+1, 104) | (E+1, 102) | конверт: identity, lifecycle_status=ACTIVE, state{state_version=104, epoch=E+1, …} |
| 9 | — сбой/перезапуск — | — | — | — | — | |
| 10 | initialize() свежего экземпляра | 1 | 1 | — | — | подготовка RESTORE_TARGET (INITIALIZED) |
| 11 | restore_snapshot(envelope) | **104 (verbatim)** | E+1 | — | — | возвращает 104; identity/эпоха конверта сохранены; журнал H3 не очищен; **статус ОСТАЁТСЯ INITIALIZED — активации НЕТ** [L-2] |
| 12 | **Явный start()** → подтверждение ACTIVE | 104 | E+1 | — | — | lifecycle.py:13/35-46; H5-эквивалент activate() [L-6]; без него событие отклоняется (N1) |
| 13 | recover() VPM из PositionJournal | — | — | **(E+1, 104)** | **(E+1, 102)** | RECOVERED: переходы, диагностики, ОБА watermark'а, якорь 100 — бит-в-бит; НЕЗАВИСИМО |
| 14 | **RECOVERY_CONSISTENCY gate (glue)** | 104 (ACTIVE) | E+1 | (E+1, 104) | (E+1, 102) | C-1…C-10: identity ✓, epoch ✓, **K=104 == J=104** ✓, ACTIVE ✓ → **RECOVERY_CONSISTENCY_PASSED** |
| 15 | следующее обычное событие | **105 = K+1** | E+1 | (E+1, 105) | по вердикту | advance(105) == confirmed+1 ✓; НЕ A+2 |

**Почему applied (102) < confirmed (104) — ДОПУСТИМО:** события 103 и
104 были ОБРАБОТАНЫ и ПОДТВЕРЖДЕНЫ (confirmed двигается advance'ом —
факт обработки конвейером), но не привели к state-changing
позиционному переходу (например, вердикт Risk Gate «запрещено»,
EXIT при FLAT → EXIT_IGNORED, диагностический отказ цены). applied
двигается ТОЛЬКО успешным state-changing apply (CORRECTION-2 H.7.3.3),
поэтому он честно отражает последнюю позиционную мутацию (102).
**Искусственно приравнивать applied к confirmed ЗАПРЕЩЕНО** — это
фальсифицировало бы историю позиционных операций. Оба watermark
восстанавливаются ИЗ ЖУРНАЛА независимо и в своих значениях
(шаг 13); инвариант applied ≤ confirmed сохраняется.

## 6. Разделение ответственности (append-only journal ↔ snapshot)

| Правило | Обоснование |
|---|---|
| H3 snapshot восстанавливает ТОЛЬКО состояние RuntimeInstance (версия, эпоха, курсоры, блоки, processed_event_ids) | [ФАКТ S-2/S-3]; snapshot не содержит и не может содержать позиционного состояния VPM |
| VPM PositionJournal восстанавливает ТОЛЬКО виртуальную позицию, агрегаты, ОБА watermark'а, якорь эпохи, реестры | PD-13; recover() — детерминированный replay СВОЕГО журнала |
| H3 snapshot НЕ заменяет VPM journal; наличие H3 snapshot НЕ является доказательством восстановления VPM | разные состояния; счёт snapshot'а ≠ счёт подтверждений |
| VPM journal НЕ заменяет H3 snapshot; восстановление VPM НЕ является доказательством восстановления H3 | VPM не знает блок-состояний H.3 |
| Нельзя восстанавливать один компонент из неполных данных другого | §3: любое несоответствие → fail-closed |
| Нельзя очищать append-only журнал при RESET (обе стороны: trace H.3 — append-only [S-4]; PositionJournal VPM — append-only, PD-13) | история переживает сброс |
| Нельзя повторно выполнять уже подтверждённые OPENED/CLOSED/RESET_CLEARING операции при replay | state-registry + терминальность (PD-17); replay перепроверяет, не применяет повторно |
| recover() воспроизводит состояние VPM детерминированно и бит-в-бит | N-23; порядок и хеши элементов журнала фиксированы |
| После recover() состояние VPM == последнему подтверждённому журналом состоянию; новые сигналы обрабатываются только после прохождения гейта §2 | иначе — RECOVERY_CONSISTENCY_UNPROVEN |
| **execution_trace() H.3 НЕ используется как замена PositionJournal** | [ФАКТ S-9]: другой предмет (исполнение блоков vs позиционные переходы/watermark'и); восстановление H3 snapshot не приводит к неявному повторному исполнению событий (restore не проигрывает поток — он подменяет состояние verbatim [S-3]) |

## 7. Fail-closed статус при недостаточности публичных контрактов

**RECOVERY_CONSISTENCY_UNPROVEN** — явный fail-closed статус: гейт
§2 не выполнен (или невыполним из доступных публичных данных) →
доставка/обработка событий ЗАПРЕЩЕНА до разрешения (внешний RESET
или новое полное согласованное восстановление). Статус фиксируется
в журнале VPM (protocol_violation/recovery-наблюдение). Минимальная
необходимая будущая зависимость (НЕ изменение защищённых H3/H5 в
этой задаче): glue-обязательство предоставлять результат гейта
(пары identity/epoch/version обеих сторон) в момент возобновления
доставки; все данные для гейта УЖЕ доступны через публичные API
([S-3(д), S-2, S-10] со стороны H3; state_snapshot()/recover()
со стороны VPM-контракта) — нового контракта H3/H5 не требуется.

## 8. Что НЕ меняется (сохранение контрактов H.7.3.3)

advance-first порядок; точное равенство confirmed == (S.epoch,
S.version_after); applied — только успешный state-changing apply;
идемпотентность повторов; диагностические исходы; fee-модель v1.3
(accrued_entry_fee/fees_paid_total/exit_fee_amount; RESET_CLEARING
без фиктивной комиссии; recover не начисляет повторно; snapshot/RESET
не теряет исторические комиссии — fees_paid_total сохраняется в
CLEARED-снимке). Проверка отсутствия регрессий —
H7_3_4_CROSS_DOCUMENT_AUDIT.md §3 (NO CHANGE).
