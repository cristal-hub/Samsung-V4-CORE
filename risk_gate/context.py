# risk_gate/context.py
# SAMSUNG V4 — STAGE H.7.2.5. Risk Gate — контракт RiskContext и
# ЗАКРЫТЫЙ реестр разделов RISK_CONTEXT_SECTIONS (DATA_CONTRACTS_H7_2.md
# §5; RISK_CONTEXT_MODEL.md; решения RQ-3/RQ-4/RQ-5/RQ-7/RQ-12 —
# APPROVED, H.7.2.4).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# НАЗНАЧЕНИЕ (RISK_CONTEXT_MODEL.md §1): RiskContext — иммутабельный
# снимок внешних сведений, необходимых для проверки ограничений риска,
# передаваемый в check() вместе с DC-5 SignalRecord. Risk Gate:
#   * НЕ добывает контекст сам (без вызовов H.3/H.5/H.6/H.7.3,
#     без I/O — §12 ТЗ);
#   * НЕ хранит контекст между проверками (потребляется в момент
#     проверки; identity risk_context_sha256 фиксируется в вердикте);
#   * НЕ приписывает контексту данные, которых нет: неполнота
#     выражается ЯВНО через provided_sections и приводит к
#     INDETERMINATE (fail-closed), а не к «нулевому риску».
#
# ДВЕ ГРАНИЦЫ ВАЛИДАЦИИ — НЕ СМЕШИВАТЬ (редакция H.7.2.2, решение
# владельца; FAIL_CLOSED §3.2; RQ-1):
#   * КЛАСС A — собственная (структурная) валидность объекта
#     (настоящий модуль, validate_context_structure): проверка контекста
#     БЕЗ обращения к сигналу — типы/обязательные поля, объявления
#     provided_sections, согласованность разделов и значений,
#     NaN/Infinity, собственные идентификаторы/хеш. Момент:
#     конструирование/десериализация RiskContext или граница валидации
#     входа Risk Gate (в конвейере check() — канонический шаг 4,
#     после guard-ов состояния). Нарушение → RiskGateInputError:
#     вердикт НЕ создаётся, запись журнала НЕ пишется, идемпотентность
#     НЕ мутирует; это НЕ ERROR/RISK_INTEGRITY_VIOLATION и НЕ
#     INDETERMINATE.
#   * КЛАСС B — связка/свежесть относительно сигнала (risk_gate.gate,
#     шаг 5 конвейера): сравнение СТРУКТУРНО ВАЛИДНОГО контекста с
#     DC-5 SignalRecord; нарушение → ERROR-исход
#     RISK_INTEGRITY_VIOLATION (audit-only; реестр не занимает).
#     Структурно некорректный объект до этой границы не доходит;
#     валидный, но чужой/несвежий объект — не «malformed».
#
# None и «0» — разные вещи (§3 п.3 RISK_CONTEXT_MODEL.md): нулевое
# значение — достоверные данные; None/необъявленный раздел — данные
# отсутствуют (не считается нулевым риском — §7 ТЗ).
#
# Свежесть (предикат F-1, СТРОГОЕ РАВЕНСТВО — RQ-5 A — APPROVED,
# H.7.2.4; RISK_CONTEXT_MODEL.md §5):
#   context.stream_epoch == signal.stream_epoch AND
#   context.state_version == signal.state_version_after
# Сравнение выполняется на границе Risk Gate (шаг 5 конвейера), НЕ в
# конструкторе: конструктор проверяет только СОБСТВЕННЫЙ контракт
# объекта (класс A), не его связь с сигналом.
#
# Только stdlib; никаких I/O, сети, системного времени, случайности.

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping, Optional

from validators.canonical import canonical_sha256
from validators.immutability import jsonable_copy

from .errors import RiskGateInputError

# hex64 — SHA-256 hexdigest (прецедент _require_hex64 H.7.0/H.7.1).
HEX64_PATTERN = re.compile(r"^[0-9a-f]{64}$")

# --- ЗАКРЫТЫЙ реестр разделов контекста (RISK_CONTEXT_MODEL.md §3.1;
# --- DATA_CONTRACTS §5.1) -------------------------------------------
# РОВНО пять разделов. Реестр ЗАКРЫТ: дополнительные значения
# запрещены (fail-closed, §6.4 ТЗ).

