# historical_engine/context_integration.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P18 STAGE F2.
# HISTORICAL CONTEXT PRODUCTION INTEGRATION — подключение TC-2 / Stage D
# (HistoricalContextWiring → HistoricalContextProvider →
# HistoricalContextFactory) к ДЕЙСТВУЮЩЕМУ историческому production
# контуру.
#
# НОРМАТИВНАЯ ОСНОВА:
#   * Задание HE-P18 F2 §1 (цепочка HistoricalDataset →
#     HistoricalEventDriver → HistoricalExecutionSink →
#     HistoricalContextWiring → HistoricalContextProvider →
#     HistoricalContext → downstream consumer), §4 (design), §5
#     (implementation: identity validation, provenance, error handling),
#     §9 (fail-closed), §10 (execution boundary guard).
#   * HE-P16 §6.2 (TC-2), §9 (Stage D), §15.3 (направление
#     зависимостей), §19 (I-1/I-2/I-4/I-6/I-13/I-17/I-18).
#   * CORRECTION-01 Stage D (подлинность bound event — обязанность
#     wiring; F2 НЕ дублирует её, а использует через provision()).
#   * Прецедент HE-4 results.py: явные источники, read-only сбор,
#     детерминизм (без wall-clock/случайности/путей), canonical_sha256.
#
# АРХИТЕКТУРНАЯ РОЛЬ (HE_P18_F2_ARCHITECTURE_AUDIT.md §4-§5):
#   Единственная безопасная точка интеграции — post-delivery
#   provisioning-стадия ПОСЛЕ успешного завершения существующего
#   production прогона (Stage D контракт требует завершённый
#   DELIVERED-отчёт с полной доставкой; факт кода:
#   exit_glue/historical_context_wiring.py,
#   _verify_acceptance_provenance + _verify_records_against_dataset).
#   Компонент КОМПОЗИРУЕТ существующий production путь как есть
#   (protected файлы не изменяются) и ДОБАВЛЯЕТ:
#     1. резолв runtime_instance_id из production-свидетельств
#        (instances + DECISION_STREAM аудит, два независимых
#        источника с обязательным согласием);
#     2. provisioning каждого принятого события через СУЩЕСТВУЮЩИЙ
#        Stage D wiring (провайдер на каждый вызов, никакого кэша);
#     3. identity validation результата (8 полей + статусы +
#        пересчёт self-hash + per-bar provenance);
#     4. typed handoff в HistoricalContextDeliveryLedger
#        (реальная работа: валидация конверта, отказ дубликату,
#        отказ stale-контексту, append-only свидетельство);
#     5. детерминированное evidence + сводный отчёт.
#
# ЧЕСТНАЯ ГРАНИЦА (§4.4 задания; зафиксировано в
# HE_P18_F2_TARGET_ARCHITECTURE.md §5): безопасного downstream
# trading-потребителя HistoricalContext в текущей архитектуре НЕТ
# (BlockExecutionContext v1 — protected H.3, канала контекста не несёт;
# composition root — protected, HistoricalContext не потребляет).
# F2 реализует provisioning integration + typed handoff; дальнейшее
# использование контекста торговой логикой — ОТДЕЛЬНЫЙ этап и
# владельческие решения. Фиктивный consumer не создаётся.
#
# ГРАНИЦЫ ИМПОРТА (F2 AST-тест закрепляет): stdlib,
#   historical_engine.{event_driver, virtual_integration, results},
#   exit_contracts (historical_context, providers.historical_context_provider),
#   exit_glue.historical_context_wiring, validators (H.2 canonical/
#   immutability).
#   ЗАПРЕЩЕНЫ: сетевые/брокерские модули (socket/ssl/http/urllib/requests/
#   grpc/tinkoff/...), candidate, случайность, wall-clock, окружение,
#   приватные атрибуты чужих модулей, мутации dataset/report/runtime,
#   активация исполнения.
#
# БЕЗОПАСНОСТЬ: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
#   NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION. EXECUTION_DISABLED
#   не изменяется и проверяется гардами; VirtualOrder/VirtualFill/
#   VirtualPosition не создаются; торговые правила/пороги/фильтры не
#   изменяются; min_bars_required передаётся БЕЗ изменений (None = порог
#   не заявлен; OD-4 — owner decision, F2 порог не выбирает).

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any, Mapping, Optional, Tuple

from validators.canonical import canonical_json, canonical_sha256
from validators.immutability import jsonable_copy

from historical_engine.event_driver import DeliveryRecord, DeliveryReport
from historical_engine.results import (
    HistoricalRunResult,
    HistoricalRunResultsCollector,
    HistoricalRunSources,
)
from historical_engine.virtual_integration import (
    EXECUTION_DISABLED,
    VirtualHistoryRunner,
    VirtualIntegration,
    VirtualIntegrationBuilder,
    VirtualRunConfig,
)
from exit_contracts.historical_context import (
    HistoricalContext,
    HistoricalContextStatus,
    recomputed_historical_context_sha256,
)
from exit_contracts.providers.historical_context_provider import (
    HistoricalProviderStatus,
)
from exit_glue.historical_context_wiring import (
    HistoricalContextProvisioningError,
    HistoricalContextWiring,
)

__all__ = [
    "CONTEXT_INTEGRATION_SCHEMA_VERSION",
    "CONTEXT_INTEGRATION_REASON_CODES",
    "HistoricalContextIntegrationError",
    "HistoricalProvisioningEvidenceRow",
    "HistoricalContextDelivery",
    "HistoricalContextDeliveryLedger",
    "HistoricalContextProductionIntegrator",
    "HistoricalContextIntegrationReport",
    "recomputed_integration_report_sha256",
    "HistoricalContextProductionPipeline",
    "HistoricalContextProductionRunOutcome",
]


# --- версия схемы и закрытый словарь причин (§5.3 задания) -----------------------

CONTEXT_INTEGRATION_SCHEMA_VERSION = "hep18_f2_context_integration_v1"

# Причины сообщений потребителю доставки (handoff).
DELIVERY_HANDOFF_DELIVERED = "HANDOFF_DELIVERED"
DELIVERY_HANDOFF_REFUSED = "HANDOFF_REFUSED"

