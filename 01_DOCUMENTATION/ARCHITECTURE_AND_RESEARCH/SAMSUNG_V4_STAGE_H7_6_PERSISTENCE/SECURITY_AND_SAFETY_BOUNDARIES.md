# SAMSUNG V4 CORE — H7.6 — STAGE 0 — CORRECTION C
# SECURITY_AND_SAFETY_BOUNDARIES.md — ГРАНИЦЫ БЕЗОПАСНОСТИ И
# БЕЗОПАСНОГО ПОВЕДЕНИЯ
# (ИСПРАВЛЕННАЯ РЕДАКЦИЯ: Correction C — порядок WITNESS_PREPARE →
#  ACK_COMMIT (утрата подтверждения после commit не маскируется),
#  угрозы пустого хранилища и молчаливой переинициализации
#  (инициализационная witness-запись witness-000000 в режиме F, коды
#  H76-B-34/35); Correction B — угрозы ACK-журнала/witness, теорема
#  локальной неразличимости, строгий fallback; Correction A —
#  унаследовано)

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 Stage 0 — Architecture Design — **CORRECTION C**
(документ 10 из 14)
**Базовый commit:** `984995f4910ca7bd3fd9ba56a0a55d7556724fc2` (main;
поставка Correction B — `94ebe54a01ac925615109bf63cc147c4d0484bce`)
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
NO AUTOMATIC EXECUTION ACTIVATION.
**Дата:** 2026-12-08. **Статус:** ПРОЕКТ (не реализация).

---

## 1. ВЕРХНЕУРОВНЕВЫЕ ОГРАНИЧЕНИЯ (СОХРАНЯЮТСЯ ДОСЛОВНО)

```
READ ONLY DATA
RESEARCH ONLY
VIRTUAL EXECUTION ONLY
NO LIVE ORDERS
NO REAL MONEY
NO BROKER EXECUTION
NO AUTOMATIC EXECUTION ACTIVATION
```

H7.6 не изменяет ни одно из них и не создаёт исключений. Долговременное
хранилище — это ДАННЫЕ исследования (виртуальные журналы), а не торговая
инфраструктура.

## 2. ГРАНИЦЫ ЗАВИСИМОСТЕЙ (сохранены)

Направление импортов нового пакета H7.6 (`durable_persistence/` — имя
предложено):

```
durable_persistence → audit_ledger (публичный API)
durable_persistence → virtual_execution (публичный API)
durable_persistence → virtual_position (публичный API — state_snapshot,
                       recovery_status, recover; re-registration слотов —
                       ратифицируемый публичный метод OD-H76-2)
durable_persistence → validators (H2: persistence/canonical/immutability)
```

1. **H7.5 не получает прямую зависимость от H7.4** — сохраняется
   (ED-19);
2. **H7.4 не получает прямую зависимость от H7.5** — сохраняется;
3. **Integration Glue остаётся внешним интеграционным слоем** —
   `execution_audit_glue/` не изменяется; H7.6 ИСПОЛЬЗУЕТ координатор
   как есть;
4. **Source identity остаётся неизменной** — ни одна формула
   (six-field, P-ID, order/fill/transition, genesis, run identity,
   синтетический `reset_clearing_decision_key`) не затрагивается;
   storage-штампы — отдельный уровень вне identity (H76-DV-7);
5. Никто из принятых пакетов не импортирует H7.6.

## 3. ИНВАРИАНТЫ ДАННЫХ (rev. Correction B)

