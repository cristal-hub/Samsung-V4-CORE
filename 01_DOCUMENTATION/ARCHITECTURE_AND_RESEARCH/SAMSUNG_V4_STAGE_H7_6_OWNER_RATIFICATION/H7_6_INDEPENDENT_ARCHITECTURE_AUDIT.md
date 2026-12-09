# SAMSUNG V4 CORE — H7.6 — STAGE 0
# H7_6_INDEPENDENT_ARCHITECTURE_AUDIT.md — ПОЛНЫЙ НЕЗАВИСИМЫЙ АУДИТ
# АРХИТЕКТУРЫ ДОЛГОВРЕМЕННОЙ ПЕРСИСТЕНТНОСТИ И ВОССТАНОВЛЕНИЯ

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 Stage 0 — INDEPENDENT OWNER RATIFICATION AUDIT
(документ 2 из 8 досье)
**Базовый commit аудита:** `c696a28eebebec16f26ee464172003ccf2952ca4`
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
NO AUTOMATIC EXECUTION ACTIVATION.
**Дата:** 2026-12-09.
**Метод:** полное чтение всех 14 документов Stage 0 + манифеста;
верификация истории поставок по git; чтение первичных контрактов
(production-код) с проверкой каждого цитируемого [ФАКТ]; независимая
перестройка crash-семантики; сквозные grep-проверки согласованности.
Настоящий документ НЕ изменяет ни один существующий файл.

---

## 1. ИНВЕНТАРИЗАЦИЯ ПАКЕТА STAGE 0 (этап 1 ТЗ аудита)

### 1.1 Фактический состав

Каталог
`01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_6_PERSISTENCE/`
на `c696a28` содержит РОВНО 15 файлов: 14 документов + манифест
`SHA256_MANIFEST.txt`. Манифест верифицирован побайтово: 14 записей,
все SHA-256 совпадают с фактическим содержимым (14/14 ALL OK).
Correction G присутствует: `H7_6_STAGE_0_FINAL_AUDIT_REPORT.md` несёт
блок «Ревизия CORRECTION G» и хеш `091ee083…3d0e6`, соответствующий
записи манифеста.

### 1.2 История поставок (проверено git)

| Этап | Commit | Diff (каталог Stage 0) |
|---|---|---|
| baseline H7.4/H7.5 | `709343c` | (родитель initial Stage 0) |
| Stage 0 initial | `0d29299` | создание 13 .md + манифест |
| Correction A | `94ebe54` | 14 файлов, +2503/−1523 |
| Correction B | `984995f` | 14 файлов, +2594/−1454 |
| Correction C | `1ce3030` | 14 файлов, +2763/−1285 |
| Correction D | `063bd54` | 14 файлов, +1477/−290 |
| Correction E | `8eb63cd` | 10 файлов, +580/−214 |
| FINAL AUDIT (Correction F) | `8e81680` | 5 файлов: 4 modified + 1 added (отчёт) |
| Correction G | `c696a28` | 2 файла: отчёт + манифест (1 строка хеша) |

`git diff --name-only 0d29299^..c696a28 | grep -v …PERSISTENCE` = 0 —
за ВСЮ историю Stage 0 не затронут ни один файл вне каталога пакета
(production-код, тесты, корневой манифест — нетронуты). Каждый
последующий changelog (§0.x ARCHITECTURE_AUDIT_REPORT) документирует
именно свой diff — расхождений история↔changelog не найдено.

### 1.3 Таблица инвентаризации (обязательная форма §4 ТЗ аудита)

| Файл | Назначение | Статус | Проверенные связи | Замечания |
|---|---|---|---|---|
| H7_6_ARCHITECTURE_OVERVIEW.md | сводка архитектуры + карта документов + инварианты H76-DV-1…14 кратко | согласован (469 строк) | → §0.5 AUDIT_REPORT; → все 13 документов; §3.1 [ФАКТ] → composition.py/engine.py/journal.py | карта = фактическому составу (15 файлов указано корректно с учётом отчёта FA) |
| STORAGE_DESIGN.md | вариант A, форматы сегмента/metadata/ack/witness, 6 фаз, verify-then-commit, §3.8 bootstrap, §3.10 домены отказа | согласован (1228) | → JOURNAL §5/§6; → CRASH §5-§7; → SCHEMA §1; → ROADMAP R2/R4 | dir-fsync — «дополнение H7.6» ЧЕСТНО (H2-примитив его не делает — проверено кодом) |
| JOURNAL_OWNERSHIP_AND_DATA_MODEL.md | владельцы/форматы EJ/PJ/AJ/metadata/ack/witness; закрытая таблица D-C DC-1…DC-16; CP; upstream не персистентится | согласован (620) | → FAILURE §3.1; → RECOVERY_PROTOCOL §2/§8; → SNAPSHOT §4; → OPEN_DECISIONS §13 | D-C без «?»; сентинел MODE_N_NO_WITNESS определён |
| CRASH_CONSISTENCY_MATRIX.md | 19 сценариев × 7 полей + A1–A10 + W1–W9 + X1–X12 | согласован (1371) | → JOURNAL §6 (D-C); → STORAGE §3.3 (состояния 1-10); → FAILURE классы 12-14 | все исходы однозначны; формы хвоста рев. C корректны |
| RECOVERY_PROTOCOL.md | 10 стадий, discovery/гейты, таблицы 8.1/8.2, RESET-матрица R1–R7, E2/E4, условия COMPLETE | согласован (610) | → STATE_MACHINE §2; → FAILURE §1 (коды); → JOURNAL §2 (нереконструируемость AJ) | FA-1/CORRECTION G: классификация хвостов явная по D-C — противоречий нет |
| RECOVERY_STATE_MACHINE.md | 10 состояний, граф переходов, гейты H76-C-4b…C-16 | согласован (345) | → RECOVERY_PROTOCOL §1; → FAILURE §1; → ROADMAP R6 | BLOCKED→COMPLETE запрещён; bootstrap-ветка только через intent |
| SNAPSHOT_AND_REPLAY_DESIGN.md | снимки = верификационные якоря, НЕ источник; binding к confirmed_boundary | согласован (185) | → JOURNAL §5.1 (vpm_snapshot_ref); → STATE_MACHINE H76-C-8 | снимок не доказательство подтверждения/инициализации — подтверждено |
| SCHEMA_VERSIONING_AND_MIGRATION.md | 6 классов версий (rev. D), несовместимость моделей rev. A/B/C/D, правила миграций | согласован (214) | → STORAGE §3.7 (witness_config rev. D); → ROADMAP R2 | версия 1 = rev. D; смешение моделей → CONFLICT |
| FAILURE_AND_CORRUPTION_MATRIX.md | 13+1 классов, словарь H76-B-01…B-37 | согласован (324) | → STATE_MACHINE §4 (гейты); → CRASH §7 | словарь — единая классификация rev. E: B-31/32/33/36/37 разведены |
| SECURITY_AND_SAFETY_BOUNDARIES.md | границы зависимостей, модель угроз, белый список API, запреты кода | согласован (224) | → STORAGE §3.6.1 (теорема); → OVERVIEW §9 | сетевые запреты согласованы с отсутствием I/O в H-пакетах (проверено grep) |
| OPEN_DECISIONS_AND_RISKS.md | OD-H76-1…11, риски R-H76-1…21, расхождения D-1…D-14 | согласован (373) | → ROADMAP R1 (а)-(л); → SECURITY §8 | OD-H76-7 SUPERSEDED; реестр закрыт, ничего не придумано |
| IMPLEMENTATION_ROADMAP.md | R1–R9, scope/запреты/acceptance каждого этапа | согласован (433) | → OPEN_DECISIONS §1 (блокировки); → CRASH (R8-серии) | реализация не начата; R1 fail-closed по решениям (а)-(л) |
| ARCHITECTURE_AUDIT_REPORT.md | changelog Correction A–E + FA §0.5 + доказательства П1–П11 + соответствие ТЗ | согласован (1536) | → все документы; → §4.1-4.5 [ФАКТ] → исходники (проверены) | история сохранена дословно; §4.7-4.10 доказательства воспроизведены независимо |
| H7_6_STAGE_0_FINAL_AUDIT_REPORT.md | финальный аудит согласованности, классы A–J, статус | согласован (428, Correction G) | → §2/§3/§6/§13 — арифметика выверена (настоящий аудит пересчитал) | арифметических противоречий после Correction G нет |
| SHA256_MANIFEST.txt | 14 записей SHA-256 + статусная шапка | верифицирован 14/14 | ↔ фактические байты всех документов | актуален на c696a28 |

