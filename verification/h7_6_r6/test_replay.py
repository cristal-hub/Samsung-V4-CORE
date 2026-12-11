# verification/h7_6_r6/test_replay.py
# SAMSUNG V4 CORE — H7.6 — R6 — N5 REPLAY (драйвер durable_persistence/
# recovery/replay.py) — обязательные случаи (план R6/R7 §10.1; документ 6
# §R6; документ 2 §7/§8; Stage 0 §5–§7; ТЗ R6 §8/§13).
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Инструментация: обёртки над ПУБЛИЧНЫМИ методами переданных объектов
# (порядок restore PJ→EJ→AJ; порядок recover engine→vpm→ledger) —
# только тест-уровень, production не изменяется.

import dataclasses
import os
import sys
from types import SimpleNamespace

import pytest

from durable_persistence.recovery import (
    INITIALIZE_NEW,
    RECOVER_EXISTING,
    RecoveryOutcome,
    run_recovery,
)
from durable_persistence.recovery.replay import run_replay

MARKER = pytest.mark.h7_6_r6

STATE_JOURNAL = "JOURNAL_RECONSTRUCTION"
STATE_POSITION = "POSITION_RECONSTRUCTION"
STATE_AUDIT = "AUDIT_RECONSTRUCTION"


class _RecoverSpy:
    """Обёртка публичного recover() объекта (порядок вызовов; вызов
    реального метода не подменяется)."""

    def __init__(self, target, name, order):
        self._target = target
        self._name = name
        self._order = order

    def __call__(self, *args, **kwargs):
        self._order.append(self._name)
        return self._target(*args, **kwargs)


def _instrument_restore_order(composition, order):
    """Обёртки публичных restore_records трёх журналов (порядок
    PJ→EJ→AJ; реальные методы вызываются)."""
    for key, journal in (("pj", composition.vpm.journal),
                         ("ej", composition.execution_journal),
                         ("aj", composition.ledger.journal)):
        original = journal.restore_records

        def make_spy(name, real):
            def spy(records, **kwargs):
                order.append(name)
                return real(records, **kwargs)
            return spy

        journal.restore_records = make_spy(key, original)


def _expect_green(result, corpus):
    assert result.replay_validated is True
    assert result.outcome is None
    assert result.confirmed_generation is not None
    assert result.errors == ()
    assert result.vpm_recover_calls == 1
    assert result.verify_chain_status == "VERIFIED"
    assert result.states_executed == (STATE_JOURNAL, STATE_POSITION,
                                      STATE_AUDIT)
    assert result.states_pending == ("CROSS_LAYER_VERIFICATION",
                                     "RECOVERY_COMPLETE")
    assert result.slot_registrations == tuple(
        sorted(corpus.slot_identities))
    for key in ("pj", "ej", "aj"):
        evidence = result.journals[key]
        assert evidence.restored_records == \
            len(getattr(corpus.boundary_records, key))
        assert evidence.continuity_verified is True
        assert evidence.digest_recompute_match is True
        assert evidence.segment_anchor_match is True
        assert evidence.journal_digest


