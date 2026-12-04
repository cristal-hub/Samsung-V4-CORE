# SAMSUNG V4 — STAGE H.7.3 IMPLEMENTATION
# IMPLEMENTATION_CONFORMANCE_MATRIX — МАТРИЦА СООТВЕТСТВИЯ РЕАЛИЗАЦИИ
# АРХИТЕКТУРЕ H7.3

**Дата:** 2026-12-04 (ред. H7.3.1 — corrective patch «Corrective
Integrity & Recovery Patch»; исходная реализация групп A–G —
2026-12-03).
**База:** main `c9970b8f0064f7b503f3c571c43c2a942c60e412`
(Samsung-V4-CORE; = H7.3.5 correction 272c2202… + H7.3 implementation
delivery; база верифицирована перед работой — см.
H7_3_1_CORRECTIVE_ADDENDUM).
**Назначение:** двусторонняя трассируемость «требование →
документ/раздел → модуль реализации → тест». Формат строки:
ТРЕБОВАНИЕ | ИСТОЧНИК | МОДУЛЬ | ТЕСТ(Ы).
**Вердикт (ред. H7.3.1):** расхождений с действующей архитектурой НЕТ;
отклонения ADDED-1…ADDED-4 ЗАКРЫТЫ решениями владельца в corrective
patch (§3; детали — H7_3_1_CORRECTIVE_ADDENDUM §4); LIMIT-1 устранён;
публичная поверхность API — 1:1 по PUBLIC_API §3; расширение закрытого
словаря POSITION_JOURNAL_KINDS (+advance_confirmation) — отдельное
решение владельца (ТЗ H7.3.1 §2.2); ни одно решение не меняет принятые
контракты и не требует изменения защищённых файлов.

---

## 1. Группы A–G → модули → тесты

| Требование ТЗ | Источник (документ/раздел) | Модуль реализации | Тест(ы) |
|---|---|---|---|
| Group A — errors + dictionaries | ERROR_MODEL §1/§4; DATA_CONTRACTS §9; PUBLIC_API_PROPOSAL §4/§5 | errors.py; dictionaries.py; canonical.py | test_group_a_dictionaries_errors.py (10) |
| Group B — policy (PositionOperationPolicy, position_config_sha256, окно смены PD-17/NQ-8) | DATA_CONTRACTS §6; ACCOUNTING_MODEL §1–§2; PD-3/PD-4/PD-6/PD-7/PD-8/PD-10/PD-12/PD-14; NQ-5/NQ-8 | policy.py (11 блоков + build_policy + set_policy в manager.py) | test_group_b_policy.py (12) |
| Group C — pricing (ExecutionPrice/ReferencePrice/MarketDataView; причинность; NQ-5 provider; PD-7 precision) | EXECUTION_PRICE_PROVENANCE_CONTRACT §1–§8; EVENT_ORDERING §4; PD-6/PD-7/PD-9/PD-15 | pricing.py | test_group_c_pricing.py (20) |
| Group D — model + journal (immutable; identity PD-1; append-only; digest) | DATA_CONTRACTS §3/§4/§7/§8; DOMAIN_MODEL §3/§8/§9; VIRTUAL_POSITION_MODEL §1–§8; PD-1/PD-19; CORRECTION-3 | model.py; journal.py; canonical.py | test_group_d_model_journal.py (12) |
| Group E — state machine (guards 0–9; 8 kinds; 14 ситуаций) | VIRTUAL_POSITION_LIFECYCLE §1–§6; DATA_CONTRACTS §4.1; PD-2/PD-5/PD-11/PD-17/PD-18 | state_machine.py + guards-конвейер manager.apply() | test_group_e_state_machine.py (22) |
| Group F — manager (advance-first; идемпотентность; accounting; PD-10 GROSS; RESET; recovery) | PUBLIC_API_AND_DEPENDENCIES §3; EVENT_ORDERING §1–§9; EVENT_PROCESSING §1–§9; IDEMPOTENCY §1–§6; RESET_AND_RECOVERY §1–§10; H7_3_3_ADVANCE_APPLY_SCENARIO_MATRIX §1–§3; H7_3_4 протоколы; ACCOUNTING_MODEL §3–§8; H7_3_5 PD-10 §5–§11 | manager.py; views.py | test_group_f_manager_protocols.py (17); test_group_f2_accounting_pd10.py (14); test_group_f3_reset_recovery.py (23) |
| Group G — boundaries + safety (16 запретов; AST-гейты; детерминизм; матрица аудита) | ARCHITECTURE §5/§7/§8; PUBLIC_API §6; THREAT_AND_FAILURE_ANALYSIS (TF-01…TF-24); ERROR_MODEL §6; ROADMAP группа G | тестовые AST-гейты (реальный разбор исходников) | test_group_g_boundaries_ast.py (35); test_group_g2_audit_determinism.py (14) |
| H1 — journaled advance confirmation (corrective H7.3.1) | ТЗ H7.3.1 §2; EVENT_ORDERING §1.3.6/S-6, I-5; SIGNAL_INTEGRATION §4/§5; DATA_CONTRACTS §8 (словарь, ред. H7.3.1) | manager.advance/_journal_advance_confirmation; dictionaries | test_group_h1_advance_confirmation.py (16) |
| H2 — публичный API РОВНО по PUBLIC_API §3 (corrective H7.3.1) | ТЗ H7.3.1 §3; PUBLIC_API_AND_DEPENDENCIES §3 | manager.__init__; внутр. _register_slot_identity; удаление set_policy | test_group_h2_public_api_contract.py (6) |
| H3 — пустой реестр без None-identity (corrective H7.3.1) | ТЗ H7.3.1 §4; DATA_CONTRACTS §8 (None — резерв дефектов) | manager.recover | test_group_h3_recovery_identity.py (6) |

