# SAMSUNG V4 CORE — HISTORICAL ENGINE
# HE-P12 — READINESS VALIDATION HARNESS REPORT
## Полный интеграционный прогон через реальные production-компоненты: registry wiring, audit reconciliation, execution safety, profile identity A/B, parameter-effect A/B, deterministic replay, prefix invariance

Document status: отчёт этапа HE-P12, обновлён CORRECTION- и
CORRECTION-2-итерациями (дефекты независимого аудита). Изменены РОВНО
два файла: тестовый модуль
`historical_engine/tests/test_hep12_readiness_harness.py` и этот
отчёт. Ни один существующий файл репозитория сверх этих двух не изменён
(см. §19.10). Git-операции (commit/push/PR/merge) не выполнялись.

---

## CORRECTION SUMMARY (дефекты независимого аудита HE-P12)

**Дефект 1 (D2).** В первой версии D2 использовался общий helper
`_strip_non_semantic(record, frozenset())`, который удалял из сравнения
не только `processing_timestamp`, но и `record_sha256` (плюс
provenance-ключи payload), при этом текст отчёта утверждал, что
исключается только `processing_timestamp`. Исправление: введён узкий
`_strip_processing_timestamp(record)` — удаляется ТОЛЬКО
`processing_timestamp` (не-identity поле контракта V-9=B); сравнение
D2 выполняется по записям ЦЕЛИКОМ: `record_sha256`, payload-хеши
(`signal_sha256`, `decision_sha256`, `verdict_sha256`,
`risk_context_sha256`, `decision_config_sha256`), provenance,
sequence/event_time и все прочие поля СОХРАНЕНЫ. Общий
`_strip_non_semantic` остался ТОЛЬКО в semantic-сравнении P4 (там он
необходим по контракту provenance-хешей, производных от
profile_hash/config_hash) и в D2 не вызывается. Дополнительно: в D2
добавлен шестой слой сравнения EXECUTION (order_not_created префикса),
добавлена проверка идентичности `RunIdentity` двух прогонов, и добавлен
отдельный тест чувствительности механизма сравнения
(`test_hep12_d2_comparison_helper_sensitivity`).

**Дефект 2 (S2).** В первой версии S2 инвентаризировал только
поддерево `historical_engine/` (`Path(__file__).parent.parent`) и
сохранял РАЗМЕР файла (`st_size`) — изменение содержимого при
сохранении размера не обнаруживалось бы. Исправление: инвентаризируется
ВЕСЬ repository root; корень определяется детерминированно подъёмом от
файла модуля (НЕ от рабочей директории) до каталога с документированной
раскладкой + fail-closed маркерами принятых баз H.2/H.3; инвентарь —
`{относительный путь: SHA-256 содержимого}` (размер не используется
вовсе). Добавлен отдельный тест чувствительности инвентаря
(`test_hep12_s2_inventory_sensitivity`, только pytest `tmp_path`),
полный HE-3 цикл сохранён.

**CORRECTION-2 (S2, единственное оставшееся замечание аудита).** В
CORRECTION-1 инвентарь исключал также `.git`
(`INVENTORY_EXCLUDED_COMPONENTS = {"__pycache__", ".pytest_cache",
".git"}`), что выходило за рамки разрешённых исключений исходного
correction-ТЗ. Исправление: `INVENTORY_EXCLUDED_COMPONENTS = frozenset(
{"__pycache__", ".pytest_cache"})` — РОВНО ДВА точных компонента пути;
`.git` ВКЛЮЧЁН в SHA-256 inventory (`.git/HEAD`, `.git/config`,
`.git/index`, `.git/refs/**`, `.git/objects/**` и прочие присутствующие
файлы VCS — часть проверяемого дерева repository root; инвентарь не
ограничен tracked-файлами, скрытые файлы не исключаются; граничные
имена вида `my__pycache__data.txt` по-прежнему НЕ исключаются).
Sensitivity-тест расширен до 11 пунктов (включая: содержимое `.git`
включается; изменение содержимого файла внутри `.git` обнаруживается;
`.git` отсутствует в `INVENTORY_EXCLUDED_COMPONENTS`) — искусственная
структура `.git` создаётся исключительно внутри pytest `tmp_path`,
реальный `.git` проекта не изменяется. Полный HE-3 цикл повторно
выполнен с `.git` в инвентаре: added=NONE, removed=NONE, changed=NONE —
Git-метаданные во время цикла не изменяются, никакие обходные
исключения не потребовались и не вводились.

Прочие кейсы (P1-P5, N1-N3, D1, S1, S3) НЕ изменялись; их повторный
запуск в составе целевого и регрессионного прогонов подтвердил ранее
заявленные результаты без отклонений.

---

## 19.1. Baseline