@MARKER
class TestReplayValidPath:
    def test_full_replay_green(self, build_storage, r5_runner,
                               replay_runner, corpus_main):
        """Валидный R5 input → полный N5: три журнала восстановлены до
        границы K; continuity/digest зелёные; engine/vpm/ledger
        RECOVERED; verify_chain == VERIFIED; run_spec-якорь сверен по
        chain; vpm_recover_calls == 1 (H76-C-10)."""
        cycle = build_storage(corpus_main)
        report = r5_runner(cycle)
        assert report.boundary_validated is True
        result = replay_runner(report, corpus_main)
        _expect_green(result, corpus_main)
        assert result.engine_recovery_status == "RECOVERED"
        assert result.vpm_recovery_status == "RECOVERED"
        assert result.ledger_recovery_status == "RECOVERED"
        assert result.run_spec_anchor_check == \
            "VERIFIED_BY_CHAIN_RECORDS"
        assert result.last_audit_sha256 is not None

    def test_restore_order_pj_ej_aj_and_recover_order(
            self, build_storage, r5_runner, replay_runner,
            composition_factory, corpus_main):
        """Правильный порядок PJ → EJ → AJ (Stage 0 §2.5–2.7) и порядок
        recover() engine → vpm → ledger (инструментация публичных
        методов; никакой пересортировки)."""
        cycle = build_storage(corpus_main)
        report = r5_runner(cycle)
        composition = composition_factory(corpus_main)
        restore_order = []
        _instrument_restore_order(composition, restore_order)
        recover_order = []
        composition.ledger.recover = _RecoverSpy(
            composition.ledger.recover, "ledger", recover_order)
        composition.vpm.recover = _RecoverSpy(
            composition.vpm.recover, "vpm", recover_order)
        real_factory = composition.engine_factory

        def factory(journal):
            engine = real_factory(journal)
            engine.recover = _RecoverSpy(engine.recover, "engine",
                                         recover_order)
            return engine

        composition.engine_factory = factory
        result = replay_runner(report, corpus_main,
                               composition=composition)
        _expect_green(result, corpus_main)
        assert restore_order == ["pj", "ej", "aj"]
        assert recover_order == ["engine", "vpm", "ledger"]

    def test_ej_original_order_and_verbatim_restoration(
            self, build_storage, r5_runner, replay_runner,
            composition_factory, corpus_main):
        """EJ инжектируется СТРОГО в исходном порядке конкатенации
        поколений (Stage 0 §5 Correction B); записи verbatim;
        recovery_ack движка дописывается ПОСЛЕ восстановленных записей
        (Stage 0 §5 п.3); восстановленные PJ/AJ — verbatim границы +
        легитимные recovery-записи слоёв."""
        cycle = build_storage(corpus_main)
        report = r5_runner(cycle)
        composition = composition_factory(corpus_main)
        result = replay_runner(report, corpus_main,
                               composition=composition)
        _expect_green(result, corpus_main)
        restored_ej = list(composition.execution_journal.all_records())
        expected_ej = list(corpus_main.boundary_records.ej)
        assert len(restored_ej) == len(expected_ej) + 1  # + recovery_ack
        for position, record in enumerate(expected_ej):
            restored = restored_ej[position]
            assert restored["record_index"] == position
            assert restored["kind"] == record["kind"]
            assert restored["record_sha256"] == record["record_sha256"]
            assert restored["payload"] == record["payload"]
            assert restored["processing_timestamp"] == \
                record["processing_timestamp"]
        assert restored_ej[-1]["kind"] == "recovery_ack"
        restored_pj = list(composition.vpm.journal.all_records())
        for position, record in enumerate(
                corpus_main.boundary_records.pj):
            assert restored_pj[position]["record_sha256"] == \
                record["record_sha256"]
        restored_aj = list(composition.ledger.journal.all_records())
        for position, record in enumerate(
                corpus_main.boundary_records.aj):
            assert restored_aj[position]["record_sha256"] == \
                record["record_sha256"]

    def test_vpm_watermarks_restored_independently(
            self, build_storage, r5_runner, replay_runner,
            composition_factory, corpus_main):
        """ОБА водяных знака восстанавливаются НЕЗАВИСИМО (R11):
        confirmed и applied равны живому прогону корпуса ПО ОТДЕЛЬНОСТИ
        и не приравниваются друг к другу (в корпусе applied !=
        confirmed); reset_version_anchor восстановлен."""
        cycle = build_storage(corpus_main)
        report = r5_runner(cycle)
        composition = composition_factory(corpus_main)
        result = replay_runner(report, corpus_main,
                               composition=composition)
        _expect_green(result, corpus_main)
        rid = corpus_main.rid
        vpm = composition.vpm
        assert vpm.confirmed_watermark(rid) == corpus_main.live_confirmed
        assert vpm.applied_watermark(rid) == corpus_main.live_applied
        assert corpus_main.live_applied != corpus_main.live_confirmed
        assert vpm.reset_version_anchor(rid) == corpus_main.live_anchor

    def test_k1_crash_window_recovery(self, build_storage, r5_runner,
                                      replay_runner, composition_factory,
                                      corpus_k1):
        """Окно сбоя E2/K1: движок RECOVERED с РОВНО ОДНИМ незавершённым
        fill'ом (RecoverySession — обязанность R7; R6 только
        восстанавливает); VPM-переход восстановлен из PJ (позиционное
        состояние РОВНО из PJ, НЕ из EJ)."""
        cycle = build_storage(corpus_k1)
        report = r5_runner(cycle)
        composition = composition_factory(corpus_k1)
        captured = {}
        real_factory = composition.engine_factory

        def factory(journal):
            engine = real_factory(journal)
            captured["engine"] = engine
            return engine

        composition.engine_factory = factory
        result = replay_runner(report, corpus_k1,
                               composition=composition)
        _expect_green(result, corpus_k1)
        assert result.engine_recovery_status == "RECOVERED"
        engine_incomplete = captured["engine"].incomplete_fills()
        assert len(engine_incomplete) == \
            corpus_k1.expected_incomplete_fills == 1
        rid = corpus_k1.rid
        # ОБА водяных знака восстановлены из PJ независимо (R11):
        # значения равны живому прогону ПО ОТДЕЛЬНОСТИ; демонстрация
        # applied != confirmed — в корпусе main
        # (test_vpm_watermarks_restored_independently)
        assert composition.vpm.applied_watermark(rid) == \
            corpus_k1.live_applied
        assert composition.vpm.confirmed_watermark(rid) == \
            corpus_k1.live_confirmed

    def test_reset_replay_deterministic_no_new_records(
            self, build_storage, r5_runner, replay_runner,
            composition_factory, corpus_reset):
        """RESET replay: reset-наблюдение и якоря эпохи восстановлены
        детерминированно (Stage 0 §6 п.2); повторный RESET в replay не
        порождает новую запись и не мутирует состояние: после
        vpm.recover() в PJ — РОВНО восстановленные записи + легитимные
        position_recovery_completed; никаких новых reset/transition
        записей."""
        cycle = build_storage(corpus_reset)
        report = r5_runner(cycle)
        composition = composition_factory(corpus_reset)
        result = replay_runner(report, corpus_reset,
                               composition=composition)
        _expect_green(result, corpus_reset)
        rid = corpus_reset.rid
        vpm = composition.vpm
        assert vpm.reset_version_anchor(rid) == corpus_reset.live_anchor
        assert vpm.confirmed_watermark(rid) == \
            corpus_reset.live_confirmed
        assert vpm.applied_watermark(rid) == corpus_reset.live_applied
        kinds = [r["kind"] for r in vpm.journal.all_records()]
        expected = [r["kind"] for r in corpus_reset.boundary_records.pj]
        assert kinds == expected + ["position_recovery_completed"]
        reset_kinds = {"position_reset_observation", "transition"}
        assert [k for k in kinds if k in reset_kinds] == \
            [k for k in expected if k in reset_kinds]

    def test_repeated_replay_deterministic_same_storage(
            self, build_storage, r5_runner, replay_runner, corpus_main):
        """Детерминированность повторного replay (машина §5 п.1): два
        независимых запуска над ОДНИМ хранилищем со свежими
        композициями → байт-идентичные ReplayResult."""
        cycle = build_storage(corpus_main)
        report = r5_runner(cycle)
        first = replay_runner(report, corpus_main)
        second = replay_runner(report, corpus_main)
        assert dataclasses.asdict(first) == dataclasses.asdict(second)

    def test_crash_restart_from_zero(self, build_storage, r5_runner,
                                     replay_runner, composition_factory,
                                     corpus_main):
        """Краш/рестарт: прерванный recovery перезапускается С НУЛЯ на
        свежей композиции (машина §5 п.2); результат идентичен
        непрерывному проходу; никаких «продолжений с места отказа»."""
        cycle = build_storage(corpus_main)
        report = r5_runner(cycle)
        fresh = replay_runner(report, corpus_main)
        composition = composition_factory(corpus_main)
        restarted = replay_runner(report, corpus_main,
                                  composition=composition)
        assert dataclasses.asdict(fresh) == dataclasses.asdict(restarted)
        assert restarted.replay_validated is True

    def test_zero_disk_mutations_by_replay(self, build_storage,
                                           r5_runner, replay_runner,
                                           r6_helpers, corpus_main):
        """Read-only граница N5 (план §4.4): дерево-зона хранилища
        байт-идентична до и после run_replay (recovery_ack слоёв —
        in-memory; на диске ноль мутаций)."""
        cycle = build_storage(corpus_main)
        report = r5_runner(cycle)
        before = r6_helpers.tree_snapshot(cycle.root_path)
        result = replay_runner(report, corpus_main)
        after = r6_helpers.tree_snapshot(cycle.root_path)
        assert result.replay_validated is True
        assert before == after

    def test_empty_storage_k0_recovered_empty(self, make_cycle,
                                              r5_runner, replay_runner,
                                              composition_factory,
                                              corpus_main):
        """K=0 (подтверждённых ack нет; нулевая форма Q2): N5
        легитимен — три журнала восстановлены пустыми; слои в
        RECOVERED_EMPTY; run_spec-якорь честно фиксируется как
        непроверяемый по пустой истории."""
        cycle = make_cycle()
        report = r5_runner(cycle)
        assert report.boundary_validated is True
        assert report.confirmed_generation == 0
        composition = composition_factory(corpus_main)
        result = replay_runner(report, corpus_main,
                               composition=composition)
        assert result.replay_validated is True
        assert result.outcome is None
        assert result.confirmed_generation == 0
        assert result.engine_recovery_status == "RECOVERED_EMPTY"
        assert result.vpm_recovery_status == "RECOVERED_EMPTY"
        assert result.ledger_recovery_status == "RECOVERED_EMPTY"
        assert result.vpm_recover_calls == 1
        assert result.verify_chain_status == "VERIFIED"
        assert all(ev.restored_records == 0
                   for ev in result.journals.values())
        assert result.run_spec_anchor_check == \
            "NOT_APPLICABLE_EMPTY_JOURNAL"

    def test_partial_ack_candidate_documented_not_replayed(
            self, build_storage, r5_runner, replay_runner,
            composition_factory, r6_helpers, corpus_main):
        """Кандидат N-07(v) (окно W-β на ack поколения K+1): R5
        валидирует границу K=2 и документирует кандидата поколения 3;
        R6 восстанавливает ТОЛЬКО до K — записи поколения кандидата не
        читаются и не восстанавливаются; K не двигается (досье §3
        Q2/Q6; N-07(v) НЕ выбран — досье §9.4)."""
        cycle = build_storage(corpus_main,
                              extra_delta=corpus_main.phase_c_delta)
        r6_helpers.drop_final_newline(cycle.root_path, "acks",
                                      "ack-000003.json")
        report = r5_runner(cycle)
        assert report.boundary_validated is True
        assert report.confirmed_generation == 2
        assert report.partial_ack_candidate is not None
        assert report.partial_ack_candidate.generation == 3
        composition = composition_factory(corpus_main)
        result = replay_runner(report, corpus_main,
                               composition=composition)
        assert result.replay_validated is True
        assert result.confirmed_generation == 2
        assert result.partial_ack_candidate_generation == 3
        for key in ("pj", "ej", "aj"):
            assert result.journals[key].restored_records == \
                len(getattr(corpus_main.boundary_records, key))
        # записи поколения кандидата (фаза C) НЕ вошли в restore
        restored_pj = list(composition.vpm.journal.all_records())
        # восстановленные записи границы + легитимная
        # position_recovery_completed (одна на rid — Stage 0 §6 п.2)
        assert len(restored_pj) == \
            len(corpus_main.boundary_records.pj) + 1
        assert restored_pj[-1]["kind"] == "position_recovery_completed"
        restored_ej = list(composition.execution_journal.all_records())
        assert len(restored_ej) == \
            len(corpus_main.boundary_records.ej) + 1  # + recovery_ack
        assert any("кандидат" in warning.lower()
                   for warning in result.warnings)