## 2. Трассировка ключевых архитектурных механизмов

| Механизм | Источник | Модуль | Тест(ы) |
|---|---|---|---|
| Guards 0–9 конвейера apply() (все проверки ДО мутаций) | LIFECYCLE §3 | manager.apply (guard 0: recovery/baseline; 1: класс A; 2: связка; 3: allowed+prefix; 4: эпоха+реестр; 5: цена; 6: резолюция политики; 7: ветвление; 8: сборка; 9: фиксация) | E12–E19, F8–F11, AUD1–AUD6 |
| advance-first; confirmed == (S.epoch, S.version_after) РОВНО | PD-20; CORRECTION-2; EVENT_ORDERING §3/§3.1 | manager.advance/apply | F1–F4, E16 |
| Якорная модель: A+2 (сценарий A) / K+1 (сценарий B) / bootstrap v≥2 / BASELINE_UNRESOLVED | CORRECTION-1; H7_3_3_RESET_VERSION_TRACE; H.7.3.4 §1.3 | manager.advance/on_reset | F2, F15, S11, RESTORE-trace |
| Два реестра (state/diag); синтетический ключ RESET_CLEARING | PD-17; IDEMPOTENCY §1/§7 | _InstanceState.state_registry/diag_registry; canonical.reset_clearing_decision_key | F12, F13, E5, D-журнал |
| applied — ТОЛЬКО успешный state-changing, РОВНО ОДИН РАЗ, внутри apply | CORRECTION-2; AI-6 | manager._apply_opened/_apply_closed | F9, C20, E5 |
| Иерархия ошибок P-23-зеркало; retryable vs fail-closed | ERROR_MODEL §1/§5; PUBLIC_API §5 | errors.py | A8–A10, AUD1–AUD5 |
| Причинность цены ПО ЯКОРЯМ СИГНАЛА (без watermark) | Блокер №2; EXECUTION_PRICE_PROVENANCE §3 | pricing.validate_execution_price_causality | C8–C15 |
| NQ-5: явная регистрация provider'а | NQ-5 OPTION A | policy.price_policy.provider_versions; pricing | B9, C5–C7 |
| PD-7: ROUNDING_POLICY=NONE; precision-валидация без округления | ACCOUNTING §8; PD-7 | canonical.tick_size_violation/price_precision_violation | C17, C18 |
| Fees-модель v1.3 (accrued_entry_fee / fees_paid_total / exit_fee_amount) | CORRECTION-3; ACCOUNTING §2–§3 | state_machine.build_opened/closed/cleared_occurrence | ACC1–ACC6, D11 |
| PD-10 GROSS NON-NEGATIVE EXPOSURE (H.7.3.5) | H7_3_5_PD10 §5–§11; ACCOUNTING_MODEL §6 | views.build_portfolio_view | PD10_1…PD10_8 |
| Exposure vs PnL: направление в PnL (DIRECTION_SIGN), НЕ в экспозиции | H7_3_5 §11 | dictionaries.DIRECTION_SIGN; views | ACC3, PD10_6, PD10_3 |
| None ≠ 0; закрытый словарь completeness | AI-13; V-5; RISK_GATE_INTEGRATION §3 | views | PD10_4/PD10_5, D-views |
| RESET: DC-2(а)(б)(в); RESET_CLEARING без фиктивного PnL; retained fees | PD-11; RESET_AND_RECOVERY §2/§3 | manager.on_reset; state_machine.build_cleared_occurrence | S1–S5, ACC5, AUD8 |
| CONFLICTING_RESET fail-closed (NQ-7) | F-11/R13 | manager.on_reset | S13, S14, R13 |
| recover(): replay СВОЕГО журнала; ОБА watermark'а НЕЗАВИСИМО; дефект → UNRECOVERED | PD-13; RESET_AND_RECOVERY §6; IDEMPOTENCY §4; I-6/I-7; EVENT_ORDERING §1.3.6 (ред. H7.3.1: +advance_confirmation) | manager.recover/_replay_* | DET2, S7/S8/S10, R4–R12, R17/R18, H1_10–H1_12, H3_5 |
| 14-шаговый restore trace; гейт C-1…C-10 (glue на публичных API) | H7_3_4_TRACE §3; PROTOCOL §2 | state_snapshot(); тест-гейт glue-уровня | RESTORE_trace_14_steps, F16 |
| Slot-ключ-зеркало H.3; position_id PD-1; position_key_sha256 | DOMAIN_MODEL §1/§3 | canonical.position_id_from/position_key_sha256_from; model.SlotIdentity | D2, D11 |
| Только публичные контракты DC-5/DC-6/DC-2; без приватных полей | S-12; ARCHITECTURE §5 | manager (SignalRecord/RiskVerdict/ResetNotice — только публичные поля) | G9, G10, E13 |
| Запрет брокерских/сетевых/LIVE/persistence/времени/случайности | ТЗ §10; TF-21 | AST-гейты | G1–G8, G12–G15 |

