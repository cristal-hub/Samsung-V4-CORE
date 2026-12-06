# virtual_execution/tests/test_recovery.py
# SAMSUNG V4 — STAGE H.7.5 IMPLEMENTATION V1 — GROUP F: RECOVERY AND RESET
# PROTOCOL (ED-11/ED-22/ED-25/ED-29/ED-30/ED-31; RECOVERY §3/§6/§7/§8).
#
# IMPLEMENTATION V1 / READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION
# ONLY / NO LIVE ORDERS / NO BROKER EXECUTION / NO REAL MONEY.
#
# Обязательные сценарии (ТЗ §9): 15. EJ append успешен, VPM apply не
# завершён — K1-resume; 16. VPM transition записан, H7.5 ack отсутствует
# — Outcome 1 (K2/E3); 17. E2 — РОВНО ОДИН глобальный VPM recover и
# полная K2a-проверка; 18. E4-only — НОЛЬ VPM recover, Outcome 3;
# 19. E2+E4 — E2 не разрешает E4; 20. Multi-instance — независимая
# авторизация и изоляция; 25. Повторный recovery в одной незавершённой
# сессии — запрещён; 13. Повреждение ExecutionJournal — fail-closed
# (в test_execution_journal); 14. Повреждение PositionJournal —
# fail-closed (Outcome 3 / E6).
#
# МЕТОДИКА воспроизведения состояний окна сбоя: состояния E2/E4 —
# артефакты окна append-before-state VPM; они воспроизводятся
# тест-фикстурой ИСКЛЮЧИТЕЛЬНО через ПУБЛИЧНЫЕ API: реальные записи
# журнала (PositionTransition/position_reset_observation, собранные
# настоящим VPM в изолированном прогоне) инъецируются в публичный
# PositionJournal свежего VPM (PositionJournal.append — публичный API),
# оставляя операционные реестры пустыми — РОВНО документированное
# состояние окна. Поведение VPM под тестом (recover() поверх
# инъецированных записей) — РЕАЛЬНОЕ.
#
# Движок H7.5 vpm.recover() НЕ вызывает (BOUNDARIES §2.1) — проход
# выполняет recovery-сессия composition root (glue-шаг).

from __future__ import annotations

import pytest

import virtual_execution as ve
from virtual_execution.composition import RecoverySession, \
    VpmPositionStateSource, gather_joint_fill_evidence
from virtual_execution.errors import ExecutionStateError
from virtual_execution.identity import record_sha256_of
from virtual_execution.journal import ExecutionJournal
from virtual_execution.pricing import BarEvidence

from stack import INSTRUMENT_X, H75Stack, make_bar_event

MARKER = pytest.mark.h75_impl

PJ_SOURCE_SIGNAL = "SIGNAL"
PJ_SOURCE_RESET = "RESET"


def _bar(event_id, seq, minute, *, run_id="run_x", open_=None):
    value = open_ if open_ is not None else 100.0 + seq
    return make_bar_event(event_id, INSTRUMENT_X, run_id, seq,
                          f"2026-12-01T10:{minute:02d}:00Z", 1,
                          {"open": value, "high": value + 1.0,
                           "low": value - 1.0, "close": value + 0.5,
                           "volume": 10.0 + seq})


def _evidence_for(event, state_version_after):
    return BarEvidence(
        event_id=event.event_id, event_type="BAR_CLOSED",
        instrument_id=event.instrument_id,
        execution_run_id=event.execution_run_id,
        stream_epoch=event.stream_epoch,
        sequence_number=event.sequence_number,
        event_time=event.event_time, source=event.source,
        state_version_after=state_version_after,
        bar=dict(event.payload["bar"]))