# Статусы контекста — закрытый словарь значений фабрики TC-2 (без ремапа):
_CONTEXT_STATUS_VALUES = (
    HistoricalContextStatus.COMPLETE.value,
    HistoricalContextStatus.INSUFFICIENT_HISTORY.value,
)

# [FACT historical_engine/event_driver.py:552] статус успешного
# завершения прогона HE-2 (литерал контракта DeliveryReport.status).
_REPORT_STATUS_DELIVERED = "DELIVERED"

CONTEXT_INTEGRATION_REASON_CODES = (
    # --- guards ДО provisioning (pipeline/integrator) -------------------------
    "EXECUTION_ENABLED_VIOLATION",       # попытка включить исполнение (§2.1.2/2.1.3)
    "PIPELINE_REPORT_NOT_DELIVERED",     # прогон не завершился успешно
    "PIPELINE_DATASET_MISMATCH",         # отчёт чужого набора
    "PIPELINE_PROVISIONING_FAILURE",     # агрегированный fail-closed итог
    # --- witness: резолв runtime_instance_id ----------------------------------
    "INSTANCE_UNRESOLVED",               # 0 или >1 экземпляров ключа
    "RUNTIME_WITNESS_MISMATCH",          # расхождение с DECISION_STREAM аудитом
    # --- provisioning ----------------------------------------------------------
    "PROVISIONING_DUPLICATE",            # повторный provisioning bound event
    "MIN_BARS_INVALID",                  # порог вне контракта механизма Stage D
    "CONTEXT_NOT_PROVISIONED",           # provider MISSING/INVALID или typed
                                         # отказ wiring (причина сохраняется
                                         # verbatim в evidence)
    # --- identity validation (§5.1: 8 полей) ------------------------------------
    "IDENTITY_MISMATCH_RUNTIME_INSTANCE",
    "IDENTITY_MISMATCH_EXECUTION_RUN",
    "IDENTITY_MISMATCH_INSTRUMENT",
    "IDENTITY_MISMATCH_STREAM_EPOCH",
    "IDENTITY_MISMATCH_BOUND_EVENT_ID",
    "IDENTITY_MISMATCH_BOUND_EVENT_SEQUENCE",
    # --- приёмка конверта --------------------------------------------------------
    "CONTEXT_STATUS_INVALID",            # статус вне закрытого словаря
    "CONTEXT_INTEGRITY_FAILED",          # self-hash не сошёлся (tamper)
    "BAR_PROVENANCE_MISMATCH",           # бар окна не доказан принятой записью
    # --- handoff ------------------------------------------------------------------
    "HANDOFF_ENVELOPE_INVALID",          # структура конверта доставки
    "HANDOFF_DUPLICATE_REFUSED",         # duplicate request к consumer
    "HANDOFF_STALE_CONTEXT_REFUSED",     # повторное использование старого контекста
    "HANDOFF_DELIVERY_FAILED",           # consumer exception / сбой свидетельства
)

_REASON_CODES_SET = frozenset(CONTEXT_INTEGRATION_REASON_CODES)


class HistoricalContextIntegrationError(Exception):
    """Типизированный отказ интеграции Historical Context (§5.3; fail-строгий
    closed словарь причин). Никогда не маскирует отказ Stage D: причина
    провайдера/wiring сохраняется verbatim в detail/evidence. Частично
    валидный контекст не существует: отказ прекращает provisioning.

    evidence — опциональная evidence-строка отказа (свидетельство
    непоставленного события; доставкой не является)."""

    def __init__(self, reason_code: str, detail: str, *,
                 evidence: Optional[HistoricalProvisioningEvidenceRow] = None
                 ) -> None:
        if reason_code not in _REASON_CODES_SET:
            raise ValueError(
                "HistoricalContextIntegrationError: reason_code "
                f"{reason_code!r} вне закрытого словаря "
                f"{sorted(_REASON_CODES_SET)}")
        super().__init__(f"{reason_code}: {detail}")
        self.reason_code = reason_code
        self.detail = detail
        self.evidence = evidence


# --- evidence provisioning (детерминированная строка; §Phase A §5.g) ------------

@dataclass(frozen=True)
class HistoricalProvisioningEvidenceRow:
    """Детерминированное свидетельство provisioning ОДНОГО принятого
    события. Никакого wall-clock, случайности, путей и environment.
    figi/ticker — provenance уровня provisioning (в immutable TC-2
    конверт FIGI не входит; см. Architecture Audit §9.1)."""

    record_index: int
    event_id: str
    event_sequence_number: int
    instrument_id: str
    figi: str
    ticker: str
    stream_epoch: int
    execution_run_id: str
    runtime_instance_id: str
    provider_status: str                 # PROVISIONED/MISSING/INVALID
    context_status: Optional[str]        # COMPLETE/INSUFFICIENT_HISTORY/None
    historical_context_sha256: Optional[str]
    window_size: Optional[int]
    oldest_sequence: Optional[int]
    newest_sequence: Optional[int]
    min_bars_required: Optional[int]
    dataset_sha256: str
    report_status: str
    delivered_count: int
    wiring_reason: Optional[str]         # verbatim Stage D reason при отказе
    delivery_status: str                 # HANDOFF_DELIVERED/HANDOFF_REFUSED
    delivery_index: Optional[int]

    def __post_init__(self) -> None:
        if self.delivery_status not in (DELIVERY_HANDOFF_DELIVERED,
                                        DELIVERY_HANDOFF_REFUSED):
            raise HistoricalContextIntegrationError(
                "HANDOFF_ENVELOPE_INVALID",
                f"evidence.delivery_status {self.delivery_status!r} вне "
                "закрытого словаря")
        if self.provider_status not in ("PROVISIONED", "MISSING", "INVALID"):
            raise HistoricalContextIntegrationError(
                "HANDOFF_ENVELOPE_INVALID",
                f"evidence.provider_status {self.provider_status!r} вне "
                "закрытого словаря провайдера Stage D")

    def as_dict(self) -> Mapping:
        return jsonable_copy({
            "record_index": self.record_index,
            "event_id": self.event_id,
            "event_sequence_number": self.event_sequence_number,
            "instrument_id": self.instrument_id,
            "figi": self.figi,
            "ticker": self.ticker,
            "stream_epoch": self.stream_epoch,
            "execution_run_id": self.execution_run_id,
            "runtime_instance_id": self.runtime_instance_id,
            "provider_status": self.provider_status,
            "context_status": self.context_status,
            "historical_context_sha256": self.historical_context_sha256,
            "window_size": self.window_size,
            "oldest_sequence": self.oldest_sequence,
            "newest_sequence": self.newest_sequence,
            "min_bars_required": self.min_bars_required,
            "dataset_sha256": self.dataset_sha256,
            "report_status": self.report_status,
            "delivered_count": self.delivered_count,
            "wiring_reason": self.wiring_reason,
            "delivery_status": self.delivery_status,
            "delivery_index": self.delivery_index,
        })