### 1.4 Ссылки на первичные контракты

Все [ФАКТ]-привязки Stage 0 к коду проверены (§2 настоящего
документа). Междокументные ссылки проверены до ЦЕЛЕВЫХ РАЗДЕЛОВ
(не только наличие файла): например, «JOURNAL_OWNERSHIP §6» действительно
содержит закрытую таблицу DC-1…DC-16; «RECOVERY_PROTOCOL §8.1/8.2» —
обе таблицы; «STORAGE_DESIGN §3.8» — процедуру init_storage; «§3.10» —
сравнение вариантов A–E. Ссылок на несуществующие разделы не найдено;
устаревших действующих ссылок на модель rev. A/B (prefix/suffix;
ACK→WITNESS) в действующих правилах нет — только в исторических
changelog-разделах с явными пометками.

## 2. ПЕРВИЧНЫЕ КОНТРАКТЫ — НЕЗАВИСИМАЯ ВЕРИФИКАЦИЯ (этап 2 ТЗ аудита)

Каждый пункт: утверждение Stage 0 → первичный файл/контракт →
результат проверки (фрагмент кода процитирован в
H7_6_EVIDENCE_TRACEABILITY_MATRIX.md; здесь — выводы). Полный статусов —
документ 4.

2.1 **ExecutionJournal и record kinds.** `virtual_execution/journal.py`:
append через `deep_freeze(jsonable_copy(record))`; `record_index =
len(self._records)` (монотонный append-порядок); закрытый словарь
kinds с отказом вне словаря; `all_records()` — кортеж в порядке
записи; `verify_continuity()` — 0..n−1 всего журнала, fail-closed без
«додумывания». kinds = РОВНО 11 (`EXECUTION_RECORD_KINDS`,
dictionaries.py:44-56). **CONFIRMED** (Stage 0: JOURNAL §2.1; OVERVIEW
§3.1).

2.2 **Identity-формула EJ.** `record_sha256` — canonical_sha256
identity-части БЕЗ `processing_timestamp` и БЕЗ самого
`record_sha256` (V-9=B); `digest()` — композиция identity-форм в
порядке record_index. **CONFIRMED** — storage-уровень (штампы,
имена файлов) вправе оставаться вне identity (H76-DV-7) без
противоречия с контрактом.

2.3 **Audit Ledger.** `audit_ledger/ledger.py recover()`: replay
СОБСТВЕННОГО журнала (документировано в докстринге «БЕЗ обращения к
слой-журналам»), verify_continuity, chain от genesis (prev_hash →
genesis), пересчёт audit_sha256 по единой проекции P-ID, пересборка
реестров; повторный recover — no-op. `reconcile.py
record_identity_for_digest`: position/execution — six-field форма
{record_index, kind, source, runtime_instance_id, event_time, payload}
— РОВНО та же композиция, которую Stage 0 использует для
segment_digest. **CONFIRMED** (JOURNAL §2.3, §3.2 п.5 STORAGE).

2.4 **VPM journal.** `virtual_position/journal.py`: source ∈
{SIGNAL, RESET, EVALUATION, PROTOCOL, RECOVERY}; kinds 7
(dictionaries.py:213-229); transitions 8, state-changing = РОВНО
{OPENED, CLOSED, RESET_CLEARING} (dictionaries.py:39-57). Identity
перехода — `transition_sha256` по TRANSITION_IDENTITY_FIELDS
(model.py:343-359; поля включают decision/signal/verdict_sha256,
stream_epoch, state_version_after, execution_price_sha256, …).
**CONFIRMED** — 10-полевая сверка binding в RECOVERY_PROTOCOL §8.1/8.2
покрывает фактический набор якорей.