def _produce_crash_artifacts(*, instance_id_prefix="rti"):
    """Изолированный реальный прогон: создаёт РЕАЛЬНЫЕ артефакты окна
    сбоя — fill_created (EJ) + PositionTransition (публичный VPM.apply).
    instance_id_prefix разводит runtime_instance_id разных прогонов
    (детерминированные генераторы идентификаторов H.3)."""
    stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                     execution_enabled=True,
                     instance_id_prefix=instance_id_prefix)
    rid = stack.primary_rid()
    stack.composition.run([_bar("ca-0", 1, 1), _bar("ca-1", 2, 2)],
                          mode="interleaved")
    outcome = stack.engine.fill_outstanding_orders(
        rid, _evidence_for(_bar("ca-2", 3, 3), 4),
        stack.price_provider)[0]
    assert outcome.kind == "APPLY_OBLIGATION"
    transition = stack.vpm.apply(outcome.signal, outcome.verdict,
                                 outcome.execution_price, view=None)
    return stack, rid, outcome, transition


def _make_vpm_with_injected_transition(transition, rid, *, policy,
                                       slot_identity):
    """Свежий VPM (реальный компонент) + ПУБЛИЧНАЯ инъекция реальной
    transition-записи в собственный журнал (state E2: переход в PJ,
    реестры пусты — окно append-before-state [ФАКТ M3a2/K2a])."""
    import virtual_position as vp
    vpm = vp.VirtualPositionManager(policy=policy)
    # slot-identity — задокументированное исключение (нет публичного
    # канала регистрации; прецедент тест-фабрик VPM); identity РОВНО
    # из производящего стека (переход несёт definition/profile)
    vpm._register_slot_identity(rid, slot_identity)
    vpm.journal.append("transition", PJ_SOURCE_SIGNAL, rid,
                       transition.as_dict())
    return vpm


def _make_vpm_with_injected_reset_observation(rid, *, policy,
                                              slot_identity,
                                              epoch_after=2,
                                              version_after=5):
    """Свежий VPM + ПУБЛИЧНАЯ инъекция реальной формы reset-наблюдения
    (state E4: reset-записи в PJ при признаках незавершённого
    reset-состояния — anchor прежний/confirmed != "OPEN")."""
    import virtual_position as vp
    vpm = vp.VirtualPositionManager(policy=policy)
    vpm._register_slot_identity(rid, slot_identity)
    vpm.journal.append(
        "position_reset_observation", PJ_SOURCE_RESET, rid,
        {"reset_repeat": False, "stream_epoch_after": epoch_after,
         "state_version_after": version_after, "trigger": "event",
         "position_cleared": False, "pre_reset_slot": None})
    return vpm


def _slot_identity(stack):
    """SlotIdentity РОВНО производящего стека (definition_sha256/
    profile_hash настоящего движка H.6 — переходы восстановимого VPM
    несут те же якоря; задокументированное исключение регистрации)."""
    import virtual_position as vp
    return vp.SlotIdentity(
        definition_sha256=stack.decision_engine.definition_sha256,
        profile_hash=stack.decision_engine.profile_hash)


def _reinject_engine(stack, journal_records, *, vpm):
    """L2: пересоздание движка с реинжекцией СОБСТВЕННОГО ExecutionJournal
    (PD-13-зеркало); старт UNRECOVERED до recover()."""
    journal = ExecutionJournal()
    for record in journal_records:
        journal._records.append(record)
    engine = ve.ExecutionEngine(
        policy=stack.position_policy, config=stack.execution_config,
        state_source=VpmPositionStateSource(vpm), journal=journal)
    assert engine.recovery_status == "UNRECOVERED"
    return engine


def _engine_journal_snapshot(engine):
    return list(engine.journal.all_records())