# --- typed handoff: конверт доставки (§4.3) ---------------------------------------

@dataclass(frozen=True)
class HistoricalContextDelivery:
    """Иммутабельный конверт typed handoff (прецедент G-2: отдельный
    канал; BlockExecutionContext v1 не затрагивается). Несёт СТРОГО
    PROVISIONED контекст текущего события."""
    schema_version: str
    execution_run_id: str
    runtime_instance_id: str
    instrument_id: str
    stream_epoch: int
    bound_event_id: str
    bound_event_sequence: int
    context: HistoricalContext
    figi: str
    ticker: str
    context_status: str                  # как есть (без ремапа)
    historical_context_sha256: str
    # Примечание: HistoricalContextDelivery несёт СТРОГО PROVISIONED
    # контекст текущего события (конверт без контекста не существует).

    def as_dict(self) -> Mapping:
        return jsonable_copy({
            "schema_version": self.schema_version,
            "execution_run_id": self.execution_run_id,
            "runtime_instance_id": self.runtime_instance_id,
            "instrument_id": self.instrument_id,
            "stream_epoch": self.stream_epoch,
            "bound_event_id": self.bound_event_id,
            "bound_event_sequence": self.bound_event_sequence,
            "context_status": self.context_status,
            "historical_context_sha256": self.historical_context_sha256,
            "figi": self.figi,
            "ticker": self.ticker,
        })


# --- typed handoff consumer (§4.4; реальная работа, не фиктивный) -------------------

class HistoricalContextDeliveryLedger:
    """Downstream consumer-канал F2: append-only приёмка конвертов
    доставки с реальной валидацией (identity-согласованность, self-hash,
    дедупликация, stale-отказ) и детерминированным свидетельством.

    ЧЕСТНАЯ ГРАНИЦА: канал НЕ выполняет торговой логики (это запрещено
    §2.1.5 задания для F2) и НЕ притворяется потребителем решения;
    дальнейшее использование контекста — отдельный этап
    (HE_P18_F2_TARGET_ARCHITECTURE.md §5).
    """

    def __init__(self) -> None:
        # Единственная точка публикации состояния — присваивание _state.
        # Внутренние коллекции после публикации не изменяются на месте.
        self._state = ((), {}, {})

    # --- приёмка -------------------------------------------------------------

    def deliver(self, delivery: HistoricalContextDelivery) -> int:
        """Совместимый single-item интерфейс поверх атомарного batch."""
        return self.deliver_many((delivery,))[0]

    def deliver_many(
            self, deliveries: Tuple[HistoricalContextDelivery, ...]
    ) -> Tuple[int, ...]:
        """Атомарная пакетная приёмка: проверка на локальных копиях,
        затем одна публикация всего нового состояния."""
        try:
            batch = tuple(deliveries)
        except TypeError as error:
            raise HistoricalContextIntegrationError(
                "HANDOFF_ENVELOPE_INVALID",
                f"deliver_many: ожидается конечная последовательность: {error}"
            ) from error

        current_deliveries, current_by_event, current_last = self._state
        staged_deliveries = list(current_deliveries)
        staged_by_event = dict(current_by_event)
        staged_last = dict(current_last)
        indices = []

        for delivery in batch:
            self._check_envelope(delivery)
            key = (delivery.instrument_id, delivery.bound_event_id,
                   delivery.bound_event_sequence)
            if key in staged_by_event:
                raise HistoricalContextIntegrationError(
                    "HANDOFF_DUPLICATE_REFUSED",
                    f"доставка (instrument_id={delivery.instrument_id!r}, "
                    f"event_id={delivery.bound_event_id!r}, sequence="
                    f"{delivery.bound_event_sequence}) уже принята "
                    f"(индекс {staged_by_event[key]}) — повторная доставка "
                    "того же bound event запрещена (fail-closed)")
            last_sequence = staged_last.get(delivery.instrument_id)
            if last_sequence is not None and \
                    delivery.bound_event_sequence <= last_sequence:
                raise HistoricalContextIntegrationError(
                    "HANDOFF_STALE_CONTEXT_REFUSED",
                    f"доставка sequence={delivery.bound_event_sequence} для "
                    f"instrument_id={delivery.instrument_id!r} не строго "
                    f"после последней принятой ({last_sequence}) — "
                    "перенос контекста предыдущего события запрещён "
                    "(fail-closed)")
            index = len(staged_deliveries)
            staged_deliveries.append(delivery)
            staged_by_event[key] = index
            staged_last[delivery.instrument_id] = delivery.bound_event_sequence
            indices.append(index)

        self._state = (tuple(staged_deliveries), staged_by_event, staged_last)
        return tuple(indices)

    def _check_envelope(self, delivery: HistoricalContextDelivery) -> None:
        """Валидация конверта ДО принятия: форма, согласованность
        identity-полей с контекстом, self-hash (tamper detection)."""
        if not isinstance(delivery, HistoricalContextDelivery):
            raise HistoricalContextIntegrationError(
                "HANDOFF_ENVELOPE_INVALID",
                "deliver: ожидается HistoricalContextDelivery; получено "
                f"{type(delivery).__name__}")
        if delivery.schema_version != CONTEXT_INTEGRATION_SCHEMA_VERSION:
            raise HistoricalContextIntegrationError(
                "HANDOFF_ENVELOPE_INVALID",
                f"schema_version {delivery.schema_version!r} != "
                f"{CONTEXT_INTEGRATION_SCHEMA_VERSION!r}")
        if not isinstance(delivery.context, HistoricalContext):
            raise HistoricalContextIntegrationError(
                "HANDOFF_ENVELOPE_INVALID",
                "context: ожидается HistoricalContext (конверт без "
                "контекста не доставляется)")
        context = delivery.context
        checks = (
            ("runtime_instance_id", delivery.runtime_instance_id,
             context.runtime_instance_id,
             "IDENTITY_MISMATCH_RUNTIME_INSTANCE"),
            ("execution_run_id", delivery.execution_run_id,
             context.execution_run_id,
             "IDENTITY_MISMATCH_EXECUTION_RUN"),
            ("instrument_id", delivery.instrument_id,
             context.instrument_id,
             "IDENTITY_MISMATCH_INSTRUMENT"),
            ("stream_epoch", delivery.stream_epoch, context.stream_epoch,
             "IDENTITY_MISMATCH_STREAM_EPOCH"),
            ("bound_event_id", delivery.bound_event_id,
             context.bound_event.event_id,
             "IDENTITY_MISMATCH_BOUND_EVENT_ID"),
            ("bound_event_sequence", delivery.bound_event_sequence,
             context.bound_event.sequence_number,
             "IDENTITY_MISMATCH_BOUND_EVENT_SEQUENCE"),
        )
        for field, envelope_value, context_value, refusal in checks:
            if envelope_value != context_value:
                raise HistoricalContextIntegrationError(
                    refusal,
                    f"конверт доставки: поле {field} конверта "
                    f"{envelope_value!r} != контекста "
                    f"{context_value!r} — stale/чужой конверт "
                    "(fail-closed)")
        if delivery.context_status != context.status.value or \
                delivery.context_status not in _CONTEXT_STATUS_VALUES:
            raise HistoricalContextIntegrationError(
                "CONTEXT_STATUS_INVALID",
                f"context_status {delivery.context_status!r} не "
                f"совпадает со статусом конверта "
                f"{context.status.value!r} или вне закрытого словаря")
        if delivery.historical_context_sha256 != \
                context.historical_context_sha256:
            raise HistoricalContextIntegrationError(
                "CONTEXT_INTEGRITY_FAILED",
                "historical_context_sha256 конверта не совпадает с "
                "контекстом (fail-closed)")
        if recomputed_historical_context_sha256(context) != \
                context.historical_context_sha256:
            raise HistoricalContextIntegrationError(
                "CONTEXT_INTEGRITY_FAILED",
                "self-hash контекста не сошёлся при приёмке доставки "
                "(tamper detection; ATD-9; fail-closed)")

    # --- чтение (read-only; детерминированное) --------------------------------

    def deliveries(self) -> Tuple[HistoricalContextDelivery, ...]:
        return self._state[0]

    def count(self) -> int:
        return len(self._state[0])

    def digest(self) -> str:
        """Канонический digest журнала доставки (identity-части; без
        wall-clock). Одинаковые доставки → одинаковый digest (replay)."""
        return canonical_sha256([
            {
                "delivery_index": index,
                "delivery": delivery.as_dict(),
            }
            for index, delivery in enumerate(self._state[0])
        ])


