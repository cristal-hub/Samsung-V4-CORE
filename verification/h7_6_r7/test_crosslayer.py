# verification/h7_6_r7/test_crosslayer.py
# SAMSUNG V4 CORE — H7.6 — R7 — N6 CROSS_LAYER_VERIFICATION + N7 FINAL
# ACCEPTANCE — обязательные случаи (план R6/R7 §10.2; документ 6 §R7;
# Stage 0 RECOVERY_PROTOCOL §8–§11; RECOVERY_STATE_MACHINE §2.8/§2.9/§4;
# документ 5 §3 Шаги 5–6; документ 4 §6/§7; ТЗ R7 §11).
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Трассировка: каждое нарушение-строка таблиц Stage 0 §8.1/§8.2 и
# матрицы §9 представлено отдельным тестом (документ 6 §R7 negative);
# каждый гейт N6/N7 трассирован к первоисточнику (докстринги тестов).
#
# Инструментация: только тест-уровень (счётчик вызовов владельческой
# фабрики сессии, tree_snapshot, инъекция отказа НА границе фабрики);
# production не изменяется и не подменяется; RecoverySession вызывается
# КАК ЕСТЬ. Все трансформации корпусов — conftest-хелперы (прецедент
# коррупторов R6); формулы digest/identity НЕ меняются (R-04) —
# используется пересчёт по композициям ИСТОЧНИКА.

import pytest
import virtual_execution as ve

from durable_persistence.recovery import RecoveryOutcome
from durable_persistence.recovery.crosslayer import (
    RESUME_BLOCKED_STATEMENT,
    run_crosslayer,
)

MARKER = pytest.mark.h7_6_r7


@pytest.fixture()
def tree_of(r7_helpers):
    """Детерминированный снапшот дерева хранилища (path → sha256);
    read-only инвариант R7 (ноль дисковых мутаций)."""
    return r7_helpers.tree_snapshot


@pytest.fixture()
def failing_session_opener(r7_helpers):
    """Фабрика отказа сессии НА границе владельческой фабрики
    (закрытая модель ExecutionStateError; RecoverySession КАК ЕСТЬ)."""
    def _make(counter):
        return r7_helpers.make_failing_session_opener(
            ve.ExecutionStateError(
                "инъецированный отказ сессии (R7 harness; закрытая "
                "модель)"), counter)
    return _make


def _assert_blocked(final, expected_code=None, expected_fragment=None):
    assert final.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert final.subsequent_flush_permitted is False
    assert final.errors, "BLOCKED-инвентарь пуст"
    assert final.resume_status == RESUME_BLOCKED_STATEMENT
    assert final.n07v_owner_decision_pending is True
    if expected_code is not None:
        codes = [error.h76_code for error in final.errors]
        assert expected_code in codes, codes
    if expected_fragment is not None:
        messages = " | ".join(error.message for error in final.errors)
        assert expected_fragment in messages, messages[:400]


def _assert_complete(final):
    assert final.outcome == RecoveryOutcome.RECOVERY_COMPLETE
    assert final.confirmed_generation is not None
    assert final.next_generation == final.confirmed_generation + 1
    assert final.subsequent_flush_permitted is True
    assert final.resume_status == RESUME_BLOCKED_STATEMENT
    assert final.n07v_owner_decision_pending is True
    assert final.errors == ()
    assert final.states_executed[-2:] == ("CROSS_LAYER_VERIFICATION",
                                          "RECOVERY_COMPLETE")
    assert final.states_pending == ()
    assert len(final.acceptance_conditions) == 9


