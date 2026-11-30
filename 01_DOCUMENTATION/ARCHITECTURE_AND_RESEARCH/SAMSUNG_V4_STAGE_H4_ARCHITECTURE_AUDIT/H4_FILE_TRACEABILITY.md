# SAMSUNG V4 CORE — STAGE H.4
# FILE TRACEABILITY — ТРАССИРОВКА УТВЕРЖДЕНИЙ АУДИТА

**Дата:** 2026-12-01. Статусы: **ФАКТ** — подтверждено чтением кода/файла или прогоном; **ВЫВОД** — логическое следствие фактов; **ПРЕДЛОЖЕНИЕ** — предложение аудита; **UNKNOWN** — недостаточно информации.
Пути указаны от корня `Samsung-V4-CORE/`. Сокращения: H2 = `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/`, H3 = `Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/`.

---

## 1. Целостность и поставка

| Утверждение | Файл | Класс/метод/место | Подтверждение | Статус |
|---|---|---|---|---|
| CORE = один git-коммит `7f69fba…` | `.git/` | git log | лог клона | ФАКТ |
| Манифест: 308 записей, 265 совпали, 43 расхождения | SHA256_MANIFEST.txt | весь файл | скрипт верификации аудита | ФАКТ |
| H.2: 66/66 файлов байт-в-байт | H2/SHA256_MANIFEST.txt + корневой манифест | — | сравнение | ФАКТ |
| H.3: 40/40 файлов байт-в-байт | H3/SHA256_MANIFEST.txt + корневой манифест | — | сравнение | ФАКТ |
| 41 расхождение candidate сводится к LF/CRLF | candidate/* (31 файл) | — | реконструкция LF→CRLF == хеш манифеста | ФАКТ |
| 10 diff/patch-артефактов построчно идентичны BASELINE | candidate/FULL_DIFF.patch и др. | — | построчное сравнение + хеши оригиналов | ФАКТ |
| 2 корневых файла не сводятся к line-endings | README_CORE_BASELINE.md, H2_INTEGRATION_VERIFICATION.txt | — | перебор вариантов | ФАКТ |
| Причина — git text=auto | .gitattributes | строка 1 | содержимое | ФАКТ |
| «e85f40e2…» — ссылка на BASELINE, не CORE-объект | README_CORE_BASELINE.md | строки 24-25 | grep по всему репо (1 вхождение) | ФАКТ |
| Манифест пересчитать при следующем экспорте | (2 файла) | — | — | ПРЕДЛОЖЕНИЕ |

## 2. Stage A (candidate/)

| Утверждение | Файл | Класс/метод | Подтверждение | Статус |
|---|---|---|---|---|
| SHA strategy_api.py == якорю 94330280… | candidate/strategy_api.py | весь файл | sha256sum | ФАКТ |
| Иммутабельные модели, hash-контракт | candidate/strategy_api.py | ImmutableMapping/ImmutableList/StrategyConfig/ParamSpec/compute_config_hash | построчное чтение | ФАКТ |
| REGRESSION_ONLY по умолчанию; no silent defaults | candidate/strategy_api.py | ActivationMode; Strategy.default_params | строки 595-603, 978-988 | ФАКТ |
| Атрибуция — билет-защищённый контекст, не встроена в поток | candidate/attribution.py | AttributionContext/AttributionFactory | шапка 39-64 + код | ФАКТ |
| Торговый режим невозможен по построению | candidate/engine_config.py; candidate/strategies/__init__.py | require_trading_ready; activatable_strategy_ids | 306-320; 95-104 | ФАКТ |
| engine.json: ACTIVE_STRATEGY=null → UNCONFIGURED | candidate/engine.json | — | содержимое | ФАКТ |
| Legacy-адаптер regression-only, FORCE_TRADE исключён | candidate/strategies/legacy_samsung_v4/* | LegacySamsungV4Strategy/profiles | код + тесты test_stage_a_legacy_profiles.py:104-107 | ФАКТ |
| 13 ParamSpec legacy | candidate/strategies/legacy_samsung_v4/schema.py | legacy_param_specs | 39-107 | ФАКТ |
| Только SANDBOX; LIVE-пути нет | candidate/tinkoff_client.py | TinkoffClient.__init__/post_market_order | 182-184 (SandboxRequiredError), 580 (post_sandbox_order) | ФАКТ |
| Тройной sandbox-гейт + order-guard SAFE START | candidate/config.py; candidate/build_safety.py | validate; assert_sandbox_only/install_order_guard | config.py:162-163; build_safety (режимы A/B) | ФАКТ |
| main.py не использует Stage A-кластер | candidate/main.py | импорты 548-586 | grep | ФАКТ |
| Append-only ledger с двухфазным применением | candidate/order_ledger.py | OrderLedger.prepare_application/commit_application/_append_raw | 440-502, 185-197 | ФАКТ |
| TrackedPosition без strategy_id | candidate/execution.py | TrackedPosition (242-346) | grep strategy_id в main/execution/order_ledger/logger/config/strategy = 0 | ФАКТ |
| Общее ADX-состояние между FIGI (legacy) | candidate/strategy.py | StrategyManager.get_market_regime | 45-53; подтверждено Stage 1.1 F-1.1 | ФАКТ |
| Stage A tests/: 549 passed, 9 failed (pandas_ta_classic env), 35 skipped | candidate/tests/ | — | прогон аудита | ФАКТ |
| Полный candidate: 1060 passed, 18 failed (те же 9×2), 35 skipped | candidate/ | — | прогон аудита | ФАКТ |
| Отказы средозависимы, не семантические | candidate/tests/test_screener.py, test_strategy.py | — | AttributeError pandas_ta_classic | ВЫВОД |
| 1070 def test_ в candidate (корень+tests) | candidate/tests/* | — | grep | ФАКТ |
| Stage A-кластер не соединён с H.2/H.3 | candidate/* | — | grep импортов = 0 | ФАКТ |

## 3. H.2

| Утверждение | Файл | Класс/метод | Подтверждение | Статус |
|---|---|---|---|---|
| 5 идентичностей (definition/profile/config/passport/catalog) | H2/… (5 модулей) | definition_sha256; identity_payload; validate_profile; build_passport; catalog_sha256 | model.py:223; model.py:96-112; validate.py:53-132; builder.py:108-195; registry.py:173-180 | ФАКТ |
| display_metadata вне материального хеша | H2/validators/materiality.py | definition_sha256 | 11-62; тесты materiality в test_a | ФАКТ |
| 31 блок, все SPECIFIED, 1 stateful (adx_regime) | H2/block_registry/data/block_catalog_initial_v1.json | — | разбор JSON | ФАКТ |
| 8 семейств / 5 статусов / монотонный promote | H2/block_registry/model.py, registry.py | BlockFamily/BlockStatus/promote | код; promote сравнивает material_contract_payload | ФАКТ |
| ENGINE_SUPPORTED требует endorsements | H2/block_registry/registry.py | _check_endorsement_coverage | 115-134 | ФАКТ |
| validate_profile — 6 шагов, только Stage A | H2/parameter_profiles/validate.py | validate_profile | 53-132 | ФАКТ |
| profile_hash без created_at/notes | H2/parameter_profiles/model.py | identity_payload | 96-112; тест test_b | ФАКТ |
| Паспорт побитово пересобирается при verify | H2/strategy_passports/verify.py | verify_passport | 22-50 | ФАКТ |
| selection: MANUAL-only, GLOBAL/INSTRUMENT, NoActiveSelectionError | H2/active_selection/* | ActiveSelectionManager.activate; SelectionLog.resolve | код + test_e | ФАКТ |
| datetime.now ровно 1 (H.2) | H2/active_selection/log.py | now_utc_iso | 136-143; AST-тест test_g | ФАКТ |
| open() ровно 3 точки (H.2) | persistence/bridge/catalog | — | AST-тест test_g_safety | ФАКТ |
| Bridge: SHA-якорь + сигнатуры + без fallback | H2/compat/stage_a_bridge.py | locate_accepted_strategy_api; assert_public_api_unchanged | 54-55, 131-180, 427-466 | ФАКТ |
| ImmutabilityError не экспортирован в __init__ | H2/validators/__init__.py | — | сравнение со errors.py/immutability.py | ФАКТ |
| DefinitionStore.register(replace=True) — мёртвый путь | H2/strategy_definitions/store.py | register | grep replace=True = 0 | ФАКТ |
| Inter-instance operand-ссылки запрещены («Decision Engine, H.5») | H2/strategy_definitions/validate.py | validate_references | 130-141 | ФАКТ |
| 160 тестов H.2; прогон 159+1 | H2/tests/ | — | grep + прогон аудита | ФАКТ |
| Мост находит candidate в раскладке CORE | H2/compat/stage_a_bridge.py | candidate_search_paths | прогон аудита (159+1 зелёные) | ФАКТ |
| supported_engines в примерах всегда [] | H2/README_STAGE_H2.md | — | 187-202 | ФАКТ |
| H.4(стар.)=Research Identity v2; H.5(стар.)=Decision Engine; H.10=Exit Engine | H2/HISTORICAL_COMPATIBILITY.md; H2_IMPLEMENTATION_REPORT.md; STRATEGY_DEFINITION_SCHEMA.md | — | 44-45; 68-71; 89-96 | ФАКТ |

## 4. H.3

| Утверждение | Файл | Класс/метод | Подтверждение | Статус |
|---|---|---|---|---|
| 7 статусов / 15 переходов / таблица единственная | H3/strategy_runtime/lifecycle.py | LIFECYCLE_TRANSITIONS; transition | 111-148 | ФАКТ |
| Restore-политика H.3.1 (цель INITIALIZED; источники INIT/ACTIVE/PAUSED) | H3/strategy_runtime/lifecycle.py | RESTORE_TARGET_STATUS; SNAPSHOT_STATUSES_* | 151-181 | ФАКТ |
| restore НИКОГДА не меняет lifecycle_status | H3/strategy_runtime/instance.py | restore_snapshot | 688-754 + тест test_d | ФАКТ |
| 10 проверок process_event в строгом порядке | H3/strategy_runtime/instance.py | process_event | 395-487 | ФАКТ |
| execution_run_id-привязка события; ExecutionRunMismatch | H3/strategy_runtime/events.py; errors.py; instance.py | RuntimeEvent; ExecutionRunMismatch; check | 190-205; 78-86; 423-429 | ФАКТ |
| stream_epoch: +1 при каждом сбросе; старый поток отклоняется | H3/strategy_runtime/instance.py | _process_reset_event; process_event | 543-599; 440-446 | ФАКТ |
| RuntimeState v2; дедуп-инварианты; дубликаты до frozenset | H3/strategy_runtime/state.py | integrity_check/rebuild_state_from_payload | схема 26-70; код | ФАКТ |
| Дубликаты processed_event_ids отклоняются ДО frozenset | H3/strategy_runtime/state.py | rebuild | код + test_d | ФАКТ |
| Append-only trace; reset добавляет запись в конец; deep-freeze | H3/strategy_runtime/instance.py | _append_trace_record; execution_trace | 756-788; 385-390; 583-590 | ФАКТ |
| initialize()/restore журнал не очищают | H3/strategy_runtime/instance.py | initialize/restore_snapshot | 285-324; 749-753 | ФАКТ |
| Транзакционность: отказ блока → состояние прежнее | H3/strategy_runtime/instance.py | _execute_blocks + with_committed_event | 601-670; 501-519 | ФАКТ |
| StateIntegrityError → FAILED навсегда | H3/strategy_runtime/instance.py | process_event | 509-518 + test_h | ФАКТ |
| SPECIFIED ONLY неисполнимы (UnsupportedBlock) | H3/strategy_runtime/blocks.py; manager.py | ExecutiveBlockRegistry.require/create_instance | blocks.py:22-38; тесты test_e | ФАКТ |
| Manager: уникальность ключа (run, instrument, def_hash, profile_hash) | H3/strategy_runtime/manager.py | create_instance | 176-230 + test_a | ФАКТ |
| Snapshot write-once, один файл на экземпляр | H3/strategy_runtime/persistence.py | SnapshotStore.save/load | 72-108 | ФАКТ |
| trace не входит в snapshot | H3/STATE_AND_LIFECYCLE_SPECIFICATION.md | — | 236-244 | ФАКТ |
| H.3 не импортирует Stage A напрямую | H3/strategy_runtime/*.py | — | grep = 0; COMPATIBILITY_REPORT §4 | ФАКТ |
| Точные import-строки H.3→H.2 (7 файлов) | instance/state/events/blocks/manager/persistence/identity.py | — | перечислены в аудите §6.1 | ФАКТ |
| 3 fixture-блока REGISTERED (test_const_output/test_linear_counter/test_last_price_delta) | H3/runtime_test_blocks/technical.py | RUNTIME_TEST_EXECUTORS | код + JSON каталог | ФАКТ |
| 150 тестов; прогон 150 passed | H3/tests/ | — | collect + прогон аудита | ФАКТ |
| Побитовый replay/interleaved==solo/replay с reset | H3/tests/test_g_determinism.py | — | чтение тестов | ФАКТ |
| Все 6 корректировок H.3.1 в коде | см. аудит §6.6 | — | построчное чтение | ФАКТ |

## 5. Документация (01_DOCUMENTATION — классификация 28 файлов)

| Документ | Строк | Классификация | Ключевое обоснование | Статус |
|---|---|---|---|---|
| CURRENT_ARCHITECTURE_MAP.md | 204 | MIXED | факты о монолите точны и сейчас; статус «текущая архитектура» — superseded | ФАКТ |
| STRATEGY_SWITCH_ARCHITECTURE.md | 265 | MIXED | ACTIVE_STRATEGY/реестр/config_hash реализованы (в изменённом виде); контракты/политики — нет | ФАКТ |
| IMPLEMENTATION_ROADMAP.md | 151 | MIXED | R4.1 реализовано (engine_config); R2/R3.2-3.3/R4.2-4.3/R5/R6 — нет | ФАКТ |
| OPEN_QUESTIONS_AND_RISKS.md | 197 | MIXED | Q-01…Q-09/R-01…R-12: большинство всё ещё открыты в legacy; Q-07 закрыт H.3-механикой; Q-08 устарел | ФАКТ |
| BACKTEST_COMPATIBILITY_REQUIREMENTS.md | 175 | MIXED | T-1…T-8 — UNIMPLEMENTED_PROPOSAL; факт-подложка ACTUAL | ФАКТ |
| REPOSITORY_SCOPE.md | 207 | MIXED | инвентарь ACTUAL; BASELINE/docs/orders.zip — OUTDATED | ФАКТ |
| STRATEGY_PARAMETERS_INVENTORY.md | 289 | MIXED | config.py-факты ACTUAL; «рабочая конфигурация» — OUTDATED (новый движок её не читает) | ФАКТ |
| HARDCODED_LOGIC_AND_DEPENDENCIES.md | 211 | MIXED | хардкоды ACTUAL для legacy; следствия superseded | ФАКТ |
| PARAMETER_USAGE_MAP.md | 320 | MIXED | топология ACTUAL; формула §3.1 ошибочна → исправлена в 1.1 | ФАКТ |
| STAGE1_1_ADDENDUM.md | 704 | MIXED | ADX-находка ACTUAL; per-FIGI state/evaluate_exit/backtest — UNIMPLEMENTED | ФАКТ |
| STAGE1_1_CHANGELOG.md | 104 | OUTDATED | мета-журнал superseded | ФАКТ |
| STAGE1_1_VERIFICATION_MATRIX.md | 89 | MIXED | V-33 опровергнута временем (legacy_samsung_v4 реализован) | ФАКТ |
| STAGE1_1_CORRECTED_PARAMETER_USAGE_MAP.md | 340 | MIXED | формула ACTUAL; роль OUTDATED | ФАКТ |
| STAGE1_1_CORRECTED_STRATEGY_SWITCH_ARCHITECTURE.md | 340 | MIXED | legacy-статус ACTUAL; state/exit/stop-distance — UNIMPLEMENTED | ФАКТ |
| STAGE1_1_CORRECTED_BACKTEST_COMPATIBILITY_REQUIREMENTS.md | 265 | MIXED | T-8/A-1…A-13 — UNIMPLEMENTED | ФАКТ |
| STAGE2_IMPLEMENTATION_BLUEPRINT.md | 959 | MIXED | Stage A реализовал подмножество под другими именами; ядро — UNIMPLEMENTED | ФАКТ |
| STAGE2_IMPLEMENTATION_ROADMAP.md | 192 | MIXED | этап A частично; B–G — UNIMPLEMENTED | ФАКТ |
| STAGE2_TEST_MATRIX.md | 113 | MIXED | G-1/G-5 реализованы как Stage A-тесты; T/B/K/S — нет | ФАКТ |
| STAGE2_OPEN_DECISIONS.md | 106 | MIXED | D-1 решён (JSON+env); D-13 противоречит реализации | ФАКТ |
| STAGE2_SOURCE_TRACEABILITY.md | 207 | MIXED | трассировка ACTUAL; статус OUTDATED | ФАКТ |
| STAGE2_FILE_CHANGE_MAP.md | 217 | MIXED | strategy_api/engine_config/legacy — ACTUAL; остальное — UNIMPLEMENTED | ФАКТ |
| STAGE2_1_CHANGELOG.md | 202 | OUTDATED | п.№2 противоречит CORE (FORCE_TRADE) | ФАКТ |
| STAGE2_IMPLEMENTATION_BLUEPRINT.md (2.1) | 1211 | MIXED | ядро UNIMPLEMENTED; §9.1 факты ACTUAL | ФАКТ |
| STAGE2_IMPLEMENTATION_ROADMAP.md (2.1) | 194 | MIXED | аналогично | ФАКТ |
| STAGE2_TEST_MATRIX.md (2.1) | 119 | MIXED | T-14/T-15/S-6/N-11 — UNIMPLEMENTED | ФАКТ |
| STAGE2_OPEN_DECISIONS.md (2.1) | 118 | MIXED | D-13 противоречит решению CORE | ФАКТ |
| STAGE2_SOURCE_TRACEABILITY.md (2.1) | 248 | MIXED | трассировка ACTUAL; статус OUTDATED | ФАКТ |
| STAGE2_FILE_CHANGE_MAP.md (2.1) | 222 | MIXED | аналогично | ФАКТ |

## 6. Сводные выводы (статусы ВЫВОД/ПРЕДЛОЖЕНИЕ/UNKNOWN)

| Утверждение | Обоснование | Статус |
|---|---|---|
| CORE состоит из 3 не соединённых слоёв | раздел 8 аудита + grep-факты | ВЫВОД |
| Следующий этап = сборка/оркестрация (H.5) | RECOMMENDATION §2 | ПРЕДЛОЖЕНИЕ |
| Чекпоинт 397+1 подтверждён частично (309+1 напрямую, 88 косвенно) | раздел 7 аудита | ВЫВОД |
| Отказы candidate-тестов в среде аудита — средозависимые | AttributeError pandas_ta_classic | ВЫВОД |
| Поведение под конкурентностью UNKNOWN | AST-запреты, нет спецификации | UNKNOWN |
| Производительность/масштаб UNKNOWN | нет тестов масштаба | UNKNOWN |
| Содержимое orders.zip UNKNOWN | артефакт отсутствует в CORE | UNKNOWN |
| Состояние «74 pre-existing FAILED» legacy в CORE-среде UNKNOWN | полный прогон не сопоставлялся с эталонным списком пофайлово | UNKNOWN |
