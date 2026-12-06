# SAMSUNG V4 — STAGE H.7.5 (PHASE 1.12: FINAL RATIFICATION STATUS SYNCHRONIZATION)
# BOUNDARIES_AND_DEPENDENCIES — КАРТА ЗАВИСИМОСТЕЙ, ПУБЛИЧНЫЕ API, ГРАНИЦЫ ВЛАДЕНИЯ

**Дата:** 2026-12-05 (пакет PHASE 1.7). ARCHITECTURE ONLY / DOCUMENTATION ONLY.
**База:** `9d7bcaf5157138501e4fa41b1310ea340427e7fc` (main; родитель
`d7056498…` — интеграция PHASE 1.6; дед `d7056498…` → `9d7bcaf…` =
только 8 файлов пакета PHASE 1.6). Все [ФАКТ] инспектированы по
дереву принятых файлов (дерево идентично
`b111f384…`/`9045939…`/`44c1bf7…`/`d4c3f05…`/`31b9932…`/`102c9c39…`/
`d7056498…`); ключевые [ФАКТ] пере-верифицированы на `9d7bcaf…`).
Принятые пакеты и контракты не изменяются.
**Метки (легенда пакета — полная в ARCHITECTURE_H7_5.md):** [ФАКТ] ≡ [UPSTREAM FACT]; [ПРЕДЛОЖЕНИЕ] ≡ [PROPOSED]; [ВОПРОС ВЛАДЕЛЬЦУ] ≡ [OWNER DECISION REQUIRED]; [БЛОКИРОВАНО] ≡ [BLOCKED]; [ОТЛОЖЕНО] ≡ [DEFERRED].
**Статус:** фиксирует карту зависимостей, потребляемые публичные API,
границы владения состоянием, защищённые upstream-контракты и
направление зависимостей для H.7.5. Контракты H.7.5 — ED-1…ED-31
OWNER-RATIFIED (PHASE 1.7; `OWNER_DECISION_MATRIX.md` §2;
историческая формулировка «Предложения — [ПРЕДЛОЖЕНИЕ / PROPOSED]
(ED-x)» superseded). **PHASE 1.1:**
§1.2/§2.1 — импорт-белый список и API-таблица дополнены типами
PositionView/PortfolioView (ED-21); §3 — API-проект обновлён
(bar_evidence ED-23; PositionStateSource ED-21). **PHASE 1.2:**
§3 — fill_outstanding_orders дополнен гейтом окна исполнения
(ED-27; E §3.1 шаг 2.0); §7 — ссылка на TOBL-H5-1…9.
**PHASE 1.3:** §2.1 — публичное чтение vpm.journal усилено
(шести-состояное совместное доказательство «реестры И PJ» — R §6.2;
INV-15 пере-формулирован; окно append-before-state VPM M3a2); §5 —
добавлен защищённый контракт F-A1 «watermark VPM без измерения
инструмента» (Correction A; E §1.4); §7 — скоуп инструмента события
H3; мульти-инструментальный FILL в одном rid — [БЛОКИРОВАНО],
композиционный контракт «один инструмент на rid» — [ПРЕДЛОЖЕНИЕ
ED-28; ВОПРОС ВЛАДЕЛЬЦУ] (ARCH §7/§12.5).
**PHASE 1.4 (VPM RECOVERY CORRECTIONS):** §2.1 — добавлена строка
`VirtualPositionManager.recover()` (ЯВНЫЙ протокольный шаг GLUE:
РОВНО ОДИН глобальный проход на recovery-сессию при детекции E2/E4 —
R §3.3; ED-30; INV-22; движок H7.5 recover() НЕ вызывает);
recovery_status-строка уточнена (публичное условие допуска ack K2a —
РОВНО RECOVERED); PositionJournal-строка дополнена (PHASE 1.5 —
точный API) verify_continuity() ВСЕГО журнала (без аргументов) +
verify_record(record) найденных записей как обязательной валидацией
K2a-детекции
(R §6.7 шаг 2); §2.1-примечание уточнено (реконструкция — РОВНО
публичным recover(), никаких приватных мутаций); последовательность
K2a (R §6.7) требует реконструкции операционного состояния VPM ДО
fill_applied (INV-21).
**PHASE 1.5 (RECOVERY API PRECISION AND SESSION BOUNDARIES):**
§2.1 — (а) PositionJournal-строка пере-формулирована по точному API
[ФАКТ journal.py:161-195, пере-верифицировано на `102c9c39…`]:
`verify_continuity()` — БЕЗ аргументов, непрерывность record_index
ВСЕГО журнала (проверка непрерывности PJ-выборки НЕ поддерживается);
`verify_record(record)` — валидация record_sha256 ОДНОЙ записи;
нормативная последовательность K2a-инспекции: выборка через
all_records()/journal_for(rid) → verify_continuity() всего PJ →
verify_record() найденных записей (R §6.7 шаг 2); (б) recover()-строка
дополнена ссылкой на формальное определение recovery-сессии
(R §3.3.1 — девять нормативных шагов; запреты per-ордерного/
«профилактического» прохода/автоповтора/новой сессии до завершения
предыдущей; ED-31 [ПРЕДЛОЖЕНИЕ]).
**PHASE 1.6 (E2/E4 RECOVERY SESSION CONSISTENCY):** §2.1 —
recover()-строка уточнена: триггер РОВНО ОДНОГО глобального прохода
recovery-сессии — РОВНО детекция состояния E2; детекция ТОЛЬКО E4
проход НЕ авторизует (E4 — Outcome 3 EXECUTION_BLOCKED по умолчанию,
ED-29; §6.2 строка E4; §7.5); E2-запущенный глобальный проход
технически replay-ит записи всех rid (включая E4-экземпляры) БЕЗ
авторизации разрешения E4 (R §3.3.1 шаги 6-7/10); recovery_status ==
RECOVERED — статус replay-механики VPM, НЕ доказательство
согласованности КАЖДОГО runtime_instance_id [ФАКТ manager.py:274-279;
EXG-гейт остаётся обязательным]; recover()-строка §2.1 и
«Чего H.7.5 НЕ делает с VPM» пере-формулированы accordingly;
формальное определение сессии — РОВНО ДВЕНАДЦАТЬ шагов (R §3.3.1,
расширен из девяти PHASE 1.5).
**PHASE 1.7 (OWNER RATIFICATION & FINAL ARCHITECTURE CONSISTENCY):
ратифицированы ED-1…ED-31 (делегированное техническое решение
владельца от 2026-12-05; исходные ID/трассируемость сохранены) и
решены U-4…U-10 (детали — OWNER_DECISION_MATRIX §3/§3.7).
Обязательные правки настоящего документа: (6.3 reset_state) —
параметр `reset_state` УДАЛЁН из blueprint `ExecutionEngine.recover()`
§3 (не имел определённого источника/схемы/контракта; H7.5 recover()
восстанавливает РОВНО собственный ExecutionJournal; VPM RESET
сверяется только через определённые публичные API и протоколы —
R §5-§7; внешний источник состояния НЕ вводится); (6.4 Import
whitelist) — тип `PositionTransition` ДОБАВЛЕН в разрешённые
публичные типы `virtual_position/` §1.2 (ED-19 расширен: §2.1 уже
перечислял его; confirm_fill_applied принимает его; EVENT_ORDERING
§3.3 проверяет его якоря; AST-гейт будущей реализации сверяется с
§1.2/§2.1); (6.1 Recovery cardinality) — §2.1 recover()-строка:
кардинальность сессии — МАКСИМУМ ОДИН глобальный проход; РОВНО ОДИН
при ≥1 E2; НОЛЬ при отсутствии E2 независимо от E4; per-ордерный
ЗАПРЕЩЁН (R §3.3 п.1/§3.3.1); (6.5 Multi-slot) — ED-28 ратифицирован:
один instrument_id на rid; мульти-инструментальный FILL в одном rid —
[БЛОКИРОВАНО]; при >1 открытых слотах движок НЕ выбирает произвольный
слот — fail-closed POSITION_VIEW_AMBIGUOUS/EXECUTION_BLOCKED;
multi-slot selector [ОТЛОЖЕНО/DEFERRED] (U-9); (§7 ТЗ) — H5 TOBL
гейт пере-собран без круговой зависимости: Pre-implementation proof
(НЕ требует H7.5-движка/журнала) и Post-implementation integration
proof (фактические EJ/PJ) — E §5.7.1/§5.7.2. Исторические
PHASE 1.1-1.6 блоки сохранены как история; противоречащие PHASE 1.7
формулировки superseded.