| Инвариант | Механизм H7.6 |
|---|---|
| Исторические записи не переписываются | write-once сегменты/ack/witness; restore verbatim; **(Correction B) исходный порядок EJ сохраняется конкатенацией сегментов (никакой фильтрации/пересортировки)**; миграции additive |
| Повторный replay не создаёт дубликаты | дедуп Ledger `(layer, record_sha256)`; dedup-ключ движка `(rid, epoch, decision_sha256)`; VPM state_registry; K2a-перепроверка |
| Повторное применение Fill не допускается | те же четыре механизма + порядок фаз PJ → EJ (H76-DV-1 rev. C): PJ-переход не становится durable без EJ fill_created в той же или более ранней ПОДТВЕРЖДЁННОЙ границе; EJ fill_applied — durable ТОЛЬКО в подтверждённом цикле (verify-гейт H76-DV-12 проверил пару); ack-запись ACK-журнала подтверждает цикл ЦЕЛИКОМ |
| Подтверждения доказуемы (Correction B, rev. C) | H76-DV-9 rev. C (ACK_COMMIT — точка подтверждения; ack содержит witness_content_sha256 и записывается ТОЛЬКО после верифицированной witness-записи) + H76-DV-10 rev. C (отсутствие ack ≠ доказательство отсутствия; fallback ТОЛЬКО по Case A/E: witness-цепочка цела до G−1 и witness G отсутствует; Case B — witness G без ack → fail-closed) + H76-DV-11 rev. C (WITNESS_PREPARE — запись-предшественник во втором месте хранения, ДО ack) |
| Пустое хранилище не принимается за новое (NEW — Correction C) | явное владельческое намерение bootstrap_intent (INITIALIZE_NEW/RECOVER_EXISTING) + инициализационная witness-запись witness-000000 (режим F) + гейт H76-C-15 + коды H76-B-34/35; автоматическая переинициализация запрещена |
| RESET и epoch boundaries сохраняются | журналы никогда не усечены (в т.ч. RESET); epoch floor/anchors восстанавливаются replay'ем; синтетический RESET-ключ — часть принятого контракта, не связывается с fill-свидетельствами; гейт H76-C-9 |
| Позиция не восстанавливается «как применённая» без PJ-перехода | гейт H76-C-5a (двусторонний): EJ fill_applied без identity-равного PJ-перехода → RECOVERY_BLOCKED (H76-B-21) |
| Любая неоднозначность восстановления → fail-closed | RECOVERY_BLOCKED, словарь H76-B-* (вкл. B-31/32/33); запрет BLOCKED→COMPLETE |
| Никакого автоматического включения EXECUTION | H7.6 не трогает ExecutionConfig; якорное равенство `execution_config_sha256`; H7.6 не содержит кода активации |

PI-2 (глобальный порядок EJ↔PJ) остаётся NOT COVERED; H5
singleton-run equivalence остаётся NOT PROVEN — H7.6 не заявляет их
закрытие (гейты H76-C-5a/5b/5c — якорная связность содержимого, а не
межжурнальный порядок; формулировка дословно сохранена в OVERVIEW §11).

## 4. МОДЕЛЬ УГРОЗ ХРАНИЛИЩА (rev. Correction B)

