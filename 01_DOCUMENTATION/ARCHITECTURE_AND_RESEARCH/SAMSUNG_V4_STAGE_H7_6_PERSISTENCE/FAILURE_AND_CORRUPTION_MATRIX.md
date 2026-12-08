# SAMSUNG V4 CORE — H7.6 — STAGE 0 — CORRECTION A
# FAILURE_AND_CORRUPTION_MATRIX.md — ПОВЕДЕНИЕ ПРИ ПОВРЕЖДЕНИЯХ,
# ПОТЕРЯХ И НЕСОГЛАСОВАННОСТЯХ (11 ОБЯЗАТЕЛЬНЫХ КЛАССОВ)
# (ИСПРАВЛЕННАЯ РЕДАКЦИЯ: Correction B/C — семантика B-21/B-22;
#  Correction D — ревизия B-16 и правил fallback §3.1)

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 Stage 0 — Architecture Design — **CORRECTION A**
(документ 8 из 14)
**Базовый commit:** `0d29299fd57bbbe8eeb6bfd1f3908dadf1aebe46` (main)
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION.
**Дата:** 2026-12-08. **Статус:** ПРОЕКТ (не реализация).

---

## 0. ОБЩИЕ ПРАВИЛА

1. Любой из перечисленных случаев → RECOVERY_BLOCKED (терминально для
   данного запуска) с диагностической причиной из закрытого словаря
   H76-B-*; переход BLOCKED → COMPLETE запрещён.
2. **Автоматическое исправление исторических данных запрещено**;
   сортировка записей для сокрытия ошибки порядка запрещена;
   подмена/дописывание потерянных значений запрещены (H76-DV-6).
   Исключение с отрицательным знаком: НЕ-событие «неподтверждённый
   хвост» (сегменты без metadata-ack) — НЕ инцидент: он НЕ загружается
   в логическую историю и НЕ исправляется (Correction D).
3. Случаи обрабатываются в жёсткой последовательности гейтов
   (машина состояний) — первый отказ останавливает восстановление.
4. Причины — закрытый словарь (30 кодов Stage 0 сохранены;
   Correction A уточняет СЕМАНТИКУ трёх кодов, новые коды НЕ вводятся).

## 1. СЛОВАРЬ ПРИЧИН БЛОКИРОВКИ (ПРОЕКТ; семантика B-16/B-21/B-22
ревизирована Correction A)

