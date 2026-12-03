# SAMSUNG V4 — STAGE H.7.3.4.1
# H7_3_4_RECOVERY_SCENARIO_MATRIX — МАТРИЦА СЦЕНАРИЕВ ВОССТАНОВЛЕНИЯ И FAIL-CLOSED ПОВЕДЕНИЯ (CORRECTION-3, ред. 2)

**Дата:** 2026-12-02 (стадия H.7.3.4.1 — Targeted Correction:
Snapshot-Restore Lifecycle Trace, Change Report & Cross-Document
Consistency; DOCUMENTATION ONLY).
**База:** `0d31d474607f50c91c62e84302e3dee17f7d37d0` (H.7.3.4).
Предыдущая архитектурная база: b8d7314 (H.7.3.3). Ред. 2: строки
ACCEPT обусловлены явным start() (restore оставляет INITIALIZED —
lifecycle.py:35-46); добавлены R17/R18 (lifecycle-отказы)
**Назначение:** полная таблица сценариев R1…R16 (базовые R1…R12 ТЗ +
добавленные R13…R16 по результатам аудита) и детальное поведение во
всех 16 обязательных fail-closed/нормальных случаях ТЗ §6. Термины и
условия гейта — H7_3_4_CROSS_RECOVERY_CONSISTENCY_PROTOCOL.md §2;
факты кода — H7_3_4_RESET_SNAPSHOT_RESTORE_TRACE.md. Ни в одном
fail-closed сценарии не допускается автоматическое продолжение с
потерей истории.

---

## 1. Сценарная матрица R1…R16

Обозначения: K = версия H3 snapshot/restored state; J = версия,
подтверждённая VPM journal; E+1 = эпоха после RESET.

