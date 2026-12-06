# virtual_execution/pricing.py
# SAMSUNG V4 — STAGE H.7.5 IMPLEMENTATION V1 (GROUP C — BAR EVIDENCE AND
# EXECUTION PRICE). Immutable BarEvidence (ED-23; EXECUTION_PRICE_POLICY
# §1.4) + provider/price policy (NEXT_BAR_OPEN; ED-6/ED-7/ED-24).
#
# IMPLEMENTATION V1 / READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION
# ONLY / NO LIVE ORDERS / NO BROKER EXECUTION / NO REAL MONEY.
#
# ОБЯЗАТЕЛЬНЫЕ ПРАВИЛА (ТЗ §6 GROUP C):
#   * квалифицирующее событие — только BAR_CLOSED (ED-6);
#   * цена исполнения — NEXT_BAR_OPEN: РОВНО bar["open"] payload события
#     T (ED-7), исходное значение БЕЗ округления (PD-7);
#   * цена причинно связана с исходным сигналом (публичная
#     validate_execution_price_causality [ФАКТ pricing.py:360]);
#   * ExecutionPrice собирается по утверждённому контракту;
#     price_time=None; time_policy=EVENT_TIME_ABSENT_DECLARED (ED-24);
#   * RuntimeEvent.event_time НЕ объявляется временем открытия/закрытия
#     бара или фактического исполнения; конструирование отсутствующих
#     меток ЗАПРЕЩЕНО;
#   * price_time и time_policy входят в identity ExecutionPrice
#     [ФАКТ контракт §2.3];
#   * provider вызывается ОДИН раз на eligible event (ED-8/U-5: НОЛЬ
#     retries — движок); явный отказ provider → отмена заявки;
#     неожиданное исключение provider → execution_evaluation_error и
#     fail-closed;
#   * не придумывать цену при отсутствии доказательств (никаких
#     FORBIDDEN_PRICE_FALLBACKS [ФАКТ контракт §5]).
#
# Только stdlib + принятые публичные типы upstream (ED-19 whitelist).

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping, Optional, Protocol, runtime_checkable

from virtual_position import (
    ExecutionPrice,
    LATER_EVENT,
    OWNER_EXPLICIT,
    execution_price_sha256_of,
)
from virtual_position.dictionaries import EVENT_TIME_ABSENT_DECLARED

from . import dictionaries as D
from .errors import PriceEvidenceUnavailable
from .models import VirtualOrder
from .validation import validate_bar_evidence_structure

# --- BarEvidence (ED-23; P §1.4.1 — frozen, ровно эти поля) ---------------------


@dataclass(frozen=True)
class BarEvidence:
    """Иммутабельный handoff bar-доказательств glue→provider (ED-23).

    Строится glue из ИСХОДНОГО RuntimeEvent (который glue сам передал в
    event_loop.run) + DispatchOutcome (state_version_after). H7.5-ядро
    НЕ импортирует H3-типы: evidence — нейтральный frozen Mapping-объект.

    Поля — РОВНО §1.4.1: event_id/event_type/instrument_id/
    execution_run_id/stream_epoch/sequence_number/event_time/source/
    state_version_after (None запрещён — не-accepted исход не является
    допустимым баром)/bar {open, high, low, close, volume}."""

    event_id: str
    event_type: str
    instrument_id: str
    execution_run_id: str
    stream_epoch: int
    sequence_number: int
    event_time: str
    source: str
    state_version_after: int
    bar: Mapping

    def __post_init__(self) -> None:
        validate_bar_evidence_structure({
            "event_id": self.event_id,
            "event_type": self.event_type,
            "instrument_id": self.instrument_id,
            "execution_run_id": self.execution_run_id,
            "stream_epoch": self.stream_epoch,
            "sequence_number": self.sequence_number,
            "event_time": self.event_time,
            "source": self.source,
            "state_version_after": self.state_version_after,
            "bar": self.bar,
        })
        object.__setattr__(self, "bar",
                           MappingProxyType(dict(self.bar)))

    def as_dict(self) -> Mapping:
        return {
            "event_id": self.event_id,
            "event_type": self.event_type,
            "instrument_id": self.instrument_id,
            "execution_run_id": self.execution_run_id,
            "stream_epoch": self.stream_epoch,
            "sequence_number": self.sequence_number,
            "event_time": self.event_time,
            "source": self.source,
            "state_version_after": self.state_version_after,
            "bar": dict(self.bar),
        }


# --- window-event anchors (якоря ЛЮБОГО accepted-события для гейта окна;
#     ED-27: окно разрешается РОВНО следующим accepted-событием) ---------------------