```
H76-B-01 STORAGE_ROOT_INVALID            — корень отсутствует/не каталог
H76-B-02 STORAGE_FORMAT_MISSING          — сегменты есть, формата нет
H76-B-03 STORAGE_FORMAT_INVALID          — штамп/структура формата
H76-B-04 SCHEMA_VERSION_UNSUPPORTED      — неизвестная/неподдерживаемая версия
H76-B-05 SCHEMA_VERSION_CONFLICT         — смешение несовместимых версий
H76-B-06 SEGMENT_GAP                     — пропуск поколения сегментов
H76-B-07 SEGMENT_MISSING                 — сегмент, на который есть ссылка, отсутствует
                                           (Correction D: включая ссылку ЦЕЛОЙ metadata
                                            → удаление подтверждённого сегмента; fallback ЗАПРЕЩЁН)
H76-B-08 SEGMENT_STAMP_MISMATCH          — content_sha256 сегмента
H76-B-09 SEGMENT_STRUCTURAL_INVALID      — форма/счётчики сегмента (включая flush_phase — Correction A)
H76-B-10 RECORD_ENVELOPE_INVALID         — огибающая verbatim-записи
H76-B-11 RECORD_SHA_MISMATCH             — record_sha256 записи
H76-B-12 SEGMENT_DIGEST_MISMATCH         — segment_digest
H76-B-13 SEGMENT_CHAIN_MISMATCH          — prev_segment_digest
H76-B-14 INDEX_DISCONTINUITY             — дыры/дубли/порядок record_index
H76-B-15 JOURNAL_DIGEST_MISMATCH         — сквозной digest vs якорь metadata
H76-B-16 METADATA_STAMP_MISMATCH         — штамп metadata
                                           (Correction D: теперь RECOVERY_BLOCKED,
                                            НЕ «отбраковать и взять предыдущую»)
H76-B-17 METADATA_INVALID                — структура/монотонность/цепочка prev_metadata_sha256/
                                           ветвление flush_generation/отсутствие целой metadata
                                           при непустых сегментах (Correction D расширил)
H76-B-18 METADATA_ANCHOR_MISMATCH        — производный якорь ≠ replay-результат
H76-B-19 CONFIG_IDENTITY_MISMATCH        — execution/position/audit/run identity
H76-B-20 SLOT_IDENTITY_CONFLICT          — конфликт при re-registration
H76-B-21 CROSS_JOURNAL_ANCHOR_MISSING    — несогласованность EJ↔PJ
                                           (Correction B/C: ДВУСТОРОННЯЯ классифицированная
                                            сверка — FILL-класс, RESET-класс; включает:
                                            fill_applied без PJ-перехода; PJ FILL-переход
                                            без fill_created; RESET_CLEARING без
                                            reset_cancelled; observation position_cleared=true
                                            без RESET_CLEARING; reset_cancelled без observation)
H76-B-22 CROSS_JOURNAL_ORDER_VIOLATION   — нарушение порядка сброса
                                           (Correction A: включая запись не в своей фазе —
                                            fill_applied в EJ_PREFIX и т.п.)
H76-B-23 AUDIT_CHAIN_BROKEN              — ledger.recover()/verify_chain
H76-B-24 RECONCILE_NOT_RECONCILED        — glue-сверка после реплея
H76-B-25 VPM_RECOVERY_FAILED             — vpm.recover() UNRECOVERED
H76-B-26 ENGINE_RECOVERY_FAILED          — engine.recover() UNRECOVERED
H76-B-27 RECOVERY_SESSION_FAILED         — session_result FAILED / E6-инцидент
H76-B-28 SNAPSHOT_INCOMPATIBLE           — снимок не прошёл сверку (включая устаревший/
                                           «из будущего»/несовпадающие якоря — Correction A)
H76-B-29 SEGMENT_LOCAL_GEN_INVALID       — немонотонная нумерация поколений
H76-B-30 DUPLICATE_RECORD_INDEX          — дублированный record_index
```

## 2. МАТРИЦА (11 ОБЯЗАТЕЛЬНЫХ КЛАССОВ)

