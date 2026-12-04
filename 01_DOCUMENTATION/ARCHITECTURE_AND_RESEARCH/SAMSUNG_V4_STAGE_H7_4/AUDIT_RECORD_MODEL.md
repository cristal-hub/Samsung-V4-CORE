# SAMSUNG V4 — STAGE H.7.4 (PHASE 1.3: NUMERICAL EXAMPLES & DOCUMENT CONSISTENCY CORRECTION)
# AUDIT_RECORD_MODEL — МОДЕЛЬ AUDITRECORD (КОНКРЕТИЗАЦИЯ DC-9)

**Дата:** 2026-12-05. ARCHITECTURE ONLY / DOCUMENTATION ONLY.
**PHASE 1.2:** документ дополнен по замечаниям проверки PHASE 1.1 —
№1 (processing_timestamp: разделение source record identity /
AuditRecord identity projection / evidence payload; граница правила
P-ID — §3.4; примеры §10 переопределены на ПОЛНОСТЬЮ заданные входы
с независимо вычисленными SHA-256; B разделён на B1/B2), №2
(event_time: точная семантика относительно source identity — §2,
§3.3, §4 п.2). Корректировки PHASE 1.1 (правило P-ID, §7, §6/OD-15)
сохранены.
**PHASE 1.3 (настоящая поставка):** исправления воспроизводимости
числового примера §10 — №1 (position_id ПЕРЕСЧИТАН РОВНО по формуле
PD-1 [ФАКТ virtual_position/canonical.py position_id_from] из
НЕИЗМЕНЁННЫХ identity-полей примера; прежний входной якорь
fe5b52fe…986 формуле не соответствовал), №2 (run_identity заменён
ПОЛНЫМ объектом AL-1 из 13 полей [DATA_CONTRACTS §3] вместо
сокращённой формы из 2 полей; run_identity_sha256 вычислен по
контракту конструктора [ФАКТ run_registry.py identity_payload()/
run_spec_sha256()]), №1-с (source записи журнала слоя — «SIGNAL» из
принятого закрытого словаря JOURNAL_SOURCES [ФАКТ
virtual_position/dictionaries.py] вместо несуществующего «VPM»;
выявлено обязательной проверкой числового сценария — задание
PHASE 1.3 §6). ВСЕ производные хеши §10 пересчитаны. Формулы PD-1/
PD-19, правило P-ID, интерпретация V-9=B и состав полей §2 — БЕЗ
изменений; контракты предыдущих стадий не затронуты.
**База:** текущий базлайн репозитория PHASE 1.3 —
`a470c5f09a501c7378cb253370fc7b9cc3a9390f` (main; = пакет PHASE 1.2
интегрирован владельцем). ПРЕДЫДУЩИЙ базлайн документации H7.4
PHASE 1.2 — `48a3da1eed4f80b19c947af133b391de6f53b076` (НЕ текущий
HEAD). ПРЕДЫДУЩИЙ базлайн документации H7.4 PHASE 1 —
`1af7d383c5fd1c0409d4e93ef463a38ee505ef94` (НЕ текущий HEAD).
Дерево КОДА идентично `9659dec…` — diff 9659dec..a470c5f0 содержит
ТОЛЬКО каталог SAMSUNG_V4_STAGE_H7_4/ (проверено git diff).
[ФАКТ] источник-поведение инспектировано по коду базы a470c5f0 (дерево кода идентично 9659dec/48a3da1 — изменения кода между базлайнами отсутствуют).
**Статус:** DC-9 AuditRecord определён upstream как [ПРЕДЛОЖЕНИЕ]
(`SAMSUNG_V4_STAGE_H6_2_ARCHITECTURE/DATA_CONTRACTS.md` §11: «поля и
правила утверждаются в ТЗ соответствующих стадий»); настоящий документ
— ТЗ-конкретизация DC-9 для стадии H.7.4. РАТИФИЦИРОВАННЫЕ
ограничения (не пересматриваются): единый писатель аудита — только
Audit Ledger (DC-9/N-10 [ФАКТ]); append-only; audit НЕ очищается
RESET'ом; расхождение digest — аудит-инцидент, не молчаливая поправка;
V-9=B (event_time и processing_timestamp — отдельные временные поля,
не участвующие в identity СОБЫТИЯ — родословной decision_sha256
[ФАКТ OWNER_DECISIONS_H6_2_1 §2 п.2]; при этом принятый контракт
журналов Reader/Position ВКЛЮЧАЕТ event_time в record_sha256/digest —
см. §2/§3.4); N-15 (родословная); N-20/N-21/N-22/N-23 (конвенции).

---

## 1. AuditRecord — назначение

AuditRecord (DC-9) — единый аудит-конверт: frozen Mapping, append-only,
фиксирует факт появления записи слоя (слой-журнал) в глобальной
audit-chain. AuditRecord НЕ является решением/сигналом/вердиктом/переходом
и не заменяет слой-запись: слой-запись переносится VERBATIM в `payload`
(полная запись слоя), а AuditRecord добавляет только сквозные
аудит-атрибуты (порядок, слой, chain-связь, извлечённые якоря).

Инвариант единственного писателя: AuditRecord создаётся ТОЛЬКО
AuditLedger (H.7.4). Ни один другой компонент (включая VPM) не
конструирует объекты DC-9 [ФАКТ DATA_CONTRACTS_H7_3 §1;
ARCHITECTURE_H7_3_SUPPLEMENT: «VPM не пишет DC-9»].

## 2. Поля AuditRecord (закрытый состав v1)