2.5 **Порядок `vpm.apply()` → `engine.confirm_fill_applied()`.**
`composition.py _execute_apply()` (строки ~597-632): сначала
`transition = self._vpm.apply(...)` (PJ-запись), после чтения
watermark'ов — `applied_record = engine.confirm_fill_applied(...)`
(EJ-запись). В `confirm_fill_applied` (engine.py:2065-2192):
верификация якорей перехода; **явная проверка**
`transition.transition_kind not in (VP_OPENED, VP_CLOSED)` →
PROTOCOL_VIOLATION; append `fill_applied` с payload
{fill_sha256, order_sha256, transition_binding}. **CONFIRMED** —
фактический порядок PJ transition → EJ fill_applied; RESET_CLEARING
не может быть целью fill_applied (kind-фильтр).

2.6 **fill_created до apply.** engine.py:1875-1899: `fill_created`
аппендится в Шаге 1 протокола двух журналов ДО vpm.apply
(append-before-state, INV-6). **CONFIRMED** — причинная цепочка
fill_created → PJ transition → fill_applied.

2.7 **RESET flow движка.** engine.py on_reset (~2204-2331):
(Шаг 2) `order_cancelled` с `cancellation_reason="RESET"` и
`reset_anchors` per PENDING-ордер; (Шаг 3) инспекция незавершённых
филлов ДО vpm.on_reset — при unresolved → ExecutionStateError
(«RESET приостановлен» — подвешенная форма; РОВНО соответствует
13-е Stage 0); затем сводная запись `reset_cancelled` с
{stream_epoch_after, state_version_after, trigger, cancelled_orders,
voided_fills, applied_fills_recovery, digest_for(rid)}; DC-2(а):
реестры старой эпохи очищаются, журнальная история сохраняется.
**CONFIRMED**.

2.8 **VPM on_reset.** manager.py (~1108-1290): смежность эпох +1
обязательна (EPOCH_MISMATCH иначе); сначала
`position_reset_observation` {reset_repeat, stream_epoch_after,
state_version_after, trigger, position_cleared, pre_reset_slot};
затем `RESET_CLEARING` ТОЛЬКО при открытой позиции (cleared_transition
is not None); synthetic decision передаётся в переход.
**CONFIRMED** — дискриминатор position_cleared — реальное поле
реального наблюдения; R1/R4-ветки RESET-матрицы обоснованы.

2.9 **Синтетический decision-ключ.** canonical.py:113-123:
`reset_clearing_decision_key` = canonical_sha256({rid,
stream_epoch_after, reset_clearing: True}); в переходе
signal_sha256=None, verdict_sha256=None. **CONFIRMED** —
RESET_CLEARING структурно не имеет fill-свидетельств; запрет
связывания с fill_created (Correction B ТЗ §4) обоснован контрактом.

2.10 **Glue watermark и replay.** coordinator.py deliver(): fresh
`all_records()` (glue НЕ кеширует), структурная проверка,
observe_many суффикса, reconcile(ej), требование РОВНО RECONCILED,
QUARANTINED при любом отказе (терминально для экземпляра), watermark
не двигается при отказе; повторная доставка безопасна (дедуп).
**CONFIRMED** — H76-C-6 и «watermark восстанавливается полным replay»
(H76-DV-5) соответствуют фактическому протоколу.

2.11 **E2/E4 API.** `engine.incomplete_fills()`,
`engine.resolve_incomplete_fill(fill_sha256, joint_evidence=…)`,
`composition.open_recovery_session()`,
`composition.resume_delivery_after_owner_review()`; run() запрещает
работу при открытой recovery-сессии; режимы драйвера — РОВНО
batch_post_pass | interleaved (иначе ExecutionInputError).
**CONFIRMED** — RECOVERY_PROTOCOL §10 опирается на реально
существующие механизмы.

2.12 **Иммутабельная identity-композиция и source ordering.** EJ
упорядочен РОВНО record_index; six-field форма — контракт digest();
AJ — journal_record_identity_payload; transition identity —
TRANSITION_IDENTITY_FIELDS. **CONFIRMED** — «никакая storage-схема не
вправе менять исходный порядок» — следствие публичных контрактов
журналов (все выборки и verify_continuity работают в этом порядке).

2.13 **Ограничения восстановления после перезапуска.** Границы честно
задокументированы и подтверждены кодом/документацией слоёв: glue
watermark — in-memory (пересоздаётся координатором, watermark −1);
`_order_context` невосстановим из EJ (но и не требуется —
recovery_inputs в fill_created); `_view_read_failures` — сброс в 0;
окно EXECUTION_WINDOW — процесс-локально (закрытое окно без RESET →
EXECUTION_BLOCKED/CLOSED_WINDOW_K1_UNRESOLVED — ратифицированная
post-restart семантика). **CONFIRMED** (JOURNAL §2.6 — инвентаризация
соответствует реальности).

2.14 **H2 durable-примитив.**
`Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/validators/persistence.py`:
`write_document_once` — существующий каталог (автосоздание
запрещено), запрет перезаписи, tempfile в том же каталоге + fsync
ФАЙЛА + os.replace; `stamp_document`/`verify_document_stamp`
(content_sha256 над документом без штампа, fail-closed); canonical
JSON + '\n'. **CONFIRMED С ОГОВОРКОЙ (важно):** примитив НЕ выполняет
fsync каталога после os.replace. Stage 0 корректно ЧИТАЕТ этот факт:
dir-fsync объявлен «Дополнением H7.6 (не изменение H2)»
(STORAGE_DESIGN §4) и per-domain fsync-требованием (H76-DV-14).
Следствие для ратификации: долговечность ack/witness на практике
зависит от корректной реализации dir-fsync в БУДУЩЕМ пакете H7.6 —
обязательное требование к Implementation Specification (документ 8)
и обязательный crash-тест (R2/R8). Это НЕ противоречие, а
верифицированная граница между принятым примитивом и будущей
обёрткой.

2.15 **In-memory граница конвейера.** grep по 9 пакетам
(decision_stream, signal_interpretation, risk_gate, decision_engine,
virtual_position, virtual_execution, audit_ledger,
execution_audit_glue, runtime_orchestration) в production-файлах:
ни одного `open(`, `socket`, `urllib`, `os.fsync`, `tempfile`.
**CONFIRMED** — OVERVIEW §2 верен дословно; единственный принятый
durable-примитив — H2 validators (указан верно).

