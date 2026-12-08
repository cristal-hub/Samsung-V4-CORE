# SAMSUNG V4 CORE — H7.6 — STAGE 0 — FINAL DOCUMENTATION CONSISTENCY AUDIT
# RECOVERY_PROTOCOL.md — ПРОТОКОЛ ВОССТАНОВЛЕНИЯ ПОСЛЕ ПОЛНОГО
# ПЕРЕЗАПУСКА ПРОЦЕССА
# (РЕВИЗИЯ FINAL DOCUMENTATION CONSISTENCY AUDIT (2026-12-08, FA-1) —
#  устранение известного дефекта Correction E: §0 п.6 и §2 п.7 —
#  недоказуемые хвосты классифицируются ЯВНО по закрытой таблице D-C:
#  Case B (witness G без ack G) и строгая семантика режима N → H76-B-31;
#  Case C → H76-B-32; повреждение/разрыв/ветвление ДОСТУПНОЙ цепочки →
#  H76-B-33; недоступность/непроверяемость storage domain → H76-B-37;
#  независимость witness-домена не доказана → H76-B-36. H76-B-31 больше
#  НЕ является общим кодом неопределённости; корректное упоминание
#  H76-B-31 строгого режима N (§9) сохранено; прочие формулировки,
#  решения и статусы НЕ менялись. ИСПРАВЛЕННАЯ РЕДАКЦИЯ: Correction D —
#  независимые домены отказа
#  режима F: гейт конфигурации/независимости доменов H76-C-16,
#  отдельная проверка доступности обоих мест при каждом запуске,
#  коды H76-B-36/37, disaster-серия X1-X12; Correction C — порядок
#  подтверждения WITNESS_PREPARE → ACK_COMMIT, Case-семантика A–F,
#  закрытая таблица D-C, явная владельческая инициализация и пустое
#  хранилище — унаследовано; Correction B — подтверждённая граница по
#  ACK-журналу + witness, единый порядок EJ — унаследовано;
#  RESET_CLEARING-семантика и двусторонняя сверка EJ↔PJ — сохранены)

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 Stage 0 — Architecture Design — **CORRECTION E + FINAL
DOCUMENTATION CONSISTENCY AUDIT** (документ 5 из 14)
**Базовый commit:** `8eb63cdff2d5c96c80033cb529d38d340cfbd15b` (main;
поставка Correction E — `063bd544ad461e3c3f91228a484569f339f60897`;
поставка Correction D — `1ce30304b1bea101bba8b118fe04d5ad4a5340eb`;
поставка Correction C — `984995f4910ca7bd3fd9ba56a0a55d7556724fc2`;
поставка Correction B — `94ebe54a01ac925615109bf63cc147c4d0484bce`)
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
NO AUTOMATIC EXECUTION ACTIVATION.
**Дата:** 2026-12-08. **Статус:** ПРОЕКТ (не реализация).

---

## 0. НАЗНАЧЕНИЕ И ПРИНЦИПЫ

Протокол определяет детерминированную последовательность восстановления
после полного завершения процесса. Принципы:

1. **Никаких новых recovery-семантик.** Используются РОВНО принятые
   механизмы: replay собственных журналов (PD-13), `RecoverySession`
   с E1–E6/Outcomes/K2a (ED-29/ED-30/ED-31 — без изменений), дедуп
   Ledger, `reconcile(ej)`, `verify_chain()`. H7.6 НЕ создаёт
   механизм восстановления, конфликтующий с принятым протоколом:
   E2 обрабатывается РОВНО ратифицированным семишаговым K2a; E4 —
   РОВНО Outcome 3 EXECUTION_BLOCKED в v1; повторная доставка
   ResetNotice НЕ добавляется; существующий порядок recovery НЕ
   меняется.
2. **Fail-closed везде**: любая неоднозначность → RECOVERY_BLOCKED
   (RECOVERY_STATE_MACHINE.md); переход BLOCKED → COMPLETE запрещён.
3. **Восстановление идемпотентно** и не оставляет durable-мусора.
4. **Без автоматического включения EXECUTION.**
5. **(Correction C, сохранено) EXG-3 — обязательный ориентир в его
   ПОЛНОЙ (двусторонней) семантике** [ФАКТ RECOVERY_AND_RESET_PROTOCOL
   H7.5 §4 п.3]: (а) для каждого `fill_applied` существует PJ-переход с
   совпадающими ВСЕМИ якорями (EVENT_ORDERING §3.3); (б) для каждого
   PJ-перехода решения, созданного в FILL-режиме, существует
   `fill_created`. Односторонняя проверка НЕ допускается. Для
   PJ-переходов НЕ FILL-режима действуют классифицированные правила
   §8.1 — правило `fill_created` к ним НЕ применяется.
6. **(Correction B, ревизия Correction C) Отсутствие подтверждения —
   не доказательство его отсутствия**: подтверждённая граница
   определяется ТОЛЬКО по ACK-журналу (ACK_COMMIT — единственная точка
   подтверждения; каждая ack-запись содержит связку
   witness_content_sha256 и записывается ТОЛЬКО после верифицированной
   witness-записи-предшественника WITNESS_PREPARE — порядок
   WITNESS_PREPARE → ACK_COMMIT); восстановление оперирует ТОЛЬКО
   подтверждёнными сегментами; недоказуемые хвосты →
   RECOVERY_BLOCKED по ЯВНОЙ классификации закрытой таблицы D-C
   (FINAL AUDIT, FA-1: H76-B-31 — НЕ универсальный код
   неопределённости): Case B (witness G присутствует без ack G) и
   строгая семантика режима N → H76-B-31; Case C → H76-B-32;
   повреждение/разрыв/ветвление ДОСТУПНОЙ цепочки → H76-B-33;
   недоступность/непроверяемость storage domain → H76-B-37;
   независимость witness-домена не доказана → H76-B-36.
   Fallback разрешён ТОЛЬКО при
   доказательстве never-acked по Case-семантике (Case A/E:
   witness-цепочка цела до G−1 и witness G отсутствует ⇒ ACK не мог
   быть записан; Case B — witness G есть без ack — ТОЛЬКО
   RECOVERY_BLOCKED).
