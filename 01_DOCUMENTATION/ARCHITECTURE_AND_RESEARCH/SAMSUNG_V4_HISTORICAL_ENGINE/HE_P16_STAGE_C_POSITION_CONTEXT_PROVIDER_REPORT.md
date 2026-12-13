# HE-P16 — STAGE C — POSITIONCONTEXT PROVIDER + READ-ONLY VPM WIRING — ОТЧЁТ О ПОСТАВКЕ

Документ: `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/HE_P16_STAGE_C_POSITION_CONTEXT_PROVIDER_REPORT.md`

Тип деятельности: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION / NO AUTOMATIC
EXECUTION ACTIVATION. Коммит/push/PR/merge/tag НЕ создавались; поставка —
ZIP, извлекаемый непосредственно в корень репозитория.

---

## 1. Идентификация задачи и точный baseline

| Параметр | Значение |
| --- | --- |
| Обязательный baseline HEAD | `c512967e9c522995ac871f199a92f6fafe56c55b` (verified: HEAD == origin/main на момент начала работ; `git ls-remote` + `git fetch`) |
| Previous Stage B implementation | `a6e7a7a361f451885893c79dd45bb43000559d69` |
| Branch | `main` (локальная ветка выставлена на baseline; fast-forward, истории не менялись) |
| Tracked файлов на baseline | 1038 |
| `git status --porcelain` до работ | 0 записей |
| Python / pytest | **Python 3.11 в данной среде НЕДОСТУПЕН** (см. §19 «ограничения»); тесты выполнены на установленной среде HE-P16: Python 3.12.16, pytest 9.0.2, Linux 5.10.134 |
| Дата прогонов (UTC) | 2026-12-13, 20:18–20:49 |
| Дата выполнения | 2026-12-13 |

Baseline gate (ТЗ §2) выполнен первым действием: fetch, проверка HEAD,
чистого дерева, запись окружения, SHA-256 манифест всех 1038 tracked
файлов (`work/hep16_stage_c_evidence/baseline_tracked_sha256.txt`, вне
рабочего дерева).

## 2. Фактически инспектированный публичный API VPM (source-verified)

Инспекция выполнена по исходникам baseline (не по именам спецификации):

| Факт | Источник (строки на baseline) |
| --- | --- |
| `VirtualPositionManager.position_view(rid) -> Optional[PositionView]`; None = неизвестный rid; >1 открытых слотов -> `PositionInputError` (структурный отказ производства вида); FLAT-вид несёт None-поля (никогда нули) | `virtual_position/manager.py:1755-1782` |
| `VirtualPositionManager.confirmed_watermark(rid) -> Optional[(epoch, version)]` — авторитетная подтверждённая пара; None при confirmed==OPEN-сентинел («эпоха открыта, подтверждений нет») | `manager.py:1735-1739`, `manager.py:510-588` (advance — единственная запись freshness) |
| `VirtualPositionManager.portfolio_view(rid, *, mark)` | `manager.py:1784-1817` (не требуется для slot resolution — не используется) |
| `VirtualPositionManager.journal` / `PositionJournal.journal_for(rid)` / `verify_record` — публичный самоверифицируемый канал записей | `manager.py:316-318`; `virtual_position/journal.py:129,161` |
| `PositionView` (frozen): position_id, direction, status, opened_qty, remaining_qty, avg_entry_price, accrued_entry_fee, fees_paid_total, realized_pnl, opened_event_anchor, stream_epoch, last_transition_anchor, pnl_unresolved, closed_by. **position_seq НЕ carries** [FACT] | `virtual_position/model.py:594-633`; `virtual_position/views.py:43-77` |
| `PositionTransition.position_seq`; `VirtualPosition.position_seq`; записи журнала несут position_seq (TRANSITION_IDENTITY_FIELDS) | `model.py:160,377,347-361`; `manager.py:968-1000` |
| `advance(rid, epoch, version)` — единственная запись freshness; вызывается ТОЛЬКО из fill-пути композиции | `manager.py:494-588`; `virtual_execution/composition.py:789` |
| Прецедент классификации отказов чтений: PositionInputError -> AMBIGUOUS; неожиданное исключение -> UNAVAILABLE; чужой тип -> INVALID | `virtual_execution/composition.py:99-202` (VpmPositionStateSource, CORRECTION C §3.1) |
| Composition identity: `RuntimeInstanceIdentity` (runtime_instance_id/strategy_id/strategy_version/definition_hash/profile_id/profile_version/instrument_id/execution_run_id) | `Samsung_V4_STAGE_H3/.../strategy_runtime/identity.py:92-130` |
| `RuntimeState` (frozen): state_version, event_stream_epoch, … | `strategy_runtime/state.py:124-141` |
| `RuntimeEvent` (frozen): event_id/event_type/instrument_id/event_time/sequence_number/payload/source/execution_run_id/stream_epoch | `strategy_runtime/events.py:183-210` |
| **Хеш-аксессора состояния позиции в публичном API VPM НЕТ** (PositionView хеша не несёт; manager не публикует state hash) | verified: `model.py`, `manager.py`, `canonical.py` |

## 3. Фактически использованный публичный API Stage B

Только принятые API, без изменений Stage B:

- `PositionContext`, `PositionSection`, `PositionContextState`,
  `PositionContextFactory.build_open / build_flat / verify_fresh`,
  `recomputed_position_state_sha256`,
  `PositionContextInvalidError` / `PositionContextStaleError`
  (`exit_contracts/position_context.py` — байт-идентичен baseline).
- `PositionContextFactory` выполняет ВСЮ валидацию секции/заголовка и
  ВСЁ хеширование (H.2 `canonical_sha256`); провайдер не дублирует ни
  валидацию, ни хеширование, не создаёт второго хеш-алгоритма (§10).

