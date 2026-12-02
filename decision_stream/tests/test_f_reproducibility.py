# decision_stream/tests/test_f_reproducibility.py
# SAMSUNG V4 — STAGE H.7.0. Группа F — Воспроизводимость (ТЗ §11).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Проверяется (ТЗ §7, решение владельца V-9=B): повторный replay даёт
# идентичные записи и digest; processing_timestamp не влияет на
# identity записей Reader'а (не-identity поле, не участвует в хешах);
# event_time сохраняется из исходного события; отсутствие системного
# времени в вычислительных путях.

from __future__ import annotations

import pytest

import decision_stream as ds

import h6_test_fixtures as h6f
import h7_test_fixtures as h7f


def _inline_env_with_journal():
    """Среда с журналом H.6: два решения + RESET (владелец
    переинициализирует экземпляр) + решение новой эпохи."""
    from h6_test_fixtures import build_e2e, make_bar_event, make_reset_event
    env = build_e2e()
    run_id = env.run_spec.execution_run_id
    h6f.run_batch_through_engine(env, [
        make_bar_event("evt_f_0001", sequence_number=1,
                       execution_run_id=run_id),
        make_bar_event("evt_f_0002", sequence_number=2,
                       execution_run_id=run_id),
        make_reset_event("evt_f_reset", sequence_number=3,
                         execution_run_id=run_id),
    ])
    env.controller.reinitialize(env.instance)
    env.controller.activate(env.instance)
    h6f.run_batch_through_engine(env, [
        make_bar_event("evt_f_0003", sequence_number=1, stream_epoch=2,
                       execution_run_id=run_id),
    ])
    return env


def test_F1_repeated_replay_identical_records_and_digest():
    """F-1: повторный replay одного журнала при одинаковом входе даёт
    одинаковые записи (побитово), порядок, identity и digest — два
    независимых Reader'а на одном источнике дают одинаковые журналы
    Reader'а и одинаковые digest (весь журнал и по экземпляру)."""
    env = _inline_env_with_journal()
    reader_1 = h7f.make_e2e_reader(env)
    reader_2 = h7f.make_e2e_reader(env)
    items_1 = reader_1.replay(env.engine.journal)
    items_2 = reader_2.replay(env.engine.journal)
    # одинаковый порядок и состав потока (identity без поля source)
    assert h7f.stream_types(items_1) == h7f.stream_types(items_2)
    stream_1 = [h7f.identity_of_record(record) for record in
                reader_1.journal.all_records()]
    stream_2 = [h7f.identity_of_record(record) for record in
                reader_2.journal.all_records()]
    assert stream_1 == stream_2
    assert len(stream_1) == 4   # 3 решения + RESET
    # одинаковый digest всего журнала и по экземпляру
    assert reader_1.journal.digest() == reader_2.journal.digest()
    rid = env.instance.runtime_instance_id
    assert reader_1.journal.digest_for(rid) == \
        reader_2.journal.digest_for(rid)
    # повторный replay тем же Reader'ом — без новых записей
    assert reader_1.replay(env.engine.journal) == ()
    assert reader_1.journal.digest() == reader_2.journal.digest()


def test_F2_processing_timestamp_not_in_identity():
    """F-2 (V-9=B): processing_timestamp — отдельное НЕ-identity поле:
    (a) INLINE — записи Reader'а с разными метками владельца и без неё
    имеют ОДИНАКОВЫЙ record_sha256 и одинаковый digest; метка
    сохраняется verbatim; (b) replay — при одинаковом входе метки не
    влияют на identity; Reader никогда не генерирует метку сам."""
    labels = ("owner_ts_alpha", None, "owner_ts_beta")
    # (a) INLINE: три идентичные среды (одинаковый definition mapping →
    # одинаковый decision_sha256), разные метки владельца
    shas_inline = set()
    digests_inline = set()
    env_0 = None
    for label in labels:
        env = h7f.make_env()
        if env_0 is None:
            env_0 = env
        event = h6f.make_bar_event("evt_f2_0001", sequence_number=1,
                                   stream_epoch=1)
        inp = h6f.unit_input(
            env.engine, event, dict(h7f.DEMO_BLOCK_OUTPUTS),
            runtime_instance_id=env.runtime_instance_id,
            instrument_id=env.instrument_id,
            execution_run_id=env.execution_run_id)
        result = env.engine.decide(inp)
        items = env.reader.consume(event=event, outcome=inp.outcome,
                                   result=result, engine=env.engine,
                                   processing_timestamp=label)
        assert h7f.stream_types(items) == ["DecisionEvent"]
        record = env.reader.journal.all_records()[0]
        assert record["processing_timestamp"] == label   # verbatim
        shas_inline.add(record["record_sha256"])
        digests_inline.add(env.reader.journal.digest())
    assert len(shas_inline) == 1, \
        "processing_timestamp не влияет на record_sha256 (V-9=B)"
    assert len(digests_inline) == 1, \
        "processing_timestamp не влияет на digest (V-9=B)"
    # (b) replay: ОДИН журнал H.6, три метки владельца
    from decision_engine import DecisionJournal
    journal = DecisionJournal()
    for source_record in env_0.engine.journal.all_records():
        journal.append(source_record)
    shas_replay = set()
    digests_replay = set()
    for label in labels:
        reader = ds.DecisionStreamReader(
            bindings={env_0.runtime_instance_id: env_0.instance})
        reader.replay(journal, processing_timestamp=label)
        records = reader.journal.all_records()
        assert len(records) == 1
        assert records[0]["processing_timestamp"] == label   # verbatim
        shas_replay.add(records[0]["record_sha256"])
        digests_replay.add(reader.journal.digest())
    assert len(shas_replay) == 1
    assert len(digests_replay) == 1