| Item | Value |
| --- | --- |
| Repository | `cristal-hub/Samsung-V4-CORE`, branch `main` |
| Исходный HEAD (первичная итерация) | `f85c08743591803c2bed45a7e28a6e2526e8bf78` — VERIFIED (diff vs `557fd5fd` = только HE-P11 v1.1, SHA файла `ace32959…` совпал с поставкой коррекции) |
| Baseline CORRECTION-итерации | `bd894840a3aa6d5255f2d6026823aa0f06769494` — VERIFIED (commit добавляет ровно два файла поставки HE-P12; SHA обоих совпали с поставкой: `35bdda48…`, `89c5bbde…`; дерево чистое) |
| Baseline CORRECTION-2-итерации | `2b3aafbd4fca6fc32fb63eeea33b34317456f80e` — VERIFIED (commit содержит ровно два файла поставки CORRECTION-1; SHA обоих совпали с поставкой: `7d0b3573…`, `cf6d19cc…`; дерево чистое) |
| Python | **3.12.16** (CPython). ПРИМЕЧАНИЕ: команда ТЗ `py -3.11` невоспроизводима в этом окружении — Python 3.11 отсутствует; фактический интерпретатор указан честно, другой интерпретатор не выдавался за 3.11. Это то же семейство окружения, что и HE-P11 §3.3 (Linux/3.12.16) |
| pytest | 9.0.2 |
| OS | Linux 5.10.134-013.15.kangaroo.al8.x86_64 x86_64 |
| Рабочая копия тестов | scratch-копия (вне репозитория), `PYTHONDONTWRITEBYTECODE=1`, `-p no:cacheprovider` — репозиторий без артефактов |
| Baseline protected SHA manifest | первичная итерация: 1010 tracked-файлов; CORRECTION: 1012 на `bd894840`; CORRECTION-2: 1012 tracked-файлов зафиксированы на baseline `2b3aafbd`; байт-идентичность подтверждена (§19.10) |

---

## 19.2. API map

Все интерфейсы из списка ТЗ §4 проверены по исходникам текущего HEAD;
отклонений имён от HE-P11 §15.5 не обнаружено. Использованы:

| API | Source path | Использование в harness |
| --- | --- | --- |
| `BlockRegistry.register` / `load_catalog_document` / `load_catalog_into_registry` | `block_registry` (H.2) | fixture-каталог + 4 принятые записи H.2 production-блоков (16 ключей) |
| `register_production_executors` | `historical_engine/production_blocks/__init__.py` (возвращает `ExecutiveBlockRegistry`) | единая регистрация `RUNTIME_TEST_EXECUTORS` + 4 production executors |
| `RUNTIME_TEST_EXECUTORS` | `runtime_test_blocks` (корень H.3) | fixture-исполнители принятого контура |
| `DefinitionDocument.from_mapping`, `ParameterProfile.from_mapping`, `validate_profile`, `build_passport` | `strategy_definitions/model.py`, `parameter_profiles`, `strategy_passports/builder.py` | применяются внутри `VirtualIntegrationBuilder.build`/`RuntimeAssembler.assemble` (напрямую не вызывались — сборка идёт штатным путём) |
| `vp.build_policy` | `virtual_position` | `build_position_policy()` принятого fixture (импортирован из `test_he4_results`) |
| `RiskProfile` | собирается сборщиком из `risk_constraints` конфигурации | владелец-конфигурация принятого контура |
| `canonical_sha256` | `validators/canonical.py` | основа всех digests/hashes (используется контрактом) |
| `HistoricalDataSource.load` | `historical_engine/data_source.py` | загрузка синтетических CSV (через принятый `build_real_dataset`) |
| `VirtualRunConfig` | `historical_engine/virtual_integration.py:206` | `@dataclass(frozen=True)`; поля `execution_enabled` НЕ существует (N2) |
| `VirtualIntegrationBuilder.build` | `virtual_integration.py:496` (fallback реестров `:501-512` — предмет N1) | сборка HE-3 с явными registry (P1) и без них (N1) |
| `VirtualHistoryRunner.run` / `finalize_audit` | `virtual_integration.py:947` / `:976` (→ `reconcile_layers`) | полный прогон + RECONCILED-сверка (P2) |
| `HistoricalRunSources.from_virtual_integration` | `historical_engine/results.py:926+` | публичная фабрика источников сбора |
| `HistoricalRunResultsCollector.collect` | `historical_engine/results.py` | сбор результата HE-4 (P3/P4/P5/N3/D1) |
| journal `.all_records()` / `.digest()` | `decision_engine/decision_journal.py:159/:199`; `signal_interpretation/journal.py`; `risk_gate/journal.py`; execution/position journals | сравнения D1/D2, семантика P4/P5 |
| `execution_trace()` | `strategy_runtime/instance.py:773` (в поставке H.3) | доказательство участия блоков P1 (`block_outputs`) |
| `detailed_report()` | HE-4 result | (не требовался: section-доступа достаточно) |
| `RunIdentity` | `audit_ledger/model.py:200+` (12 upstream-полей + `run_identity_sha256`) | P4/P5 identity-различия |
| `AssemblyError` | `runtime_orchestration/errors.py` | N1 fail-closed |
| Принятые fixture-конструкторы | `test_he4_results.py` (контур: `make_definition_mapping`, `make_profile_mapping`, `build_real_dataset`, `build_position_policy`, `BINDINGS_ONE`, `DECISION_CONDITION_BINDINGS`, `RISK_CONSTRAINTS`, `RISK_PROFILE_ID`, `RISK_POLICY_VERSION`, `EXECUTION_POLICY_VERSION`, `PRICE_SOURCE`); записи H.2 блоков — `test_hep3_bar_range`, `test_hep5_candle_body`, `test_hep7_volume_value`, `test_hep9_candle_direction` | НЕ копировались слепо — импортированы как принятые (прецедент: `test_hep9_computation_pack` импортирует те же конструкторы) |