@MARKER
class TestReplayNegative:
    def test_r5_blocked_report_refused_without_io(
            self, build_storage, r5_runner, replay_runner,
            composition_factory, r6_helpers, corpus_main):
        """R5 BLOCKED input → replay не начинается: ни один журнал не
        изменён, recover() слоёв не вызываются, BLOCKED-результат с
        полным инвентарём (документ 4 §7)."""
        cycle = build_storage(corpus_main)
        # неподтверждённый хвост: артефакт за границей (H76-B-31N)
        r6_helpers.write_raw(cycle.root_path, "acks",
                             "ack-000099.json", payload=b"{}\n")
        report = r5_runner(cycle)
        assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
        composition = composition_factory(corpus_main)
        result = replay_runner(report, corpus_main,
                               composition=composition)
        assert result.replay_validated is False
        assert result.outcome == RecoveryOutcome.RECOVERY_BLOCKED
        assert result.confirmed_generation is None
        assert result.vpm_recover_calls == 0
        assert result.journals == {}
        assert result.states_executed == ()
        assert composition.vpm.journal.count() == 0
        assert composition.execution_journal.count() == 0
        assert composition.ledger.journal.count() == 0
        assert composition.vpm.recovery_status == "RECOVERED_EMPTY"
        assert len(result.errors) >= 1
        assert result.errors[-1].stage == "STARTUP"

    def test_non_validated_report_refused(self, make_cycle, r5_runner,
                                          replay_runner,
                                          composition_factory,
                                          corpus_main):
        """Отчёт без валидированной границы (диагностика
        INITIALIZE_NEW) → BLOCKED-результат без запуска N5."""
        cycle = make_cycle()
        report = run_recovery(cycle.root_path, INITIALIZE_NEW,
                              api=cycle.api)
        assert report.boundary_validated is False
        composition = composition_factory(corpus_main)
        result = replay_runner(report, corpus_main,
                               composition=composition)
        assert result.replay_validated is False
        assert result.outcome == RecoveryOutcome.RECOVERY_BLOCKED
        assert result.vpm_recover_calls == 0
        assert composition.vpm.journal.count() == 0

    def test_missing_confirmed_segment_blocked_before_r5(
            self, build_storage, r5_runner, replay_runner,
            composition_factory, r6_helpers, corpus_main):
        """Отсутствующий подтверждённый сегмент: R5 → BLOCKED
        (ConfirmedArtifactMissingError, H76-B-32N); replay отказывается
        стартовать; слои не тронуты."""
        cycle = build_storage(corpus_main)
        segment = os.path.join(cycle.root_path, "journals",
                               r6_helpers.JOURNAL_DIRNAME_BY_KEY["pj"],
                               "segment-000001-0001.json")
        os.remove(segment)
        report = r5_runner(cycle)
        assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
        composition = composition_factory(corpus_main)
        result = replay_runner(report, corpus_main,
                               composition=composition)
        assert result.replay_validated is False
        assert result.vpm_recover_calls == 0
        assert composition.execution_journal.count() == 0

    def test_missing_segment_after_r5_toctou(self, build_storage,
                                             r5_runner, replay_runner,
                                             composition_factory,
                                             r6_helpers, corpus_main):
        """TOCTOU: сегмент исчезает МЕЖДУ R5 и R6 → чтение
        подтверждённого перечня fail-closed
        (ConfirmedArtifactMissingError, H76-B-32N) → BLOCKED."""
        cycle = build_storage(corpus_main)
        report = r5_runner(cycle)
        assert report.boundary_validated is True
        segment = os.path.join(cycle.root_path, "journals",
                               r6_helpers.JOURNAL_DIRNAME_BY_KEY["ej"],
                               "segment-000001-0001.json")
        os.remove(segment)
        composition = composition_factory(corpus_main)
        result = replay_runner(report, corpus_main,
                               composition=composition)
        assert result.replay_validated is False
        assert result.outcome == RecoveryOutcome.RECOVERY_BLOCKED
        assert result.vpm_recover_calls == 0
        entry = result.errors[-1]
        assert entry.error_type == "ConfirmedArtifactMissingError"
        assert entry.h76_code == "H76-B-32N"
        assert entry.stage == STATE_JOURNAL

    def test_segment_content_substitution_after_r5_toctou(
            self, build_storage, r5_runner, replay_runner,
            composition_factory, r6_helpers, corpus_main):
        """TOCTOU: содержимое подтверждённого сегмента подменено между
        R5 и R6 → сверка прочитанного segment-якоря с границей R5
        fail-closed (ChainCorruptionError, H76-B-33N)."""
        cycle = build_storage(corpus_main, single_generation=True)
        report = r5_runner(cycle)
        assert report.boundary_validated is True
        r6_helpers.poison_journal_records(
            cycle, "ej",
            lambda records: r6_helpers.substitute_first_numeric(
                records, 0))
        composition = composition_factory(corpus_main)
        result = replay_runner(report, corpus_main,
                               composition=composition)
        assert result.replay_validated is False
        entry = result.errors[-1]
        assert entry.error_type == "ChainCorruptionError"
        assert entry.h76_code == "H76-B-33N"

    def test_payload_substitution_passes_r5_blocked_at_n5(
            self, build_storage, r5_runner, replay_runner,
            composition_factory, r6_helpers, corpus_main):
        """Подмена payload при самосогласованной перезаписи цепочки
        (segment_digest/метаданные/ack пересчитаны): R5 N0–N4 зелёные —
        пер-записной record_sha256 вне объёма N4; гейт N5 (гейт
        H76-C-4 R6) ловит подмену: RestoreDigestError → BLOCKED
        (R-01/R-03); частичной инъекции нет."""
        cycle = build_storage(corpus_main, single_generation=True)
        r6_helpers.poison_journal_records(
            cycle, "ej",
            lambda records: r6_helpers.substitute_first_numeric(
                records, 1))
        report = r5_runner(cycle)
        assert report.boundary_validated is True
        assert report.outcome is None
        composition = composition_factory(corpus_main)
        result = replay_runner(report, corpus_main,
                               composition=composition)
        assert result.replay_validated is False
        assert result.outcome == RecoveryOutcome.RECOVERY_BLOCKED
        entry = result.errors[-1]
        assert entry.error_type == "RestoreDigestError"
        assert entry.h76_code is None
        assert entry.stage == STATE_JOURNAL
        assert result.vpm_recover_calls == 0
        assert composition.execution_journal.count() == 0

    def test_ej_order_violation_blocked_at_n5(self, build_storage,
                                              r5_runner, replay_runner,
                                              composition_factory,
                                              r6_helpers, corpus_main):
        """Нарушение исходного порядка EJ (перестановка содержимого
        записей при самосогласованной цепочке): N0–N4 зелёные; N5
        выявляет (record_sha256 связывает record_index с содержимым);
        никакой пересортировки → BLOCKED (H76-B-21N/22N-семантика
        отказа смежности/дайджеста)."""
        cycle = build_storage(corpus_main, single_generation=True)
        r6_helpers.poison_journal_records(
            cycle, "ej",
            lambda records: r6_helpers.swap_record_payloads(
                records, 0, 1))
        report = r5_runner(cycle)
        assert report.boundary_validated is True
        composition = composition_factory(corpus_main)
        result = replay_runner(report, corpus_main,
                               composition=composition)
        assert result.replay_validated is False
        entry = result.errors[-1]
        assert entry.error_type == "RestoreDigestError"
        assert composition.execution_journal.count() == 0

    def test_duplicate_record_blocked(self, build_storage, r5_runner,
                                      replay_runner,
                                      composition_factory, r6_helpers,
                                      corpus_main):
        """Дубликат записи: смежность record_index внутри сегмента —
        гейт N4 R5 (INDEX_DISCONTINUITY, H76-B-14/22) → R5 BLOCKED →
        replay не стартует; дедуп «молчком» отсутствует (Stage 0 §12
        п.2). Restore-уровень смежности покрыт
        test_restore_records.py."""
        cycle = build_storage(corpus_main, single_generation=True)

        def duplicate(records):
            duplicate_records = [dict(r) for r in records]
            duplicate_records.insert(2, dict(duplicate_records[1]))
            return duplicate_records

        r6_helpers.poison_journal_records(cycle, "pj", duplicate)
        report = r5_runner(cycle)
        assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
        composition = composition_factory(corpus_main)
        result = replay_runner(report, corpus_main,
                               composition=composition)
        assert result.replay_validated is False
        assert result.vpm_recover_calls == 0

    def test_continuity_gap_blocked(self, build_storage, r5_runner,
                                    replay_runner, composition_factory,
                                    r6_helpers, corpus_main):
        """Дыра record_index внутри подтверждённой истории: смежность
        сегмента — гейт N4 R5 → BLOCKED; replay отказывается
        стартовать (R-02; документ 6 §R6 negative)."""
        cycle = build_storage(corpus_main, single_generation=True)

        def drop_middle(records):
            dropped = [dict(r) for r in records]
            del dropped[len(dropped) // 2]
            return dropped

        r6_helpers.poison_journal_records(cycle, "pj", drop_middle)
        report = r5_runner(cycle)
        assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
        composition = composition_factory(corpus_main)
        result = replay_runner(report, corpus_main,
                               composition=composition)
        assert result.replay_validated is False
        assert result.vpm_recover_calls == 0

    def test_execution_config_identity_mismatch(self, build_storage,
                                                r5_runner,
                                                replay_runner,
                                                composition_factory,
                                                corpus_main):
        """Config identity движка != якорю композиции владельца →
        BLOCKED (H76-B-19) ДО engine.recover() (Stage 0 §5 п.3; Mode N:
        якорь из конфигурации запуска — план R5 §19.1)."""
        cycle = build_storage(corpus_main)
        report = r5_runner(cycle)
        composition = composition_factory(corpus_main)
        result = replay_runner(
            report, corpus_main, composition=composition,
            anchor_overrides={"execution_config_sha256": "0" * 64})
        assert result.replay_validated is False
        entry = result.errors[-1]
        assert entry.h76_code == "H76-B-19"
        assert entry.stage == STATE_JOURNAL
        assert result.engine_recovery_status is None
        assert result.vpm_recover_calls == 0

    def test_audit_config_identity_mismatch(self, build_storage,
                                            r5_runner, replay_runner,
                                            composition_factory,
                                            corpus_main):
        """audit_config_sha256 != якорю → BLOCKED (H76-B-19) ДО
        ledger.recover(); статусы уже восстановленных слоёв честно
        зафиксированы в BLOCKED-результате."""
        cycle = build_storage(corpus_main)
        report = r5_runner(cycle)
        composition = composition_factory(corpus_main)
        result = replay_runner(
            report, corpus_main, composition=composition,
            anchor_overrides={"audit_config_sha256": "0" * 64})
        assert result.replay_validated is False
        entry = result.errors[-1]
        assert entry.h76_code == "H76-B-19"
        assert entry.stage == STATE_AUDIT
        assert result.engine_recovery_status == "RECOVERED"
        assert result.vpm_recovery_status == "RECOVERED"
        assert result.vpm_recover_calls == 1
        assert result.ledger_recovery_status is None

    def test_run_spec_identity_mismatch_blocked(self, build_storage,
                                                r5_runner,
                                                replay_runner,
                                                composition_factory,
                                                corpus_main):
        """run_spec_sha256 != run_identity подтверждённой chain AJ →
        BLOCKED (H76-B-19; AL-13: чужой прогон не продолжается)."""
        cycle = build_storage(corpus_main)
        report = r5_runner(cycle)
        composition = composition_factory(corpus_main)
        result = replay_runner(
            report, corpus_main, composition=composition,
            anchor_overrides={"run_spec_sha256": "0" * 64})
        assert result.replay_validated is False
        entry = result.errors[-1]
        assert entry.h76_code == "H76-B-19"
        assert entry.stage == STATE_AUDIT

    def test_no_false_recovery_complete(self, build_storage, r5_runner,
                                        replay_runner,
                                        composition_factory,
                                        r6_helpers, corpus_main):
        """Отсутствие ложного RECOVERY_COMPLETE: R6 НИКОГДА не эмитирует
        RecoveryOutcome.RECOVERY_COMPLETE (ни на зелёном пути, ни в
        BLOCKED-путях); RECOVERY_COMPLETE остаётся в states_pending
        (терминальная приёмка — R7-8)."""
        cycle = build_storage(corpus_main)
        report = r5_runner(cycle)
        green = replay_runner(report, corpus_main)
        assert green.outcome is None
        assert green.outcome != RecoveryOutcome.RECOVERY_COMPLETE
        assert "RECOVERY_COMPLETE" in green.states_pending
        poisoned = build_storage(corpus_main, single_generation=True)
        r6_helpers.poison_journal_records(
            poisoned, "ej",
            lambda records: r6_helpers.substitute_first_numeric(
                records, 0))
        composition = composition_factory(corpus_main)
        blocked = replay_runner(r5_runner(poisoned), corpus_main,
                                composition=composition)
        assert blocked.outcome == RecoveryOutcome.RECOVERY_BLOCKED
        assert blocked.outcome != RecoveryOutcome.RECOVERY_COMPLETE


@MARKER
class TestReplayCallContract:
    def test_invalid_call_arguments_valueerror(self, r5_runner,
                                               build_storage,
                                               corpus_main,
                                               composition_factory):
        """Нарушение контракта ВЫЗОВА → стандартный ValueError
        (прецедент run_recovery): чужой тип отчёта, не-фабрика,
        не-журнал, некорректные якоря, не-Mapping slot_identities."""
        cycle = build_storage(corpus_main)
        report = r5_runner(cycle)
        composition = composition_factory(corpus_main)
        with pytest.raises(ValueError):
            run_replay(object(), vpm=composition.vpm,
                       ledger=composition.ledger,
                       execution_journal=composition.execution_journal,
                       engine_factory=composition.engine_factory,
                       execution_config_sha256="a" * 64,
                       audit_config_sha256="b" * 64,
                       run_spec_sha256="c" * 64,
                       slot_identities={})
        with pytest.raises(ValueError):
            run_replay(report, vpm=composition.vpm,
                       ledger=composition.ledger,
                       execution_journal=composition.execution_journal,
                       engine_factory="not-callable",
                       execution_config_sha256="a" * 64,
                       audit_config_sha256="b" * 64,
                       run_spec_sha256="c" * 64,
                       slot_identities={})
        with pytest.raises(ValueError):
            run_replay(report, vpm=composition.vpm,
                       ledger=composition.ledger,
                       execution_journal=None,
                       engine_factory=composition.engine_factory,
                       execution_config_sha256="a" * 64,
                       audit_config_sha256="b" * 64,
                       run_spec_sha256="c" * 64,
                       slot_identities={})
        with pytest.raises(ValueError):
            run_replay(report, vpm=composition.vpm,
                       ledger=composition.ledger,
                       execution_journal=composition.execution_journal,
                       engine_factory=composition.engine_factory,
                       execution_config_sha256="nothex",
                       audit_config_sha256="b" * 64,
                       run_spec_sha256="c" * 64,
                       slot_identities={})
        with pytest.raises(ValueError):
            run_replay(report, vpm=composition.vpm,
                       ledger=composition.ledger,
                       execution_journal=composition.execution_journal,
                       engine_factory=composition.engine_factory,
                       execution_config_sha256="a" * 64,
                       audit_config_sha256="b" * 64,
                       run_spec_sha256="c" * 64,
                       slot_identities=None)

    def test_unregistered_slot_fails_closed_for_continuation(
            self, build_storage, r5_runner, replay_runner,
            composition_factory, corpus_main):
        """Slot identities из конфигурации запуска: без регистрации rid
        функциональное продолжение честно блокировано
        (PositionInputError «не зарегистрирован» — _require_registered;
        OD-H76-2; никаких выводов identity из данных). N5 сам
        восстанавливает состояние из PJ (replay PJ не требует
        регистрации), но операции rid недоступны; зарегистрированный
        вариант — см. TestRegisterSlotIdentity."""
        import virtual_position as vp
        cycle = build_storage(corpus_main)
        report = r5_runner(cycle)
        composition = composition_factory(corpus_main)
        result = replay_runner(report, corpus_main,
                               composition=composition,
                               slot_identities={})
        assert result.replay_validated is True
        assert result.slot_registrations == ()
        rid = corpus_main.rid
        confirmed = composition.vpm.confirmed_watermark(rid)
        next_version = (confirmed[1] + 1) if confirmed else 2
        with pytest.raises(vp.PositionInputError):
            composition.vpm.advance(rid, 1, next_version)
