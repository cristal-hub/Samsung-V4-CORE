# audit_ledger/tests/al_test_helpers.py
# SAMSUNG V4 — STAGE H.7.4 IMPLEMENTATION. Тестовые фабрики Audit Ledger.
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY /
# READ_ONLY / RESEARCH_ONLY / VIRTUAL_EXECUTION_ONLY.
#
# Fixture-политика: НИКАКИХ mock-объектов, подменяющих проверяемую
# бизнес-логику Ledger'а. Контролируемые тестовые источники реализуют
# РЕАЛЬНЫЕ публичные протоколы: JournalDigestSource (PUBLIC_API §4),
# протокол AuditJournal (AL-2), digest-only протокол H.6. Записи слоёв
# создаются через ПУБЛИЧНЫЕ append() реальных журналов принятых
# пакетов (формы verbatim [ФАКТ]).

from __future__ import annotations

from typing import Any, Callable, List, Mapping, Optional, Tuple

from validators.canonical import canonical_sha256
from validators.immutability import jsonable_copy

import audit_ledger as al
from audit_ledger.journal import journal_record_identity_payload
from audit_ledger.model import compute_audit_sha256

from conftest import (
    DECISION_SHA_10,
    DEF_SHA_10,
    PROFILE_HASH_10,
    POSITION_CONFIG_SHA_10,
    POSITION_ID_10,
    RID,
    RUN_ID,
    SIGNAL_SHA_10,
    TRANSITION_SHA_10,
    VERDICT_SHA_10,
)


# --- §10 OPENED-переход (as_dict-форма; AUDIT_RECORD_MODEL §10) -----------

def make_transition_payload(*, processing_timestamp:
                            str = "2026-12-04T10:00:03Z",
                            event_id: str = "evt-2026-12-04-0007",
                            transition_sha256: str = TRANSITION_SHA_10,
                            position_id: str = POSITION_ID_10,
                            ) -> dict:
    return {
        "transition_kind": "OPENED",
        "runtime_instance_id": RID,
        "execution_run_id": RUN_ID,
        "instrument_id": "DEMO_FUT",
        "definition_sha256": DEF_SHA_10,
        "profile_hash": PROFILE_HASH_10,
        "position_id": position_id,
        "position_key_sha256": None,
        "position_seq": 1,
        "decision_sha256": DECISION_SHA_10,
        "signal_sha256": SIGNAL_SHA_10,
        "verdict_sha256": VERDICT_SHA_10,
        "event_id": event_id,
        "event_type": None,
        "sequence_number": 7,
        "stream_epoch": 3,
        "state_version_after": 1,
        "before_state": None,
        "after_state": {"status": "OPEN", "remaining_qty": 1.0,
                        "avg_entry_price": 101.5, "accrued_entry_fee": 0.0,
                        "fees_paid_total": 0.0, "realized_pnl": 0.0},
        "qty_delta": 1.0,
        "price": 101.5,
        "price_basis": "OWNER_EXPLICIT",
        "execution_price_sha256": None,
        "fees_amount": 0.0,
        "realized_pnl_delta": None,
        "pnl_unresolved": False,
        "position_policy_version": "pp_v1_demo",
        "position_config_sha256": POSITION_CONFIG_SHA_10,
        "data_unavailable_reason": None,
        "rejection_reason": None,
        "watermark_after": {"applied": [3, 1], "confirmed": [3, 1],
                            "reset_version_anchor": None},
        "transition_sha256": transition_sha256,
        "processing_timestamp": processing_timestamp,
    }


def make_position_record(*, record_index: int = 7,
                         payload: Optional[Mapping] = None,
                         event_time: str = "2026-12-04T10:00:00Z",
                         processing_timestamp:
                         str = "2026-12-04T10:00:04Z") -> dict:
    """Полная запись журнала слоя POSITION (форма [ФАКТ
    virtual_position/journal.py]; source=SIGNAL для OPENED — [ФАКТ
    manager.py]; PHASE 1.3 №1-с)."""
    transition = dict(payload) if payload is not None \
        else make_transition_payload()
    record_sha256 = canonical_sha256({
        "record_index": record_index,
        "kind": "transition",
        "source": "SIGNAL",
        "runtime_instance_id": RID,
        "event_time": event_time,
        "payload": transition,
    })
    return {
        "record_index": record_index,
        "kind": "transition",
        "source": "SIGNAL",
        "runtime_instance_id": RID,
        "event_time": event_time,
        "payload": transition,
        "record_sha256": record_sha256,
        "processing_timestamp": processing_timestamp,
    }


