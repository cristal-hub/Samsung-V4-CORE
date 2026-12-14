# HE-P16 — STAGE F0 DECISION REGISTER
# Реестр решений: принятые / не требующиеся / требующие владельца / решаемые архитектурно

**Контекст:** HEAD `0c838fdea5b931438c37a8ce10ba681a8a1d13f2` (2026-12-14). Источники: ратификация `HE_P16_OWNER_DECISION_RATIFICATION_OD2_OD2B_OD10.md` (ACCEPTED), принятые отчёты Stage B/C/D/E, код HEAD, независимый аудит F0. Правило: ни одно уже принятое решение не переоткрывается без конкретного доказательства дефекта (дефектов не обнаружено); решение владельца не подменяется архитектурным анализом.

---

## Раздел 1. УЖЕ РЕШЕНО (зафиксировано, действует; Stage F обязано соблюдать)

| ID | Решение | Статус/эталон | Доказательство целостности на HEAD | Примечание F0 |
|---|---|---|---|---|
| OD-2 | ExitResult: Variant B — структурный envelope + отдельный adapter; Decision Engine/DecisionInput/DecisionResult не меняются | РАТИФИЦИРОВАНО (§2 ратификации) | `exit_contracts/exit_result.py`, `exit_result_adapter.py` blob-идентичны с `c512967` | Сам mapping НЕ ратифицирован (§2.2); внедрение непустой таблицы блокировано конструктором адаптера (:299-307) — fail-closed работает |
| OD-2b | PositionContext: отдельный immutable self-verifying канал; BlockExecutionContext v1 не изменяется; VPM — единственный владелец | РАТИФИЦИРОВАНО (§3) | `position_context.py`, `providers/position_context_provider.py` blob = `46ce677`; `blocks.py:61-69` 5 полей | FLAT/OPEN/INVALID/MISSING различимы; exact anchor equality реализована |
| OD-10 | Strict restore, без auto-migration/repair/reset-fallback | РАТИФИЦИРОВАНО (§4) | TC-3/носитель/VPM journal restore — все strict (аудит §11) | `sequence_number` — не бар-счётчик (OD-3 не решается OD-10) |
| Stage B | MappingRules (защитная копия + MappingProxyType), StateDocument strict order version→identity→schema | ACCEPTED (baseline `b860a59`, Correction `a6e7a7a`, evidence `c512967`) | blob-идентичность §4.3 отчёта | 2333+1 skipped — отчёт GLM, не воспроизводилось |
| Stage C | PositionContext provider + standalone wiring (production call site НЕ интегрирован — осознанный статус) | ACCEPTED AS INFRASTRUCTURE (`1c66a53` + `46ce677`) | blob-идентичность §4.3 | «Не представлять как завершённую production-интеграцию» — подтверждено grep-аудитом (0 call sites) |
| Stage D | Historical context wiring (TC-2 по DeliveryReport), Correction 01 — bound-event authenticity ДО провайдера | ACCEPTED (`488bea9` + `3ff3326`; recovery `523d999`) | blob `586ee824…`/`a8c0be84…`/`da942f9a…` бит-в-бит 3ff3326==523d999==HEAD | 3521+36 — отчёт GLM; candidate collection error существовал и тогда |
| Stage E | Носитель bar-прогрессии v2: caller certification, полная identity, идемпотентность, счётчик +1, stream_epoch | ACCEPTED (`523d999` E01 + `0c838fd` Correction 01) | SHA-256 пяти файлов совпали с отчётом §7 (пересчитано) | 3612+36 воспроизведено ЛИЧНО; H.3-интеграция — только уровень RuntimeState (документированное ограничение) |
| HE-2-A | FIGI tie-breaker при равных event_time | ACCEPTED | `event_driver.py:438-447`; тесты `test_he2_a_figi_tiebreaker.py` | — |
| OD-1 (дефолт) | Intrabar неоднозначность → BLOCKED_EVALUATION до ратификации | закреплено в `PolicyBinding` (`exit_result_adapter.py:255-275`) | blob = `c512967` | Полная ратификация OD-1 не требуется Stage F |
| OD-12 | Shape политического объекта — `PolicyBinding` | закреплено кодом | blob = `c512967` | — |
| H7.5 ED-1..ED-31 | Протокол двух журналов, fill-before-advance, PD-20 advance, карантин RESET | ACCEPTED (+ Corrections C/D/E/F) | `virtual_execution/**` byte-identical | — |