2.16 **Upstream-журналы не персистентятся — обоснование.**
`record_sha256` отсутствует в decision_engine (grep пуст) — verbatim-
восстановимость DecisionJournal с per-record tamper-evidence
невозможна без изменения защищённого слоя. **CONFIRMED** — R-H76-3/4
и исключение upstream из v1 обоснованы платформенным фактом.

2.17 **Запреты кода будущего пакета.** SECURITY §5 (запрет
socket/urllib/http/subprocess/threading/pickle/eval; разрешены
json/os/tempfile/hashlib) согласован с моделью: реализация
достижима stdlib'ом (все примитивы — os/tempfile/hashlib/json —
присутствуют в прецеденте H2). **CONFIRMED** (проектируемость).

## 3. ГЛУБОКИЙ АУДИТ DURABILITY — ШЕСТИФАЗНАЯ ЦЕПЬ (этап 3 ТЗ аудита)

Последовательность: **PJ → EJ → AJ → METADATA → WITNESS_PREPARE →
ACK_COMMIT** (H76-DV-1 rev. C; STORAGE §3.3). Для каждой фазы ниже:
что записывается / владелец / успех / отказ / потери / артефакты /
восстановимость / исход.

Последовательностная диаграмма (Mermaid; уровень durability):

```mermaid
sequenceDiagram
    participant CP as Consistency Point
    participant ST as Storage (domain M)
    participant W as Witness (domain W, mode F)
    CP->>ST: 1. PJ segment (write-once, fsync)
    CP->>ST: 2. EJ segment (single, source order, fsync)
    CP->>ST: 3. AJ segment (fsync)
    CP->>ST: 4. METADATA meta-G (manifest, fsync)
    CP->>W: VERIFY-1 (over written files; zero writes)
    CP->>W: 5. WITNESS_PREPARE witness-G (fsync file+dir, domain W)
    CP->>ST: VERIFY-2 (witness stamp+chain; zero writes)
    CP->>ST: 6. ACK_COMMIT ack-G (ONLY confirmation point)
    Note over ST: crash before phase 6 = unconfirmed tail (Case A/E provable fallback in mode F / H76-B-31 in mode N)
    Note over W: crash after phase 5 before 6 = Case B → RECOVERY_BLOCKED (H76-B-31), ack loss never masked
```

### 3.1 Фаза 1 — PJ-сегмент

* **Записывается:** verbatim-сегмент PJ (все новые записи
  POSITION_JOURNAL: transition/observation/diagnostic; огибающая §3.2
  STORAGE: flush_phase="PJ", journal_local_generation, flush_generation
  G, диапазон record_index, first/last_record_sha256, segment_digest,
  prev_segment_digest, штамп content_sha256).
* **Владелец:** данные — H7.3.1 (VPM); артефакт — H7.6 storage.
* **Успех:** файл полный под целевым именем; fsync файла завершён
  (+ dir-fsync — дополнение H7.6).
* **Отказ в фазе:** файл либо отсутствует, либо полный (атомарность
  rename); возможен orphan .tmp (не читается, в отчёт discovery).
* **Потери при краше:** сегмент — часть НЕПОДТВЕРЖДЁННОГО хвоста:
  НИКОГДА не загружается в логическую историю.
* **Восстановимость:** ДМ = предыдущий ack; судьба хвоста — закрытая
  таблица D-C: режим F + witness-цепочка цела до G−1 + witness G
  отсутствует → Case A/E → доказуемый fallback (RECOVERY_COMPLETE);
  иначе RECOVERY_BLOCKED (H76-B-31).
* **Особый инвариант:** «PJ transition durable, EJ fill_applied не
  durable» (A3) — легальная форма ХВОСТА (не подтверждается никогда);
  «EJ durable без PJ» (A4) — структурно недостижима (фаза 2 после
  фазы 1); наблюдение A4 в «подтверждённой» истории → H76-B-22 →
  BLOCKED. Проверено: противоречия с `_execute_apply()` нет —
  порядок фаз зеркалит фактический порядок операций.
* **Исход:** однозначен (fallback при доказательстве / BLOCKED).

### 3.2 Фаза 2 — EJ-сегмент (ЕДИНЫЙ, исходный порядок)

* **Записывается:** один сегмент EJ со ВСЕМИ новыми записями EJ в
  РОВНО исходном порядке record_index — включая fill_applied вперемешку
  с order_created/fill_created/reset_cancelled; БЕЗ фильтрации по
  kind (классификация prefix/suffix Correction A удалена — CB-1).
* **Обоснование корректности (независимо перепроверено):** исходный
  порядок — собственный контракт журнала (all_records/verify_continuity
  0..n−1); любая storage-схема, дающая перестановку (пример ТЗ §2.2:
  1,2,4,5,7,3,6), нарушала бы verify_continuity и EXG-3-парность.
  Конкатенация сегментов в порядке поколений воспроизводит РОВНО
  исходную последовательность — несколько Fill на цикл (штатные режимы
  batch_post_pass/interleaved, проверено) покрываются без перестановок.
* **Отказ/потери/исход:** как §3.1 (хвост целиком; Case-классификация);
  форма «EJ fill_applied durable, PJ transition не durable» —
  недостижима.
* **Связь с фазой 1:** verify-гейт (H76-DV-12, VERIFY-1) проверяет
  EXG-3 В ОБЕ СТОРОНЫ поверх ЗАПИСАННЫХ файлов: каждый fill_applied
  подтверждённого диапазона имеет identity-равный PJ-переход; каждый
  PJ FILL-переход — fill_created. Отказ → ack НЕ пишется.
* **Исход:** однозначен.

### 3.3 Фаза 3 — AJ-сегмент

* **Записывается:** verbatim-сегмент AuditJournal (chain-записи с
  audit_index/prev_audit_sha256/audit_sha256/run_identity).
* **Инварианты:** AJ никогда не обгоняет EJ (audit-слой EXECUTION
  отражает записи EJ); AJ НЕ реконструируется из EJ (многослойность,
  собственная chain-identity, реестры — JOURNAL §2.3) — потеря
  подтверждённого AJ-сегмента → H76-B-07/23 → BLOCKED (fallback
  запрещён: fabrication маскировал бы потерю).
