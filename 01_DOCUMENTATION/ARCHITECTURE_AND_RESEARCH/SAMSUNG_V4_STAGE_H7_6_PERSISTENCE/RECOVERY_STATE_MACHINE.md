# SAMSUNG V4 CORE — H7.6 — STAGE 0
# RECOVERY_STATE_MACHINE.md — МАШИНА СОСТОЯНИЙ ВОССТАНОВЛЕНИЯ

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 Stage 0 — Architecture Design (документ 9 из 14)
**Базовый commit:** `709343c83c2d15b8b32f6d68782ddbf61826cffb` (main)
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION.
**Дата:** 2026-12-08. **Статус:** ПРОЕКТ (не реализация).

---

## 1. НАБОР СОСТОЯНИЙ (ТЗ §6 — минимум 10, закрытый)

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

Граф легальных переходов:

```
STARTUP → STORAGE_DISCOVERY → FORMAT_VALIDATION → INTEGRITY_VALIDATION
        → JOURNAL_RECONSTRUCTION → POSITION_RECONSTRUCTION
        → AUDIT_RECONSTRUCTION → CROSS_LAYER_VERIFICATION
        → RECOVERY_COMPLETE
 Любое состояние (кроме STARTUP/RECOVERY_COMPLETE) → RECOVERY_BLOCKED
 RECOVERY_BLOCKED → (только владелец) → STARTUP  [новая попытка с нуля]
 RECOVERY_BLOCKED → RECOVERY_COMPLETE  — ЗАПРЕЩЁН (ТЗ §6)
```

Bootstrap-ветка (пустое хранилище, первый запуск):
STARTUP → STORAGE_DISCOVERY (пусто) → RECOVERY_COMPLETE
(семантика RECOVERED_EMPTY; создание артефактов — только по
владельческой команде инициализации, не по recovery-пути).

## 2. ТАБЛИЦА СОСТОЯНИЙ

Каждое состояние специфицирует: входные условия; допустимые действия;
успешный переход; возможные ошибки (причины H76-B-* по
FAILURE_AND_CORRUPTION_MATRIX); запрещённые переходы.

### 2.1 STARTUP

* **Входные условия:** владелец предоставил: путь хранилища; значения
  конфигураций (ExecutionConfig, PositionOperationPolicy,
  AuditOperationPolicy ap_v2_execution, run identity); явное намерение
  «восстановить из хранилища» или «bootstrap пустого хранилища».
* **Допустимые действия:** валидация аргументов владельца; ЗАПРЕЩЕНО
  касаться хранилища; ЗАПРЕЩЕНО читать окружение/сеть; ЗАПРЕЩЕНО
  включать `execution_enabled`.
* **Успешный переход:** STORAGE_DISCOVERY.
* **Ошибки:** аргументы владельца дефектны → завершение с
  диагностикой (не RECOVERY_BLOCKED — до входа в протокол);
  протокол не начинается.
* **Запрещённые переходы:** прямой переход в RECOVERY_COMPLETE (мимо
  верификации); RECOVERY_BLOCKED (нет инцидентов до discovery).

### 2.2 STORAGE_DISCOVERY

* **Входные условия:** состояние STARTUP пройдено; путь хранилища
  известен.
* **Допустимые действия:** чтение каталога; обнаружение
  `storage_format.json`, сегментов, metadata, снимков, orphan `.tmp`;
  вычисление перечня поколений; построение отчёта discovery.
  Создание/удаление/переименование файлов ЗАПРЕЩЕНО.
* **Успешный переход:** FORMAT_VALIDATION (непустое хранилище) либо
  RECOVERY_COMPLETE (пустое bootstrap-хранилище: нет ни формата, ни
  сегментов; артефакты создаст владельческий init, не recovery).
* **Ошибки:** H76-B-01 (корень), H76-B-02 (формат отсутствует при
  сегментах), H76-B-06/H76-B-29 (пропуски/немонотонность поколений)
  → RECOVERY_BLOCKED.
* **Запрещённые переходы:** минование FORMAT_VALIDATION для непустого
  хранилища; любой переход в RECOVERY_COMPLETE при непустом хранилище.

### 2.3 FORMAT_VALIDATION

* **Входные условия:** inventory discovery получен.
* **Допустимые действия:** проверка версий (всех четырёх типов),
  соответствие journal_id каталогам, поддержка
  SUPPORTED_INPUT_VERSIONS. Содержимое записей НЕ читается (кроме
  полей версии).
* **Успешный переход:** INTEGRITY_VALIDATION.
* **Ошибки:** H76-B-03/H76-B-04/H76-B-05 → RECOVERY_BLOCKED.
* **Запрещённые переходы:** в RECOVERY_COMPLETE; в
  JOURNAL_RECONSTRUCTION мимо INTEGRITY_VALIDATION.