| Поле | Тип | Правило | Происхождение |
|---|---|---|---|
| `audit_index` | int ≥ 0 | монотонный сквозной НОМЕР В ГЛОБАЛЬНОЙ audit-chain прогона; непрерывность 0..n−1 обязательна (проверка recovery/verify_chain; дыра → fail-closed) | [ПРЕДЛОЖЕНИЕ OD-5: 0-based — зеркало record_index всех принятых журналов (journal.py precedents)] |
| `layer` | str, закрытый словарь `AUDIT_LAYERS` | {DECISION_STREAM, SIGNAL, RISK, POSITION, EXECUTION, LEDGER} — РОВНО набор DC-9 [ФАКТ H6_2 `DATA_CONTRACTS.md` §11]; расширение — отдельное решение владельца | DC-9 [ФАКТ] |
| `record_kind` | str | VERBATIM kind записи слоя (закрытые словари слоёв [ФАКТ]: ReaderJournal — 7 kinds; SignalJournal — 4; RiskJournal — 5; PositionJournal H7.3.1 — 7 вкл. advance_confirmation) ИЛИ kind из `LEDGER_RECORD_KINDS` для layer=LEDGER | DC-9 [ФАКТ] + [ФАКТ journals] |
| `record_sha256` | str hex64 \| None | identity-хеш записи слоя [ФАКТ: все четыре принятых журнала несут record_sha256]; VERBATIM из записи слоя; None — ТОЛЬКО для layer=LEDGER (собственные служебные записи Ledger'а; их целостность якорится audit_sha256 цепочки, а идентификация операций — `ledger_operation_id` в payload, §6 — [ПРЕДЛОЖЕНИЕ OD-3/OD-15]). record_sha256=None НИКОГДА не участвует в дедуп-реестре слой-записей и не заменяется фиктивным значением (IDEMPOTENCY §1.1/§1.2) | DC-9 [ФАКТ]; journal.py precedents |
| `decision_sha256` | str hex64 \| None | извлечённый якорь решения (первичный ключ идемпотентности downstream N-4 [ФАКТ]); извлечение — ЗАКРЫТАЯ per-kind таблица §5; не извлекается → None (никакой подмены) | DC-9 [ФАКТ] |
| `runtime_instance_id` | str \| None | VERBATIM из записи слоя; None = событие без экземпляра (безынстансные дефекты сборки/глобальные события Ledger) — семантика None СОХРАНЯЕТСЯ, фиктивные значения запрещены [ФАКТ-прецедент journal.py; H7.3.1 None-правило] | DC-9 [ФАКТ] |
| `event_id` | str \| None | извлечённый якорь исходного события (§5); не извлекается → None | DC-9 [ФАКТ] |
| `stream_epoch` | int \| None | извлечённая эпоха (§5; для RESET-записей — stream_epoch_after [ФАКТ notices.py:110]); не извлекается → None | DC-9 [ФАКТ]; N-14 |
| `payload` | Mapping (frozen) | VERBATIM ПОЛНАЯ запись слоя, как возвращена публичным all_records() слоя (deep-frozen копия, jsonable_copy) — без отбора/переупаковки полей | DC-9 [ФАКТ] |
| `run_identity` | Mapping (frozen) | идентичность прогона (контракт RunIdentity — DATA_CONTRACTS §3): execution_run_id + run_spec-хеши [ФАКТ run_registry.py:109-127]; одинаков во ВСЕХ записях chain (конструируется один раз, верифицируется при recovery бит-в-бит) | DC-9 [ФАКТ] |
| `event_time` | str \| None | VERBATIM: event_time записи слоя, ЕСЛИ журнал слоя имеет это поле (ReaderJournal/PositionJournal [ФАКТ]); иначе None (SignalJournal/RiskJournal поля не имеют [ФАКТ]). СОДЕРЖИМОЕ ДАННЫХ, replay-стабильно (данные события, не системное время). Identity-семантика (корректировка PHASE 1.2 №2, точная): (а) на уровне ИСТОЧНИКА event_time входит в контрактную композицию record_sha256/digest() ReaderJournal и PositionJournal [ФАКТ decision_stream/journal.py:106-125; virtual_position/journal.py:40-53,114-115] — H7.4 сохраняет и верифицирует это identity и НЕ заявляет, что изменение event_time identity-нейтрально; (б) в identity-представлении AuditRecord event_time не исключается (правило P-ID §3 — «остальные поля не исключаются автоматически»), поэтому изменение event_time меняет и audit_sha256; (в) V-9=B касается identity СОБЫТИЯ (родословная decision_sha256 — [ФАКТ decision_model.py:488-490] event_time вне её), а НЕ контрактных композиций принятых журналов | V-9=B [ПРИНЯТО]; P-ID §3; источник-контракт [ФАКТ] |
| `processing_timestamp` | str \| None | метка владельца на границе наблюдения (V-9=B); Ledger НЕ вычисляет метки самостоятельно; из identity-ПРОЕКЦИИ Ledger'а ключ "processing_timestamp" исключается РЕКУРСИВНО на всех уровнях (правило P-ID §3.2, корректировка PHASE 1.1 №1); исходные значения СОХРАНЯЮТСЯ в доказательном payload. Граница (корректировка PHASE 1.2 №1, §3.4): рекурсивное исключение из проекции НЕ делает метку универсально identity-нейтральной — метка уровня ПЕРЕХОДА (POSITION) входит в payload, покрытый source record_sha256; её изменение меняет слой-хеш и через AuditRecord.record_sha256 — audit_sha256 и chain (пример B2 §10). Identity-нейтральны ТОЛЬКО метки вне источник-identity (AuditRecord-уровень; уровень записи журнала слоя — примеры A/B1 §10) | V-9=B [ПРИНЯТО]; P-ID §3; §3.4 |
| `prev_audit_sha256` | str hex64 | hash-chain связь: audit_sha256 ПРЕДЫДУЩЕЙ записи chain; для первой записи chain — genesis-значение (HASH_CHAIN §2) | DC-9 [ФАКТ] («prev_audit_sha256 — цепочка хешей») |
| `audit_sha256` | str hex64 | identity-хеш САМОЙ AuditRecord: canonical_sha256(project_identity(identity-payload всех полей, КРОМЕ самого audit_sha256)) — правило P-ID §3: ключ "processing_timestamp" исключается рекурсивно на всех уровнях вложенности перед канонизацией; при этом identity-payload ВКЛЮЧАЕТ верифицированное source identity (record_sha256 слоя) — см. границу правила §3.4 | [ПРЕДЛОЖЕНИЕ OD-1 + правило P-ID (закреплено корректировкой PHASE 1.1 №1; граница — PHASE 1.2 №1)] |

Состав ЗАКРЫТ: добавление/удаление поля — отдельное решение владельца
(расширение словарей/контрактов — конвенция N-20).

## 3. Доказательный payload, identity projection (правило P-ID) и канонизация

**Корректировка PHASE 1.1 №1:** исходные данные и идентичность
разделены ЯВНО. **Корректировка PHASE 1.2 №1:** граница правила
P-ID уточнена — P-ID есть правило ПРОЕКЦИИ Ledger'а и НЕ является
универсальным гарантом identity-нейтральности вложенных меток:
верифицированное source identity (record_sha256 слоя) входит в
identity-payload как поле и переносит изменения, покрытые контрактом
ИСТОЧНИКА (§3.4; пример B2 §10). Для меток ВНЕ источник-identity
действует гарантия: одно и то же событие, обработанное в разное
время, даёт одинаковый audit_sha256 и одинаковую hash chain.

### 3.1. Доказательный payload (сохраняется без потери данных)

* `payload` AuditRecord = ПОЛНАЯ запись слоя, как возвращена публичным
  all_records() слоя, VERBATIM (deep-frozen jsonable_copy): все
  исходные значения `processing_timestamp` СОХРАНЯЮТСЯ на всех
  уровнях вложенности — ничего не удаляется и не переписывается
  [ФАКТ-глубины: layer=POSITION несёт метки на ТРЁХ уровнях —
  payload["processing_timestamp"] (уровень записи журнала слоя)
  и payload["payload"]["processing_timestamp"] (уровень перехода
  [ФАКТ virtual_position/model.py as_dict: payload включает
  processing_timestamp]) плюс собственное поле AuditRecord].
* Исходные записи не редактируются (append-only, HASH_CHAIN §5).

### 3.2. Identity projection — единое правило P-ID

```
project_identity(v):
    v — Mapping: {k: project_identity(x) для (k, x) в v.items(),
                  если k != "processing_timestamp"}
    v — list:    [project_identity(x) для x в v]
    иначе:       v
```

* Исключается РОВНО ключ с именем "processing_timestamp" —
  РЕКУРСИВНО, на КАЖДОМ уровне вложенности (в отображениях
  непосредственно и в отображениях внутри списков).
* Остальные поля НЕ исключаются автоматически (event_time,
  record_sha256, transition_sha256, record_index и т.д. —
  сохраняются в identity-представлении; закреплено корректировкой
  PHASE 1.1 №1).
* Проекция — чистая детерминированная функция содержимого; вход —
  jsonable_copy (deep-frozen → чистые JSON-структуры, кортежи →
  списки [ФАКТ validators/immutability.py]).

### 3.3. audit_sha256 и применение правила

* `identity_payload` = ВСЕ поля §2, кроме самого `audit_sha256`
  (в т.ч. верифицированное source identity — поле record_sha256
  слоя, §3.4).
* `audit_sha256 = canonical_sha256(project_identity(identity_payload))`.
* Порядок: identity_payload → jsonable_copy → project_identity →
  canonical_json H.2 (sort_keys, separators (",",":"),
  ensure_ascii=True, allow_nan=False [ФАКТ validators/canonical.py])
  → SHA-256.
* Правило P-ID применяется ОДИНАКОВО при: создании AuditRecord
  (observe), восстановлении (recover/verify_chain — пересчёт по
  ХРАНИМОЙ записи даёт РОВНО то же значение), replay (N-23) и
  reconciliation. Одно правило — всюду; иных вариантов расчёта
  identity-хешей Ledger'а не существует.
* Область действия: P-ID управляет ВСЕМИ identity-хешами Ledger'а —
  audit_sha256 AuditRecord, record_sha256 записи AuditJournal
  (payload которой — полная AuditRecord с вложенными метками),
  digest()/digest_for()/audit_digest()/audit_digest_for()
  (DATA_CONTRACTS §4). Ключ "processing_timestamp" исключается
  проекцией на каждом уровне вложенности — в т.ч. внутри payload
  nesting глубины 2+. ГРАНИЦА (корректировка PHASE 1.2 №1): это
  свойство ПРОЕКЦИИ не тождественно identity-нейтральности меток —
  изменения, покрытые source identity (метка уровня перехода
  POSITION), меняют record_sha256 слоя и через него audit_sha256
  (§3.4; пример B2 §10).
* Строгая развязка семейств хешей: P-ID — ТОЛЬКО для identity-хешей
  Ledger'а. Слой-хеши (record_sha256 записи слоя при верификации §4
  п.2; ожидаемые digest слоя при reconcile — HASH_CHAIN §6.1)
  вычисляются РОВНО по контрактным композициям ИСТОЧНИКОВ, БЕЗ
  применения P-ID (случайное применение проекции к слой-проверке
  запрещено — см. §4 п.2).