Образцы: `test_hep3_bar_range.py` (полный smoke с владельческими
registry: `test_hep3_30`; детерминизм: `test_hep3_31`; AST: `test_hep3_32`),
`test_hep9_computation_pack.py` (регистрация 4 блоков),
`test_he3_virtual_integration.py` (`t06` — execution semantics,
`t07` — audit, `t11` — без системного времени, `t12` — контракт
конфигурации), `test_he4_results.py` (`run_and_collect`, profitability),
`test_d_scoring.py` (`test_D01/D02/D03` — семантика порога),
`test_g_params_profiles.py` (`test_G01/G04/G09` — потребление/identity).

---

## 19.3. Implementation scope

- Единственный новый тестовый модуль:
  `historical_engine/tests/test_hep12_readiness_harness.py`.
  Первичная итерация: 1170 строк, 13 тестов. CORRECTION-итерация:
  **15 тестов** (добавлены две sensitivity-проверки; правки только
  D2 и S2). Отчёт — второй разрешённый файл.
- Список тестовых функций (после CORRECTION):
  1. `test_hep12_p1_production_registry_wiring_and_participation`
  2. `test_hep12_p2_audit_reconciliation_all_layers`
  3. `test_hep12_p3_execution_disabled_zero_orders_zero_fills`
  4. `test_hep12_p4_profile_identity_ab`
  5. `test_hep12_p5_parameter_effect_ab_full_run`
  6. `test_hep12_n1_missing_registries_fail_closed`
  7. `test_hep12_n2_virtual_run_config_contract`
  8. `test_hep12_n3_profitability_unavailable`
  9. `test_hep12_d1_deterministic_replay`
  10. `test_hep12_d2_prefix_invariance` *(CORRECTION: переработан)*
  11. `test_hep12_d2_comparison_helper_sensitivity` *(CORRECTION: новый)*
  12. `test_hep12_s1_ast_safety_of_harness_module`
  13. `test_hep12_s2_filesystem_safety` *(CORRECTION: переработан)*
  14. `test_hep12_s2_inventory_sensitivity` *(CORRECTION: новый)*
  15. `test_hep12_s3_no_system_time_or_randomness`
- Production-код, контракты, каталоги, определения, профили, конфигурации,
  существующие тесты и фикстуры: БЕЗ ИЗМЕНЕНИЙ (подтверждение §19.10).
- Изоляция: каждый полный прогон получает собственные registry
  (`_fixture_plus_production_spec_registry` + `_owner_executive_registry`),
  собственные integration/ledger и свежий collector; скрытых глобальных
  состояний нет.

---

## 19.4. Результаты по каждому кейсу

Целевой запуск (CORRECTION-итерация; первичная итерация: 13 passed
in 2.31s после двух итераций правок только нового файла):

```
python3 -m pytest -p no:cacheprovider -q historical_engine/tests/test_hep12_readiness_harness.py
15 passed in 2.42s
```

### P1 — Production registry wiring + реальное участие блоков — **PASS**

- Тест: `test_hep12_p1_production_registry_wiring_and_participation`.
- Факт: registry собраны публичным путём (`BlockRegistry(allow_fixtures=True)`
  с fixture-каталогом + 4 принятые записи H.2, `fixture=False`;
  `register_production_executors` для `RUNTIME_TEST_EXECUTORS` +
  `BAR_RANGE_EXECUTOR`, `CANDLE_BODY_EXECUTOR`, `VOLUME_VALUE_EXECUTOR`,
  `CANDLE_DIRECTION_EXECUTOR`; счётчик исполнителей = 7). Прогон:
  `DELIVERED 8/8`, аудит 5/5 `RECONCILED`.
- Доказательство участия: `execution_trace()` реального RuntimeInstance —
  на КАЖДОМ из 8 событий `block_outputs` содержат все 4 instance_id
  (`bar_range_r1`, `candle_body_r1`, `volume_value_r1`,
  `candle_direction_r1`) + 3 fixture-блока; значения совпали с
  НЕЗАВИСИМЫМ пересчётом из raw OHLCV баров набора: `bar_range=high-low`
  (=3.0), `candle_body=|close-open|` (=1.0), `volume_value=volume`,
  `candle_direction=sign(close-open)` (=1.0) — пересчёт в тесте не
  использует код блоков (формулы — из принятых спецификаций блоков).
  Подмена outputs вручную исключена: значения получены из trace
  реального прогона и совпали с пересчётом на всех 8 событиях.
- Источник контракта: `strategy_runtime/instance.py:529` (`block_outputs`
  в trace); `candle_direction.py:184` (знак +1.0/0.0/-1.0).
- Ограничения: participation доказан для 8 событий одного
  синтетического набора (минимальная конфигурация по ТЗ §4.1).

### P2 — Real audit reconciliation — **PASS**

- Тест: `test_hep12_p2_audit_reconciliation_all_layers`.
- Факт: `finalize_audit()` вернул РОВНО 5 слоёв
  `{'DECISION_STREAM', 'SIGNAL', 'RISK', 'POSITION', 'EXECUTION'}` —
  РОВНО `RECONCILED` по каждому (состав сверён с
  `VirtualIntegration.layer_journals`, `virtual_integration.py:416-424`;
  «RECONCILED×5» HE-P11 подтверждён фактическим составом).
- Согласованность журналов: DECISION_STREAM/SIGNAL/POSITION — по записи
  на событие (8/8/8 = delivered); RISK = числу ENTRY_CANDIDATE (7);
  EXECUTION = числу `order_not_created` (7). Повторное чтение digest —
  стабильно. `audit_summary()`: `RECOVERED_EMPTY`, координатор
  `RECONCILED`, `ledger_chain_count >= Σ journal_counts`.