## 4. Точное отображение источник -> контракт (OPEN)

| PositionSection | Источник (VPM public) | Проверка |
| --- | --- | --- |
| `position_id` | `PositionView.position_id` | hex64, точное совпадение с записью журнала OPENED |
| `position_side` | `PositionView.direction` | закрытый словарь LONG/SHORT |
| `entry_price` | `PositionView.avg_entry_price` | конечное число > 0 |
| `opened_event_anchor` | `PositionView.opened_event_anchor` | E-77 шесть ключей, event_time=None вербатимно; перекрестная сверка с записью журнала (event_id/event_type/sequence_number/stream_epoch/state_version_after) |
| `opened_qty` | `PositionView.opened_qty` | конечное число > 0 |
| `accrued_entry_fee` | `PositionView.accrued_entry_fee` | конечное число >= 0 |
| `stream_epoch` (позиции) | `PositionView.stream_epoch` | int >= 1; РАВЕН авторитетной эпохе watermark (позиция не может быть открыта в чужой эпохе) |
| `position_seq` | запись OPENED-перехода публичного журнала VPM (см. §6.2 реконциляцию) | ровно одна запись по (position_id, stream_epoch); int >= 1 |
| `remaining_qty` | `PositionView.remaining_qty` | конечное число > 0 |
| `fees_paid_total` | `PositionView.fees_paid_total` | конечное число >= 0 |
| `realized_pnl` | `PositionView.realized_pnl` | конечное число |
| `status` | `PositionView.status` == "OPEN" | закрытый словарь; CLOSED/CLEARED в view не производятся, defensive-ветка -> INVALID |

FLAT: `PositionView.status == "FLAT"` с защитной сверкой «FLAT не несёт
вхождения» (position_id/direction/qty/avg — None, прецедент
`model.py:617-624`); конверт — `PositionContextFactory.build_flat` с теми
же якорными членами; секция ОТСУТСТВУЕТ; никаких нулей (I-13).

## 5. Отображение шести компонент якоря

| Компонента | Composition-side expectation | VPM-side actual (второй источник) | Где сверяется |
| --- | --- | --- | --- |
| `runtime_instance_id` | composition identity (duck-typed `RuntimeInstanceIdentity`) | запись журнала OPENED `payload.runtime_instance_id` | провайдер (RUNTIME_IDENTITY_MISMATCH) + wiring (структура) |
| `execution_run_id` | composition identity | запись журнала OPENED + `event.execution_run_id` | провайдер (RUN_IDENTITY_MISMATCH) + wiring cross-check |
| `instrument_id` | composition identity | запись журнала OPENED + `event.instrument_id` | провайдер (INSTRUMENT_MISMATCH) + wiring cross-check |
| `stream_epoch` | composition state (`event_stream_epoch`) | `confirmed_watermark(rid)[0]` + `PositionView.stream_epoch` | провайдер (STALE_STREAM_EPOCH / CONTRADICTORY_POSITION_EPOCH) + wiring (event vs state) |
| `state_version` | composition state (`state_version`) | `confirmed_watermark(rid)[1]` | провайдер (STALE_STATE_VERSION) |
| `state_sha256` | закрепляется wiring'ом из построенного фабрикой конверта (см. §6) | `PositionContext.position_state_sha256` | провайдер (PINNED_HASH_MISMATCH при ExpectedAnchor) + wiring `verify_fresh` (класс B) |

Точное равенство, никаких допусков/окон/staleness-подстановок; любое
несовпадение — typed INVALID/отказ, никогда FLAT (I-3).

## 6. Реконциляция `state_sha256` ↔ `position_state_sha256` (обязательный разбор ТЗ §3)

**Факт инспекции:** публичный API VPM НЕ предоставляет аксессора хеша
состояния позиции (PositionView не несёт хеша; manager не публикует
state hash; хеш-примитивы `virtual_position/canonical.py` обслуживают
identity payload'ы переходов/сигналов, а не «текущее состояние
позиции»).

**Ратифицированная семантика (спецификация §6.1.1, примечание о
переименовании + §6.1.4):** шестая компонента якоря `state_sha256` И
ЕСТЬ `position_state_sha256` конверта — канонический sha256 (H.2)
ПОЛНОГО контрактного представления закреплённого состояния (заголовок +
секция, без самого hash-поля и без context_id), вычисляемый Stage B
фабрикой. Это НЕ «заменяющий хеш из неполного PositionView»: хеш
считается только по ПОЛНОЙ фабрично-валидированной секции (частичная
секция неконструируема — фабрика отклоняет), т.е. по полному состоянию.

Закреплённый маппинг (документирован в заголовке провайдера):

```text
VPM public state (PositionView + confirmed_watermark + запись журнала OPENED)
        ↓ полное фабрично-валидированное отображение в TC-1 (каждое поле из источника)
PositionContextFactory.build_open / build_flat
        ↓ position_state_sha256 = canonical_sha256(header + section)
PositionContext.position_state_sha256  ==  якорная компонента state_sha256
```

Никакого второго хеш-алгоритма; никакого пересчёта из неполных данных;
никакого молчаливого отождествления с чужим хешем. Блокер «VPM не
предоставляет authoritative hash» НЕ наступает, потому что ратифицированная
семантика якорной компоненты — самоверифицирующий хеш конверта
(§6.1.1), а не отдельный хеш VPM.

### 6.2 Реконциляция `position_seq` [FACT-находка инспекции]