PORTFOLIO_POSITIONS = "PORTFOLIO_POSITIONS"
INSTRUMENT_EXPOSURE = "INSTRUMENT_EXPOSURE"
TOTAL_EXPOSURE = "TOTAL_EXPOSURE"
CUMULATIVE_RESULT = "CUMULATIVE_RESULT"
CONSECUTIVE_LOSSES = "CONSECUTIVE_LOSSES"

RISK_CONTEXT_SECTIONS: tuple = (
    CUMULATIVE_RESULT,
    CONSECUTIVE_LOSSES,
    INSTRUMENT_EXPOSURE,
    PORTFOLIO_POSITIONS,
    TOTAL_EXPOSURE,
)

# Раздел → наблюдаемые поля контекста (DATA_CONTRACTS §5.1).
SECTION_FIELDS: Mapping[str, tuple] = MappingProxyType({
    PORTFOLIO_POSITIONS: (
        "active_positions_count", "instrument_positions_count"),
    INSTRUMENT_EXPOSURE: ("instrument_exposure",),
    TOTAL_EXPOSURE: ("total_exposure",),
    CUMULATIVE_RESULT: ("period_pnl",),
    CONSECUTIVE_LOSSES: ("consecutive_losses",),
})

# Поле → раздел (обратный индекс для двусторонней согласованности §5.2
# правило 4: «каждое значение ≠ None обязано быть объявлено своим
# разделом»).
FIELD_SECTIONS: Mapping[str, str] = MappingProxyType({
    "active_positions_count": PORTFOLIO_POSITIONS,
    "instrument_positions_count": PORTFOLIO_POSITIONS,
    "instrument_exposure": INSTRUMENT_EXPOSURE,
    "total_exposure": TOTAL_EXPOSURE,
    "period_pnl": CUMULATIVE_RESULT,
    "consecutive_losses": CONSECUTIVE_LOSSES,
})

# Счётные поля: int ≥ 0; экспозиции: конечные ≥ 0; PnL: конечное
# (может быть отрицательным) — DATA_CONTRACTS §5.2 правило 3.
COUNT_FIELDS: frozenset = frozenset({
    "active_positions_count", "instrument_positions_count",
    "consecutive_losses",
})
EXPOSURE_FIELDS: frozenset = frozenset({
    "instrument_exposure", "total_exposure",
})
PNL_FIELDS: frozenset = frozenset({"period_pnl"})

# Поля identity-payload (все поля §5.1, кроме самого
# risk_context_sha256; порядок в canonical JSON не значим).
IDENTITY_PAYLOAD_FIELDS: tuple = (
    "risk_context_version",
    "context_id",
    "runtime_instance_id",
    "execution_run_id",
    "instrument_id",
    "stream_epoch",
    "state_version",
    "state_sha256",
    "provided_sections",
    "active_positions_count",
    "instrument_positions_count",
    "instrument_exposure",
    "total_exposure",
    "period_pnl",
    "consecutive_losses",
)


def _require_non_empty_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value:
        raise RiskGateInputError(
            f"RiskContext.{field_name}: ожидается непустая строка; "
            f"получено {value!r}")
    return value


def _require_hex64_or_none(value: Any, field_name: str) -> Optional[str]:
    if value is None:
        return None
    _require_non_empty_str(value, field_name)
    if not HEX64_PATTERN.match(value):
        raise RiskGateInputError(
            f"RiskContext.{field_name}: ожидается SHA-256 hexdigest "
            f"(64 hex-символа) или None; получено {value!r}")
    return value


