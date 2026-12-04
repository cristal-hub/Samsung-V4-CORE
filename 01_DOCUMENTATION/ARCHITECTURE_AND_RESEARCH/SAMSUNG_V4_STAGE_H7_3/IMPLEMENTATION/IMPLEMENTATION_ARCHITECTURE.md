# SAMSUNG V4 — STAGE H.7.3 IMPLEMENTATION
# IMPLEMENTATION_ARCHITECTURE — АРХИТЕКТУРА РЕАЛИЗАЦИИ virtual_position/

**Дата:** 2026-12-04 (ред. H7.3.1 — corrective patch; §7).
**База:** main `c9970b8f0064f7b503f3c571c43c2a942c60e412` (реализация
групп A–G — от `272c2202fa29e80c63c9c8998bfaeaff37167bfe`).

---

## 1. Фактическая структура пакета (реализовано)

```text
virtual_position/
    __init__.py        — публичные экспорты (единственная точка импорта);
                         bootstrap принятых путей (decision_engine →
                         decision_stream → signal_interpretation →
                         risk_gate ДО собственных импортов; прецедент
                         risk_gate/__init__.py)
    canonical.py       — canonical-хеши и payload'ы identity (переисполь-
                         зование принятой базы H.2 validators; PD-1
                         position_id; position_key_sha256; synthetic
                         reset-ключ; watermark_after-форма; PD-7-проверки)
    dictionaries.py    — ЗАКРЫТЫЕ словари (8 kinds; статусы; направления;
                         причины PD-15/PD-5/PD-20; полнота; журнал; streak;
                         режимы политики; recovery-статусы; forbidden-
                         реестры; DIRECTION_SIGN для PnL)
    errors.py          — PositionError → Config/Input/State/Evaluation
                         (зеркало P-23; StateError несёт reason из
                         закрытого PROTOCOL_VIOLATION_REASONS)
    policy.py          — PositionOperationPolicy (VP-2): 11 обязательных
                         блоков-данных владельца + position_config_sha256
                         (canonical, верифицируется конструктором);
                         build_policy-фабрика; резолюция direction/quantity
                         (PD-3/PD-4) с None→диагностикой (никаких дефолтов);
                         provider_registered (NQ-5)
    pricing.py         — ExecutionPrice (VP-5; §2.2 fail-closed валидация;
                         §2.3 identity), ReferencePrice (VP-6),
                         MarketDataView (VP-1, БЕЗ ценовых полей);
                         validate_execution_price_causality (§3: эпоха →
                         decision-связь → state_version ≥ S →
                         price_source_policy → NQ-5 provider → PD-7)
    model.py           — VirtualPosition (DC-7/V; 28 полей; инварианты
                         OPEN/CLOSED/CLEARED), PositionTransition (DC-7/T;
                         §4.2 правила kinds; transition_sha256 PD-19),
                         PositionView/PortfolioView (VP-4), SlotIdentity
    journal.py         — PositionJournal (VP-3): append-only; record_sha256
                         (БЕЗ processing_timestamp — V-9=B); digest/
                         digest_for; verify_record/verify_digest/
                         verify_continuity (зеркало ReaderJournal)
    state_machine.py   — FSM слота/вхождений: каноническая таблица
                         (STATE_CHANGING_TABLE/DIAGNOSTIC_TABLE),
                         resolve_transition_kind (шаг 7), check_transition,
                         build_state_snapshot (before/after), сборка
                         вхождений (OPENED/CLOSED/CLEARED) и переходов
    views.py           — build_position_view/build_portfolio_view:
                         GROSS-экспозиция (PD-10, H.7.3.5), unrealized PnL
                         (PD-9), freshness (PD-20), completeness (закрытый
                         словарь; None ≠ 0)
    manager.py         — VirtualPositionManager: advance/apply/on_reset/
                         recover/set_policy + read-API + state_snapshot;
                         guards 0–9; два реестра; watermark'и + якорь;
                         слоты; агрегаты эпохи; per-экземплярное состояние
    tests/             — 10 файлов тестов групп A–G + conftest +
                         vpm_test_helpers (см. TEST_COVERAGE_MATRIX.md)
```

Размер: 11 модулей ядра ≈ 5,3 тыс. строк (с комментариями-обоснованиями);
тесты ≈ 4,5 тыс. строк, 179 тестов.

## 2. Распределение обязанностей (соответствие ARCHITECTURE §2)

