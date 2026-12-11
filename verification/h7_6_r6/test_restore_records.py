# verification/h7_6_r6/test_restore_records.py
# SAMSUNG V4 CORE — H7.6 — R6 — КОНТРАКТ C-1 RESTORE_RECORDS (OD-NEW-3)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Обязательные случаи (план R6/R7 §10.1; документ 6 §R6 acceptance;
# документ 4 §4; ТЗ R6 §6):
#   * восстановление КАЖДОГО из трёх журналов (РЕАЛЬНЫЕ verbatim-записи
#     реальных прогонов H7.5/H7.4 — корпус conftest; прецедент glue
#     Stage 3);
#   * пустой журнал; отказ на непустом (RestoreRefusedError);
#   * отказ при digest mismatch (RestoreDigestError — подмена payload,
#     подмена record_sha256, перестановка записей);
#   * отказ при нарушении continuity/смежности (RestoreRefusedError);
#   * отсутствие частичной инъекции при ошибке (состояние журнала не
#     меняется);
#   * verbatim preservation (все 8 полей; processing_timestamp verbatim);
#   * immutable/deep-freeze семантики (те же, что у append);
#   * порядок record_index сохраняется; перенумерация отсутствует;
#   * повторный restore в непустой журнал запрещён;
#   * expected_digest (сверка после восстановления; pre-injection
#     отказ при некорректном якоре);
#   * валидация identical to append (закрытые словари kind/source);
#   * исходное значение record_sha256 не подменяется пересчитанным.
#
# Дефекты инъекции в журналы-двойники невозможны: инъекция идёт
# РОВНО через публичный restore_records (приватная инъекция
# _records.append в этих тестах не используется).

import pytest

import audit_ledger
import virtual_execution as ve
import virtual_position as vp
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.canonical import (
    canonical_sha256,
)
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.immutability import (
    jsonable_copy,
)

from audit_ledger.journal import (
    AuditJournal,
    RestoreDigestError as AJDigestError,
    RestoreRefusedError as AJRefusedError,
    journal_record_identity_payload,
)
from virtual_execution.journal import (
    ExecutionJournal,
    RestoreDigestError as EJDigestError,
    RestoreRefusedError as EJRefusedError,
)
from virtual_execution.identity import (
    record_identity_payload as ej_record_identity_payload,
)
from virtual_position.journal import (
    PositionJournal,
    RestoreDigestError as PJDigestError,
    RestoreRefusedError as PJRefusedError,
    record_identity_payload as pj_record_identity_payload,
)

MARKER = pytest.mark.h7_6_r6


def _mutable(record):
    """Рабочая (модифицируемая) копия frozen-записи для негативных
    вариантов (сами журналы-источники не изменяются)."""
    return jsonable_copy(record)


# --- PJ -----------------------------------------------------------------