| Угроза | Защита |
|---|---|
| скрытая правка задним числом | write-once + content_sha256 + независимый перерасчёт record_sha256/segment_digest при каждой загрузке + сегментная цепочка |
| частичная запись при краше | atomic os.replace + fsync файла + dir-fsync; orphan .tmp детектируются и никогда не читаются |
| подмена/вставка/удаление сегмента | prev_segment_digest-цепочка + монотонность поколений + якоря ack/metadata + continuity (сквозной исходный порядок EJ — Correction B) |
| подмена/удаление metadata или её подделка | content_sha256-штамп; prev_metadata_sha256-цепочка от GENESIS; монотонный flush_generation; **связка metadata_content_sha256 в ack-записи (модификация metadata после ack доказуема — Correction B)**; ветвление/разрыв → BLOCKED; порядок — только по содержимому |
| **удаление подтверждения (metadata/ack/witness) задним числом** (Correction B, rev. C) | ACK-журнал с цепочкой prev_ack_sha256: удаление НЕ-последней записи обнаружимо (разрыв); связка с metadata обнаруживает удаление metadata при живом ack; **(rev. C)** witness-запись ПРЕДШЕСТВУЕТ ack: удаление последнего ack оставляет witness G живым → Case B → RECOVERY_BLOCKED (H76-B-31) — утрата ack после commit НЕ маскируется fallback'ом (прямой ответ на блокер C-1); удаление witness G при живом ack обнаруживается связкой witness_content_sha256 (Case C — H76-B-32); маскировка требует СОГЛАСОВАННОГО удаления ack (в корне) И witness (во втором месте) — вне границы v1, честно задокументировано |
| **локальная неразличимость «не было»/«удалено после подтверждения»** (Correction B, ревизия Correction C — теорема) | ТЕОРЕМА: для ПОСЛЕДНЕГО артефакта цикла состояние «после записи» минус артефакт неотличимо от «до записи». В rev. C последним артефактом является ACK_COMMIT; witness-запись ПИШЕТСЯ ДО него и остаётся живой при утрате ack. Защита: (i) строгое правило — отсутствие ack НИКОГДА не трактуется как «не было» само по себе (H76-DV-10 rev. C): witness G жив → Case B (fail-closed); witness G отсутствует при целой цепочке → Case A/E (доказано never-acked — ack не мог быть записан по порядку протокола); (ii) witness — запись-предшественник во ВТОРОМ месте (H76-DV-11 rev. C) — маскировка требует доступа к ОБОИМ местам; (iii) полная защита (внеузловой anchor) — ЗАПРЕЩЕНА в v1 (нет сети) и отнесена к будущему владельческому решению OD-H76-9 (режим R). Граница защиты задокументирована ЧЕСТНО |
| **fallback-маскировка потерь** (ревизия Correction C) | fallback ТОЛЬКО при доказательстве never-acked (Case A/E: witness-цепочка цела до G−1 И witness G отсутствует — по порядку записи ACK_COMMIT невозможен без WITNESS_PREPARE); witness G без ack → Case B → H76-B-31 (НЕ fallback); metadata-манифест и witness-запись без ACK_COMMIT НЕ являются подтверждением; все прочие подслучаи → H76-B-31/32/33 |
| **маскировка потери через orphan-сегменты** | orphan'ы (за границей ack) не загружаются, не смешиваются с историей, перечисляются в отчёте; принятие хвоста без ack И без доказательства запрещено |
| **нарушение исходного порядка EJ** (NEW — Correction B) | порядок воспроизводится ТОЛЬКО конкатенацией сегментов по record_index; H76-C-4/H76-B-22 — перестановка/дыра/дубль → BLOCKED; никакой сортировки по kind/времени/типу события/фазе (ТЗ Correction B §2.2) |
| чужой прогон / смешение конфигураций | run_identity бит-в-бит (ledger.recover), config identity якоря (H76-C-11), genesis-семантика |
| подмена через metadata-якоря | ВСЕ производные якоря перепроверяются replay'ем; расхождение → BLOCKED; metadata не содержит payload'ов |
| snapshot-маскировка потерь | снимок привязан binding-дайджестами к границе confirmed_boundary; полный replay обязателен; устаревший/«из будущего» снимок → BLOCKED |
| **молчаливая переинициализация/очистка хранилища** (NEW — Correction C) | пустое хранилище при неизвестной истории → RECOVERY_BLOCKED (H76-B-34); пустой корень при живой witness-цепочке (вкл. witness-000000) → RECOVERY_BLOCKED (H76-B-35 — стирание доказано независимым следом); автоматический RECOVERED_EMPTY удалён; явная владельческая инициализация (intent INITIALIZE_NEW + владельческая запись решения) — единственный легальный путь к пустому хранилищу; в режиме N ограничение честно зафиксировано (различение недоказуемо — только владельческая декларация) |
| witness-угрозы (Correction B, rev. C) | witness-записи write-once + штамп + независимая цепочка prev_witness_sha256 от witness-000000; witness G без ack G → Case B → H76-B-31 (fail-closed, НЕ подтверждение); ack G без witness G → Case C → H76-B-32 (потеря доказательства обнаружена); недоступность witness-каталога (режим F) → H76-B-31 (верификация ack-цепочки невозможна); witness-каталог вне корня хранилища — владелец обеспечивает права/резервирование (обязательная дисциплина режима F) |
| утечка через хранилище | в записях нет секретов; H7.6 не читает окружение; пути — только явно переданные (включая witness-каталог) |
| сеть | отсутствует по построению; AST-гейты запрещают socket/urllib/http — **внеузловой anchor (режим R) невозможен в v1** |
| код-инъекция через файлы | только canonical JSON; никаких exec/eval/pickle |
| несанкционированный доступ ОС | рекомендации владельцу: каталоги 0700, файлы 0600 (включая witness-каталог); H7.6 права не меняет |

## 5. ЗАПРЕТЫ КОДА НОВОГО ПАКЕТА (сохранено)

Запрещены к импорту/использованию в production-модулях H7.6:
`socket`, `urllib`, `http`, `requests`, `subprocess`, `threading`,
`multiprocessing`, `asyncio`, `random` (в вычислениях identity),
`pickle`, `shelve`, `eval`/`exec`.

Разрешены: `json`, `os` (пути/дескрипторы/fsync), `tempfile`,
`hashlib`, `typing`, H2 validators, публичные API принятых пакетов.
Системное время — только для меток владельца вне identity; системное
время НИКОГДА не используется как доказательство порядка
записей/подтверждений (порядок — flush_generation и content-хеш
цепочки из содержимого).

Тесты H7.6 (будущие, roadmap R8) обязаны: маркировать fault-фикстуры,
не использовать sleep/сети/системных часов, не подменять реестры
принятых слоёв, не ослаблять существующие тесты.

## 6. ГРАНИЦЫ ОПЕРАЦИЙ H7.6 НАД ПРИНЯТЫМИ СЛОЯМИ (БЕЛЫЙ СПИСОК —
сохранён)

Разрешены ТОЛЬКО вызовы:

