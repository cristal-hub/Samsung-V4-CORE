# SAMSUNG V4 CORE — H7.6 — STAGE 0 — CORRECTION B
# ARCHITECTURE_AUDIT_REPORT.md — ОТЧЁТ ПО ИСПРАВЛЕНИЮ АРХИТЕКТУРЫ +
# CORRECTION A — CHANGELOG + CORRECTION B — CHANGELOG
# (READY FOR H7.6 CORRECTION B AUDIT)

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 Stage 0 — Architecture Research / Design Specification —
**CORRECTION B**
**Базовый commit:** `94ebe54a01ac925615109bf63cc147c4d0484bce` (main;
родитель `0d29299fd57bbbe8eeb6bfd1f3908dadf1aebe46` — поставка
Correction A; дед `709343c83c2d15b8b32f6d68782ddbf61826cffb` — исходная
поставка Stage 0). Проверено: HEAD рабочего дерева РОВНО равен базовому
commit (`git rev-parse HEAD`); `git diff --name-only 0d29299 94ebe54` =
РОВНО 14 файлов каталога документации H7.6, 0 файлов production-кода —
защищённые компоненты идентичны во всех трёх baseline'ах; все факты
исходников перепроверены на `94ebe54` (production-код идентичен
`709343c`/`0d29299f`).
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
NO AUTOMATIC EXECUTION ACTIVATION.
**Дата:** 2026-12-08.
**Итоговый статус стадии:** **READY FOR H7.6 CORRECTION B AUDIT**
(см. §15).

---

## 0. CORRECTION A — CHANGELOG (история сохранена — не удаляется)

Все исправления Correction A — в ДОКУМЕНТАЦИИ Stage 0 (защищённые
компоненты, существующие тесты, root-манифест НЕ изменены). Общая
концепция H7.6 сохранена; протокол приведён в соответствие с
фактическими контрактами и порядком операций Samsung V4.

### CA-1 — Фазовый flush-цикл вместо «EJ → PJ → AJ» (Correction A ТЗ §3)

* **Было (Stage 0):** H76-DV-1 — порядок сброса EJ → PJ → AJ → metadata;
  инвариант «долговременный PJ-переход подразумевает долговременный
  EJ-якорь»; crash-матрица §2.2 выводила безопасность из этого порядка.
* **Факт реализации:** порядок операций Fill РОВНО обратный для пары
  (PJ transition, EJ fill_applied): `vpm.apply()` → PJ-переход, затем
  `engine.confirm_fill_applied()` → EJ fill_applied
  [ФАКТ composition.py:597-632; engine.py:2181-2187]. Порядок Stage 0
  порождал бы (при подтверждении частичного цикла) неразрешимое
  состояние «EJ fill_applied без PJ-перехода» — нарушение EXG-3,
  восстановление позиции «как применённой» запрещено, PJ-запись
  выдумывать запрещено.
* **Стало (Correction A):** H76-DV-1 rev. A — фазовый цикл EJ_PREFIX →
  PJ → EJ_SUFFIX (fill_applied) → AJ → metadata-ack. **Ревизировано
  Correction B (CB-1): фильтрация PREFIX/SUFFIX нарушала исходный
  порядок EJ — заменена единым сегментом EJ; актуальная ревизия —
  H76-DV-1 rev. B.**
* EXG-3 сохранён как обязательный ориентир, НЕ заменён односторонней
  проверкой (Correction C).

### CA-2 — RESET_CLEARING отделён от FILL-класса (Correction B ТЗ §4)

* **Было (Stage 0):** гейт H76-C-5 требовал EJ `fill_created`-якорь для
  КАЖДОГО state-changing PJ-перехода, включая RESET_CLEARING —
  гарантированный ложный отказ: RESET_CLEARING несёт СИНТЕТИЧЕСКИЙ
  decision_sha256 `reset_clearing_decision_key(rid, stream_epoch_after)`
  [ФАКТ canonical.py:113-123] и никогда не имеет fill_created.
* **Стало:** классификация трёх классов (H76-C-5a FILL / H76-C-5b RESET /
  H76-C-5c диагностический); синтетический ключ НЕ связывается с
  fill_created/fill_applied; RESET recovery matrix (7 сценариев R1-R7) —
  RECOVERY_PROTOCOL §9. Действует без изменений; Correction B
  подтверждает (ТЗ §4: «RESET_CLEARING — не обычный Fill»).

### CA-3 — Двусторонняя сверка EJ↔PJ (Correction C ТЗ §5)

* **Стало:** обязательные таблицы обеих направленностей
  (RECOVERY_PROTOCOL §8.1/8.2); недоказуемое соответствие →
  RECOVERY_BLOCKED (H76-B-21). EXG-3 — в полной двусторонней семантике.
  Действует без изменений; Correction B сохраняет (ТЗ §2.5).

### CA-4 — Metadata-ack как точка durable-подтверждения (Correction D
ТЗ §6)

* **Стало (Correction A):** H76-DV-9 — metadata-ack = точка
  durable-подтверждения; закрытая таблица D-1…D-8; fallback при
  отсутствующем файле metadata. **Ревизировано Correction B (CB-2):
  D-1 недоказуемо смешивала «краш до ack» и «удаление подтверждённого
  ack» — точка подтверждения перенесена в ACK-журнал, fallback
  разрешён ТОЛЬКО при доказательстве never-acked.**

### CA-5 — Полная ревизия crash-матрицы (Correction E ТЗ §7)