- Искусственные записи исключены: журналы получены только из реального
  прогона; количества выведены из delivered-событий.

### P3 — Execution disabled / zero orders / zero fills — **PASS**

- Тест: `test_hep12_p3_execution_disabled_zero_orders_zero_fills`.
- Факт: `integration.execution_enabled is False`;
  `execution_config.execution_enabled is False`; snapshot:
  `order_count == 0`, `fill_count == 0`, `pending_orders() == ()`;
  в execution-журнале НЕТ `order_created`/`fill_created`/`fill_applied`;
  отказы — только `order_not_created` с причиной
  **`EXECUTION_NOT_PERMITTED`** (штатный контракт; новых reason codes не
  вводилось); RiskGate реально работал (PERMITTED по каждому из 7
  ENTRY_SIGNAL); позиции — только `advance_confirmation`, статус FLAT
  через публичный `VpmPositionStateSource`.
- Граница утверждения (ТЗ §7): ноль ордеров доказывает безопасность
  ОТКЛЮЧЁННОГО виртуального контура и отсутствие побочных эффектов,
  а НЕ корректность исполнения (исполнение не запускалось).

### P4 — Profile Identity A/B — **PASS** (identity plumbing, НЕ parameter-effect)

- Тест: `test_hep12_p4_profile_identity_ab`.
- Конфигурация: Profile A = принятый fixture-профиль
  (`he3_contour_profile`/`1.0.0`); Profile B = РОВНО те же параметры,
  отличаются ТОЛЬКО `profile_id`=`hep12_identity_profile_b`,
  `profile_version`=`2.0.0` (identity-метки, не торговые параметры).
  Два НЕЗАВИСИМЫХ полных прогона, ОДИН `execution_run_id` (протокол
  «runs differ only by profile», HE-P11 §11).
- Факт: оба `DELIVERED 8/8`, аудит 5/5 `RECONCILED`;
  RunIdentity (section A) различается РОВНО в
  `{profile_id, profile_version, profile_hash}` (+ производный
  `run_identity_sha256`); примечание: `config_hash` НЕ различается —
  Stage A config_hash покрывает strategy ids + normalized params
  (проверено исполнением; фиксируется как факт контракта);
  decision payload каждой записи различается ТОЛЬКО в
  `{decision_sha256, decision_config_sha256}` (производные от
  `profile_hash`: `decision_config.py:138-170` включает profile_hash и
  config_hash); semantic payload (decision, reasons, score, threshold,
  conditions_trace, событийные поля) идентичен во всех 8 записях;
  signal/risk записи семантически идентичны (после исключения
  provenance-хешей по контракту V-9=B); итоговая decision-статистика
  ИДЕНТИЧНА; `result_sha256` РАЗЛИЧАЕТСЯ (RunIdentity входит в payload
  результата — `results.py:860-886`).
- Явное разграничение: этот кейс НЕ доказывает влияние параметров —
  параметры идентичны; эффект см. P5.

### P5 — Parameter-effect A/B на уровне полного прогона — **PASS**

- Тест: `test_hep12_p5_parameter_effect_ab_full_run`.
- **NON-TRADING TEST FIXTURE — NO STRATEGY MEANING**: единственный
  различающийся параметр — `score_threshold` принятого fixture-контура:
  A = 1.5 (accepted fixture, `test_he4_results.PARAMS`), B = 2.5
  (значение принятого unit-теста `test_d_scoring.test_D02`). Никаких
  новых порогов/правил не создано; значения подтверждены исходниками.
- Факт (полный путь HE-3, два реальных прогона):
  1. Потребление: `threshold` в КАЖДОЙ записи решения равен значению
     профиля соответствующего прогона (A: 1.5, B: 2.5; на seq 1 scoring
     не выполнялся — `threshold=None`, `ENTRY_INDETERMINATE` в обоих);
     порог также отражён в signal-записях A.
  2. Одинаковый вход: `score` и `conditions_trace` совпадают
     последовательностям — изменился ТОЛЬКО порог.
  3. Эффект ИЗ СЕМАНТИКИ `score >= threshold` (Q-6, `test_D03`): решения
     различаются РОВНО на 7 из 8 барах (score=weight_counter=2.0:
     1.5≤2.0<2.5): A=`ENTRY_CANDIDATE`, B=`ENTRY_REJECTED` c причиной
     `SCORE_BELOW_THRESHOLD`; на барах с совпадающим
     (score≥1.5)==(score≥2.5) решения идентичны (seq 1).
  4. Слои: A — 7 `ENTRY_SIGNAL` + 7 `PERMITTED`; B — 0 `ENTRY_SIGNAL`,
     0 risk-верdicts; decision-статистика: entry_candidates 7→0,
     entry_rejected 0→7.
  5. Provenance: RunIdentity различается РОВНО в
     `{profile_hash, config_hash}` (+ `run_identity_sha256`);
     `profile_id`/`profile_version` совпадают;
     `decision_config_sha256` различается; `result_sha256` различается.
- Ограничение: эффект доказан для синтетического fixture-значения;
  это НЕ исследование реальной стратегии (уровень 5 §11.1 — owner-gated).

### N1 — Fail-closed без явных registry — **PASS**

- Тест: `test_hep12_n1_missing_registries_fail_closed`.
- Факт: сборка production-definition БЕЗ явных registry завершается
  штатной ошибкой `runtime_orchestration.errors.AssemblyError`
  (fallback fixture-каталог `virtual_integration.py:501-512` НЕ содержит
  production-блоков); текст конкретен: «definition ссылается на
  незарегистрированный блок/версию (bar_range:1.0.0) … зарегистрированные
  block_id: test_const_output, test_last_price_delta,
  test_linear_counter (fail-closed)». Подмена незаметно НЕ произошла.

