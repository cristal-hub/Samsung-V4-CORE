# exit_contracts/position_context.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE B. TC-1 — PositionContext.
#
# НОРМАТИВНАЯ ОСНОВА:
#   * Ратификация владельца OD-2b §3.1: отдельный неизменяемый канал
#     PositionContext; immutable/read-only/versioned/self-verifying;
#     точное равенство шести компонентного якоря; FLAT/OPEN/INVALID/
#     MISSING различимы; отсутствие данных никогда не подменяется нулями;
#     BlockExecutionContext v1 не меняется.
#   * HE-P15 ATD-2 (конверт), ATD-3 (классификация полей), §6.2 (таблица
#     полей), ATD-9 (provenance sha256).
#   * Спецификация HE-P16 §6.1 (точная схема, состояния, валидация).
#
# АРХИТЕКТУРНАЯ РОЛЬ (спецификация §6.1):
#   Отдельный информационный канал для будущих Exit Blocks. НЕ меняет
#   BlockExecutionContext v1; НЕ владеет позицией; VPM остаётся
#   единственным источником истины о позиции. Stage B создаёт ТОЛЬКО
#   контракт и механизм проверки; чтения VPM и провайдер — Stage C.
#
# СОСТОЯНИЯ (§6.1.2):
#   FLAT    — достоверное отсутствие позиции: валидный конверт,
#             has_position=False, секция позиции ОТСУТСТВУЕТ
#             (позиционные поля — None/недоступны, НИКОГДА нули;
#             прецедент PositionView FLAT=None, model.py:617-624).
#   OPEN    — валидный конверт с ПОЛНОЙ секцией позиции; частичная
#             секция неконструируема через публичную factory.
#   INVALID — конверта НЕ существует (typed статус провайдера, Stage C);
#             недостоверность чтения; НЕ кодируется деградированным
#             конвертом.
#   MISSING — конверта НЕ существует (typed статус провайдера, Stage C);
#             VPM view недоступен; НЕ конвертируется в FLAT.
#
# ЗАПРЕТЫ (§6.1.1/§6.1.2):
#   * bars_in_position — ОТСУТСТВУЕТ в v1 (FUTURE REQUIREMENT, FR-1
#     носитель; вычисление из sequence_number ЗАПРЕЩЕНО, CORRECTION-01);
#   * entry_timestamp / previous_stop_level / previous_exit_events /
#     partial_close_history — отсутствуют (TBD, нет носителей);
#   * никаких нулевых подстановок вместо отсутствующих данных;
#   * никакой правды-коэрции (truthiness) в валидации.
#
# ЯКОРЬ СВЕЖЕСТИ (ратификация §3.1(4)-(5)) — ровно шесть компонент:
#   runtime_instance_id, execution_run_id, instrument_id, stream_epoch,
#   state_version, position_state_sha256 (имя поля конверта — ATD-2;
#   семантически это ратифицированный state_sha256 — §6.1.1 примечание).
#   Точное равенство; любое несовпадение — typed refusal
#   (PositionContextStaleError). Никаких bounded-staleness допусков.
#
# HASH (§6.1.4; ATD-9): canonical_sha256 (примитив H.2) канонического
#   представления конверта БЕЗ самого поля position_state_sha256 и без
#   производного context_id (контекст идемпотентен хешу). context_id =
#   "posctx-v1-" + position_state_sha256[:16] — детерминированный,
#   без случайности и системного времени (E-03).
#
# ГРАНИЦЫ ИМПОРТА (спецификация §6.1.5/§15.2): stdlib, собственные
#   подмодули пакета, H.2 validators.canonical / validators.immutability
#   (только чтение). ЗАПРЕЩЕНО: virtual_position, decision_engine и
#   любые другие пакеты репозитория, broker/network/candidate.

from __future__ import annotations

import enum
import math
from dataclasses import dataclass, field
from typing import Mapping, Optional

from validators.canonical import canonical_sha256
from validators.immutability import deep_freeze, jsonable_copy

from .errors import (
    PositionContextInvalidError,
    PositionContextStaleError,
)
from .versioning import (
    POSITION_CONTEXT_V1,
    require_supported_version,
)

# --- закрытые словари контракта (зеркала DATA_CONTRACTS VPM; значения
#     зафиксированы по исходному коду baseline: virtual_position/
#     dictionaries.py PD-3/PD-11 — import virtual_position ЗАПРЕЩЁН,
#     поэтому контракт несёт собственную типизированную копию) ----------