@MARKER
class TestRestoreRecordsPositionJournal:
    def test_restore_real_records_verbatim_order_and_count(self,
                                                           corpus_main):
        """Восстановление РЕАЛЬНЫХ записей PJ: порядок, счётчик,
        verbatim-равенство всех 8 полей, digest совпадает с живым
        append-воспроизведением."""
        records = list(corpus_main.all_records.pj)
        assert records
        journal = PositionJournal()
        journal.restore_records(records)
        assert journal.count() == len(records)
        restored = journal.all_records()
        for position, (source, target) in enumerate(
                zip(records, restored)):
            assert jsonable_copy(source) == jsonable_copy(target), (
                f"verbatim-нарушение на позиции {position}")
            assert target["record_index"] == position
        # digest() восстановления == digest() живого воспроизведения
        # через публичный append (формулы слоя не изменяются)
        live = PositionJournal()
        for record in records:
            live.append(record["kind"], record["source"],
                        record["runtime_instance_id"],
                        jsonable_copy(record["payload"]),
                        event_time=record["event_time"],
                        processing_timestamp=record[
                            "processing_timestamp"])
        assert live.digest() == journal.digest()
        assert live.count() == journal.count()

    def test_restore_deep_freeze_and_immutability(self, corpus_main):
        """Deep-freeze/immutable: восстановленные записи — frozen
        Mapping-формы; мутация невозможна (те же семантики, что у
        append)."""
        records = list(corpus_main.all_records.pj)
        journal = PositionJournal()
        journal.restore_records(records)
        for record in journal.all_records():
            with pytest.raises(TypeError):
                record["payload"]["__injected__"] = True
            with pytest.raises(TypeError):
                record["record_index"] = 99

    def test_refusal_on_nonempty_and_repeat(self, corpus_main):
        """Непустой журнал → RestoreRefusedError; повторный restore
        запрещён; состояние журнала после отказа не меняется."""
        records = list(corpus_main.all_records.pj)
        journal = PositionJournal()
        journal.restore_records(records)
        before = jsonable_copy(list(journal.all_records()))
        with pytest.raises(PJRefusedError):
            journal.restore_records(records)
        with pytest.raises(PJRefusedError):
            journal.restore_records([])
        assert jsonable_copy(list(journal.all_records())) == before

    def test_digest_mismatch_payload_substitution_no_partial_injection(
            self, corpus_main):
        """Подмена payload при stale record_sha256 → RestoreDigestError;
        частичная инъекция запрещена — журнал остаётся пустым."""
        records = [_mutable(r) for r in corpus_main.all_records.pj]
        victim = records[1]
        payload = dict(victim["payload"])
        for key in payload:
            if isinstance(payload[key], (int, float)) and \
                    not isinstance(payload[key], bool):
                payload[key] = payload[key] + 1
                break
        else:  # pragma: no cover — структура перехода всегда несёт числа
            pytest.fail("payload перехода не содержит числового поля")
        victim["payload"] = payload
        journal = PositionJournal()
        with pytest.raises(PJDigestError):
            journal.restore_records(records)
        assert journal.count() == 0
        assert journal.all_records() == ()

    def test_digest_mismatch_record_sha256_field(self, corpus_main):
        """Подмена значения поля record_sha256 (payload не тронут) →
        RestoreDigestError; исходное значение не подменяется
        пересчитанным."""
        records = [_mutable(r) for r in corpus_main.all_records.pj]
        records[0]["record_sha256"] = "f" * 64
        journal = PositionJournal()
        with pytest.raises(PJDigestError):
            journal.restore_records(records)
        assert journal.count() == 0
        assert records[0]["record_sha256"] == "f" * 64

    def test_continuity_hole_duplicate_and_reorder_refused(
            self, corpus_main):
        """Нарушение смежности: дыра, дубликат, перестановка —
        RestoreRefusedError; никакой перенумерации/сортировки; журнал
        пуст после отказа."""
        base = [_mutable(r) for r in corpus_main.all_records.pj]
        hole = [dict(r) for r in base[1:]]
        journal = PositionJournal()
        with pytest.raises(PJRefusedError):
            journal.restore_records(hole)
        assert journal.count() == 0
        duplicate = [dict(r) for r in base[:3]]
        duplicate[2] = dict(base[1])
        with pytest.raises(PJRefusedError):
            journal.restore_records(duplicate)
        assert journal.count() == 0
        swapped = [dict(r) for r in base[:3]]
        swapped[0], swapped[1] = swapped[1], swapped[0]
        with pytest.raises(PJRefusedError):
            journal.restore_records(swapped)
        assert journal.count() == 0

    def test_envelope_and_dictionary_refusals(self, corpus_main):
        """Огибающая (ровно 8 полей), закрытые словари kind/source,
        типы полей — RestoreRefusedError (валидация identical to
        append)."""
        base = [_mutable(r) for r in corpus_main.all_records.pj]
        journal = PositionJournal()
        missing = dict(base[0])
        missing.pop("processing_timestamp")
        with pytest.raises(PJRefusedError):
            journal.restore_records([missing])
        unknown = dict(base[0])
        unknown["unexpected_field"] = 1
        with pytest.raises(PJRefusedError):
            journal.restore_records([unknown])
        bad_kind = dict(base[0])
        bad_kind["kind"] = "transition-0001"
        with pytest.raises(PJRefusedError):
            journal.restore_records([bad_kind])
        bad_source = dict(base[0])
        bad_source["source"] = "UNKNOWN_SOURCE"
        with pytest.raises(PJRefusedError):
            journal.restore_records([bad_source])
        bad_index = dict(base[0])
        bad_index["record_index"] = "0"
        with pytest.raises(PJRefusedError):
            journal.restore_records([bad_index])
        bad_payload = dict(base[0])
        bad_payload["payload"] = "not-a-mapping"
        with pytest.raises(PJRefusedError):
            journal.restore_records([bad_payload])
        assert journal.count() == 0

    def test_expected_digest_pre_injection_and_post_restore(
            self, corpus_main):
        """expected_digest: корректный якорь → успех; некорректный →
        RestoreDigestError ДО инъекции (журнал пуст); верbatim-якорь
        совпадает с digest() живого append-воспроизведения."""
        records = list(corpus_main.all_records.pj)
        live = PositionJournal()
        for record in records:
            live.append(record["kind"], record["source"],
                        record["runtime_instance_id"],
                        jsonable_copy(record["payload"]),
                        event_time=record["event_time"],
                        processing_timestamp=record[
                            "processing_timestamp"])
        journal = PositionJournal()
        journal.restore_records(records, expected_digest=live.digest())
        assert journal.count() == len(records)
        assert journal.digest() == live.digest()
        empty = PositionJournal()
        with pytest.raises(PJDigestError):
            empty.restore_records(records,
                                  expected_digest="0" * 64)
        assert empty.count() == 0

    def test_processing_timestamp_verbatim_outside_identity(
            self, corpus_main):
        """processing_timestamp принимается verbatim (V-9=B, вне
        identity): записи с идентичной identity-частью, но РАЗНЫМИ
        метками имеют ОДИНАКОВЫЙ record_sha256 и ОДИНАКОВЫЙ digest
        журнала, а метки восстанавливаются verbatim (никакой
        нормализации)."""
        original = _mutable(corpus_main.all_records.pj[0])
        variant = dict(original)
        variant["processing_timestamp"] = "2099-12-31T23:59:59Z"
        assert variant["record_sha256"] == original["record_sha256"]
        journal_original = PositionJournal()
        journal_original.restore_records([original])
        journal_variant = PositionJournal()
        journal_variant.restore_records([variant])
        assert journal_original.digest() == journal_variant.digest()
        restored = journal_variant.all_records()
        assert restored[0]["processing_timestamp"] == \
            "2099-12-31T23:59:59Z"
        assert jsonable_copy(restored[0]["payload"]) == \
            jsonable_copy(original["payload"])

    def test_restore_refused_errors_are_journal_dictionary_errors(self):
        """RestoreRefusedError/RestoreDigestError — позиции закрытого
        словаря документ 4 §6 в семантике журнального словаря
        (наследуют PositionStateError; никаких новых H76-кодов)."""
        from virtual_position.errors import PositionStateError
        assert issubclass(PJRefusedError, PositionStateError)
        assert issubclass(PJDigestError, PositionStateError)