@MARKER
class TestAGreenPath:
    """A. Успешный общий путь (план §10.2; Stage 0 §11; документ 5 §3
    Шаг 6)."""

    def test_complete_recovery_green(self, pipeline_factory, r7_runner,
                                     corpus_main, tree_of):
        """Чистый R5 → зелёный R6 → полный путь R7: RECOVERY_COMPLETE на
        K; next=K+1 только как отчётное значение; RESUME заблокирован;
        никаких записей на диск."""
        pipeline = pipeline_factory(corpus_main)
        assert pipeline.replay.replay_validated is True
        before = tree_of(pipeline.cycle.root_path)
        final = r7_runner(pipeline)
        _assert_complete(final)
        assert final.confirmed_generation == \
            pipeline.report.confirmed_generation
        assert tree_of(pipeline.cycle.root_path) == before
        assert final.n6_evidence.deliver.reconcile_status == "RECONCILED"
        for key in ("pj", "ej", "aj"):
            evidence = pipeline.replay.journals[key]
            assert evidence.restored_records == \
                len(getattr(corpus_main.boundary_records, key))
            assert evidence.continuity_verified is True

    def test_deliver_exactly_reconciled(self, pipeline_factory, r7_runner,
                                        corpus_main):
        """H76-C-6 (Stage 0 §8.0): НОВЫЙ ExecutionAuditCoordinator
        (READY, watermark −1) → РОВНО ОДИН deliver() → РОВНО RECONCILED;
        доказательство в отчёте."""
        pipeline = pipeline_factory(corpus_main)
        final = r7_runner(pipeline)
        _assert_complete(final)
        deliver = final.n6_evidence.deliver
        assert deliver.reconcile_status == "RECONCILED"
        assert deliver.coordinator_state == "READY"
        assert deliver.journal_count == len(
            pipeline.execution_journal.all_records())
        assert deliver.watermark_after == deliver.journal_count - 1

    def test_session_skipped_when_no_incomplete_fills(
            self, pipeline_factory, r7_runner, corpus_main):
        """RecoverySession НЕ запускается при пустом incomplete_fills()
        (Stage 0 §11 п.6; машина §2.8): 0 вызовов владельческой
        фабрики."""
        pipeline = pipeline_factory(corpus_main)
        counter = []
        final = r7_runner(pipeline, opener_counter=counter)
        _assert_complete(final)
        assert counter == []
        assert final.recovery_session.started is False
        assert final.recovery_session.call_count == 0
        assert final.recovery_session.incomplete_fills_before == 0

    def test_session_runs_exactly_once_when_incomplete(
            self, pipeline_factory, r7_runner, corpus_k1):
        """RecoverySession выполняется РОВНО ОДИН раз при непустых
        incomplete_fills(); исход E3 → Outcome 1 документирован; пара
        закрывается fill_applied(recovery); RECOVERY_COMPLETE."""
        pipeline = pipeline_factory(corpus_k1)
        assert len(pipeline.engine.incomplete_fills()) == 1
        counter = []
        final = r7_runner(pipeline, opener_counter=counter)
        assert counter == [1], counter
        _assert_complete(final)
        session = final.recovery_session
        assert session.started is True and session.call_count == 1
        assert session.session_result == "SESSION_PASSED"
        assert len(session.documented_fills) == 1
        assert session.undocumented_fills == ()
        statuses = [pair.status for pair in final.n6_evidence.fill_pairs]
        assert statuses == ["CLOSED_APPLIED"]
        assert len(pipeline.engine.incomplete_fills()) == 0

    def test_acceptance_conditions_1_to_9(self, pipeline_factory,
                                          r7_runner, corpus_main):
        """Каждое из девяти условий Stage 0 §11 — отдельная проверка со
        статусом и ссылкой на доказательства R5/R6/N6."""
        pipeline = pipeline_factory(corpus_main)
        final = r7_runner(pipeline)
        _assert_complete(final)
        numbers = [condition.number for condition in
                   final.acceptance_conditions]
        assert numbers == [1, 2, 3, 4, 5, 6, 7, 8, 9]
        for condition in final.acceptance_conditions:
            assert condition.status in ("PASS", "NOT_APPLICABLE")
            assert condition.evidence
        by_number = {condition.number: condition.status
                     for condition in final.acceptance_conditions}
        assert by_number[1] == "PASS"    # журналы verbatim до K
        assert by_number[2] == "PASS"    # статусы слоёв
        assert by_number[3] == "PASS"    # verify_chain + deliver
        assert by_number[4] == "PASS"    # двусторонняя сверка
        assert by_number[5] == "NOT_APPLICABLE"  # RESET отсутствуют
        assert by_number[6] == "PASS"    # сессия не требовалась
        assert by_number[7] == "PASS"    # якоря композиции (Mode N)
        assert by_number[8] == "PASS"    # ACK-цепочка R5; witness NA
        assert by_number[9] == "PASS"    # ни один гейт не провален
        joined = " | ".join(final.mode_n_degradations)
        for fragment in ("C-8", "C-9", "C-11", "PI-2"):
            assert fragment in joined

    def test_k_next_report_only_no_disk_advance(
            self, pipeline_factory, r7_runner, corpus_main, tree_of):
        """K и next=K+1 корректны; next — ТОЛЬКО отчётное значение:
        никаких новых файлов, никаких изменений ACK, никакого flush
        (документ 5 §3 Шаг 6; машина §2.9)."""
        pipeline = pipeline_factory(corpus_main)
        before = tree_of(pipeline.cycle.root_path)
        acks_before = sorted(name for name in before
                             if name.startswith("acks/"))
        final = r7_runner(pipeline)
        _assert_complete(final)
        assert final.next_generation == final.confirmed_generation + 1
        after = tree_of(pipeline.cycle.root_path)
        assert after == before
        acks_after = sorted(name for name in after
                            if name.startswith("acks/"))
        assert acks_after == acks_before


def _raise_refusal():
    raise AssertionError("владельческая фабрика сессии не должна "
                         "вызываться на пути кандидата")


def _poison_segment_after_r5(helpers, cycle):
    """R6-отказ инъекцией: перезапись содержимого payload записи
    подтверждённого сегмента ПОСЛЕ R5 (stale record_sha256 → гейт N5)."""
    from durable_persistence.flush import canonical_bytes, \
        parse_canonical_bytes
    from durable_persistence.flush.boundaries import segment_name
    from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.persistence \
        import stamp_document
    name = segment_name(1, 1)
    raw = helpers.read_raw(cycle.root_path, "journals",
                           helpers.JOURNAL_DIRNAME_BY_KEY["ej"], name)
    document = dict(parse_canonical_bytes(raw))
    records = [dict(record) for record in document["records"]]

    def bump_first_numeric(obj):
        """Детерминированная подмена ПЕРВОГО числового поля (рекурсивно;
        record_sha256 записи НЕ пересчитывается — stale-хеш ловится
        гейтом N5; прецедент substitute_first_numeric R6)."""
        if isinstance(obj, dict):
            for key, value in obj.items():
                if isinstance(value, (int, float)) and \
                        not isinstance(value, bool):
                    obj[key] = value + 1
                    return True
            for value in obj.values():
                if bump_first_numeric(value):
                    return True
        elif isinstance(obj, list):
            for item in obj:
                if bump_first_numeric(item):
                    return True
        return False

    payload = dict(records[0]["payload"])
    assert bump_first_numeric(payload), "payload без числового поля"
    records[0]["payload"] = payload
    document["records"] = records
    document = stamp_document(document)
    helpers.write_raw(cycle.root_path, "journals",
                      helpers.JOURNAL_DIRNAME_BY_KEY["ej"], name,
                      payload=canonical_bytes(document))