`PositionView` НЕ несёт `position_seq` (обязательное поле TC-1).
Публичные носители в VPM: `VirtualPosition.position_seq` (недоступен
извне manager'а), `PositionTransition.position_seq` и записи журнала
переходов. Провайдер берёт `position_seq` из ПУБЛИЧНОГО
самоверифицируемого журнала VPM (`manager.journal` /
`journal.journal_for(rid)`, каждая запись проверяется фасадом через
`journal.verify_record`): выбирается РОВНО ОДНА запись OPENED-перехода,
совпадающая с видом по (position_id, stream_epoch); 0 совпадений ->
INVALID `POSITION_SEQ_UNRESOLVABLE`; >1 -> INVALID
`AMBIGUOUS_POSITION_SEQ`; запись перекрёстно сверяется с видом по
identity-тройке и якорю открытия. Журнал — публичный канал VPM, НЕ
вторая инстанция истины.

## 7. Семантика OPEN / FLAT / MISSING / INVALID

| Статус | Условие | Результат | Тесты |
| --- | --- | --- | --- |
| OPEN | полный валидный OPEN-вид + журнал + якорь совпал | `PositionContextResult(OPEN, PositionContext, None)` | P-1 |
| FLAT | подтверждённое отсутствие вхождения (FLAT-вид, None-поля) + якорь совпал | `PositionContextResult(FLAT, PositionContext(has_position=False, section=None), None)` | P-2 |
| MISSING | view недоступен (None/UNAVAILABLE/чужое неожиданное исключение источника); watermark недоступен (эпоха открыта без подтверждений — задокументированное публичное условие VPM); журнал недоступен | `(MISSING, None, typed reason)` — НИКОГДА не FLAT, никаких фабрикаций | P-3 |
| INVALID | view структурно недостоверен (неполный OPEN, чужой тип, неподдерживаемый статус, противоречивая эпоха, противоречивый FLAT); slot неоднозначен; журнал tampered; якорь не совпал (epoch/version/identity/hash) | `(INVALID, None, typed reason)` — без ремонта/нормализации | P-4…P-8 |

Пятый статус НЕ изобретён; классификация отказов едина для всех чтений
(прецедент композиционного корня, CORRECTION C §3.1); ни один отказ не
может дать fail-open результат.

## 8. N-1 event timing и фактическая точка вставки

**Точка вставки (§8.1(5)/(14)):** новая glue-функция `exit_glue/
position_context_wiring.py` (`PositionContextWiring.provision(...)`)
вызывается composition'ом ПОСЛЕ начала обработки события N (переданный
`state` — committed N-1 RuntimeState: эффекты события N коммитятся
только после успеха всех блоков — `instance.py:501-519` прецедент) и ДО
исполнения блоков. VPM-мутации происходят только в fill-пути
композиции (`composition.py:789`), никогда во время block execution —
интерливинг структурно исключён.

**Реальность интеграции (ТЗ §9.3):** существующий composition root
(`virtual_execution/composition.py`) и `BlockExecutionContext` v1 —
protected; вставка вызова provision() в защищённый производственный
путь требует ОТДЕЛЬНОГО авторизованного изменения. Поставлен
полностью реализованный и испытанный standalone wiring-адаптер;
производственный call-site НЕ создавался (allowlist запрещает);
интеграционная точка задокументирована (§19).

Обязательные тесты N-1 (ТЗ §8): выполнены, включая [INTEGRATION] с
РЕАЛЬНЫМ VPM (см. §14-§15 ниже): `test_prov_pc_n1_snapshot_no_lookahead_real_vpm`
— событие N получает закреплённое N-1 состояние; изменение VPM после
закрепления делает старый контекст stale (STALE_STATE_VERSION);
«будущее» не читается; кэша нет (фасад — ровно одно чтение на вызов);
повторное чтение на том же якоре даёт идентичный конверт; событие с
другим якорем отклонено.

## 9. Архитектура провайдера

`exit_contracts/providers/position_context_provider.py` (864 строки;
SHA-256 `4f6a124b37a9ef51ae0de59308853cc875d1580eaf95a9827a970104da5c953e`):

- `ProviderStatus` — закрытый enum OPEN/FLAT/MISSING/INVALID;
- `PositionContextResult` — frozen; инварианты закреплены при
  конструировании (OPEN/FLAT -> конверт обязателен, reason=None;
  MISSING/INVALID -> context=None, reason обязателен);
- `ProvisioningAnchor` — пять composition-компонент (identity×3 +
  stream_epoch + state_version); строгая валидация (bool не int, пустые
  строки запрещены, float не принимается, значений по умолчанию нет);
- `ExpectedAnchor` — полный шести-компонентный якорь с hex64
  `state_sha256` (`pinned_from(provisioning, state_sha256)`) — поток
  проверки/приёма/реплея (P-6/P-7);
- `VirtualPositionReadFacade` — абстрактный read-only интерфейс РОВНО из
  трёх операций (read_position_view / read_state_watermark /
  read_position_journal); мутационная поверхность недоступна по
  построению;
- `FacadeReadError` — закрытый словарь причин отказа фасада
  (позиционированный прецедент композиционной таблицы классификации);
- `PositionContextProvider.build_for_event()` — ОДНО чтение: view ->
  watermark -> структурная классификация -> (OPEN: по-полевое
  отображение с точной идентификацией отсутствующего поля + журнал для
  position_seq + перекрестные сверки) -> конверт через Stage B фабрику
  -> точное равенство якоря -> типизированный результат. Кэша нет;
  состояния нет; часов/случайности нет.

`exit_contracts/providers/__init__.py` — ленивая экспорт-поверхность
провайдера (пакетный `exit_contracts/__init__.py` — protected, НЕ
изменён).

## 10. Архитектура wiring

