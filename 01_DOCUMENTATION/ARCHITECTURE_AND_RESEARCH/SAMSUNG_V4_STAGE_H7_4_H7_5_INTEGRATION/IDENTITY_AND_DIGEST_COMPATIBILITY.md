# SAMSUNG V4 — H7.4 / H7.5 PHASE 1
# IDENTITY_AND_DIGEST_COMPATIBILITY — доказательство совместимости identity и digest

**Дата:** 2026-12-07. ARCHITECTURE ONLY. **База:** `f706678f…` (main; код
поведенчески идентичен 546c326).
**Статус:** РАТИФИЦИРОВАНО владельцем (OWNER_RATIFICATION_RECORD.md;
EI-IDENT = A — сохранить существующие identity-композиции). Ни одна формула
не изменяется
(ТЗ §6 «Никаких изменений существующих hash-формул»); документ доказывает,
что СУЩЕСТВУЮЩИЕ формулы совместимы без семантических правок.

---

## 1. Формулы и точные места реализации

### 1.1 H7.5 ExecutionJournal

| Хеш | Формула | Место реализации |
|---|---|---|
| `order_sha256` | `canonical_sha256(order_identity_payload(order))` — РОВНО 19 полей `ORDER_IDENTITY_FIELDS` | `virtual_execution/identity.py:104-106`; состав — `identity.py:36-56` |
| `fill_sha256` | `canonical_sha256(fill_identity_payload(fill))` — РОВНО 4 поля `{order_sha256, quantity, execution_price_sha256, execution_config_sha256}` (цена ВНУТРИ identity) | `virtual_execution/identity.py:121-125`; состав — `identity.py:60-65` |
| `record_sha256` (запись EJ) | `canonical_sha256({record_index, kind, source, runtime_instance_id, event_time, payload})` — payload VERBATIM | `virtual_execution/identity.py:142-144` + `RECORD_IDENTITY_FIELDS` `identity.py:69-76`; применение — `journal.py:92-100` |
| `digest()` EJ | `canonical_sha256([record_identity_payload(record) for …])` — 6-полевая форма БЕЗ `record_sha256` и БЕЗ `processing_timestamp` | `virtual_execution/journal.py:144-148`; форма элемента — `identity.py:128-139` |
| `digest_for(rid)` | то же по записям экземпляра | `virtual_execution/journal.py:150-154` |

Свойства: `processing_timestamp` отсутствует во ВСЕХ identity-формах (V-9=B —
`identity.py:19`); канонизация — принятая база H.2 (`validators.canonical` —
`identity.py:31`); identity без системного времени/случайности (PD-19 —
`identity.py:20-22`).

### 1.2 H7.4 Audit Ledger

| Хеш | Формула | Место реализации |
|---|---|---|
| `audit_sha256` (AuditRecord) | `canonical_sha256(project_identity(identity_payload))` — P-ID: рекурсивное исключение РОВНО ключа `processing_timestamp` | `audit_ledger/model.py:78-83`; P-ID — `model.py:60-75` |
| Пересчёт `record_sha256` записи слоя (source identity) | six-field: `canonical_sha256({record_index, kind, source, runtime_instance_id, event_time, payload})` payload VERBATIM; four-field: `{record_index, kind, runtime_instance_id, payload}`; **БЕЗ P-ID** | `audit_ledger/model.py:471-501`; композиции — `dictionaries.py:324-332` |
| Ожидаемый digest слоя (для reconcile) | full-minus-label ИЛИ position six-field `{record_index, kind, source, runtime_instance_id, event_time, payload}`; digest = `canonical_sha256(список identity-форм в порядке chain)`; **БЕЗ P-ID** | `audit_ledger/reconcile.py:55-91`; композиции — `dictionaries.py:341-349` |
| `record_sha256` собственного AuditJournal | `canonical_sha256({record_index, kind, source, runtime_instance_id, event_time, project_identity(payload)})` — P-ID НА payload-компоненте | `audit_ledger/journal.py:90-91,135-136`; форма — `journal.py:45-62` |
| digest chain (`audit_digest()`) | `AuditJournal.digest()` = `canonical_sha256([journal_record_identity_payload…])` (с P-ID на payload) | `audit_ledger/journal.py:170-176`; `ledger.py:871-875` |
| genesis | `canonical_sha256({genesis: GENESIS_MARKER, run_identity_sha256, audit_policy_version})` | `audit_ledger/ledger.py:145-154` |
| `ledger_operation_id` | `canonical_sha256({LEDGER_OP_MARKER, op_kind, op_scope})` | `audit_ledger/dictionaries.py:419-431` |

