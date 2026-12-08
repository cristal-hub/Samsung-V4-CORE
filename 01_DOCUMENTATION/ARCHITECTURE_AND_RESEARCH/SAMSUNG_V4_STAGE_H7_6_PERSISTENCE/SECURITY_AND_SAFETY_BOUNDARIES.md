# SAMSUNG V4 CORE — H7.6 — STAGE 0 — CORRECTION A
# SECURITY_AND_SAFETY_BOUNDARIES.md — ГРАНИЦЫ БЕЗОПАСНОСТИ И
# БЕЗОПАСНОГО ПОВЕДЕНИЯ
# (ИСПРАВЛЕННАЯ РЕДАКЦИЯ: Correction A — обоснование защиты от
#  повторного Fill; Correction D — угрозы metadata-подмены)

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 Stage 0 — Architecture Design — **CORRECTION A**
(документ 10 из 14)
**Базовый commit:** `0d29299fd57bbbe8eeb6bfd1f3908dadf1aebe46` (main)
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
   синтетический `reset_clearing_decision_key` — Correction B) не
   затрагивается; storage-штампы — отдельный уровень вне identity
   (H76-DV-7);
5. Никто из принятых пакетов не импортирует H7.6.

## 3. ИНВАРИАНТЫ ДАННЫХ (rev. Correction A)

| Инвариант | Механизм H7.6 |
|---|---|
| Исторические записи не переписываются | write-once сегменты; restore verbatim; фазовое разбиение EJ — разбиение ПО СЕГМЕНТАМ, не изменение записей; миграции additive |
| Повторный replay не создаёт дубликаты | дедуп Ledger `(layer, record_sha256)`; dedup-ключ движка `(rid, epoch, decision_sha256)`; VPM state_registry; K2a-перепроверка |
| Повторное применение Fill не допускается | те же четыре механизма + (Correction A) фазовый порядок сброса H76-DV-1 rev. A: PJ-переход не становится durable без EJ fill_created, EJ fill_applied — без PJ-перехода; metadata-ack подтверждает CP ЦЕЛИКОМ — «полуциклы» в durable-мир не попадают |
| RESET и epoch boundaries сохраняются | журналы никогда не усечены (в т.ч. RESET); epoch floor/anchors восстанавливаются replay'ем; синтетический RESET-ключ — часть принятого контракта, не связывается с fill-свидетельствами (Correction B); гейт H76-C-9 |
| Позиция не восстанавливается «как применённая» без PJ-перехода | гейт H76-C-5a (двусторонний, Correction C): EJ fill_applied без identity-равного PJ-перехода → RECOVERY_BLOCKED (H76-B-21) |
| Любая неоднозначность восстановления → fail-closed | RECOVERY_BLOCKED, словарь H76-B-*; запрет BLOCKED→COMPLETE |
| Никакого автоматического включения EXECUTION | H7.6 не трогает ExecutionConfig; якорное равенство `execution_config_sha256`; H7.6 не содержит кода активации |

PI-2 (глобальный порядок EJ↔PJ) остаётся NOT COVERED; H5
singleton-run equivalence остаётся NOT PROVEN — H7.6 не заявляет их
закрытие (гейты H76-C-5a/5b/5c — якорная связность содержимого, а не
межжурнальный порядок; формулировка дословно сохранена в OVERVIEW §11).

## 4. МОДЕЛЬ УГРОЗ ХРАНИЛИЩА (rev. Correction D)

