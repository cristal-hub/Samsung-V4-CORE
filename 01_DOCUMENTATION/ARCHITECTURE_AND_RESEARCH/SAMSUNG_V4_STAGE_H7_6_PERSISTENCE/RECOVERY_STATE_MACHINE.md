# SAMSUNG V4 CORE — H7.6 — STAGE 0 — CORRECTION E
# RECOVERY_STATE_MACHINE.md — МАШИНА СОСТОЯНИЙ ВОССТАНОВЛЕНИЯ
# (РЕВИЗИЯ Correction E — FINAL ERROR-CODE CONSISTENCY: в STORAGE_DISCOVERY
#  коды разрешения судьбы хвоста разведены по единой классификации —
#  Case B → H76-B-31; Case C → H76-B-32; повреждение/разрыв цепочки →
#  H76-B-33; недоступность witness-ДОМЕНА целиком → H76-B-37
#  (отбирается гейтом H76-C-16 ДО содержательных проверок, НЕ H76-B-31);
#  переходы, гейты и bootstrap НЕ менялись. Correction D — гейт
#  независимости доменов
#  отказа режима F H76-C-16 (конфигурация witness_config, владельческая
#  аттестация, отдельная проверка доступности обоих мест, коды
#  H76-B-36/37); Correction C — гейт инициализации H76-C-15
#  (intent владельца, H76-B-34/35), верификация witness-цепочки от
#  witness-000000, Case-семантика подтверждения по закрытой таблице
#  D-C на шаге discovery — унаследовано; Correction B — подтверждённая
#  граница по ACK-журналу + witness (D-B), гейты H76-C-13/C-14,
#  сквозной исходный порядок EJ — унаследовано; Correction C (исходная
#  серия Stage 0) — гейты H76-C-5a/5b/5c сохранены)

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 Stage 0 — Architecture Design — **CORRECTION E**
(документ 9 из 14)
**Базовый commit:** `063bd544ad461e3c3f91228a484569f339f60897` (main;
поставка Correction D — `1ce30304b1bea101bba8b118fe04d5ad4a5340eb`;
поставка Correction C — `984995f4910ca7bd3fd9ba56a0a55d7556724fc2`;
поставка Correction B — `94ebe54a01ac925615109bf63cc147c4d0484bce`)
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION.
**Дата:** 2026-12-09. **Статус:** ПРОЕКТ (не реализация).

---

## 1. НАБОР СОСТОЯНИЙ (минимум 10, закрытый — сохранён)

```
STARTUP
STORAGE_DISCOVERY
FORMAT_VALIDATION
INTEGRITY_VALIDATION
JOURNAL_RECONSTRUCTION
POSITION_RECONSTRUCTION
AUDIT_RECONSTRUCTION
CROSS_LAYER_VERIFICATION
RECOVERY_COMPLETE
RECOVERY_BLOCKED
```

Граф легальных переходов (сохранён):

```
STARTUP → STORAGE_DISCOVERY → FORMAT_VALIDATION → INTEGRITY_VALIDATION
        → JOURNAL_RECONSTRUCTION → POSITION_RECONSTRUCTION
        → AUDIT_RECONSTRUCTION → CROSS_LAYER_VERIFICATION
        → RECOVERY_COMPLETE
 Любое состояние (кроме STARTUP/RECOVERY_COMPLETE) → RECOVERY_BLOCKED
 RECOVERY_BLOCKED → (только владелец) → STARTUP  [новая попытка с нуля]
 RECOVERY_BLOCKED → RECOVERY_COMPLETE  — ЗАПРЕЩЁН
```

Bootstrap-ветка (первичное создание; rev. Correction C — ТОЛЬКО через
явную владельческую инициализацию):
STARTUP (intent INITIALIZE_NEW) → STORAGE_DISCOVERY (пусто; отказ при
любых артефактах) → владе́льческая инициализация (storage_format.json;
witness-000000 в режиме F) → RECOVERY_COMPLETE
(семантика RECOVERED_EMPTY).
RESTRICTIONS (Correction C): intent RECOVER_EXISTING при пустом
хранилище → RECOVERY_BLOCKED (H76-B-34 — история неизвестна); пустой
корень при живой witness-цепочке → RECOVERY_BLOCKED (H76-B-35 —
хранилище стёрто, доказано). Автоматический bootstrap удалён: пустое
хранилище НЕ принимается за новое (блокер C-2).

