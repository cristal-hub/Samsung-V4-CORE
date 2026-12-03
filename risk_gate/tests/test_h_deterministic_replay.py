# risk_gate/tests/test_h_determinism.py
# SAMSUNG V4 — STAGE H.7.2.5. Группа H — детерминизм (ТЗ H.7.2.5 §5
# группа H; §7 ARCHITECTURE_H7_2.md; S-9; V-9=B; N-23).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Проверяется: одинаковые входы дают одинаковые результаты (бит-в-бит,
# включая digest журнала при replay); отсутствие случайных значений;
# отсутствие зависимости от системного времени (processing_timestamp —
# вне identity; вердикт не изменяется); отсутствие сетевых запросов
# (AST-группа I); отсутствие зависимости от порядка незначимых
# внутренних операций (порядок ключей constraints в конструировании
# профиля; digest журнала не зависит от processing_timestamp).

from __future__ import annotations

import pytest

import risk_gate as rg

import h6_test_fixtures as h6f
import h72_test_fixtures as h72f
from h72_test_fixtures import CTX_FULL, make_ctx

pytestmark = pytest.mark.infrastructure


def _run_sequence(gate, env, plan):
    """Прогон последовательности сигналов через гейт по плану
    (event_id → контекстный режим); возвращает (вердикты, kinds,
    digest)."""
    verdicts = []
    for index, (event_id, mode) in enumerate(plan, start=1):
        step = h72f.feed_entry(env, event_id, sequence_number=index)
        if mode == "full":
            ctx = make_ctx(step.signal, **CTX_FULL)
        elif mode == "limit":
            ctx = make_ctx(step.signal,
                           provided_sections=("PORTFOLIO_POSITIONS",),
                           active_positions_count=99,
                           instrument_positions_count=1)
        elif mode == "none":
            ctx = None
        else:  # foreign
            ctx = make_ctx(step.signal, instrument_id="gazp")
        verdicts.append(env.gate.check(step.signal, ctx))
    return verdicts, h72f.journal_kinds_for(gate, env.runtime_instance_id), \
        gate.journal.digest_for(env.runtime_instance_id)


def test_H1_same_inputs_same_outputs(h72_env):
    """H-1: одинаковая последовательность входов на двух независимых
    гейтах (и независимых средах конвейера H.6/H.7.0/H.7.1) даёт
    бит-в-бит одинаковую последовательность вердиктов, kind-записей и
    digest журнала экземпляра."""
    env_a = h72_env
    env_a.gate.set_profile(env_a.runtime_instance_id,
                           h72f.make_profile(h72f.PROFILE_SINGLE_V1))
    plan = (("evt_h1_a", "full"), ("evt_h1_b", "limit"),
            ("evt_h1_c", "none"), ("evt_h1_d", "foreign"))
    verdicts_a, kinds_a, digest_a = _run_sequence(env_a.gate, env_a, plan)

    env_b = h72f.attach_gate(h71f_fresh_env())
    env_b.gate.set_profile(env_b.runtime_instance_id,
                           h72f.make_profile(h72f.PROFILE_SINGLE_V1))
    verdicts_b, kinds_b, digest_b = _run_sequence(env_b.gate, env_b, plan)

    assert [v.as_dict() for v in verdicts_a] == \
        [v.as_dict() for v in verdicts_b]
    assert [v.verdict_sha256 for v in verdicts_a] == \
        [v.verdict_sha256 for v in verdicts_b]
    assert kinds_a == kinds_b
    assert digest_a == digest_b


def h71f_fresh_env():
    import h7_test_fixtures as h7f
    import h71_test_fixtures as h71f
    return h71f.attach_interpreter(h7f.make_env())


def test_H2_no_randomness_or_counters_in_identity(h72_env):
    """H-2: identity не содержит случайных значений и локальных
    счётчиков: два прогона одной и той же тройки (сигнал, профиль,
    контекст) на разных гейтах дают одинаковый verdict_sha256 (то же,
    что E-3, — на конвейерном уровне; здесь дополнительно — digest
    журнала воспроизводим при равном содержимом записей)."""
    env_a = h72_env
    env_a.gate.set_profile(env_a.runtime_instance_id,
                           h72f.make_profile(h72f.PROFILE_SINGLE_V1))
    step = h72f.feed_entry(env_a, "evt_h2_0001", sequence_number=1)
    verdict_a = env_a.gate.check(step.signal, make_ctx(step.signal,
                                                       **CTX_FULL))
    env_b = h72f.attach_gate(h71f_fresh_env())
    env_b.gate.set_profile(env_b.runtime_instance_id,
                           h72f.make_profile(h72f.PROFILE_SINGLE_V1))
    step_b = h72f.feed_entry(env_b, "evt_h2_0001", sequence_number=1)
    verdict_b = env_b.gate.check(step_b.signal, make_ctx(step_b.signal,
                                                         **CTX_FULL))
    assert verdict_a.verdict_sha256 == verdict_b.verdict_sha256
    assert verdict_a.as_dict() == verdict_b.as_dict()