### 2.4 INTEGRITY_VALIDATION

* **Входные условия:** версии признаны поддерживаемыми.
* **Допустимые действия:** verify_document_stamp каждого сегмента и
  metadata; parse; структурные проверки; перерасчёт record_sha256
  КАЖДОЙ записи по формуле СВОЕГО слоя; перерасчёт segment_digest;
  сегментная цепочка prev_segment_digest; сквозная непрерывность
  record_index; сквозной digest журнала; сравнение с якорями
  metadata (при наличии). Чисто вычислительные проверки; мутаций нет.
* **Успешный переход:** JOURNAL_RECONSTRUCTION.
* **Ошибки:** H76-B-08…H76-B-18 → RECOVERY_BLOCKED.
* **Запрещённые переходы:** «продолжить с повреждённой части»;
  RECOVERY_COMPLETE.

### 2.5 JOURNAL_RECONSTRUCTION

* **Входные условия:** все сегменты валидны; якоря сошлись.
* **Допустимые действия:** инжекция verbatim-записей в созданные
  пустыми EJ/PJ/AJ через ратифицируемый restore API (OD-H76-1);
  пост-инжекционные публичные проверки (verify_continuity,
  verify_digest); создание композиции H7.5 владельцем; проверка
  execution_config_sha256 якоря; публичный `engine.recover()`.
* **Успешный переход:** POSITION_RECONSTRUCTION (при
  `engine.recovery_status ∈ {RECOVERED, RECOVERED_EMPTY}`).
* **Ошибки:** H76-B-10/H76-B-11 (повторные, при отказе restore),
  H76-B-19 (CONFIG_IDENTITY_MISMATCH), H76-B-26 (ENGINE_RECOVERY_
  FAILED) → RECOVERY_BLOCKED.
* **Запрещённые переходы:** инжекция мимо restore API (приватные
  поля); частичная инжекция с «продолжением»; POSITION_RECONSTRUCTION
  при UNRECOVERED движка.

### 2.6 POSITION_RECONSTRUCTION

* **Входные условия:** EJ/PJ/AJ восстановлены; движок RECOVERED.
* **Допустимые действия:** re-registration slot identities из
  metadata (ратифицируемый публичный метод, OD-H76-2); публичный
  `vpm.recover()`; сверка resume-якорей metadata (эпохи, оба водяных
  знака, reset anchors); опциональная сверка снимка VPM (H76-C-8).
* **Успешный переход:** AUDIT_RECONSTRUCTION
  (`vpm.recovery_status ∈ {RECOVERED, RECOVERED_EMPTY}`).
* **Ошибки:** H76-B-20, H76-B-18, H76-B-25, H76-B-28 →
  RECOVERY_BLOCKED.
* **Запрещённые переходы:** приватные мутации VPM; «приравнивание»
  applied←confirmed (R11-запрет наследуется); продолжение при
  UNRECOVERED.

### 2.7 AUDIT_RECONSTRUCTION

* **Входные условия:** VPM RECOVERED.
* **Допустимые действия:** создание AuditLedger владельцем с
  ап_v2_execution и run_identity; якорные сверки
  audit_config_sha256/run_spec_sha256; публичный `ledger.recover()`
  (chain от genesis, реестры); `verify_chain()` → VERIFIED.
* **Успешный переход:** CROSS_LAYER_VERIFICATION.
* **Ошибки:** H76-B-19, H76-B-23 → RECOVERY_BLOCKED.
* **Запрещённые переходы:** пересборка chain мимо recover();
  продолжение при UNRECOVERED/BROKEN.

### 2.8 CROSS_LAYER_VERIFICATION

* **Входные условия:** все три слоя восстановлены независимо.
* **Допустимые действия:** создание НОВОГО glue-координатора
  (READY, watermark −1) над восстановленными EJ/Ledger; публичный
  `deliver()` (полный replay + reconcile → РОВНО RECONCILED);
  гейт H76-C-5 (EJ↔PJ якорная связность); при непустых
  `incomplete_fills()` — владельческая `open_recovery_session()` +
  `run()` (E1–E6, K2a/ED-29/ED-30/ED-31 без изменений); сводный
  публичный отчёт восстановления; (опционально) создание нового
  снимка/checkpoint в CP.
* **Успешный переход:** RECOVERY_COMPLETE (условия §9
  RECOVERY_PROTOCOL).
* **Ошибки:** H76-B-21/H76-B-22 (якорная связность), H76-B-24
  (RECONCILE_NOT_RECONCILED), H76-B-27 (RECOVERY_SESSION_FAILED) →
  RECOVERY_BLOCKED. Отдельно: rids с Outcome 3 остаются
  заблокированными — это НЕ провал гейта (честный исход), фиксируется
  в отчёте.
