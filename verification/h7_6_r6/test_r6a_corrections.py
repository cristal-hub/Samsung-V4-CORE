# verification/h7_6_r6/test_r6a_corrections.py
# SAMSUNG V4 CORE — H7.6 — R6-A — ТОЧЕЧНАЯ КОРРЕКЦИЯ R6: ОБЯЗАТЕЛЬНЫЕ
# ТЕСТЫ CORRECTION A (повторная проверка каждого сегмента при
# восстановлении относительно подтверждённых данных R5/R4) и
# CORRECTION B (достоверность states_executed — фиксация РЕАЛЬНО
# выполненных этапов машины 2.5/2.6/2.7).
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Основания:
#   * TASK R6-A §2.2/§2.3/§2.4 (повторная проверка каждого сегмента:
#     байты с диска, строгий canonical parse, закрытая схема, штамп H2,
#     пересчёт segment_digest композицией источника R4, сверка с
#     подтверждённой записью metadata соответствующего поколения,
#     journal_id/flush_phase/поколения/границы, prev_segment_digest/
#     journal_local_generation, подтверждённая граница R5; fail-closed;
#     restore_records только после ВСЕХ проверок журнала; никакой
#     сортировки; ноль дисковых мутаций);
#   * TASK R6-A §3.2/§3.3 (states_executed обновляется в момент
#     фактического завершения этапа; не добавляется заранее; не
#     добавляется при исключении; сохраняется при последующем отказе;
#     без дублирования; нормативный порядок; CROSS_LAYER_VERIFICATION
#     и RECOVERY_COMPLETE остаются pending);
#   * Stage 0 RECOVERY_STATE_MACHINE §2.5/§2.6/§2.7 («Успешный
#     переход» — момент завершения этапа);
#   * отравители — ТОЛЬКО тестовый код над синтетическими
#     подтверждёнными хранилищами (прецедент conftest R6);
#     R5-отчёт строится ДО отравления (окно TOCTOU «между R5 и R6»).

import dataclasses
import os

import pytest

from audit_ledger import journal as aj_journal
from durable_persistence.flush.boundaries import (
    JOURNAL_DIRECTORY_BY_KEY,
    read_confirmed_metadata_document,
)
from durable_persistence.flush.serialization import (
    canonical_bytes,
    parse_canonical_bytes,
)
from durable_persistence.flush.segment_store import compute_segment_digest
from durable_persistence.recovery import RecoveryOutcome
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.immutability \
    import jsonable_copy
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.persistence import (
    stamp_document,
)
from virtual_execution import journal as ej_journal
from virtual_position import journal as pj_journal

MARKER = pytest.mark.h7_6_r6

STATE_JOURNAL = "JOURNAL_RECONSTRUCTION"
STATE_POSITION = "POSITION_RECONSTRUCTION"
STATE_AUDIT = "AUDIT_RECONSTRUCTION"
STATES_NORMATIVE_ORDER = (STATE_JOURNAL, STATE_POSITION, STATE_AUDIT)


# --- тестовые инструменты (ТОЛЬКО тестовый код; production не
# --- изменяется и не подменяется) --------------------------------------

def _confirmed_segment_names(root_path, key, generation_count):
    """Подтверждённые перечни сегментов журнала из metadata 1..K
    (публичная read-поверхность R4; тот же порядок конкатенации, что в
    replay)."""
    names = []
    for generation in range(1, generation_count + 1):
        document = read_confirmed_metadata_document(root_path, generation)
        segments = document["journals"][key]["segments"]
        if segments:
            names.append((generation, segments[0]["segment_name"]))
    return names


def _read_raw(root_path, *parts):
    """Чтение исходных байтов артефакта хранилища (ТОЛЬКО тестовый
    код; путь — внутри изолированного корня теста)."""
    import os
    with open(os.path.join(root_path, *parts), "rb") as handle:
        return handle.read()


def _write_raw(root_path, *parts, payload):
    """Перезапись артефакта хранилища (ТОЛЬКО тестовый код над
    синтетическим хранилищем теста; окно TOCTOU «между R5 и R6»)."""
    import os
    with open(os.path.join(root_path, *parts), "wb") as handle:
        handle.write(payload)


def _load_segment(root_path, key, name):
    return parse_canonical_bytes(
        _read_raw(root_path, "journals", JOURNAL_DIRECTORY_BY_KEY[key],
                  name))