# --- guards (Phase H; fail-closed ДО любой работы) ---------------------------------

def _guards_or_fail(integration: VirtualIntegration) -> None:
    """Execution boundary guard (§10 задания): EXECUTION_DISABLED
    неизменен; исполнение выключено; не создаются VirtualOrder/Fill/
    Position (гарантировано audit-only контуром при execution_enabled
    False). Любое нарушение — typed refusal ДО provisioning."""
    if EXECUTION_DISABLED is not True:
        raise HistoricalContextIntegrationError(
            "EXECUTION_ENABLED_VIOLATION",
            "модульная константа EXECUTION_DISABLED исторического контура "
            f"не True ({EXECUTION_DISABLED!r}) — интеграция запрещена")
    if integration.execution_enabled is not False:
        raise HistoricalContextIntegrationError(
            "EXECUTION_ENABLED_VIOLATION",
            "integration.execution_enabled != False — стадия F2 не "
            "выполняется при включённом исполнении (G02 не пересекается)")


def _validate_report_pair(dataset: Any, report: DeliveryReport) -> None:
    """Pre-checks источника provisioning (до wiring): DELIVERED-отчёт
    того же набора. Дальнейший provenance-конвейер выполняет Stage D."""
    if not isinstance(dataset, object) or not hasattr(dataset, "manifest"):
        raise HistoricalContextIntegrationError(
            "PIPELINE_DATASET_MISMATCH",
            "dataset: ожидается HistoricalDataset HE-1 (manifest обязателен)")
    if not isinstance(report, DeliveryReport):
        raise HistoricalContextIntegrationError(
            "PIPELINE_REPORT_NOT_DELIVERED",
            "report: ожидается DeliveryReport HE-2; получено "
            f"{type(report).__name__}")
    if report.status != _REPORT_STATUS_DELIVERED:
        raise HistoricalContextIntegrationError(
            "PIPELINE_REPORT_NOT_DELIVERED",
            f"report.status={report.status!r} != "
            f"{_REPORT_STATUS_DELIVERED!r} — provisioning выполняется "
            "ТОЛЬКО по успешно завершённому прогону (контракт Stage D; "
            "fail-closed)")
    manifest_sha = dataset.manifest.dataset_sha256
    if report.dataset_sha256 != manifest_sha:
        raise HistoricalContextIntegrationError(
            "PIPELINE_DATASET_MISMATCH",
            f"report.dataset_sha256={report.dataset_sha256!r} != "
            f"manifest.dataset_sha256={manifest_sha!r} — отчёт чужого "
            "набора (fail-closed)")


def _validate_min_bars_required(min_bars_required: Optional[int]) -> None:
    """Механизм порога передаётся БЕЗ изменений (§4.5): None = порог не
    заявлен (OD-4 — owner); явный минимум — int >= 1 (зеркало контракта
    провайдера Stage D). F2 НЕ выбирает порог и НЕ подставляет значение."""
    if min_bars_required is None:
        return
    if isinstance(min_bars_required, bool) or \
            not isinstance(min_bars_required, int) or \
            min_bars_required < 1:
        raise HistoricalContextIntegrationError(
            "MIN_BARS_INVALID",
            "min_bars_required: ожидается None (порог не заявлен) или "
            f"int >= 1 (bool запрещён); получено {min_bars_required!r} "
            "(механизм Stage D; никакого нового порога)")


