# SAMSUNG V4 CORE — H7.6 — STAGE 0
# H7_6_EVIDENCE_TRACEABILITY_MATRIX.md — МАТРИЦА ТРАССИРУЕМОСТИ
# АРХИТЕКТУРНЫХ УТВЕРЖДЕНИЙ К ПЕРВИЧНЫМ КОНТРАКТАМ

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 Stage 0 — INDEPENDENT OWNER RATIFICATION AUDIT
(документ 4 из 8 досье)
**Базовый commit аудита:** `c696a28eebebec16f26ee464172003ccf2952ca4`
**Дата:** 2026-12-09.

**Формат:** Architecture Claim → Stage 0 Document (раздел) → Primary
Contract (файл/контракт) → Evidence (что именно проверено) → Status.
Статусы: **CONFIRMED** (первичный контракт полностью подтверждает),
**CONFIRMED WITH NOTE** (подтверждено с существенной оговоркой,
зафиксированной документацией или аудитом), **PARTIALLY CONFIRMED**,
**NOT CONFIRMED**, **CONTRADICTED**. Утверждение НЕ считается
доказанным потому, что оно повторено в нескольких документах Stage 0 —
только по первичному контракту.

---

## 1. ПОРЯДОК ОПЕРАЦИЙ И ЖУРНАЛЫ (Fill-контур)

| # | Architecture Claim | Stage 0 Document | Primary Contract | Evidence | Status |
|---|---|---|---|---|---|
| C-01 | Фактический порядок Fill: EJ fill_created → PJ transition (vpm.apply) → EJ fill_applied (confirm_fill_applied) | OVERVIEW §3.1; CRASH §0; AUDIT_REPORT §4.1 | virtual_execution/composition.py `_execute_apply` (~597-632); engine.py (1875-1899; 2065-2192) | vpm.apply() выполняется строкой ~607, confirm_fill_applied — строкой ~624; fill_created аппендится в Шаге 1 ДО apply; между apply и confirm — только чтение watermark'ов | **CONFIRMED** |
| C-02 | confirm_fill_applied допускает ТОЛЬКО state-changing kind ∈ {OPENED, CLOSED} | RECOVERY_PROTOCOL §8.2 (строка fill_applied) | engine.py ~2160-2167 | явная проверка `transition.transition_kind not in (VP_OPENED, VP_CLOSED)` → PROTOCOL_VIOLATION + ExecutionStateError | **CONFIRMED** |
| C-03 | EJ fill_applied несёт 10-полевый transition_binding | RECOVERY_PROTOCOL §8.2; STATE_MACHINE H76-C-5a | engine.py ~2181-2187; virtual_position/model.py TRANSITION_IDENTITY_FIELDS (343-359) | append fill_applied с payload {fill_sha256, order_sha256, transition_binding}; identity перехода включает decision/signal/verdict_sha256, stream_epoch, state_version_after, execution_price_sha256 и др. | **CONFIRMED** |
| C-04 | EJ упорядочен РОВНО по record_index; continuity 0..n−1 — публичный контракт | OVERVIEW §3.1; STORAGE §3.2 п.3; JOURNAL §2.1 | virtual_execution/journal.py all_records (110-112); verify_continuity (182-193) | all_records — кортеж в append-порядке; verify_continuity итерирует enumerate и fail-closed на дыре; append: record_index = len(_records) | **CONFIRMED** |
| C-05 | Записи журналов — deep-frozen canonical-JSON (NaN/Infinity отклоняются) | OVERVIEW §2 | journal.py append (deep_freeze(jsonable_copy(record))) | append → freeze_payload → deep_freeze | **CONFIRMED** |
| C-06 | EJ kinds — закрытый словарь РОВНО 11 | JOURNAL §2.1 | virtual_execution/dictionaries.py:44-56 EXECUTION_RECORD_KINDS | ровно 11 kinds; append отказывает вне словаря | **CONFIRMED** |
| C-07 | PJ kinds 7; переходы 8; state-changing РОВНО {OPENED, CLOSED, RESET_CLEARING} | JOURNAL §2.2; RECOVERY_PROTOCOL §8.1 | virtual_position/dictionaries.py:39-57, 213-229 | STATE_CHANGING_KINDS = (OPENED, CLOSED, RESET_CLEARING) | **CONFIRMED** |
| C-08 | Identity-формула EJ: six-field без processing_timestamp и record_sha256 (V-9=B) | JOURNAL §2.1; SCHEMA §4.4 | journal.py append/record_sha256_of; identity.py | base = {record_index, kind, source, runtime_instance_id, event_time, payload}; sha над base | **CONFIRMED** |
| C-09 | segment_digest пересчитывается по композиции digest() источника (six-field; AJ — journal_record_identity_payload) | STORAGE §3.2 п.5 | audit_ledger/reconcile.py record_identity_for_digest (61-73) | position/execution — ЯВНАЯ six-field форма; контракт digest() источника | **CONFIRMED** |