7. **(Correction C) ACK_COMMIT не записывается без верифицированной
   WITNESS_PREPARE; witness-запись не подтверждает цикл**: наличие
   witness-записи при отсутствии ack — Case B → RECOVERY_BLOCKED;
   witness-запись НИКОГДА не трактуется как подтверждение.
8. **(Correction C) Пустое хранилище не является автоматически новым**:
   восстановление при пустом хранилище с неизвестной историей →
   RECOVERY_BLOCKED (H76-B-34); пустой корень при живой witness-цепочке
   → RECOVERY_BLOCKED (H76-B-35); RECOVERED_EMPTY возможен ТОЛЬКО через
   явную владельческую инициализацию (intent INITIALIZE_NEW;
   STORAGE_DESIGN §3.8).
9. **(Correction D) Режим F требует подтверждённых независимых доменов
   отказа**: размещение witness-каталога вне корня хранилища НЕ является
   достаточным условием режима F — два каталога одного физического
   диска не образуют независимые домены отказа. Протокол восстановления
   запускается ТОЛЬКО при: явных РАЗЛИЧНЫХ идентификаторах доменов
   отказа основного storage и witness (storage_format.json rev. D);
   владельческой аттестации независимости (гейт H76-C-16); отдельной
   проверке доступности ОБОИХ мест при каждом запуске. Неизвестная
   конфигурация или сомнительная независимость → отказ конфигурации
   до запуска или RECOVERY_BLOCKED (H76-B-36); недоступность любого
   домена → RECOVERY_BLOCKED (H76-B-37); автоматическая деградация
   режима, автоматическое восстановление из резервных копий и
   примирение несогласованных копий ЗАПРЕЩЕНЫ (disaster-серия
   X1–X12 — CRASH_CONSISTENCY_MATRIX §7).

## 1. ПОСЛЕДОВАТЕЛЬНОСТЬ ВОССТАНОВЛЕНИЯ (МАСТЕР-ПЛАН) — 10 СТАДИЙ
(обязательный состав ТЗ §8; зависимости уточнены Correction A/B/C)

```
[0] STARTUP
    (владелец: путь хранилища, путь witness-каталога (режим F),
     конфигурация режима F — witness root, идентификаторы доменов
     отказа, аттестация независимости (rev. D), конфигурации,
     решение о восстановлении)
[1] STORAGE_DISCOVERY      — обнаружение хранилища; гейт
                             инициализации/пустого хранилища (H76-C-15:
                             intent владельца, H76-B-34/35 — Correction
                             C); ГЕЙТ НЕЗАВИСИМОСТИ ДОМЕНОВ ОТКАЗА
                             (H76-C-16 — rev. D: отдельная проверка
                             доступности обоих мест, H76-B-36/37);
                             ОПРЕДЕЛЕНИЕ ПОДТВЕРЖДЁННОЙ ГРАНИЦЫ
                             (ACK-журнал + witness-цепочка от
                             witness-000000 — rev. C); закрытая таблица
                             D-C (Case-семантика A–F); orphan-хвост —
                             в отчёт
[2] FORMAT_VALIDATION      — версии формата, фазовый словарь сегментов,
                             journal_id/каталог, огибающие
[3] INTEGRITY_VALIDATION   — штампы, record_sha256, continuity,
                             digest'ы, сегментные цепочки, сквозной
                             порядок EJ (исходный record_index-порядок),
                             верификация ВСЕЙ metadata- и ack-цепочки,
                             witness-сверка
[4] JOURNAL_RECONSTRUCTION — инжекция ТОЛЬКО подтверждённых verbatim-
                             записей в EJ/PJ/AJ (EJ — в исходном
                             порядке) + engine.recover()
[5] POSITION_RECONSTRUCTION— slot re-registration + vpm.recover()
                             (позиционное состояние — РОВНО из PJ)
[6] AUDIT_RECONSTRUCTION   — ledger.recover() (chain от genesis;
                             AJ НЕ реконструируется из EJ —
                             JOURNAL_OWNERSHIP §2.3)
[7] CROSS_LAYER_VERIFICATION — glue-реплей → RECONCILED; verify_chain;
                             ДВУСТОРОННЯЯ классифицированная сверка
                             EJ↔PJ (H76-C-5a/5b/5c — §8); RESET-
                             классификация (§9); RecoverySession
                             (E1–E6/K2a); сверка снимков/якорей
[8] RECOVERY_COMPLETE | RECOVERY_BLOCKED
```

Зависимости стадий (Correction A ТЗ §8; уточнение Correction B/C):
* [1] определяет подтверждённую границу ДО любых загрузок — [3]-[4]
  оперируют ТОЛЬКО подтверждёнными сегментами; граница — СОВМЕСТНАЯ
  для EJ/PJ/AJ (ack-запись подтверждает все три РОВНО вместе; целость
  ack в rev. C включает связки metadata_content_sha256 И
  witness_content_sha256);
* [4] (движок из EJ) и [5] (VPM из PJ) независимы друг от друга по
  входам, но ОБЕ обязаны завершиться до [7]; позиционное состояние НЕ
  восстанавливается по EJ, исполнительное — НЕ по PJ (принцип
  собственного replay PD-13/ED-11 + перекрёстная сверка в [7]);
* [7] не может начаться до успешных [4][5][6]; RECOVERY_COMPLETE не
  объявляется до успешной ДВУСТОРОННЕЙ проверки EJ/PJ и проверки
  Audit Ledger (H76-C-5a/5b/5c + verify_chain + RECONCILED).

## 2. ШАГ 1 — STORAGE_DISCOVERY (rev. Correction C)

Входные действия (только чтение):