Развязка семейств (ключевое правило): P-ID управляет ТОЛЬКО identity-хешами
самого Ledger'а; слой-проверка идёт РОВНО по контрактной композиции ИСТОЧНИКА,
без P-ID (`model.py:19-25` — заголовок; `reconcile.py:10-15` — свойство 1).

## 2. Сравнительная таблица совместимости (EXECUTION против H7.4)

| Параметр | H7.5 (ExecutionJournal) | H7.4 (что ожидает для источника) | Совместимость |
|---|---|---|---|
| Состав полей записи | `{record_index, kind, source="EXECUTION", runtime_instance_id, event_time, payload, record_sha256, processing_timestamp}` (`journal.py:92-103`) | `SIX_FIELD_REQUIRED_FIELDS` = те же 8 полей (`model.py:388-391`) | **ПОЛНАЯ** (побочное следствие: подходит структурный профиль SIX_FIELD, EI-4) |
| Композиция record_sha256 | `sha256({record_index, kind, source, runtime_instance_id, event_time, payload})`, payload VERBATIM (`identity.py:69-76,142-144`) | `SOURCE_SIX_FIELD` — та же композиция дословно (`model.py:485-493`) | **ПОЛНАЯ** (EI-5: переиспользование без изменения семантики) |
| Композиция элемента digest | 6-полевая форма без record_sha256 (`identity.py:128-139`) | `DIGEST_POSITION_SIX_FIELD` — та же форма дословно (`reconcile.py:74-81`) | **ПОЛНАЯ** (EI-6) |
| Digest последовательности | `sha256(список форм)` в порядке record_index (`journal.py:147-148`) | `expected_layer_digest` = `sha256(список форм)` в порядке chain (`reconcile.py:84-91`) | **ПОЛНАЯ** (порядок chain = порядок доставки glue; при доставке в record_index-порядке — bit-for-bit; расхождение порядка → MISMATCH_DIGEST по конструкции, `reconcile.py:87-89`) |
| `processing_timestamp` | вне identity (V-9=B); поле записи существует (`journal.py:103`) | вне source-композиций; в собственной проекции P-ID исключается рекурсивно | **ПОЛНАЯ** (те же конвенции V-9=B) |
| Вложенные `processing_timestamp` в payload | отсутствуют в payload EJ (payload-объекты движка — dump 546c326: order/fill/price/binding/snapshot/recovery_inputs ключей `processing_timestamp` не содержат) | source-проверка БЕЗ P-ID — вложенная метка ВЛИЯЛА БЫ на хеш, если бы была; её нет → вопрос снят. В собственном audit_sha256 P-ID снял бы её рекурсивно | **ПОЛНАЯ** (двухсторонне нейтрально) |
| `event_time` | в record_sha256 и в digest-форме (может быть None — V-9=B) | входит в six-field композиции (`model.py:485-493`; `reconcile.py:74-81`) | **ПОЛНАЯ** (None-семантика: валидация допускает None, `model.py:462-467`) |
| Канонизация | `validators.canonical.canonical_sha256` (H.2) | тот же `validators.canonical` (`model.py:36`) | **ПОЛНАЯ** (один канонизатор, пере-реализации нет — AL-10) |
| Тип source | строка `"EXECUTION"` (`dictionaries.py:58`) | непустая строка (`model.py:456-461`) | **ПОЛНАЯ** |
| `runtime_instance_id` | непустая строка или None для сервисных записей (`journal.py:71-76`; `recovery_ack` — None) | непустая строка или None (None-семантика verbatim, `model.py:410-415`) | **ПОЛНАЯ** |
| Якоря decision/event/epoch | nested в payload (EXECUTION_RECORD_MAPPING §3); типы hex64/str/int | `extract_anchors` валидирует hex64/непустая str/int; честный None | **ПОЛНАЯ для типов; извлечение — EI-7/EI-8** (плоские якоря преимущественно None — честно) |
| Свои внутренние хеши (order/fill/price/transition) | зона H7.5 (PD-19) | Ledger НЕ пересчитывает и не владеет ими — только результат verbatim | **ПОЛНАЯ** (граница DOWNSTREAM §1:64-68) |

## 3. Ответы на обязательные вопросы (ТЗ §6)