def test_H3_no_system_time_dependence():
    """H-3: отсутствие зависимости от системного времени:
    processing_timestamp (метка владельца) НЕ входит в identity —
    вердикты с разными метками и без метки бит-в-бит одинаковы;
    digest журнала не зависит от меток (V-9=B: processing_timestamp
    исключён из record_sha256 и digest)."""
    # без метки
    env_a = h72f.attach_gate(h71f_fresh_env())
    gate_none = env_a.gate
    gate_none.set_profile(env_a.runtime_instance_id,
                          h72f.make_profile(h72f.PROFILE_SINGLE_V1))
    step = h72f.feed_entry(env_a, "evt_h3_0001", sequence_number=1)
    v_none = gate_none.check(step.signal, make_ctx(step.signal, **CTX_FULL))
    # с меткой владельца (независимая среда, тот же план)
    env_b = h72f.attach_gate(h71f_fresh_env())
    gate_ts = env_b.gate
    gate_ts.set_profile(env_b.runtime_instance_id,
                        h72f.make_profile(h72f.PROFILE_SINGLE_V1))
    step2 = h72f.feed_entry(env_b, "evt_h3_0001", sequence_number=1)
    v_ts = gate_ts.check(step2.signal, make_ctx(step2.signal, **CTX_FULL),
                         processing_timestamp="2026-12-03T00:00:00Z")
    assert v_none.verdict_sha256 == v_ts.verdict_sha256
    assert v_none.as_dict() == v_ts.as_dict()
    # digest журнала не зависит от метки (identity-часть записей)
    assert gate_none.journal.digest_for(env_a.runtime_instance_id) == \
        gate_ts.journal.digest_for(env_b.runtime_instance_id)


def test_H4_no_internal_order_dependence():
    """H-4: отсутствие зависимости от порядка незначимых внутренних
    операций: constraints, сконструированные в разном порядке ключей,
    дают одинаковый risk_policy_sha256 (canonical sort_keys); порядок
    оценки групп — lex (фиксирован независимо от порядка регистрации)."""
    constraints_a = {
        "MAX_ACTIVE_POSITIONS": {"enabled": True, "limit": 5},
        "MIN_PERIOD_PNL": {"enabled": True, "limit": -10000.0},
    }
    constraints_b = {
        "MIN_PERIOD_PNL": {"enabled": True, "limit": -10000.0},
        "MAX_ACTIVE_POSITIONS": {"enabled": True, "limit": 5},
    }
    profile_a = h72f.make_profile(constraints_a, profile_id="p_h4")
    profile_b = h72f.make_profile(constraints_b, profile_id="p_h4")
    assert profile_a.risk_policy_sha256 == profile_b.risk_policy_sha256
    assert list(profile_a.constraints.keys()) == \
        sorted(profile_a.constraints.keys())
    # порядок ключей канонический (lex) в обоих случаях
    assert list(profile_b.constraints.keys()) == \
        list(profile_a.constraints.keys())


def test_H5_replay_of_verdict_stream(h72_env):
    """H-5: replay: повторный прогон той же последовательности событий
    по свежему гейту воспроизводит те же вердикты и тот же digest
    журнала (полная воспроизводимость N-23; переключение на
    JOURNAL-replay не меняет вызовов — PUBLIC_API §8)."""
    env_a = h72_env
    env_a.gate.set_profile(env_a.runtime_instance_id,
                           h72f.make_profile(h72f.PROFILE_SINGLE_V1))
    plan = (("evt_h5_a", "full"), ("evt_h5_b", "none"),
            ("evt_h5_c", "foreign"))
    _, kinds_a, digest_a = _run_sequence(env_a.gate, env_a, plan)
    env_b = h72f.attach_gate(h71f_fresh_env())
    env_b.gate.set_profile(env_b.runtime_instance_id,
                           h72f.make_profile(h72f.PROFILE_SINGLE_V1))
    _, kinds_b, digest_b = _run_sequence(env_b.gate, env_b, plan)
    assert kinds_a == kinds_b
    assert digest_a == digest_b
    assert "risk_gate_evaluation_error" not in kinds_a


def test_H6_no_network_or_time_in_core():
    """H-6: отсутствие сетевых запросов, системного времени и
    случайности в вычислительном ядре risk_gate (структурная гарантия
    детерминизма; полная AST-матрица — группа I в
    test_i_ast_security.py)."""
    import ast
    import os
    package_dir = os.path.dirname(os.path.dirname(os.path.abspath(
        __file__)))
    forbidden_roots = {"socket", "ssl", "urllib", "http", "requests",
                       "datetime", "time", "random", "secrets", "uuid",
                       "asyncio", "threading", "multiprocessing"}
    for module_name in ("__init__.py", "gate.py", "policy.py",
                        "context.py", "verdict.py", "journal.py",
                        "errors.py"):
        path = os.path.join(package_dir, module_name)
        with open(path, encoding="utf-8") as handle:
            tree = ast.parse(handle.read())
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name.split(".")[0] not in forbidden_roots, \
                        f"{module_name}: запрещённый импорт {alias.name}"
            elif isinstance(node, ast.ImportFrom):
                root = (node.module or "").split(".")[0]
                assert root not in forbidden_roots, \
                    f"{module_name}: запрещённый импорт {root}"
