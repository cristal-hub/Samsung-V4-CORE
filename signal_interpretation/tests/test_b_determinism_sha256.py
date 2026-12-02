# signal_interpretation/tests/test_b_determinism_sha256.py
# SAMSUNG V4 — STAGE H.7.1. Группа B — Детерминизм и SHA-256
# (ТЗ H.7.1 §7, §14 группа B).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Проверяется: одинаковый DC-1 + одинаковая политика → одинаковый
# SignalRecord и signal_sha256; канонический JSON воспроизводим
# (независим от порядка ключей); изменение версии политики → другой
# hash; изменение ЛЮБОГО identity-поля → другой hash;
# processing/system timestamp не влияет на hash (V-9=B: полей времени
# в DC-5 нет, метка владельца — не-identity поле журнала); дайджесты
# журнала воспроизводимы.

from __future__ import annotations

import pytest

import signal_interpretation as si

import h6_test_fixtures as h6f
import h7_test_fixtures as h7f
import h71_test_fixtures as h71f
from validators.canonical import canonical_json, canonical_sha256
from validators.immutability import jsonable_copy

pytestmark = pytest.mark.infrastructure


def _signal_for_event(event_id: str, sequence_number: int):
    """Свежая среда + Reader → DC-1 → SignalRecord (реальный поток)."""
    env = h71f.attach_interpreter(h7f.make_env())
    fed = h7f.feed(env, h6f.make_bar_event(event_id,
                                           sequence_number=sequence_number))
    signal = env.interpreter.interpret(fed.items[0])
    return env, fed.items[0], signal


def test_B1_same_event_same_record_and_sha(h71_env):
    """B-1: одинаковый DC-1 + одинаковая политика → одинаковый
    SignalRecord (все поля) и одинаковый signal_sha256 — в границах
    РАЗНЫХ экземпляров Interpreter'а (повтор в одном экземпляре
    запрещён идемпотентностью — группа C)."""
    env = h71_env
    fed = h7f.feed(env, h6f.make_bar_event("evt_b1_0001",
                                           sequence_number=1))
    first = env.interpreter.interpret(fed.items[0])
    # параллельный чистый Interpreter на том же DC-1
    import signal_interpretation as si
    other = si.SignalInterpreter()
    second = other.interpret(fed.items[0])
    assert second.signal_sha256 == first.signal_sha256
    assert second.as_dict() == first.as_dict()
    # повторный канонический payload — байт-в-байт
    assert si.identity_payload(first) == si.identity_payload(second)


def test_B2_canonical_json_reproducible(h71_env):
    """B-2: canonical JSON identity-payload воспроизводим и
    независим от порядка вставки ключей (sort_keys — ФАКТ H.2); sha
    одинаков для payload, собранного в разном порядке."""
    env = h71_env
    fed = h7f.feed(env, h6f.make_bar_event("evt_b2_0001",
                                           sequence_number=1))
    signal = env.interpreter.interpret(fed.items[0])
    payload = jsonable_copy(si.identity_payload(signal))
    # тот же payload в ОБРАТНОМ порядке вставки ключей
    reversed_payload = {key: payload[key]
                        for key in reversed(list(payload))}
    assert canonical_json(payload) == canonical_json(reversed_payload)
    assert canonical_sha256(payload) == signal.signal_sha256
    assert canonical_sha256(reversed_payload) == signal.signal_sha256


def test_B3_policy_version_change_changes_hash():
    """B-3: изменение версии политики → другой signal_sha256
    (версия входит в payload; R-22 — дрейф политики невозможен без
    смены identity)."""
    env, dc1, signal = _signal_for_event("evt_b3_0001", 1)
    payload = jsonable_copy(si.identity_payload(signal))
    # SignalRecord с версией политики v2 (прямое конструирование
    # публичной модели; strength_basis-гейт v1 не применяется)
    payload_v2 = dict(payload)
    payload_v2["interpretation_policy_version"] = \
        "signal_interpretation_policy_v2"
    sha_v2 = canonical_sha256(payload_v2)
    assert sha_v2 != signal.signal_sha256
    record_v2 = si.SignalRecord(signal_sha256=sha_v2, **payload_v2)
    assert record_v2.signal_sha256 != signal.signal_sha256
    assert record_v2.interpretation_policy_version == \
        "signal_interpretation_policy_v2"