**1. Совпадает ли identity-профиль EXECUTION с одним из уже реализованных
профилей H7.4?** ДА. Запись EJ структурно и по композициям хешей совпадает с
семейством SIX_FIELD — РОВНО профилем слоя POSITION: тот же состав 8 полей
(`SIX_FIELD_REQUIRED_FIELDS`, `model.py:388-391`), та же source-композиция
`SOURCE_SIX_FIELD` (`model.py:485-493` == `identity.py:69-76`), та же
digest-композиция `DIGEST_POSITION_SIX_FIELD` (`reconcile.py:74-81` ==
`journal.py:144-148` по форме элемента). Отличие от full-minus-label семейства
(Reader/Signal/Risk): EJ-фора digest НЕ включает record_sha256 — как POSITION.

**2. Можно ли использовать существующий профиль без изменения его семантики?**
ДА — с доказательством из §2: все три отображения
(`LAYER_STRUCTURAL_PROFILE`, `LAYER_SOURCE_COMPOSITION`,
`LAYER_DIGEST_COMPOSITION`) — индексированные словари; добавление
`LAYER_EXECUTION: <существующее значение семейства>` не переопределяет ни
одного существующего ключа и не трогает формулы. Семантика профиля
(«форма all_records() журнала» — `model.py:437-439`) для EJ выполняется
дословно. Ограничение честности: `is_source_layer()`, атрибуция по имени
класса и anchor-таблица требуют ДОБАВЛЕНИЙ (EI-1, EI-7, EI-12) — но это
данные, не семантика формул.

**3. Какие дополнительные проверки нужны для EXECUTION?** Предлагается
(без изменения формул):
- атрибуция источника РОВНО по имени класса `ExecutionJournal` (EI-12);
  структурный fallback НЕ надёжен (EXECUTION_RECORD_MAPPING: не все kind
  классифицируемы — `reconcile.py:109-117`);
- до массовой доставки glue-гигиена: `ej.verify_continuity()` (без аргументов,
  весь журнал — ED-31, `journal.py:182-192`) и `ej.verify_digest(baseline)`
  при наличии базлайна; Ledger сам этого не требует — это обязательства glue;
- в reconcile полнота/digest уже покрыты (`ledger.py:620-683`): count
  (`count()/count_for(rid)`) и digest-сверка по композиции источника;
- никаких проверок внутренних хешей H7.5 (order/fill/transition) Ledger'ом —
  вне зоны ответственности (см. вопрос 4).

**4. Может ли Ledger проверять только record_sha256 доставленной записи, не
становясь владельцем внутренней целостности H7.5?** ДА — это ровно
зафиксированный контракт: «Ledger НЕ верифицирует самосвязанность слоя глубже
пересчёта record_sha256 доставленной записи… внутрислойная целостность
(transition_sha256-родословная, verify_record) — зона слоя; Ledger потребляет
её РЕЗУЛЬТАТЫ verbatim» (DOWNSTREAM_INTEGRATION §1:64-68). Механика:
`observe()` пересчитывает record_sha256 по композиции источника
(`ledger.py:436-437`) и при несовпадении фиксирует инцидент
`ledger_integrity_violation` без попадания записи в chain (`ledger.py:438-455`).
Внутренняя identity-цепочка H7.5 (decision→order→fill→price→transition,
связка transition_binding == PJ-переход) доказана на уровне GATE-9
(см. GATE9_TO_INTEGRATION_GAP.md) и остаётся зоной H7.5.

**5. Как сохраняется принцип PD-19 (каждый слой владеет собственными хешами)?**
Тремя механизмами, ни один из которых не меняется: (а) H7.5 вычисляет и
верифицирует свои хеши сама (`journal.py:156-192` verify_record/verify_digest;
движок — единственный писатель EJ); (б) Ledger пересчитывает layer-хеш
ТОЛЬКО по контрактной композиции источника и ТОЛЬКО для проверки доставки
(`model.py:471-501`) — формула принадлежит источнику, а не Ledger'у
(`dictionaries.py:316-332` — «закрытые контрактные композиции record_sha256
ИСТОЧНИКОВ»); (в) расхождение — аудит-инцидент, никакой «тихой правки» ни в
одну сторону (`reconcile.py:25-26`; `ledger.py:438-455`).

## 4. Что НЕ меняется

Ни `project_identity`/`compute_audit_sha256`, ни композиции источников, ни
`expected_layer_digest`, ни genesis, ни `ledger_operation_id`, ни формулы
H7.5 (`order_sha256_of`/`fill_sha256_of`/`record_sha256_of`, digest EJ).
Совместимость достигается ДОБАВЛЕНИЕМ значений в закрытые отображения
(EI-1…EI-7, EI-12) и снятием двух v1 fail-closed веток (EI-9, EI-11) — без
правки какой-либо формулы (полный реестр точек касания —
EXECUTION_LAYER_CONTRACT §2).
