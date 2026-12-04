# SAMSUNG V4 — STAGE H.7.4 (PHASE 1.3: NUMERICAL EXAMPLES & DOCUMENT CONSISTENCY CORRECTION)
# ARCHITECTURE_REVIEW_REPORT — ОТЧЁТ АРХИТЕКТУРНОГО АУДИТА ПАКЕТА

**Дата:** 2026-12-05. ARCHITECTURE ONLY / DOCUMENTATION ONLY.
**База:** текущий базлайн репозитория PHASE 1.3 —
`a470c5f09a501c7378cb253370fc7b9cc3a9390f` (main; = пакет PHASE 1.2
интегрирован владельцем). ПРЕДЫДУЩИЙ базлайн документации H7.4
PHASE 1.2 — `48a3da1eed4f80b19c947af133b391de6f53b076` (НЕ текущий
HEAD). ПРЕДЫДУЩИЙ базлайн документации H7.4 PHASE 1 —
`1af7d383c5fd1c0409d4e93ef463a38ee505ef94` (НЕ текущий HEAD).
Дерево КОДА идентично `9659dec…` — diff 9659dec..a470c5f0 содержит
ТОЛЬКО каталог SAMSUNG_V4_STAGE_H7_4/ (проверено git diff).
[ФАКТ] источник-поведение инспектировано по коду базы a470c5f0 (дерево кода идентично 9659dec/48a3da1 — изменения кода между базлайнами отсутствуют).
**Метод:** перекрёстная сверка всех документов пакета между собой и с
[ФАКТ]-источниками принятых стадий (прецедент H7_3_x_CROSS_DOCUMENT_AUDIT
[ФАКТ]); проверка задание §6 по пунктам; PHASE 1.1 — верификация
четырёх корректировок (§6); PHASE 1.2 — верификация четырёх
корректировок (§7); PHASE 1.3 — верификация исправлений
воспроизводимости числовых примеров (§8).

---

## 1. Согласованность всех документов (проверка §6.1)

| Связка | Проверяемое | Результат |
|---|---|---|
| AUDIT_RECORD_MODEL ↔ DATA_CONTRACTS | состав полей AuditRecord (14), доказательный payload/проекция P-ID, словари (вкл. DIGEST_ONLY_SOURCES/LEDGER_OP_MARKER) | СОГЛАСОВАНО (§2/§3/§6/§9 ↔ §2/§4/§8) |
| AUDIT_RECORD_MODEL ↔ HASH_CHAIN | genesis/сцепка/audit_sha256 (через P-ID) | СОГЛАСОВАНО (§3 ↔ §2–§4) |
| AUDIT_RECORD_MODEL ↔ IDEMPOTENCY | ключ дедупа слой-записей (hex64); реестр LEDGER-операций (op_id §6.1–§6.2); запрет (LEDGER, None); None-семантика | СОГЛАСОВАНО (§6/§9 ↔ §1.1/§1.2/§2 №7) |
| HASH_CHAIN ↔ RESET_AND_RECOVERY | verify_chain в recover() (P-ID); восстановление обоих реестров; непрерывность сквозь RESET | СОГЛАСОВАНО (§4/§6 ↔ §3.3/§3.4) |
| PUBLIC_API ↔ HASH_CHAIN/IDEMPOTENCY | сигнатуры observe/reconcile/reconcile_digest_only/verify_chain/recover/audit_summary; JournalDigestSource + digest-only протокол | СОГЛАСОВАНО (§3/§4 ↔ профильные) |
| DOWNSTREAM ↔ ARCHITECTURE | границы слоёв; трёхсущностное разграничение H.6/H.7.0/H.7.4; сводки v1 (OD-13=B); H.7.5/H.7.6 швы | СОГЛАСОВАНО (§1/§3 ↔ §1 п.5/§4/§7) |
| OWNER_DECISION_MATRIX ↔ остальные | OD-1…OD-16 упоминаются РОВНО в профильных документах; OD-13=B отражена в DOWNSTREAM §3/PUBLIC_API §3/ARCHITECTURE §1; OD-15 — AUDIT_RECORD_MODEL §6/IDEMPOTENCY §1.2; OD-16 — AUDIT_RECORD_MODEL §3.3/§3.4/§10/HASH_CHAIN §6.1/ARCHITECTURE §6/FAILURE AL-TF-12/21 | СОГЛАСОВАНО (TRACEABILITY §3/§5/§6) |
| IMPLEMENTATION_ROADMAP ↔ PUBLIC_API | структура пакета/модулей; группы тестов A–I (вкл. P-ID/реестры/observe("LEDGER")) | СОГЛАСОВАНО |
| FAILURE ↔ ARCHITECTURE | AL-1…AL-14 ↔ AL-TF-01…22; TF-унаследованные | СОГЛАСОВАНО |
| README ↔ все | карта документов; сводки корректировок (README §6.1/§6.2); критерии завершения | СОГЛАСОВАНО |

## 2. Отсутствие противоречий контрактам предыдущих этапов (проверка §6.2)

| Принятый контракт [ФАКТ] | Проверка H.7.4 | Результат |
|---|---|---|
| DC-9 (H.6.2 `DATA_CONTRACTS.md` §11): единый писатель; поля; append-only; prev_audit_sha256; «audit не очищается»; сверка digest | конкретизация БЕЗ изменения правил; единственное ДОСТРОЕНИЕ — audit_sha256 (OD-1, по полномочию «поля утверждаются в ТЗ стадии») | СОВМЕСТИМО |
| N-10: append-only аудит; потребляет журналы; сверяет digest; ничего не вычисляет торгово; не источник решений; не пишет в слои | архитектура фиксирует все пять пунктов (ARCHITECTURE §1; DOWNSTREAM §1/§3/§7) | СОВМЕСТИМО |
| PD-19: VPM без глобальных цепочек; ancestry | Ledger не пересчитывает слой-хеши; VPM не знает о Ledger | СОВМЕСТИМО |
| DOWNSTREAM_INTEGRATION §3 H.7.3 (4 требования к Ledger) | п.1 layer=POSITION/record_kind/record_sha256 — AUDIT_RECORD_MODEL §5/§7; п.2 digest-сверка — HASH_CHAIN §6; п.3 единственный писатель — AL-1; п.4 protocol_violation/position_recovery_completed как обычные записи — AUDIT_RECORD_MODEL §5 | СОВМЕСТИМО |
| AUDIT_AND_EVENT_MODEL §7 (экспорт — H.7.6) | v1 без I/O | СОВМЕСТИМО |
| DC-2 (а)(б)(в) зеркала [ФАКТ] | RESET-записи слоёв verbatim; journal не очищается | СОВМЕСТИМО |
| C-1…C-10 gate [ФАКТ] | Ledger — не участник; не подменяет gate | СОВМЕСТИМО (RESET_AND_RECOVERY §4) |
| IDEMPOTENCY_REPLAY_AND_RESET §1.3 (H.7.3) (таблица upstream-ключей) | Ledger добавляет СВОИ ключи (chain/dedup), не переопределяя upstream | СОВМЕСТИМО |
| Названия/kinds слоёв (ReaderJournal 7 / SignalJournal 4 / RiskJournal 5 / PositionJournal 7 [ФАКТ]) | per-kind таблица — только существующие значения | СОВМЕСТИМО (проверено по коду базы 1af7d383; дерево кода идентично 9659dec) |
| DecisionJournal публичный API [ФАКТ decision_journal.py: all_records/journal_for/count/count_for/digest/digest_for] | digest-only контракт использует ТОЛЬКО реально существующие методы; новых требований к H.6 нет; записи H.6 не ингестируются | СОВМЕСТИМО (корректировка №3) |
| Контрактные композиции record_sha256/digest() журналов [ФАКТ-код] | AUDIT_RECORD_MODEL §4 п.2 и HASH_CHAIN §6.1 воспроизводят их ТОЧНО (Reader/Signal/Risk — «вся запись минус processing_timestamp» вкл. record_sha256; Position — 6-полевая форма без record_sha256; Signal/Risk base — 4 поля) | СОВМЕСТИМО (корректировка №1 п.4 — проверка по контракту источника) |

