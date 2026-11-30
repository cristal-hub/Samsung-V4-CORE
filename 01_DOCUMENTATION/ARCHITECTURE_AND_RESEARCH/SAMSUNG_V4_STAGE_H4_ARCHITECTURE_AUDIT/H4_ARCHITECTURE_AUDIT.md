# SAMSUNG V4 CORE — STAGE H.4
# ARCHITECTURE AUDIT — ПОЛНАЯ КАРТА ТЕКУЩЕГО СОСТОЯНИЯ

**Дата аудита:** 2026-12-01
**Тип задачи:** READ-ONLY ARCHITECTURE AUDIT (исходный код не изменялся — см. H4_CHANGE_REPORT.md)
**Объект:** https://github.com/cristal-hub/Samsung-V4-CORE, ветка main, commit `7f69fbac6c0dc6b762716010beb955f0f450b92e` («Initial commit», 2026-11-30)
**Метод:** построчное чтение исходников, статический анализ, полная SHA-256 верификация, изолированные прогоны pytest, сопоставление документации с кодом
**Система обозначений:** FACT — подтверждено кодом/прогоном; INFERENCE — вывод из фактов; PROPOSAL — предложение аудита; UNKNOWN — информации недостаточно.

---

## 0. Резюме (EXECUTIVE SUMMARY)

1. Поставка CORE **структурно соответствует заявлению README_CORE_BASELINE.md**: присутствуют `candidate/` (Stage A), `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/` (H.2), `Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/` (H.3 с корректировками H.3.1), `01_DOCUMENTATION/`, отчёты и манифест. FACT.
2. **Принятая база H.2 и H.3 побитово идентична** собственному SHA-256 манифесту: 66/66 файлов H.2 и 40/40 файлов H.3 совпали, 0 расхождений. FACT (раздел 2).
3. В `candidate/` обнаружены 41 расхождение SHA-256 из 171 файлов и 2 расхождения среди корневых файлов. **Все 41 расхождение candidate объяснены нормализацией line endings** (`* text=auto` в `.gitattributes`, добавленном при экспорте CORE): 31 файл восстановлен байт-в-байт конвертацией LF→CRLF, остальные 10 (diff/patch-артефакты) построчно идентичны оригиналам BASELINE. Семантических изменений кода не обнаружено. **2 корневых файла (README_CORE_BASELINE.md, H2_INTEGRATION_VERIFICATION.txt) не сводятся ни к одному line-ending-варианту** — честно классифицированы как неразрешённое расхождение метаданных (гипотеза: манифест вычислен до финальной правки файлов при экспорте). FACT + INFERENCE (раздел 2.3).
4. Якорь Stage A API bridge подтверждён байт-в-байт: `sha256(candidate/strategy_api.py) = 94330280e6c64c84aad8c75f1c4bd2099624b8b477e4e7682646ad266b33d3ee` — совпадает с якорем, зашитым в `compat/stage_a_bridge.py`. FACT.
5. **Регрессия воспроизведена** в изолированной копии (Linux, Python 3.12.16, pytest 9.0.2 — одно из двух задокументированных окружений H.3): H.2 = **159 passed, 1 skipped**; H.3 = **150 passed**. Чекпоинт README (397 passed, 1 skipped) подтверждён в доступной части; H.2.1/H.2.1.1 (58+30) в CORE не воспроизводимы напрямую (их изолированные тестовые копии не входят в CORE — это задокументированное ограничение). Дополнительно прогнан suite `candidate/` (не входит в чекпоинт): 1060 passed, 18 failed, 35 skipped — все 18 отказов сосредоточены в 2 файлах (test_screener.py, test_strategy.py, дубли в tests/) и вызваны средовой несовместимостью заглушек `pandas_ta_classic` (нет атрибутов `adx`/`atr`), а не семантикой кода. FACT (раздел 7).
6. **Все 6 корректировок H.3.1 присутствуют в коде** (restore-политика lifecycle, усиленная целостность RuntimeState v2, привязка события к execution_run_id, семантика RESET_REQUESTED/event_stream_epoch, схемы v2 без миграции, append-only execution trace). FACT (раздел 6.6).
7. **Главный архитектурный факт:** CORE состоит из **трёх компонентно целостных, но не соединённых слоёв**. `candidate/` содержит два сосуществующих кластера (рабочий legacy-робот SANDBOX и новый Stage A API-кластер), между которыми нет импортов; Stage A не импортирует H.2/H.3; H.3 импортирует H.2 (5 доменных слоёв), но не имеет источника событий и оркестрации; ActiveSelection (H.2) не соединён с RuntimeManager (H.3). Единственная точка межслойной интеграции сегодня — `compat/stage_a_bridge.py` (H.2 → Stage A по SHA-якорю). FACT + INFERENCE (раздел 8).
8. **Архитектурный gap:** реализованы «контракты» и «исполнительное ядро», но отсутствуют соединительная ткань (сборка instance из selection/definition/profile/passport), оркестрация (маршрутизация событий к экземплярам) и весь исполнительно-портфельный контур (portfolio/risk/execution/position accounting), а также источники данных и backtest-оркестрация. Подробная матрица из 20 подсистем — H4_IMPLEMENTATION_GAP_MATRIX.md; обоснование следующего этапа — H4_NEXT_STAGE_RECOMMENDATION.md и ТЗ — H4_NEXT_STAGE_TZ.md.

---

## 1. Метод аудита и доказательность

### 1.1. Что реально исследовано