* **Отказ/потери:** хвост {PJ,EJ,AJ} — неподтверждён; «AJ-догонка мимо
  ack» запрещена; легальная догонка живого процесса — только
  re-delivery координатора (дедуп Ledger) ПОСЛЕ подтверждения цикла.
* **Исход:** однозначен (17-а-путь или BLOCKED).

### 3.4 Фаза 4 — METADATA (манифест, ВСЕГДА)

* **Записывается:** meta-<G>.json — cumulative-манифест ВСЕХ
  подтверждённых сегментов всех журналов; config_identity; slot
  identities (ЕДИНСТВЕННЫЕ первичные данные metadata — невосстановимы
  из журналов); resume-якоря; checkpoint/snapshot refs; цепочка
  prev_metadata_sha256; штамп. НЕ содержит ссылок на witness/ack
  (материальная гарантия ацикличности).
* **Статус:** манифест, НЕ точка подтверждения (H76-DV-9): metadata G
  без ack G — часть неподтверждённого хвоста (DC-1/DC-5/DC-8).
* **Отказ/потери:** metadata подтверждена затем удалена (DC-9) / ack
  есть, metadata нет (DC-10) → H76-B-32 → BLOCKED (существование ack
  доказано ПОЛОЖИТЕЛЬНО связкой metadata_content_sha256).
* **Восстановимость:** производные якоря перепроверяются replay'ем;
  расхождение → H76-B-18 BLOCKED; slot identities без metadata →
  честная деградация (функциональное продолжение блокировано,
  RECOVERY_COMPLETE_WITH_DEGRADATION — внутренний подстатус отчёта).
* **Исход:** однозначен.

### 3.5 Фаза 5 — WITNESS_PREPARE (режим F, ВСЕГДА в режиме F)

* **Записывается:** witness-<G>.json ВО ВТОРОМ месте хранения — вне
  корня И в независимом домене отказа (H76-DV-14): {record_type
  PREPARE, flush_generation G, metadata_content_sha256,
  confirmed_boundary, prev_witness_sha256, штамп}. Атомарная запись,
  fsync ФАЙЛА И КАТАЛОГА witness-домена (per-domain — rev. D).
* **Ключевая семантика (независимо воспроизведена):** witness —
  запись-ПРЕДШЕСТВЕННИК подтверждения, НЕ подтверждение. Импликация
  протокола: ACK(G) ⇒ WP(G) (ack пишется только после VERIFY-2).
  Контрапозиция: ¬WP(G) ⇒ ¬ACK(G) — при верифицированной целой
  witness-цепочке до G−1 отсутствие witness G ДОКАЗУЕТ never-acked
  (Case A/E) — единственный локально доказуемый fallback. Witness G
  при отсутствии ack G → Case B → RECOVERY_BLOCKED (H76-B-31):
  «краш до ACK_COMMIT» неотличим от «ACK записан и утрачен» —
  автоматический fallback ЗАПРЕЩЁН; утрата ack после commit НЕ
  маскируется (анти-блокер C-1).
* **Ацикличность связок:** направление сегменты → metadata → witness →
  ack; witness НЕ содержит ack-ссылки (пишется раньше; формат §5.4
  поля не имеет) — циклическая зависимость witness↔ack отсутствует
  ПО ПОСТРОЕНИЮ (проверено по форматам JOURNAL §5.1/5.3/5.4/5.5).
* **Неопределённый результат записи:** цикл прерван ДО ack; при
  рестарте классификация по фактическим артефактам (отсутствует →
  Case A/E; присутствует → Case B).
* **Отказ witness-домена целиком:** H76-B-37 (доменная недоступность
  НЕ смешивается с Case B и с повреждением цепочки — rev. E;
  гейт H76-C-16 отбирает недоступность ДО содержательных проверок).
* **Исход:** однозначен.

### 3.6 Фаза 6 — ACK_COMMIT (единственная точка подтверждения)

* **Записывается:** ack-<G>.json: {ack_index=G, flush_generation G,
  metadata_content_sha256, witness_content_sha256 (режим F; режим N —
  закрытый сентинел "MODE_N_NO_WITNESS"), confirmed_boundary,
  prev_ack_sha256, штамп}. Пишется ТОЛЬКО после VERIFY-1 (сегменты+
  metadata поверх записанных файлов) и VERIFY-2 (witness) —
  двухстадийный verify-then-commit H76-DV-12.
* **Семантика:** цикл G подтверждён ⟺ ack-запись G целая (штамп;
  prev-цепочка от GENESIS без разрывов; связки metadata+witness
  разрешаются; witness-цепочка верифицирована). Форма «ack без
  witness» в режиме F структурно недостижима; наблюдение → Case C →
  H76-B-32. Секвенционное правило: следующий цикл не начинается до
  завершения ACK_COMMIT предыдущего.
* **Отказ/утрата после записи:** удаление последнего ack — локально
  необнаружимо (теорема неразличимости), НО witness G остаётся живым →
  Case B → BLOCKED: маскировка требует СОГЛАСОВАННОГО удаления ack И
  witness в обоих доменах — вне границы v1, честно задокументировано.
  Удаление НЕ-последнего ack — разрыв цепочки → H76-B-33.
* **Потери при краше в фазах 1–5:** хвост; в фазе 6 (после rename,
  до dir-fsync) — единственное техническое окно «ack записан, но
  возможно не долговечен без dir-fsync» — покрывается дополнением
  H7.6 (dir-fsync) и crash-тестами R2/R8 (независимое наблюдение
  настоящего аудита — см. §2.14).
* **Исход:** однозначен.

### 3.7 Сводка окон отказа (последствия по фазам)

| Краш между | Хвост | Режим F исход | Режим N исход |
|---|---|---|---|
| 1→2 | {PJ} | Case A/E fallback / BLOCKED | BLOCKED (B-31) |
| 2→3 | {PJ,EJ} | как выше | как выше |
| 3→4 | {PJ,EJ,AJ} | как выше | как выше |
| 4→5 | {…,META} | Case A/E (DC-1/DC-5) | BLOCKED (B-31) |
| 5→6 | {…,META,WP} | **Case B → BLOCKED (B-31)** | n/a (нет witness) |
| после 6 | — | ПОДТВЕРЖДЕНО (Case D) | ПОДТВЕРЖДЕНО |

