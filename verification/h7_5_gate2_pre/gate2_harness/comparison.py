# verification/h7_5_gate2_pre/gate2_harness/comparison.py
# SAMSUNG V4 — STAGE H7.5. GATE-2 PRE (TOBL-H5-1…9) — сборщики
# snapshots и побитового сравнения режимов.
#
# ONLY_FOR_PRE_IMPLEMENTATION_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# КОНТРАКТЫ СРАВНЕНИЯ (ТЗ GATE-2 PRE §6/§7):
#   * сравниваются ФАКТИЧЕСКИЕ результаты/состояния/трассировки/журналы
#     (никакого сведения к счётчикам событий);
#   * processing_timestamp исключается из сравнения ТОЛЬКО там, где он
#     не является частью identity по контракту (V-9=B [ФАКТ]; harness
#     передаёт None во всех границах — исключение является no-op,
#     но реализовано по контракту);
#   * diagnostics: расхождение возвращает структурированный отчёт
#     (путь, ожидаемое/фактическое), не скрывает исключения.

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Sequence

import validators.canonical as vc
from validators.immutability import jsonable_copy

from .driver import WindowDriver

# Не-identity поля журнальных записей (V-9=B/PD-19; [ФАКТ]
# decision_journal.py — DecisionJournal БЕЗ processing_timestamp;
# ReaderJournal/SignalJournal/RiskJournal/PositionJournal хранят метку
# владельца как отдельное не-identity поле записи).
_NON_IDENTITY_FIELDS = ("processing_timestamp",)


def strip_non_identity(value: Any) -> Any:
    """Рекурсивное удаление не-identity полей из records/journals."""
    if isinstance(value, Mapping):
        return {
            key: strip_non_identity(item)
            for key, item in value.items()
            if key not in _NON_IDENTITY_FIELDS
        }
    if isinstance(value, (list, tuple)):
        return [strip_non_identity(item) for item in value]
    return value


def canonical(value: Any) -> str:
    """Каноническая JSON-сериализация (тот же примитив H.2, что
    используется identity-хешами принятых компонентов)."""
    return vc.canonical_json(strip_non_identity(value))


def snapshot_env(env) -> Dict[str, Any]:
    """Финальное состояние ВСЕХ принятых слоёв окружения (журналы и
    оперативные состояния) — только публичные API/свойства."""
    h3_states: Dict[str, Any] = {}
    for rid, instance in sorted(env.instances.items()):
        h3_states[rid] = {
            "lifecycle_status": instance.lifecycle_status.value,
            "state_version": instance.state_version,
            "state_sha256": instance.state_sha256(),
            "state_payload": vc.canonical_json(
                _jsonable(instance.state_payload())),
            "execution_trace": vc.canonical_json(
                _jsonable(instance.execution_trace())),
        }
    vpm_state = env.vpm.state_snapshot()
    watermarks: Dict[str, Any] = {}
    for rid in env.rids:
        watermarks[rid] = {
            "confirmed": _wm(env.vpm.confirmed_watermark(rid)),
            "applied": _wm(env.vpm.applied_watermark(rid)),
            "epoch_floor": env.vpm.epoch_floor(rid),
            "reset_version_anchor": env.vpm.reset_version_anchor(rid),
        }
    return {
        "h3": h3_states,
        "h6": {
            "journal": [dict(record) for record
                        in env.engine.journal.all_records()],
            "journal_digest": env.engine.journal.digest(),
            "state": vc.canonical_json(_jsonable(
                env.engine.state.snapshot())),
        },
        "h7_0": {
            "journal": [dict(record) for record
                        in env.reader.journal.all_records()],
            "journal_digest": env.reader.journal.digest(),
            "state": vc.canonical_json(_jsonable(
                env.reader.reader_state_snapshot())),
        },
        "h7_1": {
            "journal": [dict(record) for record
                        in env.interpreter.journal.all_records()],
            "journal_digest": env.interpreter.journal.digest(),
            "state": vc.canonical_json(_jsonable(
                env.interpreter.state_snapshot())),
        },
        "h7_2_5": {
            "journal": [dict(record) for record
                        in env.gate.journal.all_records()],
            "journal_digest": env.gate.journal.digest(),
            "state": vc.canonical_json(_jsonable(env.gate.state_snapshot())),
        },
        "h7_3_1": {
            "journal": [dict(record) for record
                        in env.vpm.journal.all_records()],
            "journal_digest": env.vpm.journal.digest(),
            "continuity_ok": _continuity_ok(env.vpm.journal),
            "state": vc.canonical_json(_jsonable(vpm_state)),
        },
        "watermarks": watermarks,
    }