1. проверить намерение владельца `bootstrap_intent`
   (INITIALIZE_NEW | RECOVER_EXISTING — обязательный параметр STARTUP,
   Correction C) и `<H76_STORAGE_ROOT>` с `storage_format.json`:
   * отсутствие intent → отказ запуска протокола (дефект аргументов
     владельца);
   * **(Correction D) гейт независимости доменов отказа (H76-C-16) —
     ПЕРЕД любыми дальнейшими чтениями при witness_mode = "F":**
     (а) блок `witness_config` в storage_format.json (rev. D) целый:
     witness_root; РАЗЛИЧНЫЕ идентификаторы доменов
     (failure_domain_main ≠ failure_domain_witness);
     `domain_independence_attestation` присутствует — иначе ОТКАЗ
     конфигурации/RECOVERY_BLOCKED (H76-B-36); путь каталога НЕ
     используется как доказательство независимости; авто-детект
     физических дисков НЕ выполняется; (б) ОТДЕЛЬНАЯ проверка
     доступности ОБОИХ мест (основной домен, witness-домен) —
     недоступность любого → RECOVERY_BLOCKED (H76-B-37); автоматическая
     деградация режима ЗАПРЕЩЕНА;
   * intent INITIALIZE_NEW → только владе́льческая инициализация
     (§3.8 STORAGE_DESIGN): отказ при ЛЮБЫХ артефактах на пути
     (вкл. witness-000000 — запрет автоматической переинициализации);
     после инициализации — семантика RECOVERED_EMPTY;
   * intent RECOVER_EXISTING + сегменты есть, формата нет →
     RECOVERY_BLOCKED STORAGE_FORMAT_MISSING;
   * intent RECOVER_EXISTING + хранилище ПУСТОЕ → гейт H76-C-15:
     witness-цепочка присутствует (режим F: witness-000000 или далее)
     → RECOVERY_BLOCKED H76-B-35 (хранилище стёрто — доказано);
     witness-каталог пуст/отсутствует → RECOVERY_BLOCKED H76-B-34
     (история неизвестна — пустое хранилище НЕ принимается за новое);
     witness-записи циклов (G ≥ 1) при пустом корне → H76-B-35;
2. перечислить сегменты каждого журнала по монотонной
   `journal_local_generation` И по `flush_generation`/`flush_phase`
   (∈ {EJ, PJ, AJ} — Correction B); обнаружить пропуски нумерации
   (SEGMENT_GAP → BLOCKED);
3. обнаружить orphan `.tmp` — в отчёт discovery (НЕ читаются, НЕ
   удаляются);
4. **(Correction B, rev. C) верифицировать witness-цепочку (гейт
   H76-C-14):** перечислить witness-записи от инициализационной записи
   `witness-000000` (режим F); для каждой — `verify_document_stamp`,
   структурная форма (record_type PREPARE/INIT), монотонность
   `flush_generation`, цепочка `prev_witness_sha256` без разрывов,
   отсутствие дублей поколения, разрешение связки
   `metadata_content_sha256` в целую metadata соответствующего
   поколения;
5. **(Correction B, rev. C) верифицировать ACK-журнал (гейт H76-C-13):**
   перечислить ack-записи; для каждой — `verify_document_stamp`,
   структурная форма, монотонность `ack_index`/`flush_generation`,
   цепочка `prev_ack_sha256` от GENESIS без разрывов, отсутствие
   дублей поколения (DC-12), разрешение связки
   `metadata_content_sha256` И связки `witness_content_sha256`
   (rev. C — каждая ack-запись разрешается в верифицированную
   witness-запись того же поколения; неразрешающаяся связка → Case C,
   DC-3, H76-B-32);
6. **(Correction B, rev. C) определить ПОДТВЕРЖДЁННУЮ ГРАНИЦУ:**
   наибольший G с целой metadata G (шесть условий §5.2
   JOURNAL_OWNERSHIP, включая связку с ack) И целой ack-записью G
   (включая witness-связку) при верифицированной witness-цепочке;
   per-journal границы — из `confirmed_boundary` ack-записи; порядок —
   ТОЛЬКО по `flush_generation` и content-хеш цепочкам из содержимого,
   НИКОГДА по системному времени;
7. **(Correction C) разрешить судьбу хвоста по ЗАКРЫТОЙ ТАБЛИЦЕ D-C
   (Case-семантика A–F, DC-1…DC-16):** fallback (отбрасывание хвоста)
   — ТОЛЬКО при доказательстве never-acked (Case A/E: witness-цепочка
   цела до G−1 И witness-запись G отсутствует — по новому порядку
   записи ACK_COMMIT невозможен без WITNESS_PREPARE; либо отсутствие
   артефактов за границей); witness G присутствует без ack G → Case B
   → RECOVERY_BLOCKED (автоматический fallback ЗАПРЕЩЁН); ack G без
   witness G → Case C → RECOVERY_BLOCKED; witness повреждён/недоступен
   → Case F → RECOVERY_BLOCKED (rev. D: недоступность witness-домена —
   H76-B-37, отказ witness-носителя/каталога — X2/X4/X8; повреждение —
   H76-B-33); во всех прочих случаях хвост с
   артефактами → RECOVERY_BLOCKED по ЯВНОЙ классификации (FINAL AUDIT,
   FA-1 — вместо общей ссылки H76-B-31/32/33): неизвестная/недоступная
   storage domain → H76-B-37; повреждение доступной цепочки
   (corruption/gap/fork) → H76-B-33; Case B (witness G без ack G) →
   H76-B-31; Case C (ack G без разрешающей witness-связки) → H76-B-32;
   неизвестная независимость witness-домена → H76-B-36; сегменты за
   границей — orphan-хвост (в отчёт; не загружаются).

Запрещено: чтение файлов вне хранилища и вне witness-каталога,
авто-создание каталогов, исправление имён, «подбор» подходящих файлов,
загрузка orphan'ов, выводы о «несуществовании» ack из его отсутствия
(только Case-классификация D-C), автоматический выбор между «новое
хранилище» и «существующее» (только intent владельца — Correction C),
автоматическая переинициализация.

## 3. ШАГ 2 — FORMAT_VALIDATION (rev. Correction B)

1. `storage_schema_version`, `segment_schema_version`,
   `meta_schema_version`, `ack_schema_version`, `witness_schema_version`
   — по правилам SCHEMA_VERSIONING_AND_MIGRATION.md: версия выше
   поддерживаемой → RECOVERY_BLOCKED (SCHEMA_VERSION_UNSUPPORTED);
   неподдерживаемая старая (не в SUPPORTED_INPUT_VERSIONS) → BLOCKED;