@MARKER
class TestBPreconditions:
    """B. R5/R6 предусловия (план R7-1; документ 4 §7; досье §3)."""

    def test_r5_blocked_refused(self, make_cycle, corpus_main,
                                r7_helpers):
        """R5 BLOCKED → R7 не выполняется (ни один гейт N6; слои не
        тронуты)."""
        cycle = r7_helpers.build_confirmed_storage(make_cycle, corpus_main)
        r7_helpers.write_raw(cycle.root_path, "acks", "ack-000099.json",
                             payload=b"{}\n")
        report = r7_helpers.run_r5(cycle)
        assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
        composition = r7_helpers.build_composition(corpus_main)
        final = run_crosslayer(
            report, None, engine=None, vpm=composition.vpm,
            ledger=composition.ledger,
            execution_journal=composition.execution_journal,
            recovery_session_opener=lambda: None)
        _assert_blocked(final)
        assert final.errors[-1].stage == "STARTUP"
        assert composition.vpm.journal.count() == 0
        assert composition.execution_journal.count() == 0
        assert composition.ledger.journal.count() == 0

    def test_r6_failed_refused(self, make_cycle, corpus_main,
                               r7_helpers):
        """R6 BLOCKED/невалидный результат → R7 не выполняется."""
        cycle = r7_helpers.build_confirmed_storage(make_cycle, corpus_main)
        report = r7_helpers.run_r5(cycle)
        composition = r7_helpers.build_composition(corpus_main)
        captured = {"engine": None}
        real_factory = composition.engine_factory

        def factory(journal):
            engine = real_factory(journal)
            captured["engine"] = engine
            return engine

        composition.engine_factory = factory
        _poison_segment_after_r5(r7_helpers, cycle)
        replay = r7_helpers.run_r6_replay(report, corpus_main,
                                          composition=composition)
        assert replay.replay_validated is False
        final = run_crosslayer(
            report, replay, engine=None, vpm=composition.vpm,
            ledger=composition.ledger,
            execution_journal=composition.execution_journal,
            recovery_session_opener=lambda: None)
        _assert_blocked(final)
        assert final.errors[-1].stage == "CROSS_LAYER_VERIFICATION"

    def test_none_replay_result_refused(self, pipeline_factory,
                                        corpus_main):
        """Неполные доказательства: replay_result=None → BLOCKED до N6."""
        pipeline = pipeline_factory(corpus_main)
        final = run_crosslayer(
            pipeline.report, None, engine=pipeline.engine,
            vpm=pipeline.vpm, ledger=pipeline.ledger,
            execution_journal=pipeline.execution_journal,
            recovery_session_opener=lambda: None)
        _assert_blocked(final)

    def test_candidate_not_becomes_k_not_restored_no_branch_terminal(
            self, make_cycle, r7_helpers, corpus_main):
        """R5 partial ACK candidate: кандидат НЕ становится K; не
        попадает в restore; при невыбранном N-07(v) веточный терминальный
        исход НЕ выдаётся (RECOVERY_BLOCKED, существующая BLOCKED-
        семантика, досье §9.4)."""
        cycle = r7_helpers.build_confirmed_storage(
            make_cycle, corpus_main,
            extra_delta=corpus_main.phase_c_delta,
            single_generation=False)
        r7_helpers.drop_final_newline(cycle.root_path, "acks",
                                      "ack-000003.json")
        report = r7_helpers.run_r5(cycle)
        assert report.boundary_validated is True
        assert report.confirmed_generation == 2
        assert report.partial_ack_candidate is not None
        assert report.partial_ack_candidate.generation == 3
        composition = r7_helpers.build_composition(corpus_main)
        captured = {"engine": None}
        real_factory = composition.engine_factory

        def factory(journal):
            engine = real_factory(journal)
            captured["engine"] = engine
            return engine

        composition.engine_factory = factory
        replay = r7_helpers.run_r6_replay(report, corpus_main,
                                          composition=composition)
        assert replay.replay_validated is True
        assert replay.confirmed_generation == 2
        restored_ej = composition.execution_journal.all_records()
        assert len(restored_ej) == \
            len(corpus_main.boundary_records.ej) + 1  # + recovery_ack
        counter = []

        def refusing_opener():
            counter.append(1)
            _raise_refusal()

        final = run_crosslayer(
            report, replay, engine=captured["engine"],
            vpm=composition.vpm, ledger=composition.ledger,
            execution_journal=composition.execution_journal,
            recovery_session_opener=refusing_opener)
        _assert_blocked(final, expected_code="H76-B-31N",
                        expected_fragment="требует решения владельца")
        assert final.confirmed_generation == 2
        assert final.next_generation is None
        assert final.partial_ack_candidate_generation == 3
        assert counter == []  # сессия не запускалась на пути кандидата

    def test_call_contract_violations_valueerror(self, pipeline_factory,
                                                 corpus_main):
        """Нарушение контракта вызова → ValueError (прецедент
        run_replay); никакой BLOCKED-семантики для дефектов вызова."""
        pipeline = pipeline_factory(corpus_main)
        with pytest.raises(ValueError):
            run_crosslayer(None, pipeline.replay, engine=pipeline.engine,
                           vpm=pipeline.vpm, ledger=pipeline.ledger,
                           execution_journal=pipeline.execution_journal,
                           recovery_session_opener=lambda: None)
        with pytest.raises(ValueError):
            run_crosslayer(object(), pipeline.replay,
                           engine=pipeline.engine, vpm=pipeline.vpm,
                           ledger=pipeline.ledger,
                           execution_journal=pipeline.execution_journal,
                           recovery_session_opener=lambda: None)
        with pytest.raises(ValueError):
            run_crosslayer(pipeline.report, object(),
                           engine=pipeline.engine, vpm=pipeline.vpm,
                           ledger=pipeline.ledger,
                           execution_journal=pipeline.execution_journal,
                           recovery_session_opener=lambda: None)
        with pytest.raises(ValueError):
            run_crosslayer(pipeline.report, pipeline.replay,
                           engine=None, vpm=pipeline.vpm,
                           ledger=pipeline.ledger,
                           execution_journal=pipeline.execution_journal,
                           recovery_session_opener=lambda: None)
        with pytest.raises(ValueError):
            run_crosslayer(pipeline.report, pipeline.replay,
                           engine=pipeline.engine, vpm=pipeline.vpm,
                           ledger=pipeline.ledger,
                           execution_journal=pipeline.execution_journal,
                           recovery_session_opener=None)