## 2. ТАБЛИЦА СОСТОЯНИЙ

### 2.1 STARTUP (rev. Correction C/D)

* **Входные условия:** владелец предоставил: путь хранилища;
  путь witness-каталога (режим F — OD-H76-9); **конфигурацию режима F
  (rev. D — H76-DV-14): witness_root, РАЗЛИЧНЫЕ идентификаторы доменов
  отказа (failure_domain_main, failure_domain_witness), владельческая
  аттестация независимости доменов — отказ конфигурации при
  совпадении/неизвестности доменов или отсутствии аттестации**;
  значения конфигураций
  (ExecutionConfig, PositionOperationPolicy, AuditOperationPolicy
  ap_v2_execution, run identity); **явное намерение владельца
  `bootstrap_intent ∈ {INITIALIZE_NEW, RECOVER_EXISTING}` (Correction
  C — обязательный параметр; отсутствие → отказ запуска; НИКАКОГО
  автоматического выбора между «новое» и «существующее»)**; явное
  намерение «восстановить из хранилища» для RECOVER_EXISTING.
* **Допустимые действия:** валидация аргументов владельца; ЗАПРЕЩЕНО
  касаться хранилища; читать окружение/сеть; включать
  `execution_enabled`; автоматически инициализировать/переинициализировать
  хранилище.
* **Успешный переход:** STORAGE_DISCOVERY.
* **Ошибки:** дефектные аргументы владельца (в т.ч. отсутствие intent)
  → завершение с диагностикой (до входа в протокол).
* **Запрещённые переходы:** прямой переход в RECOVERY_COMPLETE (мимо
  верификации; кроме явного владельческого пути инициализации — см.
  bootstrap-ветку); RECOVERY_BLOCKED.

### 2.2 STORAGE_DISCOVERY (rev. Correction C/D)

* **Входные условия:** состояние STARTUP пройдено; пути хранилища и
  witness-каталога, конфигурация режима F (домены отказа + аттестация,
  rev. D) и intent владельца известны.
* **Допустимые действия:** чтение каталога хранилища и witness-каталога;
  **гейт независимости доменов отказа (H76-C-16 — rev. D, ПЕРЕД
  дальнейшими чтениями при witness_mode = "F"): блок witness_config
  целый (witness_root; failure_domain_main ≠ failure_domain_witness;
  domain_independence_attestation присутствует) — иначе
  RECOVERY_BLOCKED (H76-B-36); ОТДЕЛЬНАЯ проверка доступности ОБОИХ
  мест — недоступность любого домена → RECOVERY_BLOCKED (H76-B-37);
  автоматическая деградация режима, авто-детект физических дисков и
  использование пути каталога как доказательства независимости
  ЗАПРЕЩЕНЫ**;
  **гейт инициализации/пустого хранилища (H76-C-15 — Correction C):
  intent INITIALIZE_NEW → отказ при любых артефактах + владе́льческая
  инициализация (аттестация доменов + отдельные пробы обоих мест,
  witness-000000 в режиме F) → RECOVERED_EMPTY;
  intent RECOVER_EXISTING + пустой корень: witness-цепочка есть →
  H76-B-35 (стёрто), witness пуст/отсутствует → H76-B-34 (история
  неизвестна)**; обнаружение `storage_format.json`, сегментов,
  metadata, ack-записей, witness-записей, снимков, orphan `.tmp`;
  **верификация witness-цепочки от `witness-000000`/"GENESIS"
  (H76-C-14 rev. C), верификация ACK-цепочки (H76-C-13 rev. C — вкл.
  witness-связки); определение ПОДТВЕРЖДЁННОЙ ГРАНИЦЫ: наибольший G с
  целой metadata G И целой ack-записью G (вкл. witness-связку);
  разрешение судьбы хвоста по ЗАКРЫТОЙ ТАБЛИЦЕ D-C (Case-семантика
  A–F; rev. E — коды РАЗДЕЛЬНЫЕ, не смешивать): fallback ТОЛЬКО при
  доказательстве never-acked (Case A/E:
  witness-цепочка цела до G−1 и witness G отсутствует), witness G без
  ack → Case B → RECOVERY_BLOCKED (**H76-B-31**), ack G без witness G →
  Case C → RECOVERY_BLOCKED (**H76-B-32**), повреждение/разрыв/ветвление
  ack- или witness-цепочки при доступном хранилище → **H76-B-33**;
  недоступность witness-ДОМЕНА целиком → **H76-B-37** (rev. E уточняет:
  НЕ H76-B-31 — доменная недоступность, Case B и повреждение цепочки
  не смешиваются; недоступность отбирается гейтом H76-C-16 ДО
  содержательных проверок)**; построение отчёта discovery
  (включая перечень orphan-хвоста). Создание/удаление/переименование
  файлов ЗАПРЕЩЕНО. Порядок подтверждений — ТОЛЬКО по
  flush_generation и content-хеш цепочкам из содержимого; системное
  время НЕ используется.