@MARKER
class TestK1Resume:
    def test_scenario_15_k1_resume_reconstruction_and_completion(self):
        """Сценарий 15: EJ append успешен (fill_created), VPM apply не
        завершён — корректная recovery-ветка: L2-реинжекция → recover() →
        K1-resume РЕКОНСТРУИРУЕТ входы apply из recovery_inputs (ED-22
        Option A) БЕЗ повторного вызова provider; завершение шагов 2-3
        при ОТКРЫТОМ окне."""
        stack, rid, outcome, transition = _produce_crash_artifacts()
        del transition
        # окно сбоя: подтверждение (confirm) не выполнено; EJ содержит
        # fill_created; VPM-применение НЕ было (используем чистый VPM —
        # реестры пусты; PJ без перехода)
        import virtual_position as vp
        fresh_vpm = vp.VirtualPositionManager(policy=stack.position_policy)
        fresh_vpm._register_slot_identity(rid, _slot_identity(stack))
        # watermark VPM: подтверждения до S-якоря (окно открыто)
        fresh_vpm.advance(rid, 1, 3)
        engine = _reinject_engine(stack, _engine_journal_snapshot(
            stack.engine), vpm=fresh_vpm)
        engine.recover()
        assert engine.recovery_status == "RECOVERED"
        assert len(engine.incomplete_fills()) == 1
        # K1-resume: provider НЕ вызывается (цена из recovery_inputs)
        provider_calls = []

        class CountingProvider:
            def __init__(self, inner):
                self._inner = inner

            def price_for(self, *, order, bar_evidence):
                provider_calls.append(bar_evidence.event_id)
                return self._inner.price_for(order=order,
                                             bar_evidence=bar_evidence)

        counting = CountingProvider(stack.price_provider)
        outcomes = engine.fill_outstanding_orders(
            rid, _evidence_for(_bar("ca-2", 3, 3), 4), counting)
        assert provider_calls == []   # РОВНО ноль вызовов provider
        assert outcomes[0].kind == "APPLY_OBLIGATION"
        # реконструированные объекты — реальные frozen-контракты с
        # верифицированной родословной
        resumed = outcomes[0]
        assert resumed.signal.decision_sha256 == \
            resumed.execution_price.signal_decision_sha256
        # glue завершает шаги 2-3 протокола
        transition = fresh_vpm.apply(resumed.signal, resumed.verdict,
                                     resumed.execution_price, view=None)
        engine.confirm_fill_applied(resumed.fill_sha256, transition)
        assert engine.incomplete_fills() == ()
        assert fresh_vpm.applied_watermark(rid) == (1, 3)

    def test_k1_resume_refuses_on_hash_mismatch(self):
        """Сц.13/ED-22: реконструированный объект с НЕСОВПАДАЮЩИМ хешем →
        отказ ДО apply → EXECUTION_BLOCKED (никакой тихой подмены)."""
        stack, rid, outcome, transition = _produce_crash_artifacts()
        del outcome, transition
        import virtual_position as vp
        fresh_vpm = vp.VirtualPositionManager(policy=stack.position_policy)
        fresh_vpm._register_slot_identity(rid, _slot_identity(stack))
        fresh_vpm.advance(rid, 1, 3)
        records = _engine_journal_snapshot(stack.engine)
        # повреждаем recovery_inputs в fill_created (дефект сборки)
        damaged = []
        for record in records:
            if record["kind"] == "fill_created":
                broken = dict(record)
                payload = dict(record["payload"])
                payload["recovery_inputs"] = {"signal": None,
                                              "verdict": None,
                                              "execution_price": None}
                broken["payload"] = payload
                # payload изменён — record_sha256 пересчитывается (запись
                # консистентна; дефект — В содержимом recovery_inputs)
                broken["record_sha256"] = record_sha256_of(broken)
                damaged.append(broken)
                continue
            damaged.append(record)
        engine = _reinject_engine(stack, damaged, vpm=fresh_vpm)
        # сц.10-12: recovery_inputs дефектны → recover() fail-closed
        # (PD-13-зеркало; никакой реконструкции из иного источника)
        with pytest.raises(ExecutionStateError):
            engine.recover()
        assert engine.recovery_status == "UNRECOVERED"

    def test_k1_resume_closed_window_fail_closed(self):
        """R §3.2: FILLED-ордер с ЗАКРЫТЫМ окном (без RESET) —
        fail-closed по умолчанию."""
        stack, rid, outcome, transition = _produce_crash_artifacts()
        del outcome, transition
        import virtual_position as vp
        fresh_vpm = vp.VirtualPositionManager(policy=stack.position_policy)
        fresh_vpm._register_slot_identity(rid, _slot_identity(stack))
        # окно ЗАКРЫТО: watermark ушёл за S-якорь
        fresh_vpm.advance(rid, 1, 3)
        fresh_vpm.advance(rid, 1, 4)
        engine = _reinject_engine(stack, _engine_journal_snapshot(
            stack.engine), vpm=fresh_vpm)
        engine.recover()
        outcomes = engine.fill_outstanding_orders(
            rid, _evidence_for(_bar("ca-2", 3, 3), 4),
            stack.price_provider)
        assert outcomes[0].kind == "EXECUTION_BLOCKED"
        assert outcomes[0].detail["reason"] == "CLOSED_WINDOW_K1_UNRESOLVED"