| Модуль | Делает | Явно НЕ делает |
|---|---|---|
| manager.py | фасад; протокол порядка (PD-20); guards 0–9; реестры (PD-17); watermark'и + якорь; RESET; recover; views-делегирование; set_policy (ADDED-1) | не вычисляет сигналы; не читает H.3/H.5; не строит RiskContext; не выбирает цену |
| state_machine.py | FSM-таблица; ветвление signal_kind × статус; сборка вхождений/переходов | не хранит историю; не решает политику; не знает watermark'ов |
| policy.py | данные владельца + валидация + config-sha | никаких эвристик/дефолтов |
| pricing.py | контракты цен + причинность ПО ЯКОРЯМ СИГНАЛА | не выбирает цену; без fallback; без watermark-зависимости |
| model.py | immutable контракты + identity + инварианты сборки | никакой бизнес-логики переходов |
| journal.py | append-only + хеши + digest | не изменяет/не удаляет записи |
| views.py | снимки с freshness/completeness | не строит RiskContext (PD-16) |
| dictionaries.py | закрытые реестры значений | расширение — только решение владельца |
| errors.py | иерархия P-23-зеркало | не маскирует исключения принятых пакетов |
| canonical.py | канонизация/хеши (H.2-прецеденты) | не переопределяет canonical_json |

## 3. Поток данных (канонические 10 шагов — реализация)

1–2. glue: DC-5 SignalRecord (принятая цепочка H.7.1).
3. `manager.advance(rid, S.stream_epoch, S.state_version_after)` —
   единственный канал подтверждения: bootstrap v≥2 → сценарий A: v==A+2
   РОВНО → далее v==confirmed+1; повтор v≤confirmed — no-op; v>confirmed+1
   → GAP_DETECTED (+protocol_violation); чужая эпоха → EPOCH_MISMATCH;
   baseline-unresolved → блокировка.
4–5. glue: `confirmed_watermark(rid) == (S.epoch, S.version_after)`
   РОВНО (публичный read-API) → adapter строит RiskContext (ВНЕ VPM) →
   `RiskGate.check(signal, context)`.
6–7. allowed=True → glue получает ExecutionPrice →
   `manager.apply(signal, verdict, execution_price, view, ts)`.
8. guards 0–9 → переход или диагностический исход (frozen
   PositionTransition; диагностические — normal-return).
9. state-changing: `applied := (S.epoch, S.version_after)` РОВНО ОДИН
   РАЗ внутри apply; журнал transition-запись; реестры.
10. инвариант applied ≤ confirmed (пост-проверка F-7 →
    PositionEvaluationError).

RESET: `manager.on_reset(notice)` — смежность +1; повтор/конфликт/
api-без-якоря — детерминированные отказы; RESET_CLEARING при OPEN;
DC-2(а)(б)(в); reset-наблюдение + переход в журнале.