@MARKER
class TestCEJPJReconciliation:
    """C. EJ ↔ PJ двусторонняя сверка (Stage 0 §8.1/§8.2/§8.3; L-1:
    сверка ЯКОРНАЯ)."""

    def test_correct_pair_green(self, pipeline_factory, r7_runner,
                                corpus_main):
        pipeline = pipeline_factory(corpus_main)
        final = r7_runner(pipeline)
        _assert_complete(final)
        pairs = final.n6_evidence.fill_pairs
        assert len(pairs) == 1
        pair = pairs[0]
        assert pair.status == "CLOSED_APPLIED"
        assert pair.transition_kind == "OPENED"
        assert pair.ej_order_record_index is not None
        assert pair.ej_fill_created_record_index is not None
        assert pair.ej_fill_applied_record_index is not None

    def test_orphan_ej_blocked(self, pipeline_factory, r7_runner,
                               corpus_main, r7_helpers):
        pipeline = pipeline_factory(r7_helpers.variant_orphan_ej(
            corpus_main))
        final = r7_runner(pipeline)
        _assert_blocked(final, expected_code="H76-B-22",
                        expected_fragment="не найден")
        assert all(pair.status != "CLOSED_APPLIED"
                   for pair in final.n6_evidence.fill_pairs)

    def test_orphan_pj_blocked(self, pipeline_factory, r7_runner,
                               corpus_main, r7_helpers):
        pipeline = pipeline_factory(r7_helpers.variant_orphan_pj(
            corpus_main))
        final = r7_runner(pipeline)
        _assert_blocked(final, expected_code="H76-B-21",
                        expected_fragment="fill_created")

    def test_conflicting_pair_blocked(self, pipeline_factory, r7_runner,
                                      corpus_main, r7_helpers):
        pipeline = pipeline_factory(r7_helpers.variant_conflicting_pair(
            corpus_main))
        final = r7_runner(pipeline)
        _assert_blocked(final, expected_code="H76-B-21",
                        expected_fragment="transition_binding")

    def test_duplicate_blocked(self, pipeline_factory, r7_runner,
                               corpus_main, r7_helpers):
        pipeline = pipeline_factory(r7_helpers.variant_duplicate_applied(
            corpus_main))
        final = r7_runner(pipeline)
        _assert_blocked(final, expected_code="H76-B-21",
                        expected_fragment="fill_applied")

    def test_wrong_identifier_blocked(self, pipeline_factory, r7_runner,
                                      corpus_main, r7_helpers):
        pipeline = pipeline_factory(r7_helpers.variant_wrong_identifier(
            corpus_main))
        final = r7_runner(pipeline)
        _assert_blocked(final, expected_code="H76-B-21",
                        expected_fragment="order_created")

    def test_unprovable_link_blocked(self, pipeline_factory, r7_runner,
                                     corpus_main, r7_helpers):
        pipeline = pipeline_factory(r7_helpers.variant_unprovable_link(
            corpus_main))
        final = r7_runner(pipeline)
        _assert_blocked(final, expected_code="H76-B-21",
                        expected_fragment="'event_id'")

    def test_boundary_violation_candidate_not_consumed(
            self, make_cycle, r7_helpers, corpus_main):
        """Нарушение границы K: пары строятся ТОЛЬКО по подтверждённой
        границе; записи кандидата не потребляются (K не двигается)."""
        cycle = r7_helpers.build_confirmed_storage(
            make_cycle, corpus_main,
            extra_delta=corpus_main.phase_c_delta,
            single_generation=False)
        r7_helpers.drop_final_newline(cycle.root_path, "acks",
                                      "ack-000003.json")
        report = r7_helpers.run_r5(cycle)
        composition = r7_helpers.build_composition(corpus_main)
        captured = {"engine": None}
        real_factory = composition.engine_factory

        def factory(journal):
            engine = real_factory(journal)
            captured["engine"] = engine
            return engine

        composition.engine_factory = factory
        replay = r7_helpers.run_r6_replay(report, corpus_main,
                                          composition=composition)
        final = run_crosslayer(
            report, replay, engine=captured["engine"],
            vpm=composition.vpm, ledger=composition.ledger,
            execution_journal=composition.execution_journal,
            recovery_session_opener=lambda: None)
        _assert_blocked(final, expected_code="H76-B-31N")
        assert len(final.n6_evidence.fill_pairs) == 1
        assert final.confirmed_generation == 2


@MARKER
class TestDFillPairs:
    """D. Fill-пары по строкам Stage 0 §8.1/§8.2 (документ 6 §R7
    negative: каждое нарушение-строка представлено тестом)."""

    def test_correct_pair_table_row(self, pipeline_factory, r7_runner,
                                    corpus_main):
        final = r7_runner(pipeline_factory(corpus_main))
        assert final.outcome == RecoveryOutcome.RECOVERY_COMPLETE
        assert final.n6_evidence.fill_pairs[0].status == "CLOSED_APPLIED"

    def test_missing_side_blocked(self, pipeline_factory, r7_runner,
                                  corpus_main, r7_helpers):
        """missing side (§8.1: fill_created по order-lineage)."""
        final = r7_runner(pipeline_factory(r7_helpers.variant_orphan_pj(
            corpus_main)))
        _assert_blocked(final, expected_code="H76-B-21")

    def test_duplicate_row_blocked(self, pipeline_factory, r7_runner,
                                   corpus_main, r7_helpers):
        final = r7_runner(pipeline_factory(
            r7_helpers.variant_duplicate_applied(corpus_main)))
        _assert_blocked(final, expected_code="H76-B-21")

    def test_conflicting_identity_row_blocked(self, pipeline_factory,
                                              r7_runner, corpus_main,
                                              r7_helpers):
        final = r7_runner(pipeline_factory(
            r7_helpers.variant_conflicting_pair(corpus_main)))
        _assert_blocked(final)

    def test_invalid_sequence_blocked_upstream_at_r6(
            self, pipeline_factory, corpus_main, r7_helpers):
        """invalid sequence: fill_applied раньше fill_created —
        закрытый автомат ED-3; отказ движка на шаге R6-6 (каскад
        fail-closed; R7 не стартует)."""
        pipeline = pipeline_factory(r7_helpers.variant_invalid_sequence(
            corpus_main))
        assert pipeline.replay.replay_validated is False
        final = run_crosslayer(
            pipeline.report, pipeline.replay, engine=pipeline.engine,
            vpm=pipeline.vpm, ledger=pipeline.ledger,
            execution_journal=pipeline.execution_journal,
            recovery_session_opener=lambda: None)
        _assert_blocked(final)
        assert any("ReplayResult" in error.error_type
                   for error in final.errors)

    def test_kind_outside_opened_closed_blocked(self, pipeline_factory,
                                                r7_runner,
                                                corpus_open_reset,
                                                r7_helpers):
        """fill_applied → переход kind=RESET_CLEARING (§8.2: kind ∈
        {OPENED, CLOSED}) — недопустимая последовательность классов."""
        final = r7_runner(pipeline_factory(
            r7_helpers.variant_kind_violation(corpus_open_reset)))
        _assert_blocked(final, expected_fragment="вне {OPENED, CLOSED}")

    def test_beyond_boundary_evidence_not_consumed(
            self, make_cycle, r7_helpers, corpus_main):
        """beyond-boundary evidence: артефакты кандидата не попадают ни
        в restore, ни в пары (потребление строго в границе K)."""
        cycle = r7_helpers.build_confirmed_storage(
            make_cycle, corpus_main,
            extra_delta=corpus_main.phase_c_delta,
            single_generation=False)
        r7_helpers.drop_final_newline(cycle.root_path, "acks",
                                      "ack-000003.json")
        report = r7_helpers.run_r5(cycle)
        composition = r7_helpers.build_composition(corpus_main)
        captured = {"engine": None}
        real_factory = composition.engine_factory

        def factory(journal):
            engine = real_factory(journal)
            captured["engine"] = engine
            return engine

        composition.engine_factory = factory
        replay = r7_helpers.run_r6_replay(report, corpus_main,
                                          composition=composition)
        final = run_crosslayer(
            report, replay, engine=captured["engine"],
            vpm=composition.vpm, ledger=composition.ledger,
            execution_journal=composition.execution_journal,
            recovery_session_opener=lambda: None)
        assert final.outcome == RecoveryOutcome.RECOVERY_BLOCKED
        assert final.confirmed_generation == 2
        assert len(final.n6_evidence.fill_pairs) == 1