# --- EJ -----------------------------------------------------------------

@MARKER
class TestRestoreRecordsExecutionJournal:
    def test_restore_real_records_original_order(self, corpus_main):
        """Восстановление РЕАЛЬНЫХ записей EJ СТРОГО в исходном порядке
        конкатенации (Stage 0 §5 Correction B): порядок, счётчик,
        verbatim, digest == живому append-воспроизведению."""
        records = list(corpus_main.all_records.ej)
        assert records
        journal = ExecutionJournal()
        journal.restore_records(records)
        assert journal.count() == len(records)
        for position, (source, target) in enumerate(
                zip(records, journal.all_records())):
            assert jsonable_copy(source) == jsonable_copy(target)
            assert target["record_index"] == position
        live = ExecutionJournal()
        for record in records:
            live.append(record["kind"], record["runtime_instance_id"],
                        jsonable_copy(record["payload"]),
                        event_time=record["event_time"],
                        processing_timestamp=record[
                            "processing_timestamp"])
        assert live.digest() == journal.digest()

    def test_order_violation_caught_by_record_sha256(self, corpus_main):
        """Нарушение исходного порядка EJ: содержимое двух записей
        переставлено при сохранении record_index (self-согласованный
        сегмент): record_sha256 связывает record_index с содержимым →
        RestoreDigestError; restore никакой пересортировки не
        выполняет; журнал пуст."""
        records = [_mutable(r) for r in corpus_main.all_records.ej]
        swapped = [dict(r) for r in records]
        swapped[0]["payload"], swapped[1]["payload"] = \
            swapped[1]["payload"], swapped[0]["payload"]
        swapped[0]["record_sha256"], swapped[1]["record_sha256"] = \
            swapped[1]["record_sha256"], swapped[0]["record_sha256"]
        journal = ExecutionJournal()
        with pytest.raises(EJDigestError):
            journal.restore_records(swapped)
        assert journal.count() == 0
        # отказ ДО инъекции: перестановка хвоста тоже не инжектируется
        # частично
        tail_swapped = [dict(r) for r in records]
        tail_swapped[-1]["payload"], tail_swapped[-2]["payload"] = \
            tail_swapped[-2]["payload"], tail_swapped[-1]["payload"]
        tail_swapped[-1]["record_sha256"], \
            tail_swapped[-2]["record_sha256"] = \
            tail_swapped[-2]["record_sha256"], \
            tail_swapped[-1]["record_sha256"]
        journal2 = ExecutionJournal()
        with pytest.raises(EJDigestError):
            journal2.restore_records(tail_swapped)
        assert journal2.count() == 0

    def test_refusal_on_nonempty_and_dictionary(self, corpus_main):
        """Непустой EJ → RestoreRefusedError; kind вне закрытого
        словаря / source != "EXECUTION" → RestoreRefusedError."""
        records = list(corpus_main.all_records.ej)
        journal = ExecutionJournal()
        journal.restore_records(records)
        with pytest.raises(EJRefusedError):
            journal.restore_records(records)
        fresh = ExecutionJournal()
        bad_kind = dict(_mutable(records[0]))
        bad_kind["kind"] = "not_an_execution_kind"
        with pytest.raises(EJRefusedError):
            fresh.restore_records([bad_kind])
        fresh2 = ExecutionJournal()
        bad_source = dict(_mutable(records[0]))
        bad_source["source"] = "SIGNAL"
        with pytest.raises(EJRefusedError):
            fresh2.restore_records([bad_source])

    def test_continuity_and_envelope_refused(self, corpus_main):
        """Дыра/дубль record_index и нарушение 8-полевой огибающей →
        RestoreRefusedError; частичная инъекция отсутствует."""
        base = [_mutable(r) for r in corpus_main.all_records.ej]
        journal = ExecutionJournal()
        with pytest.raises(EJRefusedError):
            journal.restore_records([dict(r) for r in base[1:]])
        duplicate = [dict(r) for r in base[:3]]
        duplicate[2] = dict(base[1])
        with pytest.raises(EJRefusedError):
            journal.restore_records(duplicate)
        unknown = dict(base[0])
        unknown["unexpected_field"] = 1
        with pytest.raises(EJRefusedError):
            journal.restore_records([unknown])
        assert journal.count() == 0

    def test_expected_digest_mismatch_refused_before_injection(
            self, corpus_main):
        records = list(corpus_main.all_records.ej)
        journal = ExecutionJournal()
        with pytest.raises(EJDigestError):
            journal.restore_records(records,
                                    expected_digest="0" * 64)
        assert journal.count() == 0

    def test_restore_errors_are_journal_dictionary_errors(self):
        from virtual_execution.errors import ExecutionStateError
        assert issubclass(EJRefusedError, ExecutionStateError)
        assert issubclass(EJDigestError, ExecutionStateError)