# --- production integrator (§5 задания) ---------------------------------------------

class HistoricalContextProductionIntegrator:
    """Post-delivery provisioning-стадия production контура (Architecture
    Audit §5 шаг 5): для КАЖДОГО принятого события DELIVERED-отчёта —
    witness-резолв runtime_instance_id → СУЩЕСТВУЮЩИЙ Stage D wiring →
    identity validation → typed handoff → детерминированное evidence.

    * Экземпляр — ОДИН provisioning-проход одного прогона
      (дедупликация per-instance; повторный provision_all того же
      экземпляра — typed refusal).
    * min_bars_required проходит в Stage D БЕЗ изменений.
    * Любое несоответствие — HistoricalContextIntegrationError (closed
      словарь); частичной доставки не существует (fail-closed).
    """

    def __init__(self, *, dataset: Any, report: DeliveryReport,
                 integration: VirtualIntegration,
                 min_bars_required: Optional[int] = None,
                 ledger: Optional[HistoricalContextDeliveryLedger] = None
                 ) -> None:
        _validate_min_bars_required(min_bars_required)
        if not isinstance(integration, VirtualIntegration):
            raise HistoricalContextIntegrationError(
                "PIPELINE_DATASET_MISMATCH",
                "integration: ожидается VirtualIntegration (HE-3); "
                f"получено {type(integration).__name__}")
        _guards_or_fail(integration)
        _validate_report_pair(dataset, report)
        self._dataset = dataset
        self._report = report
        self._integration = integration
        self._min_bars_required = min_bars_required
        self._ledger = ledger or HistoricalContextDeliveryLedger()
        # Stage D wiring НА ОДИН provisioning-проход: источник поверх
        # ТОЙ ЖЕ пары (dataset, report), что и production прогон.
        self._wiring = HistoricalContextWiring(dataset, report)
        self._completed = False
        self._provisioned_keys: "set[tuple[str, str, int]]" = set()

    @property
    def ledger(self) -> HistoricalContextDeliveryLedger:
        return self._ledger

    # --- публичная операция ----------------------------------------------------

    def provision_all(self) -> "HistoricalContextIntegrationReport":
        """Provisioning ВСЕХ принятых событий отчёта (порядок доставки).
        Fail-closed: первый же отказ прекращает проход (частичной
        поставки контекстов не существует)."""
        if self._completed:
            raise HistoricalContextIntegrationError(
                "PROVISIONING_DUPLICATE",
                "provision_all: повторный вызов того же экземпляра "
                "запрещён (один проход на прогон; replay — новый прогон "
                "и новый integrator)")
        self._completed = True
        staged: "list[Tuple[HistoricalProvisioningEvidenceRow, HistoricalContextDelivery]]" = []
        for record in self._report.events:
            staged.append(self._provision_record(record))

        # Никакой delivery не публикуется до успешного provisioning ВСЕХ
        # событий. Ledger принимает весь batch одной атомарной операцией.
        staged_deliveries = tuple(item[1] for item in staged)
        try:
            delivery_indices = self._ledger.deliver_many(staged_deliveries)
        except HistoricalContextIntegrationError:
            raise
        except Exception as error:
            raise HistoricalContextIntegrationError(
                "HANDOFF_DELIVERY_FAILED",
                f"batch handoff отказал ({type(error).__name__}: {error}) — "
                "ни одна доставка не подтверждается (fail-closed)") from error

        if not isinstance(delivery_indices, tuple) or len(delivery_indices) != len(staged):
            raise HistoricalContextIntegrationError(
                "HANDOFF_DELIVERY_FAILED",
                "batch handoff вернул неверный набор delivery indices — "
                "результат не может быть принят")
        rows = tuple(
            replace(row, delivery_index=index)
            for (row, _delivery), index in zip(staged, delivery_indices)
        )
        return self._build_report(rows)

    # --- per-event provisioning ---------------------------------------------------

    def _provision_record(
            self, record: DeliveryRecord
    ) -> Tuple[HistoricalProvisioningEvidenceRow, HistoricalContextDelivery]:
        # --- (a) witness: резолв runtime_instance_id ---------------------
        rid = self._resolve_instance(record)
        self._verify_runtime_witness(record, rid)
        # --- (c) дедупликация provisioning --------------------------------
        key = (record.instrument_id, record.event_id,
               record.sequence_number)
        if key in self._provisioned_keys:
            raise HistoricalContextIntegrationError(
                "PROVISIONING_DUPLICATE",
                f"bound event (instrument_id={record.instrument_id!r}, "
                f"event_id={record.event_id!r}, sequence="
                f"{record.sequence_number}) уже provisioned — повторный "
                "provisioning запрещён (fail-closed)")
        self._provisioned_keys.add(key)
        # --- (d) СУЩЕСТВУЮЩИЙ Stage D (никакого дублирования логики) -------
        try:
            outcome = self._wiring.provision(
                runtime_instance_id=rid,
                execution_run_id=self._report.execution_run_id,
                instrument_id=record.instrument_id,
                stream_epoch=record.stream_epoch,
                bound_event_id=record.event_id,
                bound_event_sequence=record.sequence_number,
                min_bars_required=self._min_bars_required,
            )
        except HistoricalContextProvisioningError as error:
            # Typed отказ wiring ДО провайдера (CORRECTION-01/identity):
            # в здоровом прогоне невозможен (bound events — собственные
            # записи отчёта); фиксируется verbatim, fail-closed.
            raise HistoricalContextIntegrationError(
                "CONTEXT_NOT_PROVISIONED",
                f"Stage D wiring отказал (typed): {error}; "
                f"event_id={record.event_id!r}",
                evidence=self._failed_row(
                    record, rid, provider_status="INVALID",
                    wiring_reason=str(error))) from error
        # --- (e) identity validation результата (§5.1) --------------------
        if outcome.provider_status is not HistoricalProviderStatus.PROVISIONED:
            raise HistoricalContextIntegrationError(
                "CONTEXT_NOT_PROVISIONED",
                f"провайдер Stage D вернул "
                f"{outcome.provider_status.value} "
                f"(reason={outcome.reason!r}) для event_id="
                f"{record.event_id!r} — контекст не построен "
                "(fail-closed; причина сохранена verbatim)",
                evidence=self._failed_row(
                    record, rid,
                    provider_status=outcome.provider_status.value,
                    wiring_reason=outcome.reason))
        context = outcome.context
        if not isinstance(context, HistoricalContext):
            raise HistoricalContextIntegrationError(
                "CONTEXT_NOT_PROVISIONED",
                "PROVISIONED без HistoricalContext — нарушение "
                "инвариантов Stage D (fail-closed)")
        self._accept_context(record, rid, context)
        # --- (f) typed handoff ------------------------------------------------
        delivery = HistoricalContextDelivery(
            schema_version=CONTEXT_INTEGRATION_SCHEMA_VERSION,
            execution_run_id=self._report.execution_run_id,
            runtime_instance_id=rid,
            instrument_id=record.instrument_id,
            stream_epoch=record.stream_epoch,
            bound_event_id=record.event_id,
            bound_event_sequence=record.sequence_number,
            context=context,
            figi=record.figi,
            ticker=record.ticker,
            context_status=context.status.value,
            historical_context_sha256=context.historical_context_sha256,
        )
        # Возвращаем подготовленный конверт локально. Публикация будет
        # выполнена только после подготовки ВСЕХ событий в provision_all().
        # --- (g) evidence --------------------------------------------------------
        row = HistoricalProvisioningEvidenceRow(
            record_index=record.index,
            event_id=record.event_id,
            event_sequence_number=record.sequence_number,
            instrument_id=record.instrument_id,
            figi=record.figi,
            ticker=record.ticker,
            stream_epoch=record.stream_epoch,
            execution_run_id=self._report.execution_run_id,
            runtime_instance_id=rid,
            provider_status=outcome.provider_status.value,
            context_status=context.status.value,
            historical_context_sha256=context.historical_context_sha256,
            window_size=len(context.bars),
            oldest_sequence=context.oldest_sequence,
            newest_sequence=context.newest_sequence,
            min_bars_required=self._min_bars_required,
            dataset_sha256=self._report.dataset_sha256,
            report_status=self._report.status,
            delivered_count=self._report.delivered_count,
            wiring_reason=None,
            delivery_status=DELIVERY_HANDOFF_DELIVERED,
            delivery_index=None,
        )
        return row, delivery

    def _failed_row(self, record: DeliveryRecord, rid: str, *,
                    provider_status: str,
                    wiring_reason: Optional[str]
                    ) -> HistoricalProvisioningEvidenceRow:
        """Evidence-строка отказа (свидетельство отказа; delivery не
        подтверждается)."""
        return HistoricalProvisioningEvidenceRow(
            record_index=record.index,
            event_id=record.event_id,
            event_sequence_number=record.sequence_number,
            instrument_id=record.instrument_id,
            figi=record.figi,
            ticker=record.ticker,
            stream_epoch=record.stream_epoch,
            execution_run_id=self._report.execution_run_id,
            runtime_instance_id=rid,
            provider_status=provider_status,
            context_status=None,
            historical_context_sha256=None,
            window_size=None,
            oldest_sequence=None,
            newest_sequence=None,
            min_bars_required=self._min_bars_required,
            dataset_sha256=self._report.dataset_sha256,
            report_status=self._report.status,
            delivered_count=self._report.delivered_count,
            wiring_reason=wiring_reason,
            delivery_status=DELIVERY_HANDOFF_REFUSED,
            delivery_index=None,
        )

    # --- witness: два независимых источника identity (§4.1) ----------------------

    def _resolve_instance(self, record: DeliveryRecord) -> str:
        """РОВНО один экземпляр интеграции с ключом
        (instrument_id == record.instrument_id,
        execution_run_id == report.execution_run_id)."""
        matches = tuple(
            instance.runtime_instance_id
            for instance in self._integration.instances.values()
            if instance.instrument_id == record.instrument_id and
            instance.execution_run_id == self._report.execution_run_id
        )
        if len(matches) != 1:
            raise HistoricalContextIntegrationError(
                "INSTANCE_UNRESOLVED",
                f"instrument_id={record.instrument_id!r}: ожидается "
                f"РОВНО один runtime-экземпляр ключа (instrument_id, "
                f"execution_run_id), получено {len(matches)} "
                f"({matches!r}) — identity события не разрешается "
                "(fail-closed)")
        return matches[0]

    def _verify_runtime_witness(self, record: DeliveryRecord,
                                rid: str) -> None:
        """RUNTIME WITNESS: production-аудит слоя DECISION_STREAM должен
        подтверждать, что событие обработано ИМЕННО этим экземпляром
        (DC-1 payload: event_id/rid/execution_run_id/instrument_id/
        sequence_number/stream_epoch). РОВНО одна decision-запись на
        принятое событие; расхождение любого поля — typed refusal."""
        matches = []
        for journal_record in \
                self._integration.reader.journal.all_records():
            if journal_record.get("kind") != "decision":
                continue
            payload = journal_record.get("payload")
            if isinstance(payload, Mapping) and \
                    payload.get("event_id") == record.event_id:
                matches.append(payload)
        if len(matches) != 1:
            raise HistoricalContextIntegrationError(
                "RUNTIME_WITNESS_MISMATCH",
                f"event_id={record.event_id!r}: ожидается РОВНО одна "
                f"decision-запись DECISION_STREAM, получено "
                f"{len(matches)} — связь события с runtime-экземпляром "
                "не доказана production-аудитом (fail-closed)")
        payload = matches[0]
        checks = (
            ("runtime_instance_id", rid),
            ("execution_run_id", self._report.execution_run_id),
            ("instrument_id", record.instrument_id),
            ("sequence_number", record.sequence_number),
            ("stream_epoch", record.stream_epoch),
        )
        for field, expected in checks:
            actual = payload.get(field)
            if actual != expected:
                raise HistoricalContextIntegrationError(
                    "RUNTIME_WITNESS_MISMATCH",
                    f"event_id={record.event_id!r}: witness-поле "
                    f"{field} аудита {actual!r} != ожидаемого "
                    f"{expected!r} — событие обработано другим "
                    "identity (fail-closed)")

    # --- приёмка конверта (§3 Target Architecture) --------------------------------

    def _accept_context(self, record: DeliveryRecord, rid: str,
                        context: HistoricalContext) -> None:
        """Identity validation + self-hash + per-bar provenance. Любое
        несоответствие — typed refusal (частично валидный контекст не
        возвращается)."""
        checks = (
            ("runtime_instance_id", context.runtime_instance_id, rid,
             "IDENTITY_MISMATCH_RUNTIME_INSTANCE"),
            ("execution_run_id", context.execution_run_id,
             self._report.execution_run_id,
             "IDENTITY_MISMATCH_EXECUTION_RUN"),
            ("instrument_id", context.instrument_id,
             record.instrument_id, "IDENTITY_MISMATCH_INSTRUMENT"),
            ("stream_epoch", context.stream_epoch, record.stream_epoch,
             "IDENTITY_MISMATCH_STREAM_EPOCH"),
            ("bound_event_id", context.bound_event.event_id,
             record.event_id, "IDENTITY_MISMATCH_BOUND_EVENT_ID"),
            ("bound_event_sequence", context.bound_event.sequence_number,
             record.sequence_number,
             "IDENTITY_MISMATCH_BOUND_EVENT_SEQUENCE"),
        )
        for field, actual, expected, refusal in checks:
            if actual != expected:
                raise HistoricalContextIntegrationError(
                    refusal,
                    f"контекст event_id={record.event_id!r}: поле "
                    f"{field} конверта {actual!r} != ожидаемого "
                    f"{expected!r} (fail-closed)")
        if context.status.value not in _CONTEXT_STATUS_VALUES:
            raise HistoricalContextIntegrationError(
                "CONTEXT_STATUS_INVALID",
                f"context.status {context.status.value!r} вне закрытого "
                "словаря фабрики TC-2 (fail-closed)")
        if recomputed_historical_context_sha256(context) != \
                context.historical_context_sha256:
            raise HistoricalContextIntegrationError(
                "CONTEXT_INTEGRITY_FAILED",
                f"self-hash контекста event_id={record.event_id!r} не "
                "сошёлся (tamper detection; ATD-9; fail-closed)")
        self._verify_bar_provenance(record, context)

    def _verify_bar_provenance(self, record: DeliveryRecord,
                               context: HistoricalContext) -> None:
        """Per-bar provenance (§5.2): каждый бар окна обязан быть
        ПРИНЯТОЙ записью ТОГО ЖЕ отчёта (тот же instrument_id +
        stream_epoch, та же sequence_number/event_time/OHLCV, строго
        предшествующая bound event). Доказательство происхождения —
        принятый поток production прогона, НЕ произвольные значения."""
        accepted_by_sequence: "dict[int, DeliveryRecord]" = {}
        for accepted in self._report.events:
            if accepted.instrument_id == record.instrument_id and \
                    accepted.stream_epoch == record.stream_epoch:
                accepted_by_sequence[accepted.sequence_number] = accepted
        for bar in context.bars:
            if bar.sequence_number >= context.bound_event.sequence_number:
                raise HistoricalContextIntegrationError(
                    "BAR_PROVENANCE_MISMATCH",
                    f"бар sequence={bar.sequence_number} не строго "
                    f"предшествует bound event "
                    f"({context.bound_event.sequence_number}) — "
                    "lookahead в окне (fail-closed)")
            source = accepted_by_sequence.get(bar.sequence_number)
            if source is None:
                raise HistoricalContextIntegrationError(
                    "BAR_PROVENANCE_MISMATCH",
                    f"бар sequence={bar.sequence_number} окна не имеет "
                    f"принятой записи отчёта для instrument_id="
                    f"{record.instrument_id!r}/epoch="
                    f"{record.stream_epoch} — происхождение бара не "
                    "доказано (fail-closed)")
            if source.event_time != bar.event_time:
                raise HistoricalContextIntegrationError(
                    "BAR_PROVENANCE_MISMATCH",
                    f"бар sequence={bar.sequence_number}: event_time "
                    f"конверта {bar.event_time!r} != принятой записи "
                    f"{source.event_time!r} (fail-closed)")
            for field in ("open", "high", "low", "close", "volume"):
                if getattr(bar, field) != getattr(source, field):
                    raise HistoricalContextIntegrationError(
                        "BAR_PROVENANCE_MISMATCH",
                        f"бар sequence={bar.sequence_number}: поле "
                        f"{field} конверта {getattr(bar, field)!r} != "
                        f"принятой записи {getattr(source, field)!r} "
                        "(fail-closed)")

    # --- детерминированный сводный отчёт --------------------------------------------

    def _build_report(
            self, rows: Tuple[HistoricalProvisioningEvidenceRow, ...]
    ) -> "HistoricalContextIntegrationReport":
        complete = sum(
            1 for row in rows
            if row.context_status == HistoricalContextStatus.COMPLETE.value)
        insufficient = sum(
            1 for row in rows
            if row.context_status ==
            HistoricalContextStatus.INSUFFICIENT_HISTORY.value)
        empty = sum(
            1 for row in rows
            if row.context_status == HistoricalContextStatus.COMPLETE.value
            and row.window_size == 0)
        report = HistoricalContextIntegrationReport(
            schema_version=CONTEXT_INTEGRATION_SCHEMA_VERSION,
            execution_run_id=self._report.execution_run_id,
            stream_epoch=self._report.stream_epoch,
            dataset_sha256=self._report.dataset_sha256,
            report_status=self._report.status,
            delivered_count=self._report.delivered_count,
            provisioned_count=len(rows),
            handoff_count=self._ledger.count(),
            complete_contexts=complete,
            insufficient_contexts=insufficient,
            empty_windows=empty,
            min_bars_required=self._min_bars_required,
            runtime_instance_ids=tuple(sorted({
                row.runtime_instance_id for row in rows})),
            instrument_ids=tuple(sorted({
                row.instrument_id for row in rows})),
            evidence=rows,
            ledger_digest=self._ledger.digest(),
            report_sha256="",
        )
        # ATD-9: self-hash ПОСЛЕ сборки — canonical payload БЕЗ самого
        # hash-поля (прецедент TC-2 historical_context.py).
        payload = report.as_dict()
        payload.pop("report_sha256")
        object.__setattr__(
            report, "report_sha256", canonical_sha256(payload))
        return report