## Раздел 2. НЕ ТРЕБУЕТСЯ ДЛЯ STAGE F (не открывать в F0-объёме)

| ID | Вопрос | Почему не требуется сейчас | Когда потребуется |
|---|---|---|---|
| OD-7 | Partial close | Exit-блоки не существуют; mapping не ратифицирован; Stage F не производит торговых решений | Этапы G/H спецификации (после OD-2 mapping) |
| Время-выход G | Time-exit семантика | Блокирован ратификацией: требует финального OD-2 mapping + OD-3 | После OD-2 mapping и OD-3 |
| Активация виртуального исполнения | Разрешить исполнение на историческом прогоне | Конструктивно заблокировано (`EXECUTION_DISABLED`, поле в конфиге отсутствует); Stage F — интеграция контекста, не исполнения | Отдельное решение владельца после parity F3 |
| Финальный OD-2 mapping | Отображение всех exit-исходов в bool/indeterminate | Требуется только для активации exit-семантики; Stage F работает до bool-пути | До этапа G (не F1-F3) |
| OD-3 | Конвенция подсчёта закрытых баров (входной бар, начало счёта, max_bars, сессии) | Носитель конвенционально нейтрален (`test_s24`); интеграция носителя не требует конвенции | До exit-блоков с bar-count логикой |

## Раздел 3. ТРЕБУЕТСЯ OWNER DECISION ДО РЕАЛИЗАЦИИ STAGE F

### F0-OD-A — Точка и семантика вызова wiring в композиции (главное)
* **Вопрос**: где именно вызывается `PositionContextWiring.provision` (N-1-точка per-event протокола) и `HistoricalContextWiring.provision` (пост-фактум), кто конструирует wiring-объекты и передаёт конверты отдельным каналом.
* **Почему нельзя решить архитектурно самому**: единственные кандидаты — принятые файлы `historical_engine/virtual_integration.py` (HE-3-эпоха) и `virtual_execution/composition.py` (H7.5-эпоха); оба защищены; граница импорта exit_glue запрещает самоподключение. Изменение — по явному owner-allowlist (правило «защищённые стадии byte-identical, кроме явного исключения», ратификация §5).
* **Варианты** (оценка риска):
  * (A1) минимальный дифф в `composition.py` — вызов provision в `_walk_event` между началом и fill-фазой; wiring конструируется в `VirtualIntegrationBuilder`. Риск: изменение принятого H7.5-файла; зато точное соответствие N-1-докстрингу Stage C.
  * (A2) wrapper-композиция в `historical_engine/` (не трогает composition.py, но дублирует часть per-event протокола). Риск: рассинхронизация с каноническим протоколом при будущих коррекциях H7.5.
  * Рекомендация F0: A1 с минимальным диффом (2-4 строки вызова + инъекция зависимости), при обязательном AST/регресс-гейте.
* **Блокирует**: F2. Не блокирует F1/F3.
* **Доказательная база**: PREFLIGHT_REPORT §5.3, §7 (переход 6), §9.2; докстринг `position_context_wiring.py:35-41`.

### F0-OD-B — Производитель CertifiedAcceptedEvent (граница доверия)
* **Вопрос**: какой слой имеет право строить `CertifiedAcceptedEvent` («только после фактического принятия события») и как это закрепить кодом.
* **Почему владельцу**: Stage E честно задокументировала, что certification — контракт доверия, не криптография (`bar_progression.py:63-74`); выбор доверенного слоя — архитектурно-политическое решение.
* **Предложение F0**: производитель — модуль в композиционном слое (`historical_engine/`), который строит объект строго из `DispatchOutcome` успешного `process_event` (identity из инстанса, event из RuntimeEvent) и не имеет другого источника; закрепить AST-тестом: сертификация импортируется только этим модулем.
* **Блокирует**: F1.
* **Доказательная база**: PREFLIGHT_REPORT §7 (переход 7), §10.1.

