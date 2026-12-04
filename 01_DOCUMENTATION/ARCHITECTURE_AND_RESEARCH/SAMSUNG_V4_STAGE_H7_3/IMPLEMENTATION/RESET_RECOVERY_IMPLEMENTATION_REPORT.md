# SAMSUNG V4 — STAGE H.7.3 IMPLEMENTATION
# RESET_RECOVERY_IMPLEMENTATION_REPORT — ОТЧЁТ РЕАЛИЗАЦИИ RESET И RECOVERY

**Дата:** 2026-12-04 (ред. H7.3.1 — corrective patch; источники
recovery дополнены advance_confirmation; пустой журнал — без
None-completion; см. H7_3_1_CORRECTIVE_ADDENDUM §1.5/§3). Норматив:
RESET_AND_RECOVERY §1–§10;
EVENT_ORDERING §1.3/§5/§6; IDEMPOTENCY §5; H7_3_4_CROSS_RECOVERY_
CONSISTENCY_PROTOCOL §1–§8; H7_3_4_RECOVERY_SCENARIO_MATRIX (R1…R18);
H7_3_4_RESET_SNAPSHOT_RESTORE_TRACE §3 (14 шагов); PD-11/PD-13/PD-20;
NQ-4/NQ-7/NQ-8.

---

## 1. RESET — реализованная модель (DC-2 (а)(б)(в))

| Аспект | Реализация | Тест |
|---|---|---|
| Валидация эпохи | смежность +1 обязательна; устаревший/перепрыгивающий → EPOCH_MISMATCH | S14, R7 |
| Повтор RESET (rid, epoch_after) с тем же якорем | no-op + position_reset_observation (audit-only) | S3, AUD9 |
| Повтор с ДРУГИМ якорем | CONFLICTING_RESET → PositionStateError (fail-closed; разрешение — владелец, NQ-7); якорь не подменяется | S13, R13 |
| api-RESET без якоря (None) | DC-2(а)(б)(в) применяются; anchor=None → BASELINE_UNRESOLVED: advance/apply заблокированы; StateError сигнализируется; лечение — смежный RESET с якорем или recover | S11 |
| RESET_CLEARING при OPEN | без цены/комиссии/PnL (price/fees_amount/realized_pnl_delta = None); pnl_unresolved=True; pre-reset снимок (accrued_entry_fee + fees_paid_total — сохранены) в before_state навсегда | S1, ACC5 |
| Слот | OPEN → CLEARED (терминально); слот → FLAT | S1 |
| Водяные знаки | confirmed := "OPEN"; applied := None; anchor := notice.state_version_after | S1, AUD8 |
| Реестры | state + diag очищаются (этот rid; DC-2(а)); счётчики (period_pnl, streak, seq) → 0 | AUD8, S5 |
| Журнал | НЕ очищается (DC-2(б)); reset_observation + RESET_CLEARING-переход | S1–S3 |
| Синтетический ключ | canonical_sha256({rid, epoch_after, "reset_clearing"}) — занимает state-реестр новой эпохи | PD-17 |
| События старой эпохи | epoch-guard → EPOCH_MISMATCH (reader сам их не отдаёт — floor) | S6 |
| Атомарность | RESET «в середине» apply невозможен (guards+фиксация без прерываний); RESET после незавершённой диагностики — позиция сбрасывается, повтор старого решения → epoch-страж | S4 |

## 2. recover() — реализованная модель (PD-13)

Процедура (детерминированный replay СВОЕГО PositionJournal):

1. verify_continuity() — record_index 0..n-1 без дыр (дыра → StateError,
   UNRECOVERED; S8).
2. Для каждой записи verify_record() — record_sha256 перепроверяется
   (подмена payload → StateError; S10; TF-10).
3. kind=transition → реконструкция PositionTransition из payload
   (fail-closed конструктор перепроверяет инварианты и transition_sha256)
   → эффекты: state-реестр; слоты из after_state (OPENED: direction/
   quantity восстанавливаются детерминированно из политики — PD-3/PD-4;
   CLOSED: слот → FLAT, агрегаты period_pnl/streak из realized_delta);
   ОБА watermark'а из watermark_after (НЕЗАВИСИМО; приравнивание
   запрещено — R11); anchor из reset-наблюдений.
4. kind=position_reset_observation → переключение эпохи (epoch/anchor/
   confirmed="OPEN"/applied=None/реестры/счётчики); repeat-записи —
   audit-only.
5. kind=advance_confirmation (H7.3.1 ТЗ §2.5) → восстановление
   confirmed watermark из принятых advance'ов БЕЗ позиционного перехода
   (EVENT_ORDERING §1.3.6; I-5): fail-closed проверки — rid обязателен
   (None → дефект журнала); строгая схема payload (ровно
   {stream_epoch, state_version, watermark_after}); самосогласованность
   watermark_after.confirmed == [stream_epoch, state_version];зеркало
   live-правил advance() (A+2 / bootstrap v≥2 / confirmed+1); дубль/
   конфликт ключа (epoch, version) → fail-closed (ТЗ §2.4); applied/
   anchor записи обязаны совпадать с replay-состоянием (advance их НЕ
   двигает; порча/перестановка не «додумывается»). Оба watermark'а —
   НЕЗАВИСИМО (R11).