* **Запрещённые переходы:** обработка НОВЫХ событий до COMPLETE;
  автоповтор deliver/session после отказа; RECOVERY_COMPLETE при
  провале любого гейта.

### 2.9 RECOVERY_COMPLETE

* **Входные условия:** все гейты зелёные; отчёт восстановления
  сформирован.
* **Допустимые действия:** все публичные верификационные API;
  владельческий flush-цикл (в CP); владельческое продолжение работы
  через СУЩЕСТВУЮЩИЕ механизмы (run()/deliver() владельцем);
  создание снимков/checkpoint.
* **Ошибки:** обычная эксплуатационная обработка принятых слоёв
  (QUARANTINED glue и т.п.) — вне машины восстановления.
* **Запрещённые переходы:** автоматическая активация исполнения;
  автоматическая подача событий; переход в RECOVERY_BLOCKED задним
  числом (инциденты после COMPLETE — эксплуатационные, обрабатываются
  принятыми механизмами).
* **Особое условие продолжения (гейт RESUME):** подача нового потока
  событий восстановленным инстансам требует продолжения эпох
  (next_expected_epoch из resume-якорей; первые события должны нести
  РОВНО эти эпохи; иначе принятые слои отклонят — EPOCH_MISMATCH —
  и glue/владелец получат честный отказ). Возможность initialize
  runtime-инстанса с продолжающей эпохой — НЕСОВМЕСТИМОСТЬ, требующая
  владельческого решения (OD-H76-3, OPEN_DECISIONS §3): до её
  ратификации RESUME для продолжающих инстансов честно БЛОКИРУЕТСЯ
  (EPOCH_CONTINUATION_UNAVAILABLE), при этом верификационные и
  audit-функции остаются полностью доступными.

### 2.10 RECOVERY_BLOCKED

* **Входные условия:** ЛЮБАЯ причина H76-B-* в состояниях 2.2–2.8.
* **Допустимые действия:** формирование диагностического отчёта
  (журнал/сегмент/индекс/причина/якоря); владельческий разбор;
  НОВОЕ восстановление с нуля (владелец → STARTUP).
* **Допустимые действия НЕ существуют:** переход в
  RECOVERY_COMPLETE — ЗАПРЕЩЁН (ТЗ §6); авто-ретраи; авто-исправления;
  частичное восстановление «как есть».
* **Запрещённые переходы:** RECOVERY_COMPLETE; RECOVERY_BLOCKED →
  любое рабочее состояние.

## 3. СВОДНАЯ ТАБЛИЦА ПЕРЕХОДОВ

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

\* bootstrap-ветка: пустое хранилище (нет формата, нет сегментов) —
легальный первый запуск; артефакты создаёт владельческая
инициализация, не recovery-путь.

## 4. ГЕЙТЫ H76-C-* (СВОДНЫЙ ПЕРЕЧЕНЬ ДЛЯ CROSS_LAYER_VERIFICATION)

| Гейт | Проверка | Провал |
|---|---|---|
| H76-C-4b | штампы всех сегментов/metadata | H76-B-08/16 |
| H76-C-4 | record_sha256 всех записей + continuity (пост-инжекция) | H76-B-11/14 |
| H76-C-5 | каждый durable PJ state-changing переход имеет EJ fill_created-якорь (decision_sha256, stream_epoch) | H76-B-21 |
| H76-C-6 | glue deliver() → РОВНО RECONCILED | H76-B-24 |
| H76-C-7 | verify_chain() == VERIFIED | H76-B-23 |
| H76-C-8 | снимок VPM (если есть) == перерасчёт state_snapshot() | H76-B-28 |
| H76-C-9 | resume-якоря metadata == восстановленные эпохи/водяные знаки | H76-B-18 |
| H76-C-10 | engine/vpm/ledger recovery_status; RecoverySession завершён документированными исходами; vpm_recover_calls ∈ {0,1} по ED-30 | H76-B-25/26/27 |
| H76-C-11 | config identity (execution/position/audit/run) == якорям | H76-B-19 |
| H76-C-12 | порядок сброса: монотонность flush_generation, AJ-покрытие ≤ EJ, PJ-якоря ≤ EJ | H76-B-22 |

## 5. ИДЕМПОТЕНТНОСТЬ И ПОВТОРНЫЕ ПОПЫТКИ

* Вся машина детерминирована: те же сегменты → те же результаты.
* Прерванный (краш) recovery перезапускается с нуля; durable-следы —
  только легитимные recovery-записи в журналах (см. CRASH_CONSISTENCY
  точка 9).
* Повторная попытка после RECOVERY_BLOCKED — только через владельца и
  STARTUP (полный проход гейтов заново); «продолжить с места отказа»
  НЕ существует.