**PHASE 1.12 (FINAL RATIFICATION STATUS SYNCHRONIZATION):**
исключительно документальная синхронизация статусов — устранены
сохранившиеся метки «[ПРЕДЛОЖЕНИЕ]/[ВОПРОС ВЛАДЕЛЬЦУ]» в действующих
нормативных разделах настоящего документа, противоречащие
ратификации ED-1…ED-31 владельцем (PHASE 1.7;
OWNER_DECISION_MATRIX.md §2). Новые технические решения НЕ
принимаются; семантика ED-1…ED-31 не меняется; защищённые
upstream-контракты (вкл. метку «[ПРЕДЛОЖЕНИЕ базлайна]» унаследованных
OD-1…OD-16) не затронуты. Ратифицированные ED помечены
«РАТИФИЦИРОВАНО (PHASE 1.7)»; U-2 остаётся ОТКРЫТЫМ до фактического
прохождения GATE-2 PRE. Правки настоящего документа: §Статус (ED-x —
OWNER-RATIFIED); §1.2 (заголовок ED-19); §4 (строка ExecutionEngine —
ED-1). Исторические блоки PHASE 1.1–1.11 сохранены как история.

---

## 1. Карта зависимостей

### 1.1. Позиция в конвейере (поток данных)

```
H.3 RuntimeInstance ── H.5 dispatch (T-1) ── H.6 decide()
        │                                        │
        └── glue (владелец): align/build_input   │
                                │                │
                        reader.consume()  ───────┘   [ФАКТ H.7.0]
                                │
                    ┌───────────┴────────────┐
                    │  DecisionEvent (DC-1)  │
                    └───────────┬────────────┘
                                │
                 interpreter.interpret()     [ФАКТ H.7.1]
                                │ SignalRecord (DC-5)
              ┌─────────────────┤
              │ (FILL-режим)    │ (DIRECT-режим — текущий v1 [ФАКТ])
              ▼                 ▼
   ┌─────────────────┐   RiskContext (glue-адаптер PD-16 [ФАКТ])
   │ risk_gate.check │◄──────────┐
   └────────┬────────┘           │
            │ RiskVerdict (DC-6) │
            ▼                    │
   ┌───────────────────┐         │
   │ virtual_execution │  H.7.5  │ position_view()/portfolio_view()
   │ (ордер → филл)    │         │ (read-only публичные view [ФАКТ])
   └────────┬──────────┘         │
            │ VirtualFill +      │
            │ ExecutionPrice     │
            ▼                    │
   ┌───────────────────┐         │
   │ vpm.apply()       │  H.7.3.1┘ (fill-before-advance; E §1)
   └────────┬──────────┘
            │ PositionTransition (DC-7)
            ▼
   audit_ledger (H.7.4) — пассивный наблюдатель журналов слоёв
   через glue; слой EXECUTION в v1 НЕ активирован [ФАКТ]
```