### F0-OD-C — Режим исторического окна для parity (пост-фактум vs инлайн)
* **Вопрос**: Stage D wiring принимает только ЗАВЕРШЁННЫЙ `DeliveryReport` (`status=="DELIVERED"`, `prepared==delivered==len(events)` — `historical_context_wiring.py:314-330`). Для parity «на событии N во время прогона» этого недостаточно.
* **Варианты**: (C1) пост-фактум parity-харнесс на завершённом прогоне — в рамках принятых контрактов, рекомендовано для F1-F3; (C2) новый инлайн-оконный источник над потоком принятых событий in-flight прогона — НОВАЯ инфраструктура (новый BarWindowSource-вариант + собственный provenance-конвейер), отдельный этап с собственным allowlist.
* **Рекомендация F0**: C1 сейчас; C2 — отдельно и только если появится действительная потребность инлайн-контекста (например, будущие exit-блоки, требующие TC-2 на живом событии).
* **Блокирует**: только форму F3; не блокирует F1/F2.
* **Доказательная база**: PREFLIGHT_REPORT §7 (переход 5), §16 (риск 3).

## Раздел 4. МОЖНО РЕШИТЬ АРХИТЕКТУРНО (без торговой семантики; решается в спецификации этапа F1/F2/F3)

| ID | Вопрос | Кто решает | Прецедент |
|---|---|---|---|
| F0-AR-1 | Имена/пути новых файлов Stage F (см. FILE_MAP §12) | спецификация этапа + allowlist | Stage C row C allowlist |
| F0-AR-2 | Размещение модуля сертификации (`historical_engine/` vs новый пакет) | спецификация F1 (после F0-OD-B) | прецедент `exit_glue` вне защищённых пакетов (§15.2 спецификации) |
| F0-AR-3 | block_instance_id-владелец носителя (какой фиктивный/реальный блок-контур в F1) | спецификация F1; НЕ торговая семантика | Stage E S-23 (RuntimeState.blocks storage) |
| F0-AR-4 | Структура parity-отчёта (формат, метрики) | спецификация F3 | HE-4 MetricValue-статусы |
| F0-AR-5 | AST-границы новых модулей (запрещённые импорты) | спецификация каждого этапа | `test_import_boundaries.py`, `test_stage_e_ast_*` |
| F0-AR-6 | Порядок/состав regression-команд в stop gate | спецификация этапа | per-package протокол репозитория |

## Раздел 5. ЯВНЫЕ «НЕ РЕШАТЬ» (запрещено Частью 8 задания; зафиксировано для трассировки)

* Не выбирать трактовку NO_POSITION / NO_EXIT; не превращать missing в False; не допускать truthiness/coercion (OD-2).
* Не разрешать partial close (OD-7).
* Не вводить конвенцию OD-3 (носитель нейтрален; любой подсчёт от sequence запрещён — HE-P15 §6.8.2, `test_s24`).
* Не добавлять reset/migration fallback (OD-10).
* Не менять VPM lifecycle, Stage D/E, BlockExecutionContext v1, Decision Engine/DecisionInput/DecisionResult.
* Не создавать production composition root вне санкционированной точки (нет runnable entry в проекте by design).
* Не активировать исполнение, не добавлять брокера, не менять пороги/фильтры/стратегию.
* Не начинать исследование доходности (отдельная будущая работа).

## Раздел 6. Сводная таблица статусов

| Категория | ID |
|---|---|
| Решено | OD-2, OD-2b, OD-10, OD-1-дефолт, OD-12-shape, Stage B/C/D/E, HE-2-A, ED-1..31 |
| Не требуется для Stage F | OD-7, time-exit G, активация исполнения, финальный OD-2 mapping, OD-3 |
| Требуется owner decision до реализации | F0-OD-A, F0-OD-B, F0-OD-C |
| Решаемо архитектурно | F0-AR-1…F0-AR-6 |
| Запрещено решать | Раздел 5 (полный список Части 8 задания) |

**Итог F0**: для старта F1 достаточно решения F0-OD-B (и согласия с пост-фактум-режимом F0-OD-C=вариант C1). Для F2 обязательно F0-OD-A. Никакое решение не подменяет владельца; все предложения — с доказательствами в PREFLIGHT_REPORT.