2. `journal_id` сегмента ∈ {EXECUTION_JOURNAL, POSITION_JOURNAL,
   AUDIT_JOURNAL} и совпадает с каталогом; `flush_phase` ∈ {EJ, PJ,
   AJ} (Correction B: словарь {EJ_PREFIX, PJ, EJ_SUFFIX} Correction A
   ЗАМЕНЁН; классификация prefix/suffix не существует) и согласован с
   journal_id; несовпадение → BLOCKED (SEGMENT_STRUCTURAL_INVALID);
3. закрытые словари записей (kinds/sources) проверяются при инжекции
   средствами СООТВЕТСТВУЮЩИХ журналов (restore API, OD-H76-1) —
   хранилище НЕ дублирует словари источников.

## 4. ШАГ 3 — INTEGRITY_VALIDATION (проверка SHA/digest/continuity;
rev. Correction B)

Для КАЖДОГО ПОДТВЕРЖДЁННОГО сегмента (в порядке поколений; orphan'ы
НЕ проверяются как история — только перечисляются):

1. `verify_document_stamp` (H2 content_sha256) → иначе BLOCKED
   (SEGMENT_STAMP_MISMATCH);
2. parse + структурная форма сегмента (поля STORAGE_DESIGN §3.2,
   включая `flush_phase`; `record_count == len(records)`;
   `last_record_index == first_record_index + record_count − 1`) →
   иначе BLOCKED (SEGMENT_STRUCTURAL_INVALID);
3. **(Correction B — замена фазовой перепроверки Correction A)**
   СКВОЗНОЙ ИСХОДНЫЙ ПОРЯДОК EJ: конкатенация EJ-сегментов в порядке
   `journal_local_generation` обязана давать непрерывную
   последовательность `record_index` 0..n−1 без дыр/дублей/перестановок;
   РОВНО эта последовательность инжектируется в EJ и верифицируется
   публичным `verify_continuity()` [ФАКТ journal.py:182-193] →
   иначе BLOCKED (INDEX_DISCONTINUITY / H76-B-22-семантика «нарушение
   исходного порядка»);
4. для каждой verbatim-записи: перерасчёт `record_sha256` по
   identity-формуле СВОЕГО слоя (six-field для EJ/PJ;
   journal_record_identity_payload для AJ) → расхождение → BLOCKED
   (RECORD_SHA_MISMATCH);
5. пересчёт `segment_digest` по композиции `digest()` источника →
   иначе BLOCKED (SEGMENT_DIGEST_MISMATCH);
6. сегментная цепочка: `prev_segment_digest` == segment_digest
   предыдущего сегмента СВОЕГО журнала (первый — "GENESIS") → иначе
   BLOCKED (SEGMENT_CHAIN_MISMATCH);
7. кросс-сегментная непрерывность `record_index` каждого журнала
   (см. п.3 для EJ; PJ/AJ — аналогично по своим поколениям) → иначе
   BLOCKED (INDEX_DISCONTINUITY);
8. сквозной digest журнала: сравнение с `journal_digest`
   `confirmed_boundary` ack-записи и metadata-манифеста → иначе BLOCKED
   (JOURNAL_DIGEST_MISMATCH);
9. **(Correction B, rev. C) полная верификация metadata-истории от
   GENESIS** (шесть условий §5.2 JOURNAL_OWNERSHIP), **ACK-цепочки от
   GENESIS** (гейт H76-C-13, включая witness-связки) и
   **witness-цепочки от witness-000000/"GENESIS"** (гейт H76-C-14):
   любой отказ → BLOCKED (H76-B-16/17/31/32/33); Case-классификация
   D-C — здесь же.

## 5. ШАГ 4 — JOURNAL_RECONSTRUCTION

1. инжекция verbatim-записей ТОЛЬКО подтверждённых сегментов в
   СОЗДАННЫЕ пустыми объекты журналов через ратифицируемый restore API
   (OD-H76-1 — открытый контракт; БЕЗ него шаг 4 невозможен):
   * restore допускается ТОЛЬКО в пустой журнал; валидирует огибающую,
     словари, `record_sha256`, continuity, опциональный expected_digest;
     аппендит verbatim (deep_freeze), НЕ пересчитывая identity;
   * **(Correction B)** EJ инжектируется СТРОГО в порядке конкатенации
     сегментов (исходный порядок record_index); re-index, пересортировка,
     «догрузка» из orphan'ов ЗАПРЕЩЕНЫ;
2. пост-инжекционная перепроверка публичными API: `verify_continuity()`
   (весь журнал — ED-31), `verify_digest(anchor из confirmed_boundary)`,
   для EJ полный проход `verify_record`;
3. **восстановление движка H7.5** (исполнительное состояние — РОВНО
   из EJ, НЕ из PJ): владелец создаёт композицию с конфигурацией,
   чей `execution_config_sha256` РОВНО равен metadata-якорю
   (CONFIG_IDENTITY_MISMATCH → BLOCKED); затем публичный
   `engine.recover()` — replay СОБСТВЕННОГО EJ:
   * ожидаемый результат: `recovery_status == RECOVERED` (или
     RECOVERED_EMPTY при пустом EJ);
   * смена конфигурации при непустом журнале отклоняется самим
     движком [ФАКТ engine.py:2915-2921] — дубль-защита;
   * `recovery_ack` дописывается движком (попадёт в следующий CP).

Запрещено: инжекция мимо restore API; частичная инжекция; re-index;
пересборка записей; загрузка orphan-сегментов; восстановление EJ «не
в исходном порядке».

## 6. ШАГ 5 — POSITION_RECONSTRUCTION

1. **re-registration slot identities** из metadata (OD-H76-2): без
   metadata slot identities отсутствуют → rids честно блокированы для
   функционального продолжения (`_require_registered`); деградация
   фиксируется в отчёте.