## 2. RESET-КОНТУР

| # | Claim | Stage 0 | Primary Contract | Evidence | Status |
|---|---|---|---|---|---|
| C-10 | RESET-протокол движка: order_cancelled(RESET) per PENDING → инспекция unresolved fills (приостановка fail-closed) → сводная reset_cancelled — ВСЁ ДО vpm.on_reset | RECOVERY_PROTOCOL §9; CRASH 13-е; OVERVIEW §3.1 | virtual_execution/engine.py on_reset (~2258-2322) | Шаг 2 отменяет PENDING; Шаг 3: unresolved → ExecutionStateError («RESET приостановлен…до vpm.on_reset»); затем append reset_cancelled со сводкой и digest_for(rid) | **CONFIRMED** |
| C-11 | VPM on_reset: сначала position_reset_observation (position_cleared, pre_reset_slot), затем RESET_CLEARING только при открытой позиции | RECOVERY_PROTOCOL §9/§8.1; JOURNAL §2.2 | virtual_position/manager.py (~1255-1290) | observation аппендится первой (position_cleared = cleared_transition is not None); RESET_CLEARING — только if cleared_transition is not None | **CONFIRMED** |
| C-12 | Синтетический decision_sha256 RESET_CLEARING = canonical_sha256({rid, epoch_after, reset_clearing: True}); signal/verdict = None | JOURNAL §2.2; RECOVERY_PROTOCOL §9 | virtual_position/canonical.py reset_clearing_decision_key (113-123) | тело функции точно соответствует; переход получает synthetic_decision, signal_sha256=None, verdict_sha256=None | **CONFIRMED** |
| C-13 | Смежность эпох +1 обязательна; старо-эпохальные ключи структурно недостижимы; повторный RESET той же эпохи — no-op (DC-2(б)) | RECOVERY_PROTOCOL §9 R6; STORAGE §3.2 | manager.py on_reset (~1160-1185 EPOCH_MISMATCH; CONFLICTING_RESET) | явные проверки epoch_after == stream_epoch + 1 и конфликта якорей | **CONFIRMED** |
| C-14 | RESET не требует fill_created/fill_applied; синтетический ключ НЕ связывается с fill-свидетельствами | RECOVERY_PROTOCOL §9 (запрет); H76-C-5b | canonical.py (синтетический ключ) + таблицы 8.1/8.2 (RESET-класс отдельный) | ключ не содержит fill-якорей; гейты C-5b/C-5c разведены | **CONFIRMED** |

## 3. АУДИТ-КОНТУР И GLUE

| # | Claim | Stage 0 | Primary Contract | Evidence | Status |
|---|---|---|---|---|---|
| C-15 | ledger.recover() — replay СОБСТВЕННОГО журнала, chain от genesis, пересборка реестров; без обращения к слой-журналам | RECOVERY_PROTOCOL §7; JOURNAL §2.3 | audit_ledger/ledger.py recover (~211-300) | докстринг «БЕЗ обращения к слой-журналам»; prev_hash = genesis; пересчёт audit_sha256 | **CONFIRMED** |
| C-16 | glue deliver(): fresh all_records → observe_many суффикса → reconcile → РОВНО RECONCILED; QUARANTINED при отказе; повтор безопасен (дедуп) | RECOVERY_PROTOCOL §8.0 H76-C-6; CRASH 11 | execution_audit_glue/coordinator.py deliver (~250-377) | «glue НЕ кеширует записи»; fail-closed QUARANTINED терминален; watermark не двигается при отказе | **CONFIRMED** |
| C-17 | AJ НЕ реконструируем из EJ (многослойность; собственная chain-identity) | JOURNAL §2.3; RECOVERY_PROTOCOL §7 п.4 | reconcile.py (V2_ENABLED_LAYERS — не только EXECUTION) + ledger chain-identity | identity-формы покрывают Reader/Signal/Risk слои, отсутствующие в EJ | **CONFIRMED** |
| C-18 | E2/E4 recovery API существует и ратифицирован: incomplete_fills, resolve_incomplete_fill, open_recovery_session, resume_delivery_after_owner_review; run() запрещён при открытой сессии | RECOVERY_PROTOCOL §10; CRASH 14/15 | virtual_execution/engine.py:277, 2487; composition.py:1093-1098; run() guard (~373-385) | все API найдены; guard `_recovery_session_open` в run() | **CONFIRMED** |
| C-19 | Режимы драйвера — РОВНО batch_post_pass | interleaved (несколько Fill на окно — штатно) | CRASH A7/A8; OVERVIEW §3.1 | composition.py run (~373-385) | явная проверка mode; else → ExecutionInputError | **CONFIRMED** |