`exit_glue/position_context_wiring.py` (524 строки; SHA-256
`ccf8726f14997256134bbb7fe81ef3a54b6a286d318e6564e81603bf1e41c62e`):

- `VpmPositionReadFacade(VirtualPositionReadFacade)` — конкретный
  read-only адаптер РОВНО над публичными чтениями VPM (position_view /
  confirmed_watermark / journal.journal_for + verify_record);
  duck-typed менеджер (класс менеджера не импортируется — ED-19
  прецедент); таблица отказов идентична композиционному прецеденту;
- `PositionContextWiring.provision(identity, state, event)` —
  (1) строгая duck-typed валидация composition context (прецеденты
  RuntimeInstanceIdentity/RuntimeState/RuntimeEvent); (2) перекрестные
  сверки (event vs identity vs state) — typed refusal до провайдера;
  (3) `ProvisioningAnchor` из composition context БЕЗ подстановок;
  (4) провайдер НА КАЖДЫЙ вызов (никакого кэша между событиями);
  (5) защитный gate инвариантов результата; (6) класс B приём
  (`verify_fresh` против полного закреплённого якоря); (7) детерминиро-
  ванный `ProvisioningProvenance`; (8) типизированный
  `ProvisioningOutcome` — конверт возвращается ОТДЕЛЬНЫМ каналом;
- `PositionContextProvisioningError` — typed refusal wiring'а
  (закрытый словарь причин WIRING_*); исходные исключения сохраняются
  цепочкой `__cause__`;
- провиденс-состав закрыт: без wall-clock, случайных trace-id,
  environment-значений (G-5).

`exit_glue/__init__.py` — ленивая экспорт-поверхность (PEP 562): пакет
не выполняет импортов при загрузке (порядок conftest-bootstrap -> первый
фактический импорт сохраняет воспроизводимость тестовой среды; импортных
side effects у production-пакета нет).

## 11. Подтверждение: BlockExecutionContext v1 не изменён

- SHA-256 `strategy_runtime/blocks.py` на поставке =
  `d36b71af6f217c32b020fee56331897eaae8decb5c23b9338ee75451f77b7800`
  == SHA-256 того же файла в git-объекте baseline `c512967e` (тест
  `test_glue_pc_g1_bec_v1_byte_identical` сверяет рабочее дерево с
  baseline-объектом напрямую);
- source-level (AST): `BlockExecutionContext` — ровно пять полей
  (block_instance, role, params, event, state); «PositionContext» и
  «exit_contracts» в файле НЕ упоминаются
  (`test_glue_pc_g1b_bec_source_has_no_position_context`);
- wiring API не принимает и не возвращает BlockExecutionContext
  (`test_glue_pc_g2_separate_channel_delivery`).

## 12. Import graph и AST-результаты

Зависимости (AST-тесты закрепляют, §11 ТЗ):

```text
H.2 validators (protected, read-only)
        ▲
exit_contracts.position_context (Stage B, protected)
        ▲
exit_contracts/providers/position_context_provider.py
   импорты: stdlib + exit_contracts.position_context ТОЛЬКО
   (virtual_position НЕ импортируется вовсе; exit_glue не импортируется)
        ▲
exit_glue/position_context_wiring.py
   импорты: stdlib + exit_contracts (контракт+провайдер)
            + virtual_position ПАКЕТНЫЙ публичный импорт
        ▲
virtual_position PUBLIC READ API (position_view / confirmed_watermark /
   journal) — protected, read-only, мутаций нет
```

- `test_prov_pc_p12_provider_imports_contract_only` — allowlist корней
  провайдера {__future__, abc, enum, dataclasses, typing,
  exit_contracts}; запрещённые корни (virtual_position, exit_glue,
  decision_engine, decision_stream, signal_interpretation, risk_gate,
  virtual_execution, execution_audit_glue, strategy_runtime, candidate,
  broker, network, requests, urllib, socket) — 0;
- `test_prov_pc_p12b_no_mutation_surface_calls` — ни одного вызова
  мутационных методов VPM (apply/advance/on_reset/recover/restore/
  reset/mutate) и ни одного присваивания чужим атрибутам;
- `test_glue_pc_g6_wiring_import_allowlist` — allowlist корней wiring
  {__future__, dataclasses, typing, exit_contracts, virtual_position};
  приватные подмодули virtual_position.* запрещены (только пакетный
  публичный импорт);
- `test_glue_pc_g6b_no_mutation_calls_or_foreign_store` — аналогичные
  запреты для wiring;
- ацикличность: exit_contracts не импортирует exit_glue (тест провайдера
  запрещает), wiring импортирует провайдера, провайдер не импортирует
  wiring; обратных импортов из защищённых пакетов в новые нет;
- [FACT, документировано]: пакетный `virtual_position/__init__.py`
  выполняет bootstrap-импорт decision_engine/decision_stream/
  signal_interpretation/risk_gate (существующая архитектура репозитория,
  прецедент `virtual_execution/composition.py:44-66`). Письменные
  импорты Stage C ограничены allowlist'ом выше; транзитивный bootstrap —
  не создание новой зависимости Stage C.

## 13. Результаты P-1…P-12 (exit_contracts/tests/test_position_context_provider.py)

Прогон: `python3 -B -m pytest exit_contracts/tests/test_position_context_provider.py -q --no-header -p no:cacheprovider` -> **exit code 0; 58 passed, 0 skipped, 0 failed** (0.55s).

