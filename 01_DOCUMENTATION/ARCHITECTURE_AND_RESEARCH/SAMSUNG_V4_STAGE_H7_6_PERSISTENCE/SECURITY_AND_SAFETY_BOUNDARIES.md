# SAMSUNG V4 CORE — H7.6 — STAGE 0
# SECURITY_AND_SAFETY_BOUNDARIES.md — ГРАНИЦЫ БЕЗОПАСНОСТИ И
# БЕЗОПАСНОГО ПОВЕДЕНИЯ

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 Stage 0 — Architecture Design (документ 10 из 14)
**Базовый commit:** `709343c83c2d15b8b32f6d68782ddbf61826cffb` (main)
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

## 2. ГРАНИЦЫ ЗАВИСИМОСТЕЙ (ТЗ §5.1–§5.3)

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

1. **H7.5 не получает прямую зависимость от H7.4** — сохраняется:
   H7.6 ничего не импортирует В защищённые пакеты; внутри
   `virtual_execution` и `audit_ledger` ничего не меняется; их взаимная
   независимость (ED-19) остаётся;
2. **H7.4 не получает прямую зависимость от H7.5** — сохраняется;
3. **Integration Glue остаётся внешним интеграционным слоем** —
   `execution_audit_glue/` не изменяется; H7.6 ИСПОЛЬЗУЕТ координатор
   как есть (создание/`deliver()`/чтение свойств) и не «знает лучше»;
4. **Source identity остаётся неизменной** — ни одна формула
   (six-field, P-ID, order/fill/transition, genesis, run identity) не
   затрагивается; storage-штампы — отдельный уровень вне identity
   (H76-DV-7);
5. Никто из принятых пакетов не импортирует H7.6: направление
   только «владелец/композиция → H7.6 → публичные API слоёв».

## 3. ИНВАРИАНТЫ ДАННЫХ (ТЗ §5.4–§5.11)

| Инвариант | Механизм H7.6 |
|---|---|
| Исторические записи не переписываются | write-once сегменты; restore verbatim; миграции additive (SCHEMA_VERSIONING §4) |
| Повторный replay не создаёт дубликаты | дедуп Ledger `(layer, record_sha256)`; dedup-ключ движка `(rid, epoch, decision_sha256)`; VPM state_registry; K2a-перепроверка |
| Повторное применение Fill не допускается | те же четыре механизма + порядок сброса H76-DV-1 (исключает «VPM впереди EJ») |
| RESET и epoch boundaries сохраняются | журналы никогда не усечены (в т.ч. RESET); epoch floor/anchors восстанавливаются replay'ем; гейт H76-C-9 |
| Любая неоднозначность восстановления → fail-closed | RECOVERY_BLOCKED, словарь H76-B-*; запрет BLOCKED→COMPLETE |
| Никакого автоматического включения EXECUTION | H7.6 не трогает ExecutionConfig; якорное равенство `execution_config_sha256` обязано включать `execution_enabled=false`-семантику текущей конфигурации владельца; H7.6 не содержит кода активации |

PI-2 (глобальный порядок EJ↔PJ) остаётся NOT COVERED; H5
singleton-run equivalence остаётся NOT PROVEN — H7.6 не заявляет их
закрытие (гейт H76-C-5 — якорная связность содержимого, а не
межжурнальный порядок; формулировка дословно сохранена в OVERVIEW §11).

## 4. МОДЕЛЬ УГРОЗ ХРАНИЛИЩА

| Угроза | Защита |
|---|---|
| скрытая правка задним числом | write-once (перезапись запрещена) + content_sha256 + независимый перерасчёт record_sha256/segment_digest при каждой загрузке + сегментная цепочка |
| частичная запись при краше | atomic os.replace + fsync файла + dir-fsync (обёртка H7.6); orphan .tmp детектируются и никогда не читаются |
| подмена/вставка/удаление сегмента | prev_segment_digest-цепочка + monotonность поколений + якоря metadata + continuity |
| чужой прогон / смешение конфигураций | run_identity бит-в-бит (ledger.recover), config identity якоря (H76-C-11), genesis-семантика |
| подмена через metadata | metadata — производные якоря; ВСЕ перепроверяются replay'ем; расхождение → BLOCKED; metadata не содержит payload'ов |
| snapshot-маскировка потерь | снимок привязан к digest'ам журналов; полный replay обязателен; binding-сверка вскрывает потери |
| утечка через хранилище | в записях нет секретов (журналы их не содержат по контрактам слоёв); H7.6 не читает окружение; пути — только явно переданные |
| сеть | отсутствует по построению (только локальная ФС); AST-гейты нового пакета запрещают socket/urllib/http |
| код-инъекция через файлы | только canonical JSON; никаких exec/eval/pickle; загрузка — json.load строгой структуры |
| несанкционированный доступ ОС | рекомендации владельцу: каталог 0700, файлы 0600, хранилище вне публичных путей; H7.6 права не меняет |