## 4. ХРАНИЛИЩЕ И DURABILITY

| # | Claim | Stage 0 | Primary Contract | Evidence | Status |
|---|---|---|---|---|---|
| C-20 | Единственный принятый durable-примитив — H2 write_document_once: существующий каталог, запрет перезаписи, tempfile + fsync файла + os.replace; штампы content_sha256 | OVERVIEW §2; STORAGE §2.1/§4 | Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/validators/persistence.py (write_document_once, stamp/verify) | полный код прочитан: каталог обязан существовать; exists → PersistenceError; mkstemp+fsync+replace | **CONFIRMED** |
| C-21 | dir-fsync — «Дополнение H7.6», НЕ изменение H2; per-domain fsync — rev. D | STORAGE §4; H76-DV-14 | persistence.py (проверено: fsync ТОЛЬКО файла; dir-fsync отсутствует) | Claim корректно ЧИТАЕТ факт: примитив dir-fsync не выполняет; обязательность дополнения — требование к будущей обёртке | **CONFIRMED WITH NOTE** (IA-N1: долговечность ack/witness зависит от будущего dir-fsync; обязательные тесты R2/R8 — BL-5) |
| C-22 | Весь H-конвейер in-memory: 9 пакетов не выполняют дискового/сетевого I/O | OVERVIEW §2 | grep open(/socket/urllib/fsync/tempfile по decision_stream, signal_interpretation, risk_gate, decision_engine, virtual_position, virtual_execution, audit_ledger, execution_audit_glue, runtime_orchestration | 0 вхождений в production-файлах | **CONFIRMED** |
| C-23 | Записи — canonical-JSON-безопасны; долговременное хранение без перепаковки и без изменения identity-формул | OVERVIEW §2/§3 | journal.py append (jsonable_copy+deep_freeze); identity-формулы слоёв | хранение verbatim не нарушает ни одной формулы | **CONFIRMED** |
| C-24 | DecisionJournal не имеет per-record record_sha256 → upstream не персистентится в v1 | JOURNAL §7; OPEN_DECISIONS R-H76-3/4 | grep record_sha256 по decision_engine — пусто | платформенный факт подтверждён | **CONFIRMED** |
| C-25 | Системное время НЕ используется в определении порядка подтверждений (только flush_generation + content-хеш цепочки) | H76-DV-9; JOURNAL §5 | контракт «storage_created_at_utc — вне identity» (все форматы §5.x); отсутствие time-логики в доказательствах П1-П11 | подтверждается конструцией форматов; в runtime-коде реализация не начата — проверка проектная | **CONFIRMED** (проект; проверяемо тестами R8) |

## 5. ACK/WITNESS/BOOTSTRAP (проектные утверждения — доказательства по построению)

| # | Claim | Stage 0 | Primary Contract / Basis | Evidence | Status |
|---|---|---|---|---|---|
| C-26 | ACK(G) ⇒ WP(G); ¬WP(G) при целой цепочке ⇒ ¬ACK(G) (Case A/E — доказуемый never-acked) | AUDIT_REPORT §4.8 П1-П2; JOURNAL §6 | порядок фаз 5→6 + VERIFY-2 + write-once witness + fsync файла и каталога witness-домена | логика воспроизведена независимо; опирается на атомарность rename и честную crash-модель (краш не удаляет записанный файл) | **CONFIRMED** (в границах crash-модели; граница задокументирована) |
| C-27 | Утрата ack после commit наблюдаема как Case B (witness G жив) — не маскируется | AUDIT_REPORT П3; CRASH W3 | witness-предшественник во ВТОРОМ месте (домен W) | импликация корректна; маскировка требует согласованного удаления в обоих доменах — вне v1 | **CONFIRMED** |
| C-28 | Формы «ack без witness» (режим F) и «EJ fill_applied durable без PJ» — структурно недостижимы | CRASH §3 (таблица форм хвоста); A4 | порядок фаз; VERIFY-2; связка witness_content_sha256 | недостижимость следует из однонаправленного потока фаз; наблюдение → Case C / H76-B-22 | **CONFIRMED** |
| C-29 | Ацикличность хеш-связок: сегменты → metadata → witness → ack | AUDIT_REPORT §4.7; JOURNAL §5 | форматы §5.1/5.3/5.4/5.5 (metadata без witness/ack-ссылок; witness без ack-ссылки) | граф зависимостей воспроизведён по форматам — цикл невозможен | **CONFIRMED** |
| C-30 | Пустое хранилище локально неотличимо от стёртого (теорема); RECOVERED_EMPTY — только владельческая инициализация | AUDIT_REPORT §4.9 П5; STORAGE §3.8 | теорема неразличимости применена к хранилищу целиком; witness-000000 как независимый след (режим F) | рассуждение корректно; в режиме N ограничение зафиксировано честно | **CONFIRMED** |

## 6. НЕПОДТВЕРЖДЁННЫЕ / ОГОВОРОЧНЫЕ УТВЕРЖДЕНИЯ — СВОДКА

**Итоговый подсчёт по фактическим строкам C-01…C-30 (проверен
построчно, Correction H-2): 30 claims = 29 CONFIRMED +
1 CONFIRMED WITH NOTE; 0 PARTIALLY CONFIRMED; 0 NOT CONFIRMED;
0 CONTRADICTED.** Единственная строка с оговоркой — C-21; статусы
строк при Correction H НЕ менялись (статус следует из доказательной
базы, не из статистики).

* **CONFIRMED WITH NOTE:** C-21 (dir-fsync) — единственное
  утверждение с материальной оговоркой: durability ack/witness
  зависит от БУДУЩЕГО дополнения, а не от текущего H2-примитива.
  Не является противоречием (документация корректно разделяет
  ответственности), но превращается в обязательное условие
  реализации (BL-5, документ 8 §2/§4).
* **PARTIALLY CONFIRMED:** нет.
* **NOT CONFIRMED:** нет.
* **CONTRADICTED:** нет — ни одно существенное утверждение Stage 0
  не противоречит первичным контрактам.

**Методологическая честность:** утверждения классов C-25…C-30
(проектные, реализация не начата) подтверждены как ЛОГИЧЕСКИ
корректные построения поверх проверенных контрактов; их
динамическая проверка (crash-injection) — обязательная часть R8 и
не входит в Stage 0 ratification. Это отражено в ограничениях
(документ 6).

## 7. ИСТОЧНИКИ ПЕРВИЧНЫХ КОНТРАКТОВ (полный список изученного кода)

* virtual_execution/: journal.py (199 строк, полный), composition.py
  (_execute_apply, run, resume/recovery-session), engine.py (fill
  lifecycle, on_reset, recover — фрагменты 1870-2335, 2860-3005),
  dictionaries.py (EXECUTION_RECORD_KINDS).
* virtual_position/: manager.py (on_reset ~1108-1295), canonical.py
  (reset_clearing_decision_key), model.py (TRANSITION_IDENTITY_FIELDS),
  dictionaries.py (kinds/state-changing).
* audit_ledger/: ledger.py (recover ~205-300), reconcile.py
  (record_identity_for_digest).
* execution_audit_glue/coordinator.py (deliver ~245-285).
* Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/validators/persistence.py
  (полный, 146 строк).
* Граничные сканы: I/O-запреты по 9 пакетам; record_sha256 в
  decision_engine; presence E2/E4 API.

---

## CORRECTION H — CHANGELOG (2026-12-09)

* **H-2:** выполнен построчный пересчёт всех 30 строк C-01…C-30 —
  фактическое распределение: **29 CONFIRMED + 1 CONFIRMED WITH NOTE
  (C-21); 0 PARTIALLY CONFIRMED / NOT CONFIRMED / CONTRADICTED**.
  Итог внесён явной строкой в §6; сами статусы строк НЕ изменялись
  (каждый статус проверен по своей доказательной базе).
* Синхронизировано с Executive Summary (§0 п.1) — прежние значения
  «27 CONFIRMED / 3 CONFIRMED WITH NOTE» в досье устранены.