def _require_int(value: Any, field_name: str, *, minimum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise RiskGateInputError(
            f"RiskContext.{field_name}: ожидается int (bool запрещён); "
            f"получено {value!r}")
    if value < minimum:
        raise RiskGateInputError(
            f"RiskContext.{field_name}: ожидается int ≥ {minimum}; "
            f"получено {value!r}")
    return value


def validate_context_structure(context: Any) -> None:
    """СТРУКТУРНАЯ (внутренняя) валидация RiskContext — КЛАСС A
    (DATA_CONTRACTS §5.2; FAIL_CLOSED §3.2; нарушение →
    RiskGateInputError; СУЩЕСТВУЮЩИЙ класс исключений, новый класс НЕ
    вводится).

    Выполняется при КОНСТРУИРОВАНИИ/десериализации RiskContext и
    повторно на границе валидации входа Risk Gate (канонический шаг 4
    конвейера check() — защита глубины; ред. H.7.2.3: после guard-ов
    состояния, до классов B/C). Проверка БЕЗ обращения к сигналу:
    типы/обязательные поля, объявления provided_sections,
    согласованность разделов и значений, NaN/Infinity, собственные
    идентификаторы/хеш.

    Это ошибка входных данных — НЕ ERROR/RISK_INTEGRITY_VIOLATION и
    НЕ INDETERMINATE (валидный объект, не прошедший связку/свежесть,
    оценивается отдельно — класс B; отсутствующие данные оценки —
    класс C — не есть дефектный объект)."""
    if not isinstance(context, RiskContext):
        raise RiskGateInputError(
            "context обязан быть RiskContext (risk_gate H.7.2) или "
            f"None; получено {type(context).__name__}")
    # --- 1. идентификаторы (§5.2 правило 1) -----------------------------
    for field_name in ("risk_context_version", "context_id",
                       "runtime_instance_id", "execution_run_id",
                       "instrument_id"):
        _require_non_empty_str(getattr(context, field_name), field_name)
    _require_hex64_or_none(context.state_sha256, "state_sha256")
    # --- 2. версии состояния (§5.2 правило 2) ---------------------------
    _require_int(context.stream_epoch, "stream_epoch", minimum=1)
    if isinstance(context.state_version, bool) or \
            not isinstance(context.state_version, int):
        raise RiskGateInputError(
            f"RiskContext.state_version: ожидается int (bool "
            f"запрещён); получено {context.state_version!r}")
    # --- 3. provided_sections: закрытый реестр, lex-порядок, без
    #        дубликатов (§5.1; §5.2 правило 4) ----------------------------
    sections = context.provided_sections
    if not isinstance(sections, tuple):
        raise RiskGateInputError(
            "RiskContext.provided_sections: ожидается tuple кодов "
            f"закрытого реестра; получено {type(sections).__name__}")
    seen = set()
    previous = None
    for code in sections:
        if not isinstance(code, str) or code not in RISK_CONTEXT_SECTIONS:
            raise RiskGateInputError(
                f"RiskContext.provided_sections: код {code!r} вне "
                f"ЗАКРЫТОГО реестра разделов "
                f"{list(RISK_CONTEXT_SECTIONS)} (fail-closed, §6.4 ТЗ)")
        if code in seen:
            raise RiskGateInputError(
                "RiskContext.provided_sections: дубликат кода "
                f"{code!r} (порядок lex, без дубликатов — §5.1)")
        if previous is not None and code < previous:
            raise RiskGateInputError(
                "RiskContext.provided_sections: нарушение lex-порядка "
                f"({previous!r} → {code!r}; §5.1)")
        seen.add(code)
        previous = code
    # --- 4. числа: конечность, типы, неотрицательность (§5.2
    #        правило 3; NaN/±Infinity запрещены ВЕЗДЕ) -------------------
    values: dict = {}
    for field_name in ("active_positions_count",
                       "instrument_positions_count",
                       "instrument_exposure", "total_exposure",
                       "period_pnl", "consecutive_losses"):
        value = getattr(context, field_name)
        if value is None:
            values[field_name] = None
            continue
        if field_name in COUNT_FIELDS:
            if isinstance(value, bool) or not isinstance(value, int) \
                    or value < 0:
                raise RiskGateInputError(
                    f"RiskContext.{field_name}: счётчик требует "
                    f"int ≥ 0; получено {value!r}")
        else:
            if isinstance(value, bool) or \
                    not isinstance(value, (int, float)):
                raise RiskGateInputError(
                    f"RiskContext.{field_name}: ожидается конечное "
                    f"число или None; получено {value!r}")
            if not math.isfinite(value):
                raise RiskGateInputError(
                    f"RiskContext.{field_name}: NaN/Infinity запрещены "
                    "(детерминированная сериализация невозможна); "
                    f"получено {value!r}")
            if field_name in EXPOSURE_FIELDS and value < 0:
                raise RiskGateInputError(
                    f"RiskContext.{field_name}: экспозиция требует "
                    f"конечное число ≥ 0; получено {value!r}")
        values[field_name] = value
    # --- 5. двусторонняя согласованность разделов и значений
    #        (§5.2 правило 4; fail-closed, §6.4 ТЗ — противоречивые
    #        показатели) ---------------------------------------------------
    for code in sections:
        for field_name in SECTION_FIELDS[code]:
            if values[field_name] is None:
                raise RiskGateInputError(
                    "RiskContext: раздел "
                    f"{code!r} объявлен в provided_sections, но поле "
                    f"{field_name} равно None (код объявлен, значение "
                    "None → RiskGateInputError; RISK_CONTEXT_MODEL §3.2)")
    for field_name, value in values.items():
        if value is not None:
            code = FIELD_SECTIONS[field_name]
            if code not in seen:
                raise RiskGateInputError(
                    "RiskContext: поле "
                    f"{field_name} ≠ None ({value!r}), но раздел "
                    f"{code!r} не объявлен в provided_sections "
                    "(значение ≠ None, код не объявлен → "
                    "RiskGateInputError; RISK_CONTEXT_MODEL §3.2)")
    # --- 6. самоверификация identity (fail-closed; §5.2 правило 5) ------
    expected = canonical_sha256(identity_payload(context))
    if context.risk_context_sha256 != expected:
        raise RiskGateInputError(
            "RiskContext.risk_context_sha256 не соответствует canonical "
            f"payload (ожидается {expected!r}; получено "
            f"{context.risk_context_sha256!r}; контекст с произвольным "
            "sha не существует — fail-closed)")


def identity_payload(context: "RiskContext") -> Mapping[str, Any]:
    """Канонический payload risk_context_sha256: ВСЕ поля §5.1, кроме
    самого risk_context_sha256. Без системного времени, случайных
    значений и локальных счётчиков (V-9=B; S-9)."""
    return {
        field: jsonable_copy(getattr(context, field))
        for field in IDENTITY_PAYLOAD_FIELDS
    }


@dataclass(frozen=True)
class RiskContext:
    """Контракт контекста риска (DATA_CONTRACTS_H7_2.md §5; УТВЕРЖДЁН
    ВЛАДЕЛЬЦЕМ — H.7.2.4).

    Неизменяемый, самоверифицируемый (risk_context_sha256) контракт
    предоставленных ИЗВНЕ данных; разделы закрытого реестра
    объявляются ЯВНО (provided_sections); отсутствие данных ≠ ноль;
    происхождение — (runtime_instance_id, execution_run_id,
    instrument_id, stream_epoch, state_version, state_sha256).
    Системное время в контексте отсутствует (V-9=B; момент состояния
    выражается парой stream_epoch/state_version и якорем state_sha256).

    Конструктор выполняет СТРУКТУРНУЮ валидацию КЛАССА A (собственный
    контракт объекта) и deep-freeze (READ ONLY DATA; повторное
    использование безопасно). Связка/свежесть относительно сигнала
    (класс B) — зона ответственности Risk Gate (шаг 5 конвейера)."""

    risk_context_sha256: str
    risk_context_version: str
    context_id: str
    runtime_instance_id: str
    execution_run_id: str
    instrument_id: str
    stream_epoch: int
    state_version: int
    state_sha256: Optional[str]
    provided_sections: tuple
    active_positions_count: Optional[int] = None
    instrument_positions_count: Optional[int] = None
    instrument_exposure: Optional[float] = None
    total_exposure: Optional[float] = None
    period_pnl: Optional[float] = None
    consecutive_losses: Optional[int] = None

    def __post_init__(self) -> None:
        # контракт provided_sections — tuple в lex-порядке без дубликатов
        # (§5.1); последовательности-списки к кортежу НЕ канонизируются
        # «тихо» — нарушение формы поля отклоняется валидацией
        # (fail-closed, никаких «тихих» преобразований — прецедент
        # validators/immutability.py H.2).
        validate_context_structure(self)

    def as_dict(self) -> Mapping[str, Any]:
        """Плоский JSON-словарь контекста (прецедент as_dict
        H.2/H.7.x)."""
        return {
            field: jsonable_copy(getattr(self, field))
            for field in ("risk_context_sha256",)
            + IDENTITY_PAYLOAD_FIELDS
        }