* EJ/PJ/AJ: `all_records()`, `count()`, `count_for()`, `last_record()`,
  `digest()`, `digest_for()`, `verify_record()`, `verify_digest()`,
  `verify_continuity()`, `journal_for()`, `records_of_kind()`,
  `rebuild_payload()`; restore-метод — ратифицируемое ДОБАВЛЕНИЕ
  (OD-H76-1);
* H7.5: `ExecutionCompositionRoot` (создание владельцем),
  `engine.recover()`, `engine.incomplete_fills()`,
  `engine.recovery_status`, `engine.resolve_incomplete_fill()` (только
  из RecoverySession), `open_recovery_session()`, `RecoverySession.run()`,
  `resume_delivery_after_owner_review()`, свойства диагностики;
* H7.3.1: `vpm.recover()`, `vpm.recovery_status`, `state_snapshot()`,
  `epoch_floor()`, `confirmed_watermark()`, `applied_watermark()`,
  `reset_version_anchor()`, `position_view()`, `portfolio_view()`,
  `is_applied()`, `transition_for()`, re-registration слотов (OD-H76-2);
* H7.4: `AuditLedger` (создание владельцем), `ledger.recover()`,
  `ledger.recovery_status`, `observe_many()`, `reconcile()`,
  `verify_chain()`, `checkpoint()`, `audit_records()`,
  `audit_digest()`, `last_audit_sha256()`, `config_sha256`;
* glue: `ExecutionAuditCoordinator` (создание), `deliver()`, свойства
  state/watermark/quarantine_reason/last_reconcile_status.

Запрещено: любые приватные атрибуты; любые мутации состояния слоёв в
обход публичных API; вызов `vpm.recover()` вне RecoverySession/протокола
(ED-30-кардинальность); вызов `ledger.recover()` вне протокола
восстановления; любая интерпретация синтетического RESET_CLEARING
decision-ключа как обычного торгового decision (дополнительные проверки
поверх принятых контрактов вводить запрещено).

## 7. БЕЗОПАСНОЕ ПРОДОЛЖЕНИЕ РАБОТЫ (сохранено)

После RECOVERY_COMPLETE продолжение работы выполняется ТОЛЬКО
существующими владельческими механизмами и гейтом RESUME
(RECOVERY_STATE_MACHINE §2.9); несовместимость рантайм-продолжения
эпох зафиксирована (OD-H76-3) и до ратификации честно блокирует
функциональное продолжение при сохранении полной верификационной
функциональности.

## 8. ОСВЕДОМЛЕНИЕ О НЕСОВМЕСТИМОСТЯХ (rev. Correction B)

Зафиксированные несовместимости (НЕ исправляются в рамках H7.6 Stage 0,
предложены к отдельному владельческому решению):
1. restore API журналов отсутствует (OD-H76-1);
2. публичный метод re-registration слотов отсутствует (OD-H76-2);
3. продолжение stream_epoch после полного рестарта не поддержано
   принятым рантаймом (OD-H76-3);
4. «избыточные» требования односторонней проверки в отдельных
   формулировках документации Stage 0 исправлены В ДОКУМЕНТАЦИИ H7.6;
   сами защищённые слои изменений не требуют;
5. **(Correction B, rev. C)** witness-режим F требует владельческого
   каталога ВНЕ корня хранилища и владельческой дисциплины резервного
   копирования (OD-H76-9/11); в режиме F witness-каталог — ОБЯЗАТЕЛЬНЫЙ
   элемент восстановления (верификация ack-цепочки включает
   witness-связки) — его потеря → H76-B-31 (fail-closed); без witness
   (режим N) автоматический fallback недоказуем (H76-B-31 — fail-closed
   по дизайну, ТЗ Correction B §3.4 / Correction C §4);
6. **(Correction B, rev. C)** защита от СОГЛАСОВАННОГО удаления ack И
   witness-записи последнего цикла в ОБОИХ местах хранения и от потери
   ОБОИХ мест целиком — вне возможности v1; полная защита требует
   внеузлового/внешнего anchor (запрещён в v1 — нет сети) или
   вне-полосного владельческого учёта; граница задокументирована
   честно (§4, STORAGE_DESIGN §3.6/§3.8);
7. **(Correction C)** различение «новое хранилище» / «полностью
   стёртое хранилище» в режиме N недоказуемо средствами H7.6 (оба
   места пусты — локальная неразличимость хранилища целиком);
   компенсация — явная владельческая декларация (intent + запись
   решения) и код H76-B-34; режим F сокращает границу (witness-000000
   доказывает факт инициализации).