POSITION_DIRECTION_VALUES = ("LONG", "SHORT")
POSITION_STATUS_VALUES = ("FLAT", "OPEN", "CLOSED", "CLEARED")

# Шесть ключей состава opened_event_anchor (E-77; state_machine.py:
# event_anchor_from_signal — {event_id, event_type, sequence_number,
# stream_epoch, state_version_after, event_time=None вербатимно, V-9=B}).
_OPENED_EVENT_ANCHOR_KEYS = frozenset({
    "event_id", "event_type", "sequence_number", "stream_epoch",
    "state_version_after", "event_time",
})

_CONTEXT_ID_PREFIX = "posctx-v1-"

# Секрет фабрики: прямой вызов конструктора конверта запрещён — валидный
# объект создаётся ТОЛЬКО через PositionContextFactory (класс A
# валидации на конструировании; частично-валидный конверт невозможен).
_FACTORY_TOKEN = object()


class PositionContextState(enum.Enum):
    """Четыре различимых состояния канала PositionContext (§6.1.2).

    INVALID и MISSING — отсутствие ДОСТОВЕРНОГО контекста: конверта не
    существует; они никогда не кодируются валидным конвертом с пустыми/
    нулевыми полями. Их выдачу обеспечит provider Stage C.
    """

    FLAT = "FLAT"
    OPEN = "OPEN"
    INVALID = "INVALID"
    MISSING = "MISSING"


def _fail_invalid(message: str) -> PositionContextInvalidError:
    return PositionContextInvalidError(
        f"{POSITION_CONTEXT_V1}: {message}")


def _require_identifier(value: object, field_name: str) -> str:
    """Непустая строка-идентификатор (без коэрции, без подстановок)."""
    if isinstance(value, bool) or not isinstance(value, str):
        raise _fail_invalid(
            f"поле {field_name!r}: ожидается непустая строка; получено "
            f"{value!r} (тип {type(value).__name__})")
    if not value:
        raise _fail_invalid(f"поле {field_name!r}: пустая строка запрещена")
    return value


def _require_index_int(value: object, field_name: str) -> int:
    """Неотрицательное целое (bool запрещён; никакой коэрции float->int)."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise _fail_invalid(
            f"поле {field_name!r}: ожидается целое число >= 0 (bool "
            f"запрещён); получено {value!r} (тип {type(value).__name__})")
    if value < 0:
        raise _fail_invalid(
            f"поле {field_name!r}: отрицательное значение запрещено: "
            f"{value!r}")
    return int(value)


def _require_finite_float(value: object, field_name: str, *,
                          minimum: float) -> float:
    """Конечное число (bool запрещён) с порогом minimum.

    NaN/Infinity отклоняются (детерминированная канонизация невозможна).
    Порог: minimum=0.0 (неотрицательное) или >0 (строго положительное —
    передаётся как math.inf-маркер через параметр positive_only).
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise _fail_invalid(
            f"поле {field_name!r}: ожидается число (bool запрещён); "
            f"получено {value!r} (тип {type(value).__name__})")
    result = float(value)
    if not math.isfinite(result):
        raise _fail_invalid(
            f"поле {field_name!r}: NaN/Infinity запрещены")
    if minimum == math.inf:
        if result <= 0.0:
            raise _fail_invalid(
                f"поле {field_name!r}: ожидается строго положительное "
                f"число; получено {result!r}")
    elif result < minimum:
        raise _fail_invalid(
            f"поле {field_name!r}: ожидается значение >= {minimum!r}; "
            f"получено {result!r}")
    return result


def _require_position_hex_id(value: object, field_name: str) -> str:
    """position_id: SHA-256 hex (64 символа lowercase hex; HE-P15 §6.2)."""
    checked = _require_identifier(value, field_name)
    if len(checked) != 64 or any(
            ch not in "0123456789abcdef" for ch in checked):
        raise _fail_invalid(
            f"поле {field_name!r}: ожидается SHA-256 hex (64 символа "
            f"0-9a-f); получено {checked[:8]!r}... длиной {len(checked)}")
    return checked