| Матрица | Тесты | Статус |
| --- | --- | --- |
| P-1 OPEN | `test_prov_pc_p1_open_position_full_envelope` (все поля равны источнику; position_seq из журнала; фабричный конверт) | PASS |
| P-2 FLAT | `test_prov_pc_p2_flat_position`, `test_prov_pc_p2b_flat_never_zero_substitution` (секция отсутствует; никаких нулей) | PASS |
| P-3 MISSING | `test_prov_pc_p3_missing_view_not_flat`, `p3b_missing_watermark_epoch_open`, `p3c_missing_journal_typed`, `p3d_unavailable_view_via_facade_error` (никогда не FLAT) | PASS |
| P-4 INVALID неполный OPEN | `test_prov_pc_p4_incomplete_open_exact_missing_field`, `p4b_incomplete_open_absent_attribute` (точное имя поля) | PASS |
| P-5 недопустимые типы | параметризованная матрица `test_prov_pc_p5_invalid_types_and_ranges` (bool-as-int, NaN/inf, строки, нули, float-as-int, вне диапазона) + `p5b` (direction/position_id) + `p5c` (malformed view) | PASS |
| P-6 точный якорь (шесть компонент) | `p6_stale_epoch_rejected`, `p6b_stale_version_rejected`, `p6c_identity_mismatch_via_journal_crosscheck` (параметризовано: runtime/run/instrument — два независимых источника), `p6d_hash_member_pinned_expected` | PASS |
| P-7 hash mismatch | `test_prov_pc_p7_hash_mismatch_rejected`, `p7b_state_change_after_pin_detected` | PASS |
| P-8 ambiguous slot | `test_prov_pc_p8_ambiguous_slot_fail_closed` (reason == AMBIGUOUS_POSITION_SLOT; никакой выборки), `p8b_ambiguous_seq_fail_closed` | PASS |
| P-9 глубокая иммутабельность | `test_prov_pc_p9_source_dict_mutation_does_not_leak`, `p9b_consumer_mutation_refused` (FrozenInstanceError) | PASS |
| P-10 детерминированный реплей | `test_prov_pc_p10_deterministic_replay_identical_envelope`, `p10b_different_state_different_identity` | PASS |
| P-11 нет кэша / N-1 | `test_prov_pc_p11_no_caching_fresh_read_each_event` (ровно одно чтение на вызов; смена состояния отражается немедленно), `p11b_no_state_kept_between_calls` | PASS |
| P-12 только публичный API | `test_prov_pc_p12_provider_imports_contract_only`, `p12b_no_mutation_surface_calls`, `p12c_facade_interface_is_readonly`, `p12d_facade_failure_not_fail_open` | PASS |
| консистентность словарей | `test_prov_pc_vocabulary_matches_vpm_dictionaries` (литералы провайдера == принятый словарь VPM) | PASS |

## 14. Результаты G-1…G-6 (exit_glue/tests/test_position_context_wiring.py)

Прогон: `python3 -B -m pytest exit_glue/tests/test_position_context_wiring.py -q --no-header -p no:cacheprovider` -> **exit code 0; 23 passed, 0 skipped, 0 failed** (0.48s).

| Матрица | Тесты | Статус |
| --- | --- | --- |
| G-1 BEC v1 неизменён | `test_glue_pc_g1_bec_v1_byte_identical` (SHA против git-объекта baseline), `test_glue_pc_g1b_bec_source_has_no_position_context` (AST: ровно 5 полей) | PASS |
| G-2 отдельный канал | `test_glue_pc_g2_separate_channel_delivery` | PASS |
| G-3 anchor propagation | `test_glue_pc_g3_anchor_taken_from_composition_verbatim`, `test_glue_pc_g3b_cross_checks_refuse_mismatch` | PASS |
| G-4 статусы не ремаппятся | `test_glue_pc_g4_four_statuses_propagate_untouched`, `test_glue_pc_g4b_status_verbatim_not_remapped` | PASS |
| G-5 provenance | `test_glue_pc_g5_provenance_complete_and_deterministic`, `g5b_provenance_failure_reason_recorded`, `g5c_provenance_no_wall_clock_or_random` | PASS |
| G-6 без side effects | `test_glue_pc_g6_wiring_import_allowlist`, `g6b_no_mutation_calls_or_foreign_store`, `g6c_only_read_calls_reach_vpm` (поведенчески: ровно чтения), `g6d_outcome_frozen_no_execution_path` | PASS |
| интеграция с РЕАЛЬНЫМ VPM | `test_prov_pc_n1_snapshot_no_lookahead_real_vpm` (N-1/stale/реплей), `test_prov_pc_p10_real_vpm_deterministic_replay`, `test_prov_pc_real_vpm_flat_view_after_close` (полный жизненный цикл: открытие -> закрытие -> FLAT через публичные apply/advance и принятые fixture-фабрики H.6->H.7.0->H.7.1) | PASS |
| contract-sanity | `test_glue_pc_provisioning_outcome_invariants_enforced` | PASS |

[FACT] Интеграционные тесты используют РЕАЛЬНЫЙ VirtualPositionManager
через РОВНО публичные чтения; DC-5 SignalRecord построен ТОЛЬКО принятой
цепочкой фабрик (h6_test_fixtures -> h7_test_fixtures ->
h71_test_fixtures), DC-6 — самоверифицируемый RiskVerdict. Никакой
fake-реализации производственного менеджера не создано (ТЗ §12).

## 15. Adversarial-тесты (ТЗ §13)