## 3. Отсутствие изменения защищённых решений (проверка §6.3)

* Поставка фазы 1 = ТОЛЬКО новые документы в каталоге
  `SAMSUNG_V4_STAGE_H7_4/` (проверено git-статусом — CHANGE_REPORT §3);
  ноль изменений в `candidate/`, H.2, H.3, H.5, H.6, H.7.0, H.7.1,
  H.7.2 (вкл. 2.5), H.7.3 (вкл. 3.1), ноль кода/тестов.
* Архитектурные тексты НЕ переопределяют принятые решения: V-9=B,
  V-12=A, PD-13, PD-17, PD-19, PD-20, DC-1…DC-8 правила, C-1…C-10 —
  используются как константы (OWNER_DECISION_MATRIX §2).
* DC-9 достроен ТОЛЬКО в рамках upstream-полномочия («поля и правила
  утверждаются в ТЗ соответствующих стадий» — H.6.2 DATA_CONTRACTS
  §8/§11), каждое такое построение помечено [ПРЕДЛОЖЕНИЕ OD-x].

## 4. Полнота сценариев отказа / отсутствие неявных fallback /
однозначность реализации / traceability (проверка §6.4–§6.7)

* Полнота отказов: FAILURE §1 — 20 специфичных угроз (AL-TF-01…20) +
  7 классов отказов (§2) + 5 остаточных рисков (§4); матрицы
  повреждений — RESET_AND_RECOVERY §3.4; матрицы повторов —
  IDEMPOTENCY §2–§3; поведение при каждом закрытом статусе
  (RECONCILIATION_STATUSES/CHAIN_VIOLATION_REASONS) определено.
* Неявные fallback: перечислены и запрещены (None≠0 — AL-6;
  SOURCE_UNAVAILABLE без «успеха по умолчанию» — AL-TF-15; unknown
  layer/kind — fail-closed; EXECUTION — fail-closed; «тихое
  исправление» — запрещено AL-TF-02). Ни один сценарий не завершается
  молчаливой подстановкой.
* Однозначность реализации: состав полей/словарей закрыт; сигнатуры
  API приведены; алгоритмы (genesis/сцепка/верификация/сверка/replay)
  пошаговые; per-kind таблица извлечения конкретна до имён полей
  [ФАКТ]; открытые позиции РОВНО OD-1…OD-16 помечены.
* Traceability: требование → документ → контракт (TRACEABILITY §1–§6)
  — двустороннее покрытие всех пунктов задания §2/§3/§4/§5/§6/§7/§8/§9,
  четырёх корректировок PHASE 1.1 (§5) и четырёх корректировок
  PHASE 1.2 (§6).

## 5. Замечания и ограничения аудита

1. OD-13 — вариант B закреплён во всём пакете (направление задано
   корректировкой PHASE 1.1 №2); расширение сводок — владелец
   (вопрос №7 после перенумерации PHASE 1.2).
2. Digest-only сверка H.6 не даёт per-record гарантий (фиксировано в
   FAILURE §4 п.4; AL-TF-22) — это следствие [ФАКТ-формы
   DecisionJournal], не дефект архитектуры; H.6 не изменяется.
3. Фактические payload-формы диагностических kinds (protocol_violation
   и т.п.) позиционируются правилом «поле присутствует → извлечь;
   нет → None»; точная per-kind конкретизация этих позиций входит в
   ТЗ реализации (по коду реализации H.7.3.1) — расширение таблицы
   потребует решения владельца только при добавлении НОВЫХ kinds.
4. Аудит выполнен на текстовом уровне; реализационные проверки
   (AST/тесты/воспроизведение примеров в коде) — предмет будущего
   ТЗ реализации (IMPLEMENTATION_ROADMAP §2 группы A/C/H).
5. PHASE 1.2: числовые примеры PHASE 1.1 (§10 AUDIT_RECORD_MODEL)
   не были воспроизводимы из документированных входов (payload
   примера был задан неполно и не соответствовал ни одному валидному
   transition_kind контракта H.7.3.1) — заменены полностью заданными
   валидными примерами с независимо вычисленными SHA-256 (§7.1);
   Сценарий 2 IDEMPOTENCY был внутренне противоречив (RECONCILED при
   различных digest) — исправлен по варианту A владельца (§7.3).
   Значения Сценария 1 и checkpoint-операции Сценария 2 PHASE 1.1
   подтверждены пересчётом (не изменились).

## 6. PHASE 1.1 CORRECTION VERIFICATION

### 6.1. Замечание №1 — processing_timestamp и детерминированность hash chain

* Исходное противоречие: processing_timestamp объявлен неидентификационным,
  но не было определено, исключается ли он РЕКУРСИВНО из вложенного
  payload перед расчётом хешей; AuditRecord сохраняет слой-запись
  целиком (метки встречаются на 3 уровнях для POSITION [ФАКТ
  model.py as_dict]) → одинаковое событие в разное время потенциально
  давало бы разные audit_sha256 и разные chain.
* Исправление: введено ЕДИНОЕ правило P-ID (AUDIT_RECORD_MODEL §3):
  доказательный payload сохраняет ВСЕ исходные значения (не удаляются,
  не переписываются); identity projection рекурсивно исключает РОВНО
  ключ processing_timestamp на всех уровнях вложенности; остальные
  поля не исключаются автоматически; audit_sha256 =
  canonical_sha256(project_identity(identity_payload)); РОВНО то же
  правило при создании/recovery/replay/reconciliation; слой-проверка
  record_sha256 и ожидаемые digest() источников вычисляются по
  контрактным композициям ИСТОЧНИКОВ (без P-ID) — AUDIT_RECORD_MODEL
  §4 п.2; HASH_CHAIN §6.1 (таблица композиций).
* Документы: AUDIT_RECORD_MODEL (§2/§3/§4/§10; примеры A/B/C с
  конкретными входами, преобразованиями и вычисленными SHA-256);
  HASH_CHAIN_AND_INTEGRITY (§1/§3/§4/§6.1); DATA_CONTRACTS_H7_4
  (§2/§4/§9); ARCHITECTURE_H7_4 (§6); FAILURE (AL-TF-12/AL-TF-21);
  RESET_AND_RECOVERY (§3.3/§3.4 №2); IDEMPOTENCY (§6).