### N2 — Контракт VirtualRunConfig — **PASS**

- Тест: `test_hep12_n2_virtual_run_config_contract`.
- Факт: `dataclasses.fields(VirtualRunConfig)` НЕ содержит
  `execution_enabled`; конструкция с `execution_enabled=True` даёт
  `TypeError: ... unexpected keyword argument 'execution_enabled'`.
  Поле в текущей архитектуре отсутствует — расхождений с HE-P11 нет.

### N3 — Profitability остаются UNAVAILABLE — **PASS**

- Тест: `test_hep12_n3_profitability_unavailable`.
- Факт: при 0 fills все 6 метрик
  (`realized_pnl`, `win_rate`, `profit_factor`, `max_drawdown`,
  `sharpe_ratio`, `average_trade_return`) —
  `state == 'UNAVAILABLE'`, `value is None` (структурное различие нуля
  и отсутствия данных, `results.py:291-299`); ничего не вычислено из
  сигналов, synthetic fills не создавались.

### D1 — Deterministic replay — **PASS**

- Тест: `test_hep12_d1_deterministic_replay`.
- Факт: два независимых build+run (свежие registry, один dataset, один
  run_id) — идентичные digests decision-журнала и всех 5 слой-журналов;
  `result.as_dict()` идентичен (включая `result_sha256`);
  `audit_summary()` идентична.
- Исключённые поля (обоснование контрактом, ТЗ §10): данным тестом
  исключения НЕ вводятся; `processing_timestamp` исключён из digests
  самим контрактом журналов (V-9=B: `signal_interpretation/journal.py:17-23`,
  `risk_gate/journal.py:92-100` — не-identity поле);
  `result_sha256` по контракту не покрывает wall-clock/пути
  (`results.py:860-866`).

### D2 — Prefix invariance — **PASS** (CORRECTION: сравнение записей ЦЕЛИКОМ)

- Тест: `test_hep12_d2_prefix_invariance`; чувствительность механизма:
  `test_hep12_d2_comparison_helper_sensitivity`.
- Конфигурация: Dataset A — префикс 6 баров (метки 10:00..10:25);
  Dataset B — тот же префикс плюс 2 будущих бара (полный 8 баров,
  10:00..10:35); побаровая идентичность префикса проверена в тесте
  (event_time+OHLCV); граница **T = 2026-01-05T10:25:00Z**; prefix
  length 6; full length 8; идентичность definition/profile/config/run
  identity доказана равенством `RunIdentity` двух прогонов ЦЕЛИКОМ
  (`integration_a.run_identity == integration_b.run_identity`; dataset
  в RunIdentity не входит, различие наборов подтверждено counts
  6 < 8); прогоны изолированные; оба `DELIVERED` (6/6 и 8/8), аудит
  5/5 `RECONCILED`.
- Точный алгоритм сравнения (CORRECTION §3.3): для каждого из ШЕСТИ
  слоёв берутся `all_records()` обоих прогонов; записи прогона B
  фильтруются до границы T по слоевому ключу; последовательности
  сравниваются element-wise ЗАПИСЬ ЦЕЛИКОМ после применения узкого
  `_strip_processing_timestamp` (удаляется ТОЛЬКО `processing_timestamp`):
  - DECISION_STREAM: записи с `event_time <= T` (6 = 6);
  - decision journal: `sequence_number <= 6` (6 = 6);
  - SIGNAL: `payload.sequence_number <= 6` (6 = 6);
  - RISK: `payload.sequence_number <= 6` (5 = 5);
  - POSITION: `payload.state_version <= PREFIX_ROWS+1` — advance-
    подтверждения событий 1..6 (6 = 6);
  - EXECUTION: `order_not_created` с `payload.sequence_number <= 6`
    (5 = 5; audit-only отказы присутствуют в обоих прогонах).
- Сохранённые в сравнении поля: `record_sha256` (хеш записи),
  payload-хеши (`signal_sha256`, `decision_sha256`, `verdict_sha256`,
  `risk_context_sha256`, `decision_config_sha256`), provenance,
  sequence numbers, event_time, decision/signal/risk/position поля —
  все совпали. B действительно содержит записи после границы
  (8 > 6) — префикс реально расширен.
- Единственное исключённое поле — `processing_timestamp` (контракт
  V-9=B: не-identity поле; `signal_interpretation/journal.py:17-23`,
  `risk_gate/journal.py:92-100`); произвольные поля не удалялись;
  `_strip_non_semantic` в D2 не используется (остался только в P4).
- Чувствительность механизма (`test_hep12_d2_comparison_helper_
  sensitivity`, helper-level, без production-изменений и без подмен в
  реальных прогонах): различие ТОЛЬКО `processing_timestamp` не ломает
  сравнение; различие `record_sha256` ломает; различие значимых полей
  (kind, verdict_status, sequence_number) ломает; `record_sha256`
  присутствует в сравниваемом представлении.

### S1 — AST safety — **PASS**