def _freeze_mapping_field(value: object, field_name: str) -> Mapping:
    """JSON-safe Mapping -> независимая глубоко-замороженная копия
    (прецедент _freeze_mapping_field VPM: jsonable_copy + deep_freeze)."""
    if not isinstance(value, Mapping):
        raise _fail_invalid(
            f"поле {field_name!r}: ожидается отображение; получено "
            f"{type(value).__name__}")
    try:
        return deep_freeze(jsonable_copy(dict(value)))
    except Exception as exc:  # ImmutabilityError/CanonicalizationError -> typed
        raise _fail_invalid(
            f"поле {field_name!r}: значение не является JSON-safe "
            f"отображением: {exc}") from exc


@dataclass(frozen=True)
class PositionSection:
    """Секция позиции конверта OPEN (ATD-3 классификация; §6.1.1).

    Все поля обязательны; частичная секция неконструируема (любое
    нарушение — PositionContextInvalidError). Классификация полей:
      IMMUTABLE_OPEN_FACT:   position_id, position_side, entry_price,
                             opened_event_anchor, opened_qty,
                             accrued_entry_fee, stream_epoch, position_seq;
      MUTABLE_POSITION_STATE: remaining_qty, fees_paid_total,
                             realized_pnl, status.
    bars_in_position/entry_timestamp/previous_stop_level/
    previous_exit_events/partial_close_history — отсутствуют по
    конструкции (v1; см. заголовок модуля).
    """

    position_id: str
    position_side: str
    entry_price: float
    opened_event_anchor: Mapping
    opened_qty: float
    accrued_entry_fee: float
    stream_epoch: int          # собственный stream_epoch позиции
    position_seq: int
    remaining_qty: float
    fees_paid_total: float
    realized_pnl: float
    status: str

    def __post_init__(self) -> None:
        _require_position_hex_id(self.position_id, "position_id")
        if self.position_side not in POSITION_DIRECTION_VALUES:
            raise _fail_invalid(
                f"поле 'position_side': значение {self.position_side!r} "
                f"вне закрытого словаря "
                f"{list(POSITION_DIRECTION_VALUES)}")
        object.__setattr__(
            self, "entry_price",
            _require_finite_float(self.entry_price, "entry_price",
                                  minimum=math.inf))
        frozen_anchor = _freeze_mapping_field(
            self.opened_event_anchor, "opened_event_anchor")
        _validate_opened_event_anchor(frozen_anchor)
        object.__setattr__(self, "opened_event_anchor", frozen_anchor)
        object.__setattr__(
            self, "opened_qty",
            _require_finite_float(self.opened_qty, "opened_qty",
                                  minimum=math.inf))
        object.__setattr__(
            self, "accrued_entry_fee",
            _require_finite_float(self.accrued_entry_fee,
                                  "accrued_entry_fee", minimum=0.0))
        object.__setattr__(self, "stream_epoch",
                           _require_index_int(self.stream_epoch,
                                              "stream_epoch"))
        object.__setattr__(self, "position_seq",
                           _require_index_int(self.position_seq,
                                              "position_seq"))
        object.__setattr__(
            self, "remaining_qty",
            _require_finite_float(self.remaining_qty, "remaining_qty",
                                  minimum=math.inf))
        object.__setattr__(
            self, "fees_paid_total",
            _require_finite_float(self.fees_paid_total,
                                  "fees_paid_total", minimum=0.0))
        object.__setattr__(
            self, "realized_pnl",
            _require_finite_float(self.realized_pnl, "realized_pnl",
                                  minimum=-math.inf))
        if self.status not in POSITION_STATUS_VALUES:
            raise _fail_invalid(
                f"поле 'status': значение {self.status!r} вне закрытого "
                f"словаря {list(POSITION_STATUS_VALUES)}")

    def to_jsonable(self) -> Mapping:
        """Независимая JSON-safe копия секции (для provenance/trace)."""
        return jsonable_copy({
            "position_id": self.position_id,
            "position_side": self.position_side,
            "entry_price": self.entry_price,
            "opened_event_anchor": jsonable_copy(self.opened_event_anchor),
            "opened_qty": self.opened_qty,
            "accrued_entry_fee": self.accrued_entry_fee,
            "stream_epoch": self.stream_epoch,
            "position_seq": self.position_seq,
            "remaining_qty": self.remaining_qty,
            "fees_paid_total": self.fees_paid_total,
            "realized_pnl": self.realized_pnl,
            "status": self.status,
        })