def test_F3_event_time_preserved_from_source_event(h7_env):
    """F-3: event_time берётся ТОЛЬКО из исходного события и
    сохраняется в записи журнала Reader'а verbatim; event_time входит в
    identity записи (разные event_time → разные record_sha256); на
    replay-пути (исходное событие отсутствует) event_time = None —
    Reader не синтезирует время."""
    env = h7_env
    event_1 = h6f.make_bar_event("evt_f3_0001", sequence_number=1,
                                 stream_epoch=1,
                                 event_time="2026-11-30T10:00:00Z")
    fed = h7f.feed(env, event_1)
    assert len(fed.items) == 1
    records = env.reader.journal.all_records()
    assert records[0]["event_time"] == "2026-11-30T10:00:00Z"
    sha_1 = records[0]["record_sha256"]
    # то же событие с ДРУГИМ event_time (новый Reader) — другой
    # record_sha256 (event_time — часть identity записи Reader'а)
    env_2 = h7f.make_env()
    event_2 = h6f.make_bar_event("evt_f3_0001", sequence_number=1,
                                 stream_epoch=1,
                                 event_time="2026-11-30T11:00:00Z")
    fed_2 = h7f.feed(env_2, event_2)
    assert len(fed_2.items) == 1
    record_2 = env_2.reader.journal.all_records()[0]
    assert record_2["event_time"] == "2026-11-30T11:00:00Z"
    assert record_2["record_sha256"] != sha_1
    # replay-путь: event_time отсутствует в записи журнала H.6 → None
    from decision_engine import DecisionJournal
    journal = DecisionJournal()
    for source_record in env.engine.journal.all_records():
        journal.append(source_record)
    replay_reader = ds.DecisionStreamReader(
        bindings={env.runtime_instance_id: env.instance})
    replay_reader.replay(journal)
    replay_records = replay_reader.journal.all_records()
    assert replay_records[0]["event_time"] is None
    assert replay_records[0]["processing_timestamp"] is None


def test_F4_no_system_time_in_computational_paths():
    """F-4: отсутствие системного времени в вычислительных путях —
    AST-скан шести пакетных модулей decision_stream: не импортируются
    и не вызываются time/datetime/random/uuid/zoneinfo; Reader не
    обращается к системным часам (все записи без меток владельца имеют
    processing_timestamp=None; event_time — только из источника)."""
    import ast
    import os
    forbidden_roots = {"time", "datetime", "random", "uuid", "zoneinfo",
                       "calendar", "secrets"}
    forbidden_attributes = {"time", "now", "utcnow", "today", "uuid4",
                            "perf_counter", "monotonic", "now_utc"}
    package_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    scanned = []
    for name in sorted(os.listdir(package_dir)):
        if not name.endswith(".py"):
            continue
        path = os.path.join(package_dir, name)
        with open(path, encoding="utf-8") as handle:
            tree = ast.parse(handle.read())
        scanned.append(name)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".")[0]
                    assert root not in forbidden_roots, \
                        f"{name}: запрещённый импорт системного " \
                        f"времени/случайности: {alias.name}"
            elif isinstance(node, ast.ImportFrom):
                root = (node.module or "").split(".")[0]
                assert root not in forbidden_roots, \
                    f"{name}: запрещённый импорт из {node.module}"
            elif isinstance(node, ast.Attribute):
                assert node.attr not in forbidden_attributes, \
                    f"{name}:{node.lineno}: запрещённый доступ к " \
                    f"системному времени/случайности: .{node.attr}"
    assert scanned == ["__init__.py", "errors.py", "events.py",
                       "journal.py", "notices.py", "reader.py"]