@MARKER
class TestEResetMatrix:
    """E. RESET-матрица R1–R7 — каждая строка отдельным тестом
    (Stage 0 §9; документ 6 §R7 negative; никакой RESET не выполняется,
    ни один журнал не изменяется R7)."""

    def test_row_r1_legal(self, pipeline_factory, r7_runner,
                          corpus_reset, r7_helpers):
        """R1 (легально): observation position_cleared=false, без
        RESET_CLEARING и без reset_cancelled → COMPLETE."""
        corpus = r7_helpers.variant_ej_reset_cancelled_removed(corpus_reset)
        final = r7_runner(pipeline_factory(corpus))
        _assert_complete(final)
        cells = final.reset_classifications
        assert any(cell.matrix_row == "R1" and
                   cell.outcome == "RECOVERY_COMPLETE" and
                   cell.position_cleared is False for cell in cells)

    def test_row_r1_illegal_position_cleared_true(self, pipeline_factory,
                                                  r7_runner,
                                                  corpus_open_reset,
                                                  r7_helpers):
        """R1 (BLOCKED): observation position_cleared=true без
        RESET_CLEARING — fabricate ЗАПРЕЩЁН (Stage 0 §9 R1)."""
        corpus = r7_helpers.variant_open_reset_without_summary(
            corpus_open_reset)
        final = r7_runner(pipeline_factory(corpus))
        _assert_blocked(final, expected_code="H76-B-21")
        assert any(cell.matrix_row == "R1" and
                   cell.outcome == "RECOVERY_BLOCKED"
                   for cell in final.reset_classifications)

    def test_row_r2_blocked(self, pipeline_factory, r7_runner,
                            corpus_open_reset, r7_helpers):
        """R2: RESET_CLEARING сохранён, EJ reset_cancelled отсутствует
        → BLOCKED (единый CP-снимок делает набор совместным; 13-г)."""
        corpus = r7_helpers.variant_ej_reset_cancelled_removed_open(
            corpus_open_reset)
        final = r7_runner(pipeline_factory(corpus))
        _assert_blocked(final, expected_code="H76-B-21")
        assert any(cell.matrix_row == "R2" and
                   cell.outcome == "RECOVERY_BLOCKED"
                   for cell in final.reset_classifications)

    def test_row_r3_legal(self, pipeline_factory, r7_runner,
                          corpus_reset):
        """R3 (легально): reset_cancelled + observation
        position_cleared=false, RESET_CLEARING отсутствует легально."""
        final = r7_runner(pipeline_factory(corpus_reset))
        _assert_complete(final)
        cells = final.reset_classifications
        assert any(cell.matrix_row == "R3" and
                   cell.outcome == "RECOVERY_COMPLETE" and
                   cell.position_cleared is False for cell in cells)

    def test_row_r3_illegal_position_cleared_true(self, pipeline_factory,
                                                  r7_runner,
                                                  corpus_open_reset,
                                                  r7_helpers):
        """R3 (BLOCKED, сценарий 13-в): reset_cancelled сохранён,
        PJ RESET_CLEARING отсутствует при position_cleared=true."""
        corpus = r7_helpers.variant_pj_clearing_removed(corpus_open_reset)
        final = r7_runner(pipeline_factory(corpus))
        _assert_blocked(final, expected_code="H76-B-21")
        assert any(cell.matrix_row in ("R1", "R3") and
                   cell.outcome == "RECOVERY_BLOCKED"
                   for cell in final.reset_classifications)

    def test_row_r4_complete(self, pipeline_factory, r7_runner,
                             corpus_open_reset):
        """R4: полный RESET-набор (observation position_cleared=true +
        RESET_CLEARING + reset_cancelled; якоря согласованы;
        неретроактивность applied=None, confirmed=OPEN) → COMPLETE."""
        final = r7_runner(pipeline_factory(corpus_open_reset))
        _assert_complete(final)
        cells = final.reset_classifications
        assert any(cell.matrix_row == "R4" and
                   cell.outcome == "RECOVERY_COMPLETE" and
                   cell.position_cleared is True for cell in cells)

    def test_row_r5_unprovable_blocked(self, pipeline_factory, r7_runner,
                                       corpus_open_reset, r7_helpers):
        """R5 (непоказуемая комбинация): RESET-записи без
        position_reset_observation → BLOCKED; ничего не придумывается."""
        corpus = r7_helpers.variant_pj_observation_removed(
            corpus_open_reset)
        final = r7_runner(pipeline_factory(corpus))
        _assert_blocked(final, expected_code="H76-B-21")
        assert any(cell.matrix_row == "R5" and
                   cell.outcome == "RECOVERY_BLOCKED"
                   for cell in final.reset_classifications)

    def test_row_r6_adjacency_legal(self, pipeline_factory, r7_runner,
                                    corpus_reset, r7_helpers):
        """R6 (легально): повторный RESET в новой эпохе — adjacency
        epoch_after = текущая + 1."""
        corpus = r7_helpers.variant_pj_second_observation(
            corpus_reset, epoch=3, anchor=5, name="r6_legal")
        final = r7_runner(pipeline_factory(corpus))
        _assert_complete(final)
        assert any(cell.matrix_row == "R6" and
                   cell.outcome == "RECOVERY_COMPLETE"
                   for cell in final.reset_classifications)

    def test_row_r6_conflicting_reset_blocked(self, pipeline_factory,
                                              r7_runner, corpus_reset,
                                              r7_helpers):
        """R6 (CONFLICTING_RESET): две observation одной эпохи с разными
        якорями → BLOCKED (F-11/R13)."""
        corpus = r7_helpers.variant_pj_second_observation(
            corpus_reset, epoch=2, anchor=5, name="r6_conflict")
        final = r7_runner(pipeline_factory(corpus))
        _assert_blocked(final, expected_code="H76-B-21",
                        expected_fragment="CONFLICTING_RESET")
        assert any(cell.matrix_row == "R6" and
                   cell.outcome == "RECOVERY_BLOCKED"
                   for cell in final.reset_classifications)

    def test_row_r6_adjacency_violation_blocked(self, pipeline_factory,
                                                r7_runner, corpus_reset,
                                                r7_helpers):
        """R6 (adjacency нарушена): эпохи наблюдений не образуют +1 →
        BLOCKED."""
        corpus = r7_helpers.variant_pj_second_observation(
            corpus_reset, epoch=5, anchor=7, name="r6_gap")
        final = r7_runner(pipeline_factory(corpus))
        _assert_blocked(final, expected_code="H76-B-21",
                        expected_fragment="adjacency")

    def test_row_r7_idempotent_reread(self, pipeline_factory, r7_runner,
                                      corpus_reset, r7_helpers):
        """R7 (повторное чтение восстановленного RESET — идемпотентно):
        наблюдение той же эпохи/якоря (DC-2(б) no-op-форма) → COMPLETE."""
        corpus = r7_helpers.variant_pj_second_observation(
            corpus_reset, epoch=2, anchor=4, name="r7_noop")
        final = r7_runner(pipeline_factory(corpus))
        _assert_complete(final)
        cells = final.reset_classifications
        assert any(cell.matrix_row == "R7" and
                   cell.outcome == "RECOVERY_COMPLETE"
                   for cell in cells) or any(
            cell.matrix_row in ("R1", "R3") and
            cell.outcome == "RECOVERY_COMPLETE" for cell in cells)

    def test_row_r7_same_bytes_same_verdict(self, make_cycle, r7_helpers,
                                            corpus_reset):
        """R7/машина §5 п.1: повторный запуск на тех же байтах → тот же
        вердикт (детерминированность полного пути)."""
        first = r7_helpers.run_r5_r6(make_cycle, corpus_reset)
        verdict_1 = r7_helpers.run_r7(first)
        second = r7_helpers.run_r5_r6(make_cycle, corpus_reset)
        verdict_2 = r7_helpers.run_r7(second)
        assert verdict_1.outcome == verdict_2.outcome
        assert verdict_1.confirmed_generation == \
            verdict_2.confirmed_generation
        assert verdict_1.next_generation == verdict_2.next_generation
        assert [cell.matrix_row for cell in
                verdict_1.reset_classifications] == \
            [cell.matrix_row for cell in
             verdict_2.reset_classifications]