* NaN/±Infinity в payload запрещены структурно (canonical_json
  fail-closed) [ФАКТ конвенций].
* deep-freeze: запись AuditRecord иммутабельна после создания;
  изменение/удаление ранее записанных записей невозможно
  (AuditJournal append-only; HASH_CHAIN §5).
* Интерпретация V-9=B (зафиксирована; уточнена корректировкой
  PHASE 1.2 №2): ratified-решение V-9=B («event time и processing
  timestamp — отдельные поля, не участвующие в идентичности
  СОБЫТИЯ» [ФАКТ OWNER_DECISIONS_H6_2_1 §2 п.2; прецедент
  decision_model.py:488-490 — оба поля вне decision_sha256])
  выполняется полностью: идентичность СОБЫТИЯ остаётся в родословной
  (decision_sha256 → signal_sha256 → verdict_sha256 →
  transition_sha256). ЭТО НЕ означает identity-нейтральность полей в
  контрактных композициях принятых журналов [ФАКТ кода, база
  48a3da1]: ReaderJournal и PositionJournal ВКЛЮЧАЮТ event_time в
  record_sha256/digest() (и исключают оттуда processing_timestamp);
  H7.4 сохраняет и верифицирует это source identity БЕЗ изменений.
  В identity-представлении AuditRecord: event_time не исключается
  (P-ID — «остальные поля не исключаются автоматически») и потому
  identity-ЗНАЧИМО (изменение event_time меняет и source record_sha256,
  и audit_sha256); processing_timestamp (AuditRecord-уровень)
  исключается P-ID и identity-нейтральна на уровне Ledger'а;
  вложенные метки — см. §3.4 (нейтральность только вне
  источник-identity). Подтверждение интерпретации владельцем —
  открытый вопрос №4 (OWNER_DECISION_MATRIX §3); изменение семантики
  source identity — OD-16 (вне H7.4).

### 3.4. Три различных понятия identity (граница правила P-ID;
корректировка PHASE 1.2 №1)

| Понятие | Что это | Кто вычисляет | Правило |
|---|---|---|---|
| A. Source record identity | source `record_sha256` записи слоя — контрактный identity-хеш ИСТОЧНИКА (для ReaderJournal/PositionJournal — 6-полевая композиция с event_time и payload VERBATIM; для Signal/Risk — 4-полевая [ФАКТ кода]) | слой при append; Ledger при верификации наблюдения (§4 п.2) | РОВНО контрактная композиция источника (§4 п.2; HASH_CHAIN §6.1), по ПОЛЯМ ДОСТАВЛЕННОЙ записи (verbatim), БЕЗ проекции P-ID; не подменяется и не пересчитывается иначе; несовпадение — ledger_integrity_violation |
| B. AuditRecord identity projection | проекция, по которой Ledger считает СВОИ identity-хеши (audit_sha256; record_sha256/digest собственного журнала) | Ledger | ЕДИНОЕ правило P-ID §3.2 (ключ "processing_timestamp" исключается рекурсивно; остальные поля не исключаются) поверх identity_payload, который ВКЛЮЧАЕТ верифицированное source identity |
| C. Evidence payload | доказательное хранение исходных значений | Ledger | payload AuditRecord = полная запись слоя VERBATIM (§3.1) — ничего не удаляется, не переписывается, не фильтруется |

Участие меток processing_timestamp (слой POSITION — ТРИ уровня
[ФАКТ model.py as_dict; journal.py]):

| Метка (уровень) | В source record_sha256? | В проекции P-ID? | Эффект на audit_sha256/chain |
|---|---|---|---|
| AuditRecord.processing_timestamp (уровень Ledger) | нет (поле Ledger, вне слой-контракта) | исключается | не влияет (пример A §10) |
| payload["processing_timestamp"] (уровень записи журнала слоя) | НЕТ [ФАКТ journal.py — композиция base 6 полей без верхнеуровневой метки] | исключается | не влияет при равенстве прочих identity-полей (пример B1 §10) |
| payload["payload"]["processing_timestamp"] (уровень перехода) | ДА — входит в payload, покрытый контрактной композицией источника [ФАКТ model.py as_dict] | исключается ИЗ проекции, НО | влияет ОПОСРЕДОВАННО: изменение меняет source record_sha256 → поле AuditRecord.record_sha256 (verbatim) → identity_payload → audit_sha256 → chain (пример B2 §10); при этом transition_sha256 (identity СОБЫТИЯ, PD-19) метку НЕ покрывает — она вне TRANSITION_IDENTITY_FIELDS [ФАКТ model.py:343-364] |

Обязательная формулировка границы: «ключ processing_timestamp
исключается проекцией P-ID рекурсивно на всех уровнях» — свойство
ПРОЕКЦИИ Ledger'а; оно НЕ эквивалентно гаранту «изменение любой
вложенной метки не меняет audit_sha256/chain». Такая универсальная
гарантия противоречила бы принятому контракту источника (две записи
с разными вложенными метками уровня перехода — РАЗНЫЕ source
record_sha256; H7.4 не может и не должен делать их identity-равными)
и НЕ заявляется. Гарантия детерминизма (одинаковое событие,
обработанное в разное время → одинаковая chain) действует для меток
ВНЕ источник-identity — AuditRecord-уровень и уровень записи журнала
слоя (примеры A/B1 §10; для ReaderJournal — верхнеуровневая метка
записи журнала аналогично вне композиции [ФАКТ
decision_stream/journal.py:106-125]). Изменение семантики source
identity (вкл. вложенные метки и event_time) — отдельное решение
владельца с ревизией контрактов ИСТОЧНИКА в ОТДЕЛЬНО одобренной
стадии (OWNER_DECISION_MATRIX OD-16; не входит в H7.4 PHASE 1.2,
не реализуется и не имитируется Ledger'ом; изменения H7.3.1
запрещены инвариантом AL-4).

## 4. Слой-запись и её верификация при наблюдении

Ledger не доверяет доставленной записи слепо:

1. **Структурная валидация per-layer (класс A):** обязательные поля
   записи слоя присутствуют и типизированы ([ФАКТ-формы §5];
   отсутствие → AuditInputError, НОЛЬ эффектов).