### 1.2. Импорт-зависимости пакетов (ED-19 — РАТИФИЦИРОВАНО PHASE 1.7; историческое «предложение ED-19» superseded)

| Пакет | Импортирует (публичные API) | Основание |
|---|---|---|
| `virtual_execution/` | `validators/` (canonical/immutability, H.2) | конвенции [ФАКТ] |
| | `decision_stream/` — только ТИПЫ уведомлений (ResetNotice для on_reset) | DC-2 [ФАКТ] |
| | `signal_interpretation/` — только ТИП SignalRecord (structural isinstance) | DC-5 [ФАКТ] |
| | `risk_gate/` — только ТИП RiskVerdict (structural isinstance) | DC-6 [ФАКТ] |
| | `virtual_position/` — ТОЛЬКО контрактные объекты/функции: `ExecutionPrice`, `MarketDataView`, `PositionOperationPolicy`, `validate_execution_price_causality`, `execution_price_sha256_of`, `PositionView`, `PortfolioView` (read-only типы view — ровно типы, НЕ manager), **PHASE 1.7 (ED-19 расширен): `PositionTransition` (тип перехода DC-7: метод `confirm_fill_applied` принимает этот тип — BOUNDARIES §3; EVENT_ORDERING §3.3 верифицирует его якоря; публичный факт: `virtual_position/model.py:362-363`, экспорт `virtual_position/__init__.py:130/151`)** | ED-19/ED-21 (ED-19 расширен PHASE 1.7); шов [ФАКТ DOWNSTREAM_INTEGRATION §4 H.7.3.4] |
| | `decision_engine/` — ТОЛЬКО опосредованный bootstrap (прецедент `virtual_position/manager.py:63-69` [ФАКТ]) | прецедент bootstrap |
| `virtual_execution/` НЕ импортирует | `runtime_orchestration/`, `virtual_position.manager` (класс VirtualPositionManager), `audit_ledger/`, `strategy_runtime/` напрямую | N-11-направление; ED-19 |

Обоснование ED-19: объект `ExecutionPrice` — ПРИНЯТЫЙ контрактный
тип; `vpm.apply()` проверяет `isinstance(execution_price, ExecutionPrice)`
[ФАКТ manager.py guard 1] — филл обязан нести именно этот тип,
поэтому импорт типа из `virtual_position/` структурно обязателен и
является следствием принятого шва, а не новым решением. Класс
VirtualPositionManager НЕ импортируется: вызовы `apply()/advance()/
on_reset()` выполняет glue (прецедент glue-исполнения протокола
C-1…C-10 [ФАКТ manager.py module docstring]; PD-20 — роль glue
[ФАКТ EVENT_ORDERING §2]).

### 1.3. Направление зависимостей — без циклов