| Область | Глубина | Результат |
|---|---|---|
| Корень репозитория, README, отчёты, манифесты | построчно | разделы 2, 3 |
| `candidate/` — все production-модули (strategy_api, attribution, engine_config, config, execution, order_ledger, risk_manager, main, screener, tinkoff_client, telegram_bot, logger, build_safety, safe_start, strategy.py, strategies/*) | построчно ключевые контракты | раздел 4 |
| `candidate/` — 69 тестовых файлов | инвентаризация по именам/фикстурам + прогон | раздел 7 |
| H.2 — все 8 пакетов (validators, strategy_definitions, parameter_profiles, strategy_passports, block_registry, active_selection, compat, schemas) | построчно публичные контракты | раздел 5 |
| H.2 — 10 тестовых файлов (2125 строк) | построчно инварианты + прогон | разделы 5.4, 7 |
| H.3 — все 9 модулей strategy_runtime | **полностью построчно** (instance.py — 801 строка целиком) | раздел 6 |
| H.3 — 10 тестовых файлов + fixtures | инварианты + прогон | разделы 6.7, 7 |
| H.3 docs (15 файлов), H.2 docs (12 файлов), 01_DOCUMENTATION (28 файлов) | построчно ключевые утверждения, классификация | раздел 9 |
| SHA-256 | все 308 записей манифеста + 2 файла вне манифеста | раздел 2 |
| Прогоны pytest | изолированная копия репозитория (клон не модифицировался) | раздел 7 |

Полный перечень исследованных файлов — AUDIT_SCOPE.txt. Ограничения — AUDIT_LIMITATIONS.txt.

### 1.2. Версионная идентификация

| Параметр | Значение | Источник |
|---|---|---|
| Git commit CORE | `7f69fbac6c0dc6b762716010beb955f0f450b92e`, единственный commit «Initial commit» (2026-11-30) | `git log` FACT |
| H.2 integration anchor | `4df57c1b0e5f3d2f126aa4f35f2826d93f0153bb` | README_CORE_BASELINE.md:21-22 (ссылка на commit BASELINE; в CORE это не git-объект) FACT |
| H.3 final trace correction anchor | `e85f40e26d79da3e1c3f62de5de82148956c9f74` | README_CORE_BASELINE.md:24-25 — встречается **только** в README_CORE_BASELINE.md (grep по всему репозиторию), т.е. ссылка на commit BASELINE FACT |
| Stage A API bridge SHA-256 | `94330280e6c64c84aad8c75f1c4bd2099624b8b477e4e7682646ad266b33d3ee` | подтверждён вычислением; также зашит в `compat/stage_a_bridge.py:54-55` FACT |

**INFERENCE:** «зафиксированные версии» в CORE — это ссылки на историю BASELINE и якорные SHA-256, а не git-метаданные самого CORE (в CORE один squash-коммит). Прослеживаемость обеспечивается манифестами, что и проверено в разделе 2.

---

## 2. Целостность поставки (SHA-256 верификация)

### 2.1. Состав манифеста

`SHA256_MANIFEST.txt` (309 строк, 308 записей «hash + путь») покрывает все файлы поставки, кроме самого себя и `.gitattributes`. Пути в манифесте — Windows-стиль (`\`); верификация выполнена с нормализацией к `/`. FACT.

### 2.2. Итог верификации

| Каталог | Записей | Совпало байт-в-байт | Расхождений |
|---|---:|---:|---:|
| Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED | 66 | 66 | **0** |
| Samsung_V4_STAGE_H3 | 40 | 40 | **0** |
| 01_DOCUMENTATION | 28 | 28 | **0** |
| candidate | 171 | 130 | 41 |
| Корень | 3 | 1 | 2 |
| **Итого** | **308** | **265** | **43** |

Файлы на диске вне манифеста: 2 (`.gitattributes` — добавлен при экспорте CORE; сам `SHA256_MANIFEST.txt`). FACT.

### 2.3. Природа 43 расхождений — полное расследование

`.gitattributes` содержит единственную строку `* text=auto` («Auto detect text files and perform LF normalization»). Рабочая гипотеза: манифест вычислен на Windows-оригиналах (CRLF), git при коммите нормализовал часть текстовых файлов в LF; Linux-checkout отдаёт LF-версии. Проверка (скрипты аудита сохранены вне поставки):

1. **31 файл candidate** — расхождение снимается **точно** конвертацией checkout-содержимого LF→CRLF: хэш реконструкции == хэш манифеста. В их числе production-код (`screener.py`), тесты (`test_*.py` — 12 файлов корня + 13 в tests/), `check_config.ps1`, `run_tests.ps1`, `main_console.txt`, `план.txt`. FACT: содержимое семантически идентично, различие — только line endings.
2. **10 файлов candidate** (diff/patch/audit-артефакты: `appendix_FULL_DIFF_B2_v1_v7.patch`, `AUDIT_GLOBAL_MUTATIONS.txt`, `BUY_DIFF_vs_B2_candidate.patch`, `FULL_DIFF.patch`, `izmenenija.diff`, `izmenenija_12_padenij.patch`, `izmenenija_full.diff`, `izmenenija_p0_batch2.diff`, `izmenenija_p0_batch4.diff`, `izmenenija_v2.3.1_to_v2.3.2.diff`) — построчное сравнение (без учёта `\r`) с **локальной эталонной копией BASELINE**: **все 10 построчно идентичны** оригиналам; хэши оригиналов BASELINE совпадают с хэшами манифеста CORE (проверено для AUDIT_GLOBAL_MUTATIONS.txt = `ccb83bc7…`, FULL_DIFF.patch = `c6394397…`, izmenenija.diff = `1ba449f9…`). FACT: смешанная нормализация git внутри файлов с неоднородными line endings; содержимое идентично.
3. **2 корневых файла** — `README_CORE_BASELINE.md`, `H2_INTEGRATION_VERIFICATION.txt`: checkout содержит LF+BOM; реконструкция LF→CRLF (включая варианты с BOM/без BOM) хэш манифеста **не воспроизводит**. Оба файла отсутствуют в BASELINE (файлы, созданные для экспорта CORE). FACT: неразрешённое расхождение метаданных. INFERENCE: манифест вычислен на версии файла до окончательной правки при подготовке экспорта; влияние — только документационное, на код не распространяется; рекомендуется перевычислить эти 2 строки манифеста при следующем согласованном экспорте (PROPOSAL, см. H4_RISKS_AND_OPEN_QUESTIONS.md, риск R-07).

### 2.4. Вердикт целостности

- **Принятая база H.2 + H.3 не изменена ни на байт** относительно собственного манифеста. FACT.
- **Stage A API bridge** `candidate/strategy_api.py` — байт-в-байт якорь `94330280…`. FACT.
- Все 41 расхождение candidate — line-ending нормализация git; семантических изменений кода не обнаружено. FACT (метод) + INFERENCE (вывод).
- Механизм защиты от подмены, принятый в проекте, продолжает работать: `compat/stage_a_bridge.py` отказывается загружать `strategy_api.py` с изменённым SHA (поведение покрыто тестом `test_i_stage_a_bridge.py`: подменённый файл → BridgeError), а conftest H.3 проверяет SHA `41da2575…0871090` файла `strategy_definitions/model.py`. FACT.

---

## 3. Инвентарь состава CORE

```
Samsung-V4-CORE/  (310 файлов, включая .gitattributes; 309 в дереве без .git)
├── корень: README_CORE_BASELINE.md, H2_INTEGRATION_VERIFICATION.txt,
│           REGRESSION_REPORT_H2_H3_2026-11-30.txt, SHA256_MANIFEST.txt
├── candidate/                                 — Stage A (98 production/aux + 69 тестов + отчёты)
│   ├── Кластер нового движка: strategy_api.py (1029), attribution.py (640),
│   │   engine_config.py (320), engine.json, strategies/ (реестр + legacy_samsung_v4)
│   ├── Legacy-кластер (SANDBOX-робот): main.py (5737), execution.py (1756),
│   │   order_ledger.py (603), tinkoff_client.py (681), risk_manager.py (262),
│   │   config.py (162), screener.py (197), telegram_bot.py (140), logger.py (581),
│   │   build_safety.py (123), safe_start.py (274), strategy.py (465)
│   └── Тесты: 39 файлов корня + 30 в tests/ (1070 def test_ всего)
├── Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/   — H.2 (66 файлов; манифест 64 записи)
│   ├── validators/ (7 модулей), strategy_definitions/, parameter_profiles/,
│   │   strategy_passports/, block_registry/ (+31-блочный каталог JSON),
│   │   active_selection/, compat/stage_a_bridge.py (467), schemas/ (5 JSON Schema)
│   ├── tests/ (10 файлов, 160 def test_)
│   └── 12 документов + SHA256_MANIFEST.txt (64 записи) + examples/ (6 файлов)
├── Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/  — H.3 (40 файлов; манифест 39)
│   ├── strategy_runtime/ (9 модулей: instance 801, state 625, events 380,
│   │   manager 290, blocks 220, identity 208, lifecycle 188, errors 150,
│   │   persistence 113, __init__ 114)
│   ├── runtime_test_blocks/ (3 fixture-блока + fixture-каталог JSON)
│   ├── tests/ (10 файлов, 132 def test_ + параметризация = 150 collected)
│   └── 15 документов + SHA256_MANIFEST.txt (39 записей)
└── 01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/ — 28 документов Stage 1/1.1/2/2.1
```

**INFERENCE:** объём фактически принятого нового кода (H.2 + H.3 + Stage A-кластер) ≈ 6 100 строк production + 6 000 строк тестов; legacy-монолит ≈ 11 400 строк production. Поставка компактна и полностью пригодна для построчного аудита.

---

## 4. Stage A — `candidate/` (FACT-карта)

### 4.1. Два сосуществующих кластера без импортной связи

**FACT (grep-проверка, 0 совпадений):** в дереве `candidate/` нет ни одного импорта `strategy_runtime`, `block_registry`, `strategy_passports`, `parameter_profiles`, `strategy_definitions`, `active_selection`, `stage_a_bridge`, `validators`. Связь с H.2/H.3 существует только в обратную сторону: H.2 динамически загружает `candidate/strategy_api.py` через `compat/stage_a_bridge.py`.

- **Кластер 1 — legacy-робот (рабочий SANDBOX-контур):** `main.py` (async-цикл `trading_cycle`, строки 5115-5625) → `StrategyManager.get_signal` (strategy.py) → `RiskManager.calculate_position_size` → `TinkoffClient.post_market_order` (только SANDBOX SDK `AsyncSandboxClient`; `tinkoff_client.py:182-184` — `SandboxRequiredError` при `use_sandbox=False`) → `OrderLedger` (append-only JSONL, fsync, двухфазное prepare/commit применение лотов, order_ledger.py:440-502) → `ExecutionMonitor` (виртуальный реестр позиций, синхронизация по SANDBOX-снимкам, per-order курсор CURSOR_IDENTITY_VERSION=2) → `logger` (research_trades.csv / research_events.jsonl) → Telegram `/start /stop /status` (управление входами через `trading.flag`).
- **Кластер 2 — Stage A API (контракт нового движка):** `strategy_api.py` — `Strategy` (param_specs/validate_params/normalize_params/default_params/get_config/evaluate_entry), frozen-модели `StrategyConfig`/`EntrySignalInput`/`Signal`/`ParamSpec`, `ImmutableMapping`/`ImmutableList`, `ActivationMode` (REGRESSION_ONLY по умолчанию), `compute_config_hash` (SHA-256 канонического JSON, без секретов/времени/путей); `attribution.py` — билет-защищённый `AttributionContext` (тип строго `StrategyConfig`, перепроверка хеша), `AttributionFactory` (new_event/new_virtual_order/new_virtual_position/append_csv_row/append_jsonl_row); `engine_config.py` — `EngineConfig` (UNCONFIGURED/CONFIGURED/CONFIG_ERROR), `ACTIVE_STRATEGY` из `engine.json` + env, fail-closed без fallback, `require_trading_ready` — на Этапе A всегда запрещает торговый режим (`activatable_strategy_ids()` пуст, `strategies/__init__.py:95-104`); `strategies/legacy_samsung_v4/` — regression-only адаптер (strategy_id=`legacy_samsung_v4`, version=`tsclp_v2.0`, 13 ParamSpec, 3 профиля SANDBOX_TEST/TECH_CHECK/CONSERVATIVE, FORCE_TRADE сознательно не перенесён — profiles.py:15-18, params.json notes, тесты test_stage_a_legacy_profiles.py:104-107).

**FACT:** `main.py` НЕ импортирует strategy_api/engine_config/attribution — Stage A-кластер с торговым циклом не соединён. Атрибуция честно задокументирована как не встроенная в production-поток (attribution.py, шапка: «подключение планируется на Этапе B через EngineConfig.attribution → require_trading_ready»).

### 4.2. Безопасность Stage A (FACT)

- Тройной запрет LIVE: `config.py:162-163` (`USE_SANDBOX=False → RuntimeError`), `tinkoff_client.py:182-184` (`SandboxRequiredError`), `build_safety.py` (`assert_sandbox_only` + Режим A SAFE START: `install_order_guard` подменяет `post_market_order`/`cancel_order` защитой, поднимающей `OrderSubmissionDisabledError` ДО сети; Режим B требует env `SAMSUNG_V4_BUILD_MODE=SANDBOX_EXECUTION` И маркер-файл; неизвестное env → SAFE START fail-closed).
- `PROFILE = "FORCE_TRADE"` (config.py:76) — исторический профиль порогов legacy, НЕ переключатель торговли; в новый движок не перенесён; README_CORE_BASELINE.md:55: «FORCE_TRADE не используется и не входит в дальнейшую разработку».
- Персистентность legacy: `state.json` (атомарная tmp+os.replace, сбой → `state_save_failed` → блокировка входов), `order_ledger.jsonl` (append-only + fsync + replay, недостоверность → блокировка BUY), research_trades.csv/research_events.jsonl, trading.flag.

### 4.3. Что Stage A сознательно НЕ делает (FACT, шапки файлов)

Изоляция состояния (Этап B), exit-контракт `evaluate_exit` (C), риск (D), симулятор (E), Sandbox-адаптер (F), торговля. `default_params()` обязан бросать `StrategyConfigError` («no silent defaults»).

---

## 5. Stage H.2 — принятая декларативная основа (FACT-карта)

### 5.1. Пять идентичностей (сквозная система хешей)

| Хеш | Считается по | Где вычисляется | Что защищает |
|---|---|---|---|
| `definition_sha256` | canonical JSON definition **без** `display_metadata` (materiality) | strategy_definitions/model.py:223, validators/materiality.py | битовая идентичность логики стратегии |
| `profile_hash` | `identity_payload` без `created_at_utc`/`notes` | parameter_profiles/model.py:96-112, validate.py:47 | версия профиля как артефакта |
| `config_hash` | Stage A `compute_config_hash(strategy_id, strategy_version, normalized_params)` | parameter_profiles/validate.py:121-125 (через bridge) | фактическая конфигурация значений |
| `passport_sha256` | canonical payload паспорта без self-поля | strategy_passports/builder.py:194 | целостность паспорта |
| `block_catalog_sha256` | canonical JSON отсортированных записей реестра | block_registry/registry.py:173-180 | состав каталога блоков |

### 5.2. Компоненты (FACT)

- **validators/** — 7 модулей: canonical (validate_json_value/canonical_json/canonical_sha256), ids (6 паттернов + require_*), immutability (deep_freeze/jsonable_copy/FrozenList — H.2.1), materiality (исключение display_metadata из хеша), persistence (stamp/verify content_sha256, write-once с tempfile+os.replace), require (9 примитивов строгой структуры), errors (иерархия из 12 классов: H2Error, DefinitionError, ProfileError, RegistryError, PassportError→PassportMismatchError, SelectionError→NoActiveSelectionError, BridgeError, PersistenceError, CanonicalizationError, ImmutabilityError). Замечание аудита: `ImmutabilityError` не реэкспортирован в `validators/__init__.py` (мелкое несоответствие, влияние нулевое — импорты идут прямой ссылкой на модуль). FACT.
- **strategy_definitions/** — `DefinitionDocument` (869 строк): 1..64 блоков, уникальные instance_id, 4 роли (entry_filter/entry_confirmation/exit_rule/risk_declaration), 10 операторов условий (is_true/is_false/eq/ne/gt/ge/lt/le/crosses_above/crosses_below), запрет литералов, operand_param только объявленный или параметр того же экземпляра (межэкземплярные ссылки отвергаются — «задача Decision Engine, H.5», validate.py:137), entry_logic (mandatory/veto/scoring_groups, глубина ≤4, ширина ≤16), exit_logic (1..32 правил, priority 0..1000, только роль exit_rule), constraints (long_only/requires_calendar), data_requirements (min_history_candles), display_metadata (8 полей, вне материального хеша). `DefinitionStore` — дубликат запрещён («тихая замена запрещена: изменение логики = НОВАЯ strategy_version»).
- **parameter_profiles/** — `ParameterProfile` + `ValidatedProfile(profile, profile_hash, config_hash, normalized_params)`; `validate_profile` — фиксированные 6 шагов: совпадение strategy_id+strategy_version → union-набор `validate_references` → привязки 1:1 в обе стороны → валидация значений **только** Stage A (`stage_a_bridge.validate_params`) → нормализация Stage A → config_hash Stage A. `ProfileStore` — дубликат → «изменение профиля = НОВЫЙ profile_version».
- **strategy_passports/** — `build_passport(document, registry)` (20 полей, блоки с ролями/статусами, param_specs, compatible_profiles с binding_rule, activation_mode="REGRESSION_ONLY", supported_engines = пересечение endorsements по всем блокам); `verify_passport` — **побитовое пересобирание** паспорта из definition+реестра и сравнение canonical JSON (любое расхождение → PassportMismatchError с локализацией различий).
- **block_registry/** — 8 семейств, 5 статусов SPECIFIED→REGISTERED→IMPLEMENTED→TESTED→ENGINE_SUPPORTED; монотонный promote с побитовой неизменностью материального контракта; ENGINE_SUPPORTED требует endorsements; `data/block_catalog_initial_v1.json` — **31 блок, все SPECIFIED, fixture=false, 30 stateless / 1 stateful (adx_regime)**; разбивка: trend 5, momentum 4, volatility 3, breakout_price_structure 2, volume 3, entry_confirmation 5, position_management_exit 7, risk_declaration 2. Наличие записи в каталоге НЕ означает исполняемость.
- **active_selection/** — только MANUAL (ADAPTIVE отвергается), scope GLOBAL/INSTRUMENT, `SelectionRecord` (selection_id SEL-NNNNNN, profile_hash, profile_content_sha256, config_hash), `ActiveSelectionManager.activate` — 6-шаговый fail-closed контур (существование definition/profile → полная повторная валидация профиля в момент активации → пересчёт config_hash Stage A → content_sha256 → двойная валидация записи → append в журнал); разрешение: точное INSTRUMENT → последнее GLOBAL → NoActiveSelectionError; `SelectionLogStore` — write-once, load_all проверяет штампы каждой записи. `now_utc_iso()` — единственная точка системного времени во всём H.2 (AST-тест test_g_safety).
- **compat/stage_a_bridge.py** — единственная точка зависимости от Stage A: SHA-якорь `94330280…`, загрузка importlib по детерминированному списку путей (предки до 8 уровней + каталоги A_2_1/B_1/C_1/D), проверка обязательных символов и сигнатур, НЕТ fallback-валидатора; API: param_spec_from_dict/to_dict/from_dicts, validate_params, normalize_params, compute_config_hash, build_strategy_config, assert_public_api_unchanged, reset_bridge_cache, bridge_status.
- **schemas/** — 5 JSON Schema (draft-07, информативные; авторитетная валидация — Python).

### 5.3. Границы H.2 (заявленные самим пакетом, FACT)

Не реализовано и не объявлено реализованным: Runtime (H.3/H.5), Decision Engine (H.5), Exit Engine (H.10/EG-1), Research Identity v2 (H.4), ADAPTIVE/Selector/Context/Scanner/Portfolio, UI. Все 31 блок — SPECIFIED ONLY. Fixture-стратегия user_trend_example — не торговая модель. supported_engines в примерах всегда [].

### 5.4. Тесты H.2 (FACT: 160 def test_; прогон 159 passed + 1 skipped)

10 файлов (2125 строк): test_a_definitions (26 — строгая сборка/union-имена/materiality в обе стороны), test_b_profiles (19 — привязки 1:1, hash-семантика), test_c_registry (26 — каталог/promote/endorsements/fixture-gating), test_d_passports (13 — детерминизм/verify), test_e_selection (17 — MANUAL/scope/приоритет/история/write-once), test_f_isolation (13 — deep-freeze/изоляция источников), test_g_safety (10 — AST-скан: сеть/процессы/eval/exec/environ/FORCE_TRADE отсутствуют, datetime.now ровно 1, open() ровно 3 точки), test_h_determinism (12 — canonical JSON/hash-повторяемость/parity со Stage E (skip в standalone)), test_i_stage_a_bridge (15 — SHA-якорь/символы/сигнатуры/подменённый файл → отказ), test_j_persistence_examples (9 — штампы/write-once/валидность поставляемых примеров).

### 5.5. Инфраструктурный контракт развёртывания (важно)

`tests/conftest.py` H.2 добавляет корень пакета в sys.path; поиск `candidate/strategy_api.py` выполняет `candidate_search_paths` (предки до 8 уровней + каталоги A_2_1/B_1/C_1/D). В раскладке CORE (пакет H.2 рядом с `candidate/`) мост находит файл — **в CORE тесты H.2 работают без ручных корректировок** (проверено прогоном, раздел 7). FACT. (В BASELINE корректировки conftest требовались только для изолированных копий H.2.1/H.2.1.1; в CORE они не присутствуют и для целевой раскладки не нужны.)

---

## 6. Stage H.3 — Strategy Runtime (FACT-карта; код прочитан построчно)

### 6.1. Состав и связность

`strategy_runtime/` — 9 модулей. H.3 импортирует H.2 **напрямую и без обёрток**: strategy_definitions (DefinitionDocument, BlockInstance, BlockRole), parameter_profiles (ParameterProfile, ValidatedProfile, validate_profile), strategy_passports (StrategyPassport, verify_passport, PassportMismatchError), block_registry (BlockRegistry, BlockStatus), validators (canonical/immutability/ids/persistence/errors) — точные import-строки зафиксированы (instance.py:62-67, state.py:81-89, events.py:64-66, blocks.py:46-58, manager.py:39-45, persistence.py:36-38, identity.py:38). AST-тест `test_no_duplicate_contract_classes_in_h3_sources` запрещает дублирование контрактов H.2 в исходниках H.3. **H.3 НЕ импортирует Stage A напрямую** (Stage A остаётся внутри принятого кода H.2 — COMPATIBILITY_REPORT §4). FACT.

### 6.2. Identity и Manager

- `RuntimeInstanceIdentity` — frozen, 8 полей (runtime_instance_id, strategy_id, strategy_version, definition_hash, profile_id, profile_version, instrument_id, execution_run_id); lifecycle_status/state_version сознательно не входят. Паттерны: snake_case ID, строгий SemVer, hex64.
- `RuntimeManager.create_instance` — 5-шаговый fail-closed порядок: типы артефактов → паспорт (сверка strategy_id/version + definition_sha256 + побитовый verify_passport) → профиль (совпадение привязки + полная validate_profile H.2) → исполнимость (каждый блок definition обязан иметь совместимую исполнительную реализацию; SPECIFIED ONLY → UnsupportedBlock) → identity (валидность; уникальность runtime_instance_id; уникальность ключа (execution_run_id, instrument_id, definition_hash, profile_hash)). SBER/RunA, SBER/RunB, GAZP/RunA, GAZP/RunB = 4 независимых экземпляра. Поиск: по runtime_instance_id; по (execution_run_id, instrument_id).

### 6.3. Жизненный цикл (lifecycle.py:111-127)

7 статусов (CREATED, INITIALIZED, ACTIVE, PAUSED, COMPLETED, FAILED, RESET), 15 явных переходов в единственной таблице `LIFECYCLE_TRANSITIONS`; недопустимый переход → InvalidLifecycleTransition с перечнем допустимых операций. RESET — самостоятельный статус («сброшен, ожидает повторной инициализации»), единственный выход — initialize(); reset разрешён из INITIALIZED/ACTIVE/PAUSED/COMPLETED/FAILED. StateIntegrityError → немедленно FAILED навсегда (продолжение исполнения запрещено).

### 6.4. События (events.py)

`RuntimeEvent` — frozen, 9 полей: event_id, event_type, instrument_id, event_time (ISO-8601 UTC), sequence_number, payload (рекурсивно заморожен), **source** (identity ИСТОЧНИКА данных — отдельная метка фида, не участвует в проверке прогона), **execution_run_id** (проверяемая привязка события к прогону — корректировка H.3.1), **stream_epoch** (поток событий; после каждого сброса epoch+1). 5 типов: MARKET_DATA_UPDATE {price}, BAR_CLOSED {bar}, SESSION_STARTED {}, SESSION_ENDED {}, RESET_REQUESTED {} — закрытый перечень, неизвестный тип → InvalidEvent. Строгая схема бара: ровно ключи {open, high, low, close, volume}, цены конечные > 0, OHLC-геометрия. Сборка только через `from_mapping` (неизвестные ключи запрещены).

### 6.5. Обработка события (instance.py:395-541) — 10 проверок в строгом порядке

ACTIVE-статус → тип RuntimeEvent → instrument_id → execution_run_id → наличие состояния → stream_epoch == текущий → дедуп event_id (DuplicateEvent) → непрерывность sequence_number (ожидается last+1) → немонотонность времени запрещена (равенство допускается) → session-семантика (повторный SESSION_STARTED / SESSION_ENDED без сессии → InvalidEvent). Далее транзакционное исполнение всех блоков в порядке объявления (`_execute_blocks`: контекст (block_instance, role, params, event, state) → BlockExecutionResult; outputs обязаны совпасть с заявленными ровно; JSON-безопасность; stateful обязан вернуть next_state, stateless не имеет права) → `state.with_committed_event(...)` → integrity_check нового состояния → при нарушении: экземпляр → FAILED, состояние не заменено → append записи в trace → возврат frozen `EventProcessingResult`. Любое отклонение оставляет состояние, trace и state_version ровно прежними; повторная доставка того же event_id после устранения причины разрешена (событие не «сгорает»).

### 6.6. Корректировки H.3.1 — все шесть подтверждены в коде (FACT)

1. **Restore-политика snapshot** (lifecycle.py:151-181, instance.py:688-754): цель — заранее подготовленный INITIALIZED (RESTORE_TARGET_STATUS); допустимые статусы источника INITIALIZED/ACTIVE/PAUSED; FAILED/COMPLETED/RESET/CREATED — контролируемый отказ с обоснованием в тексте ошибки; restore НИКОГДА не меняет lifecycle_status; restore в RESET отклоняется.
2. **Усиленная целостность RuntimeState** (state.py, runtime_state_v2): состав block_states == набор stateful-блоков Definition∩реализация (instance.py:258-283 `_resolve_executors` фиксирует `_stateful_ids`); неизвестные block states отклоняются; состояние у stateless — отклоняется; согласованность events_processed == len(processed_event_ids) == sequence_number последнего события, 0 ⇔ last_event is None ⇔ пустой набор; **дубликаты processed_event_ids отклоняются ДО frozenset**; строгие типы/диапазоны всех полей (bool не является int; last_bar валидируется той же схемой бара, что и событие).
3. **execution_run_id** — обязательное поле события + ExecutionRunMismatch (errors.py:78-86) + проверка instance.py:423-429 (событие одного прогона не принимается экземпляром другого даже при совпадающем instrument_id).
4. **RESET_REQUESTED/stream_epoch** (instance.py:543-599): RESET_REQUESTED принадлежит старому потоку; сброс завершает поток (epoch+1), курсор перезапускается с 1; события старого потока (в т.ч. повторная доставка RESET_REQUESTED) после сброса отклоняются по stream_epoch; переход в RESET по таблице; `initialize()` из RESET сохраняет увеличенный epoch (instance.py:307-314).
5. **Схемы v2 без миграции** (state.py:100-102, 45-48): runtime_state_v2 / runtime_snapshot_v2; snapshot v1 отклоняется (StateVersionMismatch).
6. **Append-only execution trace** (instance.py:756-788): журнал продляется ТОЛЬКО конкатенацией `self._trace + (deep_freeze(record),)`; reset()/RESET_REQUESTED ДОБАВЛЯЮТ запись `{kind: "reset", trigger: api|event, ...}` В КОНЕЦ, история сохраняется; initialize()/restore журнал не очищают; каждая запись deep_freeze; `execution_trace()` возвращает кортеж замороженных записей — повторное получение и ранее выданные представления не позволяют изменить внутренний журнал. Replay с reset-записями детерминирован включая epoch (test_g_determinism).

### 6.7. Тесты H.3 (FACT: 150 collected; прогон 150 passed)

test_a_identity (9), test_b_lifecycle (11 — все переходы + 34 запрещённые пары + deep-immutable trace), test_c_events (21 — дедуп ДО sequence, время, RESET_REQUESTED, ExecutionRunMismatch), test_d_state (58 с параметризацией — snapshot/restore-матрица, отказ каждого из 10 полей, tampered штамп с пересчитанным хешем, SnapshotStore write-once), test_e_registry (15 — SPECIFIED ONLY неисполнимы, fixture-gating), test_f_isolation (8 — 4 пары (instrument, run) при чередовании), test_g_determinism (7 — побитовый replay, interleaved==solo, replay с reset включая epoch), test_h_safety (9 — AST: сеть/процессы/open/eval/FORCE_TRADE отсутствуют, поверхность ошибок == контракту, нет order-символов в API), test_i_compat (12 — нет дублирующих классов H.2, золотые якоря definition_sha256/catalog_sha256, tampered паспорт/профиль → отказ).

### 6.8. Границы H.3 (заявленные пакетом, FACT; подтверждено кодом)

- Нет Decision Engine: операторы entry_logic/exit_logic Runtime **не исполняет** — блоки исполняются, условия решения — задача будущего этапа (STRATEGY_DEFINITION_SCHEMA.md:89-96, model.py:118-119).
- Нет торговых событий (orders/fills) — исполнение вне скоупа (events.py:31-32).
- execution trace НЕ входит в snapshot (STATE_AND_LIFECYCLE_SPECIFICATION.md:236-244) — восстановленный экземпляр не получает историю прежнего процесса.
- SnapshotStore — единственный файловый канал; write-once, один snapshot на runtime_instance_id (перезапись запрещена).
- Однопоточная модель: threading/multiprocessing запрещены AST-тестом; конкурентное поведение не специфицировано.

---

## 7. Верификация регрессии (прогоны аудита)

### 7.1. Условия

Прогоны выполнены в **изолированной копии** `CORE_TEST/` (клон не модифицировался; `git status` клона — чист). Среда: **Linux, Python 3.12.16, pytest 9.0.2** — ровно одно из двух задокументированных окружений H.3 (TEST_RESULTS_H3_CORRECTIONS.txt: 3.12.16 + pytest 9.0.2). Второе ссылочное окружение (Windows, Python 3.11.6, pytest 9.2.0) в песочнице аудита недоступно (см. AUDIT_LIMITATIONS.txt).

### 7.2. Результаты

| Suite | Команда | Результат аудита | Заявленный чекпоинт | Вердикт |
|---|---|---|---|---|
| H.2 | `pytest tests/ -q` из Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED | **159 passed, 1 skipped** (0.92s) | 159 passed, 1 skipped | СОВПАДАЕТ |
| H.3 | `pytest tests/ -q` из …/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME | **150 passed** (1.63s) | 150 passed | СОВПАДАЕТ |
| candidate/tests/ (Stage A subset) | `pytest tests/ -q` из candidate | 549 passed, 9 failed, 35 skipped | не входит в чекпоинт | см. 7.3 |
| candidate полный (корень + tests/) | `pytest -q` из candidate | 1060 passed, 18 failed, 35 skipped (18.35s) | не входит в чекпоинт | см. 7.3 |
| H.2.1 (58) и H.2.1.1 (30) | — | НЕ запускались | 58 + 30 | см. 7.4 |

### 7.3. Природа 18 отказов candidate (FACT)

Все 18 = 9 уникальных тестов × 2 дублирующие копии (корень + tests/): 6 в `test_screener.py` + 3 в `test_strategy.py`. Первопричина одна и та же: в песочнице аудита установлен реальный `pandas_ta_classic`, чей API отличается от заглушек conftest — `AttributeError: module 'pandas_ta_classic' has no attribute 'adx'/'atr'` (test_strategy) и каскад `assert None is not None` в скринере (ошибки сканирования → fail-closed None). INFERENCE: отказы **средозависимы** (несоответствие заглушек/реальной библиотеки индикаторов), а не свидетельствуют о дефекте бизнес-логики; в ссылочном окружении Stage A эти файлы входили в зелёную часть (известные «74 pre-existing FAILED» относились к другим тестам legacy — их состояние в CORE-среде не проверялось как эталонное, см. candidate/KNOWN_LIMITATIONS.md). Для аудита зафиксировано как наблюдение, не как вердикт о дефекте.

### 7.4. H.2.1 / H.2.1.1

Изолированные тестовые копии H2_1_TEST_COPY / H2_1_1_TEST_COPY с локальными корректировками conftest в CORE **не входят** (REGRESSION_REPORT_H2_H3_2026-11-30.txt, раздел 2). Воспроизведение 58+30 в среде аудита требует восстановления этих копий — вне скоупа READ-ONLY аудита. При этом: интегрированный пакет H.2 уже содержит корректировки H.2.1+H.2.1.1 (H2_INTEGRATION_VERIFICATION.txt: «6/6 MATCH» интеграционных файлов; conftest H.3 проверяет SHA `41da2575…0871090` именно H.2.1.1-версии model.py — гейт прошёл при сборе 150 тестов). FACT. Итог: подтверждено напрямую 309 из 397 заявленных passed (159+150) + 1 skipped; оставшиеся 88 (58+30) — подтверждены косвенно (интеграционные якоря и гейты), не воспроизведены напрямую.

---

## 8. Сопоставление документации с кодом

### 8.1. Актуальная линия документации (описывает принятый CORE, подтверждена кодом)

H.2: README_STAGE_H2, H2_IMPLEMENTATION_REPORT, H2_TEST_REPORT, H2_SAFETY_REPORT, BLOCK_REGISTRY_SPECIFICATION, STRATEGY_DEFINITION_SCHEMA, PARAMETER_PROFILE_SCHEMA, STRATEGY_PASSPORT_SPECIFICATION, ACTIVE_SELECTION_SPECIFICATION, STAGE_A_PUBLIC_API_COMPATIBILITY, HISTORICAL_COMPATIBILITY, PARAMETER_DISPLAY_METADATA. H.3: README_STAGE_H3, RUNTIME_API_SPECIFICATION, EVENT_PROCESSING_SPECIFICATION, STATE_AND_LIFECYCLE_SPECIFICATION, ARCHITECTURE_REPORT, COMPATIBILITY_REPORT, SAFETY_REPORT, ISOLATION_AND_DETERMINISM_TEST_REPORT, FINAL_TRACE_CORRECTION_REPORT, TARGETED_CORRECTIONS_REPORT, TEST_RESULTS_*, PREVIOUS_STAGES_IMMUTABILITY_REPORT, TEST_RUN_INSTRUCTIONS. Факт-заявления выборочно перепроверены кодом (файл:строка в H4_FILE_TRACEABILITY.md) — расхождений не обнаружено. FACT.

### 8.2. Устаревшая документация (01_DOCUMENTATION — 28 файлов Stage 1/1.1/2/2.1)

Это документация **superseded проекта «StrategySwitch»** поверх старого монолита BASELINE (commit 884cefd). Классификация всех 28 документов (ACTUAL/OUTDATED/UNIMPLEMENTED_PROPOSAL/MIXED) — в H4_FILE_TRACEABILITY.md, раздел 9. Ключевые классы противоречий с CORE (полный список — H4_RISKS_AND_OPEN_QUESTIONS.md, раздел 3):

1. **FORCE_TRADE** (главное): Stage 2.1 требует params.json = эффективные значения FORCE_TRADE; реализованный Stage A сознательно исключил FORCE_TRADE (README_CORE_BASELINE.md:55, profiles.py, params.json notes, тесты). Решение CORE перевешивает (принятый этап новее и зафиксирован тестами) — старые пункты не переносить.
2. **Имена контрактов:** StrategyBase/EntryDecision/ExitDecision/DecisionType/StrategyManifest/STRATEGY_REGISTRY — не совпадают с принятым Stage A API (Strategy/Signal/ParamSpec/StrategyConfig/register_strategy), который зафиксирован SHA-якорем как неизменяемый.
3. **Атрибуция:** старые roadmap-пункты (strategy_id в CSV/ledger/TrackedPosition) не реализованы в монолите (0 вхождений strategy_id в main/execution/order_ledger/logger/config/strategy — FACT grep); Stage A-атрибуция существует как отдельный каркас, не встроенный в поток.
4. **Структура состояния** `state.strategy[id].instruments[figi].runtime_state` — не существует; H.3 реализовал собственную модель RuntimeState.
5. **Backtest/ExecutionAdapter/clock-инъекция** — все предложения Stage 1/1.1/2 не реализованы; CORE ограничен VIRTUAL EXECUTION ONLY.
6. **Нумерация будущих этапов в старых документах:** H.4 = Research Identity v2 (HISTORICAL_COMPATIBILITY.md:44-45, H2_IMPLEMENTATION_REPORT.md:68-69), H.5 = Decision Engine (validate.py:137, STRATEGY_DEFINITION_SCHEMA.md:96), H.10 = Exit Engine (H2_IMPLEMENTATION_REPORT.md:71). **Коллизия с нумерацией владельца:** настоящий аудит именован «STAGE H.4». Рекомендация по пере-нумерации — H4_NEXT_STAGE_RECOMMENDATION.md, раздел 7.
7. **Репозиторий/инфраструктура:** ссылки на BASELINE, docs/, orders.zip, «789 passed» — устарели (orders.zip в CORE отсутствует; состояние монолитных тестов в CORE-среде — 1060 passed/18 failed/35 skipped, см. раздел 7.3).

### 8.3. Противоречия ВНУТРИ принятых пакетов (мелкие, зафиксированы честно)

- `validators/immutability.py` определяет ImmutabilityError, но `validators/__init__.py` его не экспортирует (H.3 импортирует прямой ссылкой на модуль — работает). FACT, влияние нулевое.
- `DefinitionStore.register(replace=True)` — параметр существует, но не используется ни кодом, ни тестами (мёртвый путь). FACT.
- Дублирование 20 тестовых файлов candidate (корень + tests/) — унаследовано, каноничность не определена (старый вопрос Q-01, остаётся открытым).

---

## 9. Проверка архитектурных инвариантов ТЗ H.4 §6

| # | Инвариант | Статус | Доказательство |
|---|---|---|---|
| 6.1 | Единая стратегия для исторического и виртуального режимов | **АРХИТЕКТУРНО ОБЕСПЕЧЕНА, КОНТУРОВ ЕЩЁ НЕТ** | H.3 спроектирован как «один Runtime, один контракт событий; различаются источники событий» (ARCHITECTURE_REPORT.md:13-31); RuntimeEvent несёт `source` как метку источника данных (events.py:190-195); НО исторического и виртуального контуров (адаптеров источников/исполнения) в CORE не существует — обе «ветки» ещё не построены (см. GAP-матрицу) FACT+INFERENCE |
| 6.2 | Отсутствие look-ahead | **СОБЛЮДЕНО в принятых слоях** | H.2/H.3: системное время отсутствует в исполнении (AST-тесты; datetime.now ровно 1 — в метаданных selection); H.3 использует только event_time из контракта события; события задним числом отклоняются (OutOfOrderEvent). Legacy-монолит: datetime.now() по всему main.py — вне нового движка, при переносе логики в Runtime это не наследуется. FACT |
| 6.3 | Изоляция состояния | **РЕАЛИЗОВАНА на уровне Runtime** | RuntimeState принадлежит экземпляру; ключ (execution_run_id, instrument_id, definition_hash, profile_hash) уникален в Manager; test_f_isolation: 4 пары при чередовании, чужие события не меняют SHA других. НО: legacy-монолит изолирован не полностью (общее ADX-состояние StrategyManager между FIGI — Stage 1.1 F-1.1, код не менялся), и оркестрация «выше» Manager (обход инструментов, рестарт) не существует. FACT |
| 6.4 | Общий портфель | **НЕ РЕАЛИЗОВАН** | Portfolio как подсистема в CORE отсутствует (нет ни одной модели позиции/ордера/капитала в H.2/H.3); RiskManager существует только в legacy-монолите. GAP критический для платформы (см. матрицу) FACT |
| 6.5 | Идентичность позиции | **ЧАСТИЧНО** | В legacy TrackedPosition — 34+ поля, но БЕЗ strategy_id/config_hash (подтверждено grep). В новом движке позиций ещё нет; сквозные атрибуты (strategy_id, strategy_version, definition_hash, profile_id, profile_version, instrument_id, execution_run_id) уже формализованы в RuntimeInstanceIdentity + config_hash — механизм для позиционной идентичности готов. FACT |
| 6.6 | Детерминизм | **РЕАЛИЗОВАН в H.2/H.3** | canonical_json/canonical_sha256; побитовый replay (test_g_determinism); interleaved==solo; uuid-генератор id не влияет на state payload; в состав идентичности запуска входят: definition_sha256, profile_hash, config_hash, passport_sha256, block_catalog_sha256, execution_run_id, stream_epoch — совокупность достаточна для идентификации прогона; систематизация в «ResearchRunSpec» — задача следующего этапа. FACT |
| 6.7 | Fail-closed | **РЕАЛИЗОВАН системно** | H.2: 12 классов ошибок, никакой частичной валидации, write-once; H.3: 15 классов, транзакционность «либо всё, либо ничего», StateIntegrityError → FAILED навсегда; Stage A: config-hash сверка без «автоисправления», торговый шлюз require_trading_ready всегда закрыт. Единственное локальное отступление — `RiskManager.import_state` legacy (толерантен с логом) — вне нового движка. FACT |
| 6.8 | Безопасность (нет LIVE) | **РЕАЛИЗОВАН и проверяем** | Тройной sandbox-gate legacy + order-guard (SAFE START по умолчанию); H.2/H.3 — только stdlib, AST-запреты сети/брокера/процессов/файлов (3 точки open() в H.2: persistence/bridge/catalog; 1 файловый канал в H.3: SnapshotStore); FORCE_TRADE отсутствует (AST-тесты в обоих пакетах). FACT |

---

## 10. Ограничения аудита

См. AUDIT_LIMITATIONS.txt (кратко: нет Python 3.11.6/Windows; H.2.1/H.2.1.1 изолированные копии не воспроизводились; 2 корневых SHA-расхождения не сведены к line-endings; legacy-монолит проанализирован на уровне контрактов и выборочных строк, не каждая из 5737 строк main.py; содержимое orders.zip — UNKNOWN; конкурентное поведение не оценивалось).

## 11. Выводы

1. CORE — добротная, проверяемая и защищённая основа: три слоя с чистыми контрактами, полной трассировкой хешей и системным fail-closed. Ни одного блокера для следующего этапа не обнаружено.
2. Все заявленные регрессионные результаты, проверяемые в доступной среде, воспроизведены; неизменность принятой базы подтверждена криптографически.
3. Главный дефицит — не «новые способности», а **соединение уже принятых компонентов**: ActiveSelection→RuntimeManager, источники событий→Runtime, единая идентичность прогона. Это и есть следующий этап (обоснование — H4_NEXT_STAGE_RECOMMENDATION.md).
4. Портфельно-исполнительный контур (portfolio/risk/execution/accounting) — следующий крупный контур после сборки и оркестрации; начинать платформу с него преждевременно, потому что без собранного контура исполнения ему нечего исполнять.