2. **Пересчёт record_sha256 записи слоя** — РОВНО по контрактной
   identity-композиции ИСТОЧНИКА [ФАКТ]; применение к этой проверке
   проекции P-ID §3 ЗАПРЕЩЕНО (проверка обязана соответствовать
   контракту источника, а не использовать преобразованный payload —
   корректировка PHASE 1.1 №1 п.4; уточнение PHASE 1.2 №1:
   верификация идёт по ПОЛЯМ ДОСТАВЛЕННОЙ записи — verbatim-форма,
   а проекция используется ТОЛЬКО для identity-хешей Ledger'а —
   §3.4):
   * ReaderJournal/PositionJournal — canonical_sha256({record_index,
     kind, source, runtime_instance_id, event_time, payload})
     [ФАКТ decision_stream/journal.py:121-129 (base-состав append);
     virtual_position/journal.py:40-53,114-115]; состав строится из
     полей ДОСТАВЛЕННОЙ записи; поле payload берётся VERBATIM
     (доказательная форма, включая вложенную метку
     processing_timestamp уровня перехода [ФАКТ model.py as_dict]);
     поле event_time ВХОДИТ в состав источника (корректировка
     PHASE 1.2 №2 — источник-контракт сохраняется, identity-нейтральность
     event_time на уровне источника НЕ заявляется, §3.3/§3.4);
     поля record_sha256 и processing_timestamp самой записи в состав
     НЕ входят (исключены ЯВНЫМ перечислением состава, а не
     проекцией); дальнейшие ключи записи (если появятся у слоя) не
     входят — Ledger не «догадывается», а берёт РОВНО контрактный
     состав источника.
   * SignalJournal/RiskJournal — canonical_sha256({record_index,
     kind, runtime_instance_id, payload}) [ФАКТ
     signal_interpretation/journal.py и risk_gate/journal.py: base
     4 полей, БЕЗ source/event_time].
   Несовпадение → запись ДЕФЕКТНА: в chain НЕ попадает;
   фиксируется incident-запись LEDGER (`ledger_integrity_violation`,
   payload содержит ТОЛЬКО заявленный/пересчитанный хеш и причину —
   БЕЗ внедрения дефектного payload в аудит, FAILURE AL-TF-14);
   идемпотентность инцидента — IDEMPOTENCY §1.2 (op_scope §6).
   Точные композиции digest() источников для reconcile — таблица
   HASH_CHAIN §6.1 (Reader/Signal/Risk — «вся запись минус
   processing_timestamp», ВКЛЮЧАЯ record_sha256; Position —
   6-полевая identity-форма, БЕЗ record_sha256 [ФАКТ
   record_identity_payload соответствующих журналов]).
3. **Извлечение якорей** (§5) по закрытой per-kind таблице;
   отсутствие якоря в payload → None (никогда 0/фиктивное значение —
   инвариант «None ≠ 0» [ФАКТ конвенция H.7.2/H.7.3]).

## 5. Закрытая per-kind таблица извлечения якорей

Правило: извлекаются ТОЛЬКО документированные поля payload [ФАКТ
as_dict() соответствующих контрактов]; поле отсутствует → None.
`stream_epoch` RESET-записей = `stream_epoch_after` (новая эпоха,
[ФАКТ notices.py:110]).

| layer | record_kind | decision_sha256 | event_id | stream_epoch |
|---|---|---|---|---|
| DECISION_STREAM | decision | payload.decision_sha256 [ФАКТ events.py] | payload.event_id | payload.stream_epoch |
| DECISION_STREAM | reset | None | payload.event_id (nullable при trigger="api" [ФАКТ notices.py:134-143]) | payload.stream_epoch_after |
| DECISION_STREAM | suspension / delivery_failure | None | payload.event_id | payload.stream_epoch |
| DECISION_STREAM | cadence_not_selected | None | payload.event_id (если поле присутствует [ФАКТ]; иначе None) | payload.stream_epoch (аналогично) |
| DECISION_STREAM | suspension_observation / reader_evaluation_error | None | None (якорей в payload нет [ФАКТ reader.py:464-467]) | None |
| SIGNAL | signal | payload.decision_sha256 [ФАКТ H7.1 model.py] | payload.event_id | payload.stream_epoch |
| SIGNAL | reset / reset_repeat | None | payload.event_id (nullable) | payload.stream_epoch_after |
| SIGNAL | interpreter_evaluation_error | None | None | None |
| RISK | verdict | payload.decision_sha256 [ФАКТ DATA_CONTRACTS_H7_2 §2.1] | payload.event_id | payload.stream_epoch |
| RISK | reset / reset_repeat | None | payload.event_id (nullable) | payload.stream_epoch_after |
| RISK | risk_gate_integrity_violation / risk_gate_evaluation_error | None | None | None |
| POSITION | transition | payload.decision_sha256 [ФАКТ model.py TRANSITION_IDENTITY_FIELDS] | payload.event_id | payload.stream_epoch |
| POSITION | advance_confirmation | None | None | payload.stream_epoch [ФАКТ manager.py payload {stream_epoch, state_version, watermark_after}] |
| POSITION | position_reset_observation | None | payload.event_id (nullable при trigger="api") | payload.stream_epoch_after |
| POSITION | protocol_violation / position_data_violation / position_evaluation_error / position_recovery_completed | None (если якорь не входит в closed payload данного вида; расширение таблицы — решение владельца вместе с расширением payload-контракта) | по закрытой per-kind таблице реализации (поле присутствует → извлечь; нет → None) | аналогично |
| EXECUTION | — | — | — | ЗАРЕЗЕРВИРОВАНО: layer=EXECUTION в v1 НЕ принимается (AuditInputError; слой создаёт записи только с приёмкой H.7.5 — DOWNSTREAM_INTEGRATION §4) |
| LEDGER | ledger_reconciliation / ledger_digest_mismatch / ledger_completeness_violation / ledger_integrity_violation / ledger_chain_checkpoint | None | None | None (subject-instance — в поле runtime_instance_id) |

Таблица ЗАКРЫТА; расширение (новый kind слоя или новая позиция
извлечения) — отдельное решение владельца (N-20). Все ссылки на
поля — [ФАКТ] актуальных as_dict()/payload форм базы a470c5f0 (дерево
кода идентично 9659dec — diff 9659dec..a470c5f0 содержит ТОЛЬКО
каталог SAMSUNG_V4_STAGE_H7_4/; инспекция PHASE 1.3 добавила факты
по virtual_position/canonical.py (PD-1), dictionaries.py
(JOURNAL_SOURCES) и manager.py (source=SIGNAL для OPENED)).

## 6. LEDGER_RECORD_KINDS (собственные служебные записи Ledger'а)

Закрытый словарь (v1 — 5 значений; [ПРЕДЛОЖЕНИЕ OD-7]). Каждая
LEDGER-запись несёт в payload детерминированный
`ledger_operation_id` (формула и op_scope — §6.1; идемпотентность —
IDEMPOTENCY §1.2 [ПРЕДЛОЖЕНИЕ OD-15]):

| kind | Смысл и payload (закрытая форма v1) | Когда создаётся |
|---|---|---|
| `ledger_reconciliation` | факт выполнения сверки источника; payload: {layer \| source_id, runtime_instance_id, status, expected_digest, actual_digest, observed_count (None для digest-only), source_count, checked_at_audit_index, ledger_operation_id} | каждое выполнение reconcile()/reconcile_digest_only(); РОВНО идентичный повтор результата — no-op (OD-15) |
| `ledger_digest_mismatch` | аудит-инцидент: digest источника ≠ digest наблюдённого набора [ФАКТ DC-9 «расхождение — аудит-инцидент»]; payload — та же закрытая форма, что у породившей сверки | reconcile со статусом MISMATCH_DIGEST; НИКАКОГО «тихого исправления» |
| `ledger_completeness_violation` | источник содержит записи, не отражённые в chain (или счётчики разошлись); payload — та же закрытая форма | reconcile со статусом MISMATCH_COUNT |
| `ledger_integrity_violation` | дефект доставленной записи слоя (пересчёт record_sha256 не сошёлся) или дефект собственного журнала при recovery; payload: {reason_code, subject_layer, subject_record_sha256, recomputed_record_sha256, runtime_instance_id, detected_at_audit_index, ledger_operation_id} | наблюдение §4 п.2; recovery (RESET_AND_RECOVERY §3); РОВНО идентичный повтор того же дефекта — no-op (OD-15) |
| `ledger_chain_checkpoint` | внешний якорь chain; payload: {audit_index, audit_digest, ledger_operation_id} | явный вызов checkpoint() владельцем ([ПРЕДЛОЖЕНИЕ OD-11]); повтор при неизменной chain — no-op (OD-15) |

### 6.1. ledger_operation_id — идемпотентность собственных операций

[ПРЕДЛОЖЕНИЕ OD-15; проблема PHASE 1.1 №4: единый ключ
(layer, record_sha256) при record_sha256=None дал бы ложный
универсальный ключ (LEDGER, None).]

```
ledger_operation_id = canonical_sha256({
    "ledger_operation": "AUDIT_LEDGER_OPERATION",   # константа-маркер
    "op_kind": <значение LEDGER_RECORD_KINDS>,
    "op_scope": {<закрытая per-kind форма §6.2>},
})
```