2. публичный `vpm.recover()` — replay ТОЛЬКО СОБСТВЕННОГО PJ
   (позиционное состояние — РОВНО из PJ, НЕ из EJ):
   * `verify_continuity()` + `verify_record` каждого записывающего
     прохода — внутри самого recover();
   * результат: `recovery_status ∈ {RECOVERED, RECOVERED_EMPTY}`;
     дефект → UNRECOVERED и RECOVERY_BLOCKED (VPM_RECOVERY_FAILED);
   * ОБА водяных знака восстанавливаются НЕЗАВИСИМО (R11),
     `reset_version_anchor`, `stream_epoch`, реестры,
     position_seq_counter, period PnL;
   * RESET-переходы/наблюдения реплеируются детерминированно
     (синтетический decision-ключ воспроизводим [ФАКТ
     canonical.py:113-123]); повторный RESET в replay — no-op.
3. сверка resume-якорей metadata против публичных геттеров VPM →
   расхождение → BLOCKED (METADATA_ANCHOR_MISMATCH). Авторитет —
   журналы; metadata — только якорь.
4. (опционально) сверка снимка VPM (H76-C-8).

## 7. ШАГ 6 — AUDIT_RECONSTRUCTION

1. владелец создаёт `AuditLedger` с run_identity и политикой РОВНО
   `ap_v2_execution`; якорное равенство `audit_config_sha256` и
   `run_spec_sha256` с metadata → иначе BLOCKED;
2. публичный `ledger.recover()` — replay СОБСТВЕННОГО AJ:
   непрерывность `audit_index`, genesis-сцепка, prev-сцепка,
   пересчёт `audit_sha256` по единой проекции P-ID, run_identity
   бит-в-бит, пересборка реестров дедупа и LEDGER-операций; дефект →
   UNRECOVERED → BLOCKED (AUDIT_CHAIN_BROKEN);
3. пост-проверка: `verify_chain() == VERIFIED` (гейт H76-C-7);
   `last_audit_sha256` сверить с metadata-якорем при наличии;
4. **(Correction B) AJ НЕ реконструируется из EJ** (нереконструируем:
   многослойность, собственная chain-identity, реестры —
   JOURNAL_OWNERSHIP §2.3); потеря подтверждённого AJ-сегмента —
   RECOVERY_BLOCKED (H76-B-07/23). Легальная догонка живого процесса
   (re-delivery координатора) — не reconstruction и не меняется.

## 8. ШАГ 7 — CROSS_LAYER_VERIFICATION — ДВУСТОРОННЯЯ СВЕРКА EJ↔PJ
(Correction C; сохранена; механизм-примечания ревизированы Correction B)

### 8.0 Гейты доставки/chain/конфигурации (сохранены)

* **H76-C-6 (Audit Ledger ↔ EJ):** новый `ExecutionAuditCoordinator`
  (READY, watermark −1) над восстановленными EJ/Ledger; публичный
  `deliver()`: `all_records()` → структурная проверка →
  `observe_many("EXECUTION", суффикс)` → `reconcile(ej)` → РОВНО
  RECONCILED. Повторная доставка безопасна (дедуп). Статус !=
  RECONCILED → QUARANTINED + RECOVERY_BLOCKED (RECONCILE_NOT_RECONCILED).
* **H76-C-7:** `verify_chain() == VERIFIED`.
* **H76-C-9:** resume-якоря metadata vs восстановленные водяные
  знаки/эпохи.
* **H76-C-10/11/12:** recovery-статусы и RecoverySession; config
  identity; порядок сброса (монотонность flush_generation, корректность
  циклов, AJ-покрытие ≤ EJ, сквозной исходный порядок EJ — Correction B).
* **(Correction B, rev. C) H76-C-13:** ACK-цепочка верифицирована от
  GENESIS (штампы, монотонность, prev-связки, связки
  metadata_content_sha256, связки witness_content_sha256 — каждая ack
  разрешается в верифицированную witness-запись, отсутствие дублей
  поколения).
* **(Correction B, rev. C) H76-C-14:** witness-согласованность (режим
  F): witness-цепочка непрерывна от `witness-000000`/"GENESIS" без
  разрывов/ветвлений/дублей; witness-граница и ack-граница согласованы
  по Case-семантике: witness G без ack G → Case B (BLOCKED); ack G без
  witness G → Case C (BLOCKED); witness-записи целы и разрешаются в
  metadata.
* **(Correction C) H76-C-15:** гейт инициализации/пустого хранилища:
  intent владельца верифицирован; пустое хранилище при неизвестной
  истории → H76-B-34; пустой корень при witness-цепочке → H76-B-35;
  инициализация — только владе́льческая команда (STORAGE_DESIGN §3.8).
* **RecoverySession по незавершённым fill'ам** — РОВНО ратифицированный
  протокол (см. §10).

### 8.1 ОБЯЗАТЕЛЬНАЯ ТАБЛИЦА 1 (Correction C ТЗ §5):
**PJ transition kind → required EJ evidence → identity anchors →
recovery decision**