- Тест: `test_hep12_s1_ast_safety_of_harness_module`.
- Факт: AST модуля не содержит запрещённых корней импортов
  (socket/ssl/subprocess/requests/urllib/http/ftplib/telnetlib/smtplib/
  websocket/asyncio/threading/multiprocessing/ctypes/signal/resource/
  secrets/uuid/pickle/marshal/getpass/pty) и опасных вызовов
  (`eval`/`exec`/`compile`/`__import__`/`input`/`open`;
  attribute: `system`/`popen`/`urlopen`/`urandom`/`getenv`/`environ`/
  `kill`/`terminate`/`setuid`/`setgid`/`putenv`).
- Конвенции проекта соблюдены без чрезмерных запретов (чтение принятого
  fixture-каталога и собственного исходника — через `Path.open`/
  `read_text`).

### S2 — Filesystem safety — **PASS** (CORRECTION: весь repository root, SHA-256)

- Тесты: `test_hep12_s2_filesystem_safety` (полный HE-3 цикл);
  `test_hep12_s2_inventory_sensitivity` (чувствительность инвентаря,
  только tmp_path).
- Точный алгоритм (CORRECTION §4.2; CORRECTION-2 §2): корень
  репозитория определяется детерминированно подъёмом от файла модуля
  (НЕ от текущей рабочей директории) до каталога с документированной
  раскладкой + fail-closed маркерами `Samsung_V4_STAGE_H2_INTEGRATED_
  VERIFIED/validators/canonical.py` и `Samsung_V4_STAGE_H3/
  SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/events.py`;
  без маркеров — явная ошибка. Инвентарь = `{относительный путь:
  SHA-256 содержимого}` (hashlib sha256, байт-в-байт) для ВСЕХ файлов
  дерева root — не ограничен tracked-файлами, скрытые файлы не
  исключаются. **Excluded path components: exactly `__pycache__` and
  `.pytest_cache`.** (CORRECTION-2: `.git` ВКЛЮЧЁН в инвентарь —
  `.git/HEAD`, `.git/config`, `.git/index`, `.git/refs/**`,
  `.git/objects/**` и прочие присутствующие файлы VCS являются частью
  проверяемого дерева repository root; CORRECTION-1 исключал `.git`,
  что было устранено как единственное оставшееся замечание аудита.)
  Граничные имена (`my__pycache__data.txt`) НЕ исключаются — проверено
  sensitivity-тестом. Production-код, тесты, документация,
  конфигурации, manifests, отчёты и `.git` инвентаризируются полностью.
- Полный HE-3 цикл (сборка integration → полный исторический прогон →
  `finalize_audit()` → сбор результата HE-4) не изменил repository
  root: инвентарь до/после идентичен — added=NONE, removed=NONE,
  changed=NONE (включая изменения вне `historical_engine/`, изменения
  внутри `.git` и изменения содержимого при сохранении размера) —
  цикл повторно выполнен с `.git` в инвентаре; Git-метаданные во время
  цикла не изменяются, обходные исключения не потребовались. Сани-
  проверка полноты: инвентарь > 900 файлов (весь репозиторий, не
  поддерево ~80 файлов `historical_engine/`) + явные ассерты
  `.git/HEAD` и других `.git`-файлов присутствуют в инвентаре.
  Датасеты — только в pytest `tmp_path`; тест проверяет, что tmp-
  каталог НЕ находится внутри корня репозитория.
- Чувствительность инвентаря (CORRECTION-2 §3, tmp_path мини-реплика,
  11 пунктов): (1) изменение содержимого при прежнем размере
  (‘aaaa’→‘bbbb’) — обнаружено; (2) новый файл — обнаружен; (3)
  удалённый файл — обнаружен; (4) неизменённый файл — остался
  идентичным; (5) изменение в другом каталоге (корень мини-реплики) —
  обнаружено; (6) файл `my__pycache__data.txt` включается (исключения
  — только полные компоненты пути); (7) содержимое точного каталога
  `__pycache__` исключается; (8) содержимое точного каталога
  `.pytest_cache` исключается; (9) содержимое каталога `.git`
  (искусственная структура: `.git/HEAD`, `.git/config`,
  `.git/refs/heads/main`, `.git/objects/ab/cdef` — исключительно
  внутри tmp_path; реальный `.git` проекта не изменяется) — ВКЛЮЧЕНО в
  инвентарь; (10) изменение содержимого файла внутри `.git`
  (`.git/refs/heads/main`: `abcd1234`→`wxyz1234`, тот же размер) —
  обнаружено; (11) `.git` отсутствует в `INVENTORY_EXCLUDED_COMPONENTS`
  (равен ровно `frozenset({"__pycache__", ".pytest_cache"})`).

### S3 — Time/randomness safety — **PASS**

- Тест: `test_hep12_s3_no_system_time_or_randomness`.
- Факт: AST — нет импортов `time`/`datetime`/`random`/`secrets`/`uuid` и
  обращений `.now/.utcnow/.today/.time/.time_ns/.perf_counter(,_ns)/
  .monotonic/.random/.urandom/.uuid4/.seed`; поведенчески (прецедент
  `test_he3_t11`): все `event_time` в `ledger.audit_records()` реального
  полного прогона ∈ меток баров набора. Timestamp-поля владельца —
  фиксированные значения принятого контура (`FIXED_CREATED_AT`);
  production clock abstractions не изменялись.

---

## 19.5. A/B evidence (уровни §11.1 HE-P11 — раздельно)