| # ТЗ | Сценарий | Ожидаемый исход | Тест | Статус |
| --- | --- | --- | --- | --- |
| 1 | чужой тип объекта от фасада | INVALID POSITION_VIEW_INVALID | provider `adv13_view_invalid_type_from_facade`; wiring `adv13_wrong_view_type_invalid` | PASS |
| 2 | мутация исходного словаря после вызова | конверт не меняется (deep-freeze) | `prov_pc_p9_source_dict_mutation_does_not_leak` | PASS |
| 3 | противоречие вид ↔ запись журнала | INVALID OPEN_ANCHOR_MISMATCH | `prov_pc_adv13_open_anchor_mismatch` | PASS |
| 4/5 | watermark структурно недопустим / изменился в provisioning | INVALID / STALE_* | `prov_pc_adv13_4_5_watermark_malformed`; `p6_stale_*`; `p7b` | PASS |
| 6/7/8 | runtime/run/instrument mismatch | INVALID *_MISMATCH (два источника) | `p6c_identity_mismatch_via_journal_crosscheck`; wiring G-3b | PASS |
| 9 | авторитетный хеш/версия недоступны | MISSING (никакой синтетики) | `adv13_9_missing_authoritative_hash`; `p3b` | PASS |
| 10 | неподдерживаемый статус | INVALID UNSUPPORTED_POSITION_STATUS | `prov_pc_adv13_10_unsupported_status`; wiring G-4 | PASS |
| 11 | неоднозначный слот | INVALID AMBIGUOUS_POSITION_SLOT | `p8`/`p8b` | PASS |
| 12 | typed error публичного чтения | MISSING/INVALID по таблице классификации | `p3d`, `p12d`, `adv13_journal_tamper_refused` | PASS |
| 13 | неожиданное исключение источника | MISSING (не FLAT) | `adv13_unexpected_source_exception_missing`; `p3c` | PASS |
| 14 | вызов провайдера дважды на том же событии | идентичный результат | `adv13_repeated_read_same_anchor_identical` | PASS |
| 15 | старый конверт против нового якоря | отказ (STALE/PINNED_HASH_MISMATCH) | `p7b`; интеграция N-1 (STALE_STATE_VERSION); wiring close-lifecycle | PASS |
| 16/17 | tamper FLAT/OPEN-конверта после сборки | обнаружен фабрикой (Invalid), ничего не чинится | `prov_pc_adv13_tamper_detected_by_factory_verification`; P-9b | PASS |
| 18 | несогласованный PositionContextResult | закрепление инвариантов + защитный gate wiring'а | `adv13_result_invariants_enforced`; `wiring adv13_defensive_result_invariant_gate` | PASS |
| 19 | подмена отсутствующего нулём | INVALID/MISSING везде | `adv13_no_zero_substitution_anywhere` | PASS |
| 20 | sequence_number как счётчик баров | запрещено; bars_in_position отсутствует в v1 | `adv13_no_bar_counter_derivation` | PASS |
| + | структурные отказы composition context | typed exception ДО провайдера | `wiring adv13_structural_input_refusals` | PASS |

## 16. Полная регрессия

Протокол: 15 раздельных прогонов (прецедент Stage B §14.3) + 3 прицельных.
Команда прогона: `python3 -B -m pytest <target> -q --no-header -p no:cacheprovider`.

| # | Target | Exit code | Passed | Skipped | Failed |
| --- | --- | --- | --- | --- | --- |
| 1 | `exit_contracts/tests` (Stage B + Stage C provider) | 1 | 296 | 0 | **1** (см. §19.1) |
| 2 | `exit_glue/tests` (Stage C wiring) | 0 | 23 | 0 | 0 |
| 3 | `historical_engine/tests/test_hep15_contract_architecture.py` | 0 | 41 | 0 | 0 |
| 4 | `historical_engine/tests` | 0 | 553 | 0 | 0 |
| 5 | `decision_engine/tests` | 0 | 180 | 0 | 0 |
| 6 | `decision_stream/tests` | 0 | 62 | 0 | 0 |
| 7 | `signal_interpretation/tests` | 0 | 53 | 0 | 0 |
| 8 | `risk_gate/tests` | 0 | 93 | 0 | 0 |
| 9 | `virtual_position/tests` | 0 | 207 | 0 | 0 |
| 10 | `virtual_execution/tests` | 0 | 312 | 0 | 0 |
| 11 | `audit_ledger/tests` | 0 | 145 | 0 | 0 |
| 12 | `execution_audit_glue/tests` | 0 | 54 | 0 | 0 (3 предсуществующих warnings) |
| 13 | `runtime_orchestration/tests` | 0 | 85 | 0 | 0 |
| 14 | `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests` | 0 | 159 | 1 | 0 (предсуществующий skip: Stage E parity в standalone H.2) |
| 15 | `Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests` | 0 | 150 | 0 | 0 |
|  | **12-пакетный защищённый пол (№3–14)** | **12 x 0** | **2039** | **1** | **0** |
| 16 | focused: provider | 0 | 58 | 0 | 0 |
| 17 | focused: wiring | 0 | 23 | 0 | 0 |
| 18 | focused: combined Stage B + C | 1 | 319 | 0 | **1** (тот же §19.1) |

Единственный отказ — `exit_contracts/tests/test_import_boundaries.py::
test_import_surface_no_provider_facades`: см. §19.1 (stage-scoped
snapshot-утверждение; конфликт с ТЗ Stage C, не с поведением).

## 17. SHA-256 pre/post evidence

- Pre-manifest: SHA-256 всех 1038 tracked файлов baseline `c512967e`
  (`work/hep16_stage_c_evidence/baseline_tracked_sha256.txt`, вне
  рабочего дерева).
- Post-manifest: то же сравнение после реализации —
  **PRE-EXISTING FILES MATCH: 100% (1038/1038); UNEXPECTED
  MODIFICATIONS: 0; UNEXPECTED DELETIONS: 0; UNEXPECTED ADDITIONS: 0**.
- Новые файлы — ровно allowlist ТЗ §4 (8 кодовых + данный отчёт); ни
  один защищённый файл не изменён и не удалён; концовки строк не
  нормализовывались; инвентаризация не частичная (все tracked файлы).
