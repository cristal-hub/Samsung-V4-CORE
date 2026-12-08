# SAMSUNG V4 CORE — H7.6 — STAGE 0
# FAILURE_AND_CORRUPTION_MATRIX.md — ПОВЕДЕНИЕ ПРИ ПОВРЕЖДЕНИЯХ,
# ПОТЕРЯХ И НЕСОГЛАСОВАННОСТЯХ (11 ОБЯЗАТЕЛЬНЫХ КЛАССОВ)

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 Stage 0 — Architecture Design (документ 8 из 14)
**Базовый commit:** `709343c83c2d15b8b32f6d68782ddbf61826cffb` (main)
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION.
**Дата:** 2026-12-08. **Статус:** ПРОЕКТ (не реализация).

---

## 0. ОБЩИЕ ПРАВИЛА

1. Любой из перечисленных случаев → RECOVERY_BLOCKED (терминально для
   данного запуска) с диагностической причиной из закрытого словаря
   H76-B-*; переход BLOCKED → COMPLETE запрещён (ТЗ §6).
2. **Автоматическое исправление исторических данных запрещено**;
   сортировка записей для сокрытия ошибки порядка запрещена;
   подмена/дописывание потерянных значений запрещены (ТЗ §4.7;
   H76-DV-6).
3. Случаи обрабатываются в жёсткой последовательности гейтов
   (машина состояний) — первый отказ останавливает восстановление.
4. Причины — закрытый словарь; расширение — решение владельца.

## 1. СЛОВАРЬ ПРИЧИН БЛОКИРОВКИ (ПРОЕКТ)

```
H76-B-01 STORAGE_ROOT_INVALID            — корень отсутствует/не каталог
H76-B-02 STORAGE_FORMAT_MISSING          — сегменты есть, формата нет
H76-B-03 STORAGE_FORMAT_INVALID          — штамп/структура формата
H76-B-04 SCHEMA_VERSION_UNSUPPORTED      — неизвестная/неподдерживаемая версия
H76-B-05 SCHEMA_VERSION_CONFLICT         — смешение несовместимых версий
H76-B-06 SEGMENT_GAP                     — пропуск поколения сегментов
H76-B-07 SEGMENT_MISSING                 — сегмент, на который есть ссылка, отсутствует
H76-B-08 SEGMENT_STAMP_MISMATCH          — content_sha256 сегмента
H76-B-09 SEGMENT_STRUCTURAL_INVALID      — форма/счётчики сегмента
H76-B-10 RECORD_ENVELOPE_INVALID         — огибающая verbatim-записи
H76-B-11 RECORD_SHA_MISMATCH             — record_sha256 записи
H76-B-12 SEGMENT_DIGEST_MISMATCH         — segment_digest
H76-B-13 SEGMENT_CHAIN_MISMATCH          — prev_segment_digest
H76-B-14 INDEX_DISCONTINUITY             — дыры/дубли/порядок record_index
H76-B-15 JOURNAL_DIGEST_MISMATCH         — сквозной digest vs якорь metadata
H76-B-16 METADATA_STAMP_MISMATCH         — штамп metadata
H76-B-17 METADATA_INVALID                — структура/монотонность metadata
H76-B-18 METADATA_ANCHOR_MISMATCH        — производный якорь ≠ replay-результат
H76-B-19 CONFIG_IDENTITY_MISMATCH        — execution/position/audit/run identity
H76-B-20 SLOT_IDENTITY_CONFLICT          — конфликт при re-registration
H76-B-21 CROSS_JOURNAL_ANCHOR_MISSING    — PJ-переход без EJ-якоря
H76-B-22 CROSS_JOURNAL_ORDER_VIOLATION   — нарушение порядка сброса
H76-B-23 AUDIT_CHAIN_BROKEN              — ledger.recover()/verify_chain
H76-B-24 RECONCILE_NOT_RECONCILED        — glue-сверка после реплея
H76-B-25 VPM_RECOVERY_FAILED             — vpm.recover() UNRECOVERED
H76-B-26 ENGINE_RECOVERY_FAILED          — engine.recover() UNRECOVERED
H76-B-27 RECOVERY_SESSION_FAILED         — session_result FAILED / E6-инцидент
H76-B-28 SNAPSHOT_INCOMPATIBLE           — снимок не прошёл сверку
H76-B-29 SEGMENT_LOCAL_GEN_INVALID       — немонотонная нумерация поколений
H76-B-30 DUPLICATE_RECORD_INDEX          — дублированный record_index
```