* **Успешный переход:** FORMAT_VALIDATION (непустое хранилище с
  определённой границей) либо RECOVERY_COMPLETE (ТОЛЬКО после явной
  владе́льческой инициализации — rev. C).
* **Ошибки:** H76-B-01/02/06/07/16/17/29/31/32/33/34/35/**36/37
  (rev. D)** →
  RECOVERY_BLOCKED (включая закрытую таблицу D-C — Correction B/C и
  disaster-серию X1-X12 — Correction D).
* **Запрещённые переходы:** минование FORMAT_VALIDATION для непустого
  хранилища; любой переход в RECOVERY_COMPLETE при непустом
  хранилище с неразрешённым хвостом; загрузка orphan-сегментов;
  вывод «ack никогда не существовал» из отсутствия ack-записи (только
  Case A/E-доказательство); автоматическое принятие пустого хранилища
  за новое; автоматическая переинициализация; **(rev. D) автоматическая
  деградация режима F при недоступности witness-домена; восстановление
  из резервных копий и примирение несогласованных копий средствами
  протокола (только владельческие действия вне H7.6 — серия X1-X12)**.

### 2.3 FORMAT_VALIDATION (rev. Correction B)

* **Входные условия:** inventory discovery получен; граница определена.
* **Допустимые действия:** проверка версий (всех пяти типов: storage/
  segment/meta/**ack/witness**), соответствие journal_id каталогам,
  `flush_phase` ∈ {EJ, PJ, AJ} (Correction B — словарь
  {EJ_PREFIX, PJ, EJ_SUFFIX} Correction A заменён) и согласованность с
  journal_id, поддержка SUPPORTED_INPUT_VERSIONS. Содержимое записей
  НЕ читается (кроме полей версии/фазы).
* **Успешный переход:** INTEGRITY_VALIDATION.
* **Ошибки:** H76-B-03/04/05/09 → RECOVERY_BLOCKED.
* **Запрещённые переходы:** в RECOVERY_COMPLETE; в
  JOURNAL_RECONSTRUCTION мимо INTEGRITY_VALIDATION.

### 2.4 INTEGRITY_VALIDATION (rev. Correction B/C)

* **Входные условия:** версии признаны поддерживаемыми.
* **Допустимые действия:** verify_document_stamp каждого ПОДТВЕРЖДЁННОГО
  сегмента, metadata, ack-записи, witness-записи; parse; структурные
  проверки;
  **сквозная проверка ИСХОДНОГО ПОРЯДКА EJ: конкатенация EJ-сегментов
  в порядке поколений → непрерывный record_index 0..n−1 (замена
  фазовой перепроверки Correction A — Correction B)**; перерасчёт
  record_sha256 КАЖДОЙ записи; перерасчёт segment_digest; сегментные
  цепочки prev_segment_digest; сквозная непрерывность record_index
  каждого журнала; сквозные digest'ы против confirmed_boundary
  ack-записи; **полная верификация metadata-истории, ACK-цепочки
  (вкл. witness-связки witness_content_sha256) и witness-цепочки от
  witness-000000/"GENESIS" от GENESIS (Correction B, rev. C)**.
  Чисто вычислительные проверки; мутаций нет.
* **Успешный переход:** JOURNAL_RECONSTRUCTION.
* **Ошибки:** H76-B-08…H76-B-18, H76-B-22, H76-B-31/32/33 →
  RECOVERY_BLOCKED.
* **Запрещённые переходы:** «продолжить с повреждённой части»;
  RECOVERY_COMPLETE.

### 2.5 JOURNAL_RECONSTRUCTION (сохранено; уточнение Correction A/B/D)

* **Входные условия:** все ПОДТВЕРЖДЁННЫЕ сегменты валидны; якоря
  сошлись.
* **Допустимые действия:** инжекция verbatim-записей (ТОЛЬКО
  подтверждённой границы) в созданные пустыми EJ/PJ/AJ через
  ратифицируемый restore API (OD-H76-1); **EJ — СТРОГО в исходном
  порядке record_index (Correction B)**; пост-инжекционные публичные
  проверки (verify_continuity, verify_digest); создание композиции
  H7.5 владельцем; проверка execution_config_sha256 якоря; публичный
  `engine.recover()` (исполнительное состояние — РОВНО из EJ).
* **Успешный переход:** POSITION_RECONSTRUCTION (при
  `engine.recovery_status ∈ {RECOVERED, RECOVERED_EMPTY}`).
* **Ошибки:** H76-B-10/11 (повторные), H76-B-19, H76-B-26 →
  RECOVERY_BLOCKED.
* **Запрещённые переходы:** инжекция мимо restore API; частичная
  инжекция с «продолжением»; загрузка orphan'ов; re-index/пересортировка
  EJ;
  POSITION_RECONSTRUCTION при UNRECOVERED движка.

### 2.6 POSITION_RECONSTRUCTION (сохранено)

* **Входные условия:** EJ/PJ/AJ восстановлены; движок RECOVERED.
* **Допустимые действия:** re-registration slot identities из metadata
  (OD-H76-2); публичный `vpm.recover()` (позиционное состояние — РОВНО
  из PJ); сверка resume-якорей metadata (эпохи, оба водяных знака,
  reset anchors); опциональная сверка снимка VPM (H76-C-8).
* **Успешный переход:** AUDIT_RECONSTRUCTION
  (`vpm.recovery_status ∈ {RECOVERED, RECOVERED_EMPTY}`).
* **Ошибки:** H76-B-18/20/25/28 → RECOVERY_BLOCKED.
* **Запрещённые переходы:** приватные мутации VPM; приравнивание
  applied←confirmed (R11); восстановление позиционного состояния по
  EJ; продолжение при UNRECOVERED.

### 2.7 AUDIT_RECONSTRUCTION (сохранено; уточнение Correction B)

* **Входные условия:** VPM RECOVERED.
* **Допустимые действия:** создание AuditLedger владельцем с
  ap_v2_execution и run_identity; якорные сверки; публичный
  `ledger.recover()`; `verify_chain()` → VERIFIED.
* **Успешный переход:** CROSS_LAYER_VERIFICATION.
* **Ошибки:** H76-B-19/23 → RECOVERY_BLOCKED.
* **Запрещённые переходы:** пересборка chain мимо recover();
  **(Correction B) реконструкция AJ из EJ (нереконструируем —
  JOURNAL_OWNERSHIP §2.3)**; продолжение при UNRECOVERED/BROKEN.

### 2.8 CROSS_LAYER_VERIFICATION (rev. Correction B/C)

* **Входные условия:** все три слоя восстановлены независимо.
* **Допустимые действия:** создание НОВОГО glue-координатора (READY,
  watermark −1) над восстановленными EJ/Ledger; публичный `deliver()`
  (полный replay + reconcile → РОВНО RECONCILED); **ДВУСТОРОННЯЯ
  классифицированная сверка EJ↔PJ в обе стороны по таблицам
  RECOVERY_PROTOCOL §8.1/8.2 (гейты H76-C-5a FILL-класс / H76-C-5b
  RESET-класс / H76-C-5c диагностический класс — Correction C)**;
  **RESET-классификация по матрице RECOVERY_PROTOCOL §9**; при непустых
  `incomplete_fills()` — владельческая `open_recovery_session()` +
  `run()` (E1–E6, K2a/ED-29/ED-30/ED-31 без изменений); сводный
  публичный отчёт восстановления; (опционально) создание нового
  снимка/checkpoint в CP.
* **Успешный переход:** RECOVERY_COMPLETE (условия RECOVERY_PROTOCOL
  §11 — включая требование успешной ДВУСТОРОННЕЙ проверки EJ/PJ,
  проверки Audit Ledger, верифицированной ACK-цепочки (вкл.
  witness-связки) и witness-цепочки — Correction B, rev. C).
* **Ошибки:** H76-B-21/22/24/27 → RECOVERY_BLOCKED. Отдельно: rids с
  Outcome 3 остаются заблокированными — НЕ провал гейта (честный
  исход), фиксируется в отчёте.
* **Запрещённые переходы:** обработка НОВЫХ событий до COMPLETE;
  автоповтор deliver/session после отказа; односторонняя сверка EJ↔PJ;
  RECOVERY_COMPLETE при провале любого гейта; связывание
  синтетического RESET-ключа с fill_created.

### 2.9 RECOVERY_COMPLETE (сохранено)

* **Входные условия:** все гейты зелёные; отчёт восстановления
  сформирован.
* **Допустимые действия:** все публичные верификационные API;
  владельческий flush-цикл (в CP); владельческое продолжение работы
  через СУЩЕСТВУЮЩИЕ механизмы; создание снимков/checkpoint.
* **Ошибки:** эксплуатационная обработка принятых слоёв — вне машины
  восстановления.
* **Запрещённые переходы:** автоматическая активация исполнения;
  автоматическая подача событий.
* **Особое условие продолжения (гейт RESUME):** — как в Stage 0:
  продолжение эпох требует OD-H76-3; до ратификации RESUME для
  продолжающих инстансов честно БЛОКИРУЕТСЯ
  (EPOCH_CONTINUATION_UNAVAILABLE), верификационные и audit-функции
  полностью доступны.

### 2.10 RECOVERY_BLOCKED (сохранено; дополнено Correction C)

* **Входные условия:** ЛЮБАЯ причина H76-B-* в состояниях 2.2–2.8
  (включая H76-B-34/35 — пустое хранилище/стёртое хранилище).
* **Допустимые действия:** диагностический отчёт; владельческий разбор;
  НОВОЕ восстановление с нуля (владелец → STARTUP, с ЯВНЫМ intent);
  **(Correction B)** владельческое усечение НЕПОДТВЕРЖДЁННОГО хвоста —
  ЯВНАЯ операция с записью инцидента (STORAGE_DESIGN §6) как путь
  разблокировки H76-B-31 (в Case B — с документированным обращением
  с witness-записью G, rev. C); **(Correction C)** при H76-B-34/35 —
  восстановление из внешней резервной копии ИЛИ явная владе́льческая
  инициализация/переинициализация после полной архивации и записи
  инцидента (никогда не автоматическая; STORAGE_DESIGN §3.8).
* **Переход в RECOVERY_COMPLETE — ЗАПРЕЩЁН**; авто-ретраи;
  авто-исправления; частичное восстановление «как есть».

## 3. СВОДНАЯ ТАБЛИЦА ПЕРЕХОДОВ (сохранена Stage 0)

| Из \ В | DISCOVERY | FORMAT | INTEGRITY | JOURNAL | POSITION | AUDIT | CROSS | COMPLETE | BLOCKED |
|---|---|---|---|---|---|---|---|---|---|
| STARTUP | ✅ | — | — | — | — | — | — | только bootstrap-пусто* | — |
| DISCOVERY | — | ✅ | — | — | — | — | — | bootstrap-пусто* | ✅ |
| FORMAT | — | — | ✅ | — | — | — | — | — | ✅ |
| INTEGRITY | — | — | — | ✅ | — | — | — | — | ✅ |
| JOURNAL | — | — | — | — | ✅ | — | — | — | ✅ |
| POSITION | — | — | — | — | — | ✅ | — | — | ✅ |
| AUDIT | — | — | — | — | — | — | ✅ | — | ✅ |
| CROSS | — | — | — | — | — | — | — | ✅ | ✅ |
| BLOCKED | (владелец→STARTUP) | — | — | — | — | — | — | **ЗАПРЕЩЁН** | — |

\* bootstrap-ветка: пустое хранилище — ТОЛЬКО через явную владе́льческую
инициализацию (intent INITIALIZE_NEW; rev. Correction C).

## 4. ГЕЙТЫ H76-C-* (СВОДНЫЙ ПЕРЕЧЕНЬ — rev. Correction B/C/D)

| Гейт | Проверка | Провал |
|---|---|---|
| H76-C-4b | штампы всех подтверждённых сегментов/metadata/ack/witness | H76-B-08/16/33 |
| H76-C-4 | record_sha256 всех записей + continuity + **сквозной исходный порядок EJ при конкатенации сегментов** (пост-инжекция) | H76-B-11/14/22 |
| **H76-C-5a** (Correction C) | FILL-класс: каждый PJ OPENED/CLOSED имеет EJ order_created+fill_created-якорь; каждый EJ fill_applied имеет identity-равный PJ-переход (kind ∈ {OPENED, CLOSED}) и полную сверку 10 полей binding | H76-B-21 |
| **H76-C-5b** (Correction B/C) | RESET-класс: RESET_CLEARING ↔ reset_cancelled ↔ observation (position_cleared-дискриминатор); синтетический ключ НЕ связывается с fill_created; reset-якоря согласованы; неретроактивность | H76-B-21 |
| **H76-C-5c** (Correction C) | диагностические PJ kinds/переходы: EJ-свидетельства НЕ требуются; verbatim-целостность общими гейтами | — (ложных отказов нет) |
| H76-C-6 | glue deliver() → РОВНО RECONCILED | H76-B-24 |
| H76-C-7 | verify_chain() == VERIFIED | H76-B-23 |
| H76-C-8 | снимок VPM (если подтверждён metadata-ссылкой) == перерасчёт state_snapshot(); binding == подтверждённой границе | H76-B-28 |
| H76-C-9 | resume-якоря metadata == восстановленные эпохи/водяные знаки | H76-B-18 |
| H76-C-10 | engine/vpm/ledger recovery_status; RecoverySession завершён документированными исходами; vpm_recover_calls ∈ {0,1} по ED-30 | H76-B-25/26/27 |
| H76-C-11 | config identity (execution/position/audit/run) == якорям | H76-B-19 |
| H76-C-12 | порядок сброса: монотонность flush_generation, корректность циклов, AJ-покрытие ≤ EJ, сквозной исходный порядок EJ, RESET-набор одного CP | H76-B-22 |
| **H76-C-13** (Correction B, rev. C) | ACK-цепочка: штампы, монотонность ack_index/flush_generation, prev_ack_sha256 от GENESIS без разрывов, отсутствие дублей поколения, связки metadata_content_sha256 разрешаются, **связки witness_content_sha256 разрешаются в верифицированные witness-записи (rev. C)** | H76-B-31/32/33 |
| **H76-C-14** (Correction B, rev. C) | witness-согласованность (режим F): witness-цепочка непрерывна от witness-000000/"GENESIS" без разрывов/ветвлений/дублей; Case-семантика: witness G без ack G → Case B → BLOCKED (H76-B-31); ack G без witness G → Case C → BLOCKED (H76-B-32); witness-записи целы и разрешаются в metadata; witness-граница == ack-границе в верифицированном установившемся состоянии | H76-B-31/32/33 |
| **H76-C-15** (NEW — Correction C) | гейт инициализации/пустого хранилища: intent владельца ∈ {INITIALIZE_NEW, RECOVER_EXISTING} верифицирован; пустой корень + witness-цепочка → H76-B-35; пустой корень + пустой witness → H76-B-34; инициализация — только владе́льческая команда; автоматическая переинициализация исключена | H76-B-34/35 |
| **H76-C-16** (NEW — Correction D) | гейт независимости доменов отказа режима F (H76-DV-14): блок `witness_config` в storage_format.json (rev. D) целый — witness_root; failure_domain_main ≠ failure_domain_witness (совпадение/неизвестность → отказ); `domain_independence_attestation` присутствует (владельческое подтверждение независимости; путь каталога НЕ доказательство; авто-детект физических дисков НЕ выполняется); ОТДЕЛЬНАЯ проверка доступности ОБОИХ мест (при инициализации — отдельные пробы записи+fsync+чтения-назад в каждом домене; при каждом запуске восстановления — отдельная проверка доступности) | H76-B-36 (независимость не подтверждена/домены совпадают); H76-B-37 (домен недоступен) |

## 5. ИДЕМПОТЕНТНОСТЬ И ПОВТОРНЫЕ ПОПЫТКИ (сохранено)

* Вся машина детерминирована: те же сегменты → те же результаты.
* Прерванный (краш) recovery перезапускается с нуля; durable-следы —
  только легитимные recovery-записи в журналах.
* Повторная попытка после RECOVERY_BLOCKED — только через владельца и
  STARTUP (полный проход гейтов заново); «продолжить с места отказа»
  НЕ существует.