| Уровень | Статус после HE-P12 | Доказательство |
| --- | --- | --- |
| Profile Identity A/B (уровень 1) | **ДОКАЗАН end-to-end** (новое) | P4: два реальных прогона; RunIdentity diff = {profile_id, profile_version, profile_hash}+производный; семантика идентична; result_sha256 различается |
| Parameter Binding (уровень 2) | доказан ранее (HE-P11) | `test_G04`/`test_G09` + `parameter_profiles/validate.py` (без изменений) |
| Parameter Consumption (уровень 3) | доказан ранее на unit-уровне + **теперь на уровне полного прогона** | P5: `threshold` в каждой записи решения/signal-слоя равен значению профиля; `test_G01` (unit, ранее) |
| Parameter Effect, unit (уровень 4a) | доказан ранее | `test_D01` vs `test_D02` vs `test_D03` (без изменений) |
| Parameter Effect, full-run (уровень 4b) | **ДОКАЗАН** (новое — недостающее звено) | P5: переклассификация РОВНО по `score>=threshold` на 7/8 барах; статистика 7→0 candidates; risk/signal слои отражают эффект |
| Real Strategy A/B (уровень 5) | НЕ выполнялся — owner-gated | требует реального definition/profile от владельца (HE-P11 §14); синтетикой не подменялся |

## 19.6. Safety evidence

- execution disabled: `integration.execution_config.execution_enabled is
  False` (тройной механизм HE-3; P3) + поле `execution_enabled` в
  конфигурации не существует (N2);
- zero orders / zero fills: snapshot 0/0, journals без
  order_created/fill_*; отказы только `EXECUTION_NOT_PERMITTED` (P3);
- no broker calls / no network / no subprocess: S1 AST по всему модулю;
- no real money / no account interaction: нет брокерских SDK, ордеров,
  учётных записей (S1 + архитектура HE-3);
- no automatic activation: активация — только явный
  `RuntimeLifecycleController.activate` внутри штатной сборки; execution
  включить невозможно (P3/N2);
- каждый положительный прогон завершён `finalize_audit()` — 5/5
  `RECONCILED` (P2; fail-closed при любом не-RECONCILED).

## 19.7. Determinism

- D1: см. §19.4; digests идентичны (decision + 5 слоёв), результат HE-4
  идентичен байт-в-байт (canonical payload), включая `result_sha256`.
- Исключения полей: только контрактные (V-9=B `processing_timestamp` в
  journal digests; wall-clock/пути в `result_sha256`); иных исключений
  нет; сравнение D2 — полные записи.

## 19.8. Prefix invariance (CORRECTION: точный протокол сравнения)

- T = `2026-01-05T10:25:00Z` (метка 6-го бара; сетка conftest 10:00+5·i);
  prefix = 6 баров; full = 8 баров (тот же префикс + 2 будущих бара);
  побаровая идентичность префикса проверена (event_time+OHLCV).
- Идентичность конфигурации: `RunIdentity` прогонов A/B равен ЦЕЛИКОМ
  (definition/profile/config/run identity; dataset в RunIdentity не
  входит).
- Сравненные журналы (шесть слоёв, последовательностями записей, не
  агрегатами): DECISION_STREAM (event_time ≤ T: 6=6), decision journal
  (sequence ≤ 6: 6=6), SIGNAL (payload sequence ≤ 6: 6=6), RISK
  (payload sequence ≤ 6: 5=5), POSITION (payload state_version ≤ 7:
  6=6), EXECUTION (order_not_created, payload sequence ≤ 6: 5=5).
  Результат: НИ ОДНО отличие в записях префикса.
- Исключённые поля: ТОЛЬКО `processing_timestamp` (контракт V-9=B).
  `record_sha256` и все payload-хеши/provenance СОХРАНЕНЫ в сравнении
  (CORRECTION исправляет несоответствие первой версии, где общий helper
  удалял также `record_sha256`); чувствительность механизма доказана
  отдельным тестом. Сравнение записей ЦЕЛИКОМ, не агрегатами.

## 19.9. Regression (Phase 5)

Команды (по одной на пакет — контракт per-package invocation, HE-P11
§3.3 operational finding; пакеты НЕ объединялись):

```
PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -p no:cacheprovider -q <package>
```

| Package | Результат HE-P11 §3.3 | После HE-P12 (первичная) | После CORRECTION | После CORRECTION-2 |
| --- | --- | --- | --- | --- |
| historical_engine | 497 passed | 510 passed | 512 passed | **512 passed** (497 + 15 harness; S2 уже с `.git` в инвентаре) in 9.13s |
| Samsung_V4_STAGE_H3 (strategy_runtime) | 150 | 150 passed | 150 passed | 150 passed in 1.55s |
| Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED | 159+1 skipped | 159 passed, 1 skipped | 159 passed, 1 skipped | 159 passed, 1 skipped |
| decision_engine | 180 | 180 passed | 180 passed | 180 passed in 11.58s |
| decision_stream | 62 | 62 passed | 62 passed | 62 passed |
| signal_interpretation | 53 | 53 passed | 53 passed | 53 passed |
| risk_gate | 93 | 93 passed | 93 passed | 93 passed |
| virtual_execution | 312 | 312 passed | 312 passed | 312 passed |
| virtual_position | 207 | 207 passed | 207 passed | 207 passed |
| audit_ledger | 145 | 145 passed | 145 passed | 145 passed |
| execution_audit_glue | 54 (3 warnings) | 54 passed (3 warnings) | 54 passed (3 warnings) | 54 passed (3 warnings) |
| runtime_orchestration | 85 | 85 passed | 85 passed | 85 passed |
| durable_persistence | 0 collected | 0 collected («no tests ran») | 0 collected | 0 collected |
| **Итого** | 1997 passed / 1 skipped | 2010 passed / 1 skipped / 0 failed | 2012 passed / 1 skipped / 0 failed | **2012 passed / 1 skipped / 0 failed** |