- `git status --porcelain` после реализации: ровно 9 новых
  неотслеживаемых файлов (allowlist); 0 modified; 0 deleted.
- `__pycache__`/`.pytest_cache`/`.pyc` не создавались (`-B`,
  `-p no:cacheprovider`).

SHA-256 новых кодовых файлов:

| Файл | SHA-256 |
| --- | --- |
| `exit_contracts/providers/__init__.py` | `ddbda3ce22b882b4132f2ea5768de0c5878ee5dff57d3080f36ed37d85c1654e` |
| `exit_contracts/providers/position_context_provider.py` | `4f6a124b37a9ef51ae0de59308853cc875d1580eaf95a9827a970104da5c953e` |
| `exit_contracts/tests/test_position_context_provider.py` | `3c16740c6d8b4cbfa10e9072e801ce2c415b9a3ac78fbc7bd9fcc9562fe8ea24` |
| `exit_glue/__init__.py` | `52a96f5550b3780bbbf11d6b5e711c591c9704d97bdfc63af94b7df6d9ee94db` |
| `exit_glue/position_context_wiring.py` | `ccf8726f14997256134bbb7fe81ef3a54b6a286d318e6564e81603bf1e41c62e` |
| `exit_glue/tests/__init__.py` | `be90ad41fd9ef878761606104db80b382b1a218c6260e869e83df2c0a188f1bc` |
| `exit_glue/tests/conftest.py` | `c60dc2289e72adf50787d948b1a9d767ea98cd46a48a5192bb5e8a9b9a0a2799` |
| `exit_glue/tests/test_position_context_wiring.py` | `4c7b1c4c195121055a4d83ad257f6e45df59de84889bcb3fdd1f613984baf4c4` |

SHA-256 самого отчёта фиксируется в сопроводительном манифесте поставки
(файл не может содержать собственный хеш).

## 18. Точный список изменённых/добавленных файлов

Добавлены (9, ровно allowlist ТЗ §4 + отчёт §17.1 ТЗ; ни один
существующий файл не изменён и не удалён):

1. `exit_contracts/providers/__init__.py`
2. `exit_contracts/providers/position_context_provider.py`
3. `exit_glue/__init__.py`
4. `exit_glue/position_context_wiring.py`
5. `exit_contracts/tests/test_position_context_provider.py`
6. `exit_glue/tests/__init__.py`
7. `exit_glue/tests/conftest.py` (разрешён ТЗ §4.3: «additional test
   files … inside exit_glue/tests/»; bootstrap среды + SHA-гейт H.2
   якорей, прецедент exit_contracts/tests/conftest.py)
8. `exit_glue/tests/test_position_context_wiring.py`
9. `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/HE_P16_STAGE_C_POSITION_CONTEXT_PROVIDER_REPORT.md`

## 19. Интеграционные ограничения и отклонения (полная честность)

### 19.1 Конфликт с Stage B snapshot-тестом [ЕДИНСТВЕННЫЙ блокер статуса]

`exit_contracts/tests/test_import_boundaries.py::
test_import_surface_no_provider_facades` — Stage B тест, зафиксировавший
на момент Stage B: «providers/ запрещён в Stage B (§16.2 row B)»,
«exit_glue/ запрещён в Stage B». На Stage C эти каталоги ЯВЛЯЮТСЯ
обязательной поставкой (ТЗ Stage C §4.1/§4.2; спецификация §16.2 row C),
поэтому данное stage-scoped утверждение на Stage C не проходит по
построению: `assert not os.path.isdir(...providers)` / `...exit_glue`.

- Модифицировать защищённый тест ЗАПРЕЩЕНО (ТЗ Stage C §4.3 «No other
  file may be created or modified»; §14: любой mismatch вне allowlist —
  hard failure). Тест оставлен байт-идентичным — его отказ вызван
  ТОЛЬКО наличием разрешённых каталогов, не поведением.
- Все прочие 296 тестов Stage B-пакета зелёные; все матрицы Stage C
  зелёные; 12-пакетный пол зелёный.
- Требуется отдельное владельческое решение — обновление scope
  утверждения этого одного теста (прецедент §16.3 спецификации: «a
  separate owner-authorized one-line extension»), после чего Stage B
  пакет возвращается к 297/297.
- До такого решения полный статус поставки — **INCOMPLETE** (§20 ТЗ:
  «If even one criterion is not met: INCOMPLETE or FAIL; DO NOT CLAIM
  STAGE C ACCEPTANCE»).

### 19.2 Производственный call-site

Существующий composition root (`virtual_execution/composition.py`) и
`strategy_runtime/blocks.py` — protected: фактическая вставка вызова
`PositionContextWiring.provision(...)` в производственный путь обработки
события требует отдельного владельческого изменения (ТЗ §9.3).
Поставлен standalone wiring-адаптер; интеграционная точка
документирована (§8); никаких защищённых правок не выполнено.

### 19.3 Python 3.11

ТЗ §15: «Run tests under the project's established Python 3.11
environment where available». В данной среде Python 3.11 недоступен
(проверено: `/usr/bin/python3.13`, `/usr/bin/python3.12`, встроенный
3.12.16; сборка 3.11.6 из предыдущих сессий не сохранилась после
перезапуска песочницы). Все прогоны выполнены на Python 3.12.16 /
pytest 9.0.2 — установленной среде всех HE-P16 поставок (Stage B и
Correction 01 прогонялись на этой же паре версий). Владельцу
рекомендуется контрольный прогон на 3.11 при приёмке.