| № | Случай | Где обнаруживается | Причина | Поведение | Что ЗАПРЕЩЕНО |
|---|---|---|---|---|---|
| 1 | **Повреждённая запись** (битый payload/огибающая) | INTEGRITY_VALIDATION: parse, огибающая, перерасчёт record_sha256 | H76-B-10/H76-B-11 | RECOVERY_BLOCKED; в отчёте — journal, сегмент, record_index, ожидаемый/фактический sha256 | «починить» payload; пересчитать sha; пропустить запись |
| 2 | **Неверный digest** (записи/сегмента/журнала) | INTEGRITY_VALIDATION: перерасчёт всех трёх уровней | H76-B-11/H76-B-12/H76-B-15 | RECOVERY_BLOCKED | пересчитать и заменить digest; игнорировать якорь metadata без фиксации инцидента |
| 3 | **Пропущенный индекс** (дыра record_index) | INTEGRITY_VALIDATION: сквозная непрерывность 0..n−1 | H76-B-14 | RECOVERY_BLOCKED («додумывание дыр запрещено» — PD-13-зеркало) | «додумать» индексы; пересортировать; сшить диапазоны |
| 4 | **Дублированная запись** | INTEGRITY_VALIDATION | H76-B-30 | RECOVERY_BLOCKED (легальные повторы существуют ТОЛЬКО на уровне дедупа доставки Ledger) | удалить дубль; схлопнуть; «дедуплицировать» хранилище |
| 5 | **Неверный порядок** (сегменты/записи/фазы переставлены) | INTEGRITY_VALIDATION: сегментная цепочка + монотонность record_index/поколений + фазовая перепроверка | H76-B-13/H76-B-14/H76-B-22/H76-B-29 | RECOVERY_BLOCKED | сортировка для сокрытия ошибки (прямое запрещение) |
| 6 | **Несовместимый snapshot** (штамп/структура/binding/устаревание) | загрузка снимка; CROSS_LAYER_VERIFICATION (H76-C-8) | H76-B-28 | RECOVERY_BLOCKED; tamper-сигнал; orphan-снимок (без metadata-ссылки) — не проверяется, в отчёте | авто-пересоздание снимка; «подгонка» журналов под снимок; молчаливое игнорирование подтверждённого снимка |
| 7 | **Потеря части журнала** (середина подтверждённой истории) | STORAGE_DISCOVERY/INTEGRITY_VALIDATION: SEGMENT_GAP, ссылки metadata/prev_segment_digest | H76-B-06/H76-B-07 | RECOVERY_BLOCKED | восполнить потерю реконструкцией; продолжить на «доступной части» |
| 7a | *Неподтверждённый хвост* (краш до metadata-ack — НЕ повреждение) | discovery: поколения без ack | — (не инцидент) | не загружается; перечисляется; восстановление до подтверждённой границы (fallback D-1) | дописывание хвоста; загрузка orphan'ов в историю |
| 8 | **Несогласованность EJ/PJ** (Correction B/C — ДВУСТОРОННЯЯ): fill_applied без PJ-перехода или с несовпадающим binding; PJ FILL-переход (OPENED/CLOSED) без fill_created; RESET_CLEARING без reset_cancelled; observation position_cleared=true без RESET_CLEARING; reset_cancelled без observation; заполнение позиций «как применённых» из одного журнала | CROSS_LAYER_VERIFICATION: гейты H76-C-5a/5b/5c (таблицы RECOVERY_PROTOCOL §8.1/8.2) + RESET-матрица §9 | H76-B-21 | RECOVERY_BLOCKED | дописать EJ-запись; дописать PJ-запись; пересортировать; «объяснить» расхождение эвристикой; связать синтетический RESET-ключ с fill_created; восстановить позицию как применённую по одному EJ |
| 9 | **Несогласованность Audit Ledger** (chain BROKEN, дедуп-конфликт, run_identity чужой) | AUDIT_RECONSTRUCTION: ledger.recover(); CROSS_LAYER_VERIFICATION: verify_chain, reconcile | H76-B-23/H76-B-24 | RECOVERY_BLOCKED; glue-канал дополнительно QUARANTINED | авто-пересборка chain; удаление «плохих» записей; продолжение с якоря «после повреждения» |
| 10 | **Неизвестная версия формата** | FORMAT_VALIDATION | H76-B-04/H76-B-05 | RECOVERY_BLOCKED | best-effort чтение; миграция «на лету» |
| 11 | **Неполное завершение предыдущего recovery** | не является повреждением: durable-следов нет, кроме легитимных recovery-записей в журналах | — | протокол запускается заново с нуля (идемпотентен; детерминирован) | «доделывать» чужую полусессию; строить durable-маркеры полусессий |

## 3. ГРАНИЧНЫЕ СЛУЧАИ — ЯВНЫЕ РЕШЕНИЯ (rev. Correction D)

### 3.1 Metadata: подтверждённая граница и fallback (РЕВИЗИЯ)

Полная закрытая таблица D-1…D-8 — JOURNAL_OWNERSHIP_AND_DATA_MODEL.md
§5.3. Сводка ревизии (замена формулировок Stage 0):

