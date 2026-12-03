# SAMSUNG V4 — STAGE H.7.3.4
# H7_3_4_CORRECTION_REPORT — ПРОТОКОЛ КОРРЕКЦИИ RESET / SNAPSHOT-RESTORE / VPM RECOVERY CONSISTENCY

**Дата:** 2026-12-02 (стадия H.7.3.4 — Targeted Architecture
Correction; DOCUMENTATION ONLY / ARCHITECTURE ONLY — только документы;
ноль кода, ноль тестов).
**База:** `b8d7314d3ba01ba9b75c13edab6058009bc73b7f` (= b90e2f79 +
ровно 31 файл H.7.3.3 — поставка H.7.3.3, загруженная владельцем).
> **АННОТАЦИЯ H.7.3.4.1:** документ — протокол коррекций стадии H.7.3.4 (исторический). УТОЧНЕНИЯ H.7.3.4.1: трасса H7_3_4_RESET_SNAPSHOT_RESTORE_TRACE переведена в ред. 2 — restore_snapshot() НЕ активирует экземпляр (после restore — INITIALIZED), обработка продолжается только после явного start()/activate() и подтверждённого ACTIVE; успешный результат RECOVERY_CONSISTENCY gate получил явное имя RECOVERY_CONSISTENCY_PASSED (RECOVERED ≠ PASSED); матрица дополнена R17/R18 (lifecycle-отказы). См. H7_3_4_1_CORRECTION_REPORT.md.

**Назначение:** протокол адресной коррекции H.7.3.3 по результатам
независимого review: формула «первое событие эпохи == A+2» была
доказана только для сценария A (обычный RESET без snapshot-восстановления)
и не охватывала snapshot/restore после нескольких событий новой эпохи.
Решения PD-1…PD-20 НЕ пересмотрены; DC-1…DC-6, Risk Gate H7.2.3,
публичные API H3/H5 и семантика DecisionEvent/ResetNotice не
изменялись; изменения вне каталога H7.3 — ноль.

---

## 0. Сводка