* Способ проверки: примеры §10 воспроизводимы любым исполнителем
  (конвенция canonical_json H.2 [ФАКТ] + правило P-ID; значения:
  A — audit_sha256 одинаков при разных метках (b6cf55d4…91c9 оба
  прогона); B — проекция идентична при разных метках двух уровней,
  0 вхождений подстроки в проекции при 3 в доказательной записи;
  C — изменение event_id меняет слой-хеш (0c94ef81…aa94 →
  433ec064…c662), audit_sha256 (b6cf55d4…91c9 → c38c76a3…9b9b) и
  выявляется PREV_LINK_MISMATCH при подмене в chain).
  ПРИМЕЧАНИЕ PHASE 1.2 (§7.1): перечисленные значения примеров
  PHASE 1.1 аннулированы — примеры не воспроизводились из
  документированных входов; §10 переопределён на полностью заданные
  валидные входы с независимо вычисленными значениями.
* Остаточные ограничения: метки processing_timestamp сознательно вне
  хеш-покрытия Ledger'а ТОЛЬКО на уровнях вне источник-identity
  (уточнение PHASE 1.2 — §7.1; AL-TF-21, остаточный риск §4 п.6);
  интерпретация
  «event_time входит в identity-представление» — открытый вопрос №4
  (OWNER_DECISION_MATRIX §3), не скрытое предположение.

### 6.2. Замечание №2 — OD-13: состав v1 публичного API

* Исходное противоречие: OWNER_DECISION_MATRIX OD-13 = вариант B
  («только audit_summary»), но DOWNSTREAM_INTEGRATION §3 описывал в
  v1 одновременно position_accounting_summary() с агрегированием
  realized PnL/fees.
* Исправление: во всех документах зафиксирован вариант B (направление
  задано владельцем): v1 — РОВНО audit_summary() (сигнатура и состав
  добавлены в PUBLIC_API §3, где сводки ранее отсутствовали вовсе);
  position_accounting_summary выведен из обязательного API v1 в
  deferred scope будущей отдельной фазы; расчёт/агрегирование
  realized PnL/fees в v1 отсутствуют; контракты VPM не изменяются.
* Документы: OWNER_DECISION_MATRIX (OD-13 со статусом; открытый
  вопрос №6); PUBLIC_API_AND_DEPENDENCIES (§3); DOWNSTREAM_INTEGRATION
  (§3 — переписан; вопрос №6 — после перенумерации PHASE 1.2: №7);
  ARCHITECTURE_H7_4 (§1 п.5); DATA_CONTRACTS_H7_4
  (заголовок/согласование); IMPLEMENTATION_ROADMAP (§1); README (§1/§2/§6);
  TRACEABILITY (§3/§5).
* Способ проверки: сквозной поиск по всем 15 документам пакета (метод
  и результаты — CHANGE_REPORT §3): упоминания
  position_accounting_summary существуют ТОЛЬКО в контексте
  deferred scope; ни один документ не подразумевает его в
  обязательном API v1.
* Остаточные ограничения: возврат accounting-сводки — решение
  владельца (открытый вопрос №6 — после перенумерации PHASE 1.2: №7);
  торговые вычисления остаются
  запрещены (N-10) независимо от решения.

### 6.3. Замечание №3 — H6 DecisionJournal и границы AUDIT_LAYERS

* Исходное противоречие: OD-10 предлагал digest-only сверку для H.6,
  но словарь AUDIT_LAYERS содержит DECISION_STREAM, и документы
  не разграничивали H.6 DecisionJournal / H.7.0 Decision Stream /
  записи, реально входящие в глобальную chain; контракт результата
  digest-only проверки не был определён.
* Исправление: (а) введено трёхсущностное разграничение — H.6
  DecisionJournal = ВНЕШНИЙ digest-only источник проверки (вне
  AUDIT_LAYERS; записи в chain НЕ входят; идентификация
  source_id="DECISION_JOURNAL" через закрытый словарь
  DIGEST_ONLY_SOURCES — DATA_CONTRACTS §8); H.7.0 Decision Stream
  Reader = ПОЛНОЦЕННЫЙ слой AUDIT_LAYERS под именем DECISION_STREAM
  (полный verbatim-ингест); H.7.4 Audit Ledger = единственный владелец
  chain; (б) определён документальный контракт результата digest-only
  сверки (HASH_CHAIN §6.2): идентификация (source_id; layer=None),
  scope (digest()/digest_for(rid) [ФАКТ decision_journal.py]),
  expected_digest (базлайн владельца — Ledger не выдумывает),
  actual_digest, доступный count()/count_for(rid) [ФАКТ] как
  source_count, статус из закрытого словаря, СТРУКТУРНОЕ описание
  расхождения (без свободного текста); observed_count=None для
  digest-only (не выдумывается); (в) публичный API H.6 зафиксирован
  РОВНО по коду (all_records/journal_for/count/count_for/digest/
  digest_for) — новые методы H.6 НЕ требуются.
* Документы: HASH_CHAIN_AND_INTEGRITY (§6.2); DOWNSTREAM_INTEGRATION
  (§1 — переписан; §6); AUDIT_RECORD_MODEL (§7); DATA_CONTRACTS_H7_4
  (§5/§8/§9); ARCHITECTURE_H7_4 (§4); PUBLIC_API_AND_DEPENDENCIES
  (§3/§4); RESET_AND_RECOVERY (§2); FAILURE (AL-TF-22);
  OWNER_DECISION_MATRIX (открытый вопрос №5 — после перенумерации
  PHASE 1.2: №6); README (§5/§6);
  TRACEABILITY (§3/§5).
* Способ проверки: сопоставление с decision_journal.py базы 1af7d383
  (на момент PHASE 1.1; дерево кода идентично текущей базе a470c5f0 —
  проверено diff 9659dec..a470c5f0, а на момент PHASE 1.2 —
  diff 9659dec..48a3da1) — все упомянутые методы существуют,
  ни один не выдуман; сквозной поиск: DECISION_STREAM нигде не
  описан как источник записей H.6; H.6 нигде не объявлен слоем
  AUDIT_LAYERS.
* Остаточные ограничения: per-record гарантии для H.6 невозможны без
  изменения H.6 (запрещено) — OD-10/B-альтернатива сохранена;
  происхождение базлайна expected_digest — открытый вопрос №5
  (после перенумерации PHASE 1.2: №6; OWNER_DECISION_MATRIX §3);
  AL-TF-22 описывает последствия некорректного базлайна.

### 6.4. Замечание №4 — собственные LEDGER-записи и idempotency

* Исходное противоречие: единый dedup-ключ (layer, record_sha256) при
  record_sha256=None для LEDGER-записей давал бы ложный универсальный
  ключ (LEDGER, None) → ошибочная дедупликация разных LEDGER-операций.