## 5. ЗАПРЕТЫ КОДА НОВОГО ПАКЕТА (ПРОЕКТ AST-ПРАВИЛ, ПРЕЦЕДЕНТ
ПРИНЯТЫХ СЛОЁВ)

Запрещены к импорту/использованию в production-модулях H7.6:
`socket`, `urllib`, `http`, `requests`, `subprocess`, `threading`,
`multiprocessing`, `asyncio`, `random` (в вычислениях identity),
`pickle`, `shelve`, `eval`/`exec`.

Разрешены (минимально необходимые): `json`, `os` (только пути/дескрипторы/
fsync), `tempfile`, `hashlib`, `typing`, H2 validators, публичные API
принятых пакетов. Системное время — только для меток владельца
вне identity (преемственность V-9=B; единственный принятый прецедент
системного времени — `metadata_now_utc()` в run_registry, вне identity).

Тесты H7.6 (будущие, roadmap R7) обязаны: маркировать fault-фикстуры,
не использовать sleep/сети/системных часов, не подменять реестры
принятых слоёв, не ослаблять существующие тесты.

## 6. ГРАНИЦЫ ОПЕРАЦИЙ H7.6 НАД ПРИНЯТЫМИ СЛОЯМИ (БЕЛЫЙ СПИСОК)

Разрешены ТОЛЬКО вызовы:

* EJ/PJ/AJ: `all_records()`, `count()`, `count_for()`, `last_record()`,
  `digest()`, `digest_for()`, `verify_record()`, `verify_digest()`,
  `verify_continuity()`, `journal_for()`, `records_of_kind()`,
  `rebuild_payload()`; **restore-метод — ратифицируемое ДОБАВЛЕНИЕ
  (OD-H76-1)**;
* H7.5: `ExecutionCompositionRoot` (создание владельцем), `engine.recover()`,
  `engine.incomplete_fills()`, `engine.recovery_status`,
  `engine.resolve_incomplete_fill()` (только из RecoverySession),
  `open_recovery_session()`, `RecoverySession.run()`,
  `resume_delivery_after_owner_review()`, свойства диагностики;
* H7.3.1: `vpm.recover()`, `vpm.recovery_status`, `state_snapshot()`,
  `epoch_floor()`, `confirmed_watermark()`, `applied_watermark()`,
  `reset_version_anchor()`, `position_view()`, `portfolio_view()`,
  `is_applied()`, `transition_for()`, re-registration слотов
  (OD-H76-2);
* H7.4: `AuditLedger` (создание владельцем), `ledger.recover()`,
  `ledger.recovery_status`, `observe_many()`, `reconcile()`,
  `verify_chain()`, `checkpoint()`, `audit_records()`,
  `audit_digest()`, `last_audit_sha256()`, `config_sha256`;
* glue: `ExecutionAuditCoordinator` (создание), `deliver()`,
  свойства state/watermark/quarantine_reason/last_reconcile_status.

Запрещено: любые приватные атрибуты (`_records`, `_instances`,
`_chain`, `_dedup_registry`, ...), любые мутации состояния слоёв в
обход публичных API, вызов `vpm.recover()` вне RecoverySession/протокола
(ED-30-кардинальность), вызов `ledger.recover()` вне протокола
восстановления.

## 7. БЕЗОПАСНОЕ ПРОДОЛЖЕНИЕ РАБОТЫ

После RECOVERY_COMPLETE продолжение работы выполняется ТОЛЬКО
существующими владельческими механизмами (подача batch, `deliver()`,
`resume_delivery_after_owner_review()` после recovery-сессии) и гейтом
RESUME (RECOVERY_STATE_MACHINE §2.9): продолжение эпох проверяется по
resume-якорям; несовместимость рантайм-продолжения эпох зафиксирована
(OD-H76-3) и до ратификации честно блокирует функциональное
продолжение при сохранении полной верификационной функциональности.

## 8. ОСВЕДОМЛЕНИЕ О НЕСОВМЕСТИМОСТЯХ

Зафиксированные несовместимости (НЕ исправляются в рамках H7.6 Stage 0,
предложены к отдельному владельческому решению):
1. restore API журналов отсутствует (OD-H76-1) — БЕЗ него полная
   реализация восстановления невозможна;
2. публичный метод re-registration слотов отсутствует (OD-H76-2);
3. продолжение stream_epoch после полного рестарта не поддержано
   принятым рантаймом (OD-H76-3).