6. protocol_violation / position_evaluation_error /
   position_recovery_completed — audit-only (state не меняют).
7. Успех → RECOVERED (или RECOVERED_EMPTY для пустого журнала) +
   position_recovery_completed с digest-якорем (per-rid, только
   достоверные rid). H7.3.1 (ТЗ §4.1, закрытие ADDED-4): ПУСТОЙ журнал
   → RECOVERED_EMPTY БЕЗ completion-записи — никакой записи с
   runtime_instance_id=None (None — резерв дефектов, не идентичность
   пустого реестра); runtime identity не придумывается и не
   генерируется; фиктивная запись ради «завершения» recovery не
   создаётся. Повреждённый/некорректный журнал → fail-closed
   (UNRECOVERED; H3_5).

Обязательные свойства подтверждены тестами: journal append-only и не
очищается (D7); «подмена отсутствия журнала пустым состоянием»
невозможна (непустой журнал → UNRECOVERED до recover — B12/R12);
несовпадение digest выявляется (D8; verify_digest); частичная мутация
журнала/состояния невозможна (записи deep-frozen — D6); подтверждённые
OPENED/CLOSED/RESET_CLEARING НЕ пере-применяются (state-реестр +
терминальность — R9); fees_paid_total восстановлен бит-в-бит (ACC5/DET2);
multi-epoch replay бит-в-бит (S7); восстановление ТОЛЬКО из СВОЕГО
журнала (H3 snapshot не источник — R4; TF-11); восстановленный watermark
не подгоняется (R5/R6; I-7).

## 3. Сценарий B и 14-шаговый restore trace — точное покрытие

Тест RESTORE_trace_14_steps воспроизводит каноническую
последовательность H7_3_4_RESET_SNAPSHOT_RESTORE_TRACE §3 (ред. 3):

| Шаг | Операция | Проверка в тесте |
|---|---|---|
| 1–2 | RESET → якорь A; confirmed:="OPEN"; applied:=None | anchor==ANCHOR |
| 3 | initialize() потребляет A+1 (glue) | — (невидимо downstream) |
| 4 | события эпохи: A+2, A+3, K | advance A+2 РОВНО |
| 5 | H3 snapshot на K (glue) | synthetic envelope |
| 6–8 | restore → verbatim K; INITIALIZED | glue-сторона |
| 9–10 | ЯВНЫЙ start() → ACTIVE | glue-сторона (C-7) |
| 11 | recover() из СВОЕГО журнала | RECOVERED |
| 12 | confirmed=(2,K) и applied=(2,A+2) РАЗДЕЛЬНО | равенство проверено |
| 13 | гейт C-1…C-10 (identity/epoch/K==J/ACTIVE/полнота) | RECOVERY_CONSISTENCY_PASSED |
| 14 | следующее событие == K+1 (НЕ A+2); дубль K no-op; K+2 → GAP | подтверждено |

## 4. Матрица R1…R18 — покрытие через публичные API

| Сценарий | Статус |
|---|---|
| R1 (RESET без snapshot → A+2 ACCEPT) | F2/S-модель |
| R2/R3 (snapshot+restore согласованы → K+1 ACCEPT) | F15, RESTORE-trace |
| R4 (journal отсутствует → BLOCK) | покрыт (RECOVERED_EMPTY/bootstrap; VPM не восстанавливается из H3) |
| R5 (J < K → BLOCK, без автоперескока) | R5-тест (GAP на advance(K)) |
| R6 (J > K → BLOCK, без автоотката) | R6-тест |
| R7 (epoch mismatch → BLOCK) | R7 |
| R8 (identity mismatch) | glue/H3-сторона (StateIntegrityError H.3; VPM — slot-identity фиксирована; docking-контракт) |
| R9 (дубликат после recovery → IDEMPOTENT) | R9 |
| R10 (K+2 → GAP_DETECTED) | R10 |
| R11 (applied < confirmed, независимое восстановление) | R11 |
| R12 (recover не выполнен → BLOCK) | R12 |
| R13 (CONFLICTING_RESET → fail-closed) | R13/S13 |
| R14 (гейт UNPROVEN при недоступности данных) | контракт glue (docking §4); fail-closed по построению |
| R15 (apply «в полёте» невозможен) | атомарность: E20/D6 |
| R16 (restore/recover ошибка → повтор с нуля) | S8/S10 (fail-closed, без «ремонта») |
| R17/R18 (start() не выполнен/неуспешен) | R17_R18 (VPM не управляет lifecycle; C-7 — glue; docking) |

## 5. Совместимость с RESET-семантикой принятых стадий (RESET_AND_RECOVERY §10)

VPM потребляет DC-2 как есть; не вмешивается в on_reset H.5/H.6/H.7.0/
H.7.1/H.7.2; согласование якорной модели с H.5 R-5 (reinitialize +
activate → A+2) — glue-обязательство (docking §2); позиция новой эпохи —
FLAT; смена position_config_sha256 — окно пустого реестра (NQ-8 —
set_policy); RiskProfile-окно — не действие VPM.