def _validate_opened_event_anchor(anchor: Mapping) -> None:
    """Строгая проверка состава якоря входа (E-77, §6.1.1).

    Ровно шесть ключей; event_time — None вербатимно (V-9=B; возможная
    поставка реального времени streaming-адаптером — OD-13, новая версия
    контракта); порядок/каузальность события — НЕ длительность в барах
    (CORRECTION-01 §6.8.2).
    """
    keys = set(anchor.keys())
    unknown = sorted(keys - _OPENED_EVENT_ANCHOR_KEYS)
    if unknown:
        raise _fail_invalid(
            f"'opened_event_anchor': неизвестные ключи (fail-closed): "
            f"{unknown}")
    missing = sorted(_OPENED_EVENT_ANCHOR_KEYS - keys)
    if missing:
        raise _fail_invalid(
            f"'opened_event_anchor': отсутствуют обязательные ключи: "
            f"{missing}")
    _require_identifier(anchor["event_id"], "opened_event_anchor.event_id")
    event_type = anchor["event_type"]
    if isinstance(event_type, bool) or not isinstance(event_type, str) \
            or not event_type:
        raise _fail_invalid(
            f"поле 'opened_event_anchor.event_type': ожидается непустая "
            f"строка; получено {event_type!r}")
    for int_key in ("sequence_number", "stream_epoch",
                    "state_version_after"):
        _require_index_int(anchor[int_key],
                           f"opened_event_anchor.{int_key}")
    if anchor["event_time"] is not None:
        raise _fail_invalid(
            "поле 'opened_event_anchor.event_time': в v1 допустимо "
            "только None (E-77: DC-5 не несёт event_time; V-9=B — "
            "никаких синтетических времён; реальное время — OD-13, "
            "новая версия контракта)")


@dataclass(frozen=True)
class PositionContext:
    """Конверт TC-1 (ATD-2; §6.1.1): заголовок + секция позиции.

    Создание — ТОЛЬКО через PositionContextFactory (токен _FACTORY_TOKEN;
    прямой вызов конструктора невозможен). Имутабельность глубокая:
    секция frozen, якорь входа — deep-frozen Mapping.
    """

    position_context_version: str
    context_id: str
    runtime_instance_id: str
    execution_run_id: str
    instrument_id: str
    stream_epoch: int            # эпоха закреплённого состояния
    state_version: int           # VPM state version на момент закрепления
    position_state_sha256: str   # самоверификация (§6.1.4)
    has_position: bool
    position_section: Optional[PositionSection]
    _creation_token: object = field(repr=False, compare=False,
                                    default=None)

    def __post_init__(self) -> None:
        if self._creation_token is not _FACTORY_TOKEN:
            raise _fail_invalid(
                "прямой вызов конструктора запрещён: конверт создаётся "
                "только через PositionContextFactory (fail-closed)")
        require_supported_version(
            self.position_context_version,
            frozenset({POSITION_CONTEXT_V1}),
            contract="PositionContext",
            field="position_context_version")
        _require_identifier(self.context_id, "context_id")
        _require_identifier(self.runtime_instance_id,
                            "runtime_instance_id")
        _require_identifier(self.execution_run_id, "execution_run_id")
        _require_identifier(self.instrument_id, "instrument_id")
        _require_index_int(self.stream_epoch, "stream_epoch")
        _require_index_int(self.state_version, "state_version")
        _require_position_hex_id(self.position_state_sha256,
                                 "position_state_sha256")
        if not isinstance(self.has_position, bool):
            raise _fail_invalid(
                f"поле 'has_position': ожидается bool; получено "
                f"{self.has_position!r} (тип "
                f"{type(self.has_position).__name__})")
        if self.has_position:
            if not isinstance(self.position_section, PositionSection):
                raise _fail_invalid(
                    "OPEN-конверт требует полную PositionSection; "
                    "частичная секция неконструируема (§6.1.2)")
        else:
            if self.position_section is not None:
                raise _fail_invalid(
                    "FLAT-конверт не несёт секции позиции: позиционные "
                    "поля отсутствуют (None), никакие нули-подстановки "
                    "не допускаются (§6.1.2)")

    # --- производные представления -------------------------------------

    @property
    def state(self) -> PositionContextState:
        """Состояние конверта: только FLAT/OPEN. INVALID/MISSING не имеют
        конверта по конструкции (§6.1.2)."""
        if self.has_position:
            return PositionContextState.OPEN
        return PositionContextState.FLAT

    def as_jsonable(self) -> Mapping:
        """Полное JSON-safe представление конверта (provenance/trace)."""
        return jsonable_copy({
            "position_context_version": self.position_context_version,
            "context_id": self.context_id,
            "runtime_instance_id": self.runtime_instance_id,
            "execution_run_id": self.execution_run_id,
            "instrument_id": self.instrument_id,
            "stream_epoch": self.stream_epoch,
            "state_version": self.state_version,
            "position_state_sha256": self.position_state_sha256,
            "has_position": self.has_position,
            "position_section": (
                self.position_section.to_jsonable()
                if self.position_section is not None else None),
        })


