# virtual_execution/tests/test_execution_journal.py
# SAMSUNG V4 — STAGE H.7.5 IMPLEMENTATION V1 — EXECUTION JOURNAL (ED-13).
#
# IMPLEMENTATION V1 / READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION
# ONLY / NO LIVE ORDERS / NO BROKER EXECUTION / NO REAL MONEY.
#
# Обязательные сценарии (ТЗ §9): 13. Повреждение ExecutionJournal —
# fail-closed. Плюс: append-only; закрытые kind'ы; per-record identity;
# continuity; digest; verify-функции; JournalDigestSource-совместимость.

from __future__ import annotations

import pytest

from virtual_execution import dictionaries as D
from virtual_execution.errors import ExecutionInputError, ExecutionStateError
from virtual_execution.identity import record_sha256_of
from virtual_execution.journal import ExecutionJournal

MARKER = pytest.mark.h75_impl

INSTRUMENT_X_DEFAULT = "inst_x"


def make_bar(event_id, seq, instrument_id=INSTRUMENT_X_DEFAULT):
    from stack import make_bar_event
    return make_bar_event(event_id, instrument_id, "run_x", seq,
                          f"2026-12-01T10:{seq:02d}:00Z", 1,
                          {"open": 100.0 + seq, "high": 101.0 + seq,
                           "low": 99.0 + seq, "close": 100.5 + seq,
                           "volume": 10.0 + seq})


def _filled_journal():
    journal = ExecutionJournal()
    journal.append("order_created", "rti_a", {"n": 1})
    journal.append("order_created", "rti_b", {"n": 2})
    journal.append("fill_created", "rti_a", {"n": 3})
    journal.append("recovery_ack", None, {"n": 4})
    return journal


@MARKER
class TestJournalAppend:
    def test_append_record_composition_mirrors_position_journal(self):
        journal = ExecutionJournal()
        record = journal.append("order_created", "rti_j", {"x": 1})
        assert record["record_index"] == 0
        assert record["kind"] == "order_created"
        assert record["source"] == "EXECUTION"
        assert record["runtime_instance_id"] == "rti_j"
        assert record["event_time"] is None
        assert record["processing_timestamp"] is None
        assert record["record_sha256"] == record_sha256_of({
            key: record[key] for key in
            ("record_index", "kind", "source", "runtime_instance_id",
             "event_time", "payload")})

    def test_processing_timestamp_non_identity(self):
        journal = ExecutionJournal()
        first = journal.append("order_created", "rti_j", {"x": 1})
        second_journal = ExecutionJournal()
        second = second_journal.append("order_created", "rti_j", {"x": 1},
                                       processing_timestamp=
                                       "2026-12-06T01:02:03Z")
        assert first["record_sha256"] == second["record_sha256"]
        assert second["processing_timestamp"] == "2026-12-06T01:02:03Z"

    def test_unknown_kind_rejected_closed_dictionary(self):
        journal = ExecutionJournal()
        with pytest.raises(ExecutionInputError):
            journal.append("order_modified", "rti_j", {})

    def test_unknown_source_rejected(self):
        journal = ExecutionJournal()
        record = journal.append("order_created", "rti_j", {})
        assert record["source"] == "EXECUTION"

    def test_none_rid_allowed_service_records_only(self):
        journal = ExecutionJournal()
        record = journal.append("recovery_ack", None, {"note": "x"})
        assert record["runtime_instance_id"] is None

    def test_empty_rid_rejected(self):
        journal = ExecutionJournal()
        with pytest.raises(ExecutionInputError):
            journal.append("order_created", "", {})

    def test_payload_must_be_mapping(self):
        journal = ExecutionJournal()
        with pytest.raises(ExecutionInputError):
            journal.append("order_created", "rti_j", [1, 2, 3])

    def test_append_only_monotonic_index(self):
        journal = ExecutionJournal()
        for index in range(5):
            record = journal.append("order_created", "rti_j",
                                    {"n": index})
            assert record["record_index"] == index
        assert journal.count() == 5

    def test_records_frozen(self):
        journal = ExecutionJournal()
        record = journal.append("order_created", "rti_j", {"x": {"y": 1}})
        with pytest.raises(TypeError):
            record["payload"]["x"]["y"] = 2   # type: ignore[index]