def _rewrite_segment_self_consistent(root_path, key, name, records):
    """Перезапись ОДНОГО файла сегмента с самосогласованной огибающей:
    records подменены; record_count/first/last_record_index/
    first/last_record_sha256/segment_digest (композиция digest()
    ИСТОЧНИКА — та же формула R4) пересчитаны; штамп H2 выставлен
    заново. metadata/ack НЕ трогаются — сегмент сам по себе валиден,
    но расходится с ПОДТВЕРЖДЁННОЙ записью metadata (TOCTOU-окно
    «между R5 и R6»; обнаруживается повторной проверкой R6-A)."""
    parts = ("journals", JOURNAL_DIRECTORY_BY_KEY[key], name)
    raw = _read_raw(root_path, *parts)
    document = dict(parse_canonical_bytes(raw))
    document["records"] = [jsonable_copy(r) for r in records]
    document["record_count"] = len(records)
    document["first_record_index"] = records[0]["record_index"]
    document["last_record_index"] = records[-1]["record_index"]
    document["first_record_sha256"] = records[0]["record_sha256"]
    document["last_record_sha256"] = records[-1]["record_sha256"]
    document["segment_digest"] = compute_segment_digest(key, records)
    _write_raw(root_path, *parts,
               payload=canonical_bytes(stamp_document(document)))


def _rewrite_segment_restamp_only(root_path, key, name):
    """Подмена содержимого записи БЕЗ пересчёта segment_digest, но с
    пересчитанным штампом H2 (TASK R6-A §2.4: «пересчитанным
    собственным H2 stamp, но с digest, не совпадающим с
    подтверждённой metadata»; штамп проверяется, digest — stale)."""
    parts = ("journals", JOURNAL_DIRECTORY_BY_KEY[key], name)
    raw = _read_raw(root_path, *parts)
    document = dict(parse_canonical_bytes(raw))
    records = [dict(r) for r in document["records"]]
    payload = records[0]["payload"]
    _substitute_first_numeric(payload)
    document["records"] = records
    _write_raw(root_path, *parts,
               payload=canonical_bytes(stamp_document(document)))


def _substitute_first_numeric(payload):
    """Детерминированная подмена первого числового поля payload
    (рекурсивный обход; словари parsed-JSON сохраняют порядок)."""
    stack = [payload]
    while stack:
        current = stack.pop(0)
        if isinstance(current, dict):
            for key, value in current.items():
                if isinstance(value, (int, float)) and \
                        not isinstance(value, bool):
                    current[key] = value + 1
                    return
            stack.extend(current.values())
        elif isinstance(current, list):
            stack.extend(current)
    raise AssertionError("payload не содержит числового поля")


def _instrument_restore(composition, order):
    """Обёртки ПУБЛИЧНЫХ restore_records трёх журналов (факт/порядок/
    размер вызова; реальные методы вызываются; production не
    изменяется)."""
    for key, journal in (("pj", composition.vpm.journal),
                         ("ej", composition.execution_journal),
                         ("aj", composition.ledger.journal)):
        original = journal.restore_records

        def make_spy(name, real):
            def spy(records, **kwargs):
                order.append((name, len(tuple(records))))
                return real(records, **kwargs)
            return spy

        journal.restore_records = make_spy(key, original)


def _assert_normative_states(result):
    """Нормативный порядок без дублирования; R6-состояния — подмножество
    закрытого перечня 2.5/2.6/2.7; pending — РОВНО нормативный
    (CROSS_LAYER_VERIFICATION/RECOVERY_COMPLETE не объявляются
    выполненными)."""
    states = result.states_executed
    assert len(states) == len(set(states))  # без дублирования
    assert states == tuple(
        s for s in STATES_NORMATIVE_ORDER if s in states)  # порядок
    assert result.states_pending == ("CROSS_LAYER_VERIFICATION",
                                     "RECOVERY_COMPLETE")
    assert result.outcome != RecoveryOutcome.RECOVERY_COMPLETE