def test_B4_every_identity_field_change_changes_hash(h71_env):
    """B-4: изменение КАЖДОГО identity-поля (все 17 полей payload)
    → другой signal_sha256; отсутствие поля в payload тоже
    обнаруживается (полный payload обязателен)."""
    env = h71_env
    fed = h7f.feed(env, h6f.make_bar_event("evt_b4_0001",
                                           sequence_number=1))
    signal = env.interpreter.interpret(fed.items[0])
    base_payload = jsonable_copy(si.identity_payload(signal))
    assert len(si.IDENTITY_PAYLOAD_FIELDS) == 17
    assert set(base_payload) == set(si.IDENTITY_PAYLOAD_FIELDS)
    for field in si.IDENTITY_PAYLOAD_FIELDS:
        mutated = dict(base_payload)
        value = base_payload[field]
        if field in ("score", "threshold"):
            if value is None:
                mutated[field] = 1.5
            else:
                mutated[field] = value + 1.0
        elif isinstance(value, str):
            mutated[field] = value[:-1] + (
                "0" if value[-1] != "0" else "1")
        elif isinstance(value, int):
            mutated[field] = value + 1
        elif field == "strength_basis":
            # v1 фиксирует strength_basis=None (SignalRecord отклоняет
            # иное); чувствительность hash к полю проверяется на уровне
            # canonical payload (ТЗ §7: strength_basis входит в payload)
            mutated[field] = {"delta": 1.0}
        else:
            raise AssertionError(f"необработанное поле {field}")
        assert canonical_sha256(mutated) != signal.signal_sha256, \
            f"изменение {field} не изменило signal_sha256"


def test_B5_no_timestamp_in_identity(h71_env):
    """B-5: processing/system timestamp не влияет на hash (V-9=B):
    (а) DC-5 не содержит временных полей вовсе; (б) метка владельца
    processing_timestamp — не-identity поле журнала: одинаковый поток
    с разными метками → одинаковые record_sha256 сигнальных записей,
    одинаковый digest()."""
    env = h71_env
    fed = h7f.feed(env, h6f.make_bar_event("evt_b5_0001",
                                           sequence_number=1))
    # (а) в DC-5 нет ни одного временного поля
    forbidden_time_keys = {"processing_timestamp", "event_time",
                           "timestamp", "created_at", "received_at"}
    payload = si.identity_payload(env.interpreter.interpret(fed.items[0]))
    assert not (forbidden_time_keys & set(payload))
    assert not (forbidden_time_keys & set(fed.items[0].as_dict()))
    # (б) метка владельца не входит в identity записей журнала
    env_late = h71f.attach_interpreter(h7f.make_env())
    fed_late = h7f.feed(env_late, h6f.make_bar_event(
        "evt_b5_0001", sequence_number=1))
    env_late.interpreter.interpret(fed_late.items[0],
                                   processing_timestamp=
                                   "2026-12-02T00:00:00Z")
    assert env.interpreter.journal.digest() == \
        env_late.interpreter.journal.digest()
    signal_records = [r for r in env.interpreter.journal.all_records()]
    signal_records_late = [r
                           for r in env_late.interpreter.journal.
                           all_records()]
    assert signal_records[0]["record_sha256"] == \
        signal_records_late[0]["record_sha256"]
    assert signal_records_late[0]["processing_timestamp"] == \
        "2026-12-02T00:00:00Z"


def test_B6_journal_digest_reproducible(h71_env):
    """B-6: одинаковый поток (включая RESET) в двух чистых
    Interpreter'ах → побитово одинаковый журнал и digest (N-23)."""
    env = h71_env
    notice_env = h71f.attach_interpreter(h7f.make_env())
    # поток: решение → RESET → решение новой эпохи (после RESET реестр
    # очищен; события новой эпохи)
    fed1 = h7f.feed(env, h6f.make_bar_event("evt_b6_a",
                                            sequence_number=1))
    env.interpreter.interpret(fed1.items[0])
    fed2 = h7f.feed(notice_env, h6f.make_bar_event("evt_b6_a",
                                                   sequence_number=1))
    notice_env.interpreter.interpret(fed2.items[0])
    notice = h71f.make_reset_notice(env, stream_epoch_after=2,
                                    state_version_after=2)
    env.interpreter.apply_reset(notice)
    notice_env.interpreter.apply_reset(notice)
    fed3 = h7f.feed(env, h6f.make_bar_event("evt_b6_b", sequence_number=1,
                                            stream_epoch=2))
    env.interpreter.interpret(fed3.items[0])
    fed4 = h7f.feed(notice_env, h6f.make_bar_event(
        "evt_b6_b", sequence_number=1, stream_epoch=2))
    notice_env.interpreter.interpret(fed4.items[0])
    assert env.interpreter.journal.count() == \
        notice_env.interpreter.journal.count() == 3
    assert [r["record_sha256"]
            for r in env.interpreter.journal.all_records()] == \
        [r["record_sha256"]
         for r in notice_env.interpreter.journal.all_records()]
    assert env.interpreter.journal.digest() == \
        notice_env.interpreter.journal.digest()