RECOVERY: `manager.recover()` — replay СВОЕГО журнала (index-непрерывность
→ record_sha256 → реконструкция PositionTransition с переверификацией →
эффекты: слоты/агрегаты/ОБА watermark'а/якорь/реестры); успех →
RECOVERED + position_recovery_completed (digest-якорь); дефект →
UNRECOVERED (fail-closed).

## 4. Хеши и детерминизм

* `position_id` = canonical_sha256({rid, run, instrument, definition,
  profile, epoch, seq}) — PD-1; rid в payload явно.
* `transition_sha256` = canonical_sha256(ВСЕ поля перехода КРОМЕ
  transition_sha256 и processing_timestamp) — PD-19; V-9=B.
* `record_sha256` = canonical_sha256({record_index, kind, source, rid,
  event_time, payload}) — V-9=B; digest — canonical_sha256 списка
  identity-частей.
* `execution_price_sha256` / `reference_price_sha256` — §2.3/§4 контракта
  цены; верифицируются конструкторами.
* `position_config_sha256` — canonical payload 11 блоков политики.
* Канонизация — ПРИНЯТАЯ база H.2 (validators.canonical: sort_keys,
  allow_nan=False, ensure_ascii=True; validators.immutability:
  deep_freeze/jsonable_copy). Никаких часов/случайности/UUID/счётчиков
  в identity (G7; TF-16).

## 5. Направление зависимостей (фактическое)

```text
virtual_position/ ──▶ validators (H.2 — канонизация; принятая база)
                  ──▶ decision_stream (DC-2 ResetNotice)
                  ──▶ signal_interpretation (DC-5 SignalRecord)
                  ──▶ risk_gate (DC-6 RiskVerdict; ROUTABLE_SIGNAL_KINDS)
decision_engine    — ТОЛЬКО bare-bootstrap (G2; без использования атрибутов)
virtual_position/ ──✗ decision_engine (from-imports), runtime_orchestration,
                        strategy_runtime, candidate, сеть/файлы/время/
                        случайность (G1/G10)
risk_gate/ и все принятые пакеты ──✗ virtual_position (G9; AI-11)
циклы внутри пакета — отсутствуют (G11, DFS-проверка)
```

## 6. Состояние менеджера (in-memory; v1 без внешней персистентности — PD-13)

* per-rid (`_InstanceState`): stream_epoch; reset_version_anchor;
  confirmed ((epoch, version) | "OPEN"); applied ((epoch, version) | None);
  reset_seen; slots (словарь slot-ключ → статус/вхождение/якорь
  последнего перехода); period_pnl; consecutive_losses;
  position_seq_counter (per (rid, epoch)); state-реестр; diag-реестр;
  diag-переходы (для no-op-повторов); transition_map.
* Статус восстановления менеджера: UNRECOVERED / RECOVERED_EMPTY /
  RECOVERED (PD-13). RECOVERY_CONSISTENCY_PASSED/UNPROVEN — внешняя
  glue-резолюция на публичных API (не статус VPM; протокол H.7.3.4 §2).
* Мульти-слотовость: структура данных поддерживает несколько слотов
  на rid (DOMAIN_MODEL §7); v1-view рассчитан на один активный слот
  (гарантия H.5 dispatch [ФАКТ]) — >1 открытых слотов → явный
  PositionInputError в view-методах (документировано в conformance
  matrix).

## 7. Corrective patch H7.3.1 — архитектурные изменения (2026-12-04)

Решения владельца (ТЗ H7.3.1; полная фиксация —
H7_3_1_CORRECTIVE_ADDENDUM):

1. **Journaled advance confirmation** (`dictionaries.py` +
   `manager.py`): закрытый словарь POSITION_JOURNAL_KINDS расширен
   kind'ом `advance_confirmation` (protocol/watermark-запись; источник
   PROTOCOL; НЕ transition/accounting). `manager.advance()` при каждом
   принятом продвижении confirmed watermark (bootstrap/A+2/
   confirmed+1) выполняет append-before-state: СНАЧАЛА
   `_journal_advance_confirmation()` (payload {stream_epoch,
   state_version, watermark_after{applied, confirmed,
   reset_version_anchor}} — после продвижения), ТОЛЬКО ПОТОМ мутация
   состояния; отказ append → watermark не продвинут. Повтор/отставание
   (v ≤ confirmed) — no-op без записи; GAP-класс — отклонение ДО записи
   (protocol_violation, как прежде). Семантика NO_SIGNAL/ERROR_SIGNAL
   не изменена.
2. **recover()** — confirmed watermark восстанавливается из ВСЕХ
   нормативно допустимых источников, включая `advance_confirmation`
   (replay `_replay_advance_confirmation`: строгая схема payload;
   самосогласованность confirmed↔(epoch, version); непрерывность
   эпохи/версии — зеркало live-правил; applied/anchor сверяются с
   replay-состоянием; конфликт/дубль ключа → fail-closed UNRECOVERED).
   Пустой журнал → RECOVERED_EMPTY БЕЗ completion-записи (никакой
   записи с runtime_instance_id=None; None — резерв дефектов;
   completion-записи — только с достоверными rid).
3. **Публичная поверхность** — РОВНО по PUBLIC_API_AND_DEPENDENCIES
   §3: параметр конструктора `slots` и метод `set_policy()` удалены
   (решения владельца ТЗ §3); slot-identity — внутренний механизм
   `_register_slot_identity` (идемпотентный no-op при идентичной
   повторной регистрации; отличающаяся identity → PositionConfigError;
   fail-closed на незарегистрированный rid сохранён); policy привязана
   при конструировании, публичного канала мутации НЕТ (PD-17/NQ-8 —
   на уровне владельца: новый manager в окне RESET).

Тесты corrective patch: test_group_h1_advance_confirmation.py (16),
test_group_h2_public_api_contract.py (6),
test_group_h3_recovery_identity.py (6).
