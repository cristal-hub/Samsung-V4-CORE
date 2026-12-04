# SAMSUNG V4 — STAGE H.7.4 (PHASE 1.3: NUMERICAL EXAMPLES & DOCUMENT CONSISTENCY CORRECTION)
# ARCHITECTURE_H7_4 — AUDIT & ACCOUNTING LEDGER: НАЗНАЧЕНИЕ, ГРАНИЦЫ, ИНВАРИАНТЫ

**Дата:** 2026-12-04. ARCHITECTURE ONLY / DOCUMENTATION ONLY —
реализация кода на этой фазе ЗАПРЕЩЕНА.
**PHASE 1.2:** документ согласован с корректировками PHASE 1.2 —
№1 (граница правила P-ID — §6 переписан: три понятия identity,
уточнённая формулировка гарантии детерминизма) и №2 (event_time:
точная семантика относительно source identity — §6). Корректировки
PHASE 1.1 (№1 семантика времени/P-ID — §6; №2 сводки v1 — §1 п.5,
OD-13=B; №3 H.6 DecisionJournal — §4; №4 LEDGER-операции — §5 AL-9,
§8) сохранены.
**PHASE 1.3:** изменения контрактов и инвариантов НЕТ; документ
пересогласован с исправленным числовым примером AUDIT_RECORD_MODEL
§10 (position_id — РОВНО по формуле PD-1 [ФАКТ
virtual_position/canonical.py]; run_identity — ПОЛНЫЙ объект AL-1
из 13 полей; source записи журнала — закрытый словарь
JOURNAL_SOURCES). Корректировки PHASE 1.1/1.2 сохранены.
**База:** текущий базлайн репозитория PHASE 1.3 —
`a470c5f09a501c7378cb253370fc7b9cc3a9390f` (main; = пакет PHASE 1.2
интегрирован владельцем). ПРЕДЫДУЩИЙ базлайн документации H7.4
PHASE 1.2 — `48a3da1eed4f80b19c947af133b391de6f53b076` (НЕ текущий
HEAD). ПРЕДЫДУЩИЙ базлайн документации H7.4 PHASE 1 —
`1af7d383c5fd1c0409d4e93ef463a38ee505ef94` (НЕ текущий HEAD).
Дерево КОДА идентично `9659dec…` — diff 9659dec..a470c5f0 содержит
ТОЛЬКО каталог SAMSUNG_V4_STAGE_H7_4/ (проверено git diff).
[ФАКТ] источник-поведение инспектировано по коду базы a470c5f0 (дерево кода идентично 9659dec/48a3da1 — изменения кода между базлайнами отсутствуют).
**Источники [ФАКТ]:** DC-9 AuditRecord (H.6.2 `DATA_CONTRACTS.md` §11);
N-10 (H.6.2 README §3 + DOWNSTREAM_ARCHITECTURE §4.6); N-16–N-23;
PD-13/PD-17/PD-19/PD-20 [RESOLVED H.7.3]; V-9=B/V-12=A [ПРИНЯТО
H.6.2.1]; граница H.7.3→H.7.4 (DOWNSTREAM_INTEGRATION §3 H.7.3;
AUDIT_AND_EVENT_MODEL §5–§7).

---

## 1. Назначение H.7.4

Audit & Accounting Ledger (H.7.4) — ЕДИНСТВЕННЫЙ владелец глобального
аудита системы Samsung V4:

1. **append-only регистрация** фактов всех функциональных слоёв в
   единой глобальной audit-chain (DC-9);
2. **целостность записей** — tamper-evident hash-chain + пересчёт
   layer-хешей при наблюдении;
3. **проверяемая связь событий слоёв** — сквозные якоря
   (decision_sha256/event_id/stream_epoch/runtime_instance_id) +
   verbatim payload слоя + глобальный порядок (audit_index);
4. **сверка digest** слой-журналов через публичные digest()/digest_for()
   [ФАКТ] — расхождение = аудит-инцидент;