@dataclass(frozen=True)
class WindowEventAnchors:
    """Якоря accepted-события T для гейта окна исполнения БЕЗ bar-
    payload (не-баровые события и «голый» anchor нарушения handoff).

    Не-баровое accepted-событие (например MARKET_DATA_UPDATE) НЕ
    квалифицирует ордер (ED-6: квалифицирующее событие — только
    BAR_CLOSED) и штатно отменяет его ДО advance
    (EXECUTION_WINDOW_EXPIRED). «Голый» BAR_CLOSED anchor без bar-
    payload — нарушение handoff (P §1.4.2 п.6): ордер отменяется по
    ED-8 (PRICE_EVIDENCE_UNAVAILABLE/INVALID_STRUCTURE), никакой
    фабрикации OHLC."""

    event_id: str
    event_type: str
    instrument_id: str
    execution_run_id: str
    stream_epoch: int
    sequence_number: int
    event_time: str
    source: str
    state_version_after: int

    def __post_init__(self) -> None:
        from .validation import (require_non_empty_str, require_int)
        require_non_empty_str(self.event_id, "WindowEventAnchors.event_id")
        require_non_empty_str(self.event_type,
                              "WindowEventAnchors.event_type")
        require_non_empty_str(self.instrument_id,
                              "WindowEventAnchors.instrument_id")
        require_non_empty_str(self.execution_run_id,
                              "WindowEventAnchors.execution_run_id")
        require_int(self.stream_epoch, "WindowEventAnchors.stream_epoch",
                    minimum=1)
        require_int(self.sequence_number,
                    "WindowEventAnchors.sequence_number", minimum=1)
        require_non_empty_str(self.event_time,
                              "WindowEventAnchors.event_time")
        require_non_empty_str(self.source, "WindowEventAnchors.source")
        require_int(self.state_version_after,
                    "WindowEventAnchors.state_version_after", minimum=1)

    def as_dict(self) -> Mapping:
        return {
            "event_id": self.event_id,
            "event_type": self.event_type,
            "instrument_id": self.instrument_id,
            "execution_run_id": self.execution_run_id,
            "stream_epoch": self.stream_epoch,
            "sequence_number": self.sequence_number,
            "event_time": self.event_time,
            "source": self.source,
            "state_version_after": self.state_version_after,
        }


# --- provider-протокол (ED-23; P §1.2) -------------------------------------------


@runtime_checkable
class PriceEvidenceProvider(Protocol):
    """Протокол доверенного glue-provider (EXECUTION_PRICE_POLICY §1.2;
    ED-23): возвращает ExecutionPrice или явный типизированный отказ с
    причиной закрытого словаря. Успех — готовый ВАЛИДНЫЙ ExecutionPrice
    (движок всё равно выполняет полный pre-flight — доверие не отменяет
    валидацию)."""

    def price_for(self, *, order: VirtualOrder,
                  bar_evidence: BarEvidence
                  ) -> ExecutionPrice:  # pragma: no cover - protocol
        ...


# --- price policy: сборка NEXT_BAR_OPEN-цены (ED-7/ED-24; P §2.3) ----------------


def next_bar_open_price_payload(*, provider_source: str,
                                order: VirtualOrder,
                                bar_evidence: BarEvidence) -> Mapping:
    """Канонический payload NEXT_BAR_OPEN по утверждённому контракту
    (P §2.3): цена РОВНО bar["open"] БЕЗ округления (PD-7); якоря —
    события T; signal_decision_sha256 — ИСХОДНОГО сигнала ордера;
    price_source_policy=LATER_EVENT; price_time=None /
    time_policy=EVENT_TIME_ABSENT_DECLARED (ED-24); causality_token —
    детерминированная метка provider (canonical_sha256 по якорям
    события; §2.3); slippage/normalization — provenance {applied: False}
    (PD-7/PD-8; VPM не применяет slippage)."""
    if bar_evidence.event_type not in D.ELIGIBLE_PRICE_EVENT_KINDS:
        raise PriceEvidenceUnavailable(
            "INVALID_ANCHORS",
            f"событие {bar_evidence.event_id!r}: тип "
            f"{bar_evidence.event_type!r} не входит в "
            f"{list(D.ELIGIBLE_PRICE_EVENT_KINDS)} (ED-6)")
    price_value = bar_evidence.bar["open"]
    return {
        "price": float(price_value),
        "price_basis": OWNER_EXPLICIT,
        "source": provider_source,
        "price_time": None,
        "time_policy": EVENT_TIME_ABSENT_DECLARED,
        "stream_epoch": bar_evidence.stream_epoch,
        "state_version": int(bar_evidence.state_version_after),
        "event_id": bar_evidence.event_id,
        "sequence_number": bar_evidence.sequence_number,
        "signal_decision_sha256": order.decision_sha256,
        "price_source_policy": LATER_EVENT,
        "causality_token": _causality_token(
            provider_source=provider_source, bar_evidence=bar_evidence),
        "slippage": {"applied": False, "method": None,
                     "provider_version": provider_source},
        "normalization": {"applied": False, "method": None,
                          "tick_size": None,
                          "provider_version": provider_source},
    }