def snapshot_driver(driver: WindowDriver) -> Dict[str, Any]:
    """Наблюдения драйвера: исходы, решения, сигналы, вердикты,
    watermark-трассировка, книга ордеров. Метка режима ("mode") НЕ
    входит в сравнение — это имя конфигурации, не наблюдаемое
    поведение."""
    return {
        "delivered": list(driver.delivered),
        "event_records": [_strip_runtime(driver_records)
                          for driver_records in driver.event_records],
        "signals": [dict(entry) for entry in driver.signals],
        "verdicts": [dict(entry) for entry in driver.verdicts],
        "wm_trace": [dict(entry) for entry in driver.wm_trace],
        "book": driver.book.canonical_dict(),
        "fail_closed": driver.fail_closed,
        "blocked_rids": list(driver.blocked_rids),
        "reactivations": [dict(entry) for entry in driver.reactivations],
    }


def full_snapshot(env, driver: WindowDriver) -> Dict[str, Any]:
    return {"env": snapshot_env(env), "driver": snapshot_driver(driver)}


def canonical_snapshot(snapshot: Any) -> str:
    """Побитовый отпечаток полного snapshot (canonical JSON); вход —
    Mapping (полный snapshot) либо произвольное JSON-совместимое
    значение (частные snapshots обязательств)."""
    if isinstance(snapshot, Mapping):
        return vc.canonical_json(_jsonable(dict(snapshot)))
    return vc.canonical_json(_jsonable(snapshot))


def diff_snapshot(left: Mapping[str, Any], right: Mapping[str, Any],
                  path: str = "") -> List[str]:
    """Структурированный диагностический отчёт о расхождениях
    (TOBL ID, путь, ожидаемое/фактическое; ТЗ §7.7)."""
    diffs: List[str] = []
    _diff(left, right, path or "<root>", diffs)
    return diffs


def assert_bitwise_equal(left: Mapping[str, Any],
                         right: Mapping[str, Any], *,
                         tobl_id: str, context: str) -> None:
    """ЕДИНСТВЕННАЯ точка сравнения: canonical-отпечатки плюс
    структурированный diff. Без исключений-«проглатываний»."""
    if canonical_snapshot(left) == canonical_snapshot(right):
        return
    diffs = diff_snapshot(left, right)
    head = "; ".join(diffs[:12])
    raise AssertionError(
        f"{tobl_id}: побитовое равенство нарушено ({context}); "
        f"расхождений: {len(diffs)}; первые: {head}")


# --- внутренние помощники -----------------------------------------------------

def _jsonable(value: Any) -> Any:
    """deep-frozen структуры принятых слоёв (mappingproxy/FrozenList)
    конвертируются принятым jsonable_copy (H.2) в обычные dict/list
    перед канонизацией — прецедент as_dict/identity-payload H.2.1."""
    return jsonable_copy(value)


def _continuity_ok(journal) -> bool:
    try:
        journal.verify_continuity()
        return True
    except Exception:
        return False


def _wm(value) -> Optional[List[int]]:
    if value is None:
        return None
    return [int(value[0]), int(value[1])]


def _strip_runtime(record: Mapping[str, Any]) -> Dict[str, Any]:
    return {key: item for key, item in record.items()}


def _diff(left: Any, right: Any, path: str,
          diffs: List[str]) -> None:
    if type(left) is not type(right):
        diffs.append(f"{path}: тип {type(left).__name__} != "
                     f"{type(right).__name__}")
        return
    if isinstance(left, Mapping):
        for key in sorted(set(left) | set(right)):
            if key not in left:
                diffs.append(f"{path}.{key}: отсутствует в expected")
            elif key not in right:
                diffs.append(f"{path}.{key}: отсутствует в actual")
            else:
                _diff(left[key], right[key], f"{path}.{key}", diffs)
        return
    if isinstance(left, (list, tuple)):
        if len(left) != len(right):
            diffs.append(
                f"{path}: длина {len(left)} != {len(right)}")
            return
        for index, (item_left, item_right) in enumerate(zip(left, right)):
            _diff(item_left, item_right, f"{path}[{index}]", diffs)
        return
    if left != right:
        diffs.append(f"{path}: {vc.canonical_json(left)[:160]} != "
                     f"{vc.canonical_json(right)[:160]}")