5. **сводки учёта** — производные READ-ONLY агрегаты ТОЛЬКО по
   записанным событиям (N-10: «ничего не вычисляет торгово»);
   v1 — РОВНО `audit_summary()` (OD-13=B, корректировка PHASE 1.1
   №2; position/accounting-сводки — deferred scope, DOWNSTREAM §3).

Ledger НЕ является источником решений, не выполняет торговых
вычислений «для прибыли», ничего не пишет в другие слои, не меняет
принятые стадии [ФАКТ N-10 §4.6].

## 2. Позиция в конвейере

```
H.3 → H.5 → H.6 → H.7.0 Reader ── DC-1..DC-4 ──▶ H.7.1 Interpreter ── DC-5 ──▶
H.7.2.5 Risk Gate ── DC-6 ──▶ H.7.3.1 VPM ── DC-7 ──▶ (H.7.5 — будущее, DC-8)
                        │
                        ▼ glue доставляет layer-записи (verbatim)
              ┌──────────────────────────────┐
              │  H.7.4 AUDIT LEDGER          │
              │  DC-9 AuditRecord chain      │
              │  reconcile digest сверка     │
              └──────────────────────────────┘
                        ▼ чтение (владелец; H.7.6 экспорт — будущее)
```

* Направление зависимостей — строго вниз (N-11): audit_ledger ← H.2
  validators; НИКАКИХ обратных импортов; слой-пакеты не знают о
  Ledger [ФАКТ DOWNSTREAM_INTEGRATION §3.3 H.7.3: «VPM … не знает о
  Ledger»].
* v1-независимость (N-18 [ФАКТ]): Ledger зависит только от журналов;
  реализуем параллельно/после H.7.3.1 без изменений слоёв.

## 3. Компонентный состав (blueprint)

| Компонент | Ответственность | Документ |
|---|---|---|
| AuditRecord (DC-9) | единый аудит-конверт: 14 полей, verbatim payload, chain-связка | AUDIT_RECORD_MODEL |
| AuditJournal | собственный append-only журнал Ledger'а (зеркало принятых журналов) | DATA_CONTRACTS §4 |
| AuditLedger | ингест observe/observe_many (валидация → дедуп → chain), reconcile, verify_chain, checkpoint, recover | PUBLIC_API §3 |
| reconcile | сверка digest/полноты слой-журналов; инциденты | HASH_CHAIN §6 |
| RunIdentity | идентичность прогона (public RunSpec поля) | DATA_CONTRACTS §3 |
| закрытые словари | AUDIT_LAYERS, LEDGER_RECORD_KINDS, RECONCILIATION_STATUSES, CHAIN_VIOLATION_REASONS, AUDIT_INTEGRITY_VIOLATION_REASONS | DATA_CONTRACTS §8 |

## 4. Границы ответственности слоёв (фиксация)

| Слой | Владеет | Ledger делает |
|---|---|---|
| H.6 | DecisionJournal, decision_sha256 | digest-only сверка КАК ВНЕШНИЙ ИСТОЧНИК (OD-10; НЕ слой AUDIT_LAYERS — записи в chain НЕ входят; source_id="DECISION_JOURNAL" — HASH_CHAIN §6.2) |
| H.7.0 | ReaderJournal: записи DC-1..DC-4, record_sha256, digest()/digest_for() | ингест записей слоя DECISION_STREAM (ПОЛНОЦЕННЫЙ слой AUDIT_LAYERS); digest-сверка |
| H.7.1 | SignalJournal: DC-5 SignalRecord, signal_sha256 | ингест записей; digest-сверка |
| H.7.2.5 | RiskJournal: DC-6 RiskVerdict, verdict_sha256 | ингест записей; digest-сверка |
| H.7.3.1 | PositionJournal: DC-7 transitions (+ advance_confirmation H7.3.1), transition_sha256, record_sha256, digest()/digest_for(rid) | ингест записей; digest-сверка [ФАКТ DC-9 «для сверки»] |
| H.7.4 | audit-chain (DC-9), AuditJournal, reconciliation-инциденты | — (единственный писатель) |
| H.7.5 (будущее) | EXECUTION layer (DC-8) | резерв слоя; fail-closed до приёмки |
| H.7.6 (будущее) | персистентность/экспорт | поставщик write-once экспорта через публичные API |