| ID | Сценарий | H3 snapshot | VPM journal | Следующий event | Ожидаемый результат |
|---|---|---|---|---|---|
| R1 | RESET без snapshot | отсутствует | RESET (якорь A; confirmed="OPEN") | A+2 | **ACCEPT** — сценарий A; первый OPEN→подтверждение |
| R2 | RESET + несколько событий | K (эпоха E+1) | confirmed (E+1, K) | K+1 | **ACCEPT** — mid-epoch непрерывность от восстановленного watermark; экземпляр в ACTIVE после явного start() |
| R3 | Snapshot/restore, обе стороны согласованы | K (restored; ACTIVE после явного start()) | confirmed (E+1, K); гейт C-1…C-10 → RECOVERY_CONSISTENCY_PASSED | K+1 | **ACCEPT** — сценарий B; работает при любом K > A+1; restore сам НЕ активирует |
| R4 | Snapshot есть, VPM journal отсутствует | K | отсутствует | K+1 | **BLOCK** — VPM не восстанавливается из H3 snapshot; журнал утрачен; внешний RESET |
| R5 | Snapshot K, VPM confirmed J < K | K | confirmed (E+1, J), J < K | K+1 | **BLOCK** — автоперескок VPM до K запрещён (подтверждения J+1..K утрачены); внешний RESET |
| R6 | Snapshot K, VPM confirmed J > K | K (устаревший) | confirmed (E+1, J), J > K | K+1 | **BLOCK** — автооткат VPM до K запрещён; snapshot устарел; внешний RESET |
| R7 | Epoch mismatch | K (эпоха ≠ VPM) | confirmed (E', K) | любое | **BLOCK** — EPOCH_MISMATCH; вкл. cross-epoch restore (trace §4-D) |
| R8 | Identity mismatch | K (чужой identity) | другой identity | любое | **BLOCK** — H3 restore сам отклоняет (StateIntegrityError [S-3(в)]); VPM slot не совпадает |
| R9 | Duplicate после recovery | K | confirmed (E+1, K) | K | **IDEMPOTENT** — advance(K) → no-op (F-2); повторный apply → state-registry; H3 сам отклоняет дубль [S-5] |
| R10 | Gap после recovery | K | confirmed (E+1, K) | K+2 | **BLOCK** — GAP_DETECTED (PositionStateError); слой приостановлен до RESET |
| R11 | Applied < confirmed | K | confirmed (E+1, K), applied (E+1, M), M < K | K+1 | **ACCEPT** при выполнении остальных условий (вкл. ACTIVE после явного start()) — оба watermark из журнала независимо; приравнивать ЗАПРЕЩЕНО |
| R12 | VPM recover не выполнен | K | не восстановлен | K+1 | **BLOCK** — UNRECOVERED; доставка не возобновляется до RECOVERED + RECOVERY_CONSISTENCY_PASSED |
| R17 | Restore успешен, но явный start() НЕ выполнен | K (статус INITIALIZED) | confirmed (E+1, K) | K+1 | **BLOCK** — restore НЕ активирует; событие в INITIALIZED → InvalidLifecycleTransition (instance.py:405-407); условие ACTIVE не доказано |
| R18 | start() неуспешен (из неподдерживаемого статуса) | K (статус НЕ ACTIVE) | confirmed (E+1, K) | K+1 | **BLOCK** — InvalidLifecycleTransition, статус НЕ изменён; восстановление повторяется с корректным RESTORE_TARGET |
| R13 | Повторный RESET той же эпохи с ДРУГИМ якорем | — | epoch E+1, якорь A; notice (E+1, A'), A' ≠ A | — | **BLOCK** — CONFLICTING_RESET (F-11): две версии одного сброса; fail-closed |
| R14 | Restore succeeded, гейт не пройден (данные недоступны) | K | — | K+1 | **BLOCK** — RECOVERY_CONSISTENCY_UNPROVEN (F-12); зависимость glue (протокол §7) |
| R15 | Apply «в полёте» на момент сбоя | — | переход либо ПОЛНОСТЬЮ в журнале, либо отсутствует | — | **нет частичного состояния** — атомарность журналирования (PD-13): полный переход → replay корректен; отсутствие → событие не подтверждено (CHAIN не скрывает) |
| R16 | H3 restore завершился ошибкой / VPM recover ошибкой | — | — | — | **BLOCK** — соответствующая сторона не восстановлена; восстановление повторяется с нуля (без «ремонта на лету»); доставка не возобновляется |

## 2. Детальное поведение: 16 обязательных случаев ТЗ §6

Для каждого: статус; продолжение; повторная доставка; confirmed; applied; запись журнала; внешний RESET/recovery.

| # | Случай | Статус | Продолжение | Повторная доставка | confirmed | applied | Запись журнала | Внешний RESET |
|---|---|---|---|---|---|---|---|---|
| 1 | H3 snapshot K, VPM journal отсутствует | UNRECOVERED (VPM) | ЗАПРЕЩЕНО (R4) | нет (доставка не возобновлена) | без изменений (нет) | без изменений | recovery-наблюдение (fail) | **ДА** — единственный путь продолжения |
| 2 | H3 snapshot K, VPM journal повреждён | UNRECOVERED (дефект журнала) | ЗАПРЕЩЕНО | нет | без изменений | без изменений | protocol_violation (REPLAY_INCOMPLETE) | **ДА** |
| 3 | Snapshot K, journal подтверждает J < K | RECOVERY_CONSISTENCY_UNPROVEN | ЗАПРЕЩЕНО (R5) | нет | без изменений (J; перескок запрещён) | без изменений | recovery-наблюдение (mismatch K>J) | **ДА** |
| 4 | Snapshot K, journal подтверждает J > K | RECOVERY_CONSISTENCY_UNPROVEN | ЗАПРЕЩЕНО (R6) | нет | без изменений (J; откат запрещён) | без изменений | recovery-наблюдение (mismatch K<J) | **ДА** |
| 5 | Epoch snapshot ≠ epoch VPM | EPOCH_MISMATCH | ЗАПРЕЩЕНО (R7) | нет (события чужой эпохи отклоняются) | без изменений | без изменений | protocol_violation (EPOCH_MISMATCH) | **ДА** (сброс, создающий смежную эпоху обеих сторон) |
| 6 | Runtime identity не совпадает | BLOCK (identity) | ЗАПРЕЩЕНО (R8) | нет | без изменений | без изменений | protocol_violation | RESET не лечит чужой identity — требуется владельческое решение (новый экземпляр/прогон) |
| 7 | Snapshot восстановлен, VPM recover() ещё не выполнен | UNRECOVERED (VPM); H3 в INITIALIZED до явного start() | ЗАПРЕЩЕНО (R12) | нет | без изменений | без изменений | нет (ожидание recover + start) | Нет — выполняется штатный recover(); после него явный start() и гейт |
| 8 | VPM восстановлен, H3 snapshot отсутствует | BLOCK (H3 side) | ЗАПРЕЩЕНО (нет согласованного H3 состояния) | нет | RECOVERED (журнал VPM полон) | восстановлен | recovery-наблюдение (H3 side pending) | H3 перезапускается владельцем (свежий прогон/новый сброс); VPM ждёт согласованной эпохи |
| 9 | Snapshot создан ДО RESET, journal содержит RESET ПОСЛЕ snapshot | EPOCH_MISMATCH (эпоха snapshot старее журнала) | ЗАПРЕЩЕНО (R7/trace §4-D) | нет | (E+1, «OPEN»/K) — без изменений | без изменений | protocol_violation | **ДА** — сброс, создающий эпоху СТРОГО БОЛЬШЕ текущей VPM (смежность +1 от согласованного состояния обеих сторон) |
| 10 | Повторный RESET уже присутствует в VPM journal | (а) повтор (rid, epoch_after) с ТЕМ ЖЕ якорем → идемпотентный no-op + observation; (б) той же эпохи с ДРУГИМ якорем → CONFLICTING_RESET | (а) нет изменений; (б) ЗАПРЕЩЕНО (R13) | да (идемпотентно) | (а) без изменений; (б) без изменений | без изменений | (а) reset_observation; (б) protocol_violation | (б) **ДА** |
| 11 | Восстановление snapshot завершилось ошибкой | H3 restore error (StateIntegrityError/InvalidLifecycleTransition) | ЗАПРЕЩЕНО | нет | без изменений (VPM не тронут) | без изменений | recovery-наблюдение (H3 restore failed) | Нет — исправить источник конверта и повторить restore; VPM ждёт. Сюда же R18: неуспешный start() — отказ без изменения статуса |
| 12 | VPM recover завершился ошибкой | UNRECOVERED | ЗАПРЕЩЕНО | нет | без изменений (все операции → StateError) | без изменений | protocol_violation (recover failed) | Нет — устранить дефект журнала и повторить recover; если дефект невосполним — внешний RESET |
| 13 | После восстановления приходит дубликат последнего event | ИДЕМПОТЕНТНО (R9) | ДА (штатно) | да — advance(K) → no-op без журнальной записи; повторный apply → state-registry (StateError) | без изменений | без изменений | НЕТ (no-op не журналируется; протокол F-2) | Нет |
| 14 | После восстановления event K+2 вместо K+1 | GAP_DETECTED | ЗАПРЕЩЕНО (R10) | K+1 может быть доставлен позднее — подтвердится как confirmed+1 | без изменений (дыра не «додумывается») | без изменений | protocol_violation (GAP_DETECTED) | **ДА** (слой приостановлен до RESET) |
| 15 | H3 и VPM имеют одинаковую версию, но разные epoch | EPOCH_MISMATCH | ЗАПРЕЩЕНО (C-4) | нет | без изменений | без изменений | protocol_violation | **ДА** (смежный сброс согласованной стороны) |
| 16 | Journal содержит незавершённую/неоднозначную операцию | Невозможно по построению (атомарность записи перехода, R15): либо полный переход, либо его отсутствие | полный → ДА (после гейта); отсутствие → событие не подтверждено, цепочка честно продолжается confirmed+1 | да | из журнала | из журнала | replay-проверка целостности (хеши/инварианты) | Нет — при честном журнале не требуется |

## 3. Сводные инварианты матрицы

1. Ни один BLOCK-сценарий не изменяет confirmed/applied (никакой
   автоподгонки, никакого молчаливого сброса watermark).
2. Восстановление VPM — ТОЛЬКО из VPM journal (R4); восстановление
   H3 — ТОЛЬКО из H3 snapshot по публичному контракту (никаких
   «восстановлений из чужих данных»).
3. Дубликат после recovery — всегда идемпотентный no-op (R9);
   пропуск — всегда GAP_DETECTED (R10); смешение семантик запрещено.
4. Оба watermark восстанавливаются независимо из журнала (R11);
   приравнивание/пересчёт одного из другого запрещены.
   restore_snapshot() ≠ start(): восстановление оставляет INITIALIZED;
   обработка — только после подтверждённого ACTIVE (R17/R18; N1/N2
   TRACE ред. 2). RECOVERED ≠ RECOVERY_CONSISTENCY_PASSED.
5. Все BLOCK-исходы фиксируются записью журнала
   (protocol_violation/recovery-наблюдение) и требуют явного
   внешнего действия (RESET/владельческое решение), кроме случаев
   7/11/12 (штатные повторные recovery-процедуры без потери истории).
6. Атомарность журналирования исключает «незавершённую операцию»
   (R15/R16-случай 16): half-applied состояний не существует.