Ни одно окно не даёт неоднозначного исхода; ни одно не допускает
оптимистичного предположения о потерянных файлах. Проверено
сопоставлением с сериями A1–A10/W1–W9/X1–X12 — расхождений нет.

## 4. RESET_CLEARING — НЕЗАВИСИМАЯ ПРОВЕРКА (§6.2 ТЗ аудита)

1. **RESET_CLEARING — НЕ обычный Fill:** синтетический decision-ключ
   (§2.9) не имеет signal/verdict/price якорей; таблица 8.1 явно
   относит RESET_CLEARING к RESET-классу с обязательным
   свидетельством `reset_cancelled` (ЕСЛИ предусмотрен фактическим
   сценарием) и наблюдением с position_cleared-дискриминатором.
   Требование fill_created/fill_applied к RESET_CLEARing НЕ
   предъявляется (гейт H76-C-5b) — ложных отказов нет (гейт C-5c для
   диагностических переходов). CONFIRMED.
2. **RESET не может задним числом подтверждать Fill предыдущей
   эпохи:** смежность эпох +1 enforced (EPOCH_MISMATCH); DC-2(а) —
   ключи старой эпохи структурно недостижимы (N-14); post-reset
   watermark applied=None, confirmed="OPEN" — неретроактивность
   проверяется гейтом H76-C-5b; повторный notice той же эпохи —
   no-op (DC-2(б)); две observation одной эпохи с разными якорями →
   CONFLICTING_RESET (R6). CONFIRMED.
3. **RESET при незавершённом Fill:** движок приостанавливает RESET
   fail-closed ДО записи сводки и ДО vpm.on_reset (проверено кодом,
   §2.7) → подвешенная форма `order_cancelled(RESET)` без
   reset_cancelled/observation — легальная ТОЛЬКО в согласованном
   E4-состоянии; изолированно → RecoverySession/EXG-5 классификация.
   CONFIRMED.
4. **RESET-матрица R1–R7:** каждая строка разрешима однозначно;
   непоказуемые комбинации (observation position_cleared=true без
   RESET_CLEARING — 13-в; RESET_CLEARING без reset_cancelled — 13-г)
   «невозможны по построению» (единый CP-снимок + verify-гейт) и при
   наблюдении → H76-B-21 BLOCKED без fabricate. CONFIRMED.

## 5. WITNESS И НЕЗАВИСИМЫЕ ДОМЕНЫ ОТКАЗА — НЕЗАВИСИМАЯ ПРОВЕРКА
(этап 4 ТЗ аудита; 10 обязательных пунктов §7 ТЗ)

| # | Требование ТЗ аудита | Реализация Stage 0 | Статус |
|---|---|---|---|
| 1 | Две директории одного диска НЕ независимы | Вариант A §3.10 — НЕ режим F, отказ конфигурации (H76-B-36); CD-1 | CONFIRMED |
| 2 | Разные разделы одного диска НЕ независимы | Вариант B §3.10 — НЕ режим F | CONFIRMED |
| 3 | Внешне разные пути НЕ доказывают независимость | «путь каталога НЕ используется как доказательство» — STORAGE §3.10, SECURITY §4, П10 | CONFIRMED |
| 4 | Отдельный носитель / удалённое хранилище — разные домены | Вариант C — канонический режим F; вариант D — допустимый; вариант E — режим R, вне v1 | CONFIRMED |
| 5 | Нет автоматического объявления независимости | авто-детект физических дисков НЕ выполняется; только владельческая аттестация + целостность witness_config | CONFIRMED |
| 6 | Неизвестный/совпадающий domain ID → fail-closed | гейт H76-C-16: failure_domain_main ≠ failure_domain_witness, аттестация обязательна; иначе отказ конфигурации/RECOVERY_BLOCKED (H76-B-36) | CONFIRMED |
| 7 | Отсутствие witness-домена → НЕ успешная инициализация | H76-B-37 (недоступность); H76-B-34 (пусто+пусто); инициализация — только владельческая init_storage | CONFIRMED |
| 8 | Потеря primary+witness одновременно — честное ограничение | X3/X5 — RECOVERY_BLOCKED; «даже режим F не защищает от потери ОБОИХ доменов» — STORAGE §3.8 п.4, R-H76-19 | CONFIRMED |
| 9 | Удаление последней witness-записи + одновременное удаление ACK — в модели угроз | SECURITY §4: «маскировка требует СОГЛАСОВАННОГО удаления ack И witness в ОБОИХ местах — вне границы v1»; R-H76-14; режим R — будущее решение | CONFIRMED (граница честно задокументирована) |
| 10 | Mode N vs Mode F — однозначно различающиеся гарантии | таблица STORAGE §3.8 п.6: инициализационное свидетельство, доказуемость fallback, зависимость восстановления от witness, аттестация доменов | CONFIRMED |

**Error taxonomy (коды B-31/32/33/36/37)** — независимая grep-проверка
всех упоминаний по 14 документам (строки/вхождения пересчитаны):
единая классификация rev. E соблюдена в ВСЕХ действующих положениях:
B-31 — ТОЛЬКО Case B + строгая семантика режима N; B-32 — ТОЛЬКО
Case C (доказанная потеря подтверждённого объекта); B-33 — ТОЛЬКО
повреждение/разрыв/ветвление цепочек ПРИ ДОСТУПНОМ хранилище; B-36 —
ТОЛЬКО неаттестованная/совпадающая независимость доменов; B-37 —
ТОЛЬКО недоступность домена ЦЕЛИКОМ. Остаточные вхождения вида
«B-31/32/33» — легитимные перечисления по строкам D-C либо
исторические описания дефектов (changelog) — противоречий нет.
Объединение кодов НЕ предлагается: разведение доменной недоступности
(B-37), повреждения цепочки (B-33) и Case B (B-31) — содержательно
необходимо (разные исходы: B-37 требует восстановления домена,
B-33 — восстановления цепочки из копии, B-31 — владельческого разбора
хвоста).

## 6. BOOTSTRAP И RECOVERY — НЕЗАВИСИМАЯ ПРОВЕРКА (этап 5 ТЗ аудита)