@MARKER
class TestR6ACorrectionA:
    """Повторная проверка каждого сегмента относительно подтверждённых
    данных R5/R4 (TASK R6-A §2)."""

    def _build_three_generations(self, build_storage, r5_runner,
                                 corpus_main):
        """Хранилище с РОВНО тремя подтверждёнными поколениями (K=3):
        у каждого журнала — первый, промежуточный и последний
        подтверждённые сегменты; R5-отчёт валидирован ДО отравления."""
        cycle = build_storage(corpus_main,
                              extra_delta=corpus_main.phase_c_delta)
        report = r5_runner(cycle)
        assert report.boundary_validated is True
        assert report.outcome is None
        assert report.confirmed_generation == 3
        for key in ("pj", "ej", "aj"):
            names = _confirmed_segment_names(cycle.root_path, key, 3)
            assert len(names) == 3, (key, names)
        return cycle, report

    def test_unchanged_three_generation_storage_replays_green(
            self, build_storage, r5_runner, replay_runner,
            composition_factory, r6_helpers, corpus_main):
        """Корректный НЕизменённый набор сегментов продолжает успешно
        восстанавливаться (TASK R6-A §2.4 п.7): повторная проверка не
        даёт ложных отказов; порядок restore PJ→EJ→AJ; размеры —
        подтверждённые перечни; ноль дисковых мутаций."""
        cycle, report = self._build_three_generations(
            build_storage, r5_runner, corpus_main)
        composition = composition_factory(corpus_main)
        order = []
        _instrument_restore(composition, order)
        before = r6_helpers.tree_snapshot(cycle.root_path)
        result = replay_runner(report, corpus_main,
                               composition=composition)
        after = r6_helpers.tree_snapshot(cycle.root_path)
        assert result.replay_validated is True
        assert result.outcome is None
        assert result.errors == ()
        assert result.states_executed == (STATE_JOURNAL, STATE_POSITION,
                                          STATE_AUDIT)
        _assert_normative_states(result)
        assert [key for key, _ in order] == ["pj", "ej", "aj"]
        for key in ("pj", "ej", "aj"):
            names = _confirmed_segment_names(cycle.root_path, key, 3)
            evidence = result.journals[key]
            assert evidence.segments_restored == \
                tuple(name for _, name in names)
            assert evidence.boundary_records_match is True
            assert evidence.digest_recompute_match is True
            assert evidence.segment_anchor_match is True
            assert evidence.continuity_verified is True
        assert before == after

    def test_first_segment_tampering_detected(
            self, build_storage, r5_runner, replay_runner,
            composition_factory, r6_helpers, corpus_main):
        """TOCTOU: содержимое ПЕРВОГО подтверждённого сегмента PJ
        изменено после успешного R5 (самосогласованный сегмент:
        огибающая/digest/штамп пересчитаны; последний сегмент и
        metadata НЕ тронуты) → повторная проверка R6-A ловит
        расхождение с подтверждённой записью metadata поколения 1;
        restore_records для затронутого журнала НЕ вызывается;
        непроверенные записи не попадают в журналы; ноль дисковых
        мутаций (TASK R6-A §2.4)."""
        cycle, report = self._build_three_generations(
            build_storage, r5_runner, corpus_main)
        generation, name = _confirmed_segment_names(
            cycle.root_path, "pj", 3)[0]
        document = _load_segment(cycle.root_path, "pj", name)
        records = [dict(r) for r in document["records"]]
        _substitute_first_numeric(records[0]["payload"])
        _rewrite_segment_self_consistent(cycle.root_path, "pj", name,
                                         records)
        composition = composition_factory(corpus_main)
        order = []
        _instrument_restore(composition, order)
        before = r6_helpers.tree_snapshot(cycle.root_path)
        result = replay_runner(report, corpus_main,
                               composition=composition)
        after = r6_helpers.tree_snapshot(cycle.root_path)
        assert result.replay_validated is False
        assert result.outcome == RecoveryOutcome.RECOVERY_BLOCKED
        entry = result.errors[-1]
        assert entry.error_type == "ChainCorruptionError"
        assert entry.h76_code == "H76-B-33N"
        assert entry.stage == STATE_JOURNAL
        assert "confirmed metadata-000001" in entry.message
        assert "pj" not in [key for key, _ in order]
        assert composition.vpm.journal.count() == 0
        assert composition.execution_journal.count() == 0
        assert composition.ledger.journal.count() == 0
        assert result.vpm_recover_calls == 0
        _assert_normative_states(result)
        assert before == after

    def test_middle_segment_tampering_detected(
            self, build_storage, r5_runner, replay_runner,
            composition_factory, r6_helpers, corpus_main):
        """TOCTOU: содержимое ПРОМЕЖУТОЧНОГО подтверждённого сегмента EJ
        (поколение 2) изменено после успешного R5; первый и последний
        сегменты не тронуты → повторная проверка КАЖДОГО сегмента ловит
        подмену РАННЕГО сегмента (не полагаясь на последний);
        PJ — уже восстановлен (существующее поведение сохранено без
        отдельного обоснования), затронутый EJ — ни одной записи;
        restore_records для EJ НЕ вызывается (TASK R6-A §2.2/§2.4)."""
        cycle, report = self._build_three_generations(
            build_storage, r5_runner, corpus_main)
        generation, name = _confirmed_segment_names(
            cycle.root_path, "ej", 3)[1]
        document = _load_segment(cycle.root_path, "ej", name)
        records = [dict(r) for r in document["records"]]
        _substitute_first_numeric(records[0]["payload"])
        _rewrite_segment_self_consistent(cycle.root_path, "ej", name,
                                         records)
        composition = composition_factory(corpus_main)
        order = []
        _instrument_restore(composition, order)
        before = r6_helpers.tree_snapshot(cycle.root_path)
        result = replay_runner(report, corpus_main,
                               composition=composition)
        after = r6_helpers.tree_snapshot(cycle.root_path)
        assert result.replay_validated is False
        assert result.outcome == RecoveryOutcome.RECOVERY_BLOCKED
        entry = result.errors[-1]
        assert entry.error_type == "ChainCorruptionError"
        assert entry.h76_code == "H76-B-33N"
        assert entry.stage == STATE_JOURNAL
        assert "confirmed metadata-000002" in entry.message
        assert ("ej", 0) not in order  # restore EJ не вызывался
        assert [key for key, _ in order] == ["pj"]
        # проверенные записи PJ восстановлены; непроверенные EJ — нет
        assert composition.vpm.journal.count() == \
            len(corpus_main.all_records.pj)
        assert composition.execution_journal.count() == 0
        assert composition.ledger.journal.count() == 0
        assert result.vpm_recover_calls == 0
        _assert_normative_states(result)
        assert before == after

    def test_last_segment_tampering_detected(
            self, build_storage, r5_runner, replay_runner,
            composition_factory, r6_helpers, corpus_main):
        """TOCTOU: содержимое ПОСЛЕДНЕГО подтверждённого сегмента AJ
        (поколение 3) изменено после успешного R5 → повторная проверка
        ловит расхождение с подтверждённой записью metadata поколения 3
        (до R5-границы); restore_records для AJ НЕ вызывается;
        непроверенные записи не попадают в восстановленный AJ
        (TASK R6-A §2.4)."""
        cycle, report = self._build_three_generations(
            build_storage, r5_runner, corpus_main)
        generation, name = _confirmed_segment_names(
            cycle.root_path, "aj", 3)[2]
        document = _load_segment(cycle.root_path, "aj", name)
        records = [dict(r) for r in document["records"]]
        _substitute_first_numeric(records[0]["payload"])
        _rewrite_segment_self_consistent(cycle.root_path, "aj", name,
                                         records)
        composition = composition_factory(corpus_main)
        order = []
        _instrument_restore(composition, order)
        before = r6_helpers.tree_snapshot(cycle.root_path)
        result = replay_runner(report, corpus_main,
                               composition=composition)
        after = r6_helpers.tree_snapshot(cycle.root_path)
        assert result.replay_validated is False
        assert result.outcome == RecoveryOutcome.RECOVERY_BLOCKED
        entry = result.errors[-1]
        assert entry.error_type == "ChainCorruptionError"
        assert entry.h76_code == "H76-B-33N"
        assert entry.stage == STATE_JOURNAL
        assert "confirmed metadata-000003" in entry.message
        assert [key for key, _ in order] == ["pj", "ej"]
        assert composition.vpm.journal.count() == \
            len(corpus_main.all_records.pj)
        assert composition.execution_journal.count() == \
            len(corpus_main.all_records.ej)
        assert composition.ledger.journal.count() == 0
        assert result.vpm_recover_calls == 0
        _assert_normative_states(result)
        assert before == after

    def test_restamped_segment_digest_mismatch_detected(
            self, build_storage, r5_runner, replay_runner,
            composition_factory, r6_helpers, corpus_main):
        """Сегмент с ПЕРЕСЧИТАННЫМ собственным штампом H2, но с
        segment_digest, не совпадающим с пересчитанным значением
        (stale digest) — TASK R6-A §2.4 п.4: штамп валиден, digest
        ловится пересчётом композицией источника R4 ДО
        restore_records."""
        cycle, report = self._build_three_generations(
            build_storage, r5_runner, corpus_main)
        generation, name = _confirmed_segment_names(
            cycle.root_path, "pj", 3)[0]
        _rewrite_segment_restamp_only(cycle.root_path, "pj", name)
        composition = composition_factory(corpus_main)
        order = []
        _instrument_restore(composition, order)
        result = replay_runner(report, corpus_main,
                               composition=composition)
        assert result.replay_validated is False
        assert result.outcome == RecoveryOutcome.RECOVERY_BLOCKED
        entry = result.errors[-1]
        assert entry.error_type == "ChainCorruptionError"
        assert entry.h76_code == "H76-B-33N"
        assert "segment_digest mismatch: recomputed" in entry.message
        assert "pj" not in [key for key, _ in order]
        assert composition.vpm.journal.count() == 0
        assert result.vpm_recover_calls == 0
        _assert_normative_states(result)

    def test_missing_middle_confirmed_segment_after_r5(
            self, build_storage, r5_runner, replay_runner,
            composition_factory, r6_helpers, corpus_main):
        """TOCTOU: подтверждённый сегмент ПРОМЕЖУТОЧНОГО поколения
        исчезает после успешного R5 → чтение подтверждённого перечня
        fail-closed (ConfirmedArtifactMissingError, H76-B-32N); PJ
        восстановлен, EJ — ни одной записи; ноль дисковых мутаций
        (TASK R6-A §2.4 п.6)."""
        cycle, report = self._build_three_generations(
            build_storage, r5_runner, corpus_main)
        generation, name = _confirmed_segment_names(
            cycle.root_path, "ej", 3)[1]
        os.remove(os.path.join(cycle.root_path, "journals",
                               JOURNAL_DIRECTORY_BY_KEY["ej"], name))
        composition = composition_factory(corpus_main)
        order = []
        _instrument_restore(composition, order)
        before = r6_helpers.tree_snapshot(cycle.root_path)
        result = replay_runner(report, corpus_main,
                               composition=composition)
        after = r6_helpers.tree_snapshot(cycle.root_path)
        assert result.replay_validated is False
        assert result.outcome == RecoveryOutcome.RECOVERY_BLOCKED
        entry = result.errors[-1]
        assert entry.error_type == "ConfirmedArtifactMissingError"
        assert entry.h76_code == "H76-B-32N"
        assert entry.stage == STATE_JOURNAL
        assert [key for key, _ in order] == ["pj"]
        assert composition.execution_journal.count() == 0
        assert result.vpm_recover_calls == 0
        _assert_normative_states(result)
        assert before == after