| PJ transition kind | Обязательные EJ-свидетельства | Identity-якоря | Recovery decision |
|---|---|---|---|
| **OPENED** (FILL-класс) | EJ `order_created` + `fill_created` с тем же (rid, stream_epoch, decision_sha256); далее: если `fill_applied` есть — transition_binding обязан быть identity-равен переходу; если нет — филл незавершён | decision_sha256, signal_sha256, verdict_sha256, stream_epoch, state_version_after, event_id, sequence_number, execution_price_sha256; position_id; fill_sha256 через order-lineage | полный якорный матч → применён (EXG-3(б) закрыт); незавершён → РОВНО RecoverySession: E2→K2a (Outcome 1/3), E3→Outcome 1, E1 (доказанное отсутствие)→Outcome 2 VOIDED, E4→Outcome 3, E6/непоказуемость→Outcome 3; противоречие якорей → BLOCKED (H76-B-21) |
| **CLOSED** (FILL-класс) | РОВНО как OPENED | РОВНО как OPENED | РОВНО как OPENED |
| **RESET_CLEARING** (RESET-класс) | EJ `reset_cancelled` (rid, stream_epoch_after) — ЕСЛИ предусмотрен фактическим сценарием (полный протокол движка пишет сводку ДО vpm.on_reset [ФАКТ engine.py:2303-2322; composition.py:730→743]). **НЕ fill_created / НЕ fill_applied — синтетический decision-ключ НЕ связывается с fill-свидетельствами (Correction B ТЗ §4)** | синтетический decision_sha256 = reset_clearing_decision_key(rid, stream_epoch_after) [ФАКТ canonical.py:113-123]; notice-якоря (event_id, sequence_number, stream_epoch_after, state_version_after); before_state (pre-reset снимок); связка с PJ `position_reset_observation` (`position_cleared=true`, pre_reset_slot) | reset_cancelled присутствует + observation подтверждена → очищенное состояние восстановлено; проверка неретроактивности (post-reset watermark applied=None, confirmed="OPEN"); reset_cancelled ОТСУТСТВУЕТ → BLOCKED (H76-B-21 RESET-класс — сценарий 13-г) |
| **ENTRY_IGNORED_POSITION_OPEN** (диагностический) | НЕ требуются (state НЕ меняется; VPM diag-dedup реестр) | decision_sha256 ignored-сигнала; definition/profile якоря | восстановить как диагностическую запись (verbatim); отсутствие EJ-свидетельств — НЕ дефект |
| **EXIT_IGNORED_NO_POSITION** (диагностический) | НЕ требуются | как выше | как выше |
| **EXECUTION_PRICE_REJECTED** (диагностический) | НЕ требуются (цена отвергнута ДО создания филла) | decision-якоря; rejection_reason | как выше |
| **POSITION_DATA_UNAVAILABLE** (диагностический) | НЕ требуются | decision-якоря; data_unavailable_reason | как выше |
| **UNSUPPORTED_OPERATION** (диагностический) | НЕ требуются | rejection_reason | как выше |

Не-transition kinds PJ (`advance_confirmation`, `protocol_violation`,
`position_data_violation`, `position_evaluation_error`,
`position_recovery_completed`): EJ-свидетельства НЕ требуются
(audit-only/внутренние); verbatim-целостность — общими гейтами.
PJ `position_reset_observation` — кросс-сверка с EJ `reset_cancelled`
по якорям notice (§9).

Механизм-примечание (Correction B): свидетельства ищутся в
ПОДТВЕРЖДЁННОЙ совместной истории (граница ack-записи) — совместность
границ EJ/PJ (один ack на цикл) делает пара (PJ transition, EJ
fill_created) доступной в одном подтверждённом мире.

### 8.2 ОБЯЗАТЕЛЬНАЯ ТАБЛИЦА 2 (Correction C ТЗ §5):
**EJ record kind → required PJ evidence → identity anchors →
recovery decision**

| EJ record kind | Обязательные PJ-свидетельства | Identity-якоря | Recovery decision |
|---|---|---|---|
| **fill_applied** (штатный и recovery-вариант) | PJ `transition` с `transition_sha256 == payload.transition_binding.transition_sha256`, kind ∈ {OPENED, CLOSED} [ФАКТ engine.py:2160-2167], ПОЛНАЯ якорная сверка 10 полей binding (§3.3 EVENT_ORDERING) | transition_sha256, position_id, transition_kind, decision_sha256, signal_sha256, verdict_sha256, stream_epoch, state_version_after, execution_price_sha256, applied_watermark | матч → филл APPLIED, позиция согласована; переход ОТСУТСТВУЕТ/НЕ совпадает → **RECOVERY_BLOCKED (H76-B-21)** — СТРОГО ЗАПРЕЩЕНО восстанавливать позицию «как применённую» по одному EJ |
| **fill_created** | PJ transition решения FILL-режима с тем же decision_sha256 (EXG-3(б) обратное направление); при отсутствии — ТОЛЬКО через RecoverySession | order_sha256, fill_sha256, decision_sha256, stream_epoch, state_version_after, execution_price_sha256 | E2→K2a (Outcome 1/3); E3→Outcome 1; E1 (zero-candidates при верифицированной continuity — полное независимое доказательство отсутствия)→Outcome 2 VOIDED; E4→Outcome 3; E6→Outcome 3; AMBIGUOUS_PJ_CANDIDATES→Outcome 3 |
| **order_created** | НЕ требуются напрямую (ордер может остаться PENDING; PJ-свидетельство приходит через его филлы) | order_sha256, (rid, stream_epoch, decision_sha256) дедуп-ключ | PENDING → честная post-restart семантика (закрытое окно без RESET → EXECUTION_BLOCKED/CLOSED_WINDOW_K1_UNRESOLVED; никакого ретроспективного Fill) |
| **order_cancelled** | НЕ требуются; при `cancellation_reason="RESET"` — кросс-сверка с RESET-набором (§9); изолированная форма без reset_cancelled/observation — легальная ПОДВЕШЕННАЯ форма RESET (сценарий 13-е) или часть согласованного E4 | order_sha256; reset_anchors | CANCELLED восстановлен |
| **reset_cancelled** | PJ `position_reset_observation` (rid, stream_epoch_after) обязан присутствовать в подтверждённой истории (механизм Correction B: единый CP-снимок — EJ reset-записи и PJ reset-записи аппендятся ДО CP; подтверждение цикла целиком делает набор совместным) | stream_epoch_after, state_version_after, trigger; digest_for(rid) | observation есть → согласовано (позиция была открыта → требуется и RESET_CLEARING, §9; не была → легально); observation ОТСУТСТВУЕТ → BLOCKED (H76-B-21 RESET-класс; механизм делает это недостижимым — наблюдение = дефект/подмена) |
| **fill_voided** | доказанное ОТСУТСТВИЕ PJ-перехода решения (R §6.4: zero verified candidates при успешной PJ-continuity) | fill_sha256, order_sha256 | VOIDED восстановлен; если переход для того же decision НАЙДЕН → противоречие → Outcome 3 / BLOCKED |
| **execution_blocked** | контекстно: для E4-классификации — PJ reset-window записи присутствуют и СОГЛАСОВАНЫ (EXG-5(B): допустимый терминальный исход, НЕ дефект) | incident-якоря (reason, fill/order_sha256) | rid остаётся заблокированным (честный исход; доставка не возобновляется); несогласованные E4-свидетельства → E6 → BLOCKED |
| **order_not_created** | НЕ требуются | decision-якоря | диагностическая |
| **recovery_ack** | НЕ требуются (EJ-внутренняя) | recovery_status, replayed_records | replay-noop |
| **execution_protocol_violation** | НЕ требуются | violation-якоря | диагностическая (fail-closed маркер) |
| **execution_evaluation_error** | НЕ требуются | error-якоря | диагностическая |