# --- AJ -----------------------------------------------------------------

@MARKER
class TestRestoreRecordsAuditJournal:
    def test_restore_real_chain_verbatim_and_digest(self, corpus_main):
        """Восстановление РЕАЛЬНОЙ chain AJ (glue-доставка): verbatim,
        порядок, digest == живому append-воспроизведению."""
        records = list(corpus_main.all_records.aj)
        assert records
        journal = AuditJournal()
        journal.restore_records(records)
        assert journal.count() == len(records)
        for position, (source, target) in enumerate(
                zip(records, journal.all_records())):
            assert jsonable_copy(source) == jsonable_copy(target)
            assert target["record_index"] == position
        live = AuditJournal()
        for record in records:
            live.append(kind=record["kind"],
                        runtime_instance_id=record["runtime_instance_id"],
                        event_time=record["event_time"],
                        payload=jsonable_copy(record["payload"]),
                        processing_timestamp=record[
                            "processing_timestamp"])
        assert live.digest() == journal.digest()

    def test_ledger_recovery_over_restored_journal(self, corpus_main):
        """Восстановленный AJ — самодостаточен для публичного
        ledger.recover(): chain от genesis, run_identity бит-в-бит,
        реестры пересобраны, recovery_status == RECOVERED (AJ не
        реконструируется из EJ — L-21; восстановление только из
        собственного журнала)."""
        records = list(corpus_main.all_records.aj)
        journal = AuditJournal()
        journal.restore_records(records)
        ledger = audit_ledger.AuditLedger(
            run_identity=corpus_main.run_identity,
            policy=corpus_main.audit_policy, journal=journal)
        ledger.recover()
        assert ledger.recovery_status == "RECOVERED"
        report = ledger.verify_chain()
        assert report.status == "VERIFIED"

    def test_refusal_on_nonempty(self, corpus_main):
        records = list(corpus_main.all_records.aj)
        journal = AuditJournal()
        journal.restore_records(records)
        with pytest.raises(AJRefusedError):
            journal.restore_records(records)
        with pytest.raises(AJRefusedError):
            journal.restore_records([])

    def test_digest_mismatch_no_partial_injection(self, corpus_main):
        records = [_mutable(r) for r in corpus_main.all_records.aj]
        payload = dict(records[1]["payload"])
        payload["audit_index"] = payload["audit_index"] + 100
        records[1]["payload"] = payload
        journal = AuditJournal()
        with pytest.raises(AJDigestError):
            journal.restore_records(records)
        assert journal.count() == 0

    def test_continuity_envelope_dictionary_refused(self, corpus_main):
        base = [_mutable(r) for r in corpus_main.all_records.aj]
        journal = AuditJournal()
        with pytest.raises(AJRefusedError):
            journal.restore_records([dict(r) for r in base[1:]])
        duplicate = [dict(r) for r in base[:3]]
        duplicate[2] = dict(base[1])
        with pytest.raises(AJRefusedError):
            journal.restore_records(duplicate)
        unknown = dict(base[0])
        unknown["unexpected_field"] = 1
        with pytest.raises(AJRefusedError):
            journal.restore_records([unknown])
        bad_source = dict(base[0])
        bad_source["source"] = "EXECUTION"
        with pytest.raises(AJRefusedError):
            journal.restore_records([bad_source])
        bad_kind = dict(base[0])
        bad_kind["kind"] = "not_an_audit_kind"
        with pytest.raises(AJRefusedError):
            journal.restore_records([bad_kind])
        assert journal.count() == 0

    def test_expected_digest_mismatch_refused(self, corpus_main):
        records = list(corpus_main.all_records.aj)
        journal = AuditJournal()
        with pytest.raises(AJDigestError):
            journal.restore_records(records, expected_digest="0" * 64)
        assert journal.count() == 0

    def test_restore_errors_are_journal_dictionary_errors(self):
        from audit_ledger.errors import AuditStateError
        assert issubclass(AJRefusedError, AuditStateError)
        assert issubclass(AJDigestError, AuditStateError)