* Исправление: два независимых механизма (IDEMPOTENCY §1): (A) дедуп
  входящих слой-записей — ключ (layer, record_sha256 hex64), ТОЛЬКО
  слой-источники; None НИКОГДА не компонент ключа; observe("LEDGER")
  → AuditInputError (LEDGER-записи создаются только операциями
  Ledger'а); (B) идемпотентность собственных LEDGER-операций —
  отдельный детерминированный `ledger_operation_id =
  canonical_sha256({LEDGER_OP_MARKER, op_kind, op_scope})` с закрытыми
  per-kind op_scope формами (AUDIT_RECORD_MODEL §6.1–§6.2),
  сохраняется в payload записи chain и восстанавливается/сверяется
  при recover(); РОВНО идентичный повтор результата операции → no-op
  с возвратом существующей записи; фиктивный record_sha256 НЕ
  создаётся (record_sha256=None — OD-3). Сценарии §7.1–§7.3 с
  конкретными данными и вычисленными op_id.
* Документы: IDEMPOTENCY_AND_REPLAY (§1.1/§1.2/§1.3/§2 №7/§3 №4/§4/
  §7); AUDIT_RECORD_MODEL (§2/§6/§9); DATA_CONTRACTS_H7_4 (§1/§8);
  ARCHITECTURE_H7_4 (AL-9/§8); PUBLIC_API_AND_DEPENDENCIES (§3);
  RESET_AND_RECOVERY (§3.3/§3.4 №8); FAILURE (AL-TF-03/10/17/20);
  OWNER_DECISION_MATRIX (OD-15); IMPLEMENTATION_ROADMAP (§2/§4);
  TRACEABILITY (§3/§5); README (§2/§6).
* Способ проверки: сценарии §7 воспроизводимы (конвенция H.2;
  op_id сценариев 2/3: 0daa806d…0af7 и bb71209c…980e — при РОВНО
  указанных op_scope). ПРИМЕЧАНИЕ PHASE 1.2 (§7.3): op_id Сценария 2
  пересчитан (52a4fb21…0ad) после исправления статуса Сценария 2 на
  MISMATCH_DIGEST/ledger_digest_mismatch (вариант A владельца);
  checkpoint-op_id bb71209c…980e подтверждён пересчётом; сквозной
  поиск: ни один документ больше не описывает LEDGER-записи как
  участников дедуп-реестра слой-записей; ключ (LEDGER, None) нигде
  не допустим.
* Остаточные ограничения: семантика «каждая сверка — отдельная
  запись» сужена до «каждый РАЗЛИЧНЫЙ результат сверки — отдельная
  запись» (HASH_CHAIN §6.1 п.4; FAILURE AL-TF-20 пересказаны) —
  следствие OD-15/A; OD-15 — PROPOSED (не выдаётся за принятый
  контракт), альтернативы и последствия — в OWNER_DECISION_MATRIX.

### 6.5. Междокументная согласованность после корректировок

* Проведён сквозной поиск по всем 15 документам пакета (метод и
  перечень проверенных шаблонов — CHANGE_REPORT §3): старые
  формулировки заменены РОВНО во всех местах; «исправление
  одного документа при устаревшей версии в другом» устранено
  (перечень связок — §1; перечень правок — CHANGE_REPORT §2).
* Открытые вопросы владельца ЯВНО перечислены (OWNER_DECISION_MATRIX
  §3 №1–№8) — ни одно нерешённое положение не скрыто за
  предположением; новые предложения помечены [ПРЕДЛОЖЕНИЕ OD-x].

## 7. PHASE 1.2 CORRECTION VERIFICATION

### 7.1. Замечание №1 — processing_timestamp: source identity, проекция и примеры

* Исходное противоречие (проверка PHASE 1.1): правило P-ID PHASE 1.1
  формулировало рекурсивное исключение ключа "processing_timestamp"
  как универсальное свойство identity («ни на одном уровне
  вложенности», «все уровни вложенности → одинаковый audit_sha256»)
  без разграничения source identity и проекции Ledger'а; при этом
  принятый контракт источника включает вложенный payload перехода
  (с меткой уровня перехода) в композицию record_sha256 — универсальный
  гарант противоречил бы source identity. Дополнительно: примеры §10
  PHASE 1.1 не воспроизводились из документированных входов — payload
  был задан неполно (перечислена лишь часть полей) и не соответствовал
  ни одному валидному transition_kind (fees_amount=None при price=101.5
  недопустимо для OPENED/CLOSED/RESET_CLEARING и диагностических
  kinds [ФАКТ model.py __post_init__, dictionaries.py
  POSITION_TRANSITION_KINDS]).
* Фактическое поведение принятого источника (база 48a3da1, инспекция
  кода; БЕЗ изменений кода): virtual_position/journal.py:40-53 —
  record_identity_payload = {record_index, kind, source,
  runtime_instance_id, event_time, payload} (payload VERBATIM, вкл.
  метку уровня перехода; верхнеуровневые record_sha256 и
  processing_timestamp вне композиции); :114-115 — record_sha256 =
  canonical_sha256(jsonable_copy(record_identity_payload(base)));
  :149-159 — digest()/digest_for() по списку identity-форм;
  decision_stream/journal.py:74-80,106-125 — ReaderJournal: полная
  запись минус processing_timestamp (record_sha256 входит в digest);
  virtual_position/model.py:343-364 — TRANSITION_IDENTITY_FIELDS
  (transition_sha256 — identity СОБЫТИЯ; processing_timestamp вне
  её, PD-19/V-9=B).
* Изменение документации: (а) AUDIT_RECORD_MODEL §3.4 (новый) — три
  различных понятия identity: A. source record identity (контрактный
  хеш источника; верифицируется РОВНО по контрактной композиции, БЕЗ
  проекции, не подменяется); B. AuditRecord identity projection
  (правило P-ID §3.2 поверх identity_payload, который ВКЛЮЧАЕТ
  верифицированное source identity); C. evidence payload (verbatim —
  §3.1); таблица участия меток трёх уровней (уровень Ledger — вне
  источник-identity; уровень записи журнала слоя — вне источник-
  identity [ФАКТ композиции]; уровень перехода — ВНУТРИ payload,
  покрытого source record_sha256; transition_sha256 метку НЕ покрывает
  [ФАКТ model.py:343-364]); обязательная формулировка границы:
  исключение ключа из проекции ≠ identity-нейтральность содержимого,
  покрытого контрактом источника; универсальная гарантия детерминизма
  действует только для меток вне источник-identity. (б) Пример B
  разделён на B1 (метки вне источник-identity → identity равны) и B2
  (метка внутри source identity → source record_sha256 меняется, H7.4
  сохраняет различие: иной AuditRecord.record_sha256 → иной
  audit_sha256 → chain отражает). (в) Примеры §10 переписаны:
  полностью заданный валидный OPENED-переход (состав РОВНО
  TRANSITION_IDENTITY_FIELDS + transition_sha256 + processing_timestamp;
  before/after согласованы с __post_init__), полный листинг входов;
  иллюстративные входные якоря и вычисленные значения явно
  разделены; значения PHASE 1.1 аннулированы с указанием причины.
  (г) Согласованы: HASH_CHAIN §1 (граница гарантии детерминизма),
  DATA_CONTRACTS §2, ARCHITECTURE §6, FAILURE AL-TF-12/AL-TF-21
  (покрываемость по уровням), RESET_AND_RECOVERY §3.4 №2,
  IMPLEMENTATION_ROADMAP группа A (тест-набор A/B1/B2/C), README §1/§6.
* Файлы: AUDIT_RECORD_MODEL, HASH_CHAIN_AND_INTEGRITY,
  DATA_CONTRACTS_H7_4, ARCHITECTURE_H7_4,
  FAILURE_AND_THREAT_ANALYSIS, RESET_AND_RECOVERY,
  IMPLEMENTATION_ROADMAP, OWNER_DECISION_MATRIX (OD-16), README_H7_4,
  TRACEABILITY_MATRIX (§3/§6), CHANGE_REPORT, SHA256_MANIFEST.
* Способ проверки: (1) инспекция кода базы 48a3da1 (файлы/строки
  выше; изменений кода НЕТ); (2) независимый пересчёт всех числовых
  значений примеров §10 скриптом по конвенции H.2 canonical_json +
  правилу P-ID + контрактным композициям источника (значения
  transition_sha256 4cc64747…, record_sha256(R) 352a4bf1…,
  audit_sha256 33b4518e…, B2: d59f1aaa…/5aa8ba63…, C:
  c8319a3d…/a1a78471…, genesis 932dfc91… — были воспроизводимы из
  документированных входов PHASE 1.2); НЕ являются измерениями
  реального прогона — это вычисленные значения документального
  примера. ПРИМЕЧАНИЕ PHASE 1.3: входы примера исправлены
  (position_id — РОВНО по PD-1; run_identity — ПОЛНЫЙ объект AL-1;
  source=SIGNAL) и ВСЕ значения §10 пересчитаны — перечисленные выше
  значения PHASE 1.2 АННУЛИРОВАНЫ (§8.1–§8.3, §8.5).
* Оставшиеся решения владельца: OD-16 (вариант A — рекомендация,
  вариант B — будущая отдельная стадия с ревизией source-контрактов;
  открытые вопросы №4/№5); финальная ратификация OD-1…OD-16 (№1).
* Подтверждение: предыдущие стадии НЕ изменены (код/тесты/контракты
  H2/H3/H5/H6/H7.0/H7.1/H7.2.5/H7.3.1 — ноль изменений; git-статус
  рабочего дерева — ТОЛЬКО каталог SAMSUNG_V4_STAGE_H7_4/).

### 7.2. Замечание №2 — event_time и source identity

* Исходное противоречие (проверка PHASE 1.1): H7.4-документация
  описывала V-9=B как «event_time — не-identity поле»/«оба поля вне
  identity», тогда как принятый код включает event_time в контрактную
  композицию record_sha256/digest() ReaderJournal и PositionJournal.
* Фактическое поведение источника (база 48a3da1): event_time входит в
  base-состав append и record_identity_payload обоих журналов
  [ФАКТ decision_stream/journal.py:106-125,74-80;
  virtual_position/journal.py:40-53,114-115]; V-9=B
  (OWNER_DECISIONS_H6_2_1 §2 п.2) формулирует НЕучастие обоих полей в
  identity СОБЫТИЯ (прецедент decision_sha256 — decision_model.py:
  488-490), а НЕ в контрактных композициях журналов.
* Изменение документации: AUDIT_RECORD_MODEL §2 (строка event_time:
  (а) источник — event_time ВНУТРИ композиции, identity-нейтральность
  НЕ заявляется; (б) проекция AuditRecord — не исключается, identity-
  ЗНАЧИМО; (в) V-9=B — про identity СОБЫТИЯ)/§3.3 (интерпретация
  V-9=B переписана)/§4 п.2 (event_time в составе источника отмечен);
  HASH_CHAIN §6.1 (event_time включён в описания композиций);
  DATA_CONTRACTS §2/§9 (time_policy — точная семантика);
  ARCHITECTURE §6; OWNER_DECISION_MATRIX §2 (V-9=B — точная
  формулировка с контекстом принятого кода)/§3 №4 (переформулирован:
  вариант «оба поля вне identity» на уровне источника невозможен без
  ревизии контрактов — это OD-16/вариант B)/OD-16; README §5/§6.
* Файлы: AUDIT_RECORD_MODEL, HASH_CHAIN_AND_INTEGRITY,
  DATA_CONTRACTS_H7_4, ARCHITECTURE_H7_4, OWNER_DECISION_MATRIX,
  README_H7_4, TRACEABILITY_MATRIX, CHANGE_REPORT, SHA256_MANIFEST.
* Способ проверки: инспекция record_identity_payload/base-составов
  журналов в коде базы 48a3da1; сопоставление с точной формулировкой
  OWNER_DECISIONS_H6_2_1 §2 п.2; полнотекстовый поиск устаревших
  формулировок («не-identity поля», «оба поля вне identity» применительно
  к источнику) — ноль остаточных вхождений в старой семантике.
* Оставшиеся решения владельца: подтверждение интерпретации (№4);
  изменение source identity — только OD-16/вариант B (№5), вне H7.4.
* Подтверждение: источник-код и контракты НЕ изменены; event_time не
  удалялся из source hash; верификация не ослаблена.

### 7.3. Замечание №3 — LEDGER Сценарий 2 (статус против digest)

* Исходное противоречие (проверка PHASE 1.1): Сценарий 2
  (IDEMPOTENCY_AND_REPLAY §7) заявлял статус RECONCILED при
  expected_digest = c6fd03b4… ≠ actual_digest = 4e0dfc4c… — результат
  RECONCILED при различных digest недопустим (статус обязан
  соответствовать значениям).
* Исправление (вариант A владельца — задание PHASE 1.2 §5): сохранены
  ОБА значения digest; статус изменён на MISMATCH_DIGEST; LEDGER-запись
  kind=ledger_digest_mismatch (РОВНО тот kind, который AUDIT_RECORD_MODEL
  §6 назначает reconcile со статусом MISMATCH_DIGEST); op_kind и
  op_scope.status в формуле ledger_operation_id обновлены; op_id
  пересчитан: 52a4fb21be9dfb26881e5a4b7de623591cf96f4f5a8fa2f0ebfc77fedca640ad
  (вычислено по §6.1 от обновлённого op_scope; прежний
  0daa806d…0af7 соответствовал старому RECONCILED-варианту — заменён).
  Согласованность примера проверена: счётчики 8 == 8 исключают
  MISMATCH_COUNT (инцидент именно digest-несоответствия); пара
  expected/actual в op_scope гарантирует немаскируемость инцидента
  (§1.2; AL-TF-20). Числовые значения Сценария 1 (record_sha256
  b0d314ed…6d6f) и checkpoint-операции (bb71209c…980e) подтверждены
  независимым пересчётом — НЕ изменены. Иллюстративные входы
  (expected/actual digest, audit_digest) явно помечены как
  иллюстративные; вычисленные значения (record_sha256, op_id) — как
  вычисленные.
* Файлы: IDEMPOTENCY_AND_REPLAY (§7 — Сценарии 1–3), README_H7_4
  (§1/§2/§6.2), IMPLEMENTATION_ROADMAP (группы B/C),
  TRACEABILITY_MATRIX (§6), CHANGE_REPORT, SHA256_MANIFEST,
  ARCHITECTURE_REVIEW_REPORT (настоящий раздел).
* Способ проверки: пересчёт op_id по формуле §6.1 для обоих вариантов
  (RECONCILED — совпал с PHASE 1.1; MISMATCH_DIGEST — новое значение);
  пересчёт record_sha256 Сценария 1 по контрактной композиции
  ReaderJournal; согласованность статус/kind/counts с AUDIT_RECORD_MODEL
  §5/§6 и DATA_CONTRACTS §5 (RECONCILIATION_STATUSES; LEDGER_RECORD_KINDS).
* Оставшиеся решения владельца: периодичность/реакция на инциденты
  (№2/№3 — вне поставки).
* Подтверждение: изменения только документационные; никакие LEDGER
  контракты/словари не изменены (MISMATCH_DIGEST и
  ledger_digest_mismatch уже существовали в PHASE 1.1 словарях).

### 7.4. Замечание №4 — ссылки на базлайны

* Исходное противоречие (проверка PHASE 1.1): документы PHASE 1.1
  описывали 1af7d383 как текущий HEAD/main, тогда как текущий базлайн
  PHASE 1.2 — 48a3da1 (пакет PHASE 1.1 интегрирован владельцем).
* Изменение документации: во всех 15 документах и манифесте —
  единая двухбазлайнная формулировка: 48a3da1eed4f80b19c947af133b391de6f53b076 —
  текущий базлайн репозитория PHASE 1.2; 1af7d383c5fd1c0409d4e93ef463a38ee505ef94 —
  ПРЕДЫДУЩИЙ базлайн документации H7.4 PHASE 1 (НЕ текущий HEAD);
  база инспекции источника-кодов — 48a3da1. Проверено и задокументировано:
  diff 9659dec..48a3da1 содержит ТОЛЬКО каталог
  SAMSUNG_V4_STAGE_H7_4/ (дерево кода идентично 9659dec — изменения
  кода между базлайнами НЕ фиксировались и НЕ заявлялись).
* Файлы: все 15 .md (шапки «База» и все содержательные упоминания
  базлайнов) + SHA256_MANIFEST.txt.
* Способ проверки: git-команды в локальном клоне (fetch origin;
  git diff --name-only 9659dec 48a3da1 → только H7_4); полнотекстовый
  поиск "1af7d383"/"48a3da1"/"9659dec" по пакету — каждая позиция
  соответствует правильной роли.
* Оставшиеся решения владельца: нет (фактологическая правка).
* Подтверждение: источник-коды не изменены; изменения кода между
  базлайнами не заявлялись (проверено, не предполагалось).

### 7.5. Междокументная согласованность после корректировок PHASE 1.2

* Сквозной поиск по всем 15 документам + манифесту по шаблонам:
  processing_timestamp; event_time; record_sha256; audit_sha256;
  identity projection/проекция P-ID; RECONCILED; MISMATCH_DIGEST;
  1af7d383; 48a3da1; 9659dec. Устаревшие формулировки заменены РОВНО
  во всех местах: «рекурсивное исключение = универсальный гарант»
  устранено (везде с границей §3.4); «event_time вне identity» на
  уровне источника устранено; RECONCILED остался только в легитимных
  контекстах (словари статусов, Сценарий 2 — как пример последующей
  успешной сверки с ДРУГИМ op_id, тест-группа B); Сценарий 2 —
  MISMATCH_DIGEST/ledger_digest_mismatch; базлайны — двухчастная
  формулировка; OD-1…OD-16 синхронизированы; открытые вопросы
  перенумерованы (№4 переформулирован, №5–№9 добавлены/сдвинуты) с
  обновлением перекрёстных ссылок (DOWNSTREAM §1/§3; FAILURE
  AL-TF-22; OWNER_DECISION_MATRIX OD-13).
* Результат: противоречий между документами пакета не выявлено;
  гарантии не расходятся с принятыми контрактами источников.

## 8. PHASE 1.3 CORRECTION VERIFICATION (воспроизводимость числовых примеров)

### 8.1. Исправление №1 — position_id числового примера (PD-1)

* Исходное несоответствие (задание PHASE 1.3 §3): числовой пример
  OPENED-перехода (AUDIT_RECORD_MODEL §10, редакция PHASE 1.2) задавал
  position_id как произвольный входной якорь fe5b52fe…986, не выводя
  его по формуле PD-1 из identity-полей примера. Независимый пересчёт
  РОВНО по принятой формуле из СОБСТВЕННЫХ identity-полей примера
  (runtime_instance_id="rti_demo_a", execution_run_id="run_h74_demo",
  instrument_id="DEMO_FUT", definition_sha256=3ed82e32…754c,
  profile_hash=4777bef9…44e, stream_epoch=3, position_seq=1) даёт
  a1fbf9a5…725f ≠ fe5b52fe…986 — пример противоречил принятому
  контракту идентификации позиции.
* Фактическое поведение принятого источника (база a470c5f0, инспекция
  кода; БЕЗ изменений кода): virtual_position/canonical.py —
  position_identity_payload()/position_id_from(): position_id =
  canonical_sha256({runtime_instance_id, execution_run_id,
  instrument_id, definition_sha256, profile_hash, stream_epoch,
  position_seq}) (PD-1; DOMAIN_MODEL §3); virtual_position/model.py —
  ровно одно из position_id/position_key_sha256 задано (OPENED:
  position_id задан, position_key_sha256=None), position_id — hex64
  [ФАКТ __post_init__]; canonical_sha256 — validators/canonical.py H.2
  (sort_keys=True, separators=(",",":"), ensure_ascii=True,
  allow_nan=False; SHA-256 от UTF-8).
* Изменение документации: position_id в §10 ПЕРЕСТАЛ быть входным
  якорем и стал вычисляемым значением — приведён полный 7-полевый
  payload PD-1 и результат
  a1fbf9a58887f9b8a355e9a2fd0db1c675df78a13f58a6e2b8cfbee6311f725f
  (lowercase SHA-256 hex64 — проверено ^[0-9a-f]{64}$); identity-поля
  примера НЕ изменялись (задание §3 п.1); формула PD-1 не
  переопределялась и альтернативная формула не вводилась (задание
  §3 п.6). Все ссылки на position_id (payload перехода, 6-полевая
  форма записи журнала, identity payload AuditRecord, примеры
  A/B1/B2/C) используют одно и то же значение.
* Файлы: AUDIT_RECORD_MODEL (§10), ARCHITECTURE_REVIEW_REPORT
  (настоящий раздел), README_H7_4 (§1/§6.3), CHANGE_REPORT (§2),
  TRACEABILITY_MATRIX (§7), SHA256_MANIFEST.
* Способ проверки: независимый пересчёт РОВНО по конвенции H.2
  canonical_json + композиции position_id_from; сравнение с форматом
  hex64; сквозная прогонка числового сценария §10 (задание §6) —
  каждый производный хеш воспроизводится из заданных входов.
* Оставшиеся решения владельца: нет (исправление по прямому указанию
  задания §3; контракты не менялись).
* Подтверждение: virtual_position/ и прочие источники НЕ изменены;
  формула PD-1 (принятый контракт H.7.3) не переопределена.

### 8.2. Исправление №2 — полный run_identity (AL-1)

* Исходное несоответствие (задание PHASE 1.3 §4): AuditRecord примера
  использовал run_identity в СОКРАЩЁННОЙ форме {"execution_run_id":
  "run_h74_demo", "run_identity_sha256": 9a3b155c…} (2 поля; «полный
  состав — DATA_CONTRACTS §3») при том, что run_identity входит в
  identity_payload и участвует в расчёте audit_sha256 — т.е.
  audit_sha256 был хешем СОКРАЩЁННОГО объекта, не соответствующего
  контракту AL-1 (13 полей).
* Фактическое поведение принятого контракта (DATA_CONTRACTS §3 —
  [ФАКТ run_registry.py:109-127]): RunIdentity = 12 публичных полей
  RunSpec БЕЗ created_at_utc (execution_run_id, strategy_id,
  strategy_version, definition_sha256, profile_id, profile_version,
  profile_hash, config_hash, passport_sha256, block_catalog_sha256,
  assembler_version, data_source_id) + run_identity_sha256 =
  canonical_sha256(payload 12 полей БЕЗ самого поля) — эквивалент
  RunSpec.identity_payload()/run_spec_sha256() [ФАКТ run_registry.py];
  валидация полей — ID_PATTERN/SEMVER/hex64 [ФАКТ
  RunSpec.__post_init__]; assembler_version — значение по умолчанию
  ASSEMBLER_VERSION "1.0.0" [ФАКТ run_registry.py:58].
* Изменение документации: run_identity примера §10 заменён ПОЛНЫМ
  объектом из 13 полей; все значения указаны явно (без «…»,
  псевдополей и скрытых сокращений — задание §4 п.3); поля, не
  определённые якорями примера, — SYNTHETIC ILLUSTRATIVE FIXTURE
  (задание §4: «не выдумывать значения, выдавая их за реальные данные
  репозитория»), формат согласован с валидацией RunSpec;
  config_hash/passport_sha256/block_catalog_sha256 выведены из
  задокументированных синтетических payload'ов (воспроизводимы);
  run_identity_sha256 ПЕРЕСТАЛ быть входным якорем и вычислен по
  контракту: f77278cf…5453; genesis (OD-2) пересчитан: fd178e29…2ba;
  audit_sha256(A/B1/B2/C) пересчитаны от ПОЛНОГО identity_payload.
  Пример самодостаточен: каждый результат воспроизводим независимо
  по документированному алгоритму (задание §4 п.6).
* Файлы: AUDIT_RECORD_MODEL (§10), DATA_CONTRACTS_H7_4 (шапка —
  применение §3), ARCHITECTURE_REVIEW_REPORT (настоящий раздел),
  README_H7_4, CHANGE_REPORT, TRACEABILITY_MATRIX, SHA256_MANIFEST.
* Способ проверки: пересчёт run_identity_sha256 по 12-полевому
  payload; пересчёт audit_sha256 через project_identity (P-ID) поверх
  ПОЛНОГО identity_payload; проверка отсутствия сокращений в
  хешируемых payload (задание §10 п.6 — полнотекстовый поиск «…»/
  «<omitted>»/псевдополей в блоках payload §10 — ноль вхождений).
* Оставшиеся решения владельца: ратификация OD-6 (RunIdentity из
  публичных полей RunSpec — [ПРЕДЛОЖЕНИЕ]) в рамках открытого вопроса
  №1; синтетические значения примера решений не требуют.
* Подтверждение: контракт AL-1/DATA_CONTRACTS §3 НЕ изменён;
  runtime_orchestration/run_registry.py и прочие источники НЕ изменены.

### 8.3. Сопутствующее исправление №1-с — source записи журнала примера
(выявлено обязательной проверкой числового сценария, задание §6)

* Исходное несоответствие: запись журнала слоя R в примере несла
  source="VPM", тогда как PositionJournal.append принимает source
  ТОЛЬКО из закрытого словаря JOURNAL_SOURCES = {SIGNAL, RESET,
  EVALUATION, PROTOCOL, RECOVERY} [ФАКТ virtual_position/dictionaries.py;
  append() fail-closed] — запись с source="VPM" не может существовать
  в принятом журнале, т.е. «самосогласованная» форма примера нарушала
  контракт источника (пример ссылался на форму [ФАКТ
  virtual_position/journal.py]).
* Фактическое поведение принятого источника (база a470c5f0):
  OPENED-переходы записываются журналом с
  source=D.JOURNAL_SOURCE_SIGNAL [ФАКТ virtual_position/manager.py];
  значения «VPM» в словаре источников не существует (VPM — именование
  слоя в документации H7.4, не значение закрытого словаря).
* Изменение документации: source примера R = "SIGNAL" (словарь НЕ
  расширялся); record_sha256(R) пересчитан (source входит в 6-полевую
  композицию §4 п.2) и все зависимые значения обновлены.
* Файлы: AUDIT_RECORD_MODEL (§10), ARCHITECTURE_REVIEW_REPORT
  (настоящий раздел), README_H7_4 (§5/§6.3), CHANGE_REPORT (§2),
  TRACEABILITY_MATRIX (§7), SHA256_MANIFEST.
* Способ проверки: инспекция dictionaries.py/manager.py; пересчёт
  record_sha256(R) по контракту источника; полная прогонка числового
  сценария §10 от входов до последнего AuditRecord (задание §6).
* Оставшиеся решения владельца: нет (пример приведён в соответствие
  с ПРИНЯТЫМ словарём; расширение словаря — решение владельца N-20,
  НЕ требовалось).
* Подтверждение: virtual_position/dictionaries.py НЕ изменён;
  закрытые словари предыдущих стадий не расширялись.

### 8.4. Исправление №3 — даты поставки (задание §5)

* Даты корректировки PHASE 1.3 во всех 15 документах и манифесте
  приведены к фактической дате подготовки поставки — 2026-12-05
  (шапки «Дата:» = дата редакции PHASE 1.3; в манифест добавлена
  строка CORRECTION DATE).
* Исторические даты предыдущих поставок НЕ изменялись (описания
  корректировок PHASE 1.1/1.2 сохраняют свои контексты); даты-события
  примеров (2026-12-04T10:00:0xZ, event_id «evt-2026-12-04-0007») —
  СОДЕРЖИМОЕ ДАННЫХ примера, а не даты документов — сохранены; дата
  коммита владельца не подменялась датой документа.
* Проверка: полнотекстовый поиск дат по пакету — конфликтующих дат
  нет; «2026-12-05» в шапках — дата подготовки PHASE 1.3.

### 8.5. Полный числовой сценарий после исправлений (задание §6)

Все значения вычислены независимым пересчётом РОВНО по конвенции H.2
canonical_json (sort_keys=True, separators=(",",":"), ensure_ascii=True,
allow_nan=False; SHA-256 от UTF-8 [ФАКТ validators/canonical.py]); в
каждом хешируемом payload ВСЕ значения заданы явно (задание §6:
«запрещено использовать сокращённые payload» — полные листинги в
AUDIT_RECORD_MODEL §10, ниже — контрольные значения).

1. Полный набор полей position_id (PD-1) и его SHA-256:
   {runtime_instance_id: "rti_demo_a", execution_run_id:
   "run_h74_demo", instrument_id: "DEMO_FUT", definition_sha256:
   "3ed82e32237b44fdd78cfbe2bb4d8a4957eec7801eb1c029aa0ba60468a6754c",
   profile_hash:
   "4777bef92a7915654e30cb0de7ade7027c9b7da83c87ee426d1e3204d502e44e",
   stream_epoch: 3, position_seq: 1} → position_id =
   a1fbf9a58887f9b8a355e9a2fd0db1c675df78a13f58a6e2b8cfbee6311f725f.
2. Полный run_identity (13 полей AL-1): execution_run_id
   "run_h74_demo"; strategy_id "audit_demo_strategy";
   strategy_version "1.0.0"; definition_sha256 3ed82e32…754c (якорь);
   profile_id "audit_demo_profile"; profile_version "1.0.0";
   profile_hash 4777bef9…44e (якорь); config_hash
   1697ac1ed79eb9afebd3580d77b02a575cfb49ca3cc1d5477358727dba65d666;
   passport_sha256
   852b84f54f192f750fa49b9f6bcb2dbfac1f72e78efa8fcd05105cea11a3594b;
   block_catalog_sha256
   ad60ae59610486df07fd33799e446de39d8e6e0c767e6d4fe5418dd008f955e6;
   assembler_version "1.0.0"; data_source_id "demo_dataset_h74";
   run_identity_sha256 — п.3.
3. run_identity_sha256 =
   f77278cf7ef8783c0dd16c6e30edcd31803171bbaa733e0356c841e600e45453
   (предусмотрен контрактом AL-1: canonical_sha256 payload 12
   upstream-полей БЕЗ самого поля).
4. Полный identity payload AuditRecord — 13 полей §2 без audit_sha256,
   заданы ПОЛНОСТЬЮ в §10 (блок AuditRecord A; вложенный payload —
   запись журнала R verbatim, заданная ПОЛНОСТЬЮ в предшествующем
   блоке §10; run_identity — полный объект п.2).
5. Правило P-ID (§3.2) и payload в canonical SHA-256: из identity
   payload рекурсивно исключаются РОВНО ключи "processing_timestamp"
   (в примере — три: уровень Ledger, уровень записи журнала, уровень
   перехода); остальные поля не исключаются; в каноническом тексте
   проекции 0 вхождений подстроки "processing_timestamp" (при 3
   вхождениях в доказательной записи); канонический текст проекции
   (2880 символов) сериализуется по H.2 и хешируется SHA-256.
6. audit_sha256 каждой записи примера: A =
   dcaf0c0319f4861017d4233545cffb85b53c5ea36498ae41ee73e79d787967fd;
   B1 = dcaf0c0319f4861017d4233545cffb85b53c5ea36498ae41ee73e79d787967fd
   (== A); B2 =
   482651646e991885952cca45d3b9cddc936f208e04a725696a33b56023286c72
   (≠ A); R'' (пример C) =
   54db1d77cd1fcdeb04b431caa8481554f6420abe0487736f90a80690585fd7ce
   (≠ A). Промежуточные: transition_sha256(R) =
   13a3d5928931ad67b6cbc8800cd2658be317bf8bc3ff91ed9d0377d6eaa1afea
   (PD-19); record_sha256(R) =
   e4aeb3de009de5ea6880f0f19055cc833588cc900932c013bca7379c920ee7b4
   (6-полевая композиция источника, source="SIGNAL").
7. prev_audit_sha256 каждой записи: запись №12 (пример A) —
   6140aebd0097de85f77995d70b55e9ff0549fb6274021f092dbf7aa855757be3
   (входной якорь — audit_sha256 записи №11, контекст chain вне
   примера); запись №13 при нормальном продолжении chain —
   dcaf0c0319f4861017d4233545cffb85b53c5ea36498ae41ee73e79d787967fd
   (= audit_sha256(A)); при подмене на позиции 12 сцепка требовала бы
   48265164…6c72 (R_b2) или 54db1d77…d7ce (R'').
8. Итог проверки chain: genesis примера =
   fd178e29053b48c2b1306e35afbe67846f9f5d50806ee1bbcd71d74cb68e62ba
   (OD-2 от run_identity_sha256 п.3); сцепка записи №12 с якорем №11
   валидна; подмена на позиции 12 (R_b2 или R'') выявляется на позиции
   13 как PREV_LINK_MISMATCH (verify_chain — HASH_CHAIN §4); при
   пересчитанной подменой сцепке все последующие audit_sha256
   расходятся с внешним якорем checkpoint (HASH_CHAIN §8) —
   tamper-evident свойство подтверждено. Обе метки уровня Ledger в
   примере A дают идентичные audit_sha256 и побитно совпадающие chain
   (детерминизм для меток вне источник-identity).

### 8.6. Междокументная согласованность после PHASE 1.3 (задание §7)

* Сквозной поиск по всем 15 документам + манифесту по шаблонам:
  position_id/PD-1; run_identity/run_identity_sha256; V-9=B и source
  record_sha256; P-ID; (LEDGER, None); H6 DecisionJournal; OD-13;
  48a3da1; a470c5f0; 1af7d383; 9659dec. Результаты:
  PD-1 НЕ переопределён (формула цитируется из принятого контракта);
  V-9=B и source record_sha256 НЕ переопределены (семантика §3.4/§4
  п.2 без изменений); P-ID НЕ исключает дополнительных identity-полей
  (по-прежнему РОВНО ключ "processing_timestamp"); LEDGER
  идемпотентность НЕ возвращалась к общему ключу (LEDGER, None)
  (OD-15/§1.2 в силе); H6 DecisionJournal НЕ стал отдельным слоем
  global chain (по-прежнему внешний digest-only источник — §6.2
  HASH_CHAIN); OD-13 согласован (v1 = audit_summary()); базовые
  ссылки корректны (трёхбазлайнная формулировка: a470c5f0 = текущий
  базлайн PHASE 1.3; 48a3da1 = предыдущий базлайн документации
  PHASE 1.2; 1af7d383 = предыдущий базлайн документации PHASE 1;
  все три — НЕ подменяют друг друга).
* Числовые значения IDEMPOTENCY §7 (Сценарии 1–3) перепроверены
  пересчётом — подтверждены без изменений (входы Сценариев не зависят
  от исправлений примера §10).
* Результат: противоречий между документами пакета не выявлено;
  гарантии не расходятся с принятыми контрактами источников.

## 9. Вердикт

Пакет согласован, противоречий принятым контрактам не выявлено,
защищённые решения не затронуты (четыре замечания PHASE 1 устранены —
§6; четыре замечания PHASE 1.1 устранены — §7; исправления
воспроизводимости PHASE 1.3 выполнены — §8), сценарии отказа полны
(вкл. AL-TF-21/22), неявных fallback нет, реализация однозначна (при
ратификации OD-1…OD-16 и решении открытых вопросов №1–№9),
traceability полна (вкл. §5/§6/§7 TRACEABILITY_MATRIX). Числовые
примеры воспроизводимы РОВНО из документированных входов (§8.5):
position_id — по формуле PD-1 из identity-полей примера; run_identity
— полный объект AL-1 (13 полей); source — из принятого закрытого
словаря JOURNAL_SOURCES; вычисленные значения разделены с
иллюстративными входами и синтетическими fixture-значениями.
Статус: READY FOR OWNER REVIEW — H7.4 PHASE 1.3; реализация H.7.4
не начинается без отдельного согласования владельца (задание §9).