@MARKER
class TestR6ACorrectionB:
    """Достоверность states_executed (TASK R6-A §3): состояние
    добавляется ТОЛЬКО после фактического завершения операции этапа
    (машина §2.5/§2.6/§2.7 — включая гейты статусов); при
    контролируемом исключении этап не отмечается; уже завершённые
    этапы сохраняются; порядок и перечень — нормативные;
    CROSS_LAYER_VERIFICATION и RECOVERY_COMPLETE остаются pending."""

    _CONTROLLED = "controlled R6-A exception"

    def test_no_state_marked_on_pj_restore_failure(
            self, build_storage, r5_runner, replay_runner,
            composition_factory, corpus_main):
        """Контролируемое исключение во время восстановления PJ →
        states_executed == () (этап 2.5 не завершён); отчёт/отказ
        отражают факт (RestoreDigestError; JOURNAL_RECONSTRUCTION)."""
        cycle = build_storage(corpus_main)
        report = r5_runner(cycle)
        composition = composition_factory(corpus_main)

        def broken_restore(records, **kwargs):
            raise pj_journal.RestoreDigestError(self._CONTROLLED)

        composition.vpm.journal.restore_records = broken_restore
        result = replay_runner(report, corpus_main,
                               composition=composition)
        assert result.replay_validated is False
        assert result.outcome == RecoveryOutcome.RECOVERY_BLOCKED
        assert result.states_executed == ()
        _assert_normative_states(result)
        assert result.errors[-1].error_type == "RestoreDigestError"
        assert result.errors[-1].stage == STATE_JOURNAL
        assert result.journals == {}
        assert composition.vpm.journal.count() == 0
        assert result.vpm_recover_calls == 0

    def test_no_state_marked_on_ej_restore_failure(
            self, build_storage, r5_runner, replay_runner,
            composition_factory, corpus_main):
        """Исключение во время восстановления EJ (после успешного PJ) →
        states_executed == () (этап 2.5 не завершён), выполненная
        под-работа сохранена в evidence (journals: pj) — не теряется."""
        cycle = build_storage(corpus_main)
        report = r5_runner(cycle)
        composition = composition_factory(corpus_main)

        def broken_restore(records, **kwargs):
            raise ej_journal.RestoreDigestError(self._CONTROLLED)

        composition.execution_journal.restore_records = broken_restore
        result = replay_runner(report, corpus_main,
                               composition=composition)
        assert result.replay_validated is False
        assert result.states_executed == ()
        _assert_normative_states(result)
        assert result.errors[-1].error_type == "RestoreDigestError"
        assert result.errors[-1].stage == STATE_JOURNAL
        assert tuple(result.journals) == ("pj",)
        assert result.journals["pj"].restored_records == \
            len(corpus_main.boundary_records.pj)
        assert composition.execution_journal.count() == 0
        assert result.vpm_recover_calls == 0

    def test_no_state_marked_on_aj_restore_failure(
            self, build_storage, r5_runner, replay_runner,
            composition_factory, corpus_main):
        """Исключение во время восстановления AJ (после PJ и EJ) →
        states_executed == (); evidence PJ/EJ сохранена в отчёте."""
        cycle = build_storage(corpus_main)
        report = r5_runner(cycle)
        composition = composition_factory(corpus_main)

        def broken_restore(records, **kwargs):
            raise aj_journal.RestoreDigestError(self._CONTROLLED)

        composition.ledger.journal.restore_records = broken_restore
        result = replay_runner(report, corpus_main,
                               composition=composition)
        assert result.states_executed == ()
        _assert_normative_states(result)
        assert result.errors[-1].error_type == "RestoreDigestError"
        assert result.errors[-1].stage == STATE_JOURNAL
        assert tuple(result.journals) == ("pj", "ej")
        assert composition.ledger.journal.count() == 0
        assert result.vpm_recover_calls == 0

    def test_no_state_marked_on_engine_recover_failure(
            self, build_storage, r5_runner, replay_runner,
            composition_factory, corpus_main):
        """Исключение во время engine.recover() (все три журнала уже
        восстановлены) → states_executed == (): этап 2.5 завершается
        РОВНО успешным engine.recover() + гейтом статуса (машина §2.5);
        выполненная работа сохранена в evidence всех трёх журналов."""
        cycle = build_storage(corpus_main)
        report = r5_runner(cycle)
        composition = composition_factory(corpus_main)
        real_factory = composition.engine_factory

        def factory(journal):
            engine = real_factory(journal)

            def broken_recover():
                raise ej_journal.ExecutionStateError(self._CONTROLLED)

            engine.recover = broken_recover
            return engine

        composition.engine_factory = factory
        result = replay_runner(report, corpus_main,
                               composition=composition)
        assert result.replay_validated is False
        assert result.states_executed == ()
        _assert_normative_states(result)
        assert result.errors[-1].error_type == "ExecutionStateError"
        assert result.errors[-1].stage == STATE_JOURNAL
        assert tuple(result.journals) == ("pj", "ej", "aj")
        for key in ("pj", "ej", "aj"):
            assert result.journals[key].restored_records == \
                len(getattr(corpus_main.boundary_records, key))
        assert result.engine_recovery_status is None
        assert result.vpm_recover_calls == 0

    def test_journal_state_marked_on_vpm_recover_failure(
            self, build_storage, r5_runner, replay_runner,
            composition_factory, corpus_main):
        """Исключение во время vpm.recover() → JOURNAL_RECONSTRUCTION
        уже ЗАВЕРШЁН (restore трёх журналов + engine.recover() + гейт
        статуса) и сохраняется в отчёте; POSITION_RECONSTRUCTION не
        отмечается (TASK R6-A §3.2: сохранять уже выполненные
        состояния; не добавлять при исключении)."""
        cycle = build_storage(corpus_main)
        report = r5_runner(cycle)
        composition = composition_factory(corpus_main)

        def broken_recover():
            raise pj_journal.PositionStateError(self._CONTROLLED)

        composition.vpm.recover = broken_recover
        result = replay_runner(report, corpus_main,
                               composition=composition)
        assert result.replay_validated is False
        assert result.states_executed == (STATE_JOURNAL,)
        _assert_normative_states(result)
        assert result.errors[-1].error_type == "PositionStateError"
        assert result.errors[-1].stage == STATE_POSITION
        assert result.engine_recovery_status == "RECOVERED"
        assert result.vpm_recovery_status is None
        assert result.vpm_recover_calls == 1  # ED-30 (существующая
        # семантика счётчика глобального вызова сохранена)
        assert result.slot_registrations == \
            tuple(sorted(corpus_main.slot_identities))

    def test_position_state_marked_on_ledger_recover_failure(
            self, build_storage, r5_runner, replay_runner,
            composition_factory, corpus_main):
        """Исключение во время ledger.recover() → (JOURNAL_,
        POSITION_) — оба этапа фактически завершены; AUDIT_
        RECONSTRUCTION не отмечается."""
        cycle = build_storage(corpus_main)
        report = r5_runner(cycle)
        composition = composition_factory(corpus_main)

        def broken_recover():
            raise aj_journal.AuditStateError(self._CONTROLLED)

        composition.ledger.recover = broken_recover
        result = replay_runner(report, corpus_main,
                               composition=composition)
        assert result.states_executed == (STATE_JOURNAL, STATE_POSITION)
        _assert_normative_states(result)
        assert result.errors[-1].error_type == "AuditStateError"
        assert result.errors[-1].stage == STATE_AUDIT
        assert result.engine_recovery_status == "RECOVERED"
        assert result.vpm_recovery_status == "RECOVERED"
        assert result.ledger_recovery_status is None
        assert result.vpm_recover_calls == 1

    def test_position_state_marked_on_verify_chain_failure(
            self, build_storage, r5_runner, replay_runner,
            composition_factory, corpus_main):
        """Исключение во время verify_chain() → (JOURNAL_, POSITION_):
        ledger.recover() и гейт статуса уже завершены, но этап 2.7
        завершается РОВНО verify_chain() == VERIFIED + run_spec-якорем
        (машина §2.7) — AUDIT_RECONSTRUCTION не отмечается."""
        cycle = build_storage(corpus_main)
        report = r5_runner(cycle)
        composition = composition_factory(corpus_main)

        def broken_verify_chain():
            raise aj_journal.AuditStateError(self._CONTROLLED)

        composition.ledger.verify_chain = broken_verify_chain
        result = replay_runner(report, corpus_main,
                               composition=composition)
        assert result.states_executed == (STATE_JOURNAL, STATE_POSITION)
        _assert_normative_states(result)
        assert result.errors[-1].error_type == "AuditStateError"
        assert result.errors[-1].stage == STATE_AUDIT
        assert result.ledger_recovery_status == "RECOVERED"
        assert result.verify_chain_status is None
        assert result.run_spec_anchor_check == "NOT_CHECKED"
        assert result.vpm_recover_calls == 1

    def test_green_path_states_normative_order_no_duplicates(
            self, build_storage, r5_runner, replay_runner, corpus_main):
        """Зелёный путь: РОВНО нормативный порядок (JOURNAL_,
        POSITION_, AUDIT_) без дублирования; pending — РОВНО
        (CROSS_LAYER_VERIFICATION, RECOVERY_COMPLETE); результат
        детерминирован."""
        cycle = build_storage(corpus_main)
        report = r5_runner(cycle)
        first = replay_runner(report, corpus_main)
        second = replay_runner(report, corpus_main)
        for result in (first, second):
            assert result.replay_validated is True
            assert result.states_executed == (STATE_JOURNAL,
                                              STATE_POSITION,
                                              STATE_AUDIT)
            _assert_normative_states(result)
        assert dataclasses.asdict(first) == dataclasses.asdict(second)