@MARKER
class TestFAuditJournal:
    """F. AJ — verify_chain, дедупликация, отсутствие реконструкции
    (H76-C-7; L-21; документ 5 §7 п.4)."""

    def test_verify_chain_verified_green(self, pipeline_factory,
                                         r7_runner, corpus_main):
        pipeline = pipeline_factory(corpus_main)
        assert pipeline.replay.verify_chain_status == "VERIFIED"
        final = r7_runner(pipeline)
        _assert_complete(final)

    def test_broken_chain_blocked_at_r6(self, pipeline_factory,
                                        corpus_main, r7_helpers):
        pipeline = pipeline_factory(r7_helpers.variant_aj_broken_chain(
            corpus_main))
        assert pipeline.replay.replay_validated is False
        final = run_crosslayer(
            pipeline.report, pipeline.replay, engine=pipeline.engine,
            vpm=pipeline.vpm, ledger=pipeline.ledger,
            execution_journal=pipeline.execution_journal,
            recovery_session_opener=lambda: None)
        _assert_blocked(final)

    def test_duplicate_audit_operation_blocked(self, pipeline_factory,
                                               corpus_main, r7_helpers):
        """Дедупликация AJ: повтор EXECUTION chain-записи (тот же source
        record_sha256; audit-протокол пересобран публичным конструктором
        AuditRecord) — дедуп-реестр H7.4 отклоняет повтор (R6-гейт)."""
        pipeline = pipeline_factory(
            r7_helpers.variant_aj_duplicate_audit_operation(corpus_main))
        assert pipeline.replay.replay_validated is False or \
            pipeline.replay.verify_chain_status != "VERIFIED"
        final = run_crosslayer(
            pipeline.report, pipeline.replay, engine=pipeline.engine,
            vpm=pipeline.vpm, ledger=pipeline.ledger,
            execution_journal=pipeline.execution_journal,
            recovery_session_opener=lambda: None)
        _assert_blocked(final)

    def test_aj_not_reconstructed_from_ej_catchup_is_glue(
            self, pipeline_factory, r7_runner, corpus_main, r7_helpers):
        """L-21/документ 5 §7 п.4: недокрытый AJ НЕ реконструируется
        из EJ — легальная догонка выполняется ТОЛЬКО публичным glue
        deliver() (re-delivery); никаких приватных записей."""
        pipeline = pipeline_factory(r7_helpers.variant_aj_truncated(
            corpus_main))
        before_chain = pipeline.ledger.journal.count()
        final = r7_runner(pipeline)
        _assert_complete(final)
        deliver = final.n6_evidence.deliver
        assert deliver.reconcile_status == "RECONCILED"
        assert deliver.delivered_records > 0  # догонка задокументирована
        assert pipeline.ledger.journal.count() > before_chain
        assert final.n6_evidence.aj_coverage_le_ej is True

    def test_aj_extra_record_reconcile_blocked(self, pipeline_factory,
                                               r7_runner, corpus_main,
                                               r7_helpers):
        """AJ отражает больше EXECUTION-записей, чем существует в EJ →
        reconcile != RECONCILED → BLOCKED (H76-B-24)."""
        final = r7_runner(pipeline_factory(
            r7_helpers.variant_aj_extra_record(corpus_main)))
        _assert_blocked(final, expected_code="H76-B-24")

    def test_dedup_state_correct_after_deliver(self, pipeline_factory,
                                               r7_runner, corpus_main):
        """Корректное состояние дедупликации: observed_count(EXECUTION)
        == числу записей EJ; повторная доставка безопасна."""
        pipeline = pipeline_factory(corpus_main)
        final = r7_runner(pipeline)
        _assert_complete(final)
        ej_count = len(pipeline.execution_journal.all_records())
        assert final.n6_evidence.aj_observed_count == ej_count
        assert pipeline.ledger.observed_count("EXECUTION") == ej_count