# --- записи прочих слоёв (реальные журналы; минимальные валидные
# --- payload-формы с якорями закрытой таблицы §5) -------------------------

def make_signal_record(signal_journal, *, record_payload: Optional[Mapping]
                       = None, rid: str = RID,
                       processing_timestamp: Optional[str] = None) -> dict:
    """запись SignalJournal kind="signal" (публичный append; форма
    four-field [ФАКТ signal_interpretation/journal.py])."""
    payload = dict(record_payload) if record_payload is not None else {
        "event_id": "evt-2026-12-04-0007",
        "decision_sha256": DECISION_SHA_10,
        "signal_sha256": SIGNAL_SHA_10,
        "stream_epoch": 3,
    }
    return dict(signal_journal.append(
        kind="signal", runtime_instance_id=rid, payload=payload,
        processing_timestamp=processing_timestamp))


def make_risk_record(risk_journal, *, record_payload: Optional[Mapping]
                     = None, rid: str = RID,
                     processing_timestamp: Optional[str] = None) -> dict:
    payload = dict(record_payload) if record_payload is not None else {
        "event_id": "evt-2026-12-04-0007",
        "decision_sha256": DECISION_SHA_10,
        "verdict_sha256": VERDICT_SHA_10,
        "stream_epoch": 3,
    }
    return dict(risk_journal.append(
        kind="verdict", runtime_instance_id=rid, payload=payload,
        processing_timestamp=processing_timestamp))


def make_reader_record(reader_journal, *, record_payload: Optional[Mapping]
                       = None, rid: str = RID, event_time:
                       str = "2026-12-04T10:00:00Z",
                       processing_timestamp: Optional[str] = None) -> dict:
    payload = dict(record_payload) if record_payload is not None else {
        "event_id": "evt-2026-12-04-0007",
        "decision_sha256": DECISION_SHA_10,
        "stream_epoch": 3,
    }
    return dict(reader_journal.append(
        kind="decision", source="INLINE", runtime_instance_id=rid,
        payload=payload, event_time=event_time,
        processing_timestamp=processing_timestamp))


def make_layer_reset_record(signal_journal, *, rid: str = RID,
                            stream_epoch_after: int = 4,
                            event_id: Optional[str] = "evt-reset-1",
                            processing_timestamp:
                            Optional[str] = None) -> dict:
    """запись kind="reset" слоя SIGNAL (DC-2-якорь:
    event_id/stream_epoch_after — закрытая таблица §5)."""
    payload = {"event_id": event_id,
               "stream_epoch_after": stream_epoch_after}
    return dict(signal_journal.append(
        kind="reset", runtime_instance_id=rid, payload=payload,
        processing_timestamp=processing_timestamp))


# --- контролируемые источники (реальные публичные протоколы) --------------

class JournalDigestSourceStub:
    """Контролируемый источник сверки: РЕАЛИЗУЕТ публичный протокол
    JournalDigestSource (PUBLIC_API §4) поверх заданных записей и
    заданных digest/count-ответов. НЕ подменяет логику Ledger'а —
    только фиксирует вход. Имя класса НЕ входит в реестр имён реальных
    журналов → атрибуция слоя идёт по записям (reconcile.py). При
    layer=None digest() вычисляется РОВНО по контрактной композиции
    источника (HASH_CHAIN §6.1) через record_identity_for_digest."""

    def __init__(self, records: Tuple[Mapping, ...], *,
                 layer: Optional[str] = None,
                 digest_value: Optional[str] = None,
                 digest_for_values: Optional[Mapping] = None,
                 count_value: Optional[int] = None,
                 count_for_values: Optional[Mapping] = None,
                 fail_methods: Tuple[str, ...] = ()) -> None:
        self._records = tuple(jsonable_copy(list(records)))
        self._layer = layer
        self._digest_value = digest_value
        self._digest_for_values = dict(digest_for_values or {})
        self._count_value = count_value
        self._count_for_values = dict(count_for_values or {})
        self._fail_methods = tuple(fail_methods)
        self.calls: List[str] = []

    def _record(self, name: str) -> None:
        self.calls.append(name)
        if name in self._fail_methods:
            raise RuntimeError(f"controlled source failure: {name}")

    def _composition_digest(self, runtime_instance_id:
                            Optional[str]) -> str:
        from audit_ledger.reconcile import record_identity_for_digest
        selected = [record for record in self._records
                    if runtime_instance_id is None or
                    record.get("runtime_instance_id")
                    == runtime_instance_id]
        return canonical_sha256([
            record_identity_for_digest(self._layer, record)
            for record in selected])

    def all_records(self) -> Tuple[Mapping, ...]:
        self._record("all_records")
        return self._records

    def count(self) -> int:
        self._record("count")
        if self._count_value is not None:
            return self._count_value
        return len(self._records)

    def count_for(self, runtime_instance_id: str) -> int:
        self._record("count_for")
        if runtime_instance_id in self._count_for_values:
            return self._count_for_values[runtime_instance_id]
        return sum(1 for record in self._records
                   if record.get("runtime_instance_id")
                   == runtime_instance_id)

    def digest(self) -> str:
        self._record("digest")
        if self._digest_value is not None:
            return self._digest_value
        return self._composition_digest(None)

    def digest_for(self, runtime_instance_id: str) -> str:
        self._record("digest_for")
        if runtime_instance_id in self._digest_for_values:
            return self._digest_for_values[runtime_instance_id]
        return self._composition_digest(runtime_instance_id)