### 8.3 Правила двусторонней сверки

1. Сверка выполняется в ОБЕ стороны по таблицам 8.1/8.2; каждая пара
   (EJ-запись ↔ PJ-запись) обязана закрыться в обе стороны.
2. Если соответствие не может быть доказано — **RECOVERY_BLOCKED**
   (никаких эвристик, никаких «объяснений» расхождений).
3. EXG-3 сохранён как обязательный ориентир; гейты H76-C-5a
   (FILL-класс), H76-C-5b (RESET-класс), H76-C-5c (диагностический
   класс) — его классифицированная реализация в H7.6; замена
   односторонней проверкой ЗАПРЕЩЕНА (Correction C ТЗ §5).
4. Сверка НЕ является доказательством PI-2 (глобальный межжурнальный
   порядок) — только содержательная якорная связность.

## 9. RESET-КЛАССИФИКАЦИЯ И RESET RECOVERY MATRIX (Correction B ТЗ §4.3;
сохранено; механизм-примечания ревизированы Correction B)

Категории проверок разделены ЯВНО:

* **Обычные Fill:** EJ fill lifecycle (order_created → fill_created →
  fill_applied [+ fill_voided]); соответствующий PJ transition
  (OPENED/CLOSED); проверка EXG-3 в обе стороны; проверка идентичности
  и digest.
* **RESET_CLEARING:** PJ RESET_CLEARING; соответствующая EJ
  `reset_cancelled`, ЕСЛИ предусмотрена фактическим сценарием (полный
  протокол движка); PJ position_reset_observation; reset epoch anchors
  (reset_version_anchor = notice.state_version_after [CORRECTION-1]);
  связь с исходным состоянием позиции (before_state/pre_reset_slot);
  проверка отсутствия ретроактивного восстановления старой позиции.
  Синтетический decision-ключ НЕ связывается с обычным fill_created;
  RESET_CLEARING — НЕ обычный Fill: НЕ требует fill_created/fill_applied;
  payloads и identity-формулы НЕ изменяются.

**RESET recovery matrix (7 сценариев):**

| # | Сценарий | Достоверно известные факты | Какие записи должны существовать | Восстановимо? | Повторная обработка | Итог |
|---|---|---|---|---|---|---|
| R1 | RESET observation сохранён, RESET_CLEARING отсутствует | observation-якоря (epoch_after, state_version_after, trigger, position_cleared, pre_reset_slot) | при `position_cleared=false` — РОВНО наблюдение (очистки и не было: открытой позиции не было); при `position_cleared=true` — также RESET_CLEARING | ДА при position_cleared=false; НЕТ при true | не требуется (RESET уже в ДМ) | RECOVERY_COMPLETE / **BLOCKED (H76-B-21)** при position_cleared=true без перехода (fabricate ЗАПРЕЩЁН) |
| R2 | RESET_CLEARING сохранён, EJ reset_cancelled отсутствует | подтверждённый переход очищения | EJ reset_cancelled (rid, epoch) [фактический порядок: сводка движка ДО vpm.on_reset] + observation position_cleared=true | НЕТ | — | **RECOVERY_BLOCKED** (единый CP-снимок делает набор совместным — дефект/подмена; сценарий 13-г) |
| R3 | EJ reset_cancelled сохранён, PJ RESET_CLEARING отсутствует | подтверждённая сводка движка | PJ observation (rid, epoch); при position_cleared=true — также RESET_CLEARING | ДА при position_cleared=false (очистки не было); НЕТ при true | H7.6 notice НЕ пере-доставляет; повторная доставка — владелец/источник (идемпотентность DC-2(б)) | RECOVERY_COMPLETE / **BLOCKED** (сценарий 13-в) |
| R4 | Все RESET-записи сохранены | полный RESET-набор | observation (+RESET_CLEARING при position_cleared=true) + reset_cancelled | ДА | повторный notice той же эпохи → no-op (DC-2(б)); повторное чтение восстановленного RESET — идемпотентно | RECOVERY_COMPLETE |
| R5 | Сохранена только часть записей из разных журналов (в ПОДТВЕРЖДЁННОМ CP) | каждая присутствующая запись | по таблицам 8.1/8.2 и R1-R3 | по классификации | запрещено придумывать отсутствующие записи | RECOVERY_COMPLETE (легальные комбинации) / **BLOCKED** (любая непоказуемая комбинация) |
| R6 | Повторный RESET в новой эпохе | adjacency: epoch_after = текущая + 1 [ФАКТ manager.py:1165-1179] | observation новой эпохи; anchor новой эпохи | ДА | та же эпоха + тот же anchor → observation no-op (reset_repeat=true); та же эпоха + другой anchor → CONFLICTING_RESET (F-11/R13, владелец NQ-7) | RECOVERY_COMPLETE / **BLOCKED** при конфликте якорей (две observation одной эпохи с разными anchors) |
| R7 | Повторное чтение уже восстановленного RESET | детерминированный replay | — | ДА | идемпотентно (recover() replay; повторный notice → no-op) | RECOVERY_COMPLETE |

Дополнительно (Correction B ТЗ §4 — обязательная проверка реальных
сценариев): RESET без открытой позиции (position_cleared=false —
легально, R1/R4); RESET с открытой позицией (полный набор — R4); RESET
с незавершённым Fill (RESET приостанавливается fail-closed ДО записи
сводки и vpm.on_reset [ФАКТ engine.py:2294-2301] → подвешенная форма
13-е / RecoverySession/E4-путь); повторный ResetNotice (R6/R7 —
DC-2(б)); crash между записями RESET в EJ и PJ (13-а — в памяти,
теряется); crash после durable PJ, но до durable EJ (13-б — хвост
{PJ}, Case-правила D-C); crash после обоих журналов, но до ACK (13-б —
хвост, Case A/E D-C DC-1/DC-5 при witness-доказательстве / Case B при
живой witness-записи G / H76-B-31 в режиме N). Если реальная
последовательность не
позволяет безопасно восстановить состояние — RECOVERY_BLOCKED.
Существующие E2/E4 правила НЕ меняются.