@MARKER
class TestGDeliver:
    """G. glue deliver() (H76-C-6; машина §2.8: никаких авто-повторов)."""

    def test_reconciled_green(self, pipeline_factory, r7_runner,
                              corpus_main):
        final = r7_runner(pipeline_factory(corpus_main))
        assert final.n6_evidence.deliver.reconcile_status == "RECONCILED"

    def test_other_outcome_blocked(self, pipeline_factory, r7_runner,
                                   corpus_main, r7_helpers):
        final = r7_runner(pipeline_factory(
            r7_helpers.variant_aj_extra_record(corpus_main)))
        _assert_blocked(final, expected_code="H76-B-24")
        assert final.n6_evidence.deliver is None

    def test_repeat_deliver_after_failure_absent(self, make_cycle,
                                                 r7_helpers, corpus_main):
        """Повторный deliver после отказа ОТСУТСТВУЕТ: на отказном пути
        отчёт не содержит второго deliver-доказательства, последующие
        гейты не исполнялись, сессия не стартовала (машина §2.8)."""
        pipeline = r7_helpers.run_r5_r6(
            make_cycle, r7_helpers.variant_aj_extra_record(corpus_main))
        final = r7_helpers.run_r7(pipeline)
        assert final.outcome == RecoveryOutcome.RECOVERY_BLOCKED
        assert final.n6_evidence.deliver is None
        assert final.recovery_session.started is False


@MARKER
class TestHRecoverySession:
    """H. RecoverySession КАК ЕСТЬ (Stage 0 §10/§11 п.6; документ 4 §7;
    машина §2.8; ED-29/30/31 без изменений)."""

    def test_zero_calls_when_empty(self, pipeline_factory, r7_runner,
                                   corpus_main):
        counter = []
        final = r7_runner(pipeline_factory(corpus_main),
                          opener_counter=counter)
        assert counter == []
        assert final.recovery_session.call_count == 0

    def test_exactly_one_call_when_nonempty(self, pipeline_factory,
                                            r7_runner, corpus_k1):
        counter = []
        final = r7_runner(pipeline_factory(corpus_k1),
                          opener_counter=counter)
        assert counter == [1]
        assert final.recovery_session.call_count == 1

    def test_outcome1_applied_documented(self, pipeline_factory,
                                         r7_runner, corpus_k1):
        final = r7_runner(pipeline_factory(corpus_k1))
        _assert_complete(final)
        session = final.recovery_session
        assert session.session_result == "SESSION_PASSED"
        outcome = session.outcomes[0]
        assert outcome["kind"] == "fill_applied"
        assert outcome["classification"] == "E3"
        statuses = [pair.status for pair in final.n6_evidence.fill_pairs]
        assert "CLOSED_APPLIED" in statuses

    def test_outcome2_voided_documented(self, pipeline_factory, r7_runner,
                                        corpus_k1_no_apply):
        """Исход E1 (доказанное отсутствие PJ-перехода и реестров при
        верифицированной continuity — zero candidates) → Outcome 2
        VOIDED."""
        pipeline = pipeline_factory(corpus_k1_no_apply)
        assert len(pipeline.engine.incomplete_fills()) == 1
        final = r7_runner(pipeline)
        _assert_complete(final)
        session = final.recovery_session
        assert session.session_result == "SESSION_PASSED"
        outcome = session.outcomes[0]
        assert outcome["kind"] == "fill_voided"
        assert outcome["classification"] == "E1"

    def test_outcome3_blocked_rid_honest_not_gate_failure(
            self, pipeline_factory, r7_runner, corpus_open_reset,
            r7_helpers):
        """Outcome 3 (честный исход): execution_blocked-запись rid при
        СОГЛАСОВАННЫХ reset-window свидетельствах — rid остаётся
        заблокированным, НЕ провал гейта (Stage 0 §11 п.6); фиксируется
        в отчёте."""
        corpus = r7_helpers.variant_append_execution_blocked(
            corpus_open_reset, name="e4_consistent")
        final = r7_runner(pipeline_factory(corpus))
        _assert_complete(final)
        assert corpus.rid in final.n6_evidence.execution_blocked_rids

    def test_inconsistent_e4_evidence_blocked(self, pipeline_factory,
                                              r7_runner, corpus_main,
                                              r7_helpers):
        """Несогласованные E4-свидетельства (нет PJ reset-window записей)
        → BLOCKED (таблица §8.2 execution_blocked → E6)."""
        corpus = r7_helpers.variant_append_execution_blocked(
            corpus_main, name="e4_inconsistent")
        final = r7_runner(pipeline_factory(corpus))
        _assert_blocked(final, expected_code="H76-B-21",
                        expected_fragment="E4")

    def test_session_failure_blocked_no_retry(self, pipeline_factory,
                                              corpus_k1,
                                              failing_session_opener):
        """Отказ сессии → BLOCKED (H76-B-27); повторный вызов запрещён:
        счётчик открытий == РОВНО 1."""
        pipeline = pipeline_factory(corpus_k1)
        counter = []
        opener = failing_session_opener(counter)
        final = run_crosslayer(
            pipeline.report, pipeline.replay, engine=pipeline.engine,
            vpm=pipeline.vpm, ledger=pipeline.ledger,
            execution_journal=pipeline.execution_journal,
            recovery_session_opener=opener)
        _assert_blocked(final, expected_code="H76-B-27")
        assert counter == [1]
        assert final.recovery_session.started is True
        assert final.recovery_session.call_count == 1

    def test_session_not_persisted(self, pipeline_factory, r7_runner,
                                   corpus_k1, tree_of):
        """Сессия не персистируется: никаких session journal/checkpoints/
        resume tokens — дерево хранилища байт-в-байт после сессии."""
        pipeline = pipeline_factory(corpus_k1)
        before = tree_of(pipeline.cycle.root_path)
        final = r7_runner(pipeline)
        _assert_complete(final)
        assert tree_of(pipeline.cycle.root_path) == before

    def test_session_repeatable_deterministic(self, make_cycle, r7_helpers,
                                              corpus_k1):
        """Повторная валидация детерминирована (машина §5): те же
        сегменты → тот же исход сессии."""
        first = r7_helpers.run_r5_r6(make_cycle, corpus_k1)
        report_1 = r7_helpers.run_r7(first)
        second = r7_helpers.run_r5_r6(make_cycle, corpus_k1)
        report_2 = r7_helpers.run_r7(second)
        assert report_1.outcome == report_2.outcome
        assert report_1.recovery_session.session_result == \
            report_2.recovery_session.session_result
        assert report_1.recovery_session.documented_fills == \
            report_2.recovery_session.documented_fills