* ledger_operation_id — ОБЯЗАТЕЛЬНЫЙ ключ payload КАЖДОЙ LEDGER-
  записи; вычисляется при создании, сохраняется в chain,
  восстанавливается при recover() (IDEMPOTENCY §1.2/§4).
* record_sha256 при этом остаётся None (OD-3) — ФИКТИВНОЕ значение
  НЕ создаётся (корректировка PHASE 1.1 №4).

### 6.2. Закрытые per-kind op_scope формы (v1)

| op_kind | op_scope (закрытое подмножество полей payload) | Вне scope (доказательные поля payload) |
|---|---|---|
| ledger_reconciliation / ledger_digest_mismatch / ledger_completeness_violation | {layer ИЛИ source_id, runtime_instance_id, status, expected_digest, actual_digest, observed_count, source_count} | checked_at_audit_index |
| ledger_integrity_violation | {reason_code, subject_layer, subject_record_sha256, recomputed_record_sha256, runtime_instance_id} | detected_at_audit_index |
| ledger_chain_checkpoint | {audit_index, audit_digest} | — |

Расширение форм — решение владельца (N-20). Смысл границы:
scope покрывает СОДЕРЖИМОЕ результата операции (идентичность
«что именно сверялось/проверялось и что вышло»); позиция chain на
момент операции — доказательное поле записи, не идентичность
операции (повтор РОВНО того же результата в изменившейся chain не
создаёт дубликата факта — IDEMPOTENCY §1.2/§3).

LEDGER-записи входят в ЕДИНУЮ chain (layer=LEDGER — полноценный участник
последовательности; само-аудит не выделен в отдельный поток).

## 7. Классификация AuditRecord по слою-источнику (сводка)

| layer | Источник записей (публичный API) | record_sha256 | comment |
|---|---|---|---|
| DECISION_STREAM | ReaderJournal.all_records() [ФАКТ decision_stream/journal.py] | есть | слой H.7.0 (Decision Stream Reader); DC-1…DC-4 + audit-only kinds |
| SIGNAL | SignalJournal.all_records() [ФАКТ signal_interpretation/journal.py] | есть | слой H.7.1; DC-5 SignalRecord в payload signal-записей |
| RISK | RiskJournal.all_records() [ФАКТ risk_gate/journal.py] | есть | слой H.7.2(.5); DC-6 RiskVerdict в payload verdict-записей |
| POSITION | PositionJournal.all_records() [ФАКТ virtual_position/journal.py] | есть | слой H.7.3(.1); DC-7 transitions/advance_confirmation/диагностики |
| EXECUTION | — (H.7.5) | — | резерв DC-9 [ФАКТ]; v1 fail-closed |
| LEDGER | собственные операции Ledger'а | None | само-аудит; идентификация операций — ledger_operation_id (§6.1, OD-15); chain — единственный якорь целостности |

**Корректировка PHASE 1.1 №3 — три РАЗЛИЧНЫЕ сущности (не
смешивать):**