class SpyJournalDigestSource:
    """Шпион поверх РЕАЛЬНОГО журнала: делегирует РЕАЛЬНЫМ публичным
    методам и фиксирует имена вызовов (группа G: Ledger вызывает
    ТОЛЬКО документированные методы; запись в слой-журналы
    отсутствует)."""

    def __init__(self, journal: Any) -> None:
        self._journal = journal
        self.calls: List[str] = []

    def _spy(self, name: str, method: Callable) -> Callable:
        def wrapped(*args, **kwargs):
            self.calls.append(name)
            return method(*args, **kwargs)
        return wrapped

    @property
    def journal(self) -> Any:
        return self._journal

    @property
    def calls_seen(self) -> Tuple[str, ...]:
        return tuple(self.calls)

    def all_records(self):
        return self._spy("all_records", self._journal.all_records)()

    def count(self):
        return self._spy("count", self._journal.count)()

    def count_for(self, runtime_instance_id: str):
        return self._spy("count_for",
                         self._journal.count_for)(runtime_instance_id)

    def digest(self):
        return self._spy("digest", self._journal.digest)()

    def digest_for(self, runtime_instance_id: str):
        return self._spy("digest_for",
                         self._journal.digest_for)(runtime_instance_id)


class DigestOnlySourceStub:
    """Контролируемый digest-only источник (публичный протокол H.6
    DecisionJournal [ФАКТ decision_journal.py]: digest/digest_for/
    count/count_for)."""

    def __init__(self, *, digest_value: str, digest_for_values:
                 Optional[Mapping] = None, count_value: int = 0,
                 count_for_values: Optional[Mapping] = None,
                 fail_methods: Tuple[str, ...] = ()) -> None:
        self._digest_value = digest_value
        self._digest_for_values = dict(digest_for_values or {})
        self._count_value = count_value
        self._count_for_values = dict(count_for_values or {})
        self._fail_methods = tuple(fail_methods)

    def _get(self, name: str):
        if name in self._fail_methods:
            raise RuntimeError(f"controlled source failure: {name}")
        return name

    def digest(self) -> str:
        self._get("digest")
        return self._digest_value

    def digest_for(self, runtime_instance_id: str) -> str:
        self._get("digest_for")
        return self._digest_for_values.get(runtime_instance_id,
                                           self._digest_value)

    def count(self) -> int:
        self._get("count")
        return self._count_value

    def count_for(self, runtime_instance_id: str) -> int:
        self._get("count_for")
        return self._count_for_values.get(runtime_instance_id,
                                          self._count_value)