Запрещено придумывать отсутствующие RESET-записи; НЕ связывать
синтетический RESET_CLEARING decision key с обычным fill_created.

## 10. E2/E4 ПОСЛЕ ПОЛНОГО ПЕРЕЗАПУСКА (сохранено Stage 0 — без изменений)

* **E2 после рестарта**: РОВНО семь шагов K2a; РОВНО ОДИН глобальный
  `vpm.recover()` на сессию (ED-30/INV-21/22); публичная перепроверка
  (`recovery_status == RECOVERED`, `is_applied()`, `transition_for()`
  identity-равен PJ-записи, якоря/watermarks) ДО ack; ack =
  `fill_applied(recovery)` ТОЛЬКО после шагов 1–6 без единого отказа.
* **E4 после рестарта**: Outcome 3 EXECUTION_BLOCKED — единственное
  поведение v1 (ED-29): НИ повторной доставки ResetNotice, НИ
  реконструкции RESET через VPM recover; состояние незавершённых
  order/fill СОХРАНЯЕТСЯ; E4 не авторизует глобальный проход.
* **Повторное применение Fill исключено** механизмами принятых слоёв:
  (1) VPM state_registry (PD-17); (2) `is_applied()`/`transition_for()`;
  (3) дедуп-ключ движка `(rid, stream_epoch, decision_sha256)`;
  (4) K2a-перепроверка перед ack + EXG-гейты. Exactly-once заявляется
  ТОЛЬКО в этом доказанном объёме.
* **Повторное создание виртуальной позиции** из-за ошибочного replay
  исключено: `vpm.recover()` восстанавливает occurrences из
  OPENED-переходов PJ; повторный apply на том же ключе отклоняется
  реестром.
* **RESET-границы сохраняются**: журналы не усечены; epoch floor,
  reset anchors, pre_reset_slot восстанавливаются replay'ем; старые
  эпохи отклоняются (EPOCH_MISMATCH).

## 11. МОМЕНТ, КОГДА СИСТЕМА СЧИТАЕТСЯ ВОССТАНОВЛЕННОЙ

**RECOVERY_COMPLETE** объявляется РОВНО при одновременном выполнении:

1. все три журнала восстановлены verbatim из ПОДТВЕРЖДЁННОЙ границы
   (EJ — в исходном порядке) и прошли §4-§5;
2. `engine.recovery_status` / `vpm.recovery_status` /
   `ledger.recovery_status` ∈ {RECOVERED, RECOVERED_EMPTY};
3. `verify_chain() == VERIFIED`; glue `deliver()` → RECONCILED;
4. **ДВУСТОРОННЯЯ сверка EJ↔PJ успешна в обе стороны** (таблицы
   8.1/8.2; гейты H76-C-5a/5b/5c) — Correction C;
5. RESET-классификация §9 завершена без непоказуемых комбинаций;
6. RecoverySession завершена: SESSION_PASSED, либо все незавершённые
   fill'ы получили документированные исходы (Outcome 1/2; rids с
   Outcome 3 остаются заблокированными — честный результат, не
   препятствие COMPLETE других rids);
7. все применимые якоря metadata сошлись (или metadata отсутствовала
   легально — деградация зафиксирована в отчёте);
8. **(Correction B, rev. C)** ACK-цепочка верифицирована (H76-C-13,
   включая witness-связки) и witness-цепочка верифицирована
   (H76-C-14, режим F); гейт инициализации H76-C-15 пройден
   (Correction C);
9. ни один гейт H76-C-* не провален.

Пост-Recovery flush-цикл: recovery-записи попадают в хранилище при
следующем CP.

**Деградация без slot identities** (metadata отсутствовала легально —
только Case A/E-доказанные подслучаи D-C с последующей полной
верификацией): восстановление завершается в режиме «верификация» — все
гейты целостности выполняются, функциональное продолжение восстановленных
rids блокируется до владельческой регистрации; в отчёте фиксируется
RECOVERY_COMPLETE_WITH_DEGRADATION (внутренний подстатус отчёта, НЕ
третье состояние машины).

## 12. ЗАПРЕЩЁННЫЕ ДЕЙСТВИЯ ПРОТОКОЛА (сводка)

1. auto-переход BLOCKED → COMPLETE;
2. любые мутации verbatim-записей, re-index, пересчёт record_sha256;
3. сортировка/переупорядочивание для скрытия ошибок порядка — включая
   любую перезапись исходного порядка EJ (ТЗ Correction B §2.2);
4. дописывание «недостающих» записей (в т.ч. потерянного хвоста,
   отсутствующих RESET-записей, PJ-переходов под fill_applied);
5. восстановление позиции «как применённой» по EJ без PJ-перехода;
   восстановление исполнительного состояния по PJ; позиционного — по
   EJ; **(Correction B)** восстановление PJ-переходов из неподтверждённого
   хвоста; **(Correction B)** реконструкция AJ из EJ;
6. приватные мутации VPM/движка/Ledger (только публичные API);
7. автоматическая повторная доставка/восстановление после отказа;
   повторная доставка ResetNotice со стороны H7.6;
8. включение `execution_enabled` и любая активация исполнения;
9. чтение окружения/сети/секретов; системные часы в вычислениях и в
   определении порядка подтверждений;
10. **(Correction B, rev. C)** fallback metadata/ack вне доказанных
    подслучаев закрытой таблицы D-C (отсутствие ack — НЕ
    доказательство; witness G без ack G — Case B, НЕ fallback);
    трактовка witness-записи как подтверждения цикла; автоматическое
    удаление orphan'ов; подмешивание orphan-сегментов в историю;
    **(Correction C)** автоматическое принятие пустого хранилища за
    новое (H76-B-34/35); автоматическая переинициализация ранее
    использовавшегося корня.