@MARKER
class TestIN7Acceptance:
    """I. N7 FINAL ACCEPTANCE (Stage 0 §11 п.1–9; документ 5 §3 Шаг 6)."""

    def test_all_conditions_pass_complete(self, pipeline_factory,
                                          r7_runner, corpus_main):
        final = r7_runner(pipeline_factory(corpus_main))
        _assert_complete(final)
        assert all(condition.status == "PASS"
                   for condition in final.acceptance_conditions
                   if condition.number != 5)

    def test_single_condition_violation_blocks(self, pipeline_factory,
                                               r7_runner, corpus_main,
                                               r7_helpers):
        """Отдельное нарушение (двусторонняя сверка — условие §11 п.4)
        → BLOCKED; ничего не додумывается; приёмка не достигнута."""
        final = r7_runner(pipeline_factory(
            r7_helpers.variant_unprovable_link(corpus_main)))
        _assert_blocked(final)
        assert final.acceptance_conditions == ()

    def test_incomplete_evidence_blocked(self, pipeline_factory,
                                         corpus_main):
        pipeline = pipeline_factory(corpus_main)
        final = run_crosslayer(
            pipeline.report, None, engine=pipeline.engine,
            vpm=pipeline.vpm, ledger=pipeline.ledger,
            execution_journal=pipeline.execution_journal,
            recovery_session_opener=lambda: None)
        _assert_blocked(final)

    def test_resume_always_blocked_both_outcomes(
            self, pipeline_factory, r7_runner, corpus_main, r7_helpers):
        """RESUME всегда отражает EPOCH_CONTINUATION_UNAVAILABLE
        (L-18; OD-H76-3; S-03) — и на COMPLETE, и на BLOCKED."""
        green = r7_runner(pipeline_factory(corpus_main))
        assert green.resume_status == "EPOCH_CONTINUATION_UNAVAILABLE"
        blocked = r7_runner(pipeline_factory(
            r7_helpers.variant_unprovable_link(corpus_main)))
        assert blocked.resume_status == "EPOCH_CONTINUATION_UNAVAILABLE"

    def test_flush_permission_distinct_from_outcome(
            self, pipeline_factory, r7_runner, corpus_main, r7_helpers):
        """flush permission не смешивается с recovery outcome:
        COMPLETE → разрешение владельцу; BLOCKED → запрещён; НИ при
        каком исходе никакого автоматического вызова FlushCoordinator."""
        green = r7_runner(pipeline_factory(corpus_main))
        assert green.outcome == RecoveryOutcome.RECOVERY_COMPLETE
        assert green.subsequent_flush_permitted is True
        blocked = r7_runner(pipeline_factory(
            r7_helpers.variant_unprovable_link(corpus_main)))
        assert blocked.outcome == RecoveryOutcome.RECOVERY_BLOCKED
        assert blocked.subsequent_flush_permitted is False


@MARKER
class TestJReadOnlySecurity:
    """J. Read-only / security (Stage 0 §12; план §4.4/§5.2; L-17)."""

    def test_zero_disk_writes_green_and_session_paths(
            self, pipeline_factory, r7_runner, corpus_main, corpus_k1,
            tree_of):
        """Ноль записей в storage tree на зелёном пути и на пути
        сессии; ноль создания файлов."""
        pipeline = pipeline_factory(corpus_main)
        before = tree_of(pipeline.cycle.root_path)
        r7_runner(pipeline)
        assert tree_of(pipeline.cycle.root_path) == before

        pipeline_k1 = pipeline_factory(corpus_k1)
        before_k1 = tree_of(pipeline_k1.cycle.root_path)
        r7_runner(pipeline_k1)
        assert tree_of(pipeline_k1.cycle.root_path) == before_k1

    def test_zero_disk_writes_blocked_paths(self, pipeline_factory,
                                            r7_runner, corpus_main,
                                            r7_helpers, tree_of):
        pipeline = pipeline_factory(r7_helpers.variant_unprovable_link(
            corpus_main))
        before = tree_of(pipeline.cycle.root_path)
        r7_runner(pipeline)
        assert tree_of(pipeline.cycle.root_path) == before

    def test_no_public_surface_changes(self):
        """Отсутствие новых публичных кодов/enum/states: публичная
        поверхность recovery-пакета не расширяется (recovery/__init__.py
        не изменён — SHA-контроль поставки); RecoveryOutcome остаётся
        РОВНО двухзначным закрытым enum."""
        import durable_persistence.recovery as recovery_package
        exported = set(recovery_package.__all__)
        assert "FinalRecoveryReport" not in exported
        assert "run_crosslayer" not in exported
        assert [member.name for member in
                recovery_package.RecoveryOutcome] == \
            ["RECOVERY_COMPLETE", "RECOVERY_BLOCKED"]

    def test_no_execution_activation(self, pipeline_factory, r7_runner,
                                     corpus_main):
        """Отсутствие автоматической активации исполнения (L-17;
        машина §2.9): execution_enabled конфигурации не изменяется R7;
        никаких новых ордеров/отмен."""
        pipeline = pipeline_factory(corpus_main)
        engine_before = pipeline.engine.snapshot()
        final = r7_runner(pipeline)
        engine_after = pipeline.engine.snapshot()
        assert engine_before.execution_enabled == \
            engine_after.execution_enabled
        assert engine_before.order_count == engine_after.order_count
        assert engine_before.fill_count == engine_after.fill_count
        _assert_complete(final)

    def test_no_new_files_anywhere_in_root(self, pipeline_factory,
                                           r7_runner, corpus_k1, tree_of):
        pipeline = pipeline_factory(corpus_k1)
        before = tree_of(pipeline.cycle.root_path)
        r7_runner(pipeline)
        after = tree_of(pipeline.cycle.root_path)
        assert set(after) == set(before)
        assert after == before