Все пакеты выполнены во всех итерациях; непроверенных пакетов нет;
одиночный запуск harness не выдавался за полную регрессию. Окружение:
см. §19.1 (Python 3.12.16, pytest 9.0.2, Linux 5.10.134-013.15.kangaroo
.al8.x86_64, exit code 0 на всех пакетах; skipped=1 —
Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED; failed=0; errors=0).

## 19.10. Protected architecture

CORRECTION-2-итерация: baseline `2b3aafbd` (1012 tracked-файлов);
изменены РОВНО два разрешённых файла (модуль и этот отчёт). Метод
верификации: SHA-256 каждого tracked-файла сверён с baseline-манифестом
(`git ls-files -z | xargs -0 sha256sum`); сравнение исключает только
два разрешённых файла; дополнительно `git status --porcelain` /
`git diff`. Граница S2-инвентаря шире tracked-манифеста: инвентарь
покрывает все файлы repository root (включая untracked-файлы и `.git`,
исключая ровно `__pycache__`/`.pytest_cache`) — tracked-манифест
дополняет, но не подменяет его.

- Первичная итерация: 1010/1010 blob-vs-worktree BYTE-IDENTICAL
  (метод: SHA-256 рабочего файла == SHA-256 blob HEAD `f85c0874`).
- CORRECTION: baseline-манифест 1012 файлов на `bd894840`; после работ
  все tracked-файлы, КРОМЕ двух разрешённых, byte-identical; новых
  файлов нет; изменения ограничены двумя разрешёнными файлами.
- CORRECTION-2: baseline-манифест 1012 файлов на `2b3aafbd`; после
  работ — тот же результат (см. выше метод).
- Production-код/контракты/каталоги/определения/профили/предыдущие
  отчёты: без изменений во всех итерациях. Дефектов production-кода
  harness не обнаружил (останавливаться не на чем).

## 19.11. Limitations

- Python 3.11 недоступен в окружении — целевые команды выполнены на
  Python 3.12.16 (то же семейство окружения, что HE-P11 §3.3);
  Windows/Python 3.11 прогон владельца не воспроизводился (вне scope).
- CORRECTION-2: Excluded path components: exactly `__pycache__` and
  `.pytest_cache` (технические кеши интерпретатора/раннера, §4.3).
  `.git` включён в SHA-256 inventory и инвентаризируется наравне с
  контентом repository root (в т.ч. `.git/HEAD`, `.git/config`,
  `.git/index`, `.git/refs/**`, `.git/objects/**`); sensitivity-тест
  доказывает включение и детекцию изменений внутри `.git` на
  искусственной структуре в tmp_path; полные прогоны в этом окружении
  не изменяют Git-метаданные. Прочих исключений нет.
- Real Strategy A/B (уровень 5) не выполнялся и не может быть выполнен
  без владельческих решений (реальный definition + реальные параметры,
  HE-P11 §14); синтетическая подмена запрещена.
- Participation блоков доказан на 8 синтетических барах принятого
  fixture-контура (минимальная конфигурация по ТЗ §4.1); это доказывает
  механизм, а не поведение на реальных рыночных данных.
- Parameter-effect доказан на одном параметре (`score_threshold`) и
  одном классе эффекта (пороговая переклассификация); прочие параметры
  принятого контура (`entry_value_min`, `entry_delta_veto_min`,
  `entry_count_min`, `weight_counter`) на уровне полного прогона не
  варьировались (использование только accepted fixture values; ТЗ §9.1).
- `durable_persistence` — 0 тестов в репозитории (без изменений;
  runtime-поведение остаётся DOCUMENTED_ONLY, HE-P11 §5.x).
- Profitability-метрики недоступны по построению (0 fills); финансовые
  выводы невозможны и не делались (HE-P11 §10).

## 19.12. Final verdict

**`HE_P12_ACCEPTED`** (включая CORRECTION- и CORRECTION-2-итерации;
все дефекты независимого аудита устранены, условия завершения
CORRECTION-2 §10 выполнены: (1) `.git` включён в inventory; (2)
исключения ровно `__pycache__` и `.pytest_cache`; (3) sensitivity-тесты
подтверждают включение `.git` и обнаружение изменений внутри него;
(4) полный S2 HE-3 цикл проходит без изменений repository root
(added/removed/changed = NONE, с `.git` в инвентаре); (5) целевой
harness 15 passed; (6) полная регрессия выполнена и задокументирована;
(7) изменены только два разрешённых файла; (8) отчёт соответствует
реализации. CORRECTION-1 условия также выполнены: D2 сравнивает записи
ЦЕЛИКОМ (только `processing_timestamp` исключается), S2 инвентаризирует
весь repository root по SHA-256.)

Обоснование: scope чист (2 изменённых файла, 0 прочих изменений);
P1-P5 все PASS (включая недостающее звено parameter-effect на уровне
полного прогона); N1-N3 все PASS; D1-D2 PASS; S1-S3 PASS; полный
регресс без регрессий во всех итерациях; защищённая архитектура
byte-identical. Готовность архитектуры НЕ повышается автоматически:
HE-P12 переводит документированные утверждения HE-P11 в исполнимые
доказательства; решения владельца (HE-P11 §14) остаются необходимым
условием первого реального исследования.