def _hash_payload(*, runtime_instance_id: str, execution_run_id: str,
                  instrument_id: str, stream_epoch: int, state_version: int,
                  has_position: bool,
                  section: Optional[PositionSection]) -> Mapping:
    """Канонический payload хеша: конверт БЕЗ position_state_sha256 и
    context_id (§6.1.4: hash по каноническому представлению без
    hash-поля; context_id производим от хеша — включать его нельзя)."""
    return {
        "position_context_version": POSITION_CONTEXT_V1,
        "runtime_instance_id": runtime_instance_id,
        "execution_run_id": execution_run_id,
        "instrument_id": instrument_id,
        "stream_epoch": stream_epoch,
        "state_version": state_version,
        "has_position": has_position,
        "position_section": (
            section.to_jsonable() if section is not None else None),
    }


def recomputed_position_state_sha256(ctx: PositionContext) -> str:
    """Пересчёт self-hash по текущим полям конверта (§6.1.3 класс B).

    Несовпадение со stored position_state_sha256 = подмена содержимого
    (tamper detection). Используется verify_fresh и адаптерами/tests.
    """
    return canonical_sha256(_hash_payload(
        runtime_instance_id=ctx.runtime_instance_id,
        execution_run_id=ctx.execution_run_id,
        instrument_id=ctx.instrument_id,
        stream_epoch=ctx.stream_epoch,
        state_version=ctx.state_version,
        has_position=ctx.has_position,
        section=ctx.position_section,
    ))


def _context_id_from_hash(digest: str) -> str:
    """Детерминированный trace-id (§6.1.4): без случайности/времени."""
    return _CONTEXT_ID_PREFIX + digest[:16]