## 3. Отклонения/дополнения — СОСТОЯНИЕ ПОСЛЕ H7.3.1 (решения владельца ТЗ «Corrective Integrity & Recovery Patch»; полная история — H7_3_1_CORRECTIVE_ADDENDUM §4)

| ID | Отклонение (ред. 2026-12-03) | Решение H7.3.1 | Статус |
|---|---|---|---|
| ADDED-1 | Публичный метод `VirtualPositionManager.set_policy(policy)` — не перечислен в PUBLIC_API §3 | НЕ ратифицировано владельцем — МЕТОД УДАЛЁН; альтернативный публичный канал не вводится; policy привязана при конструировании (frozen; position_config_sha256 переносится каждым переходом); PD-17/NQ-8 окно — на уровне владельца (конструирование нового manager'а с новой политикой после RESET; recover из журнала) | ЗАКРЫТО (ТЗ H7.3.1 §3.1) |
| ADDED-2 | Конструктор `__init__(..., slots)` — третий keyword-only параметр | НЕ ратифицировано владельцем — ПАРАМЕТР УДАЛЁН (сигнатура 1:1 по PUBLIC_API §3); slot-identity — ВНУТРЕННИЙ механизм `_register_slot_identity` (деталь реализации; fail-closed: идентичный повтор — no-op, отличающаяся identity → ConfigError; незарегистрированный rid → InputError; изоляция rid сохранена) | ЗАКРЫТО (ТЗ H7.3.1 §3.2) |
| ADDED-3 | Подтверждения advance() НЕ журналировались; противоречие с EVENT_ORDERING §1.3.6/S-6 («подтверждения — journaled advance-записи») | Решение владельца: journal-kind `advance_confirmation` добавлен в закрытый словарь POSITION_JOURNAL_KINDS (ТЗ §2.2); protocol/watermark-запись (НЕ transition/accounting); append-before-state; recovery учитывает записи; семантика NO_SIGNAL/ERROR_SIGNAL не изменена | ЗАКРЫТО (ТЗ H7.3.1 §2) |
| ADDED-4 | position_recovery_completed пустого журнала с runtime_instance_id=None | Решение владельца: НИКАКОЙ completion-записи с None; пустой журнал → RECOVERED_EMPTY без записи; completion-записи — только с достоверными rid; None — резерв дефектов (DATA_CONTRACTS §8 выполняется дословно) | ЗАКРЫТО (ТЗ H7.3.1 §4) |
| LIMIT-1 | Окна подтверждений БЕЗ журнальных записей (C-5 K==J недостижим после NO_SIGNAL-цепочек) | УСТРАНЕНО следствием решения ADDED-3: окна подтверждений без записей больше не существуют; recover() восстанавливает точный watermark после любой смеси transitions + NO_SIGNAL | УСТРАНЕНО |

Примечание: словарь POSITION_JOURNAL_KINDS расширен с 6 до 7 значений
отдельным решением владельца (ERROR_MODEL §4; ТЗ H7.3.1 §2.2) —
единственное расширение закрытого словаря в corrective patch; иные
словари/контракты не менялись. Новых отклонений-дополнений публичного
API corrective patch НЕ вводит.

## 4. Соответствие нормотворности источников (NQ-2)

* Нормативный источник — утверждённая спецификация H.7.2
  (DATA_CONTRACTS_H7_2, RISK_CONTEXT_MODEL,
  H7_2_3_CANONICAL_EVALUATION_PRECEDENCE, RQ-1…RQ-12 APPROVED);
  реализация `risk_gate/` использована ТОЛЬКО как технический
  reference (публичные типы SignalRecord-смежные DC-6 RiskVerdict,
  ROUTABLE_SIGNAL_KINDS, RISK_CONSTRAINT_GROUPS — только чтение
  публичных констант). Особенности кода H.7.2.5 не стали
  требованиями H7.3.
* Исторические формулировки (в т.ч. знаковая формула PD-10 в
  DATA_CONTRACTS_H7_3 §7.2 [исходный ратифицированный набор]) применены
  по ДЕЙСТВУЮЩЕЙ редакции: GROSS NON-NEGATIVE EXPOSURE
  (H7_3_5_PD10_GROSS_EXPOSURE_OWNER_DECISION) с явной пометкой
  SUPERSEDED для исторической; тест PD10_3 защищает отсутствие
  `sign(direction)` в активном коде экспозиции.
* VPM не вызывает RiskGate.check, не строит RiskContext, не читает
  приватные поля принятых пакетов (G3/G4/G9; PD-16; RQ-11).