def build_execution_price(*, provider_source: str, order: VirtualOrder,
                          bar_evidence: BarEvidence) -> ExecutionPrice:
    """Сборка контрактно-полного ExecutionPrice по утверждённому
    контракту (identity пересчитывается и сверяется конструктором —
    pricing §2.2 п.9)."""
    payload = next_bar_open_price_payload(
        provider_source=provider_source, order=order,
        bar_evidence=bar_evidence)
    return ExecutionPrice(
        execution_price_sha256=execution_price_sha256_of(payload),
        **payload)


def _causality_token(*, provider_source: str,
                     bar_evidence: BarEvidence) -> str:
    """Детерминированная метка provider (P §2.3): canonical_sha256 по
    якорям конкретного события T; переиспользование между ордерами
    исключено (токен привязан к событию и сигналу ордера)."""
    from validators.canonical import canonical_sha256
    return canonical_sha256({
        "provider_version": provider_source,
        "event_id": bar_evidence.event_id,
        "sequence_number": bar_evidence.sequence_number,
        "state_version": int(bar_evidence.state_version_after),
        "signal_decision_sha256_token_scope": "per_order",
    })


# --- доверенный glue-provider NEXT_BAR_OPEN v1 -----------------------------------


class NextBarOpenPriceProvider:
    """Референсный доверенный provider glue (composition root) для v1
    модели NEXT_BAR_OPEN (ED-6/ED-7).

    Верификация evidence (P §1.4.2 — все шаги обязательны):
      1. структура BarEvidence (валидатор конструкции + повторно здесь);
      2. элигибильность против ордера: event_type == BAR_CLOSED; та же
         эпоха; sequence_number СТРОГО после сигнала; инструмент/прогон
         ордера; BarEvidence несёт РОВНО ОДИН instrument_id (PHASE 1.3
         Correction A) — evidence чужого инструмента НЕВАЛИДНА
         (INVALID_ANCHORS);
      3. цена РОВНО bar["open"]; high/low/close/volume НЕ копируются в
         доказательства (P §5 п.3);
      4. отсутствие/дефектность payload → типизированный отказ
         (INVALID_STRUCTURE), никакой фабрикации OHLC.

    ПРОВЕРКА ОКНА (confirmed == S-якоря) НЕ входит в provider-контракт
    (provider не имеет доступа к watermark'ам VPM; P §1.4.2 п.2) — окно
    проверяется ДВИЖКОМ в гейте шага 2.0 ДО вызова provider."""

    def __init__(self, *, source: str) -> None:
        if not isinstance(source, str) or not source:
            raise ValueError("NextBarOpenPriceProvider.source: ожидается "
                             "непустая строка (метка provider'а)")
        self.source = source

    def price_for(self, *, order: VirtualOrder,
                  bar_evidence: BarEvidence) -> ExecutionPrice:
        try:
            validate_bar_evidence_structure(bar_evidence.as_dict())
        except Exception as error:   # структурный дефект evidence
            raise PriceEvidenceUnavailable(
                "INVALID_STRUCTURE",
                f"BarEvidence для ордера {order.order_sha256[:12]}… не "
                f"прошла структурную валидацию: {error}") from error
        if bar_evidence.event_type != "BAR_CLOSED":
            raise PriceEvidenceUnavailable(
                "INVALID_ANCHORS",
                f"event_type {bar_evidence.event_type!r} != BAR_CLOSED "
                "(ED-6: квалифицирующее событие — только BAR_CLOSED)")
        if bar_evidence.stream_epoch != order.stream_epoch:
            raise PriceEvidenceUnavailable(
                "INVALID_ANCHORS",
                f"stream_epoch {bar_evidence.stream_epoch} != "
                f"order.stream_epoch {order.stream_epoch} (та же эпоха)")
        if bar_evidence.sequence_number <= \
                order.eligible_bar_binding["after_sequence_number"]:
            raise PriceEvidenceUnavailable(
                "INVALID_ANCHORS",
                f"sequence_number {bar_evidence.sequence_number} <= "
                "after_sequence_number "
                f"{order.eligible_bar_binding['after_sequence_number']} "
                "(строго после сигнала)")
        if bar_evidence.instrument_id != order.instrument_id or \
                bar_evidence.execution_run_id != order.execution_run_id:
            raise PriceEvidenceUnavailable(
                "INVALID_ANCHORS",
                "evidence чужого инструмента/прогона "
                f"({bar_evidence.instrument_id!r}/"
                f"{bar_evidence.execution_run_id!r}) для ордера "
                f"({order.instrument_id!r}/{order.execution_run_id!r}) — "
                "INVALID_ANCHORS (PHASE 1.3 Correction A)")
        try:
            return build_execution_price(
                provider_source=self.source, order=order,
                bar_evidence=bar_evidence)
        except PriceEvidenceUnavailable:
            raise
        except Exception as error:
            raise PriceEvidenceUnavailable(
                "INVALID_STRUCTURE",
                f"сборка ExecutionPrice для события "
                f"{bar_evidence.event_id!r} не удалась: {error}") \
                from error


__all__ = [
    "BarEvidence",
    "PriceEvidenceProvider",
    "NextBarOpenPriceProvider",
    "next_bar_open_price_payload",
    "build_execution_price",
]