class PositionContextFactory:
    """Фабрика TC-1 (§6.1.5): валидный объект либо типизированный отказ.

    Provider Stage C будет единственным производственным вызывающим;
    Stage B фиксирует контракт и механизм проверки.
    """

    @staticmethod
    def build_open(section: PositionSection, *,
                   runtime_instance_id: str, execution_run_id: str,
                   instrument_id: str, stream_epoch: int,
                   state_version: int) -> PositionContext:
        """OPEN-конверт: полная валидированная секция обязательна."""
        if not isinstance(section, PositionSection):
            raise _fail_invalid(
                "build_open: ожидается PositionSection; получено "
                f"{type(section).__name__}")
        runtime_instance_id = _require_identifier(
            runtime_instance_id, "runtime_instance_id")
        execution_run_id = _require_identifier(
            execution_run_id, "execution_run_id")
        instrument_id = _require_identifier(instrument_id, "instrument_id")
        stream_epoch = _require_index_int(stream_epoch, "stream_epoch")
        state_version = _require_index_int(state_version, "state_version")
        digest = canonical_sha256(_hash_payload(
            runtime_instance_id=runtime_instance_id,
            execution_run_id=execution_run_id,
            instrument_id=instrument_id,
            stream_epoch=stream_epoch,
            state_version=state_version,
            has_position=True,
            section=section,
        ))
        return PositionContext(
            position_context_version=POSITION_CONTEXT_V1,
            context_id=_context_id_from_hash(digest),
            runtime_instance_id=runtime_instance_id,
            execution_run_id=execution_run_id,
            instrument_id=instrument_id,
            stream_epoch=stream_epoch,
            state_version=state_version,
            position_state_sha256=digest,
            has_position=True,
            position_section=section,
            _creation_token=_FACTORY_TOKEN,
        )

    @staticmethod
    def build_flat(*, runtime_instance_id: str, execution_run_id: str,
                   instrument_id: str, stream_epoch: int,
                   state_version: int) -> PositionContext:
        """FLAT-конверт: достоверное отсутствие позиции; секция
        отсутствует; никакие нули не подставляются (§6.1.2/§6.1.4)."""
        runtime_instance_id = _require_identifier(
            runtime_instance_id, "runtime_instance_id")
        execution_run_id = _require_identifier(
            execution_run_id, "execution_run_id")
        instrument_id = _require_identifier(instrument_id, "instrument_id")
        stream_epoch = _require_index_int(stream_epoch, "stream_epoch")
        state_version = _require_index_int(state_version, "state_version")
        digest = canonical_sha256(_hash_payload(
            runtime_instance_id=runtime_instance_id,
            execution_run_id=execution_run_id,
            instrument_id=instrument_id,
            stream_epoch=stream_epoch,
            state_version=state_version,
            has_position=False,
            section=None,
        ))
        return PositionContext(
            position_context_version=POSITION_CONTEXT_V1,
            context_id=_context_id_from_hash(digest),
            runtime_instance_id=runtime_instance_id,
            execution_run_id=execution_run_id,
            instrument_id=instrument_id,
            stream_epoch=stream_epoch,
            state_version=state_version,
            position_state_sha256=digest,
            has_position=False,
            position_section=None,
            _creation_token=_FACTORY_TOKEN,
        )

    @staticmethod
    def verify_fresh(ctx: PositionContext, *,
                     expected_runtime_instance_id: str,
                     expected_execution_run_id: str,
                     expected_instrument_id: str,
                     expected_stream_epoch: int,
                     expected_state_version: int,
                     expected_state_sha256: str) -> None:
        """Класс B (приём): ТОЧНОЕ равенство шести компонент якоря
        (ратификация OD-2b §3.1(5)) + повторная самоверификация хеша +
        консистентность context_id.

        Любое несовпадение -> PositionContextStaleError (stale/invalid);
        подмена содержимого -> PositionContextInvalidError. Никаких
        допусков, никакого преобразования в FLAT, никакой коэрции.
        """
        if not isinstance(ctx, PositionContext):
            raise _fail_invalid(
                "verify_fresh: ожидается PositionContext; получено "
                f"{type(ctx).__name__}")
        expectations = (
            ("runtime_instance_id", ctx.runtime_instance_id,
             expected_runtime_instance_id),
            ("execution_run_id", ctx.execution_run_id,
             expected_execution_run_id),
            ("instrument_id", ctx.instrument_id, expected_instrument_id),
        )
        for name, actual, expected in expectations:
            _require_identifier(expected, f"expected_{name}")
            if actual != expected:
                raise PositionContextStaleError(
                    f"{POSITION_CONTEXT_V1}: несовпадение якоря "
                    f"(exact anchor equality): {name}: конверт несёт "
                    f"{actual!r}, ожидается {expected!r} — контекст "
                    f"stale/invalid, отказ fail-closed")
        for name, actual, expected in (
                ("stream_epoch", ctx.stream_epoch, expected_stream_epoch),
                ("state_version", ctx.state_version,
                 expected_state_version)):
            expected_int = _require_index_int(
                expected, f"expected_{name}")
            if actual != expected_int:
                raise PositionContextStaleError(
                    f"{POSITION_CONTEXT_V1}: несовпадение якоря "
                    f"(exact anchor equality): {name}: конверт несёт "
                    f"{actual!r}, ожидается {expected_int!r} — контекст "
                    f"stale/invalid, отказ fail-closed")
        expected_hash = _require_position_hex_id(
            expected_state_sha256, "expected_state_sha256")
        if ctx.position_state_sha256 != expected_hash:
            raise PositionContextStaleError(
                f"{POSITION_CONTEXT_V1}: несовпадение якоря (exact anchor "
                f"equality): position_state_sha256: конверт несёт "
                f"{ctx.position_state_sha256!r}, ожидается "
                f"{expected_hash!r} — контекст stale/invalid")
        # Повторная самоверификация содержимого (tamper detection).
        if recomputed_position_state_sha256(ctx) != \
                ctx.position_state_sha256:
            raise PositionContextInvalidError(
                f"{POSITION_CONTEXT_V1}: self-hash не совпадает с "
                f"содержимым конверта — обнаружена подмена (tamper); "
                f"контекст недостоверен, INVALID_CONTEXT (fail-closed)")
        if not ctx.context_id.startswith(_CONTEXT_ID_PREFIX) or \
                ctx.context_id != _context_id_from_hash(
                    ctx.position_state_sha256):
            raise PositionContextInvalidError(
                f"{POSITION_CONTEXT_V1}: context_id "
                f"{ctx.context_id!r} не согласован с "
                f"position_state_sha256 — конверт недостоверен")