* **Стало:** 19 обязательных сценариев × 7 полей. Действует;
  Correction B дополняет обязательной серией A1-A10 (ТЗ §2.4).

### CA-6 — Сопутствующие согласующие правки (без смены концепции)

* STORAGE_DESIGN/SNAPSHOT/SCHEMA_VERSIONING/FAILURE/STATE_MACHINE/
  SECURITY/OPEN_DECISIONS/ROADMAP — ревизии Correction A; в части,
  не противоречащей Correction B, сохранены; в противоречащей —
  ревизированы (см. §0.1).

## 0.1 CORRECTION B — CHANGELOG (ПЕРЕЧЕНЬ ИСПРАВЛЕННЫХ РЕШЕНИЙ)

Исправлены два архитектурных блокера, выявленных независимым аудитом
Correction A (ТЗ Correction B §0). Все исправления — ТОЛЬКО в
документации каталога H7.6; защищённые компоненты, существующие тесты,
root-манифест НЕ изменены (§14).

### CB-1 — БЛОКЕР A: единый сегмент EJ — исходный порядок записей без
перестановок (ТЗ Correction B §2)

* **Было (Correction A, H76-DV-1 rev. A):** EJ разбивался по ТИПУ
  записи на фазы `EJ_PREFIX` (все kinds кроме fill_applied) и
  `EJ_SUFFIX` (fill_applied); порядок цикла EJ_PREFIX → PJ →
  EJ_SUFFIX; логический порядок EJ восстанавливался конкатенацией
  prefix→suffix ВНУТРИ каждого цикла.
* **Дефект:** при нескольких Fill (или RESET-записях) в одном цикле
  конкатенация ДАЁТ ПЕРЕСТАНОВКУ: для исходной последовательности
  {1: order_created, 2: fill_created, 3: fill_applied, 4: order_created,
  5: fill_created, 6: fill_applied, 7: reset_cancelled} схема
  восстанавливает 1,2,4,5,7,3,6 — прямо запрещено ТЗ Correction B
  §2.2. Реальность сценария: несколько Fill на batch/окно —
  подтверждённые режимы драйвера batch_post_pass/interleaved
  [ФАКТ composition.py:373-432] и тесты virtual_execution/tests
  (mode="interleaved"); fill_applied закономерно чередуется с прочими
  kinds, поэтому single-cut/type-filter схемы неустранимо ломают
  порядок.
* **Стало (H76-DV-1 rev. B):** ЕДИНЫЙ сегмент EJ на flush-цикл — ВСЕ
  новые записи EJ в РОВНО исходном порядке `record_index` (порядок
  самого журнала [ФАКТ journal.py:110-112]); классификация
  PREFIX/SUFFIX УДАЛЕНА; `flush_phase` ∈ {EJ, PJ, AJ}. Причинный
  порядок PJ → EJ для каждого Fill обеспечивается: (i) порядком ФАЗ —
  PJ-сегмент durable РАНЬШЕ EJ-сегмента (буквальное выполнение ТЗ §2.3
  п.3; A4 «EJ durable, PJ не durable» структурно недостижимо);
  (ii) verify-гейтом H76-DV-12 ПЕРЕД подтверждением (ack не пишется,
  пока пара не проверена поверх записанных файлов); (iii) совместной
  подтверждённой границей (один ack на цикл — EJ/PJ/AJ РОВНО вместе).
  Обязательный пример ТЗ §2.2 разобран: один цикл → сегмент [1..7];
  два цикла → [1..3]+[4..7]; восстановление РОВНО 1,2,3,4,5,6,7 —
  перестановочные формы структурно недостижимы (гейт H76-C-4).
  Документы: STORAGE_DESIGN §3.2-3.4; JOURNAL_OWNERSHIP §2.1;
  CRASH_CONSISTENCY_MATRIX §0/§2.2/§5; RECOVERY_PROTOCOL §4-5;
  STATE_MACHINE §2.3/2.4/§4; SCHEMA_VERSIONING §1.

### CB-2 — БЛОКЕР B: provable metadata acknowledgement (ТЗ Correction B §3)