# --- общие свойства C-1 ---------------------------------------------------

@MARKER
class TestRestoreRecordsCommonContract:
    def test_empty_sequence_restore_is_legal(self):
        """Пустая последовательность в пустой журнал — легальна
        (нулевая история; RECOVERED_EMPTY-путь N5 при K=0)."""
        for journal in (PositionJournal(), ExecutionJournal(),
                        AuditJournal()):
            journal.restore_records([])
            assert journal.count() == 0

    def test_non_sequence_input_refused(self):
        for journal in (PositionJournal(), ExecutionJournal(),
                        AuditJournal()):
            refused = _refused_type(journal)
            with pytest.raises(refused):
                journal.restore_records(None)
            with pytest.raises(refused):
                journal.restore_records(42)
            with pytest.raises(refused):
                journal.restore_records("records")

    def test_no_renumbering_index_stays_verbatim(self, corpus_main):
        """Индексы не перенумеровываются: restore_records сохраняет
        record_index входных записей verbatim (валидация смежности не
        равна подмене значений)."""
        records = [_mutable(r) for r in corpus_main.all_records.pj]
        journal = PositionJournal()
        journal.restore_records(records)
        for position, record in enumerate(journal.all_records()):
            assert record["record_index"] == position
            assert record["record_index"] == \
                records[position]["record_index"]


def _refused_type(journal):
    """Класс RestoreRefusedError журнала-владельца (по типу журнала)."""
    if isinstance(journal, PositionJournal):
        return PJRefusedError
    if isinstance(journal, ExecutionJournal):
        return EJRefusedError
    return AJRefusedError