* Metadata-ack — точка durable-подтверждения (H76-DV-9). Логическая
  история = сегменты последней ЦЕЛОЙ metadata.
* **Metadata отсутствует, предыдущая целая верифицируется полностью**
  → fallback ДОПУСТИМ (окно «краш до ack»; сценарий 5/17-а crash-матрицы);
  хвост — orphan, в отчёт.
* **Metadata присутствует, штамп повреждён** → H76-B-16 →
  RECOVERY_BLOCKED; **fallback ЗАПРЕЩЁН** ( Stage 0 допускал
  «использовать предыдущую валидную» — ИСПРАВЛЕНО: присутствующий
  полный файл при атомарном rename — доказательство пост-ack
  вмешательства; fallback маскировал бы инцидент).
* **Целая metadata ссылается на отсутствующий сегмент** → H76-B-07 →
  RECOVERY_BLOCKED; fallback ЗАПРЕЩЁН (удаление подтверждённого
  сегмента нельзя скрыть более старой metadata).
* **Разрыв prev-цепочки / ветвление flush_generation / ни одной целой
  metadata при непустых сегментах** → H76-B-17 → RECOVERY_BLOCKED
  (полнота недоказуема; «нельзя автоматически принимать более старое
  metadata как доказательство корректности всего хранилища»).
* Сегменты «из будущего» (за подтверждённой границей) — orphan:
  не инцидент, не загружаются, в отчёте; подмешивание в историю
  запрещено.
* Системное время НЕ используется для выбора «последней» metadata —
  только flush_generation и prev-цепочка из содержимого.

### 3.2 Слоты (slot identities) конфликтуют (сохранено)

* Запись metadata для rid, отсутствующего в восстановленном PJ →
  предупреждение; лишние записи — предупреждение.
* Две разные SlotIdentity для одного rid → H76-B-20 (BLOCKED).

### 3.3 Конфигурационный дрейф (сохранено)

* Любой из якорей не совпал → H76-B-19. Продолжение на другой
  конфигурации поверх старой истории запрещено.

### 3.4 Чужой прогон в AJ (сохранено)

* run_identity записи ≠ конфигурации → RUN_IDENTITY_MISMATCH →
  UNRECOVERED → H76-B-23.

### 3.5 Сегменты «из будущего» (rev.)

* Сегмент за подтверждённой metadata-границей — orphan (не инцидент).
* Сегмент, встраиваемый ВНУТРЬ подтверждённой истории (-generation
  занят, цепочка/индекс не сходятся) → H76-B-13/H76-B-14/H76-B-29 →
  BLOCKED.

## 4. ПОВЕДЕНИЕ ПОСЛЕ БЛОКИРОВКИ (ВЛАДЕЛЕЦ)

1. сохранить диагностический отчёт (журнал/сегмент/индекс/причина);
2. восстановить носитель из внешней резервной копии (вне юрисдикции
   H7.6) ИЛИ согласовать ЯВНОЕ владельческое усечение НЕПОДТВЕРЖДЁННОГО
   ХВОСТА по границе последнего подтверждённого metadata-ack (только
   хвост; середина подтверждённой истории усечению не подлежит) с
   записью инцидента;
3. перезапустить восстановление с нуля;
4. auto-retry/авто-обход инцидентов НЕ существуют.

## 5. СООТВЕТСТВИЕ ЗАПРЕТАМ ТЗ §4.7

Запрещено автоматически исправлять исторические данные — §2 (все
строки «ЗАПРЕЩЕНО»); сортировать записи для сокрытия ошибки — §2
строка 5; подменять потерянные значения — §2 строки 1/7/7a. Ни один
случай не приводит к автоматической «починке»: единственные исходы —
RECOVERY_COMPLETE (чистое восстановление),
RECOVERY_COMPLETE_WITH_DEGRADATION (честная деградация slot identities
— RECOVERY_PROTOCOL §11), RECOVERY_BLOCKED.