| Сущность | Статус относительно AUDIT_LAYERS | Записи в глобальной chain |
|---|---|---|
| H.6 DecisionJournal | ВНЕШНИЙ digest-only источник (вне AUDIT_LAYERS; идентификация в отчётах — source_id="DECISION_JOURNAL", закрытый словарь DIGEST_ONLY_SOURCES — DATA_CONTRACTS §8) | НЕТ (записи не ингестируются — не несут per-record record_sha256 [ФАКТ]) |
| H.7.0 Decision Stream Reader | ПОЛНОЦЕННЫЙ слой AUDIT_LAYERS под именем DECISION_STREAM (kind'ы ReaderJournal [ФАКТ]) | ДА — записи ингестируются verbatim как слой-записи |
| H.7.4 Audit Ledger | владелец chain; layer=LEDGER — собственные операции | ДА — единственный писатель (AL-1) |

Digest-only источник (H.6 DecisionJournal; публичный API [ФАКТ
decision_journal.py]: all_records/journal_for/count/count_for/digest/
digest_for — записи НЕ несут per-record record_sha256; digest()
= canonical_sha256 всех записей целиком) допускает ТОЛЬКО
digest-сверку reconcile_digest_only с контрактом результата
HASH_CHAIN §6.2 — [ПРЕДЛОЖЕНИЕ OD-10]. Имя слоя DECISION_STREAM
относится ИСКЛЮЧИТЕЛЬНО к H.7.0 ReaderJournal; H.6 в AUDIT_LAYERS
НЕ представлен и слоя из DC-9 не добавляет (расширение словаря —
решение владельца, N-20).

## 8. Связь с родословной N-15

AuditRecord СОХРАНЯЕТ линейную родословную слоя, ничего не пересчитывая:
`payload.transition_sha256 → payload.verdict_sha256 →
payload.signal_sha256 → payload.decision_sha256` (POSITION), либо
`payload.signal_sha256 → payload.decision_sha256` (SIGNAL/RISK), либо
`payload.decision_sha256` (DECISION_STREAM decision). Дополнительно
AuditRecord связывает запись слоя с глобальным порядком (audit_index) и
run_identity. Ledger НЕ пересчитывает и НЕ заменяет layer-хеши —
только переносит их verbatim и добавляет собственную chain-связь
(PD-19: слойные хеши остаются собственностью слоёв; глобальная цепочка
— собственность Ledger'а [ФАКТ AUDIT_AND_EVENT_MODEL §6]).

## 9. Запреты (инварианты модели)

* Никакой подмены отсутствия данных нулём/фиктивным значением
  (None-семантика verbatim).
* Никакой пересборки/фильтрации payload слоя (только verbatim;
  доказательный payload §3.1).
* Никакого удаления processing_timestamp из ХРАНИМОГО payload —
  проекция P-ID применяется ТОЛЬКО при расчёте identity-хешей
  (корректировка PHASE 1.1 №1: исходные значения сохраняются).
* Никаких системных часов/случайности в identity-путях (V-9=B/PD-19;
  AST-гейт реализации).
* Никакого свободного текста в новых полях (закрытые словари причин).
* Никаких брокерских/сетевых/исполнительских семантик (N-9/N-12: Ledger
  ничего не исполняет и не решает).
* Ledger не мутирует доставленные слой-записи и не мутирует
  layer-журналы (READ ONLY к слоям; единственный писатель — chain).
* Никакого фиктивного record_sha256 для LEDGER-записей (None по
  OD-3; идентификация — ledger_operation_id §6.1, OD-15) и никакого
  помещения LEDGER-записей в дедуп-реестр слой-записей
  (IDEMPOTENCY §1.1/§1.2).

## 10. Документальные примеры детерминизма (корректировки PHASE 1.1 №1 /
PHASE 1.2 №1–№2 / PHASE 1.3 №1–№2 + №1-с)

**Метод и статус значений.** Все «вычисленные» значения ниже получены
НЕЗАВИСИМЫМ пересчётом PHASE 1.3 РОВНО по конвенции H.2 canonical_json
(sort_keys=True, separators=(",",":"), ensure_ascii=True,
allow_nan=False; SHA-256 от UTF-8 текста [ФАКТ
validators/canonical.py]), формуле PD-1 [ФАКТ
virtual_position/canonical.py: position_identity_payload/
position_id_from], правилу P-ID §3.2 и контрактным композициям
ИСТОЧНИКА §4 п.2; каждый читатель воспроизводит их из заданных входов.
Входные якоря примера — ИЛЛЮСТРАТИВНЫЕ заданные значения (не измерения
реального прогона системы); поля run_identity, не определённые другими
якорями, — SYNTHETIC ILLUSTRATIVE FIXTURE (формат согласован с
валидацией RunSpec [ФАКТ run_registry.py]); хеши, помеченные
«вычислено», — детерминированные функции этих входов (не выдуманы).
НИ ОДНО хешируемое значение ниже не сокращено: все payload, участвующие
в вычислении хешей (PD-1 payload, run_identity, payload перехода,
6-полевая форма записи журнала, identity payload AuditRecord), заданы
ПОЛНОСТЬЮ — каждое значение повторено целиком (задание PHASE 1.3 §6:
«запрещено использовать сокращённые payload»).

**Аннулированные значения предыдущих поставок (с причинами):**

* PHASE 1.1 (значения 0c94ef81…, b6cf55d4…, 433ec064…, c38c76a3…,
  f0ba1fef…): payload примера был задан неполно и не соответствовал ни
  одному валидному transition_kind контракта H.7.3.1 (fees_amount=None
  при price=101.5 недопустимо для OPENED/CLOSED/RESET_CLEARING и
  диагностических kinds [ФАКТ model.py __post_init__]) — заменены в
  PHASE 1.2.
* PHASE 1.2 (position_id fe5b52fe…986; run_identity в сокращённой форме
  из 2 полей; run_identity_sha256 9a3b155c…9ca; transition_sha256
  4cc64747…eb9; record_sha256(R) 352a4bf1…c23; audit_sha256
  33b4518e…d28; genesis 932dfc91…19a; B2 d59f1aaa…1b7/5aa8ba63…8f6; C
  4e0739a5…a41/c8319a3d…f90/a1a78471…ecd): аннулированы в PHASE 1.3 с
  причинами: (№1) position_id был задан произвольным входным якорем и
  НЕ соответствовал формуле PD-1 — из identity-полей примера PD-1 даёт
  a1fbf9a5…725f (расхождение с fe5b52fe…986); (№2) run_identity
  участвовал в расчёте audit_sha256 в СОКРАЩЁННОЙ форме (2 поля) вместо
  полного объекта AL-1 (13 полей — DATA_CONTRACTS §3); (№1-с) запись
  журнала слоя несла source="VPM" — значение ВНЕ закрытого словаря
  JOURNAL_SOURCES = {SIGNAL, RESET, EVALUATION, PROTOCOL, RECOVERY}
  [ФАКТ virtual_position/dictionaries.py; append() fail-closed — такая
  запись не может существовать в PositionJournal]; OPENED-переходы
  записываются журналом с source=SIGNAL [ФАКТ
  virtual_position/manager.py]. Все производные хеши пересчитаны;
  значения PHASE 1.2 недействительны.

**Входные якоря примера (иллюстративные, заданы):**

```
decision_sha256   = 5a51836d2195a6ad164536c364272483badaa7020b983e654703967a354c7457
signal_sha256     = fd5a32a8da5153808d725f6185905968cfafe2ff55181f1761b17351c96de7f2
verdict_sha256    = 6825790d485f05d89d1e7c8ac416986aa832531f0a19834c49a98a5a6a2441f7
prev_audit_sha256 (контекст chain: audit_sha256 записи №11) =
                  6140aebd0097de85f77995d70b55e9ff0549fb6274021f092dbf7aa855757be3
definition_sha256 = 3ed82e32237b44fdd78cfbe2bb4d8a4957eec7801eb1c029aa0ba60468a6754c
profile_hash      = 4777bef92a7915654e30cb0de7ade7027c9b7da83c87ee426d1e3204d502e44e
position_config_sha256 = 66a7e6515b7327f351bf55d93e6478423fe2c4393b66e1705b65bf479f09c00b
audit_policy_version (пример) = "ap_v1_demo"
```

**run_identity — ПОЛНЫЙ объект контракта AL-1 (DATA_CONTRACTS §3), 13
полей (корректировка PHASE 1.3 №2).** definition_sha256/profile_hash —
якоря выше (те же значения входят в identity-поля примера);
strategy_id/strategy_version/profile_id/profile_version/
assembler_version/data_source_id — SYNTHETIC ILLUSTRATIVE FIXTURE,
согласованные с валидацией RunSpec.__post_init__ [ФАКТ
runtime_orchestration/run_registry.py: ID_PATTERN
^[a-z][a-z0-9_]{2,63}$ для execution_run_id/strategy_id/profile_id;
SEMVER ^[0-9]+\.[0-9]+\.[0-9]+$ для версий; assembler_version —
значение по умолчанию ASSEMBLER_VERSION "1.0.0" [ФАКТ
run_registry.py:58]; data_source_id — непустая строка ≤128]; хеш-поля
config_hash/passport_sha256/block_catalog_sha256 — SYNTHETIC
ILLUSTRATIVE FIXTURE, выведенные из задокументированных синтетических
payload'ов (каждое значение примера воспроизводимо):

```
config_hash          = 1697ac1ed79eb9afebd3580d77b02a575cfb49ca3cc1d5477358727dba65d666
                       (вычислено: canonical_sha256({"synthetic_fixture":
                        "run_h74_demo_config"}))
passport_sha256      = 852b84f54f192f750fa49b9f6bcb2dbfac1f72e78efa8fcd05105cea11a3594b
                       (вычислено: canonical_sha256({"synthetic_fixture":
                        "run_h74_demo_passport"}))
block_catalog_sha256 = ad60ae59610486df07fd33799e446de39d8e6e0c767e6d4fe5418dd008f955e6
                       (вычислено: canonical_sha256({"synthetic_fixture":
                        "run_h74_demo_block_catalog"}))

run_identity (полный объект; РОВНО состав AL-1 — DATA_CONTRACTS §3):
{
  "execution_run_id": "run_h74_demo",
  "strategy_id": "audit_demo_strategy",
  "strategy_version": "1.0.0",
  "definition_sha256": "3ed82e32237b44fdd78cfbe2bb4d8a4957eec7801eb1c029aa0ba60468a6754c",
  "profile_id": "audit_demo_profile",
  "profile_version": "1.0.0",
  "profile_hash": "4777bef92a7915654e30cb0de7ade7027c9b7da83c87ee426d1e3204d502e44e",
  "config_hash": "1697ac1ed79eb9afebd3580d77b02a575cfb49ca3cc1d5477358727dba65d666",
  "passport_sha256": "852b84f54f192f750fa49b9f6bcb2dbfac1f72e78efa8fcd05105cea11a3594b",
  "block_catalog_sha256": "ad60ae59610486df07fd33799e446de39d8e6e0c767e6d4fe5418dd008f955e6",
  "assembler_version": "1.0.0",
  "data_source_id": "demo_dataset_h74",
  "run_identity_sha256": "f77278cf7ef8783c0dd16c6e30edcd31803171bbaa733e0356c841e600e45453"
}

run_identity_sha256 (вычислено по AL-1/DATA_CONTRACTS §3:
canonical_sha256(payload 12 upstream-полей БЕЗ самого поля) —
эквивалент RunSpec.identity_payload()/run_spec_sha256() [ФАКТ
runtime_orchestration/run_registry.py]) =
f77278cf7ef8783c0dd16c6e30edcd31803171bbaa733e0356c841e600e45453
```

**position_id — вычислено по PD-1 (корректировка PHASE 1.3 №1).**
Формула PD-1 НЕ переопределяется (принятый контракт H.7.3
[ФАКТ virtual_position/canonical.py: position_identity_payload/
position_id_from; DOMAIN_MODEL §3]); из НЕИЗМЕНЁННЫХ identity-полей
примера:

```
position_id = canonical_sha256({
  "runtime_instance_id": "rti_demo_a",
  "execution_run_id": "run_h74_demo",
  "instrument_id": "DEMO_FUT",
  "definition_sha256": "3ed82e32237b44fdd78cfbe2bb4d8a4957eec7801eb1c029aa0ba60468a6754c",
  "profile_hash": "4777bef92a7915654e30cb0de7ade7027c9b7da83c87ee426d1e3204d502e44e",
  "stream_epoch": 3,
  "position_seq": 1
}) = a1fbf9a58887f9b8a355e9a2fd0db1c675df78a13f58a6e2b8cfbee6311f725f
(формат lowercase SHA-256 hex64 — подтверждён проверкой
^[0-9a-f]{64}$; прежний якорь fe5b52fe…986 аннулирован — формуле
не соответствовал)
```

**Общая для примеров слой-запись R (POSITION).** payload R — ПОЛНАЯ,
самосогласованная as_dict()-форма валидного OPENED-перехода DC-7/T
(состав РОВНО TRANSITION_IDENTITY_FIELDS + transition_sha256 +
processing_timestamp [ФАКТ model.py:343-364,580-586]; значения полей
согласованы с проверками __post_init__: before_state=None,
after_state.accrued_entry_fee == fees_amount == 0.0,
after_state.fees_paid_total == 0.0, realized_pnl_delta=None,
position_id задан / position_key_sha256=None — «ровно одно из
position_id/position_key_sha256» [ФАКТ model.py]):

```
payload (переход; поля в форме as_dict()):
{
  "transition_kind": "OPENED",
  "runtime_instance_id": "rti_demo_a",
  "execution_run_id": "run_h74_demo",
  "instrument_id": "DEMO_FUT",
  "definition_sha256": "3ed82e32237b44fdd78cfbe2bb4d8a4957eec7801eb1c029aa0ba60468a6754c",
  "profile_hash": "4777bef92a7915654e30cb0de7ade7027c9b7da83c87ee426d1e3204d502e44e",
  "position_id": "a1fbf9a58887f9b8a355e9a2fd0db1c675df78a13f58a6e2b8cfbee6311f725f",
  "position_key_sha256": null,
  "position_seq": 1,
  "decision_sha256": "5a51836d2195a6ad164536c364272483badaa7020b983e654703967a354c7457",
  "signal_sha256": "fd5a32a8da5153808d725f6185905968cfafe2ff55181f1761b17351c96de7f2",
  "verdict_sha256": "6825790d485f05d89d1e7c8ac416986aa832531f0a19834c49a98a5a6a2441f7",
  "event_id": "evt-2026-12-04-0007",
  "event_type": null,
  "sequence_number": 7,
  "stream_epoch": 3,
  "state_version_after": 1,
  "before_state": null,
  "after_state": {"status": "OPEN", "remaining_qty": 1.0,
                  "avg_entry_price": 101.5, "accrued_entry_fee": 0.0,
                  "fees_paid_total": 0.0, "realized_pnl": 0.0},
  "qty_delta": 1.0,
  "price": 101.5,
  "price_basis": "OWNER_EXPLICIT",
  "execution_price_sha256": null,
  "fees_amount": 0.0,
  "realized_pnl_delta": null,
  "pnl_unresolved": false,
  "position_policy_version": "pp_v1_demo",
  "position_config_sha256": "66a7e6515b7327f351bf55d93e6478423fe2c4393b66e1705b65bf479f09c00b",
  "data_unavailable_reason": null,
  "rejection_reason": null,
  "watermark_after": {"applied": [3, 1], "confirmed": [3, 1],
                      "reset_version_anchor": null},
  "transition_sha256": "13a3d5928931ad67b6cbc8800cd2658be317bf8bc3ff91ed9d0377d6eaa1afea",
  "processing_timestamp": "2026-12-04T10:00:03Z"   # метка УРОВНЯ ПЕРЕХОДА
}
transition_sha256 (вычислено по PD-19: canonical_sha256 всех полей
identity, кроме transition_sha256/processing_timestamp [ФАКТ model.py
TRANSITION_IDENTITY_FIELDS]) =
13a3d5928931ad67b6cbc8800cd2658be317bf8bc3ff91ed9d0377d6eaa1afea
```

Запись журнала слоя R (форма [ФАКТ virtual_position/journal.py];
source — РОВНО из закрытого словаря JOURNAL_SOURCES; для
OPENED-перехода — source="SIGNAL" [ФАКТ virtual_position/manager.py];
корректировка PHASE 1.3 №1-с — прежнее «VPM» вне словаря):

```
record_index = 7, kind = "transition", source = "SIGNAL",
runtime_instance_id = "rti_demo_a",
event_time = "2026-12-04T10:00:00Z",
payload = <переход выше>,
processing_timestamp (уровень ЗАПИСИ журнала слоя) = "2026-12-04T10:00:04Z"
record_sha256(R) (вычислено по контракту ИСТОЧНИКА §4 п.2 —
canonical_sha256({record_index, kind, source, runtime_instance_id,
event_time, payload}); payload VERBATIM — включая transition_sha256 и
метку уровня перехода; верхнеуровневые record_sha256 и
processing_timestamp вне состава; P-ID НЕ применялся) =
e4aeb3de009de5ea6880f0f19055cc833588cc900932c013bca7379c920ee7b4
```

AuditRecord A (audit_index=12; payload = R VERBATIM — §3.1):

```
identity_payload = 13 полей §2 без audit_sha256, заданы ПОЛНОСТЬЮ:
{
  "audit_index": 12,
  "layer": "POSITION",
  "record_kind": "transition",
  "record_sha256": "e4aeb3de009de5ea6880f0f19055cc833588cc900932c013bca7379c920ee7b4",
  "decision_sha256": "5a51836d2195a6ad164536c364272483badaa7020b983e654703967a354c7457",
  "runtime_instance_id": "rti_demo_a",
  "event_id": "evt-2026-12-04-0007",
  "stream_epoch": 3,
  "payload": <запись журнала слоя R ВЫШЕ — VERBATIM, бит-в-бит:
              {record_index: 7, kind: "transition", source: "SIGNAL",
               runtime_instance_id: "rti_demo_a",
               event_time: "2026-12-04T10:00:00Z",
               payload: <переход выше>,
               record_sha256: e4aeb3de009de5ea6880f0f19055cc833588cc900932c013bca7379c920ee7b4,
               processing_timestamp: "2026-12-04T10:00:04Z"}>,
  "run_identity": <ПОЛНЫЙ объект выше — 13 полей AL-1,
                   включая run_identity_sha256 f77278cf…5453>,
  "event_time": "2026-12-04T10:00:00Z",
  "processing_timestamp": "2026-12-04T10:00:06Z",  # метка уровня Ledger
  "prev_audit_sha256": "6140aebd0097de85f77995d70b55e9ff0549fb6274021f092dbf7aa855757be3"
}
audit_sha256(A) (вычислено: P-ID §3.2 → canonical_json H.2 → SHA-256;
из проекции удалены РОВНО три ключа "processing_timestamp" — уровень
Ledger, уровень записи журнала, уровень перехода) =
dcaf0c0319f4861017d4233545cffb85b53c5ea36498ae41ee73e79d787967fd
genesis (вычислено по OD-2: canonical_sha256({genesis:
"AUDIT_CHAIN_GENESIS",
run_identity_sha256: f77278cf7ef8783c0dd16c6e30edcd31803171bbaa733e0356c841e600e45453,
audit_policy_version: "ap_v1_demo"})) =
fd178e29053b48c2b1306e35afbe67846f9f5d50806ee1bbcd71d74cb68e62ba
```

### Пример A — разные processing_timestamp уровня Ledger (метки вне источник-identity)

Сценарий: ОДНА И ТА ЖЕ слой-запись R (бит-в-бит, включая её
record_sha256) доставлена Ledger'у дважды в НЕЗАВИСИМЫХ прогонах
наблюдения (исходный прогон и replay-прогон N-23); метки уровня
Ledger различны — ОРИГИНАЛЫ обеих меток СОХРАНЯЮТСЯ в доказательных
payload (evidence §3.1):

| Параметр | Прогон 1 | Прогон 2 (replay) |
|---|---|---|
| AuditRecord.processing_timestamp | "2026-12-04T10:00:06Z" | "2026-12-05T09:30:00Z" |
| layer record R | бит-в-бит та же (record_sha256 = e4aeb3de…e7b4) | бит-в-бит та же |

Преобразования: identity_payload (13 полей без audit_sha256) →
jsonable_copy → project_identity (P-ID удаляет метку уровня
AuditRecord) → canonical_json → SHA-256.

Результат (вычислено, проверяемо):

```
audit_sha256 (прогон 1) = dcaf0c0319f4861017d4233545cffb85b53c5ea36498ae41ee73e79d787967fd
audit_sha256 (прогон 2) = dcaf0c0319f4861017d4233545cffb85b53c5ea36498ae41ee73e79d787967fd  (равны)
```

Идентификационный хеш ОДИНАКОВ → обе chain (исходная и replay)
побитно совпадают: те же audit_sha256 на всех позициях, те же
prev-сцепки, тот же genesis. Разные timestamps сохранены в
доказательных payload (исходные данные не потеряны), но не входят в
identity. Повторная доставка той же слой-записи ВНУТРИ одного
прогона подавляется дедуп-реестром (IDEMPOTENCY §1.1: ключ
(POSITION, record_sha256(R)) уже занят) — сравнение хешей здесь
относится к двум независимым построениям chain.

### Пример B — вложенные метки; ДВА отдельных случая (корректировка PHASE 1.2 №1)

**B1 — метки ВНЕ source identity (уровень Ledger + уровень записи
журнала слоя).** Берётся R_b1 — та же слой-запись R с ДРУГИМИ
значениями меток на двух уровнях, НЕ входящих в контрактный состав
record_sha256 источника: AuditRecord.processing_timestamp =
"2026-12-06T08:00:00Z" (уровень Ledger) и
payload["processing_timestamp"] = "2026-12-04T11:59:59Z" (уровень
записи журнала слоя; вне 6-полевой композиции [ФАКТ
virtual_position/journal.py:106-125]). Метка уровня ПЕРЕХОДА не
меняется.

```
record_sha256(R_b1) = e4aeb3de009de5ea6880f0f19055cc833588cc900932c013bca7379c920ee7b4  (== R; вычислено)
audit_sha256(B1)    = dcaf0c0319f4861017d4233545cffb85b53c5ea36498ae41ee73e79d787967fd  (== A; вычислено)
структура проекции:  0 вхождений подстроки "processing_timestamp"
в каноническом тексте проекции (при 3 вхождениях в доказательной
записи: уровень Ledger, уровень записи журнала, уровень перехода)
```

Метки вне источник-identity identity-нейтральны: тот же
identity-хеш, та же позиция в chain, та же hash chain (при равенстве
всех прочих identity-полей).

**B2 — метка ВНУТРИ source identity (уровень перехода, POSITION).**
Берётся R_b2 — та же слой-запись R с ИЗМЕНЁННОЙ меткой уровня
перехода: payload["payload"]["processing_timestamp"] =
"2026-12-04T10:00:03Z" → "2026-12-04T10:59:59Z". Эта метка входит в
payload, покрытый контрактной композицией record_sha256 ИСТОЧНИКА
[ФАКТ model.py as_dict; journal.py:114-115] — принятый контракт
источника НЕ пересматривается (OD-16). Вычислено:

```
transition_sha256(R_b2) = 13a3d5928931ad67b6cbc8800cd2658be317bf8bc3ff91ed9d0377d6eaa1afea  (== R: метка вне TRANSITION_IDENTITY_FIELDS — identity СОБЫТИЯ не изменилась, PD-19/V-9=B)
record_sha256(R_b2)     = 43df46fea2a4bb8a76d0aa87f3a9db0525bdde438af82ae72e9b93999fe01405  (≠ R: слой-хеш покрыл изменение)
audit_sha256(B2)        = 482651646e991885952cca45d3b9cddc936f208e04a725696a33b56023286c72  (≠ A: поле AuditRecord.record_sha256 verbatim различно)
```

ВЫВОД (обязательная формулировка): H7.4 НЕ заявляет, что изменение
вложенной метки, покрытой source identity, оставляет identity/chain
неизменными. R_b2 — РАЗНАЯ слой-запись (иной record_sha256): она
наблюдается как НОВАЯ запись chain, а попытка подменить ею R на
позиции 12 даёт PREV_LINK_MISMATCH на позиции 13 (verify_chain —
HASH_CHAIN §4). Проекция P-ID при этом по-прежнему удаляет КЛЮЧ
"processing_timestamp" из ЛОДЖЕРСКОЙ проекции — различие
audit_sha256 возникает ЧЕРЕЗ верифицированное source identity
(record_sha256), а не через «утечку» метки в проекцию. Это и есть
разграничение §3.4: исключение ключа из проекции ≠
identity-нейтральность содержимого, покрытого контрактом источника.
Изменение этой семантики — только OD-16 (отдельная стадия; H7.3.1
не изменяется).

### Пример C — изменено настоящее идентификационное поле

Сценарий: источник выдал запись R'' с ДРУГИМ event_id
"evt-2026-12-04-0007" → "evt-2026-12-04-9999" (метки всех трёх
уровней — как в R; transition_sha256 пересчитан источником по
TRANSITION_IDENTITY_FIELDS — самосогласованная запись). Пересчёт по
контракту ИСТОЧНИКА (§4 п.2, без P-ID):

```
transition_sha256(R'') = 79bc0f93b4092db8e25be2b459c917ff4d5f953ffe22cee61370869a52b65e65  (≠ R: event_id — identity-поле перехода)
record_sha256(R'')     = 4836146a4adc6b66add708730725157ab4f2e49cc50a3354ded835e55591aad3  (≠ R)
```

Дальше по правилам Ledger: AuditRecord.record_sha256 (verbatim из
слоя) различен → identity projection различен →

```
audit_sha256(R'') = 54db1d77cd1fcdeb04b431caa8481554f6420abe0487736f90a80690585fd7ce  (≠ audit_sha256(A); вычислено; event_id AuditRecord — evt-2026-12-04-9999, извлечение §5)
```

hash chain отражает изменение: если подменная запись R'' вставлена
на позицию записи R (audit_index=12), то следующая запись chain
(audit_index=13) несёт prev_audit_sha256 = audit_sha256(A) =
dcaf0c03…67fd, а сцепка с подменой требовала бы 54db1d77…d7ce →
PREV_LINK_MISMATCH на позиции 13 (verify_chain, HASH_CHAIN §4);
если подменяющий пересчитал и prev, все последующие audit_sha256
разойдутся с внешним якорем checkpoint (HASH_CHAIN §8) — изменение
неизбежно проявляется. (Отдельный случай — payload подменён В ПУТИ
при неизменном заявленном record_sha256: выявляется на §4 п.2 как
ledger_integrity_violation/LAYER_RECORD_SHA_MISMATCH, в chain не
попадает.) Та же логика для ЛЮБОГО настоящего идентификационного
поля (decision_sha256, qty_delta, event_time — тоже identity-поле:
входит и в композицию источника, и в identity-представление
AuditRecord без исключения, §3.3 — и прочие непроектируемые поля).

**Сводка значений примера (PHASE 1.3; все — вычислено из заданных
входов):**

```
position_id (PD-1)          = a1fbf9a58887f9b8a355e9a2fd0db1c675df78a13f58a6e2b8cfbee6311f725f
run_identity_sha256 (AL-1)  = f77278cf7ef8783c0dd16c6e30edcd31803171bbaa733e0356c841e600e45453
transition_sha256(R) (PD-19)= 13a3d5928931ad67b6cbc8800cd2658be317bf8bc3ff91ed9d0377d6eaa1afea
record_sha256(R) (источник) = e4aeb3de009de5ea6880f0f19055cc833588cc900932c013bca7379c920ee7b4
audit_sha256(A) = audit_sha256(B1)   = dcaf0c0319f4861017d4233545cffb85b53c5ea36498ae41ee73e79d787967fd
record_sha256(R_b2)                  = 43df46fea2a4bb8a76d0aa87f3a9db0525bdde438af82ae72e9b93999fe01405
audit_sha256(B2)                     = 482651646e991885952cca45d3b9cddc936f208e04a725696a33b56023286c72
transition_sha256(R'')               = 79bc0f93b4092db8e25be2b459c917ff4d5f953ffe22cee61370869a52b65e65
record_sha256(R'')                   = 4836146a4adc6b66add708730725157ab4f2e49cc50a3354ded835e55591aad3
audit_sha256(R'')                    = 54db1d77cd1fcdeb04b431caa8481554f6420abe0487736f90a80690585fd7ce
genesis (OD-2)              = fd178e29053b48c2b1306e35afbe67846f9f5d50806ee1bbcd71d74cb68e62ba
prev_audit_sha256 записи №12 = 6140aebd0097de85f77995d70b55e9ff0549fb6274021f092dbf7aa855757be3 (входной якорь — audit_sha256 записи №11)
prev_audit_sha256 записи №13 = audit_sha256(A) = dcaf0c0319f4861017d4233545cffb85b53c5ea36498ae41ee73e79d787967fd
```