@MARKER
class TestOutcomeProtocol:
    def test_scenario_16_k2_transition_exists_recovery_ack(self):
        """Сценарий 16: VPM transition записан (реестры И PJ согласованы —
        E3), H7.5 ack отсутствует — Outcome 1: verify якорей →
        recovery fill_applied; НИКАКОГО повторного apply."""
        stack, rid, outcome, transition = _produce_crash_artifacts()
        del transition
        # E3: реестры И PJ согласованы (реальный apply), ack отсутствует
        engine = _reinject_engine(stack, _engine_journal_snapshot(
            stack.engine), vpm=stack.vpm)
        engine.recover()
        evidence = gather_joint_fill_evidence(stack.vpm,
            engine.fill_for(outcome.fill_sha256))
        assert evidence.registries_transition_found is True
        assert evidence.pj_transition_found is True
        record = engine.resolve_incomplete_fill(
            outcome.fill_sha256, joint_evidence=evidence)
        assert record["kind"] == "fill_applied"
        assert record["payload"]["recovery"] is True
        assert record["payload"]["classification"] == "E3"
        # филл APPLIED, ордер APPLIED; повторного apply НЕТ
        assert engine.incomplete_fills() == ()
        fill = engine.fill_for(outcome.fill_sha256)
        assert fill.state == "APPLIED"

    def test_scenario_17_e2_exactly_one_global_recover_full_k2a(self):
        """Сценарий 17: E2 (переход ТОЛЬКО в PJ; реестры пусты) — РОВНО
        ОДИН глобальный vpm.recover() (glue) и полная K2a-проверка
        (ED-30/INV-21): recovery_status == RECOVERED; is_applied();
        transition_for identity-равен PJ; watermark; ТОЛЬКО ТОГДА ack."""
        stack, rid, outcome, transition = _produce_crash_artifacts()
        del outcome
        # state E2: переход только в PJ свежего VPM
        e2_vpm = _make_vpm_with_injected_transition(
            transition, rid, policy=stack.position_policy,
            slot_identity=_slot_identity(stack))
        assert e2_vpm.is_applied(rid, transition.decision_sha256) is False
        assert e2_vpm.transition_for(rid,
                                     transition.decision_sha256) is None
        assert [record for record in e2_vpm.journal.all_records()
                if record["kind"] == "transition"] != []
        engine = _reinject_engine(stack, _engine_journal_snapshot(
            stack.engine), vpm=e2_vpm)
        engine.recover()
        fills = engine.incomplete_fills()
        assert len(fills) == 1
        # RecoverySession — явная граница; классификация E2 → РОВНО ОДИН
        # глобальный проход
        session = RecoverySession(engine=engine, position_manager=e2_vpm)
        report = session.run()
        assert report["vpm_recover_calls"] == 1
        assert report["session_result"] == "SESSION_PASSED"
        assert report["classifications"][fills[0].fill_sha256] == "E2"
        outcomes = [entry["kind"] for entry in report["outcomes"]]
        assert outcomes == ["fill_applied"]
        # K2a-перепроверка: реестры экспонируют переход identity-равно
        assert e2_vpm.is_applied(rid, transition.decision_sha256) is True
        restored = e2_vpm.transition_for(rid, transition.decision_sha256)
        assert restored.transition_sha256 == transition.transition_sha256
        assert e2_vpm.recovery_status == "RECOVERED"
        # РОВНО ОДНА position_recovery_completed-запись для rid
        # (РОВНО ОДИН глобальный проход [ФАКТ manager.py:1360-1373])
        completed = [record for record in e2_vpm.journal.all_records()
                     if record["kind"] == "position_recovery_completed"
                     and record.get("runtime_instance_id") == rid]
        assert len(completed) == 1
        assert engine.incomplete_fills() == ()

    def test_scenario_18_e4_only_zero_recover_outcome_3(self):
        """Сценарий 18: E4-only — РОВНО НОЛЬ VPM recover (ED-29: Outcome 3
        — единственное поведение v1; «профилактический» проход запрещён);
        НИ fill_applied, НИ fill_voided; незавершённые записи сохранены."""
        stack, rid, outcome, transition = _produce_crash_artifacts()
        del transition
        del outcome
        e4_vpm = _make_vpm_with_injected_reset_observation(
            rid, policy=stack.position_policy,
            slot_identity=_slot_identity(stack))
        engine = _reinject_engine(stack, _engine_journal_snapshot(
            stack.engine), vpm=e4_vpm)
        engine.recover()
        fills = engine.incomplete_fills()
        assert len(fills) == 1
        session = RecoverySession(engine=engine, position_manager=e4_vpm)
        report = session.run()
        # РОВНО НОЛЬ проходов при отсутствии E2 (независимо от E4)
        assert report["vpm_recover_calls"] == 0
        assert report["classifications"][fills[0].fill_sha256] == "E4"
        outcomes = [entry["kind"] for entry in report["outcomes"]]
        assert outcomes == ["execution_blocked"]
        kinds = [record["kind"] for record in engine.journal.all_records()]
        assert "fill_applied" not in kinds
        assert "fill_voided" not in kinds
        # незавершённые записи СОХРАНЕНЫ; состояние blocked
        assert len(engine.incomplete_fills()) == 1
        assert rid in engine.blocked_runtime_instances()
        # VPM не реконструировался
        assert [record for record in e4_vpm.journal.all_records()
                if record["kind"] == "position_recovery_completed"] == []

    def test_scenario_19_e2_e4_mixed_session(self):
        """Сценарий 19: E2+E4 — один глобальный проход, авторизованный
        РОВНО E2; E4 остаётся EXECUTION_BLOCKED НЕЗАВИСИМО от
        технического replay (E2-запущенный проход НЕ разрешает E4)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid = stack.primary_rid()
        stack.composition.run([_bar("mx-0", 1, 1), _bar("mx-1", 2, 2)],
                              mode="interleaved")
        outcome_x = stack.engine.fill_outstanding_orders(
            rid, _evidence_for(_bar("mx-2", 3, 3), 4),
            stack.price_provider)[0]
        assert outcome_x.kind == "APPLY_OBLIGATION"
        transition_x = stack.vpm.apply(outcome_x.signal, outcome_x.verdict,
                                       outcome_x.execution_price,
                                       view=None)
        # mixed VPM: слоты обоих rid; переход rid X (E2) + reset-наблюдение
        # rid Y (E4) в ОДНОМ публичном журнале (y_rid определяется ниже)
        import virtual_position as vp
        mixed_vpm = vp.VirtualPositionManager(policy=stack.position_policy)
        # EJ: записи rid X (E2-кандидат) + ПОЛНЫЙ набор rid Y (E4-
        # кандидат; собственные order_created/fill_created своего rid
        # из изолированного прогона с СВОИМ rid) в ОДНОМ сквозном
        # журнале; record_index пере-нумеруется, record_sha256
        # пересчитывается (record_index — часть identity; rid-привязки
        # сохраняются натурально)
        y_stack, y_rid, _y_outcome, _ = _produce_crash_artifacts(
            instance_id_prefix="rtiy")
        y_records = [record for record
                     in _engine_journal_snapshot(y_stack.engine)
                     if record["kind"] in ("order_created",
                                           "fill_created")]
        x_records = _engine_journal_snapshot(stack.engine)
        # смешанный VPM: переход rid X (E2, публичный реальный объект) +
        # reset-наблюдение rid Y (E4) в ОДНОМ публичном журнале
        mixed_vpm._register_slot_identity(rid, _slot_identity(stack))
        mixed_vpm._register_slot_identity(y_rid, _slot_identity(y_stack))
        mixed_vpm.journal.append("transition", PJ_SOURCE_SIGNAL, rid,
                                 transition_x.as_dict())
        mixed_vpm.journal.append(
            "position_reset_observation", PJ_SOURCE_RESET, y_rid,
            {"reset_repeat": False, "stream_epoch_after": 2,
             "state_version_after": 5, "trigger": "event",
             "position_cleared": False, "pre_reset_slot": None})
        merged = []
        inserted = False
        for record in x_records:
            merged.append(record)
            if record["kind"] == "fill_created" and not inserted:
                merged.extend(y_records)
                inserted = True
        reindexed = []
        for index, record in enumerate(merged):
            record = dict(record)
            record["record_index"] = index
            record["record_sha256"] = record_sha256_of(record)
            reindexed.append(record)
        engine = _reinject_engine(stack, reindexed, vpm=mixed_vpm)
        engine.recover()
        fills = engine.incomplete_fills()
        assert {fill.runtime_instance_id for fill in fills} == \
            {rid, y_rid}
        session = RecoverySession(engine=engine, position_manager=mixed_vpm)
        report = session.run()
        assert report["vpm_recover_calls"] == 1   # авторизован РОВНО E2
        rid_by_fill = {fill.fill_sha256: fill.runtime_instance_id
                       for fill in fills}
        by_rid = {rid_by_fill[entry["fill_sha256"]]: entry["kind"]
                  for entry in report["outcomes"]}
        assert by_rid[rid] == "fill_applied"        # E2 → Outcome 1
        assert by_rid[y_rid] == "execution_blocked"  # E4 → Outcome 3
        # НИ ОДНОЙ записи исхода для E4-филла
        kinds_y = [record["kind"] for record in engine.journal.all_records()
                   if record["runtime_instance_id"] == y_rid]
        assert "fill_applied" not in kinds_y
        assert "fill_voided" not in kinds_y
        # E2-филл разрешён после K2a
        assert engine.fill_for(outcome_x.fill_sha256).state == "APPLIED"

    def test_scenario_20_multi_instance_independent_authorization(self):
        """Сценарий 20: multi-instance — РОВНО ОДИН глобальный проход;
        каждый E2-ордер получает исход ПОСЛЕ СВОЕЙ индивидуальной полной
        перепроверки; изоляция per-rid сохраняется."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid_x = stack.primary_rid()
        stack.composition.run([_bar("mi-x0", 1, 1), _bar("mi-x1", 2, 2)],
                              mode="interleaved")
        outcome_x = stack.engine.fill_outstanding_orders(
            rid_x, _evidence_for(_bar("mi-x2", 3, 3), 4),
            stack.price_provider)[0]
        transition_x = stack.vpm.apply(outcome_x.signal, outcome_x.verdict,
                                       outcome_x.execution_price,
                                       view=None)
        # второй E2: реальный переход другого rid из изолированного
        # прогона (СВОЙ rid; ЕГО order_created/fill_created в ЕЖ)
        z_stack, rid_z, _z_outcome, transition_z = _produce_crash_artifacts(
            instance_id_prefix="rtiz")
        del _z_outcome
        import virtual_position as vp
        multi_vpm = vp.VirtualPositionManager(policy=stack.position_policy)
        multi_vpm._register_slot_identity(rid_x, _slot_identity(stack))
        multi_vpm._register_slot_identity(rid_z, _slot_identity(z_stack))
        multi_vpm.journal.append("transition", PJ_SOURCE_SIGNAL, rid_x,
                                 transition_x.as_dict())
        multi_vpm.journal.append("transition", PJ_SOURCE_SIGNAL, rid_z,
                                 transition_z.as_dict())
        z_core = [record for record
                  in _engine_journal_snapshot(z_stack.engine)
                  if record["kind"] in ("order_created", "fill_created")]
        merged = []
        inserted = False
        for record in _engine_journal_snapshot(stack.engine):
            merged.append(record)
            if record["kind"] == "fill_created" and not inserted:
                merged.extend(z_core)
                inserted = True
        reindexed = []
        for index, record in enumerate(merged):
            record = dict(record)
            record["record_index"] = index
            record["record_sha256"] = record_sha256_of(record)
            reindexed.append(record)
        engine = _reinject_engine(stack, reindexed, vpm=multi_vpm)
        engine.recover()
        fills = engine.incomplete_fills()
        assert {fill.runtime_instance_id for fill in fills} == \
            {rid_x, rid_z}
        session = RecoverySession(engine=engine, position_manager=multi_vpm)
        report = session.run()
        assert report["vpm_recover_calls"] == 1   # РОВНО ОДИН глобальный
        outcomes = {entry["fill_sha256"]: entry["kind"]
                    for entry in report["outcomes"]}
        assert set(outcomes.values()) == {"fill_applied"}
        rid_by_fill = {fill.fill_sha256: fill.runtime_instance_id
                       for fill in fills}
        assert {rid_by_fill[sha] for sha in outcomes} == {rid_x, rid_z}
        # индивидуальные перепроверки: оба перехода экспонированы
        for fill in fills:
            assert multi_vpm.is_applied(fill.runtime_instance_id,
                                        fill.decision_sha256) is True
        assert report["session_result"] == "SESSION_PASSED"

    def test_scenario_25_second_recovery_in_open_session_forbidden(self):
        """Сценарий 25: запуск новой recovery-сессии до завершения
        предыдущей — ЗАПРЕЩЁН (R §3.3 п.4/§3.3.1; ED-31(B))."""
        stack, rid, outcome, transition = _produce_crash_artifacts()
        del outcome
        e2_vpm = _make_vpm_with_injected_transition(
            transition, rid, policy=stack.position_policy,
            slot_identity=_slot_identity(stack))
        engine = _reinject_engine(stack, _engine_journal_snapshot(
            stack.engine), vpm=e2_vpm)
        engine.recover()
        registry = type("Registry", (), {"_recovery_session_open": False})()
        attempted = []

        def intra_session_gatherer(fill, *, vpm_recover_performed=False,
                                   vpm_recovery_status=None):
            # внутри НЕЗАВЕРШЁННОЙ сессии (шаг 4) попытка запустить
            # вторую сессию на той же границе — отказ (R §3.3 п.4;
            # ED-31(B))
            second = RecoverySession(engine=engine,
                                     position_manager=e2_vpm,
                                     session_registry=registry)
            try:
                second.run()
            except ExecutionStateError as error:
                attempted.append(str(error))
            return gather_joint_fill_evidence(
                e2_vpm, fill, vpm_recover_performed=vpm_recover_performed,
                vpm_recovery_status=vpm_recovery_status)

        session = RecoverySession(
            engine=engine, position_manager=e2_vpm,
            joint_evidence_gatherer=intra_session_gatherer,
            session_registry=registry)
        report = session.run()
        assert report["session_result"] == "SESSION_PASSED"
        assert attempted and "ЗАПРЕЩЁН" in attempted[0]

    def test_scenario_14_damaged_position_journal_outcome_3(self):
        """Сценарий 14: повреждение PositionJournal (verify_record
        падает) → E6 → Outcome 3; согласованность непоказуема."""
        stack, rid, outcome, transition = _produce_crash_artifacts()
        del outcome
        e2_vpm = _make_vpm_with_injected_transition(
            transition, rid, policy=stack.position_policy,
            slot_identity=_slot_identity(stack))
        # повреждаем payload инъецированной записи (дефект журнала)
        damaged_records = []
        for record in e2_vpm.journal.all_records():
            if record["kind"] == "transition":
                record = dict(record)
                payload = dict(record["payload"])
                payload["qty_delta"] = 999.0
                record["payload"] = payload
                damaged_records.append(record)
                continue
            damaged_records.append(record)
        e2_vpm.journal._records = damaged_records   # fixture-инъекция
        engine = _reinject_engine(stack, _engine_journal_snapshot(
            stack.engine), vpm=e2_vpm)
        engine.recover()
        session = RecoverySession(engine=engine, position_manager=e2_vpm)
        report = session.run()
        outcomes = [entry["kind"] for entry in report["outcomes"]]
        assert outcomes == ["execution_blocked"]
        kinds = [record["kind"] for record in engine.journal.all_records()]
        assert "fill_applied" not in kinds
        assert "fill_voided" not in kinds

    def test_recover_rebuilds_registries_deterministically(self):
        """recover(): replay СОБСТВЕННОГО EJ детерминирован; повторный
        прогон того же журнала даёт идентичные реестры; recovery-цикл
        запрещён (повторный recover() — no-op без дубликатов ack)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        stack.composition.run([_bar("dr-0", 1, 1), _bar("dr-1", 2, 2),
                               _bar("dr-2", 3, 3)], mode="interleaved")
        snapshot = _engine_journal_snapshot(stack.engine)
        first = ve.ExecutionEngine(
            policy=stack.position_policy, config=stack.execution_config,
            state_source=VpmPositionStateSource(stack.vpm),
            journal=_journal_copy(snapshot))
        first.recover()
        second = ve.ExecutionEngine(
            policy=stack.position_policy, config=stack.execution_config,
            state_source=VpmPositionStateSource(stack.vpm),
            journal=_journal_copy(snapshot))
        second.recover()
        assert first.snapshot().as_dict() == second.snapshot().as_dict()
        # повторный recover() — идемпотентный no-op
        ack_before = len(first.journal.records_of_kind("recovery_ack"))
        first.recover()
        assert len(first.journal.records_of_kind("recovery_ack")) == \
            ack_before

    def test_config_change_with_nonempty_journal_forbidden(self):
        """ED-18 п.4: смена config identity при непустом EJ ЗАПРЕЩЕНА —
        recover() отказывает (зеркало PD-17-policy-binding/OD-14)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        stack.composition.run([_bar("cc-0", 1, 1), _bar("cc-1", 2, 2)],
                              mode="interleaved")
        other_config = ve.ExecutionConfig(
            execution_policy_version="changed_v1", execution_enabled=True)
        other_engine = ve.ExecutionEngine(
            policy=stack.position_policy, config=other_config,
            state_source=VpmPositionStateSource(stack.vpm),
            journal=_journal_copy(_engine_journal_snapshot(stack.engine)))
        assert other_engine.recovery_status == "UNRECOVERED"
        with pytest.raises(ExecutionStateError):
            other_engine.recover()
        assert other_engine.recovery_status == "UNRECOVERED"


def _journal_copy(records):
    journal = ExecutionJournal()
    for record in records:
        journal._records.append(record)
    return journal