## 2. МАТРИЦА (ТЗ §4.7 — 11 КЛАССОВ)

| № | Случай | Где обнаруживается | Причина | Поведение | Что ЗАПРЕЩЕНО |
|---|---|---|---|---|---|
| 1 | **Повреждённая запись** (битый payload/ogibающая) | INTEGRITY_VALIDATION: parse, огибающая, перерасчёт record_sha256 | H76-B-10/H76-B-11 | RECOVERY_BLOCKED; в отчёте — journal, сегмент, record_index, ожидаемый/фактический sha256 | «починить» payload; пересчитать sha; пропустить запись |
| 2 | **Неверный digest** (записи/сегмента/журнала) | INTEGRITY_VALIDATION: перерасчёт всех трёх уровней | H76-B-11/H76-B-12/H76-B-15 | RECOVERY_BLOCKED | пересчитать и заменить digest; игнорировать якорь metadata без фиксации инцидента |
| 3 | **Пропущенный индекс** (дыра record_index) | INTEGRITY_VALIDATION: сквозная непрерывность 0..n−1 | H76-B-14 | RECOVERY_BLOCKED (PD-13-зеркало: «додумывание дыр запрещено») | «додумать» индексы; пересортировать; сшить диапазоны |
| 4 | **Дублированная запись** (тот же record_index/тот же record_sha256 в середине) | INTEGRITY_VALIDATION | H76-B-30 | RECOVERY_BLOCKED (легальные повторы существуют ТОЛЬКО на уровне дедупа доставки Ledger, не в verbatim-журнале) | удалить дубль; схлопнуть; «дедуплицировать» хранилище |
| 5 | **Неверный порядок** (сегменты/записи переставлены) | INTEGRITY_VALIDATION: сегментная цепочка prev_segment_digest + монотонность record_index + поколений | H76-B-13/H76-B-14/H76-B-29 | RECOVERY_BLOCKED | сортировка для сокрытия ошибки (прямое запрещение ТЗ) |
| 6 | **Несовместимый snapshot** (штамп/структура/binding/содержимое) | загрузка снимка; CROSS_LAYER_VERIFICATION (H76-C-8) | H76-B-28 | RECOVERY_BLOCKED; tamper-сигнал | авто-пересоздание снимка; «подгонка» журналов под снимок; игнорирование снимка молча (снимок, на который ссылается metadata, обязателен к проверке) |
| 7 | **Потеря части журнала** (середина: отсутствует сегмент в цепочке) | STORAGE_DISCOVERY/INTEGRITY_VALIDATION: SEGMENT_GAP, ссылки metadata/prev_segment_digest | H76-B-06/H76-B-07 | RECOVERY_BLOCKED | восполнить потерю реконструкцией; продолжить на «доступной части» (частичное восстановление середины запрещено —journal обязан быть полным) |
| 7a | *Потеря ХВОСТА* (краш до flush — не повреждение) | сравнение ожиданий владельца; легальная граница | — (не инцидент) | восстановление до durable-границы; потерянный хвост НЕ восстанавливается и НЕ выдумывается (CRASH_CONSISTENCY §3) | дописывание хвоста |
| 8 | **Несогласованность EJ/PJ** (PJ-переход без EJ-якоря; якорь с другим identity) | CROSS_LAYER_VERIFICATION: H76-C-5 | H76-B-21/H76-B-22 | RECOVERY_BLOCKED | дописать EJ-запись; пересортировать; «объяснить» расхождение эвристикой |
| 9 | **Несогласованность Audit Ledger** (chain BROKEN, дедуп-конфликт, run_identity чужой) | AUDIT_RECONSTRUCTION: ledger.recover() [ФАКТ ledger.py:211-300]; CROSS_LAYER_VERIFICATION: verify_chain, reconcile | H76-B-23/H76-B-24 | RECOVERY_BLOCKED; glue-канал дополнительно QUARANTINED | авто-пересборка chain; удаление «плохих» записей; продолжение с якоря «после повреждения» |
| 10 | **Неизвестная версия формата** | FORMAT_VALIDATION | H76-B-04/H76-B-05 | RECOVERY_BLOCKED | best-effort чтение; миграция «на лету» |
| 11 | **Неполное завершение предыдущего recovery** | не является повреждением: durable-следов нет, кроме легитимных recovery-записей в журналах | — | протокол запускается заново с нуля (идемпотентен; детерминирован); recovery-записи предыдущей попытки обрабатываются как обычные verbatim-записи (recovery_ack — no-op при replay движка [ФАКТ engine.py:2998-3001]; position_recovery_completed — audit-only [ФАКТ manager.py:1389-1392]) | «доделывать» чужую полусессию; строить durable-маркеры полусессий |