* **Было (Correction A/D, правило D-1):** «сегменты поколения G есть,
  metadata G отсутствует, предыдущая целая → fallback ДОПУСТИМ (окно
  „краш до ack")». Два разных события давали одинаковое состояние
  хранилища: (A) процесс упал ДО записи metadata G; (B) metadata G
  была подтверждена, затем удалена. D-1 трактовала ОБОИХ как (A) —
  молчаливый откат подтверждённой границы в случае (B).
* **Доказательство недоказуемости локального fallback (теорема
  локальной неразличимости — STORAGE_DESIGN §3.6.1):** если
  подтверждение — последняя запись цикла в единственном месте
  хранения, состояние «после записи ack» минус ack неотличимо от
  состояния «до записи». НИКАКАЯ чисто локальная схема (metadata-
  цепочка, commit-маркеры без внешнего следа, ack-файл без witness)
  не может доказать, что ПОСЛЕДНЕЕ подтверждение никогда не
  существовало. Признаётся ЯВНО (ТЗ §3.2).
* **Стало (H76-DV-9 rev. B + H76-DV-10/11/12):**
  1. **ACK-журнал** — независимая append-only цепочка write-once
     записей ack-<G>.json (новый класс артефактов, `acks/`):
     `metadata_content_sha256` (связка с версией манифеста),
     `confirmed_boundary` (совместная граница EJ/PJ/AJ),
     `prev_ack_sha256` (цепочка от GENESIS). Точка
     durable-подтверждения — ack-запись, НЕ metadata (metadata —
     манифест, фаза 4).
  2. **Verify-then-commit (H76-DV-12)** — двухфазное подтверждение:
     VERIFY (штампы, digest'ы, continuity, EXG-3 в обе стороны,
     RESET-согласованность поверх ЗАПИСАННЫХ ФАЙЛОВ) → COMMIT
     (атомарная запись ack). Требование ТЗ §2.3 п.4 закрыто
     буквально: ack НЕ может подтвердить fill_applied с недурable/
     непроверенным PJ-переходом.
  3. **Строгое правило fallback (H76-DV-10)**: отсутствие ack
     НИКОГДА не является доказательством never-acked; fallback на
     G−1 — ТОЛЬКО при доказательстве: witness-граница == подтверждённой
     границе (режим F) ИЛИ отсутствие артефактов за границей; иначе
     RECOVERY_BLOCKED (новый код H76-B-31).
  4. **Witness (H76-DV-11, режим F, OD-H76-9)** — ПОСЛЕДНЯЯ фаза
     цикла: write-once запись witness-<G>.json в каталоге ВНЕ корня
     хранилища; секвенционное правило (следующий цикл не начинается
     до witness предыдущего). Обнаруживает удаление последнего ack
     (B3/B8); граница защиты от согласованної атаки на ОБОИ места —
     честно задокументирована (режим R — внеузловой anchor — запрещён
     в v1, будущее решение).
  5. **Закрытая таблица D-B (B1-B11)** заменяет D-1…D-8 — все ячейки
     определены, «?» запрещены (ТЗ §3.3): JOURNAL_OWNERSHIP §6.
  6. **Новые коды** H76-B-31 ACK_STATE_UNPROVABLE, H76-B-32
     ACK_CONFIRMATION_LOST, H76-B-33 ACK_CHAIN_INVALID
     (FAILURE_AND_CORRUPTION_MATRIX §1).
  Документы: STORAGE_DESIGN §3.5-3.6; JOURNAL_OWNERSHIP §5.2-5.4, §6;
  CRASH_CONSISTENCY_MATRIX §1/§5 (A1-A10); RECOVERY_PROTOCOL §2/§4;
  STATE_MACHINE §2.2/§4; SCHEMA_VERSIONING §1; SECURITY §4;
  OPEN_DECISIONS OD-H76-6/9/10; ROADMAP R4.

### CB-3 — Согласующие ревизии (без смены концепции)

* CRASH_CONSISTENCY_MATRIX: сценарии 4/5/9/10/17 ревизированы
  (fallback → правило D-B: RECOVERY_COMPLETE при witness-доказательстве,
  RECOVERY_BLOCKED H76-B-31 без); §2.2 — новая классификация форм
  хвоста ревизии B ({PJ}, {PJ,EJ}, {PJ,EJ,AJ}, {…,META}, ack-без-witness);
  добавлена обязательная серия A1-A10 (6 полей каждая); A4 —
  структурная недостижимость; A7 — разбор примера ТЗ §2.2.
* RECOVERY_PROTOCOL: STORAGE_DISCOVERY — верификация ACK-цепочки
  (H76-C-13), witness (H76-C-14), закрытая таблица D-B; INTEGRITY —
  сквозной исходный порядок EJ (замена фазовой перепроверки);
  механизм-примечания таблиц 8.1/8.2 и RESET-матрицы переведены на
  «единый CP-снимок + ack цикла целиком»; запрещено реконструировать
  AJ из EJ (нереконструируем — JOURNAL_OWNERSHIP §2.3; ТЗ §5).
* JOURNAL_OWNERSHIP: §2.1 — удалена фазовая классификация EJ; §2.3 —
  нереконструируемость AJ; §5 — форматы манифеста/ack/witness; §6 —
  закрытая таблица D-B; §8 CP + witness-секвенция.
* STATE_MACHINE: гейты C-13/C-14; discovery/integrity ревизии; C-12 —
  сквозной исходный порядок EJ.
* SCHEMA_VERSIONING: пять версий форматов (storage/segment/meta/ack/
  witness); flush_phase {EJ, PJ, AJ}; несовместимость моделей rev. A
  и rev. B (SCHEMA_VERSION_CONFLICT); правила миграции к rev. B.
* FAILURE_MATRIX: +3 кода (B-31/32/33); класс 12; §3.1 ревизия
  fallback; B-16 уточнена связкой с ack.
* SECURITY: теорема локальной неразличимости в модели угроз; witness-
  угрозы; инвариант provable acknowledgement; границы режима F.
* SNAPSHOT: привязка к границе confirmed_boundary ack-записи; снимок
  не является доказательством подтверждений.
* OPEN_DECISIONS: OD-H76-6 ревизирован; OD-H76-7 SUPERSEDED; новые
  OD-H76-9 (witness-режим N/F; R — будущее), OD-H76-10 (владельческое
  усечение); риски R-H76-13…R-H76-16; расхождения D-11/D-12.
* ROADMAP: девять этапов R1-R9 по ТЗ §8 (Durable Acknowledgement
  выделен в R4; restore API — gated sub-scope R3); каждый этап: scope/
  разрешённые файлы/запрещённые изменения/acceptance/negative tests/
  fail-closed outcomes.
* Все 13 документов согласованы; устаревшие формулировки PREFIX/
  SUFFIX и D-1 УДАЛЕНЫ из всех упоминаний (проверка §14).

## 1. ЧТО СДЕЛАНО В CORRECTION B

Исправлены два архитектурных блокера Correction A (CHANGELOG §0.1,
CB-1/CB-2/CB-3). Общая концепция H7.6 сохранена: сегментное write-once
хранилище, verbatim-записи, восстановление принятыми протоколами,
snapshot'ы как якоря. Production-код НЕ писался; персистентность НЕ
внедрялась; существующие компоненты НЕ изменялись (подтверждение — §14).
История Correction A сохранена полностью (§0; git-история
`709343c`→`0d29299f`→`94ebe54`).

## 2. СПИСОК ИЗУЧЕННЫХ ИСТОЧНИКОВ (перепроверка на baseline `94ebe54`)

| № | Объект | Изученные источники (baseline 94ebe54; production идентичен 0d29299f/709343c) |
|---|---|---|
| 1 | H7.5 ExecutionJournal + identity | `virtual_execution/journal.py` (полностью: append 57-106; all_records 110-112; verify_continuity 182-193), `identity.py`, `dictionaries.py` (EXECUTION_RECORD_KINDS 44-56) |
| 2 | H7.3.1 Position Journal + VPM | `virtual_position/journal.py`, `manager.py` (apply 568+; on_reset 1108-1290; _apply_reset_state 1292-1309; recover 1315+), `canonical.py` (reset_clearing_decision_key 113-123), `model.py` (TRANSITION_IDENTITY_FIELDS), `dictionaries.py` (POSITION_TRANSITION_KINDS 39-48; STATE_CHANGING_KINDS 53-57) |
| 3 | H7.4 AuditLedger | `audit_ledger/ledger.py` (observe/observe_many/reconcile/verify_chain/recover/checkpoint), `audit_ledger/journal.py`, `reconcile.py` (record_identity_for_digest) |
| 4 | Stage 3 Coordinator | `execution_audit_glue/coordinator.py` (5-шаговый протокол, watermark, QUARANTINED) |
| 5 | H7.5 Recovery/EXG/E2/E4/K2a | `virtual_execution/composition.py` (_execute_apply 597-632; _reset_protocol 725-759; run 373-432; _exg_gate 1462-1536: EXG-3 1490-1523; E1-классификатор 1455-1459), `engine.py` (fill_created 1875-1899; confirm_fill_applied 2065-2192; on_reset 2204-2331; recover 2865+) |
| 6 | Тесты (реальные сценарии) | `virtual_execution/tests/` — режимы batch_post_pass/interleaved (несколько Fill на прогон; ENTRY/EXIT) |
| 7 | Документация интеграции | RECOVERY_AND_RESET_PROTOCOL H7.5 (EXG-1…EXG-6 §4, E2/E4/K2a), EXECUTION_RECORD_MAPPING, Stage 3 IMPLEMENTATION_SPECIFICATION |
| 8 | 14 документов Correction A | Полностью (baseline 94ebe54 = committed Correction A) |

## 3. СПИСОК ИЗМЕНЁННЫХ ДОКУМЕНТОВ

Каталог `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_6_PERSISTENCE/` —
обновлены ВСЕ 13 .md + манифест; список изменённых файлов и хешей — §14.
Исходные поставки сохранены: (а) в git-истории (`709343c` → `0d29299f` →
`94ebe54`); (б) ZIP `SAMSUNG_V4_H7_6_STAGE_0_ARCHITECTURE_DESIGN.zip`
(Stage 0), `SAMSUNG_V4_H7_6_STAGE_0_CORRECTION_A.zip` (Correction A);
(в) выводы, не противоречащие исправлениям, сохранены в текстах
(помечены «сохранено»).

## 4. ДОКАЗАТЕЛЬСТВА ПО ФАКТАМ ИСХОДНИКОВ

### 4.1 Доказательство порядка PJ → EJ при Fill (ТЗ Correction B §2.1)

Цепочка доказательства по исходникам baseline `94ebe54`:

1. `virtual_execution/composition.py:597-632` — метод `_execute_apply()`:
   строка 607 `transition = self._vpm.apply(fill_outcome.signal,
   fill_outcome.verdict, fill_outcome.execution_price, view=None)` —
   **запись PJ-перехода**; строка 624 `applied_record =
   engine.confirm_fill_applied(fill_outcome.fill_sha256, transition)` —
   **запись EJ fill_applied**; между ними — только чтение watermark'ов.
   Вызов `_execute_apply` — из `_window_phase` (строка 581) после
   `fill_outstanding_orders`.
2. `virtual_execution/engine.py:1875-1899` — `fill_created` аппендится
   движком ДО apply (Шаг 1 протокола двух журналов, ED-10).
3. `virtual_execution/engine.py:2065-2192` — `confirm_fill_applied`:
   верификация якорей перехода (§3.3), проверка
   `transition.transition_kind ∈ {VP_OPENED, VP_CLOSED}` (строки
   2160-2167), append `fill_applied` с
   `{fill_sha256, order_sha256, transition_binding:<10 полей>}`
   (строки 2181-2187).
4. `virtual_position/manager.py:568+` — `apply()` строит
   `PositionTransition` и аппендит его в PJ через `_journal_transition`.
5. `virtual_execution/journal.py:110-112, 182-193` — EJ упорядочен
   РОВНО по `record_index` (`all_records()`, `verify_continuity()`
   0..n−1) — исходный порядок журнала определён его собственным
   контрактом; ЛЮБАЯ схема, воспроизводящая не-`record_index` порядок,
   нарушает контракт источника.

**Вывод:** фактический порядок PJ transition → EJ fill_applied
подтверждён; он ревизией B НЕ меняется; порядок записей EJ =
`record_index`-порядок — фундамент единого сегмента (CB-1).

### 4.2 Реальность сценария «несколько Fill подряд, между ними другие
EJ records» (A7; ТЗ §2.4 A7, §2.2 пример)

* Ратифицированные режимы драйвера `batch_post_pass`/`interleaved`
  [ФАКТ composition.py:373-381]; `_window_phase` обрабатывает ПОСЛЕДОВАТЕЛЬНОСТЬ
  FillOutcome внутри одного окна (строки 574-595): каждый APPLY_OBLIGATION
  → `_execute_apply` → пара (PJ transition, EJ fill_applied); между
  филлами — order_created/fill_created следующего; RESET добавляет
  order_cancelled/reset_cancelled (engine.py:2258-2322). Тесты
  `virtual_execution/tests/` прогоняют mode="interleaved" пакеты
  ENTRY/EXIT.
* Следствие: последовательность ТЗ §2.2
  {order_created, fill_created, fill_applied} × 2 + {reset_cancelled}
  — ШТАТНАЯ форма одного CP-снимка; любая type-фильтрация EJ в пределах
  цикла даёт перестановку → CB-1 обязателен.

### 4.3 Доказательство неразличимости (Blocker B; ТЗ §3.1)

Формальная постановка: хранилище S; цикл G завершается записью
подтверждения a_G в единственном месте. Состояние S_after = S_before ∪
{a_G}. Наблюдатель без внешних данных видит S_after \ {a_G} == S_before.
Сценарии «краш до записи a_G» и «a_G записан и удалён» порождают
ОДНО И ТО ЖЕ наблюдаемое состояние — РАЗЛИЧИТЬ ИХ НЕВОЗМОЖНО
(доказано построением). Следствия:
1. metadata-цепочка Correction A (D-1) доказательств не даёт —
   исправлено CB-2;
2. ACK-цепочка внутри хранилища доказывает СУЩЕСТВОВАНИЕ ack (позитив)
   и tamper не-последних записей, но не «отсутствие» последней —
   поэтому fallback разрешён ТОЛЬКО при witness-доказательстве
   (witness — запись во ВТОРОМ месте, последняя фаза цикла) либо
   fail-closed H76-B-31;
3. внеузловой anchor — единственная ПОЛНАЯ форма негативного
   доказательства — запрещён в v1 (нет сети), отнесён к OD-H76-9
   (режим R) — признано ЯВНО (ТЗ §3.2: «если локальное хранилище не
   может обеспечить требуемую гарантию без внешнего независимого
   якоря, это нужно прямо признать»).

### 4.4 Двусторонняя проверка EJ/PJ (ТЗ Correction B §2.5 — сохранено)

EXG-3 в полной семантике реализован гейтами H76-C-5a/5b/5c
(RECOVERY_PROTOCOL §8): таблица §8.1 (PJ kind → EJ evidence: 8 строк)
и таблица §8.2 (EJ kind → PJ evidence: 11 строк) закрывают оба
направления; каждая пара обязана сойтись в обе стороны; недоказуемое →
RECOVERY_BLOCKED. Для fill_applied — полная сверка 10 полей binding
[ФАКТ engine.py:2093-2107, 2130-2154]; для RESET_CLEARING — НЕ
требуется fill_created (синтетический ключ; ТЗ §2.5).
Verify-гейт H76-DV-12 применяет ОБЕ проверки поверх записанных файлов
ДО ack — прямая реализация ТЗ §2.3 п.4-5.

### 4.5 RESET-семантика (ТЗ Correction B §4 — сохранено и перепроверено)

`manager.on_reset()` [ФАКТ manager.py:1108-1290]: валидация эпохи;
повтор → no-op + observation (reset_repeat=true); PJ-последовательность:
position_reset_observation (1264-1278; position_cleared, pre_reset_slot)
→ RESET_CLEARING при OPEN (1281-1284; синтетический decision
reset_clearing_decision_key [ФАКТ canonical.py:113-123]); журнал не
очищается. Engine-последовательность ДО vpm.on_reset: order_cancelled
(2265-2277) → Outcome-инспекция ( suspension 2294-2301) →
reset_cancelled (2320-2322). Семь сценариев ТЗ §4 отображены в
RESET-матрицу R1-R7 и 13-а…13-е (RECOVERY_PROTOCOL §9;
CRASH_CONSISTENCY_MATRIX сценарий 13, A9). E2/E4 правила не меняются.

### 4.6 Metadata/manifest recovery (ТЗ Correction B §3)

Закрытая таблица D-B (JOURNAL_OWNERSHIP §6) + FAILURE §3.1: fallback
только при доказательстве never-acked; B-16/B-31/B-32/B-33 → BLOCKED;
порядок по содержимому; системное время запрещено; orphan'ы не
удаляются автоматически и не подмешиваются.

## 5. ВЫБРАННАЯ АРХИТЕКТУРА (сохранена + ревизия B)

Хранилище — вариант A (append-only сегментное write-once, канонический
JSON, content_sha256) + шестифазный цикл PJ → EJ → AJ → METADATA → ACK
→ WITNESS + verify-then-commit. Обоснование — STORAGE_DESIGN §2-§3
(SQLite отклонён; в т.ч. новая причина: необнаружимость отката
подтверждённой транзакции средствами самого SQLite в объёме ТЗ §3.1).

## 6. ОТКЛОНЁННЫЕ АЛЬТЕРНАТИВЫ (сравнение — обязательное ТЗ §2.3/§3.2)

| Альтернатива | Причина отклонения |
|---|---|
| SQLite, цельные снимки, pickle/protobuf, сетевые СУБД, приватная инжекция, подкласс-двойник, персистентный watermark, snapshot-as-source, авто-миграции | как в Stage 0/Correction A |
| (Correction A) порядок сброса EJ → PJ | порождал неразрешимое окно «EJ fill_applied без PJ-перехода» |
| (Correction A) metadata как необязательная бухгалтерия | fallback без границ скрывал потери |
| **(Correction B)** EJ_PREFIX/EJ_SUFFIX с record_index-merge реконструкцией | СХЕМА запрещена ТЗ §2.2 напрямую (type-фильтрация); сохранение перестановочного write-порядка при «правильной» сборке оставляло запрещённый каркас |
| **(Correction B)** единый сегмент EJ с порядком фаз EJ → PJ → AJ → ack | нарушает ТЗ §2.3 п.3 буквально (fill_applied durable РАНЬШЕ своего PJ-перехода); промежуточная форма {EJ с fa} — самая опасная (искушение «восстановить как применённую») |
| **(Correction B)** мелкозернистый per-fill интерливинг (EJ/PJ под-сегменты по границам филлов) | корректен, но отвергнут для v1: переменная топология сегментов, больше crash-точек, сложнее continuity-валидация — против ratified-требования «низкой сложности» (STORAGE_DESIGN §1 п.5); возможная будущая оптимизация (OD) |
| **(Correction B)** одиночный commit-маркер без цепочки | слабее ack-цепочки: удаление любого маркера необнаружимо; поглощено ACK-журналом |
| **(Correction B)** внешний удалённый anchor как единственный механизм | запрещён в v1 (нет сети); форма v1 — локальный witness (режим F) + честная фиксация границы |
| **(Correction B)** аппаратный монотонный счётчик (TPM/NVRAM) | вне stdlib/платформенного скоупа; будущее OD |
| **(Correction B)** системное время/mtime для различения «не было»/«удалено» | запрещено (подделываемо; ТЗ §3.4; H76-DV-7) |
| **(Correction B)** реконструкция отсутствующих RESET-записей из observation payload | fabrication истории запрещён; неполный RESET-набор → RECOVERY_BLOCKED |
| **(Correction B)** реконструкция AJ из EJ | нереконструируем (многослойность, собственная chain-identity, реестры — JOURNAL_OWNERSHIP §2.3); потеря AJ → BLOCKED |

## 7. НЕРЕШЁННЫЕ ВОПРОСЫ (ТЗ §11 — OWNER DECISIONS)

1. OD-H76-1 restore API (изменение защищённых журналов — отдельная
   будущая задача);
2. OD-H76-2 re-registration слотов;
3. OD-H76-3 продолжение stream_epoch (варианты A/B/C);
4. OD-H76-4 кеденс flush;
5. OD-H76-5 retention (вкл. ack/witness рост);
6. OD-H76-6 ратификация ack-семантики rev. B (ACK-журнал, D-B, коды
   B-31/32/33);
7. OD-H76-7 — SUPERSEDED (фазовая классификация отменена CB-1);
8. OD-H76-8 storage-допущения (ОБА места хранения) + правила при
   неопределённом результате записи;
9. **OD-H76-9 witness-режим (NEW): N (строгий) / F (файловый witness;
   рекомендация) / R (внеузловой — запрещён в v1, будущая задача)**;
10. **OD-H76-10 владельческое усечение и администрирование инцидентов
    (NEW).**

API безопасного восстановления — OD-H76-1; выбранный storage backend и
его реальные гарантии — OD-H76-8; механизм durable acknowledgement —
OD-H76-6; witness-режим — OD-H76-9.

## 8. ОГРАНИЧЕНИЯ (ТЗ §11 — СОХРАНЕНЫ ДОСЛОВНО)

1. Транзакционность ИСТОЧНИКОВ EJ↔PJ↔AJ НЕ создаётся и НЕ заявляется;
   CP-атомарность подтверждения — явный storage-механизм (ACK-журнал +
   verify-гейт H76-DV-9 rev. B/H76-DV-12); атомарность между EJ, PJ и
   AJ НЕ заявляется без реального механизма (ТЗ §1);
2. потеря неподтверждённого хвоста легальна (не выдумывается);
   отбрасывание — только при доказательстве never-acked;
3. glue-watermark, окно EXECUTION_WINDOW, `_order_context`, счётчики
   view-failures — процесс-локальны;
4. upstream-журналы не персистентятся в v1;
5. RESUME после рестарта — до OD-H76-3 верификационное восстановление
   без функционального продолжения;
6. **PI-2 global EJ↔PJ ordering — NOT COVERED** (дословно); гейты
   C-5a/5b/5c — якорная связность, НЕ межжурнальный порядок;
7. **H5 singleton-run equivalence — NOT PROVEN** (дословно);
8. recovery-v1 однописательный, однопроцессный;
9. exactly-once заявляется ТОЛЬКО в объёме, доказанном механизмами
   принятых слоёв;
10. **(Correction B)** H7.6 НЕ активирует EXECUTION; PI-2 остаётся NOT
    COVERED; H5 остаётся NOT PROVEN; system-clock ordering отсутствует;
    автоматическое удаление/исправление повреждённой истории
    отсутствует.

## 9. НЕРАЗРЕШИМЫЕ CRASH WINDOWS (ТЗ §11)

Окна, приводящие к RECOVERY_BLOCKED (данные исторические — не
восстанавливаются без владельческого разбора):

1. **Подтверждённый EJ fill_applied без identity-равного PJ-перехода**
   — по построению недостижимо (порядок фаз + verify-гейт); при
   наблюдении — дефект/подмена → BLOCKED (H76-B-21/22; A4);
2. **Подтверждённый PJ FILL-переход без EJ fill_created** —
   недостижимо по построению; наблюдение → BLOCKED;
3. **RESET_CLEARING без reset_cancelled / observation
   position_cleared=true без RESET_CLEARING / reset_cancelled без
   observation** (13-в/13-г, R2) — недостижимо по построению;
   наблюдение → BLOCKED; fabricate запрещён;
4. **Повреждение/удаление ПОДТВЕРЖДЁННОГО сегмента; повреждённый
   штамп metadata при целом ack; доказанная потеря подтверждённого
   ack/metadata (B3/B4/B8); повреждённый/ветвящийся ack (B6/B10);
   разрыв metadata-цепочки** — BLOCKED (H76-B-07/16/32/33);
5. **Неподтверждённый хвост БЕЗ доказательства never-acked**
   (witness недоступен/не ратифицирован; B1(iii)/B5/B7) — BLOCKED
   (H76-B-31); путь разблокировки — ЯВНОЕ владельческое усечение
   (OD-H76-10);
6. **Конфликт sequence** (сценарий 18) — BLOCKED;
7. **E6-состояния RecoverySession** — Outcome 3, rids блокируются
   (честный исход).

Все прочие окна (в памяти; между фазами до ack при witness-
доказательстве; ack→witness окно; snapshot-орфаны; AJ-отставание; E2;
E4; частичное восстановление) — разрешимы ратифицированными
протоколами (CRASH_CONSISTENCY_MATRIX §1).

## 10. ПОДТВЕРЖДЕНИЕ ОТСУТСТВИЯ PRODUCTION/TEST ИЗМЕНЕНИЙ

Метод: (1) `git rev-parse HEAD` == базовый commit; (2) `git diff
--name-only 0d29299 94ebe54` — РОВНО 14 файлов документации H7.6,
0 файлов кода; (3) сверка SHA-256 защищённых компонентов рабочего
дерева с базлайном Stage 0 (`protected_baseline.sha256`, 208 файлов) —
все OK; (4) `git status --porcelain` после правок — изменён только
каталог документации H7.6. Python production-файлы НЕ созданы; тесты
не изменены; root SHA256_MANIFEST.txt не изменён (§14).

## 11. ПОДТВЕРЖДЕНИЕ ОТСУТСТВИЯ LIVE/REAL EXECUTION

Не выполнялись/не подключались брокерские API, LIVE-каналы, Telegram;
`execution_enabled` не включался; runtime entry points не создавались;
документация не содержит вызовов брокеров/торговых флагов; все
контракты — VIRTUAL EXECUTION ONLY; H7.6 не активирует EXECUTION
(ТЗ §1/§11).

## 12. СООТВЕТСТВИЕ ТРЕБОВАНИЯМ ТЗ CORRECTION B

| Требование ТЗ Correction B | Документ/раздел |
|---|---|
| §0 главное правило (2 блокера) | §0.1 (CB-1/CB-2) |
| §1 жёсткие ограничения | §8, §10, §11, §14; все документы (запреты дословно) |
| §2 Блокер A (исходный порядок EJ; §2.1 контракт; §2.2 запрещённая схема + пример; §2.3 восемь свойств; §2.4 A1-A10; §2.5 двусторонняя проверка) | STORAGE_DESIGN §3.2-3.4; CRASH_CONSISTENCY_MATRIX §0/§2.2/§5 (A1-A10); RECOVERY_PROTOCOL §4/§8; JOURNAL_OWNERSHIP §2.1; STATE_MACHINE §4; §4.1-4.2, §4.4 здесь |
| §3 Блокер B (provable ack; §3.1 проблема; §3.2 варианты; §3.3 таблица D-B B1-B11 без «?»; §3.4 правило fallback) | STORAGE_DESIGN §3.6 (теорема + сравнение альтернатив); JOURNAL_OWNERSHIP §5.3-5.4, §6 (D-B B1-B11); FAILURE §3.1; SECURITY §4; §4.3, §4.6 здесь |
| §4 RESET и особые состояния | RECOVERY_PROTOCOL §9 (R1-R7 + сценарии ТЗ §4); CRASH_CONSISTENCY_MATRIX 13, A9; JOURNAL_OWNERSHIP §2.2 |
| §5 Audit Ledger и Stage 3 Glue | JOURNAL_OWNERSHIP §2.3 (нереконструируемость AJ); RECOVERY_PROTOCOL §7-8.0; CRASH_CONSISTENCY_MATRIX 11 |
| §6 сохраняемые инварианты | все документы; §8 здесь |
| §7 14 документов + CORRECTION B — CHANGELOG | §0.1; §14 |
| §8 roadmap 9 этапов (scope/файлы/запреты/acceptance/negative/fail-closed) | IMPLEMENTATION_ROADMAP R1-R9 |
| §9 SHA256/Git | SHA256_MANIFEST.txt; §14 |
| §10 ZIP без wrapper | SAMSUNG_V4_H7_6_STAGE_0_CORRECTION_B.zip; §14 |
| §11 финальный статус | §15 |

## 13. CORRECTION B — ЧЕСТНО ЗАФИКСИРОВАННЫЕ ГРАНИЦЫ

1. **Межжурнальная транзакция НЕ вводится** — и НЕ требуется:
   точкой подтверждения является атомарный rename ОДНОГО ack-файла;
   verify-гейт проверяет ВСЕ сегменты ДО COMMIT — этого достаточно
   для совместного подтверждения EJ/PJ/AJ (ТЗ §2.3: «иной механизм,
   если он сохраняет исходный порядок и доказуемую полноту»).
2. **Промежуточные формы хвоста** ({PJ}, {PJ,EJ}, …) могут содержать
   «неклассифицируемые» комбинации (PJ FILL-переходы без durable
   fill_created) — в отличие от Correction A, где каждая промежуточная
   форма была EXG-3-чистой. Компенсация: хвост НИКОГДА не загружается
   (рутинг D-B), подтверждение — целиком по ack, verify-гейт — до
   ack; гипотетическая разрешимость форм задокументирована
   (CRASH_CONSISTENCY_MATRIX §2.2) как defense-in-depth, не как
   семантика.
3. **Согласованное удаление следов последнего цикла в ОБОИХ местах
   хранения** (хранилище + witness) — вне границы защиты v1; полная
   защита требует внеузлового anchor (запрещён в v1) — будущее
   владельческое решение OD-H76-9 (режим R). Признано ЯВНО, не скрыто
   (ТЗ §3.2/§11).
4. **AJ нереконструируем из EJ** — точный протокол пересборки НЕ
   определяется (невозможен без fabrication); потеря подтверждённого
   AJ → RECOVERY_BLOCKED (ТЗ §5: «если нет — RECOVERY_BLOCKED»).

## 14. ФАКТИЧЕСКАЯ ПРОВЕРКА НЕИЗМЕННОСТИ (РЕЗУЛЬТАТ КОМАНД)

1. `git rev-parse HEAD` в рабочем дереве → `94ebe54a01ac925615109bf63cc147c4d0484bce`
   (базовый commit);
2. `git diff --name-only 0d29299 94ebe54` → РОВНО 14 файлов каталога
   `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_6_PERSISTENCE/`
   (production-код идентичен);
3. `sha256sum -c protected_baseline.sha256` (208 защищённых файлов от
   Stage 0) → все OK в рабочем дереве Correction B;
4. `git status --porcelain` после правок → изменён только каталог
   документации H7.6 (13 .md перезаписаны; SHA256_MANIFEST.txt будет
   пересчитан);
5. grep по документам: отсутствие «XXX», «TODO», «待补充», «【», «?»
   в таблице D-B, маркеров незавершённости — чисто; отсутствие
   устаревших EJ_PREFIX/EJ_SUFFIX и правила D-1 вне исторических
   разделов CHANGELOG — проверено;
6. ZIP: repository-relative paths, без wrapper-папки, без __pycache__,
   только 14 файлов документации H7.6.

Список изменённых файлов Correction B (14) и хеши — SHA256_MANIFEST.txt:
H7_6_ARCHITECTURE_OVERVIEW.md; STORAGE_DESIGN.md;
JOURNAL_OWNERSHIP_AND_DATA_MODEL.md; CRASH_CONSISTENCY_MATRIX.md;
RECOVERY_PROTOCOL.md; SNAPSHOT_AND_REPLAY_DESIGN.md;
SCHEMA_VERSIONING_AND_MIGRATION.md; FAILURE_AND_CORRUPTION_MATRIX.md;
RECOVERY_STATE_MACHINE.md; SECURITY_AND_SAFETY_BOUNDARIES.md;
OPEN_DECISIONS_AND_RISKS.md; IMPLEMENTATION_ROADMAP.md;
ARCHITECTURE_AUDIT_REPORT.md; SHA256_MANIFEST.txt.

## 15. ИТОГОВЫЙ СТАТУС (ТЗ §11)

Каждое из исправлений CB-1…CB-3 опирается на проверенные факты
исходников baseline `94ebe54` (§4): порядок PJ → EJ и исходный
порядок EJ доказаны по `_execute_apply()`/`journal.py`;
реальность сценария A7 — по ратифицированным режимам драйвера и
тестам; неразличимость доказана построением (§4.3) и закрыта
ACK-журналом + witness + строгим правилом fallback; каждый crash-
сценарий матрицы и серии A1-A10 разрешён либо ратифицированным
протоколом, либо явным fail-closed с указанием причины; таблица D-B
B1-B11 закрыта без «?»; exactly-once заявлен только в доказанном
объёме; PI-2 и H5-ограничения сохранены дословно (§8); исходный
порядок EJ сохраняется без перестановок (инвариант главного критерия
ТЗ: восстановление РОВНО 1,2,3,4,5,6,7); система НЕ принимает
отсутствие подтверждения за доказательство того, что подтверждения
никогда не было (H76-DV-10); все 14 документов согласованы
(перекрёстные ссылки, единый словарь H76-DV-*/H76-C-*/H76-B-*,
новые коды B-31/32/33 проведены во всех упоминаниях; устаревшие
PREFIX/SUFFIX и D-1 удалены вне исторических разделов).

Ограничения, несовместимости и открытые решения честно перечислены
(§7, §13; OPEN_DECISIONS OD-H76-6/9/10, риски R-H76-13…R-H76-16) и
НЕ маскируются.

**Статус: READY FOR H7.6 CORRECTION B AUDIT.**

READY означает ТОЛЬКО готовность исправленного архитектурного проекта к
независимому аудиту. Это НЕ разрешение на H7.6 implementation, НЕ
разрешение на изменение production-кода, НЕ разрешение на активацию
EXECUTION и НЕ разрешение на реальные или live orders: реализация
начинается только после аудита и ратификации владельцем (ROADMAP R1).