| Коррекция | Проблема H.7.3.3 | Решение H.7.3.4 | Статус |
|---|---|---|---|
| CORRECTION-1 (разделение сценариев) | Правило «первое событие == A+2» не было ограничено сценарием A; формулировка факта (д) TRACE H.7.3.3 «любой снапшот этой же эпохи может иметь версию только A+1» чрезмерно широка (верна только для окна до первого события) | Сценарий A: A+2 для первого OPEN→подтверждение перехода эпохи — сохранён; сценарий B (snapshot после событий до версии K, restore verbatim): следующее событие == **K+1** — валидация относительно восстановленного подтверждённого watermark, НЕ reset-якоря; работает при любом K > A+1 | **УСТРАНЕНА** |
| CORRECTION-2 (кросс-recovery согласованность) | Не было формального условия согласованности трёх состояний: H3 restored state, VPM recover() из журнала, продолжающийся event stream | RECOVERY_CONSISTENCY gate: 10 условий C-1…C-10 (identity 8 полей; run/instrument; definition/profile; epoch; **K == J точное равенство**; оба recovery завершены; нет пропусков/конфликтов/незавершённых операций); J<K → BLOCK (без автоперескока), K<J → BLOCK (без автоотката), противоречие → RECOVERY_CONSISTENCY_UNPROVEN (fail-closed) | **УСТРАНЕНА** |
| CORRECTION-3 (fail-closed полнота) | Не были зафиксированы поведения при 16 обязательных случаях восстановления | Матрица R1…R16 (12 базовых ТЗ + R13 CONFLICTING_RESET, R14 UNPROVEN, R15 атомарность apply, R16 restore/recover error) + детальное поведение по каждому случаю (статус/продолжение/повтор/watermark'ы/журнал/внешний RESET) | **УСТРАНЕНА** |
| CORRECTION-4 (разделение ответственности) | Не были явно запрещены подмены: H3 snapshot ↔ VPM journal, execution_trace() ↔ PositionJournal | Зафиксировано: H3 snapshot восстанавливает только RuntimeInstance; VPM PositionJournal — только позицию и watermark'и; взаимные подмены и восстановление из неполных данных другого запрещены; trace H.3 не заменяет PositionJournal; restore не приводит к неявному повторному исполнению (verbatim-подмена, [ФАКТ S-3]) | **УСТРАНЕНА** |

## 1. Фактическая база доказательства (код + трассировка)

Факты кода K-1…K-15 (жизненный цикл) — без изменений против
H7_3_3_RESET_VERSION_TRACE §2; новые факты snapshot/restore
S-1…S-10 — H7_3_4_RESET_SNAPSHOT_RESTORE_TRACE §2. Ключевые:

1. `snapshot()` — конверт {snapshot_schema_version, identity
   (8 иммутабельных полей), lifecycle_status, state-payload} со
   штампом [S-1]; state-payload несёт state_version, epoch, курсоры,
   блоки, processed_event_ids и `state_sha256()` [S-2].
2. `restore_snapshot()` — только в INITIALIZED; снапшоты строго
   {INITIALIZED, ACTIVE, PAUSED}; identity побитово (все 8 полей);
   состояние VERBATIM; **возвращает восстановленную версию** [S-3];
   trace не очищается и записи restore не создаёт [S-4].
3. `state_payload()`/`state_sha256()` — публичные читатели [S-10]:
   glue может получить восстановленные (K, эпоху) без новых контрактов.
4. Restore НЕ вызывается ни одним компонентом H.5 — уровень
   владельца/glue [S-7].
5. Динамическая трассировка (20 шагов, все assert'ы): сценарий A —
   первое событие 7 = A+2 (A=5); сценарий B — snapshot K=10 (ACTIVE,
   эпоха 2) → restore verbatim 10 → следующее событие **11 = K+1**
   (НЕ A+2 = 7); дубль отклонён H.3 (курсоры verbatim); cross-epoch
   restore откатывает эпоху и H.3 принимает события старой эпохи
   (опасный путь → VPM обязан fail-closed по эпохе).

## 2. Решение протокола (сводка; полный текст — CROSS_RECOVERY_CONSISTENCY_PROTOCOL)

1. **A+2 ограничен:** правило действует только для первого
   подтверждения эпохи с confirmed == "OPEN" (сценарий A; для эпохи 1
   — нижняя граница v ≥ 2, как в H.7.3.3).
2. **Сценарий B:** после согласованного restore+recover следующее
   событие == K+1 (confirmed+1 от восстановленного watermark); VPM
   проверяет это независимо (собственный журнал); glue дополнительно
   доказывает гейт C-1…C-10 до возобновления доставки.
3. **Строгое равенство K == J** (H3 restored vs VPM confirmed) при
   совпадении identity и эпохи; J<K и K<J — BLOCK (автоперескок/
   автооткат запрещены); противоречие — RECOVERY_CONSISTENCY_UNPROVEN.
4. **Разделение ответственности:** snapshot ↔ journal не подменяют
   друг друга; trace H.3 ≠ PositionJournal; append-only обеих сторон
   сохраняется (RESET не очищает).
5. **applied < confirmed — допустимо** (события обработаны без
   state-changing перехода); приравнивание запрещено; оба watermark
   восстанавливаются независимо из журнала.

## 3. Каскадные правки

EVENT_ORDERING (§1.3 скоупинг A+2/сценария B; §5 F-11/F-12; §9);
PUBLIC_API (advance/on_reset/recover/state_snapshot docstrings);
IDEMPOTENCY (§4/§5 recovery-гейт и snapshot-сценарии);
DATA_CONTRACTS (§7.2 freshness + recovery-статусы);
POSITION_LIFECYCLE (§2 ситуация восстановления);
AUDIT (§4 recovery-наблюдения); DOWNSTREAM (§2 glue-обязательства
гейта); ROADMAP (группа F-тесты); README/CHANGE_REPORT; manifest.
Полный список — CHANGE_REPORT §1-§2.

## 4. Проверка отсутствия регрессий H.7.3.3 (NO CHANGE)

Advance/apply: advance-first; confirmed == (S.epoch, S.version_after)
РОВНО; applied — только успешный state-changing apply; идемпотентные
повторы; диагностические исходы не двигают applied; recovery
восстанавливает оба watermark НЕЗАВИСИМО — без изменений.
Fees: accrued_entry_fee / fees_paid_total / exit_fee_amount; OPENED
начисляет entry fee один раз; CLOSED сохраняет entry+exit;
RESET_CLEARING без фиктивной exit fee; recover не начисляет повторно;
RESET/snapshot не теряет исторические комиссии (fees_paid_total в
CLEARED-снимке) — без изменений. Формальная проверка —
H7_3_4_CROSS_DOCUMENT_AUDIT §3 (все пункты NO CHANGE).

## 5. Оставшиеся зависимости (честная фиксация)

| # | Пункт | Статус |
|---|---|---|
| 1 | Гейт C-1…C-10 выполняется glue на публичных API (restore return value / state_payload / state_sha256 со стороны H3; state_snapshot()/recover() со стороны VPM-контракта). Новый контракт H3/H5 НЕ требуется; обязанность — orchestration-уровень | Обязательство glue задокументировано (DOWNSTREAM §2.4) |
| 2 | Если glue не может предоставить данные гейта → RECOVERY_CONSISTENCY_UNPROVEN (fail-closed; доставка запрещена) | Явный статус; не маскируется формулой |
| 3 | CONFLICTING_RESET (повтор notice той же эпохи с другим якорем) требует владельческого разрешения | F-11/R13 |
| 4 | Cross-epoch restore откатывает эпоху H.3 verbatim (в H.3 нет guard'а против истории) — путь вне протокола | [ФАКТ trace §4-D]; VPM fail-closed по эпохе |
| 5 | Правило A+2 (сценарий A) опирается на публичные контракты жизненного цикла H.3/H.5 (как в H.7.3.3) | Зависимость переопределения — только при изменении владельцем |
| 6 | Сценарий «VPM восстановлен, H3 snapshot отсутствует» требует владельческой синхронизации запусков | Матрица, случай 8 |

BLOCKER-позиции: отсутствуют. Поставка — для независимого review
владельца; заявление о принятии не делается.