1. **INITIALIZE_NEW / RECOVER_EXISTING** — обязательный intent
   владельца при STARTUP (отсутствие → отказ); H7.6 никогда не
   выбирает автоматически. CONFIRMED (STATE_MACHINE §2.1;
   RECOVERY_PROTOCOL §2 п.1).
2. **Пустое хранилище НЕ принимается за новое:** RECOVER_EXISTING +
   пустой корень + witness-цепочка → H76-B-35 (стёрто — доказано
   независимым следом witness-000000); пустой корень + пустой witness
   → H76-B-34 (история неизвестна); RECOVERED_EMPTY — ТОЛЬКО явная
   владельческая init_storage (отказ при ЛЮБЫХ артефактах на пути).
   Локальная неразличимость «первое создание / полное удаление /
   потеря всего» — теорема §4.3 AUDIT_REPORT, воспроизведена
   независимо: корректна. CONFIRMED.
3. **Техническое доказательство vs owner attestation:** witness-000000
   (режим F) — верифицируемое техническое свидетельство ФАКТА
   инициализации; аттестация независимости доменов —
   владельческая ДЕКЛАРАЦИЯ с документированными ограничениями
   (не техническое доказательство) — различение проведено явно и
   последовательно. CONFIRMED.
4. **Нет автоматического fallback при недоказуемой истории:**
   fallback ТОЛЬКО Case A/E (доказательство по порядку записи:
   ACK(G)⇒WP(G), witness-цепочка write-once); Case B/C/F → BLOCKED.
   Доказательства П1–П4 (AUDIT_REPORT §4.8) воспроизведены —
   логика корректна. CONFIRMED.
5. **RECOVERY_BLOCKED:** терминален для запуска; BLOCKED→COMPLETE
   запрещён; повторная попытка — только владелец → STARTUP с нуля
   (полный проход гейтов); владельческое усечение хвоста — явная
   операция с инцидентом. CONFIRMED.
6. **Восстановление после каждого crash window:** покрыто 19+10+9+12
   сценариями Stage 0 и 32 строками независимой матрицы
   (28 core: C-01…C-28 + 4 supplemental: C-29…C-32 — документ 5,
   единая формулировка Correction H-1)
   — расхождений исходов нет. CONFIRMED.
7. **Сохранение предыдущих подтверждённых поколений:** журналы
   никогда не усечены; откат границы — только доказуемый fallback
   хвоста; середина подтверждённой истории усечению не подлежит.
   CONFIRMED.
8. **Неполное/повреждённое/противоречивое состояние:** каждый класс —
   код H76-B-* + BLOCKED; никакой авто-починки (H76-DV-6); §11
   AUDIT_REPORT перечисляет 9 неразрешимых окон — все требуют
   владельческого разбора, ни одно не разрешается «тихо». CONFIRMED.
9. **RECOVER_EXISTING никогда не превращается в INITIALIZE_NEW:**
   единственный путь к пустому хранилищу — явный intent +
   init_storage на полностью пустых путях; автоматическая
   переинициализация запрещена (запрет продублирован в 6 документах).
   CONFIRMED.
10. **Новая цепочка поверх неизвестной истории невозможна:** пустое
    хранилище при RECOVER_EXISTING → BLOCKED; init_storage на пути с
    артефактами → отказ; witness-записи циклов при пустом корне →
    H76-B-35. CONFIRMED.

## 7. ГРАНИЦЫ СУЩЕСТВУЮЩЕЙ АРХИТЕКТУРЫ (этап 8 ТЗ аудита;
12 обязательных границ §11 ТЗ)

| # | Граница | Подтверждение | Статус |
|---|---|---|---|
| 1 | H7.6 не меняет execution semantics H7.5 | белый список API (SECURITY §6); H7.6 — внешний слой; инжекция только через restore (OD-H76-1) | CONFIRMED |
| 2 | H7.6 не выбирает ExecutionPrice | цена фиксируется движком ДО confirm_fill_applied; H7.6 хранит verbatim | CONFIRMED |
| 3 | H7.6 не меняет identity formulas | H76-DV-7; SCHEMA §4.4; formulas вне юрисдикции H7.6 | CONFIRMED |
| 4 | H7.6 не меняет source record ordering | H76-DV-1/3; сквозной порядок EJ = record_index-конкатенация | CONFIRMED |
| 5 | Audit Ledger не становится торговым источником | AJ — audit-слой; восстановление ledger только из AJ; EXG-связки не меняются | CONFIRMED |
| 6 | H7.6 не создаёт live-order API | запреты SECURITY §1/§9; нет runtime entry points | CONFIRMED |
| 7 | H7.6 не добавляет брокерскую интеграцию | сеть отсутствует по построению (AST-гейты; grep пуст) | CONFIRMED |
| 8 | H7.6 не меняет Risk Gate | risk_gate не входит в зависимости H7.6 | CONFIRMED |
| 9 | H7.6 не меняет VPM state machine | вызовы только vpm.recover/state_snapshot/re-registration (OD-H76-2); приватные мутации запрещены | CONFIRMED |
| 10 | H7.6 не подменяет H5 orchestration | runtime_orchestration вне зависимостей; H7.6 — обёртка данных | CONFIRMED |
| 11 | in-memory watermark не считается долговечным | H76-DV-5; EI-T1b=A; watermark пересоздаётся (watermark −1) + полный replay | CONFIRMED |
| 12 | upstream journals не объявляются persistent | JOURNAL §7; R-H76-3; честно вне v1 | CONFIRMED |

## 8. ДОКУМЕНТАЛЬНАЯ СОГЛАСОВАННОСТЬ (этап 10 ТЗ аудита)

* **Единые термины/состояния/коды/порядок flush/ACK/witness/bootstrap:**
  перекрёстная проверка ключевых таблиц (STORAGE §3.3 ↔ CRASH §0 ↔
  JOURNAL §5.3-5.4 ↔ STATE_MACHINE §4 ↔ FAILURE §1 ↔ ROADMAP R4):
  шестифазный порядок, связка witness_content_sha256, Case A–F,
  DC-1…DC-16, гейты H76-C-4b…C-16, коды B-01…B-37 — идентичны во всех
  документах. Противоречивых формулировок не найдено; старые
  формулировки (prefix/suffix; ACK→WITNESS; «вне корня достаточно»;
  обобщённый B-31) присутствуют ТОЛЬКО в исторических разделах с
  явными пометками «ОТКЛОНЕНА/заменена».