### 19.4 Согласованные интерпретации (не отклонения от норм, а реконциляции ТЗ/спецификации с фактическими исходниками; все документированы в коде)

1. **Хеш якоря** — ратифицированная семантика §6.1.1: `state_sha256` ==
   `position_state_sha256` конверта (см. §6). VPM-аксессора хеша нет —
   и не требуется по ратифицированной семантике.
2. **position_seq из журнала** — см. §6.2 (PositionView не несёт поле;
   публичный самоверифицируемый журнал VPM — носитель; перекрестные
   сверки обязательны).
3. **MISSING при открытом watermark'е** — `confirmed_watermark` возвращает
   None в задокументированном публичном состоянии VPM «эпоха открыта,
   подтверждений нет»; провайдер честно возвращает MISSING (никакой
   синтетической версии) — это условие §5.4 ТЗ («documented public API
   condition»).
4. **`build_for_event()` без параметра события** — H.3 `RuntimeEvent`
   не входит в allowlist импортов провайдера (§15.2); конверт TC-1 не
   несёт полей события; N-1 timing определяется МОМЕНТОМ вызова wiring
   (§8.1(5)), provenance события ведёт wiring (G-5). Имя метода
   сохранено по §8.3.
5. **Два класса якоря** (ProvisioningAnchor 5 членов + ExpectedAnchor
   6 членов) — реконциляция ТЗ §6.3 («шесть значений») с производственной
   реальностью (composition не знает хеш до чтения): provisioning
   закрепляет хеш из фабричного конверта, приём/реплей использует полный
   якорь. Оба класса строго валидированы.
6. **exit_glue/tests/conftest.py** — новый файл внутри разрешённого
   каталога тестов (ТЗ §4.3), необходимый для bootstrap путей и SHA-гейта
   H.2 (прецедент Stage B conftest).
7. **Ленивая экспорт-поверхность exit_glue/__init__.py** (PEP 562) —
   сохраняет порядок «bootstrap тестовой среды до первого фактического
   импорта» при наличии `exit_glue/tests/__init__.py` (pytest импортирует
   родительский пакет до conftest); никаких import-side effects.

## 20. Вне области (не реализовано, не тестировано)

Stage D (HistoricalContext provider, dataset window), Stage E (state
lifecycle), Stage F (exit_result wiring), Stage G/H (executors) —
НЕ реализованы, плейсхолдеров не создано (ТЗ §19). Никаких стратегий,
параметров, ордеров, fills, broker/network путей, активации исполнения.
Пустая таблица отображения Stage B не тронута. Решение exit-условий,
создание ExitResult, вызов Decision Engine wiring'ом запрещены и
отсутствуют (G-6).

## 21. Врата приёмки (Gate-by-gate)

| Gate | Критерий | Статус |
| --- | --- | --- |
| Gate 0 | Baseline integrity | **PASS** (HEAD==c512967e, дерево чистое, окружение записано) |
| Gate 1 | Stage B API compatibility | **PASS** (Stage B байт-идентичен; фабрика используется как принята) |
| Gate 2 | Provider correctness | **PASS** (P-1…P-12: 58 passed) |
| Gate 3 | Anchor correctness | **PASS** (точное равенство шести членов; stale контексты отклоняются) |
| Gate 4 | N-1 timing | **PASS** (тесты §8, вкл. реальный VPM) |
| Gate 5 | Immutability | **PASS** (P-9/P-10; deep-freeze; детерминированный хеш) |
| Gate 6 | Wiring correctness | **PASS** (G-1…G-6: 23 passed) |
| Gate 7 | Dependency correctness | **PASS** (AST allowlist/ацикличность; мутационная поверхность недоступна) |
| Gate 8 | Safety | **PASS** (никаких мутаций/ордеров/fills/сигналов/активации; AST+поведенческие тесты) |
| Gate 9 | Regression | **PASS с оговоркой**: 12-пакетный пол 2039 passed/1 предсуществующий skip/0 failed; Stage C 81 passed; Stage B пакет 296/297 — единственный отказ = stage-scoped snapshot-утверждение (§19.1), требующее отдельного владельческого решения |
| Gate 10 | Byte identity | **PASS** (1038/1038 = 100%; 0 unexpected) |
| Gate 11 | Evidence | **PASS** (отчёт, команды, SHA-256, логи, трассируемость) |

## 22. Итоговый честный статус

**INCOMPLETE** — по единственной причине §19.1: Stage B snapshot-тест
`test_import_surface_no_provider_facades` содержит stage-scoped
утверждение «providers/ и exit_glue/ запрещены», которое противоречит
обязательной поставке Stage C (ТЗ §4.1/§4.2) и требует отдельного
владельческого решения (обновление scope одного теста; прецедент §16.3
спецификации). Всё остальное — PASS.

Классификация (ТЗ §17):

- **реализовано и протестировано**: провайдер (P-1…P-12, 58/58),
  wiring (G-1…G-6 + adversarial + интеграция с реальным VPM, 23/23),
  12-пакетный защищённый пол (2039/2039/1 предсуществующий skip),
  byte-identity 1038/1038;
- **реализовано, ожидает владельческой интеграции**: вызов provision()
  в производственном composition root (protected; §19.2);
- **не реализовано (вне области)**: Stage D/E/F/G/H (§20);
- **не тестировано**: нет — все заявленные прогоны выполнены; тестов,
  помеченных NOT RUN, нет (Python 3.11-прогон невозможен в среде —
  §19.3, исполнено на 3.12.16);
- **блокировано до отдельного решения владельца**: scope-обновление
  Stage B snapshot-теста (§19.1); производственная интеграция (§19.2).

Stage D/E остаются закрытыми до независимого review и отдельного
разрешения владельца.