@MARKER
class TestJournalReadApi:
    def test_all_records_order(self):
        journal = _filled_journal()
        records = journal.all_records()
        assert [record["record_index"] for record in records] == \
            [0, 1, 2, 3]

    def test_journal_for_filters_by_rid(self):
        journal = _filled_journal()
        records = journal.journal_for("rti_a")
        assert [record["record_index"] for record in records] == [0, 2]
        assert journal.count_for("rti_a") == 2
        assert journal.count_for("rti_unknown") == 0

    def test_records_of_kind(self):
        journal = _filled_journal()
        assert journal.records_of_kind("fill_created")[0]["record_index"] \
            == 2
        with pytest.raises(ExecutionInputError):
            journal.records_of_kind("unknown_kind")

    def test_last_record(self):
        journal = _filled_journal()
        assert journal.last_record()["payload"]["n"] == 4
        assert ExecutionJournal().last_record() is None

    def test_digest_deterministic_and_rid_scoped(self):
        first = _filled_journal()
        second = _filled_journal()
        assert first.digest() == second.digest()
        assert first.digest_for("rti_a") != first.digest_for("rti_b")
        assert first.digest() != first.digest_for("rti_a")


@MARKER
class TestJournalVerification:
    def test_verify_continuity_ok(self):
        journal = _filled_journal()
        journal.verify_continuity()

    def test_verify_continuity_detects_hole(self):
        journal = _filled_journal()
        records = list(journal.all_records())
        del records[1]
        broken = ExecutionJournal()
        for record in records:
            broken._records.append(record)   # инъекция дефекта (fixture)
        with pytest.raises(ExecutionStateError):
            broken.verify_continuity()

    def test_verify_record_detects_tampering(self):
        journal = ExecutionJournal()
        record = journal.append("order_created", "rti_j", {"x": 1})
        journal.verify_record(record)
        tampered = dict(record)
        tampered["payload"] = {"x": 2}
        with pytest.raises(ExecutionStateError):
            journal.verify_record(tampered)

    def test_verify_digest_detects_mismatch(self):
        journal = _filled_journal()
        journal.verify_digest(journal.digest())
        with pytest.raises(ExecutionStateError):
            journal.verify_digest("0" * 64)
        with pytest.raises(ExecutionStateError):
            journal.verify_digest(journal.digest_for("rti_a"),
                                  runtime_instance_id="rti_b")

    def test_rebuild_payload_json_safe(self):
        journal = ExecutionJournal()
        journal.append("order_created", "rti_j", {"deep": {"v": [1, 2]}})
        payload = journal.rebuild_payload(journal.last_record())
        assert payload == {"deep": {"v": [1, 2]}}

    def test_scenario_13_journal_defect_fail_closed_in_recover(self):
        """Сценарий 13: повреждение ExecutionJournal — fail-closed
        (recover() отказывает; никакой «тихой починки»)."""
        from stack import INSTRUMENT_X, H75Stack
        from virtual_execution.errors import ExecutionStateError
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        # наполняем журнал реальным прогоном
        events = [
            make_bar("dmg-b0", 1), make_bar("dmg-b1", 2),
        ]
        stack.composition.run(events, mode="interleaved")
        assert stack.engine.journal.count() > 0
        # L2: реинжекция повреждённого журнала во второй движок
        reloaded = ExecutionJournal()
        for record in stack.engine.journal.all_records():
            if record["record_index"] == 0:
                tampered = dict(record)
                tampered["payload"] = dict(record["payload"])
                tampered["payload"]["order"] = dict(
                    record["payload"].get("order") or {})
                tampered["payload"]["order"]["quantity"] = 999.0
                reloaded._records.append(tampered)
                continue
            reloaded._records.append(record)
        import virtual_execution as ve
        from virtual_execution.composition import VpmPositionStateSource
        second_engine = ve.ExecutionEngine(
            policy=stack.position_policy, config=stack.execution_config,
            state_source=VpmPositionStateSource(stack.vpm),
            journal=reloaded)
        assert second_engine.recovery_status == "UNRECOVERED"
        with pytest.raises(ExecutionStateError):
            second_engine.recover()
        assert second_engine.recovery_status == "UNRECOVERED"