* **Арифметика итогового отчёта** (обязательный пункт §13 ТЗ аудита):
  пересчитана независимо на c696a28 — §2 таблица: 14 строк,
  значения колонки «Строк» = фактические wc -l (1228/1371/324/345/
  610/620/185/214/224/469/373/433/1536 + манифест 109→117); §3/§13:
  4 modified + 1 added == фактический diff 8eb63cd..8e81680;
  §6: 371 строка/456 вхождений кодов B-31/32/33/36/37 (grep -c/-o);
  состав пакета: 15 файлов. Несоответствий НЕТ.
* **Ссылки на несуществующие файлы/разделы:** не обнаружены;
  ссылки на OD-1…OD-16 (H7.4/H7.5 интеграция) корректно отделены от
  OD-H76-* — путаницы нет.
* **Неверных утверждений о гарантиях** (т.е. заявлений сильнее
  доказанного) не найдено: zero-loss, транзакционность источников,
  exactly-once, доказательство «ack никогда не существовал», защита
  от согласованного злоумышленника и потери обоих доменов — ВЕЗДЕ
  явно НЕ заявляются (разделы «ЧТО МАТРИЦА НЕ ЗАЯВЛЯЕТ», §8
  AUDIT_REPORT, §13).

## 9. НОВЫЕ НАБЛЮДЕНИЯ НЕЗАВИСИМОГО АУДИТА (не противоречия)

1. **IA-N1 (dir-fsync):** H2 write_document_once не делает fsync
   каталога (проверено кодом); Stage 0 честно выносит dir-fsync в
   «дополнение H7.6». Следствие: ДОЛГОВЕЧНОСТЬ ack/witness — прямая
   функция корректности будущей обёртки; должно стать обязательным
   acceptance-условием R2 (per-domain fsync тесты уже запланированы).
   Влияние на ратификацию: нет (требование задокументировано), но
   владелец должен осознавать зависимость (BL-5).
2. **IA-N2 (возобновление нумерации поколений после Case B):** после
   владельческого усечения хвоста Case B witness-запись G остаётся
   (write-once), ack-цепочка — на G−1. Следующий цикл обязан либо
   повторить поколение G (риск дубля witness-поколения → H76-B-33),
   либо перейти к G+1 (пропуск G в ack/metadata-цепочках — требует
   явного правила в discovery). Stage 0 корректно ОТКРЫВАЕТ этот
   вопрос (OD-H76-10: «формализация возобновления ack-цепочки»), но
   не уточняет механику нумерации — вынесено как ND-1 (документ 3).
3. **IA-N3 (экономика Case B и кеденс):** частота Case B-состояний
   прямо пропорциональна кеденсу flush (каждый цикл = окно
   WITNESS_PREPARE→ACK_COMMIT). Выбор OD-H76-4 должен учитывать
   операционную нагрузку владельца (R-H76-13/17) — вынесено как
   ND-2.
4. **IA-N4 (сентинел Mode N):** в режиме N ack несёт закрытый
   сентинел "MODE_N_NO_WITNESS"; discovery обязан верифицировать его
   РОВНО как сентинел (hex64 в режиме N — конфигурационный конфликт).
   Формально следует из SCHEMA §1/§2 + witness_mode write-once;
   рекомендуется зафиксировать как явный негативный тест R6.
   Противоречия нет.
5. **IA-N5 (R-H76-16 порядок строк):** строка R-H76-16 реестра рисков
   расположена после R-H76-21 — косметика, зафиксирована
   финальным аудитом как вне мандата; семантики не затрагивает.
6. **IA-N6 (целевая production OS/filesystem — Correction H-4):**
   Stage 0 фиксирует допущение «локальная POSIX-подобная ФС»
   (STORAGE §4), но целевая production платформа НЕ названа;
   проект развивается в Windows-среде разработки. POSIX-семантики
   (fsync файла, fsync каталога, атомарный rename) НЕ переносятся
   на Windows без платформенных доказательств — и Windows не может
   быть объявлена неподдерживаемой без доказательств тоже.
   Вынесено как ОТКРЫТЫЙ вопрос владельцу ND-4 (документ 3 §12);
   обязательные platform-prerequisites — документ 8 §4a; до ответа
   универсальные durability-гарантии НЕ заявляются. Вопрос НЕ
   решается аудитором.

## 10. ЗАКЛЮЧЕНИЕ НЕЗАВИСИМОГО АУДИТА

Архитектура H7.6 Stage 0 (ревизия Correction E + FA + Correction G):
(а) внутренне согласована; (б) совместима со всеми проверенными
первичными контрактами (0 противоречий из 30 проверенных утверждений);
(в) все crash/disaster-исходы однозначны и fail-closed; (г) открытые
решения точно перечислены и не маскируются; (д) границы защиты
задокументированы честно (PI-2 NOT COVERED, H5 NOT PROVEN, loss of
both domains, согласованный злоумышленник, Mode N ограничения).
Блокеры перехода к реализации — исключительно открытые решения
OD-H76-* и новые вопросы досье (ND-1/ND-2/ND-3; ND-4 — целевая
production OS/filesystem). Вердикт досье:
**READY_FOR_OWNER_RATIFICATION_WITH_BLOCKERS** (обоснование —
EXECUTIVE_SUMMARY §0).

---

## CORRECTION H — CHANGELOG (2026-12-09)

* **H-1:** счётчик независимой crash-матрицы в §6 п.6 синхронизирован
  с фактическим составом документа 5: **32 строки = 28 core
  (C-01…C-28) + 4 supplemental (C-29…C-32)**; прежняя формулировка
  «28 строками» заменена.
* **H-3:** подтверждено, что настоящим документом ND-1 нигде не
  поднимается до обязательного решения (§9 IA-N2 описывает дилемму
  двух путей, не предписывая ни один как инвариант).
* **H-4:** добавлено наблюдение IA-N6 — целевая production
  OS/filesystem не названа; POSIX-допущения не переносимы на Windows
  без доказательств; открытый вопрос владельцу ND-4; §10 дополнен.
* Статусные оценки (CONFIRMED и т.п.) и вердикт не менялись.