## 3. ГРАНИЧНЫЕ СЛУЧАИ — ЯВНЫЕ РЕШЕНИЯ

### 3.1 Metadata отсутствует/устарела, сегменты валидны

* НЕ инцидент целостности: metadata — бухгалтерия/якоря, а не
  первичный источник (JOURNAL_OWNERSHIP §4). Якорные сверки, для
  которых нет metadata, пропускаются с фиксацией в отчёте
  восстановления; следствие — отсутствие slot identities (§3.2) и
  отсутствие быстрых digest-якорей.
* Метаданные со сломанным штампом: H76-B-16 → НЕ «пересчитать
  штамп»: metadata отбраковывается и используется предыдущая валидная;
  если валидных нет — деградация §3.1. Инцидент фиксируется в отчёте.

### 3.2 Слоты (slot identities) конфликтуют

* Запись metadata для rid, отсутствующего в восстановленном PJ →
  владельческое предупреждение (не блокировка: metadata может
  содержать более поздние регистрации? НЕТ — metadata пишется в CP из
  живого состояния; расхождение сигнал ручной сборки → H76-B-20 при
  конфликте ИДЕНТИЧНОСТЕЙ; лишние записи — предупреждение).
* Две разные SlotIdentity для одного rid → H76-B-20 (BLOCKED).

### 3.3 Конфигурационный дрейф

* Любой из якорей (execution/position/audit/run identity) не совпал →
  H76-B-19. Продолжение на другой конфигурации поверх старой истории
  запрещено (OD-14-преемственность; GENESIS_MISMATCH-семантика Ledger).

### 3.4 Чужой прогон в AJ

* run_identity записи ≠ конфигурации → внутри ledger.recover() →
  RUN_IDENTITY_MISMATCH → UNRECOVERED → H76-B-23 [ФАКТ ledger.py:261-269].

### 3.5 Сегменты «из будущего»

* digest/индекс сегмента указывает за пределы непрерывной цепочки
  (вставленный вручную файл) → H76-B-13/H76-B-14 → BLOCKED.

## 4. ПОВЕДЕНИЕ ПОСЛЕ БЛОКИРОВКИ (ВЛАДЕЛЕЦ)

1. сохранить диагностический отчёт (журнал/сегмент/индекс/причина);
2. восстановить носитель из внешней резервной копии (вне юрисдикции
   H7.6) ИЛИ согласовать ЯВНОЕ владельческое усечение ХВОСТА по
   границе последнего валидного сегмента (только хвост; середина
   усечению не подлежит) с записью инцидента;
3. перезапустить восстановление с нуля;
4. auto-retry/авто-обход инцидентов НЕ существуют.

## 5. СООТВЕТСТВИЕ ЗАПРЕТАМ ТЗ §4.7

Запрещено автоматически исправлять исторические данные — §2 (все
строки «ЗАПРЕЩЕНО»); сортировать записи для сокрытия ошибки — §2
строка 5; подменять потерянные значения — §2 строки 1/7/7a. Ни один
случай не приводит к автоматической «починке»: единственные исходы —
RECOVERY_COMPLETE (чистое восстановление), RECOVERY_COMPLETE_WITH_
DEGRADATION (честная деградация §9 протокола), RECOVERY_BLOCKED.