# --- сводный отчёт интеграции (детерминированный; ATD-9) -----------------------------

@dataclass(frozen=True)
class HistoricalContextIntegrationReport:
    """Неизменяемый детерминированный итог provisioning-стадии F2.
    report_sha256 = canonical_sha256(as_dict() БЕЗ самого hash-поля)."""

    schema_version: str
    execution_run_id: str
    stream_epoch: int
    dataset_sha256: str
    report_status: str
    delivered_count: int
    provisioned_count: int
    handoff_count: int
    complete_contexts: int
    insufficient_contexts: int
    empty_windows: int
    min_bars_required: Optional[int]
    runtime_instance_ids: Tuple[str, ...]
    instrument_ids: Tuple[str, ...]
    evidence: Tuple[HistoricalProvisioningEvidenceRow, ...]
    ledger_digest: str
    report_sha256: str

    def as_dict(self) -> Mapping:
        return jsonable_copy({
            "schema_version": self.schema_version,
            "execution_run_id": self.execution_run_id,
            "stream_epoch": self.stream_epoch,
            "dataset_sha256": self.dataset_sha256,
            "report_status": self.report_status,
            "delivered_count": self.delivered_count,
            "provisioned_count": self.provisioned_count,
            "handoff_count": self.handoff_count,
            "complete_contexts": self.complete_contexts,
            "insufficient_contexts": self.insufficient_contexts,
            "empty_windows": self.empty_windows,
            "min_bars_required": self.min_bars_required,
            "runtime_instance_ids": list(self.runtime_instance_ids),
            "instrument_ids": list(self.instrument_ids),
            "evidence": [row.as_dict() for row in self.evidence],
            "ledger_digest": self.ledger_digest,
            "report_sha256": self.report_sha256,
        })

    def canonical_json(self) -> str:
        return canonical_json(self.as_dict())