```
H.2 validators ──► H.3 strategy_runtime ──► H.5 runtime_orchestration
        └──────────────► H.6 decision_engine ──► H.7.0 decision_stream
                                   └──────────► H.7.1 signal_interpretation
                                                        │
                                       H.7.2.5 risk_gate◄┘
                                                        │
                                      H.7.3.1 virtual_position◄┘
                                                        │
                                      H.7.5 virtual_execution◄┘ (ТИПЫ/валидатор;
                                            │                    НЕ manager)
                                            └── glue вызывает vpm.*
                                      H.7.4 audit_ledger◄── (читает журналы
                                             через glue; НИЧЕГО не импортирует
                                             из downstream-слоёв [ФАКТ OD-6])
```

* Стрелки — «импортирует публичный API»; обратные импорты запрещены
  (N-11 [ФАКТ `DOWNSTREAM_ARCHITECTURE.md` §5.1]).
* H.7.5 НЕ импортирует H.7.4 (нет обратной/боковой зависимости);
  H.7.4 НЕ импортирует H.7.5 (только публичное ЧТЕНИЕ журнала через
  glue — [ФАКТ `DOWNSTREAM_INTEGRATION.md` §2 H.7.4]).
* Проверяемость: AST-гейт будущей стадии реализации (прецедент групп
  J H.5/H.6 [ПРИНЯТО; `DOWNSTREAM_ARCHITECTURE.md` §5.1]) — запрет
  импортов `runtime_orchestration`, `audit_ledger`,
  `virtual_position.manager` и любых приватных имён (`_`-префикс).

## 2. Потребляемые публичные API (исчерпывающе; только [ФАКТ]-существующие)

### 2.1. H.7.3.1 virtual_position/