class AuditableJournalView:
    """Контролируемый источник, реализующий РЕАЛЬНЫЙ публичный протокол
    AuditJournal (AL-2) поверх РЕАЛЬНОГО базового журнала. Используется
    для матрицы повреждений recover() (RESET_AND_RECOVERY §3.4) и
    BROKEN-ветки verify_chain (HASH_CHAIN §4): append делегируется
    базовому журналу (реальная запись), а все_records() может
    обслуживать повреждённые копии через арм-хук (именно они проходят
    РЕАЛЬНЫЕ проверки verify_record/verify_continuity, реализованные с
    семантикой AuditJournal)."""

    def __init__(self, journal, *, all_records_hook=None) -> None:
        self._journal = journal
        self._all_records_hook = all_records_hook

    def arm_all_records_hook(self, hook) -> None:
        self._all_records_hook = hook

    def _served(self) -> Tuple[Mapping, ...]:
        records = self._journal.all_records()
        if self._all_records_hook is not None:
            return self._all_records_hook(records)
        return records

    # --- чтение — по ОБСЛУЖИВАЕМЫМ записям ---------------------------

    def all_records(self) -> Tuple[Mapping, ...]:
        return self._served()

    def journal_for(self, runtime_instance_id: str) -> Tuple[Mapping, ...]:
        return tuple(record for record in self._served()
                     if record.get("runtime_instance_id")
                     == runtime_instance_id)

    def count(self) -> int:
        return len(self._served())

    def count_for(self, runtime_instance_id: str) -> int:
        return len(self.journal_for(runtime_instance_id))

    def digest(self) -> str:
        return canonical_sha256([
            journal_record_identity_payload(record)
            for record in self._served()])

    def digest_for(self, runtime_instance_id: str) -> str:
        return canonical_sha256([
            journal_record_identity_payload(record)
            for record in self._served()
            if record.get("runtime_instance_id")
            == runtime_instance_id])

    def last_record(self) -> Optional[Mapping]:
        served = self._served()
        if not served:
            return None
        return served[-1]

    # --- запись и верификация — РЕАЛЬНАЯ семантика -------------------

    def append(self, *, kind: str, runtime_instance_id, event_time,
               payload, processing_timestamp=None) -> Mapping:
        return self._journal.append(
            kind=kind, runtime_instance_id=runtime_instance_id,
            event_time=event_time, payload=payload,
            processing_timestamp=processing_timestamp)

    def verify_record(self, record: Mapping) -> None:
        actual = canonical_sha256(jsonable_copy(
            journal_record_identity_payload(record)))
        if record.get("record_sha256") != actual:
            raise al.AuditStateError(
                "AuditJournal: record_sha256 не соответствует записи "
                f"(record_index={record.get('record_index')!r}) — дефект "
                "журнала")

    def verify_continuity(self) -> None:
        for index, record in enumerate(self._served()):
            if record.get("record_index") != index:
                raise al.AuditStateError(
                    "AuditJournal: дыра record_index — ожидался "
                    f"{index}, получен {record.get('record_index')!r}")


# --- крафт повреждённых (но самосогласованных) записей --------------------

def rehashed_journal_record(jrec: Mapping, *, mutate_payload:
                            Optional[Callable[[Mapping], Mapping]] = None,
                            ) -> dict:
    """Копия записи журнала с мутированным payload и ПЕРЕСЧИТАННЫМИ
    journal record_sha256 И audit_sha256 (полностью самосогласованная
    «перехешированная» подделка — выявляется prev-сцепкой/реестрами, а
    не пересчётом audit_sha256)."""
    record = jsonable_copy(dict(jrec))
    if mutate_payload is not None:
        payload = jsonable_copy(dict(record["payload"]))
        payload = mutate_payload(payload)
        identity = {name: value for name, value in payload.items()
                    if name != "audit_sha256"}
        payload["audit_sha256"] = compute_audit_sha256(identity)
        record["payload"] = payload
    record["record_sha256"] = canonical_sha256(jsonable_copy(
        journal_record_identity_payload(record)))
    return record


def rehash_audit_only(jrec: Mapping, *, mutate_payload:
                      Callable[[Mapping], Mapping]) -> dict:
    """Копия записи журнала с мутированным payload и ПЕРЕСЧИТАННЫМ
    journal record_sha256, но БЕЗ пересчёта audit_sha256 — выявляется
    пересчётом audit_sha256 (AUDIT_SHA_MISMATCH)."""
    record = jsonable_copy(dict(jrec))
    payload = jsonable_copy(dict(record["payload"]))
    payload = mutate_payload(payload)
    record["payload"] = payload
    record["record_sha256"] = canonical_sha256(jsonable_copy(
        journal_record_identity_payload(record)))
    return record


def ledger_ledger_records(ledger: al.AuditLedger) -> Tuple[al.AuditRecord,
                                                           ...]:
    return tuple(record for record in ledger.audit_records()
                 if record.layer == "LEDGER")