## 5. Обязательные архитектурные инварианты (задание §4 → AL-серия)

| ID | Инвариант | Закреплено |
|---|---|---|
| AL-1 | Ledger — единственный владелец и писатель глобальной audit-chain | DC-9 [ФАКТ]; PUBLIC_API §5.3; FAILURE AL-TF-11 |
| AL-2 | VPM (и любой слой) НЕ пишет глобальную audit-chain | PD-19 [ФАКТ AUDIT_AND_EVENT_MODEL §6]; DOWNSTREAM §1 |
| AL-3 | Ledger читает PositionJournal ТОЛЬКО через публичные API (all_records/digest/digest_for/count) | PUBLIC_API §4; S-12-зеркало |
| AL-4 | H.7.3 не изменяется ради Ledger | DOWNSTREAM §6/§7 |
| AL-5 | принятые H2/H3/H5/H6/H7.0/H.7.1/H.7.2.5 не изменяются | IMPLEMENTATION_ROADMAP §6; CHANGE_REPORT §3 |
| AL-6 | отсутствие данных НЕ подменяется нулём/фиктивным значением (None-семантика) | AUDIT_RECORD_MODEL §5/§9; FAILURE AL-TF-05 |
| AL-7 | неоднозначность целостности → fail-closed | HASH_CHAIN §4/§6.3; PUBLIC_API §7 |
| AL-8 | исторические записи не переписываются и не удаляются | DC-9 [ФАКТ]; HASH_CHAIN §5; IDEMPOTENCY §3 №8 |
| AL-9 | повторная обработка не создаёт дубликатов аудита: слой-записи — дедуп (layer, record_sha256 hex64), LEDGER-операции — отдельный реестр по ledger_operation_id | IDEMPOTENCY §1.1/§1.2/§2; OD-4/OD-15 |
| AL-10 | никаких брокерских подключений/реальных ордеров/реальных денег; только stdlib; no I/O/сеть/время/случайность в ядре | N-9/N-12/N-20; PUBLIC_API §5; FAILURE AL-TF-09/TF-21-унаследованный |
| AL-11 | RESET не очищает audit; chain непрерывна сквозь RESET | DC-9 [ФАКТ]; RESET_AND_RECOVERY §1 |
| AL-12 | восстановление Ledger — только из собственного журнала | RESET_AND_RECOVERY §3.1 |
| AL-13 | single-writer; чужой run_identity не сцепляется | HASH_CHAIN §2; RESET_AND_RECOVERY §3.4 №4 |
| AL-14 | закрытые словари; расширение — отдельное решение владельца | N-20; DATA_CONTRACTS §8 |

## 6. Семантика времени и identity projection (V-9=B; корректировки PHASE 1.1 №1 / PHASE 1.2 №1–№2)

event_time — verbatim из слой-данных (там, где слой-журнал несёт поле
[ФАКТ]); processing_timestamp — метка владельца на границе observe;
Ledger не обращается к системным часам; никакой «аудиторской» отметки
времени от самого Ledger не существует — её роль выполняет позиция в
chain (audit_index + сцепка).

Три различных понятия identity (AUDIT_RECORD_MODEL §3.4):
(A) source record identity — контрактный record_sha256 источника;
(B) AuditRecord identity projection — правило P-ID;
(C) evidence payload — verbatim-сохранение исходных значений.