def recomputed_integration_report_sha256(
        report: HistoricalContextIntegrationReport) -> str:
    """Пересчёт self-hash сводного отчёта по текущим полям (tamper
    detection; ATD-9; прецедент TC-2 recomputed_historical_context_sha256)."""
    payload = report.as_dict()
    payload.pop("report_sha256")
    return canonical_sha256(payload)

@dataclass(frozen=True)
class HistoricalContextProductionRunOutcome:
    """Совокупный результат F2-прогона: НЕИЗМЕНЁННЫЙ production путь
    (отчёт, reconcile, результат HE-4) + provisioning-стадия."""

    delivery_report: DeliveryReport
    reconcile_summary: Mapping
    historical_run_result: HistoricalRunResult
    context_integration_report: HistoricalContextIntegrationReport
    delivery_ledger: HistoricalContextDeliveryLedger


class HistoricalContextProductionPipeline:
    """F2 production-вход исторического контура: СУЩЕСТВУЮЩИЙ production
    путь как есть (build → run → finalize_audit → results collect) +
    НОВАЯ стадия provisioning Historical Context + typed handoff.

    * Один экземпляр — ОДИН прогон (контракт VirtualHistoryRunner:
      состояние компонентов одноразово; повторный прогон — новый
      pipeline).
    * min_bars_required — ТОЛЬКО pass-through (None = порог не заявлен;
      OD-4 — owner decision; F2 порог не выбирает).
    * Fail-closed: не-DELIVERED прогон / включённое исполнение /
      любой отказ provisioning — typed refusal; частичной поставки
      не существует.
    """

    def __init__(self, config: VirtualRunConfig, *,
                 min_bars_required: Optional[int] = None) -> None:
        if not isinstance(config, VirtualRunConfig):
            raise HistoricalContextIntegrationError(
                "PIPELINE_DATASET_MISMATCH",
                "config: ожидается VirtualRunConfig (HE-3); получено "
                f"{type(config).__name__}")
        if EXECUTION_DISABLED is not True:
            raise HistoricalContextIntegrationError(
                "EXECUTION_ENABLED_VIOLATION",
                "EXECUTION_DISABLED исторического контура нарушен — "
                "pipeline F2 не запускается")
        _validate_min_bars_required(min_bars_required)
        self._config = config
        self._min_bars_required = min_bars_required
        self._run = False

    def run(self) -> HistoricalContextProductionRunOutcome:
        """Полный F2-прогон: существующий production путь + provisioning
        контекста КАЖДОГО принятого события + typed handoff."""
        if self._run:
            raise HistoricalContextIntegrationError(
                "PROVISIONING_DUPLICATE",
                "run: повторный запуск того же pipeline запрещён "
                "(каждый прогон — новая сборка; контракт HE-3)")
        self._run = True
        # 1-3. СУЩЕСТВУЮЩИЙ production путь (protected файлы не меняются).
        integration = VirtualIntegrationBuilder().build(self._config)
        _guards_or_fail(integration)
        runner = VirtualHistoryRunner(integration)
        report = runner.run()
        if report.status != _REPORT_STATUS_DELIVERED:
            # Прогон остановлен (clock/delivery/runtime rejection):
            # fail-closed честный итог — provisioning не выполняется.
            raise HistoricalContextIntegrationError(
                "PIPELINE_REPORT_NOT_DELIVERED",
                f"production прогон завершился status="
                f"{report.status!r} (stop_error={report.stop_error!r}, "
                f"rejected_event_id={report.rejected_event_id!r}) — "
                "provisioning контекста не выполняется (контракт "
                "Stage D требует DELIVERED)")
        reconcile = runner.finalize_audit()
        # 4. Существующий production сбор результатов (HE-4).
        sources = HistoricalRunSources.from_virtual_integration(
            dataset=self._config.dataset,
            delivery_report=report,
            integration=integration)
        run_result = HistoricalRunResultsCollector().collect(sources)
        # 5. F2 provisioning-стадия (real Stage D + handoff).
        integrator = HistoricalContextProductionIntegrator(
            dataset=self._config.dataset,
            report=report,
            integration=integration,
            min_bars_required=self._min_bars_required)
        integration_report = integrator.provision_all()
        return HistoricalContextProductionRunOutcome(
            delivery_report=report,
            reconcile_summary=dict(reconcile),
            historical_run_result=run_result,
            context_integration_report=integration_report,
            delivery_ledger=integrator.ledger,
        )