| API | Использование в H.7.5 | Ссылка [ФАКТ] |
|---|---|---|
| `ExecutionPrice` (тип) | несётся филлом; передаётся glue в vpm.apply() | `virtual_position/pricing.py:96` |
| `validate_execution_price_causality(price, signal, policy=)` | pre-flight причинности ДО FILL_CREATED (та же функция, что валидирует VPM — согласование исходов) | `pricing.py:360`; экспорт `__init__.py:166-167` |
| `execution_price_sha256_of(payload)` | identity-проверка цены | `pricing.py:211` |
| `PositionOperationPolicy` (тип) + `direction_for()`/`quantity_for()`/`provider_registered()`/`config_sha256` | sizing/direction/provider-доверие; тот же объект передан VPM | `policy.py:603-613`; `build_policy()` :628 |
| `VirtualPositionManager.position_view(rid)` | поставляется glue-источником PositionStateSource (ED-21; ARCH §4.7); поля view — [ФАКТ model.py:594-660]; возвращает None для неизвестного rid, режет PositionInputError при >1 открытых слотах [ФАКТ manager.py:1729-1756] | `manager.py:1729-1756` |
| `VirtualPositionManager.portfolio_view(rid)` | [PHASE 1.1 ED-21] публичный источник freshness-привязки (runtime_instance_id + confirmed/applied watermark + reset_version_anchor + reset_seen [ФАКТ views.py:91-102]) для snapshot/staleness | `manager.py:1758-1809` |
| `VirtualPositionManager.is_applied(rid, decision_sha256)` | pre-check повторного применения (recovery/протокол; Outcome-инспекция R §6) | `manager.py:1675-1682` |
| `VirtualPositionManager.transition_for(rid, decision_sha256)` | верификация якорей перехода перед fill_applied (Outcome 1 R §6.3) | `manager.py:1684-1695` |
| `VirtualPositionManager.confirmed_watermark(rid)` / `applied_watermark(rid)` / `reset_version_anchor(rid)` / `epoch_floor(rid)` | проверки watermark'ов/якоря эпохи (кросс-журнальный гейт; staleness-правило ED-21) | `manager.py:1697-1719` |
| `VirtualPositionManager.config_sha256` | [PHASE 1.1 ED-21] публичная сверка привязки разделяемой политики: == policy.position_config_sha256 | `manager.py:270-272` |
| `VirtualPositionManager.recovery_status` | cross-recovery сверка статуса восстановления; **PHASE 1.4 (ED-30):** публичное условие допуска ack K2a — РОВНО RECOVERED после прохода (R §6.7 шаг 4); RECOVERED ≠ RECOVERY_CONSISTENCY_PASSED (EXG-гейт остаётся обязательным) | `manager.py:274-279` |
| `VirtualPositionManager.recover()` | **PHASE 1.4 (Correction B; ED-30 — РАТИФИЦИРОВАН PHASE 1.7):** ЯВНЫЙ протокольный шаг GLUE в recovery-сессии — **PHASE 1.7 (исправление 6.1): кардинальность — МАКСИМУМ ОДИН ГЛОБАЛЬНЫЙ проход на recovery-сессию; РОВНО ОДИН проход, ЕСЛИ обнаружен хотя бы один E2; РОВНО НОЛЬ проходов, если E2 отсутствует — НЕЗАВИСИМО от наличия E4; per-order/«профилактический» проход ЗАПРЕЩЁН (R §3.3 п.1/§3.3.1)** (все rid/все переходы; без аргументов [ФАКТ manager.py:1315-1373]); детекция ТОЛЬКО E4 проход НЕ авторизует — **E4 — Outcome 3 EXECUTION_BLOCKED ЕДИНСТВЕННОЕ поведение v1 (РАТИФИЦИРОВАНО ED-29 — PHASE 1.7: ни re-delivery ResetNotice, ни реконструкция RESET через VPM recover НЕ разрешены; обе альтернативы [ОТЛОЖЕНО/DEFERRED] за пределы v1)**; E2-запущенный проход технически replay-ит и E4-записи БЕЗ авторизации разрешения E4 — R §3.3.1 шаги 6-7/10); **PHASE 1.5: recovery-сессия формально определена R §3.3.1 (РОВНО ДВЕНАДЦАТЬ нормативных шагов от остановки доставки до возобновления — PHASE 1.6, расширен из девяти; запреты per-ордерного/«профилактического» прохода/автоповтора/новой сессии до завершения предыдущей; РАТИФИЦИРОВАНО ED-31 — PHASE 1.7);** детерминированный replay СОБСТВЕННОГО PositionJournal (state_registry/transition_map/slots; оба watermark'а + якорь НЕЗАВИСИМО [ФАКТ manager.py:1315-1373/1540-1669]); успех → RECOVERED + position_recovery_completed per rid [ФАКТ manager.py:1349-1373] — RECOVERED НЕ доказывает согласованность каждого экземпляра [ФАКТ manager.py:274-279: RECOVERY_CONSISTENCY_PASSED — внешняя резолюция гейта; EXG-гейт остаётся обязательным — PHASE 1.7: R §4.1 per-rid EXG-результаты (EXG_RID_PASSED/EXG_RID_FAILED) и общий результат сессии SESSION_PASSED/SESSION_FAILED]; дефект журнала → UNRECOVERED fail-closed [ФАКТ manager.py:1345-1348]; повторы — только по новым E2-доказательствам/решению владельца (recovery-цикл запрещён — INV-22; E4-только доказательства НЕ авторизуют повтор — ED-29); движок H7.5 его НЕ вызывает (строка ниже) | `manager.py:1315-1373` |
| `PositionJournal` (через `vpm.journal`) — только glue читает all_records/digest | glue-сверки; H.7.5 сам PositionJournal НЕ открывает; **PHASE 1.3:** обязательный канал совместного доказательства применения/неприменения (реестры И PJ — шести-состояный протокол R §6.2; окно append-before-state VPM M3a2 [ФАКТ manager.py:995-1008/1058-1068]; INV-15 пере-формулирован); **PHASE 1.5 (точный API [ФАКТ journal.py:161-195]):** `verify_continuity()` —
без аргументов, непрерывность record_index ВСЕГО журнала (выборка НЕ
является объектом проверки непрерывности); `verify_record(record)` —
валидация record_sha256 ОДНОЙ записи; нормативная последовательность
K2a-детекции ДО реконструкции: публичная выборка `all_records()`/
`journal_for(rid)` [ФАКТ journal.py:125-134] → `verify_continuity()`
всего PJ → `verify_record(record)` найденных записей → количество
кандидатов + identity-связка (R §6.7 шаг 2) | `journal.py:56-199; :161-195` |
| `PositionTransition` (тип) | чтение якорей результата apply() | `model.py:363` |

Чего H.7.5 НЕ делает с VPM: не конструирует, не вызывает
`advance()/apply()/on_reset()/recover()` (это glue; **PHASE 1.4
уточнение:** `VirtualPositionManager.recover()` вызывается glue
ИСКЛЮЧИТЕЛЬНО как ЯВНЫЙ протокольный шаг recovery-сессии — **PHASE 1.7: МАКСИМУМ ОДИН глобальный проход на сессию; РОВНО ОДИН при ≥1 E2; НОЛЬ при отсутствии E2 независимо от E4 (R §3.3 п.1/§3.3.1; ED-30/ED-31 РАТИФИЦИРОВАНЫ PHASE 1.7)** (R §3.3/§3.3.1; ED-30;
**PHASE 1.6/1.7: детекция ТОЛЬКО E4 проход НЕ авторизует — Outcome 3 по
умолчанию — ЕДИНСТВЕННОЕ поведение v1, ED-29 РАТИФИЦИРОВАН PHASE 1.7; R §6.2 строка E4/§7.5**);
движок H7.5 recover() НЕ вызывает НИ в какой форме — граница
N-11/ED-19 сохранена: вызов выполняется glue-оркестратором, движок
потребляет публичные read-результаты), не читает
приватные `_InstanceState`/`_SlotState` (S-12-зеркало), не «чинит»
VPM при расхождении (инцидент владельцу).

### 2.2. H.7.0 decision_stream/

| API | Использование | Ссылка [ФАКТ] |
|---|---|---|
| `ResetNotice` (тип; поля `runtime_instance_id`, `trigger`, `stream_epoch_after`, `state_version_after`, `event_id`, `sequence_number`, `execution_run_id`, `instrument_id`) | вход `engine.on_reset()` | `notices.py:99-115` |
| элементы потока (DecisionEvent/ResetNotice/SuspensionNotice/DeliveryFailureNotice) | glue доставляет движку только ResetNotice; DecisionEvent — опосредованно через SignalRecord/RiskVerdict | DC-1…DC-4 [ФАКТ] |

Чего H.7.5 НЕ делает: не вызывает `consume()/replay()`, не знает о
реестрах Reader'а (границы слоя [ФАКТ DC-1]).

### 2.3. H.7.1 signal_interpretation/ и H.7.2.5 risk_gate/

| API | Использование | Ссылка [ФАКТ] |
|---|---|---|
| `SignalRecord` (тип) | структурная валидация входа ордера; якоря события | DC-5 [ФАКТ] |
| `RiskVerdict` (тип) + поля `allowed`, `verdict_status`, `reason_code`, `verdict_sha256` | допуск к созданию ордера (allowed=True [ФАКТ]; связка пары) | `verdict.py:147-190` |

PERMITTED ≠ приказ [ФАКТ verdict.py docstring]: H.7.5 не трактует
вердикт как команду; для EXIT — integrity-only pass-through
[ФАКТ `DOWNSTREAM_INTEGRATION.md` §1 п.3 H.7.3].

### 2.4. H.2 validators/

`canonical_json` / `canonical_sha256` / `deep_freeze` / `jsonable_copy`
— идентичность и иммутабельность [ФАКТ конвенций `DATA_CONTRACTS.md` §1].

### 2.5. Что H.7.5 НЕ потребляет

* `runtime_orchestration/` — напрямую НЕ импортирует; порядок
  доставки обеспечивает glue (T-1 [ФАКТ]; зеркально Ledger — [ФАКТ
  `DOWNSTREAM_INTEGRATION.md` §6 строка H.5]).
* `decision_engine/` — не импортирует (решения уже интерпретированы
  upstream); bootstrap-прецедент опционален (§1.2).
* `audit_ledger/` — не импортирует и не вызывает (INV-11).
* `strategy_runtime/` (H.3) — не импортирует; якоря событий приходят
  в контрактах DC-5/DC-6 (S-4 [ФАКТ]).

## 3. Публичный API H.7.5 (проект для ТЗ реализации; ED-1)

Blueprint-подписи (финализируются в ТЗ реализации; здесь —
архитектурная форма):

```
class VirtualExecutionEngine:
    def __init__(self, *, policy: PositionOperationPolicy,
                 config: ExecutionConfig,
                 state_source: PositionStateSource,   # PHASE 1.1 ED-21
                 ) -> None
    # recovery_status: str  (UNRECOVERED | RECOVERED_EMPTY | RECOVERED)
    # config_sha256: str    (execution_config_sha256; N-22)
    # journal: ExecutionJournal

    def process_allowed_decision(self, signal: SignalRecord,
                                 verdict: RiskVerdict, *,
                                 processing_timestamp: str | None = None
                                 ) -> VirtualOrder | OrderNotCreatedOutcome
    # DC-8 точка входа; позиционные проверки — РОВНО через
    # state_source (ED-21); fail-closed при execution_enabled=False (ED-18)

    def fill_outstanding_orders(self, rid: str,
                                bar_evidence: Mapping,          # ED-23
                                price_provider: PriceEvidenceProvider, *,
                                processing_timestamp: str | None = None
                                ) -> tuple[FillOutcome, ...]
    # fill-фаза события T: ГЕЙТ ОКНА (ED-27; PHASE 1.2 — E §3.1 шаг 2.0:
    # для каждого PENDING-ордера confirmed == S-якоря РОВНО; не-
    # квалифицирующее событие → order_cancelled(EXECUTION_WINDOW_EXPIRED)
    # ДО advance) → bar-доказательства (P §1.4) → pre-flight →
    # fill_created (payload несёт recovery_inputs — ED-22); возврат
    # обязательств apply для glue (ED-10)

    def confirm_fill_applied(self, fill_sha256: str,
                             transition: PositionTransition) -> Mapping
    # верификация якорей + append fill_applied; no-op при повторе

    def on_reset(self, notice: ResetNotice, *,
                 processing_timestamp: str | None = None) -> Mapping
    # шаги 1-3 RESET-протокола (ED-12 + ED-25 Outcome-инспекция); шаг 4
    # (vpm.on_reset) — glue

    def verify_reset_consistency(self, rid: str) -> Mapping
    # шаг 5 RESET-протокола; несогласованность → EXECUTION_BLOCKED

    def recover(self) -> None
    # replay СОБСТВЕННОГО ExecutionJournal; RECOVERY_ACK (ED-11);
    # PHASE 1.1: RESET-сверка несимметричных окон (R §7)
    # PHASE 1.7 (исправление 6.3): параметр `reset_state` УДАЛЁН
    # из blueprint — не имел определённого источника/схемы/контракта
    # в остальных документах; H7.5 recover() восстанавливает РОВНО
    # собственный ExecutionJournal; VPM RESET сверяется ТОЛЬКО через
    # определённые публичные API и протоколы (R §5-§7); внешний
    # источник состояния НЕ вводится (ED-11/ED-31 — РАТИФИЦИРОВАНЫ PHASE 1.7)

    def pending_orders(self, rid: str | None = None) -> tuple
    def order_for(self, rid: str, decision_sha256: str) -> VirtualOrder | None
    # read-only реестры

class PositionStateSource (протокол; PHASE 1.1 ED-21 — реализуемый glue):
    position_view(rid) -> PositionView | None
    portfolio_freshness(rid) -> Mapping
    is_applied(rid, decision_sha256) -> bool
    transition_for(rid, decision_sha256) -> PositionTransition | None
    confirmed_watermark(rid) -> tuple | None
    applied_watermark(rid) -> tuple | None
    reset_version_anchor(rid) -> int | None
    epoch_floor(rid) -> int | None
    policy_config_sha256() -> str
```

`PriceEvidenceProvider` — протокол, которому удовлетворяет
доверенный glue-provider (`EXECUTION_PRICE_POLICY.md` §1): возвращает
`ExecutionPrice` или явный отказ с причиной закрытого словаря;
**PHASE 1.1 (ED-23):** `price_for(*, order, bar_evidence)` —
иммутабельные bar-доказательства (P §1.4) вместо «голого» anchor.
Никакого I/O в ядре движка: provider и state_source вызываются
движком как внедрённые доверенные зависимости (композиция;
N-20 — I/O вне ядра).

## 4. Границы владения состоянием

Инвентаризация (зеркало [ФАКТ] `SAFETY_AND_STATE_MODEL.md` §1;
строка Execution конкретизирована):

| Владелец | Состояние | Ключ изоляции | Персистентность |
|---|---|---|---|
| H.7.5 ExecutionEngine (ED-1 — РАТИФИЦИРОВАНО PHASE 1.7; историческая метка «[ПРЕДЛОЖЕНИЕ]» superseded) | реестр ордеров (по order_sha256), реестр филлов, state-registry применённых решений (rid, epoch, decision_sha256) — дедуп контента, реестр конфликтов, реестр выдачи provider-отказов | runtime_instance_id (+ order_sha256/fill_sha256) | в памяти + append-only ExecutionJournal; replay-восстановление (PD-13-зеркало); durable — H.7.6 |
| H.7.5 ExecutionJournal | append-only записи (§8) | runtime_instance_id | в памяти; реинжекция журнала — glue (H.7.6) |

Правило неизменно: ни один слой не пишет в состояние другого слоя и
H.3/H.5/H.6 [ФАКТ]; обмен — только через контракты DC-1…DC-9 и
публичные API. H.7.5 не «отнимает» у VPM ни одного поля состояния
позиции: позиция остаётся у VPM (PD-16-граница владения [ФАКТ]).

## 5. Защищённые upstream-контракты (неизменяемые для H.7.5)

| Контракт | Источник | Что H.7.5 обязан сохранять |
|---|---|---|
| DC-1…DC-4 (DecisionEvent/ResetNotice/SuspensionNotice/DeliveryFailureNotice) | H.6.2 §3-§6; H.7.0 [ФАКТ] | формы, идемпотентность, RESET-правила; никаких расширений |
| DC-5 SignalRecord | H.6.2 §7; H.7.1 [ФАКТ] | verbatim-якоря;signal_kind словарь (V-11=ACCEPT) |
| DC-6 RiskVerdict | H.6.2 §8; H.7.2.4/2.5 [ФАКТ] | allowed-семантика; PERMITTED ≠ приказ |
| DC-7 PositionTransition/PositionJournal | H.6.2 §9; H.7.3 [ФАКТ] | apply-протокол, два реестра PD-17, RESET_CLEARING |
| DC-8 VirtualOrder/VirtualFill | H.6.2 §10 [ФАКТ] | поля-минимум; N-12; ровно-один-раз fill |
| DC-9 AuditRecord | H.6.2 §11; H.7.4 [ФАКТ] | AUDIT_LAYERS; EXECUTION — резерв |
| ExecutionPrice provenance | `EXECUTION_PRICE_PROVENANCE_CONTRACT.md` §1-§9 (PD-6/PD-7/PD-8) [ФАКТ] | цена не выбирается H.7.3-обходом; fallback-запреты; PD-7 точность |
| PD-1…PD-20 | `H7_3_1_OWNER_DECISIONS.md` [RESOLVED] | sizing/direction/RESET/recovery/ordering |
| OD-1…OD-16 | H.7.4 `OWNER_DECISION_MATRIX.md` [ПРЕДЛОЖЕНИЕ базлайна] | границы Audit Ledger; условие per-record identity для EXECUTION |
| N-9/N-12/N-14/N-15/N-20/N-21/N-22/N-23/S-1…S-12 | H.6.2 [ФАКТ] | сквозные конвенции безопасности |
| F-1/F-2, PD-20-протокол, A+2-якорь | `EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md` [ФАКТ] | watermark-протокол не ослабляется |
| H5 T-1/T-2/R-1/P-7/P-8 | `runtime_orchestration/event_loop.py` [ФАКТ] | batch-семантика и порядок не изменяются |
| **F-A1 (PHASE 1.3): watermark VPM БЕЗ измерения инструмента | advance(rid, stream_epoch, state_version) — РОВНО три аргумента; confirmed/applied ключуются ТОЛЬКО rid [ФАКТ manager.py:432-433/1709-1719]; событие H3 несёт РОВНО ОДИН instrument_id [ФАКТ events.py:197-199] | окно ED-27 в скоупе rid; ≤1 outstanding-ордер на rid; мульти-инструментальный FILL в одном rid — [БЛОКИРОВАНО] (E §1.4; INV-19; **PHASE 1.7: ED-28 РАТИФИЦИРОВАН — один instrument_id на runtime_instance_id; multi-slot selector не входит в v1 (U-9 DEFERRED); >1 открытых слотов → fail-closed POSITION_VIEW_AMBIGUOUS/EXECUTION_BLOCKED — движок НЕ выбирает произвольный слот**) |

## 6. Запреты стыковки (сводка; проверяемо)

1. Никаких записей в состояние/журналы других слоёв.
2. Никаких приватных чтений (`_`-имена) принятых пакетов.
3. Никаких вызовов lifecycle H.3/H.5; никакой отмены приостановок
   H.6 (P-24 [ФАКТ]).
4. Никаких записей в H.7.4 (Audit Ledger — единственный писатель
   chain; H.7.5 его не вызывает).
5. Никаких брокеров/сети/реальных ордеров (N-9 [ФАКТ]).
6. Никаких новых журнальных kind вне закрытых словарей §8.2 без
   решения владельца (N-20).
7. Никакой подмены отсутствующих якорей фиктивными значениями
   (AL-6/N-20-зеркало; «никаких фиктивных значений»).
8. Никаких молчаливых no-op на недопустимых переходах (§6.2 задания).
9. Никаких изменений accepted-файлов (§4 задания) — нарушение =
   дефект поставки, выявляется SHA-манифестами принятых стадий.

## 7. Совместимость с принятыми стадиями (проверка границ)

| Стадия | Контактная точка | Совместимость |
|---|---|---|
| H.2 | canonical/deep-freeze | использование по публичному API; без изменений |
| H.3 | якоря событий в DC-5/DC-6 | H.7.5 не знает H.3 напрямую; без изменений; событие несёт РОВНО ОДИН instrument_id [ФАКТ events.py:197-199] (PHASE 1.3 Correction A: один BAR_CLOSED не может квалифицировать ордера двух инструментов) |
| H.5 | T-1 порядок; run()/merge | glue-уровень; гипотеза singleton-run — E §5 (жёсткий гейт TOBL-H5-1…9, вкл. TOBL-H5-9 окно ED-27); H.5 не меняется |
| H.6 | решения через Reader | без изменений; приостановки соблюдаются (E §7) |
| H.7.0 | DC-1…DC-4 | потребление только glue; без изменений |
| H.7.1 | DC-5 | потребление типов; без изменений |
| H.7.2.5 | DC-6 | потребление вердиктов; без изменений |
| H.7.3.1 | шов FILL-режима (§4 DOWNSTREAM H.7.3.4) | VPM не изменяется РАДИ H.7.5; glue вызывает существующие API; FILL-режим — конфигурация glue |
| H.7.4 | слой EXECUTION — резерв | без изменений; активация — отдельная будущая фаза (§11 ARCHITECTURE) |