| Угроза | Защита |
|---|---|
| скрытая правка задним числом | write-once + content_sha256 + независимый перерасчёт record_sha256/segment_digest при каждой загрузке + сегментная цепочка |
| частичная запись при краше | atomic os.replace + fsync файла + dir-fsync; orphan .tmp детектируются и никогда не читаются |
| подмена/вставка/удаление сегмента | prev_segment_digest-цепочка + монотонность поколений + якоря metadata + continuity |
| **подмена/удаление metadata или её подделка** (Correction D) | content_sha256-штамп; prev_metadata_sha256-цепочка от GENESIS; монотонный flush_generation; разрешение ВСЕХ ссылок манифеста; ветвление/разрыв → BLOCKED; присутствующий повреждённый файл = пост-ack вмешательство → BLOCKED (fallback запрещён); порядок — только по содержимому, системное время НЕ используется |
| **fallback-маскировка потерь** (Correction D) | fallback ДОПУСТИМ только при отсутствующем файле metadata (D-1) и ТОЛЬКО после полной верификации предыдущей истории; все прочие подслучаи → BLOCKED |
| **маскировка потери через orphan-сегменты** | orphan'ы (за границей ack) не загружаются, не смешиваются с историей, перечисляются в отчёте; принятие хвоста без ack запрещено |
| чужой прогон / смешение конфигураций | run_identity бит-в-бит (ledger.recover), config identity якоря (H76-C-11), genesis-семантика |
| подмена через metadata-якоря | ВСЕ производные якоря перепроверяются replay'ем; расхождение → BLOCKED; metadata не содержит payload'ов |
| snapshot-маскировка потерь | снимок привязан binding-дайджестами к ПОДТВЕРЖДЁННОЙ границе; полный replay обязателен; устаревший/«из будущего» снимок → BLOCKED (Correction A) |
| утечка через хранилище | в записях нет секретов; H7.6 не читает окружение; пути — только явно переданные |
| сеть | отсутствует по построению; AST-гейты запрещают socket/urllib/http |
| код-инъекция через файлы | только canonical JSON; никаких exec/eval/pickle |
| несанкционированный доступ ОС | рекомендации владельцу: каталог 0700, файлы 0600; H7.6 права не меняет |

## 5. ЗАПРЕТЫ КОДА НОВОГО ПАКЕТА (сохранено)

Запрещены к импорту/использованию в production-модулях H7.6:
`socket`, `urllib`, `http`, `requests`, `subprocess`, `threading`,
`multiprocessing`, `asyncio`, `random` (в вычислениях identity),
`pickle`, `shelve`, `eval`/`exec`.

Разрешены: `json`, `os` (пути/дескрипторы/fsync), `tempfile`,
`hashlib`, `typing`, H2 validators, публичные API принятых пакетов.
Системное время — только для меток владельца вне identity; **(Correction
D) системное время НИКОГДА не используется как доказательство порядка
записей/подтверждений** (порядок — flush_generation/prev-цепочка из
содержимого).

Тесты H7.6 (будущие, roadmap R7) обязаны: маркировать fault-фикстуры,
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
восстановления; **(Correction B) любая интерпретация синтетического
RESET_CLEARING decision-ключа как обычного торгового decision**
(дополнительные проверки поверх принятых контрактов вводить запрещено).

## 7. БЕЗОПАСНОЕ ПРОДОЛЖЕНИЕ РАБОТЫ (сохранено)

После RECOVERY_COMPLETE продолжение работы выполняется ТОЛЬКО
существующими владельческими механизмами и гейтом RESUME
(RECOVERY_STATE_MACHINE §2.9); несовместимость рантайм-продолжения
эпох зафиксирована (OD-H76-3) и до ратификации честно блокирует
функциональное продолжение при сохранении полной верификационной
функциональности.

## 8. ОСВЕДОМЛЕНИЕ О НЕСОВМЕСТИМОСТЯХ (сохранено; дополнено Correction A)

Зафиксированные несовместимости (НЕ исправляются в рамках H7.6 Stage 0,
предложены к отдельному владельческому решению):
1. restore API журналов отсутствует (OD-H76-1);
2. публичный метод re-registration слотов отсутствует (OD-H76-2);
3. продолжение stream_epoch после полного рестарта не поддержано
   принятым рантаймом (OD-H76-3);
4. **(Correction A)** «избыточные» требования односторонней проверки
   в отдельных формулировках документации Stage 0 (см. CHANGELOG CA-2)
   исправлены В ДОКУМЕНТАЦИИ H7.6; сами защищённые слои изменений не
   требуют — их фактические контракты (EXG-3, RESET-протокол) уже
   согласованы с ревизией.