Identity-хеши Ledger'а (audit_sha256, record_sha256 собственного
журнала, digest()) вычисляются ТОЛЬКО по identity projection —
правило P-ID (AUDIT_RECORD_MODEL §3): ключ processing_timestamp
исключается РЕКУРСИВНО на всех уровнях вложенности; иные поля НЕ
исключаются автоматически. При этом (корректировка PHASE 1.2 №1):
identity-payload ВКЛЮЧАЕТ верифицированное source identity
(record_sha256 слоя) — поэтому рекурсивное исключение метки из
проекции НЕ делает метки универсально identity-нейтральными: метка
уровня перехода (POSITION) покрыта source record_sha256, и её
изменение меняет слой-хеш и через него audit_sha256 и chain
(пример B2 — AUDIT_RECORD_MODEL §10). Универсальная гарантия
детерминизма действует для меток ВНЕ источник-identity
(AuditRecord-уровень; уровень записи журнала слоя — примеры A/B1
§10): одинаковое событие, обработанное в разное время, даёт ОДИН и
тот же audit_sha256 и побитно одну и ту же hash chain
(детерминированный replay N-23). Исходные значения
processing_timestamp СОХРАНЯЮТСЯ в доказательном payload (не
удаляются и не переписываются).

event_time (корректировка PHASE 1.2 №2): на уровне ИСТОЧНИКА
event_time входит в контрактную композицию record_sha256/digest()
ReaderJournal и PositionJournal [ФАКТ кода, база 48a3da1] — H7.4
сохраняет и верифицирует это identity и НЕ заявляет, что изменение
event_time identity-нейтрально; в identity-представлении AuditRecord
event_time не исключается и потому identity-ЗНАЧИМО. V-9=B касается
identity СОБЫТИЯ (родословная decision_sha256 [ФАКТ
decision_model.py:488-490]), а не контрактных композиций принятых
журналов. Изменение семантики source identity — только OD-16
(отдельная стадия; H7.3.1 не изменяется — AL-4).

## 7. Что H.7.4 сознательно НЕ делает (v1)

1. не персистентит файлы и не экспортирует (H.7.6 — PD-13 [ФАКТ]);
2. не создаёт/не маршрутизирует ордероподобные объекты (N-12; H.7.5);
3. не пересчитывает и не «улучшает» слой-хеши (PD-19);
4. не выполняет RECOVERY_CONSISTENCY gate (C-1…C-10 — glue-процедура
   H.3↔VPM [ФАКТ]; Ledger не участник);
5. не планирует сверки автоматически (OD-8 — исполнитель glue/владелец);
6. не расширяет словари слоёв и не интерпретирует payload глубже
   закрытой per-kind таблицы извлечения якорей;
7. не реализует retention/архивацию (решение владельца; H.7.6).

## 8. Архитектурные решения (сводка; детали — профильные документы)

| Решение | Обоснование | Документ |
|---|---|---|
| ингест = слой-ЗАПИСИ журналов (verbatim Mappings), а не DC-объекты | все четыре принятых журнала несут per-record record_sha256 [ФАКТ]; v1-независимость N-18; отсутствие переупаковки | AUDIT_RECORD_MODEL §1/§4 |
| chain = prev_audit_sha256 + audit_sha256 (OD-1) | tamper-evidence полного содержимого; прецедент record_sha256 | HASH_CHAIN §3 |
| genesis = canonical({marker, run_identity, policy}) (OD-2) | детерминизм, разведение прогонов, replay-стабильность | HASH_CHAIN §2 |
| дедуп слой-записей (layer, record_sha256 hex64) → no-op (OD-4); LEDGER-операции — ОТДЕЛЬНЫЙ реестр по ledger_operation_id (OD-15) | None — не идентификатор (запрет (LEDGER, None)); прецедент PD-17 diag-dedup; N-23 bit-for-bit | IDEMPOTENCY §1.1/§1.2/§7 |
| reconcile = доингест → полнота → digest (OD-8/OD-9) | DC-9 [ФАКТ] «расхождение — инцидент»; устранение ложных расхождений отставания | HASH_CHAIN §6 |
| LEDGER-само-аудит в единой chain (layer=LEDGER) | DC-9 layer-набор [ФАКТ]; единый tamper-evident поток | AUDIT_RECORD_MODEL §6–§7 |
| структурный JournalDigestSource вместо импортов классов слоёв | минимизация зависимостей v1; S-12; N-18 | PUBLIC_API §4 |
