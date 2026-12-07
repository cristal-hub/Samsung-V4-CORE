# virtual_execution/engine.py
# SAMSUNG V4 — STAGE H.7.5 IMPLEMENTATION V1 (GROUPS B/E/F/G — ENGINE CORE).
# VirtualExecutionEngine (ExecutionEngine) — фасад состояния исполнения
# (ED-1; BOUNDARIES §3; ROADMAP §2.2; прецедент-фасад
# virtual_position/manager.py).
#
# IMPLEMENTATION V1 / READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION
# ONLY / NO LIVE ORDERS / NO BROKER EXECUTION / NO REAL MONEY.
#
# ГРАНИЦЫ (BOUNDARIES §2.1; N-11/ED-19):
#   * движок НИКОГДА не вызывает vpm.apply()/advance()/on_reset()/
#     recover() — это glue (composition root); движок потребляет
#     публичные read-результаты РОВНО через внедрённый доверенный
#     PositionStateSource (ED-21) и возвращает обязательства apply glue
#     (ED-10);
#   * движок PositionJournal НЕ открывает — совместная инспекция
#     выполняется glue и передаётся движку верифицированной
#     (JointFillEvidence; R §6.2/§6.7);
#   * никаких приватных имён upstream-пакетов; никаких I/O/времени/
#     случайности/потоков в ядре (N-20; INV-14);
#   * никакого скрытого автоматического повтора операций; при
#     неоднозначности — fail-closed (execution_blocked).
#
# ПОРЯДОК ПРОТОКОЛА ДВУХ ЖУРНАЛОВ (ED-10; glue-исполнение):
#   Шаг 1  EJ: append fill_created (ордер PENDING→FILLED) — движок
#   Шаг 2  glue: vpm.apply(ИСХОДНЫЙ signal, ИСХОДНЫЙ verdict, цена)
#   Шаг 3  EJ: append fill_applied — движок (confirm_fill_applied) ПОСЛЕ
#          верификации всех якорей перехода
# append-before-state (INV-6): журнальная запись — ДО мутации реестров.

from __future__ import annotations

from typing import Any, Mapping, Optional, Protocol, Tuple, runtime_checkable

from risk_gate import RiskVerdict
from signal_interpretation import SignalRecord
from validators.immutability import jsonable_copy
from virtual_position import (
    CLOSED as VP_CLOSED,
    ExecutionPrice,
    FLAT as VP_FLAT,
    OPEN as VP_OPEN,
    OPENED as VP_OPENED,
    PositionOperationPolicy,
    PositionTransition,
    PositionView,
    validate_execution_price_causality,
)
from virtual_position.dictionaries import EVENT_TIME_ABSENT_DECLARED
from virtual_position.pricing import PriceRejection
from decision_stream import ResetNotice

from . import dictionaries as D
from . import lifecycle
from .errors import (
    ExecutionConfigError,
    ExecutionEvaluationError,
    ExecutionInputError,
    ExecutionStateError,
    PriceEvidenceUnavailable,
)
from .identity import is_hex64
from .journal import ExecutionJournal
from .models import (
    ExecutionConfig,
    ExecutionEngineSnapshot,
    FillOutcome,
    JointFillEvidence,
    OrderNotCreatedOutcome,
    PositionSnapshot,
    VirtualFill,
    VirtualOrder,
)
from .pricing import BarEvidence, PriceEvidenceProvider, WindowEventAnchors
from .validation import (
    require_allowed_verdict,
    require_closed_value,
    require_int,
    require_mapping,
    require_non_empty_str,
    validate_signal_verdict_pair,
    reconstruct_execution_price,
    reconstruct_signal,
    reconstruct_verdict,
)

# --- PositionStateSource (ED-21; протокол, реализуемый glue) --------------------


@runtime_checkable
class PositionStateSource(Protocol):
    """Доверенный read-only glue-источник позиционных данных поверх
    ПУБЛИЧНЫХ API VPM (ED-21; ARCHITECTURE §4.7.1). Единственный канал
    позиционных данных движка; вызывается ТОЛЬКО внутри
    последовательного однопоточного протокольного шага (fresh-by-
    construction; кэширование/перенос снимка между шагами ЗАПРЕЩЕНЫ)."""

    def position_view(self, rid: str) -> Optional[PositionView]:
        ...  # pragma: no cover - protocol

    def portfolio_freshness(self, rid: str) -> Mapping:
        ...  # pragma: no cover - protocol

    def is_applied(self, rid: str, decision_sha256: str) -> bool:
        ...  # pragma: no cover - protocol

    def transition_for(self, rid: str,
                       decision_sha256: str) -> Optional[PositionTransition]:
        ...  # pragma: no cover - protocol

    def confirmed_watermark(self, rid: str) -> Optional[Tuple[int, int]]:
        ...  # pragma: no cover - protocol

    def applied_watermark(self, rid: str) -> Optional[Tuple[int, int]]:
        ...  # pragma: no cover - protocol

    def reset_version_anchor(self, rid: str) -> Optional[int]:
        ...  # pragma: no cover - protocol

    def epoch_floor(self, rid: str) -> Optional[int]:
        ...  # pragma: no cover - protocol

    def policy_config_sha256(self) -> str:
        ...  # pragma: no cover - protocol


_STATE_SOURCE_METHODS = (
    "position_view", "portfolio_freshness", "is_applied",
    "transition_for", "confirmed_watermark", "applied_watermark",
    "reset_version_anchor", "epoch_floor", "policy_config_sha256",
)


class PositionStateSourceUnavailable(ExecutionEvaluationError):
    """Отказ источника позиционных данных (glue-фиксация отказа VPM:
    view отсутствует / неоднозначный слот / структурная ошибка).
    reason — закрытая причина POSITION_VIEW_* (ED-21/U-11)."""

    def __init__(self, reason: str, detail: str = "") -> None:
        self.reason = reason
        self.detail = detail
        super().__init__(f"PositionStateSourceUnavailable({reason!r}): "
                         f"{detail}")


def _wm_tuple(value) -> Optional[Tuple[int, int]]:
    """CORRECTION D (ТЗ §4/§5): контрактная форма watermark — None либо
    [epoch, version] из ДВУХ целых (bool НЕ является int-компонентом).
    Неконтрактная форма → типизированный POSITION_VIEW_INVALID
    (никакой молчаливой нормализации/подмены; fail-closed)."""
    if value is None:
        return None
    if not (isinstance(value, (list, tuple)) and len(value) == 2):
        raise PositionStateSourceUnavailable(
            "POSITION_VIEW_INVALID",
            f"watermark {value!r} вне контрактной формы "
            "[epoch, version] (CORRECTION D §4)")
    for item in value:
        if isinstance(item, bool) or not isinstance(item, int):
            raise PositionStateSourceUnavailable(
                "POSITION_VIEW_INVALID",
                f"watermark {value!r}: компоненты обязаны быть int "
                "(не bool) — неконтрактная форма (CORRECTION D §4)")
    return (int(value[0]), int(value[1]))


class ExecutionEngine:
    """VirtualExecutionEngine — фасад состояния исполнения H.7.5 (ED-1).

    Псевдоним ExecutionEngine экспортируется пакетом (ТЗ GROUP G).
    Единственный владелец реестров ордеров/филлов; glue — оркестратор
    протокола (ARCHITECTURE §3).

    Статус восстановления (PD-13-зеркало [ФАКТ manager.py:217-226]):
    пустой журнал → RECOVERED_EMPTY (операции доступны); непустой
    (реинжекция L2) → UNRECOVERED — до recover() операции недоступны."""

    def __init__(self, *, policy: PositionOperationPolicy,
                 config: ExecutionConfig,
                 state_source: PositionStateSource,
                 journal: Optional[ExecutionJournal] = None) -> None:
        if not isinstance(policy, PositionOperationPolicy):
            raise ExecutionConfigError(
                "policy: ожидается PositionOperationPolicy (VP-2); "
                f"получено {type(policy).__name__}")
        if not isinstance(config, ExecutionConfig):
            raise ExecutionConfigError(
                "config: ожидается ExecutionConfig (ED-18); получено "
                f"{type(config).__name__}")
        missing = [name for name in _STATE_SOURCE_METHODS
                   if not callable(getattr(state_source, name, None))]
        if missing:
            raise ExecutionConfigError(
                "state_source: ожидается реализация протокола "
                f"PositionStateSource (ED-21); отсутствуют методы "
                f"{missing}")
        if journal is not None and not isinstance(journal, ExecutionJournal):
            raise ExecutionConfigError(
                "journal: ожидается ExecutionJournal (ED-13) или None")
        self._policy = policy
        self._config = config
        self._state_source = state_source
        self._journal = journal if journal is not None else ExecutionJournal()
        # --- привязка разделяемой политики (§4.7.6; без приватного
        # доступа VPM): policy.position_config_sha256 ==
        # state_source.policy_config_sha256 (== публичный vpm.config_sha256)
        source_sha = self._state_source.policy_config_sha256()
        if source_sha != policy.position_config_sha256:
            raise ExecutionConfigError(
                "дефект композиции: policy.position_config_sha256 != "
                f"state_source.policy_config_sha256 "
                f"({policy.position_config_sha256!r} != {source_sha!r}) — "
                "движок и VPM обязаны получить РОВНО ОДИН frozen объект "
                "политики (§4.7.6)")
        # --- реестры (BOUNDARIES §4; ключи начинаются с rid — INV-12) ----
        self._orders: dict = {}            # order_sha256 -> VirtualOrder
        self._decisions: dict = {}         # (rid, epoch, decision) -> sha
        self._order_context: dict = {}     # order_sha256 -> (signal, verdict)
        self._fills: dict = {}             # fill_sha256 -> VirtualFill
        self._fills_by_order: dict = {}    # order_sha256 -> fill_sha256
        self._instruments_by_rid: dict = {}  # rid -> instrument_id (ED-28)
        self._blocked_rids: list = []      # INV-20 карантин исполнения
        # CORRECTION C §4: счётчик ПОСЛЕДОВАТЕЛЬНЫХ отказов чтения
        # Position View per rid (изоляция экземпляров; сброс успешным
        # чтением; порог 2 → EXECUTION_BLOCKED-карантин rid). Ни авто-
        # восстановления, ни retry, ни wall-clock таймаутов (ТЗ §4.3):
        # единственный выход из карантина — вмешательство владельца.
        self._view_read_failures: dict = {}
        if self._journal.count() == 0:
            self._recovery_status: str = D.RECOVERY_STATUS_RECOVERED_EMPTY
        else:
            # Непустой журнал: «притворное» состояние невозможно
            # (PD-13-зеркало); recover() обязателен
            self._recovery_status = D.RECOVERY_STATUS_UNRECOVERED

    # --- read-only свойства/инспекция (GROUP G) --------------------------------

    @property
    def journal(self) -> ExecutionJournal:
        return self._journal

    @property
    def config(self) -> ExecutionConfig:
        return self._config

    @property
    def config_sha256(self) -> str:
        return self._config.execution_config_sha256

    @property
    def recovery_status(self) -> str:
        return self._recovery_status

    def blocked_runtime_instances(self) -> Tuple[str, ...]:
        return tuple(self._blocked_rids)

    def pending_orders(self, rid: Optional[str] = None) -> Tuple[VirtualOrder, ...]:
        if rid is None:
            return tuple(order for order in self._orders.values()
                         if lifecycle.is_outstanding(order))
        return tuple(order for order in self._orders.values()
                     if order.runtime_instance_id == rid
                     and lifecycle.is_outstanding(order))

    def order_for(self, rid: str,
                  decision_sha256: str) -> Optional[VirtualOrder]:
        key = (rid, decision_sha256)
        for (order_rid, _epoch, decision), sha in self._decisions.items():
            if order_rid == rid and decision == decision_sha256:
                return self._orders.get(sha)
        del key
        return None

    def fill_for(self, fill_sha256: str) -> Optional[VirtualFill]:
        return self._fills.get(fill_sha256)

    def incomplete_fills(self) -> Tuple[VirtualFill, ...]:
        """Полный набор незавершённых FILLED-без-ack операций (R §3.3.1
        шаг 3; сбор ДО любого пер-ордерного решения)."""
        return tuple(fill for fill in self._fills.values()
                     if fill.state == "CREATED")

    def snapshot(self) -> ExecutionEngineSnapshot:
        """Read-only инспекционный снимок (GROUP G; без раскрытия
        внутреннего состояния)."""
        return ExecutionEngineSnapshot(
            recovery_status=self._recovery_status,
            execution_enabled=self._config.execution_enabled,
            config_sha256=self.config_sha256,
            journal_count=self._journal.count(),
            journal_digest=self._journal.digest(),
            pending_order_count=len(self.pending_orders()),
            blocked_runtime_instances=tuple(self._blocked_rids),
            instruments_by_rid=dict(sorted(self._instruments_by_rid.items())),
            state_registry_size=len(self._decisions),
            order_count=len(self._orders),
            fill_count=len(self._fills),
        )

    # --- внутренние guards -------------------------------------------------------

    def _require_operational(self) -> None:
        """guard 0: операции недоступны до recover() (PD-13-зеркало)."""
        if self._recovery_status not in (
                D.RECOVERY_STATUS_RECOVERED,
                D.RECOVERY_STATUS_RECOVERED_EMPTY):
            raise ExecutionStateError(
                "ExecutionEngine: операции недоступны в статусе "
                f"{self._recovery_status!r} — выполните recover() "
                "(PD-13-зеркало; никакого «притворного» состояния)")

    def _require_not_blocked(self, rid: str) -> None:
        """INV-20 карантин: исполнение заблокированного экземпляра
        refuse-closed до вмешательства владельца."""
        if rid in self._blocked_rids:
            raise ExecutionStateError(
                f"ExecutionEngine: экземпляр {rid!r} находится в "
                "EXECUTION_BLOCKED (INV-20) — протокольные операции "
                "исполнения refuse-closed до разрешения владельца")

    def _check_policy_binding(self, rid: str) -> None:
        """§4.7.6: сверка привязки разделяемой политики на каждом
        протокольном шаге; расхождение → EXECUTION_BLOCKED (дефект
        композиции; владелец)."""
        source_sha = self._state_source.policy_config_sha256()
        if source_sha != self._policy.position_config_sha256:
            self._block_instance(
                rid, "PROTOCOL_VIOLATION",
                {"reason": "POLICY_CONFIG_SHA256_MISMATCH",
                 "policy": self._policy.position_config_sha256,
                 "source": source_sha})
            raise ExecutionStateError(
                "дефект композиции: policy/source config_sha256 "
                f"разошлись на шаге протокола для rid {rid!r} — "
                "EXECUTION_BLOCKED (§4.7.6)")

    def _block_instance(self, rid: Optional[str], reason: str,
                        anchors: Mapping) -> Mapping:
        """Запись execution_blocked (fail-closed; R §9) + карантин
        экземпляра."""
        payload = {
            "runtime_instance_id": rid,
            "reason": reason,
            "anchors": jsonable_copy(dict(anchors)),
        }
        record = self._journal.append("execution_blocked", rid, payload)
        if rid is not None and rid not in self._blocked_rids:
            self._blocked_rids.append(rid)
        return record

    def _protocol_violation(self, rid: Optional[str], operation: str,
                            detail: Mapping) -> Mapping:
        payload = {
            "reason": "PROTOCOL_VIOLATION",
            "operation": operation,
            "detail": jsonable_copy(dict(detail)),
        }
        return self._journal.append("execution_protocol_violation", rid,
                                    payload)

    def _evaluation_error(self, rid: Optional[str], stage: str,
                          detail: Mapping) -> Mapping:
        payload = {
            "stage": stage,
            "detail": jsonable_copy(dict(detail)),
        }
        return self._journal.append("execution_evaluation_error", rid,
                                    payload)

    # --- CORRECTION A: диагностическая запись risk-фазы composition ----

    def record_risk_phase_view_failure(self, signal: SignalRecord,
                                       reason: str, detail: str) -> Mapping:
        """CORRECTION A (§4.7.7; ARCHITECTURE_H7_5): диагностическая
        audit-only запись order_not_created(POSITION_VIEW_*) для отказа
        чтения Position View на risk-фазе composition root — РОВНО ДО
        Risk Gate (вердикта не существует; Risk Gate НЕ получает
        фиктивный ноль; ордер/филл НЕ создаются).

        Контракт:
          * причина — закрытый словарь POSITION_VIEW_REASONS (подмножество
            ратифицированного EXECUTION_REASON_CODES; N-20 без новых
            значений);
          * ЕДИНСТВЕННЫЙ писатель ExecutionJournal остаётся движок —
            composition root вызывает РОВНО этот публичный метод (никаких
            прямых append из glue);
          * audit-only: НИКАКИХ мутаций реестров ордеров/филлов, НИКАКИХ
            переходов автомата; запись наблюдаема read-only выборками
            журнала и в детальном отчёте координатора."""
        self._require_operational()
        if not isinstance(signal, SignalRecord):
            raise ExecutionInputError(
                "signal обязан быть DC-5 SignalRecord (signal_"
                f"interpretation H.7.1); получено {type(signal).__name__}")
        if reason not in D.POSITION_VIEW_REASONS:
            raise ExecutionInputError(
                f"reason {reason!r} вне закрытого набора "
                f"{list(D.POSITION_VIEW_REASONS)} (§4.7.7; N-20)")
        require_non_empty_str(detail, "detail")
        rid = signal.runtime_instance_id
        payload = {
            "reason": reason,
            "decision_sha256": signal.decision_sha256,
            "signal_sha256": signal.signal_sha256,
            "stream_epoch": signal.stream_epoch,
            "state_version_after": signal.state_version_after,
            "event_id": signal.event_id,
            "sequence_number": signal.sequence_number,
            "stage": "risk_context_position_view",
            "detail": {"note": detail, "risk_gate_invoked": False},
        }
        record = self._journal.append("order_not_created", rid, payload)
        # CORRECTION C §4: инкремент per-rid счётчика последовательных
        # отказов ПОСЛЕ диагностической записи; порог 2 →
        # EXECUTION_BLOCKED-карантин (note_position_view_failure)
        self.note_position_view_failure(rid, reason, detail)
        return record

    # --- CORRECTION C: систематическая политика отказа Position View ----

    def note_position_view_success(self, rid: str) -> None:
        """CORRECTION C (ТЗ §4.1): УСПЕШНОЕ чтение Position View сбрасывает
        счётчик последовательных отказов rid в 0 (per-rid изоляция).
        Публичный метод для glue (risk-фаза composition root)."""
        require_non_empty_str(rid, "rid")
        self._view_read_failures[rid] = 0

    def note_position_view_failure(self, rid: str, reason: str,
                                   detail: str = "") -> None:
        """CORRECTION C (ТЗ §4.1): отказ чтения Position View инкрементирует
        per-rid счётчик последовательных отказов. ВТОРОЙ ПОДРЯД отказ (без
        успешного чтения между ними) = «систематический отказ» →
        EXECUTION_BLOCKED-карантин экземпляра (INV-20; execution_blocked
        запись §4.7.7 строка 5): дальнейшие операции исполнения refuse-
        closed до вмешательства владельца. Никакого авто-восстановления,
        скрытых повторных запросов, retry-циклов и wall-clock таймаутов
        (ТЗ §4.3); успешное чтение между отказами сбрасывает счётчик."""
        require_non_empty_str(rid, "rid")
        if reason not in D.POSITION_VIEW_REASONS:
            raise ExecutionInputError(
                f"reason {reason!r} вне закрытого набора "
                f"{list(D.POSITION_VIEW_REASONS)} (N-20)")
        consecutive = self._view_read_failures.get(rid, 0) + 1
        self._view_read_failures[rid] = consecutive
        if consecutive >= 2:
            self._block_instance(rid, "SYSTEMATIC_POSITION_VIEW_FAILURE", {
                "reason_code": reason,
                "consecutive_failures": consecutive,
                "threshold": 2,
                "detail": detail,
                "note": "CORRECTION C §4.1: два последовательных отказа "
                        "Position View без успешного чтения между ними "
                        "= систематический отказ источника → "
                        "EXECUTION_BLOCKED; доставка rid остановлена до "
                        "вмешательства владельца",
            })

    def view_read_failure_counts(self) -> Mapping:
        """Read-only инспекция счётчика последовательных отказов Position
        View per rid (CORRECTION C §4; детальный отчёт/аудит)."""
        return dict(sorted(self._view_read_failures.items()))

    @staticmethod
    def _s_anchor(order: VirtualOrder) -> Tuple[int, int]:
        return (order.stream_epoch, order.state_version_after)

    # --- GROUP B/G: создание ордера (ED-18; ED-4; ED-5; ED-21) -------------------

    def process_allowed_decision(
            self, signal: SignalRecord, verdict: RiskVerdict, *,
            processing_timestamp: Optional[str] = None
    ) -> "VirtualOrder | OrderNotCreatedOutcome":
        """DC-8 точка входа: создание VirtualOrder по РАЗРЕШЁННОМУ
        вердикту при явном разрешении исполнения (R1; ED-9/ED-18).

        INV-1: ордер создаётся ТОЛЬКО при (allowed verdict) И
        (execution_enabled=True); умолчание — запрещено. Отказ
        наблюдаем: OrderNotCreatedOutcome + audit-only запись
        order_not_created (ED-18)."""
        self._require_operational()
        if not isinstance(signal, SignalRecord):
            raise ExecutionInputError(
                "signal обязан быть DC-5 SignalRecord "
                f"(signal_interpretation H.7.1); получено "
                f"{type(signal).__name__}")
        if not isinstance(verdict, RiskVerdict):
            raise ExecutionInputError(
                "verdict обязан быть DC-6 RiskVerdict (risk_gate "
                f"H.7.2.5); получено {type(verdict).__name__}")
        rid = signal.runtime_instance_id
        # PERMITTED ≠ приказ [ФАКТ]: не-allowed вердикт в движке — дефект
        # композиции (движку передаются только allowed-вердикты, ED-18)
        require_allowed_verdict(verdict)
        validate_signal_verdict_pair(signal, verdict)

        # --- разрешение исполнения (INV-1; ED-18) --------------------------
        if not self._config.execution_enabled:
            outcome = OrderNotCreatedOutcome(
                reason="EXECUTION_NOT_PERMITTED",
                runtime_instance_id=rid,
                decision_sha256=signal.decision_sha256,
                signal_sha256=signal.signal_sha256,
                event_id=signal.event_id,
                detail={"note": "execution_enabled=False (умолчание "
                                "fail-closed; N-12/ED-18)"},
            )
            self._journal.append(
                "order_not_created", rid,
                {"reason": outcome.reason,
                 "decision_sha256": signal.decision_sha256,
                 "signal_sha256": signal.signal_sha256,
                 "verdict_sha256": verdict.verdict_sha256,
                 "stream_epoch": signal.stream_epoch,
                 "state_version_after": signal.state_version_after,
                 "event_id": signal.event_id,
                 "sequence_number": signal.sequence_number,
                 "detail": dict(outcome.detail)},
                processing_timestamp=processing_timestamp)
            return outcome

        # --- карантин экземпляра (INV-20) ----------------------------------
        if rid in self._blocked_rids:
            outcome = OrderNotCreatedOutcome(
                reason="PROTOCOL_VIOLATION",
                runtime_instance_id=rid,
                decision_sha256=signal.decision_sha256,
                signal_sha256=signal.signal_sha256,
                event_id=signal.event_id,
                detail={"note": "экземпляр в EXECUTION_BLOCKED (INV-20); "
                                "новые ордера не создаются"},
            )
            self._journal.append(
                "order_not_created", rid,
                {"reason": outcome.reason,
                 "decision_sha256": signal.decision_sha256,
                 "signal_sha256": signal.signal_sha256,
                 "detail": dict(outcome.detail)},
                processing_timestamp=processing_timestamp)
            return outcome

        self._check_policy_binding(rid)

        # --- дедуп/конфликт (ED-4; LIFECYCLE §3) ---------------------------
        registry_key = (rid, signal.stream_epoch, signal.decision_sha256)
        existing_sha = self._decisions.get(registry_key)
        if existing_sha is not None:
            existing = self._orders[existing_sha]
            candidate_payload = self._order_identity_candidate(
                signal, verdict, rid)
            if candidate_payload["order_sha256"] == "":
                raise ExecutionStateError(
                    "конфликт дедупа (ED-4): кандидат identity не "
                    "собирается (DIRECTION/QUANTITY_UNAVAILABLE) при "
                    "занятом ключе — протокол-несогласованность")
            if existing.order_sha256 == candidate_payload["order_sha256"]:
                # Идемпотентный повтор: возврат существующего ордера;
                # состояние/журнал не меняются (повтор НЕ журналируется)
                return existing
            record = self._protocol_violation(rid, "process_allowed_decision",
                                              {
                "reason": "CONFLICTING_REQUEST",
                "key": {"runtime_instance_id": rid,
                        "stream_epoch": signal.stream_epoch,
                        "decision_sha256": signal.decision_sha256},
                "existing_order_sha256": existing.order_sha256,
                "proposed_order_sha256": candidate_payload["order_sha256"],
            })
            raise ExecutionStateError(
                "конфликт дедупа (ED-4): ключ "
                f"{registry_key} занят другим контентом "
                f"(existing={existing.order_sha256[:12]}…, proposed="
                f"{candidate_payload['order_sha256'][:12]}…); "
                f"запись {record.get('record_index')}")

        # --- ED-28: один instrument_id на runtime_instance_id ---------------
        known_instrument = self._instruments_by_rid.get(rid)
        if known_instrument is not None and \
                known_instrument != signal.instrument_id:
            self._protocol_violation(rid, "process_allowed_decision",
                                     {
                "reason": "MULTI_INSTRUMENT_FILL_FORBIDDEN",
                "known_instrument_id": known_instrument,
                "proposed_instrument_id": signal.instrument_id,
                "note": "ED-28: один instrument_id на "
                        "runtime_instance_id; мульти-инструментальный "
                        "FILL в одном rid ЗАПРЕЩЁН",
            })
            raise ExecutionStateError(
                "ED-28: экземпляр "
                f"{rid!r} уже обслуживает инструмент "
                f"{known_instrument!r}; сигнал несёт "
                f"{signal.instrument_id!r} — мульти-инструментальный "
                "FILL в одном rid ЗАПРЕЩЁН")

        # --- кардинальность: ≤1 outstanding-ордер на rid (ED-5 п.6) ---------
        if self.pending_orders(rid):
            outcome = OrderNotCreatedOutcome(
                reason="OUTSTANDING_ORDER_EXISTS",
                runtime_instance_id=rid,
                decision_sha256=signal.decision_sha256,
                signal_sha256=signal.signal_sha256,
                event_id=signal.event_id,
                detail={"note": "окно ED-27 действует в скоупе rid; "
                                "не более одного PENDING-ордера на rid"},
            )
            self._journal.append(
                "order_not_created", rid,
                {"reason": outcome.reason,
                 "decision_sha256": signal.decision_sha256,
                 "signal_sha256": signal.signal_sha256,
                 "detail": dict(outcome.detail)},
                processing_timestamp=processing_timestamp)
            return outcome

        # --- позиционный handoff: свежий снимок (ED-21; §4.7) ---------------
        try:
            snapshot = self._capture_snapshot(signal)
        except PositionStateSourceUnavailable as unavailable:
            # §4.7.7: отсутствующий/неоднозначный/устаревший/невалидный
            # снимок → order_not_created(POSITION_VIEW_*) — fail-closed;
            # никакой моментальной подмены причин
            outcome = OrderNotCreatedOutcome(
                reason=unavailable.reason,
                runtime_instance_id=rid,
                decision_sha256=signal.decision_sha256,
                signal_sha256=signal.signal_sha256,
                event_id=signal.event_id,
                detail={"note": unavailable.detail},
            )
            self._journal.append(
                "order_not_created", rid,
                {"reason": outcome.reason,
                 "decision_sha256": signal.decision_sha256,
                 "signal_sha256": signal.signal_sha256,
                 "detail": dict(outcome.detail)},
                processing_timestamp=processing_timestamp)
            return outcome
        view_payload = snapshot.position_view_payload
        status = view_payload.get("status")
        if signal.signal_kind == "ENTRY_SIGNAL" and status == VP_OPEN:
            outcome = OrderNotCreatedOutcome(
                reason="POSITION_OPEN_ENTRY_IGNORED",
                runtime_instance_id=rid,
                decision_sha256=signal.decision_sha256,
                signal_sha256=signal.signal_sha256,
                event_id=signal.event_id,
                detail={"note": "PD-2-зеркало на слое исполнения"},
            )
            self._journal.append(
                "order_not_created", rid,
                {"reason": outcome.reason,
                 "decision_sha256": signal.decision_sha256,
                 "signal_sha256": signal.signal_sha256,
                 "position_snapshot": snapshot.as_dict(),
                 "detail": dict(outcome.detail)},
                processing_timestamp=processing_timestamp)
            return outcome
        if signal.signal_kind == "EXIT_SIGNAL" and status == VP_FLAT:
            outcome = OrderNotCreatedOutcome(
                reason="NO_OPEN_POSITION_EXIT",
                runtime_instance_id=rid,
                decision_sha256=signal.decision_sha256,
                signal_sha256=signal.signal_sha256,
                event_id=signal.event_id,
                detail={"note": "PD-18-зеркало на слое исполнения"},
            )
            self._journal.append(
                "order_not_created", rid,
                {"reason": outcome.reason,
                 "decision_sha256": signal.decision_sha256,
                 "signal_sha256": signal.signal_sha256,
                 "position_snapshot": snapshot.as_dict(),
                 "detail": dict(outcome.detail)},
                processing_timestamp=processing_timestamp)
            return outcome

        # --- направление (ED-2; §4.3; PD-3) ----------------------------------
        if signal.signal_kind == "ENTRY_SIGNAL":
            direction = self._policy.direction_for(signal.instrument_id)
            if direction is None:
                outcome = OrderNotCreatedOutcome(
                    reason="DIRECTION_UNAVAILABLE",
                    runtime_instance_id=rid,
                    decision_sha256=signal.decision_sha256,
                    signal_sha256=signal.signal_sha256,
                    event_id=signal.event_id,
                    detail={"note": "PD-3: только явный OWNER_MAPPING; "
                                    "автопредположение запрещено"},
                )
                self._journal.append(
                    "order_not_created", rid,
                    {"reason": outcome.reason,
                     "decision_sha256": signal.decision_sha256,
                     "detail": dict(outcome.detail)},
                    processing_timestamp=processing_timestamp)
                return outcome
            side = "BUY" if direction == "LONG" else "SELL"
            quantity = self._policy.quantity_for(signal.instrument_id)
            quantity_basis = (
                "POLICY_FIXED_VALUE"
                if self._policy.quantity_policy.mode ==
                "OWNER_FIXED_VALUE" else "POLICY_MAPPING")
            if quantity is None:
                outcome = OrderNotCreatedOutcome(
                    reason="QUANTITY_UNAVAILABLE",
                    runtime_instance_id=rid,
                    decision_sha256=signal.decision_sha256,
                    signal_sha256=signal.signal_sha256,
                    event_id=signal.event_id,
                    detail={"note": "PD-4: отсутствие значения → ордер "
                                    "не создаётся; никаких дефолтов"},
                )
                self._journal.append(
                    "order_not_created", rid,
                    {"reason": outcome.reason,
                     "decision_sha256": signal.decision_sha256,
                     "detail": dict(outcome.detail)},
                    processing_timestamp=processing_timestamp)
                return outcome
        else:   # EXIT_SIGNAL (status == OPEN гарантирован выше)
            direction = view_payload.get("direction")
            if direction is None:
                outcome = OrderNotCreatedOutcome(
                    reason="DIRECTION_UNAVAILABLE",
                    runtime_instance_id=rid,
                    decision_sha256=signal.decision_sha256,
                    signal_sha256=signal.signal_sha256,
                    event_id=signal.event_id,
                    detail={"note": "EXIT-направление — публичное "
                                    "PositionView.direction"},
                )
                self._journal.append(
                    "order_not_created", rid,
                    {"reason": outcome.reason,
                     "decision_sha256": signal.decision_sha256,
                     "detail": dict(outcome.detail)},
                    processing_timestamp=processing_timestamp)
                return outcome
            side = "SELL" if direction == "LONG" else "BUY"
            quantity = view_payload.get("remaining_qty")
            quantity_basis = "EXIT_REMAINING_POSITION"
            if quantity is None:
                outcome = OrderNotCreatedOutcome(
                    reason="QUANTITY_UNAVAILABLE",
                    runtime_instance_id=rid,
                    decision_sha256=signal.decision_sha256,
                    signal_sha256=signal.signal_sha256,
                    event_id=signal.event_id,
                    detail={"note": "PD-5: EXIT-quantity = весь "
                                    "remaining_qty; значение недоступно"},
                )
                self._journal.append(
                    "order_not_created", rid,
                    {"reason": outcome.reason,
                     "decision_sha256": signal.decision_sha256,
                     "detail": dict(outcome.detail)},
                    processing_timestamp=processing_timestamp)
                return outcome

        # --- сборка ордера (frozen; identity вычисляется) -------------------
        order = VirtualOrder(
            runtime_instance_id=rid,
            execution_run_id=signal.execution_run_id,
            instrument_id=signal.instrument_id,
            decision_sha256=signal.decision_sha256,
            signal_sha256=signal.signal_sha256,
            verdict_sha256=verdict.verdict_sha256,
            stream_epoch=signal.stream_epoch,
            state_version_after=signal.state_version_after,
            event_id=signal.event_id,
            event_type=signal.event_type,
            sequence_number=signal.sequence_number,
            signal_kind=signal.signal_kind,
            side=side,
            quantity=float(quantity),
            quantity_basis=quantity_basis,
            order_policy_version=self._policy.position_policy_version,
            execution_config_sha256=self.config_sha256,
            created_event_binding={
                "event_id": signal.event_id,
                "stream_epoch": signal.stream_epoch,
                "state_version_after": signal.state_version_after,
            },
            eligible_bar_binding={
                "event_kind": D.ELIGIBLE_PRICE_EVENT_KINDS[0],
                "stream_epoch": signal.stream_epoch,
                "after_sequence_number": signal.sequence_number,
            },
            state="PENDING",
        )
        # append-before-state (INV-6): запись ДО мутации реестров
        self._journal.append(
            "order_created", rid,
            {"order": order.as_dict(),
             "position_snapshot": snapshot.as_dict()},
            processing_timestamp=processing_timestamp)
        self._orders[order.order_sha256] = order
        self._decisions[registry_key] = order.order_sha256
        self._order_context[order.order_sha256] = (signal, verdict)
        self._instruments_by_rid.setdefault(rid, signal.instrument_id)
        return order

    def _order_identity_candidate(self, signal: SignalRecord,
                                  verdict: RiskVerdict,
                                  rid: str) -> Mapping:
        """Кандидат identity ордера для дедуп-сверки (без стороны/
        количества: их детерминированные значения реконструируются по
        тем же правилам; РОВНО тот же алгоритм, что и при создании)."""
        from .identity import order_sha256_of
        try:
            view_payload = self._read_view_typed(rid)
        except PositionStateSourceUnavailable:
            # отказ чтения НИКОГДА не «подтверждает» контент: пустой
            # кандидат → конфликт дедупа → ExecutionStateError
            # (fail-closed; CORRECTION A-семантика сохранена)
            view_payload = None
        known_instrument = self._instruments_by_rid.get(rid)
        if known_instrument is not None and \
                known_instrument != signal.instrument_id:
            # ED-28-нарушение — конфликт в любом контенте
            known_instrument = None
        if signal.signal_kind == "ENTRY_SIGNAL":
            direction = self._policy.direction_for(signal.instrument_id)
            if direction is None:
                return {"order_sha256": ""}
            side = "BUY" if direction == "LONG" else "SELL"
            quantity = self._policy.quantity_for(signal.instrument_id)
            quantity_basis = (
                "POLICY_FIXED_VALUE"
                if self._policy.quantity_policy.mode ==
                "OWNER_FIXED_VALUE" else "POLICY_MAPPING")
        else:
            direction = (view_payload or {}).get("direction")
            if direction is None:
                return {"order_sha256": ""}
            side = "SELL" if direction == "LONG" else "BUY"
            quantity = (view_payload or {}).get("remaining_qty")
            quantity_basis = "EXIT_REMAINING_POSITION"
        if quantity is None:
            return {"order_sha256": ""}
        sha = order_sha256_of({
            "runtime_instance_id": rid,
            "execution_run_id": signal.execution_run_id,
            "instrument_id": signal.instrument_id,
            "decision_sha256": signal.decision_sha256,
            "signal_sha256": signal.signal_sha256,
            "verdict_sha256": verdict.verdict_sha256,
            "stream_epoch": signal.stream_epoch,
            "state_version_after": signal.state_version_after,
            "event_id": signal.event_id,
            "event_type": signal.event_type,
            "sequence_number": signal.sequence_number,
            "signal_kind": signal.signal_kind,
            "side": side,
            "quantity": float(quantity),
            "quantity_basis": quantity_basis,
            "order_policy_version": self._policy.position_policy_version,
            "execution_config_sha256": self.config_sha256,
            "created_event_binding": {
                "event_id": signal.event_id,
                "stream_epoch": signal.stream_epoch,
                "state_version_after": signal.state_version_after,
            },
            "eligible_bar_binding": {
                "event_kind": D.ELIGIBLE_PRICE_EVENT_KINDS[0],
                "stream_epoch": signal.stream_epoch,
                "after_sequence_number": signal.sequence_number,
            },
        })
        return {"order_sha256": sha}

    # --- ED-21: снимок позиции ----------------------------------------------------

    def _capture_snapshot(self, signal: SignalRecord) -> PositionSnapshot:
        """CORRECTION C §2.2/§2.3 (§4.7.5-зеркало): строгая проверка
        свежести Position View при создании ордера. Один протокольный
        шаг — один набор чтений источника; НИКАКИХ повторных запросов
        при отказе (ТЗ §4.3). Проверки:
        1) привязка к rid — запрос position_view(rid); envelope — РОВНО
        публичный PositionView (не-PositionView → INVALID; §2.6);
        2) stream_epoch обязателен при привязке к сигнальной эпохе
        (None → INVALID; никакой молчаливой подмены);
        3) ТОЧНОЕ равенство confirmed_watermark == S-якорю
        (S.stream_epoch, S.state_version_after) — операция создания
        ордера требует подтверждения сигнала S; равенство НЕ заменяется
        сравнением <=; более новая версия НЕ принимается за эквивалентную
        старой (§2.3);
        4) confirmed_watermark == "OPEN" при требуемой версии →
        fail-closed STALE (§2.5);
        5) живые якоря: view.stream_epoch == epoch_floor == сигнальная
        эпоха; reset_version_anchor/reset_seen фиксируются для сверки
        при использовании снимка (§2.4; pre-flight);
        6) неконтрактная форма freshness → INVALID (§2.6; никакой
        эвристической нормализации).
        CORRECTION C §4: успех/отказ чтения фиксируются per-rid счётчиком
        (note_position_view_success/note_position_view_failure)."""
        rid = signal.runtime_instance_id
        try:
            view = self._state_source.position_view(rid)
        except PositionStateSourceUnavailable as unavailable:
            self.note_position_view_failure(rid, unavailable.reason,
                                            unavailable.detail)
            raise
        except Exception as error:
            failure = PositionStateSourceUnavailable(
                "POSITION_VIEW_UNAVAILABLE",
                f"отказ источника позиционных данных для rid {rid!r}: "
                f"{type(error).__name__}: {error}")
            self.note_position_view_failure(rid, failure.reason,
                                            failure.detail)
            raise failure from error
        if view is None:
            failure = PositionStateSourceUnavailable(
                "POSITION_VIEW_UNAVAILABLE",
                f"position_view({rid!r}) == None (view отсутствует)")
            self.note_position_view_failure(rid, failure.reason,
                                            failure.detail)
            raise failure
        # CORRECTION C (§2.6): envelope источника — РОВНО публичный
        # PositionView; чужой объект/не-PositionView → INVALID
        if not isinstance(view, PositionView):
            failure = PositionStateSourceUnavailable(
                "POSITION_VIEW_INVALID",
                f"position_view({rid!r}) вернул {type(view).__name__} "
                "вместо публичного PositionView (структурно невалидный "
                "envelope; CORRECTION C §2.6)")
            self.note_position_view_failure(rid, failure.reason,
                                            failure.detail)
            raise failure
        if signal.stream_epoch is not None and view.stream_epoch is None:
            # CORRECTION C (§2.7 тест 9): обязательная привязка к
            # сигнальной эпохе без значения → INVALID (никакой
            # молчаливой подмены epoch_floor'ом)
            failure = PositionStateSourceUnavailable(
                "POSITION_VIEW_INVALID",
                f"view.stream_epoch is None при обязательной привязке к "
                f"сигнальной эпохе {signal.stream_epoch} (CORRECTION C "
                "§2.6)")
            self.note_position_view_failure(rid, failure.reason,
                                            failure.detail)
            raise failure
        if view.stream_epoch is not None and \
                (isinstance(view.stream_epoch, bool)
                 or not isinstance(view.stream_epoch, int)):
            # CORRECTION E (ТЗ §3): view.stream_epoch — РОВНО НАСТОЯЩИЙ
            # int (bool НЕ является int; числовые строки не принимаются)
            failure = PositionStateSourceUnavailable(
                "POSITION_VIEW_INVALID",
                f"view.stream_epoch {view.stream_epoch!r} вне "
                "контрактной формы НАСТОЯЩЕГО int (bool НЕ является "
                "int; числовые строки не принимаются) — CORRECTION E §3")
            self.note_position_view_failure(rid, failure.reason,
                                            failure.detail)
            raise failure
        try:
            view_payload = jsonable_copy(view.as_dict())
        except Exception as error:
            failure = PositionStateSourceUnavailable(
                "POSITION_VIEW_INVALID",
                f"position_view({rid!r}).as_dict() отказался "
                f"({type(error).__name__}: {error}) — структурно "
                "невалидный envelope (CORRECTION C §2.6)")
            self.note_position_view_failure(rid, failure.reason,
                                            failure.detail)
            raise failure from error
        try:
            freshness = jsonable_copy(
                dict(self._state_source.portfolio_freshness(rid)))
        except PositionStateSourceUnavailable as unavailable:
            self.note_position_view_failure(rid, unavailable.reason,
                                            unavailable.detail)
            raise
        except Exception as error:
            failure = PositionStateSourceUnavailable(
                "POSITION_VIEW_INVALID",
                f"portfolio_freshness({rid!r}) вернул не-Mapping "
                f"({type(error).__name__}: {error}) — некорректная "
                "структура freshness (CORRECTION C §2.6)")
            self.note_position_view_failure(rid, failure.reason,
                                            failure.detail)
            raise failure from error
        confirmed = freshness.get("confirmed_watermark")
        if confirmed == "OPEN":
            # CORRECTION C (§2.5): подтверждённая версия состояния
            # отсутствует, а операция создания ордера требует точного
            # подтверждения сигнала S → fail-closed
            failure = PositionStateSourceUnavailable(
                "POSITION_VIEW_STALE",
                f'confirmed_watermark == "OPEN" при операции, требующей '
                f"подтверждённой версии сигнала S "
                f"({signal.stream_epoch}, {signal.state_version_after}) "
                "(CORRECTION C §2.5; §4.7.5 п.3/п.4(i))")
            self.note_position_view_failure(rid, failure.reason,
                                            failure.detail)
            raise failure
        if isinstance(confirmed, (list, tuple)) and len(confirmed) == 2:
            # CORRECTION E (ТЗ §3): компоненты confirmed — РОВНО
            # НАСТОЯЩИЕ int (bool НЕ является int; числовые строки не
            # принимаются); никакой int()-нормализации, скрывающей
            # исходный тип ([True, 1] / ["1", "2"] → INVALID)
            if any(isinstance(item, bool) or not isinstance(item, int)
                   for item in confirmed):
                failure = PositionStateSourceUnavailable(
                    "POSITION_VIEW_INVALID",
                    f"freshness.confirmed_watermark {confirmed!r}: "
                    "компоненты обязаны быть НАСТОЯЩИМИ int (bool НЕ "
                    "является int; числовые строки не принимаются) — "
                    "CORRECTION E §3")
                self.note_position_view_failure(rid, failure.reason,
                                                failure.detail)
                raise failure
            # CORRECTION C (§2.3): ТОЧНОЕ равенство утверждённого
            # watermark сигналу S — эпоха И версия (равенство НЕ
            # заменяется сравнением <=; более новая версия НЕ принимается
            # за эквивалентную старой; более старая отклоняется)
            if (confirmed[0], confirmed[1]) != \
                    (signal.stream_epoch, signal.state_version_after):
                failure = PositionStateSourceUnavailable(
                    "POSITION_VIEW_STALE",
                    f"confirmed_watermark "
                    f"{(confirmed[0], confirmed[1])!r} != "
                    f"сигнальный якорь S "
                    f"({signal.stream_epoch}, "
                    f"{signal.state_version_after}) — точное равенство "
                    "эпохи И версии (CORRECTION C §2.3)")
                self.note_position_view_failure(rid, failure.reason,
                                                failure.detail)
                raise failure
            state_version_binding = {
                "confirmed_watermark": [confirmed[0], confirmed[1]]}
        else:
            failure = PositionStateSourceUnavailable(
                "POSITION_VIEW_INVALID",
                f"freshness.confirmed_watermark {confirmed!r} вне "
                "контрактной формы (\"OPEN\" | [epoch, version])")
            self.note_position_view_failure(rid, failure.reason,
                                            failure.detail)
            raise failure
        try:
            applied = _wm_tuple(
                self._state_source.applied_watermark(rid))
        except PositionStateSourceUnavailable as unavailable:
            self.note_position_view_failure(rid, unavailable.reason,
                                            unavailable.detail)
            raise
        reset_anchor = self._state_source.reset_version_anchor(rid)
        # CORRECTION D (ТЗ §4): reset_version_anchor — контрактная форма
        # None | int (bool НЕ является int); никакой нормализации
        if reset_anchor is not None and (isinstance(reset_anchor, bool)
                or not isinstance(reset_anchor, int)):
            failure = PositionStateSourceUnavailable(
                "POSITION_VIEW_INVALID",
                f"reset_version_anchor {reset_anchor!r} вне контрактной "
                "формы (None | int) — CORRECTION D §4")
            self.note_position_view_failure(rid, failure.reason,
                                            failure.detail)
            raise failure
        epoch_floor = self._state_source.epoch_floor(rid)
        # CORRECTION D (ТЗ §4): epoch_floor=None НЕ является допустимым
        # пропуском проверки — отсутствующее обязательное поле привязки
        # к эпохе → INVALID (строгая форма int, не bool)
        if epoch_floor is None or isinstance(epoch_floor, bool) \
                or not isinstance(epoch_floor, int):
            failure = PositionStateSourceUnavailable(
                "POSITION_VIEW_INVALID",
                f"epoch_floor({rid!r}) {epoch_floor!r} отсутствует или "
                "вне контрактной формы int при обязательной привязке к "
                f"сигнальной эпохе {signal.stream_epoch} "
                "(CORRECTION D §4)")
            self.note_position_view_failure(rid, failure.reason,
                                            failure.detail)
            raise failure
        # CORRECTION D (ТЗ §4): reset_seen обязан присутствовать и иметь
        # НАСТОЯЩИЙ тип bool; bool(value)-нормализация неизвестных
        # значений ЗАПРЕЩЕНА
        if "reset_seen" not in freshness \
                or not isinstance(freshness.get("reset_seen"), bool):
            failure = PositionStateSourceUnavailable(
                "POSITION_VIEW_INVALID",
                f"freshness.reset_seen "
                f"{freshness.get('reset_seen')!r} отсутствует или не "
                "bool — обязательное поле (CORRECTION D §4)")
            self.note_position_view_failure(rid, failure.reason,
                                            failure.detail)
            raise failure
        reset_seen = freshness["reset_seen"]
        # staleness-проверки (§4.7.5): снимок валиден ТОЛЬКО при
        # согласованности живых якорей; СТРОГОЕ равенство
        # view.stream_epoch == epoch_floor == сигнальная эпоха
        if view.stream_epoch is not None \
                and view.stream_epoch != epoch_floor:
            failure = PositionStateSourceUnavailable(
                "POSITION_VIEW_STALE",
                f"view.stream_epoch {view.stream_epoch} != epoch_floor "
                f"{epoch_floor}")
            self.note_position_view_failure(rid, failure.reason,
                                            failure.detail)
            raise failure
        if epoch_floor != signal.stream_epoch:
            failure = PositionStateSourceUnavailable(
                "POSITION_VIEW_STALE",
                f"epoch_floor {epoch_floor} != сигнальная эпоха "
                f"{signal.stream_epoch} (снимок другой эпохи)")
            self.note_position_view_failure(rid, failure.reason,
                                            failure.detail)
            raise failure
        # CORRECTION C §4: УСПЕШНОЕ чтение и проверка снимка сбрасывает
        # счётчик последовательных отказов (ТЗ §4.1)
        self.note_position_view_success(rid)
        return PositionSnapshot(
            runtime_instance_id=rid,
            instrument_id=signal.instrument_id,
            execution_run_id=signal.execution_run_id,
            stream_epoch=view.stream_epoch
            if view.stream_epoch is not None else epoch_floor,
            state_version_binding=state_version_binding,
            applied_watermark_binding=applied,
            reset_version_anchor=reset_anchor,
            reset_seen=reset_seen,
            position_view_payload=view_payload,
            policy_config_sha256=self._policy.position_config_sha256,
        )

    def _read_view_typed(self, rid: str) -> Mapping:
        """CORRECTION C (ТЗ §3.1 — нормативная таблица классификации):
        типизированное чтение Position View для fill-фазы и дедупа.
        Классификация отказов:
          * source position_view(rid) == None          → UNAVAILABLE;
          * неожиданное исключение источника            → UNAVAILABLE;
          * не-PositionView / сломанный as_dict         → INVALID;
          * PositionInputError (неоднозначный слот)     → AMBIGUOUS
            (маппинг glue-источника VpmPositionStateSource пробрасывается
            как есть);
        успех → РОВНО PositionView.as_dict() (jsonable_copy).
        Ошибка чтения НИКОГДА не принимается за подтверждённое
        отсутствие позиции/нулевую экспозицию (CORRECTION A)."""
        try:
            view = self._state_source.position_view(rid)
        except PositionStateSourceUnavailable:
            raise
        except Exception as error:
            raise PositionStateSourceUnavailable(
                "POSITION_VIEW_UNAVAILABLE",
                f"отказ источника позиционных данных для rid {rid!r}: "
                f"{type(error).__name__}: {error}") from error
        if view is None:
            raise PositionStateSourceUnavailable(
                "POSITION_VIEW_UNAVAILABLE",
                f"position_view({rid!r}) == None (view отсутствует)")
        if not isinstance(view, PositionView):
            raise PositionStateSourceUnavailable(
                "POSITION_VIEW_INVALID",
                f"position_view({rid!r}) вернул {type(view).__name__} "
                "вместо публичного PositionView (структурно невалидный "
                "envelope; CORRECTION C §2.6)")
        try:
            return jsonable_copy(view.as_dict())
        except Exception as error:
            raise PositionStateSourceUnavailable(
                "POSITION_VIEW_INVALID",
                f"position_view({rid!r}).as_dict() отказался "
                f"({type(error).__name__}: {error}) — структурно "
                "невалидный envelope (CORRECTION C §2.6)") from error

    def _order_creation_view_snapshot(self,
                                      order_sha256: str) -> Optional[Mapping]:
        """CORRECTION C (§2.4): PositionSnapshot, захваченный при СОЗДАНИИ
        ордера (payload order_created; единственный источник якорей
        capture-момента; никаких повторных чтений источника —Journal
        собственный, ED-13). None при отсутствии записи (дефект журнала
        ловится recover(); здесь — консервативный пропуск сверки: сама
        сверка не может ввести ложный STALE)."""
        for record in self._journal.records_of_kind("order_created"):
            payload = record.get("payload") or {}
            order_payload = payload.get("order") or {}
            if order_payload.get("order_sha256") == order_sha256:
                snapshot = payload.get("position_snapshot")
                return dict(snapshot) if isinstance(snapshot, Mapping) \
                    else None
        return None

    # --- GROUP C/E: fill-фаза события T (ED-27 гейт окна; ED-20 pre-flight;
    #     ED-22 K1-resume; ED-8/U-5 provider) ---------------------------------------

    def fill_outstanding_orders(
            self, rid: str, window_event: "BarEvidence | WindowEventAnchors",
            price_provider: PriceEvidenceProvider, *,
            processing_timestamp: Optional[str] = None
    ) -> Tuple[FillOutcome, ...]:
        """Fill-фаза события T: гейт окна (ED-27) → bar-доказательства →
        pre-flight (ED-20) → fill_created; возврат обязательств apply
        для glue (ED-10). Гейт окна выполняется ДО advance window-
        события (INV-17a/17b; INV-20).

        window_event — BarEvidence (ED-23, для BAR_CLOSED) или
        WindowEventAnchors (якоря не-барового accepted-события либо
        «голый» anchor нарушения handoff): не-баровое событие НЕ
        квалифицирует ордер (ED-6) и штатно отменяет его ДО advance
        (EXECUTION_WINDOW_EXPIRED); BAR_CLOSED без bar-payload →
        отмена по ED-8 (P §1.4.2 п.6)."""
        self._require_operational()
        require_non_empty_str(rid, "rid")
        if not isinstance(window_event, (BarEvidence, WindowEventAnchors)):
            raise ExecutionInputError(
                "window_event: ожидается BarEvidence (ED-23) или "
                "WindowEventAnchors; получено "
                f"{type(window_event).__name__}")
        if not callable(getattr(price_provider, "price_for", None)):
            raise ExecutionInputError(
                "price_provider: ожидается реализация протокола "
                "PriceEvidenceProvider (price_for)")
        self._require_not_blocked(rid)
        self._check_policy_binding(rid)

        outstanding = self.pending_orders(rid)
        if len(outstanding) > 1:
            self._protocol_violation(rid, "fill_outstanding_orders", {
                "reason": "MULTIPLE_OUTSTANDING_ORDERS",
                "count": len(outstanding),
                "note": "ED-5: не более одного PENDING-ордера на rid",
            })
            raise ExecutionStateError(
                f"ED-5: >1 PENDING-ордера на rid {rid!r}")
        outcomes: list = []
        # K1-resume: FILLED-ордера без ack (окно сбоя шагов 2-3)
        for order in self._orders.values():
            if order.runtime_instance_id != rid or order.state != "FILLED":
                continue
            outcome = self._resume_filled_order(order, rid,
                                                processing_timestamp)
            outcomes.append(outcome)
            if outcome.kind in ("EXECUTION_BLOCKED", "EVALUATION_ERROR"):
                return tuple(outcomes)
        if not outstanding:
            return tuple(outcomes)
        order = outstanding[0]
        try:
            confirmed = _wm_tuple(
                self._state_source.confirmed_watermark(rid))
        except PositionStateSourceUnavailable as unavailable:
            # CORRECTION D (§4/§5): неконтрактная форма confirmed —
            # fail-closed исход fill-фазы (EVALUATION_ERROR; §4.7.7)
            self._evaluation_error(rid, "window_gate", {
                "reason": unavailable.reason,
                "note": f"confirmed_watermark неконтрактной формы: "
                        f"{unavailable.detail}",
            })
            return (FillOutcome(
                kind="EVALUATION_ERROR",
                runtime_instance_id=rid,
                order_sha256=order.order_sha256,
                fill_sha256=None,
                decision_sha256=order.decision_sha256,
                detail={"stage": "window_gate",
                        "reason": unavailable.reason},
            ),)
        if confirmed != self._s_anchor(order):
            # шаг 2.0-б: окно УЖЕ ЗАКРЫТО (нарушение INV-17b) — НИКАКОГО
            # fill, НИКАКОЙ ретроспективной отмены: fail-closed (INV-20)
            self._block_instance(rid, "PROTOCOL_VIOLATION", {
                "reason": "EXECUTION_WINDOW_ALREADY_CLOSED",
                "order_sha256": order.order_sha256,
                "signal_anchors": {
                    "stream_epoch": order.stream_epoch,
                    "state_version_after": order.state_version_after,
                    "event_id": order.event_id,
                    "sequence_number": order.sequence_number,
                },
                "confirmed_watermark": list(confirmed)
                if confirmed is not None else None,
                "note": "INV-17b/INV-20: PENDING-ордер пережил advance; "
                        "владелец",
            })
            self._protocol_violation(rid, "window_gate", {
                "reason": "EXECUTION_WINDOW_ALREADY_CLOSED",
                "order_sha256": order.order_sha256,
            })
            outcomes.append(FillOutcome(
                kind="EXECUTION_BLOCKED",
                runtime_instance_id=rid,
                order_sha256=order.order_sha256,
                fill_sha256=None,
                decision_sha256=order.decision_sha256,
                detail={"reason": "EXECUTION_WINDOW_ALREADY_CLOSED",
                        "confirmed_watermark": list(confirmed)
                        if confirmed is not None else None},
            ))
            return tuple(outcomes)
        evidence_dict = window_event.as_dict()
        if not lifecycle.qualification_matches(order, evidence_dict):
            # шаг 2.0-а: штатное истечение окна ДО advance (ED-27;
            # ТОЛЬКО при ОТКРЫТОМ окне — подтверждено выше)
            order, kind = lifecycle.transition_order(order, "CANCELLED")
            if kind is None:   # pragma: no cover — PENDING→CANCELLED
                raise ExecutionStateError(
                    "неожиданный идемпотентный исход отмены")
            self._journal.append(
                "order_cancelled", rid,
                {"order_sha256": order.order_sha256,
                 "cancellation_reason": "EXECUTION_WINDOW_EXPIRED",
                 "state": order.state,
                 "triggering_anchors": {
                     "event_id": window_event.event_id,
                     "event_type": window_event.event_type,
                     "sequence_number": window_event.sequence_number,
                     "stream_epoch": window_event.stream_epoch,
                 },
                 "window_confirmed": list(confirmed),
                 "before_advance": True},
                processing_timestamp=processing_timestamp)
            self._orders[order.order_sha256] = order
            outcomes.append(FillOutcome(
                kind="ORDER_CANCELLED",
                runtime_instance_id=rid,
                order_sha256=order.order_sha256,
                fill_sha256=None,
                decision_sha256=order.decision_sha256,
                cancellation_reason="EXECUTION_WINDOW_EXPIRED",
                detail={"by_event_id": window_event.event_id,
                        "before_advance": True},
            ))
            return tuple(outcomes)
        if not isinstance(window_event, BarEvidence):
            # BAR_CLOSED без bar-payload («голый» anchor — нарушение
            # handoff; P §1.4.2 п.6): отмена по ED-8, никакой фабрикации
            # OHLC; provider НЕ вызывается (вызов невозможен без
            # иммутабельных bar-доказательств)
            cancelled, kind = lifecycle.transition_order(order, "CANCELLED")
            self._journal.append(
                "order_cancelled", rid,
                {"order_sha256": cancelled.order_sha256,
                 "cancellation_reason": "PRICE_EVIDENCE_UNAVAILABLE",
                 "state": cancelled.state,
                 "provider_reason": "INVALID_STRUCTURE",
                 "provider_detail": "голый anchor без bar-payload "
                                    "(нарушение handoff; P §1.4.2 п.6)",
                 "by_event_id": window_event.event_id,
                 "before_advance": True},
                processing_timestamp=processing_timestamp)
            self._orders[cancelled.order_sha256] = cancelled
            outcomes.append(FillOutcome(
                kind="ORDER_CANCELLED",
                runtime_instance_id=rid,
                order_sha256=cancelled.order_sha256,
                fill_sha256=None,
                decision_sha256=cancelled.decision_sha256,
                cancellation_reason="PRICE_EVIDENCE_UNAVAILABLE",
                detail={"provider_reason": "INVALID_STRUCTURE",
                        "by_event_id": window_event.event_id,
                        "bare_anchor": True},
            ))
            return tuple(outcomes)
        # --- fill-путь: provider ОДИН раз (ED-8/U-5; НОЛЬ retries) ----------
        try:
            price = price_provider.price_for(order=order,
                                             bar_evidence=window_event)
        except PriceEvidenceUnavailable as refusal:
            order, kind = lifecycle.transition_order(order, "CANCELLED")
            self._journal.append(
                "order_cancelled", rid,
                {"order_sha256": order.order_sha256,
                 "cancellation_reason": "PRICE_EVIDENCE_UNAVAILABLE",
                 "state": order.state,
                 "provider_reason": refusal.reason,
                 "provider_detail": refusal.detail,
                 "by_event_id": window_event.event_id,
                 "before_advance": True},
                processing_timestamp=processing_timestamp)
            self._orders[order.order_sha256] = order
            outcomes.append(FillOutcome(
                kind="ORDER_CANCELLED",
                runtime_instance_id=rid,
                order_sha256=order.order_sha256,
                fill_sha256=None,
                decision_sha256=order.decision_sha256,
                cancellation_reason="PRICE_EVIDENCE_UNAVAILABLE",
                detail={"provider_reason": refusal.reason,
                        "by_event_id": window_event.event_id},
            ))
            return tuple(outcomes)
        except Exception as error:
            # неожиданное исключение provider → execution_evaluation_error
            # + fail-closed (ED-8/U-5; НИКАКОГО автоматического retry)
            self._evaluation_error(rid, "price_provider", {
                "error_class": type(error).__name__,
                "error_detail": str(error),
                "by_event_id": window_event.event_id,
                "note": "неожиданное исключение provider; НОЛЬ retries "
                        "(ED-8/U-5); fail-closed",
            })
            self._block_instance(rid, "PROTOCOL_VIOLATION", {
                "reason": "PROVIDER_UNEXPECTED_EXCEPTION",
                "by_event_id": window_event.event_id,
            })
            outcomes.append(FillOutcome(
                kind="EVALUATION_ERROR",
                runtime_instance_id=rid,
                order_sha256=order.order_sha256,
                fill_sha256=None,
                decision_sha256=order.decision_sha256,
                detail={"stage": "price_provider",
                        "error_class": type(error).__name__},
            ))
            return tuple(outcomes)
        outcome = self._preflight_and_fill(order, price, window_event, rid,
                                           processing_timestamp)
        outcomes.append(outcome)
        return tuple(outcomes)

    def _preflight_and_fill(self, order: VirtualOrder, price: ExecutionPrice,
                            window_event: BarEvidence, rid: str,
                            processing_timestamp: Optional[str]
                            ) -> FillOutcome:
        """Pre-flight (ED-20; LIFECYCLE §6) ДО fill_created; отказ цены →
        отмена ордера; прочие отказы → диагностика без мутаций."""
        signal, verdict = self._order_context[order.order_sha256]

        def cancel_invalid(detail: Mapping) -> FillOutcome:
            cancelled, kind = lifecycle.transition_order(order, "CANCELLED")
            self._journal.append(
                "order_cancelled", rid,
                {"order_sha256": cancelled.order_sha256,
                 "cancellation_reason": "PRICE_EVIDENCE_INVALID",
                 "state": cancelled.state,
                 "detail": jsonable_copy(dict(detail)),
                 "by_event_id": window_event.event_id,
                 "before_advance": True},
                processing_timestamp=processing_timestamp)
            self._orders[cancelled.order_sha256] = cancelled
            return FillOutcome(
                kind="ORDER_CANCELLED",
                runtime_instance_id=rid,
                order_sha256=cancelled.order_sha256,
                fill_sha256=None,
                decision_sha256=cancelled.decision_sha256,
                cancellation_reason="PRICE_EVIDENCE_INVALID",
                detail={**jsonable_copy(dict(detail)),
                        "by_event_id": window_event.event_id},
            )

        # п.7 цены: доверие/базис/политика/причинность/элигибильность
        if not self._policy.provider_registered(price.source):
            return cancel_invalid({
                "reason": "PROVIDER_NOT_REGISTERED",
                "source": price.source,
                "note": "NQ-5: source обязан состоять в реестре "
                        "policy.price_policy.provider_versions"})
        if price.price_basis != "OWNER_EXPLICIT":
            return cancel_invalid({"reason": "PRICE_BASIS_INVALID",
                                   "price_basis": price.price_basis})
        if price.price_source_policy != "LATER_EVENT":
            return cancel_invalid({"reason": "PRICE_SOURCE_POLICY_INVALID",
                                   "price_source_policy":
                                       price.price_source_policy})
        if price.time_policy != EVENT_TIME_ABSENT_DECLARED \
                or price.price_time is not None:
            return cancel_invalid({
                "reason": "PRICE_TIME_POLICY_INVALID",
                "time_policy": price.time_policy,
                "price_time": price.price_time,
                "note": "ED-24: ратифицирован "
                        "EVENT_TIME_ABSENT_DECLARED (price_time=None)"})
        try:
            validate_execution_price_causality(price, signal,
                                               policy=self._policy)
        except PriceRejection as rejection:
            return cancel_invalid({
                "reason": "CAUSALITY_REJECTED",
                "causality_reason": rejection.reason,
                "note": "та же публичная функция, что валидирует VPM "
                        "(guard 5) — согласование исходов pre-flight↔apply"})
        # п.5: элигибильность binding'а — цена РОВНО квалифицированного бара
        mismatch = []
        if price.event_id != window_event.event_id:
            mismatch.append("event_id")
        if price.sequence_number != window_event.sequence_number:
            mismatch.append("sequence_number")
        if price.stream_epoch != window_event.stream_epoch:
            mismatch.append("stream_epoch")
        if int(price.state_version) != int(window_event.state_version_after):
            mismatch.append("state_version")
        if mismatch:
            return cancel_invalid({
                "reason": "PRICE_ANCHOR_MISMATCH",
                "mismatched_fields": mismatch,
                "note": "цена другого события → PRICE_EVIDENCE_INVALID"})
        # п.3: отсутствие решения в state-registry применённых VPM
        if self._state_source.is_applied(rid, order.decision_sha256):
            self._block_instance(rid, "PROTOCOL_VIOLATION", {
                "reason": "DECISION_ALREADY_APPLIED",
                "order_sha256": order.order_sha256,
                "decision_sha256": order.decision_sha256,
                "note": "is_applied==True до fill_created — протокол-"
                        "нарушение (LIFECYCLE §6 п.3)",
            })
            return FillOutcome(
                kind="EXECUTION_BLOCKED",
                runtime_instance_id=rid,
                order_sha256=order.order_sha256,
                fill_sha256=None,
                decision_sha256=order.decision_sha256,
                detail={"reason": "DECISION_ALREADY_APPLIED"},
            )
        # п.5/п.6: свежий снимок + количество (INV-9; CORRECTION C §2.2/
        # §2.4: строгая проверка свежести НА ИСПОЛЬЗОВАНИИ снимка).
        # Один протокольный шаг — один набор чтений источника (ТЗ §4.3):
        # position_view + portfolio_freshness + applied_watermark +
        # reset_version_anchor + epoch_floor, РОВНО по одному разу.
        try:
            view_payload = self._read_view_typed(rid)
        except PositionStateSourceUnavailable as unavailable:
            self.note_position_view_failure(rid, unavailable.reason,
                                            unavailable.detail)
            self._evaluation_error(rid, "pre_flight", {
                "reason": unavailable.reason,
                "note": f"снимок недоступен/невалиден на pre-flight: "
                        f"{unavailable.detail}",
            })
            return FillOutcome(
                kind="EVALUATION_ERROR",
                runtime_instance_id=rid,
                order_sha256=order.order_sha256,
                fill_sha256=None,
                decision_sha256=order.decision_sha256,
                detail={"stage": "pre_flight",
                        "reason": unavailable.reason},
            )
        try:
            freshness = jsonable_copy(
                dict(self._state_source.portfolio_freshness(rid)))
        except PositionStateSourceUnavailable as unavailable:
            self.note_position_view_failure(rid, unavailable.reason,
                                            unavailable.detail)
            self._evaluation_error(rid, "pre_flight", {
                "reason": unavailable.reason,
                "note": f"freshness недоступна на pre-flight: "
                        f"{unavailable.detail}",
            })
            return FillOutcome(
                kind="EVALUATION_ERROR",
                runtime_instance_id=rid,
                order_sha256=order.order_sha256,
                fill_sha256=None,
                decision_sha256=order.decision_sha256,
                detail={"stage": "pre_flight",
                        "reason": unavailable.reason},
            )
        except Exception as error:
            failure = PositionStateSourceUnavailable(
                "POSITION_VIEW_INVALID",
                f"portfolio_freshness({rid!r}) вернул не-Mapping "
                f"({type(error).__name__}: {error}) — некорректная "
                "структура freshness (CORRECTION C §2.6)")
            self.note_position_view_failure(rid, failure.reason,
                                            failure.detail)
            self._evaluation_error(rid, "pre_flight", {
                "reason": failure.reason,
                "note": failure.detail,
            })
            return FillOutcome(
                kind="EVALUATION_ERROR",
                runtime_instance_id=rid,
                order_sha256=order.order_sha256,
                fill_sha256=None,
                decision_sha256=order.decision_sha256,
                detail={"stage": "pre_flight",
                        "reason": failure.reason},
            )
        try:
            applied = _wm_tuple(self._state_source.applied_watermark(rid))
        except PositionStateSourceUnavailable as unavailable:
            self.note_position_view_failure(rid, unavailable.reason,
                                            unavailable.detail)
            self._evaluation_error(rid, "pre_flight", {
                "reason": unavailable.reason,
                "note": f"applied_watermark неконтрактной формы: "
                        f"{unavailable.detail}",
            })
            return FillOutcome(
                kind="EVALUATION_ERROR",
                runtime_instance_id=rid,
                order_sha256=order.order_sha256,
                fill_sha256=None,
                decision_sha256=order.decision_sha256,
                detail={"stage": "pre_flight",
                        "reason": unavailable.reason},
            )
        live_reset_anchor = self._state_source.reset_version_anchor(rid)
        # CORRECTION D (ТЗ §4): reset_version_anchor — контрактная форма
        # None | int (bool не является int)
        if live_reset_anchor is not None and (
                isinstance(live_reset_anchor, bool)
                or not isinstance(live_reset_anchor, int)):
            self.note_position_view_failure(rid, "POSITION_VIEW_INVALID",
                                            "reset_version_anchor "
                                            f"{live_reset_anchor!r} вне "
                                            "контрактной формы")
            self._evaluation_error(rid, "pre_flight", {
                "reason": "POSITION_VIEW_INVALID",
                "note": f"reset_version_anchor {live_reset_anchor!r} "
                        "вне контрактной формы (None | int) — "
                        "CORRECTION D §4",
            })
            return FillOutcome(
                kind="EVALUATION_ERROR",
                runtime_instance_id=rid,
                order_sha256=order.order_sha256,
                fill_sha256=None,
                decision_sha256=order.decision_sha256,
                detail={"stage": "pre_flight",
                        "reason": "POSITION_VIEW_INVALID"},
            )
        epoch_floor = self._state_source.epoch_floor(rid)
        # CORRECTION D (ТЗ §4): epoch_floor=None НЕ является допустимым
        # пропуском проверки; форма — РОВНО int (не bool)
        if epoch_floor is None or isinstance(epoch_floor, bool) \
                or not isinstance(epoch_floor, int):
            self.note_position_view_failure(rid, "POSITION_VIEW_INVALID",
                                            "epoch_floor отсутствует/"
                                            f"не int: {epoch_floor!r}")
            self._evaluation_error(rid, "pre_flight", {
                "reason": "POSITION_VIEW_INVALID",
                "note": f"epoch_floor({rid!r}) {epoch_floor!r} "
                        "отсутствует или вне контрактной формы int при "
                        "обязательной привязке к эпохе ордера "
                        f"{order.stream_epoch} (CORRECTION D §4)",
            })
            return FillOutcome(
                kind="EVALUATION_ERROR",
                runtime_instance_id=rid,
                order_sha256=order.order_sha256,
                fill_sha256=None,
                decision_sha256=order.decision_sha256,
                detail={"stage": "pre_flight",
                        "reason": "POSITION_VIEW_INVALID"},
            )
        # CORRECTION D (ТЗ §4): reset_seen обязан присутствовать и иметь
        # НАСТОЯЩИЙ тип bool (никакой bool(value)-нормализации)
        if "reset_seen" not in freshness \
                or not isinstance(freshness.get("reset_seen"), bool):
            self.note_position_view_failure(rid, "POSITION_VIEW_INVALID",
                                            "freshness.reset_seen "
                                            "отсутствует или не bool")
            self._evaluation_error(rid, "pre_flight", {
                "reason": "POSITION_VIEW_INVALID",
                "note": f"freshness.reset_seen "
                        f"{freshness.get('reset_seen')!r} отсутствует "
                        "или не bool — обязательное поле (CORRECTION "
                        "D §4)",
            })
            return FillOutcome(
                kind="EVALUATION_ERROR",
                runtime_instance_id=rid,
                order_sha256=order.order_sha256,
                fill_sha256=None,
                decision_sha256=order.decision_sha256,
                detail={"stage": "pre_flight",
                        "reason": "POSITION_VIEW_INVALID"},
            )
        # CORRECTION C §4: УСПЕШНОЕ чтение набора снимка сбрасывает
        # счётчик последовательных отказов Position View
        self.note_position_view_success(rid)
        # CORRECTION C (§2.4; §4.7.5 (iii)): RESET-якоря не изменились
        # между захватом снимка (создание ордера) и его использованием
        # (fill-фаза): расхождение → снимок УСТАРВШИЙ (POSITION_VIEW_
        # STALE); никакого использования прежнего снимка после RESET
        creation = self._order_creation_view_snapshot(order.order_sha256)
        if creation is not None and (
                live_reset_anchor != creation.get("reset_version_anchor")
                or freshness.get("reset_seen")
                != creation.get("reset_seen", False)):
            self.note_position_view_failure(rid, "POSITION_VIEW_STALE",
                                            "reset-якоря изменились с "
                                            "момента capture")
            self._evaluation_error(rid, "pre_flight", {
                "reason": "POSITION_VIEW_STALE",
                "note": "reset-состояние изменилось между захватом "
                        "снимка и его использованием (CORRECTION C "
                        "§2.4; §4.7.5 (iii))",
                "captured": {
                    "reset_version_anchor":
                        creation.get("reset_version_anchor"),
                    "reset_seen": creation.get("reset_seen", False)},
                "live": {
                    "reset_version_anchor": live_reset_anchor,
                    "reset_seen": freshness.get("reset_seen")},
            })
            return FillOutcome(
                kind="EVALUATION_ERROR",
                runtime_instance_id=rid,
                order_sha256=order.order_sha256,
                fill_sha256=None,
                decision_sha256=order.decision_sha256,
                detail={"stage": "pre_flight",
                        "reason": "POSITION_VIEW_STALE"},
            )
        if epoch_floor != order.stream_epoch:
            self.note_position_view_failure(rid, "POSITION_VIEW_STALE",
                                            "epoch_floor != ордерная "
                                            "эпоха на pre-flight")
            self._evaluation_error(rid, "pre_flight", {
                "reason": "POSITION_VIEW_STALE",
                "epoch_floor": epoch_floor,
                "order_epoch": order.stream_epoch,
            })
            return FillOutcome(
                kind="EVALUATION_ERROR",
                runtime_instance_id=rid,
                order_sha256=order.order_sha256,
                fill_sha256=None,
                decision_sha256=order.decision_sha256,
                detail={"stage": "pre_flight",
                        "reason": "POSITION_VIEW_STALE"},
            )
        # CORRECTION C (§2.6): структурная валидация view (зеркало
        # composition._open_positions_count; N-20 — неизвестное значение
        # закрытого контракта — ошибка, а не молчаливое принятие)
        status = view_payload.get("status")
        if status not in (VP_FLAT, VP_OPEN):
            self.note_position_view_failure(rid, "POSITION_VIEW_INVALID",
                                            f"view.status {status!r}")
            self._evaluation_error(rid, "pre_flight", {
                "reason": "POSITION_VIEW_INVALID",
                "note": f"view.status {status!r} вне {{FLAT, OPEN}} "
                        "(CORRECTION C §2.6)",
            })
            return FillOutcome(
                kind="EVALUATION_ERROR",
                runtime_instance_id=rid,
                order_sha256=order.order_sha256,
                fill_sha256=None,
                decision_sha256=order.decision_sha256,
                detail={"stage": "pre_flight",
                        "reason": "POSITION_VIEW_INVALID"},
            )
        if status == VP_FLAT and (
                view_payload.get("position_id") is not None
                or view_payload.get("direction") is not None
                or view_payload.get("remaining_qty") is not None):
            self.note_position_view_failure(rid, "POSITION_VIEW_INVALID",
                                            "FLAT-инвариант нарушен")
            self._evaluation_error(rid, "pre_flight", {
                "reason": "POSITION_VIEW_INVALID",
                "note": "FLAT-view несёт вхождение (position_id/"
                        "direction/remaining_qty != None) — инвариант "
                        "нарушен (CORRECTION C §2.6)",
            })
            return FillOutcome(
                kind="EVALUATION_ERROR",
                runtime_instance_id=rid,
                order_sha256=order.order_sha256,
                fill_sha256=None,
                decision_sha256=order.decision_sha256,
                detail={"stage": "pre_flight",
                        "reason": "POSITION_VIEW_INVALID"},
            )
        if status == VP_OPEN and (
                view_payload.get("direction") not in ("LONG", "SHORT")
                or view_payload.get("remaining_qty") is None):
            self.note_position_view_failure(rid, "POSITION_VIEW_INVALID",
                                            "OPEN-инвариант нарушен")
            self._evaluation_error(rid, "pre_flight", {
                "reason": "POSITION_VIEW_INVALID",
                "note": "OPEN-view без direction/remaining_qty — "
                        "инвариант нарушен (CORRECTION C §2.6)",
            })
            return FillOutcome(
                kind="EVALUATION_ERROR",
                runtime_instance_id=rid,
                order_sha256=order.order_sha256,
                fill_sha256=None,
                decision_sha256=order.decision_sha256,
                detail={"stage": "pre_flight",
                        "reason": "POSITION_VIEW_INVALID"},
            )
        # CORRECTION E (ТЗ §3): view.stream_epoch — обязательный
        # НАСТОЯЩИЙ int (bool НЕ является int; числовые строки не
        # принимаются) и РОВНО эпоха исходного ордера на pre-flight
        # (единая строгая проверка с риск-фазой/созданием ордера — D-C/E-A)
        view_epoch = view_payload.get("stream_epoch")
        if view_epoch is None or isinstance(view_epoch, bool) \
                or not isinstance(view_epoch, int):
            self.note_position_view_failure(rid, "POSITION_VIEW_INVALID",
                                            "view.stream_epoch "
                                            f"{view_epoch!r} вне "
                                            "контрактной формы int")
            self._evaluation_error(rid, "pre_flight", {
                "reason": "POSITION_VIEW_INVALID",
                "note": f"view.stream_epoch {view_epoch!r} отсутствует "
                        "или вне контрактной формы НАСТОЯЩЕГО int (bool "
                        "НЕ является int; числовые строки не "
                        "принимаются) при обязательной привязке к эпохе "
                        f"ордера {order.stream_epoch} — CORRECTION E §3",
            })
            return FillOutcome(
                kind="EVALUATION_ERROR",
                runtime_instance_id=rid,
                order_sha256=order.order_sha256,
                fill_sha256=None,
                decision_sha256=order.decision_sha256,
                detail={"stage": "pre_flight",
                        "reason": "POSITION_VIEW_INVALID"},
            )
        if view_epoch != order.stream_epoch:
            self.note_position_view_failure(rid, "POSITION_VIEW_STALE",
                                            "view.stream_epoch != ордерная "
                                            "эпоха на pre-flight")
            self._evaluation_error(rid, "pre_flight", {
                "reason": "POSITION_VIEW_STALE",
                "view_epoch": view_epoch,
                "order_epoch": order.stream_epoch,
            })
            return FillOutcome(
                kind="EVALUATION_ERROR",
                runtime_instance_id=rid,
                order_sha256=order.order_sha256,
                fill_sha256=None,
                decision_sha256=order.decision_sha256,
                detail={"stage": "pre_flight",
                        "reason": "POSITION_VIEW_STALE"},
            )
        if order.signal_kind == "ENTRY_SIGNAL" and status == VP_OPEN:
            self._evaluation_error(rid, "pre_flight", {
                "reason": "POSITION_OPEN_ENTRY_IGNORED",
                "note": "позиция открылась после создания ордера — "
                        "дефект сборки/композиции (структурно "
                        "недостижимо при честной композиции)",
            })
            return FillOutcome(
                kind="EVALUATION_ERROR",
                runtime_instance_id=rid,
                order_sha256=order.order_sha256,
                fill_sha256=None,
                decision_sha256=order.decision_sha256,
                detail={"stage": "pre_flight",
                        "reason": "POSITION_OPEN_ENTRY_IGNORED"},
            )
        if order.signal_kind == "EXIT_SIGNAL" and status == VP_FLAT:
            self._evaluation_error(rid, "pre_flight", {
                "reason": "NO_OPEN_POSITION_EXIT",
                "note": "позиция закрылась после создания ордера — "
                        "дефект сборки/композиции",
            })
            return FillOutcome(
                kind="EVALUATION_ERROR",
                runtime_instance_id=rid,
                order_sha256=order.order_sha256,
                fill_sha256=None,
                decision_sha256=order.decision_sha256,
                detail={"stage": "pre_flight",
                        "reason": "NO_OPEN_POSITION_EXIT"},
            )
        if order.signal_kind == "ENTRY_SIGNAL":
            authority = self._policy.quantity_for(order.instrument_id)
        else:
            authority = view_payload.get("remaining_qty")
        if authority is None or float(authority) != float(order.quantity):
            self._evaluation_error(rid, "pre_flight", {
                "reason": "QUANTITY_AUTHORITY_MISMATCH",
                "order_quantity": order.quantity,
                "authority_quantity": authority,
                "note": "INV-9: расхождение записи с авторитетным "
                        "значением — дефект сборки → отказ ДО fill_created",
            })
            return FillOutcome(
                kind="EVALUATION_ERROR",
                runtime_instance_id=rid,
                order_sha256=order.order_sha256,
                fill_sha256=None,
                decision_sha256=order.decision_sha256,
                detail={"stage": "pre_flight",
                        "reason": "QUANTITY_AUTHORITY_MISMATCH"},
            )
        # п.8: отсутствие активной блокировки — проверено _require_not_blocked
        # --- Шаг 1 протокола: fill_created (append-before-state; INV-6) -----
        fill = VirtualFill(
            order_sha256=order.order_sha256,
            quantity=order.quantity,
            execution_price=price,
            execution_config_sha256=self.config_sha256,
            runtime_instance_id=rid,
            decision_sha256=order.decision_sha256,
            state="CREATED",
        )
        snapshot = PositionSnapshot(
            runtime_instance_id=rid,
            instrument_id=order.instrument_id,
            execution_run_id=order.execution_run_id,
            stream_epoch=order.stream_epoch,
            state_version_binding={"confirmed_watermark": list(
                self._s_anchor(order))},
            applied_watermark_binding=applied,
            reset_version_anchor=live_reset_anchor,
            reset_seen=bool(freshness.get("reset_seen", False)),
            position_view_payload=view_payload,
            policy_config_sha256=self._policy.position_config_sha256,
        )
        self._journal.append(
            "fill_created", rid,
            {"fill": fill.as_dict(),
             "execution_price": jsonable_copy(price.as_dict()),
             "recovery_inputs": {
                 "signal": jsonable_copy(signal.as_dict()),
                 "verdict": jsonable_copy(verdict.as_dict()),
                 "execution_price": jsonable_copy(price.as_dict()),
             },
             "position_snapshot": snapshot.as_dict(),
             "before_advance": True,
             "window_confirmed": list(self._s_anchor(order))},
            processing_timestamp=processing_timestamp)
        order = order.with_state("FILLED")
        self._orders[order.order_sha256] = order
        self._fills[fill.fill_sha256] = fill
        self._fills_by_order[order.order_sha256] = fill.fill_sha256
        return FillOutcome(
            kind="APPLY_OBLIGATION",
            runtime_instance_id=rid,
            order_sha256=order.order_sha256,
            fill_sha256=fill.fill_sha256,
            decision_sha256=order.decision_sha256,
            signal=signal,
            verdict=verdict,
            execution_price=price,
            detail={"before_advance": True},
        )

    def _resume_filled_order(self, order: VirtualOrder, rid: str,
                             processing_timestamp: Optional[str]
                             ) -> FillOutcome:
        """K1-resume (R §3.2; §12.2 сц.14): FILLED-ордер без ack —
        завершение шагов 2-3 при ОТКРЫТОМ окне; цена ИСКЛЮЧИТЕЛЬНО из
        recovery_inputs fill_created (ED-22; повторный вызов provider на
        recovery НЕ существует по построению — P §1.3)."""
        confirmed = _wm_tuple(self._state_source.confirmed_watermark(rid))
        if confirmed != self._s_anchor(order):
            # закрытое окно без RESET → fail-closed по умолчанию
            # (правило закрытого окна R §3.2)
            self._block_instance(rid, "PROTOCOL_VIOLATION", {
                "reason": "CLOSED_WINDOW_K1_UNRESOLVED",
                "order_sha256": order.order_sha256,
                "confirmed_watermark": list(confirmed)
                if confirmed is not None else None,
                "note": "FILLED-ордер с закрытым окном — fail-closed "
                        "(R §3.2); владелец",
            })
            return FillOutcome(
                kind="EXECUTION_BLOCKED",
                runtime_instance_id=rid,
                order_sha256=order.order_sha256,
                fill_sha256=self._fills_by_order.get(order.order_sha256),
                decision_sha256=order.decision_sha256,
                detail={"reason": "CLOSED_WINDOW_K1_UNRESOLVED"},
            )
        fill_sha = self._fills_by_order.get(order.order_sha256)
        if fill_sha is None:
            self._block_instance(rid, "PROTOCOL_VIOLATION", {
                "reason": "FILL_RECORD_MISSING",
                "order_sha256": order.order_sha256,
            })
            return FillOutcome(
                kind="EXECUTION_BLOCKED",
                runtime_instance_id=rid,
                order_sha256=order.order_sha256,
                fill_sha256=None,
                decision_sha256=order.decision_sha256,
                detail={"reason": "FILL_RECORD_MISSING"},
            )
        fill = self._fills[fill_sha]
        try:
            reconstructed = self._reconstruct_apply_inputs(order, fill)
        except ExecutionEvaluationError as error:
            self._block_instance(rid, "PROTOCOL_VIOLATION", {
                "reason": "RECONSTRUCTION_REFUSED",
                "order_sha256": order.order_sha256,
                "detail": str(error),
                "note": "ED-22: отказ/несовпадение реконструкции → "
                        "EXECUTION_BLOCKED (сц.10-13 §12.2)",
            })
            return FillOutcome(
                kind="EXECUTION_BLOCKED",
                runtime_instance_id=rid,
                order_sha256=order.order_sha256,
                fill_sha256=fill_sha,
                decision_sha256=order.decision_sha256,
                detail={"reason": "RECONSTRUCTION_REFUSED"},
            )
        if self._state_source.is_applied(rid, order.decision_sha256):
            self._block_instance(rid, "PROTOCOL_VIOLATION", {
                "reason": "DECISION_ALREADY_APPLIED",
                "order_sha256": order.order_sha256,
                "note": "K1-resume при is_applied==True — протокол-"
                        "нарушение",
            })
            return FillOutcome(
                kind="EXECUTION_BLOCKED",
                runtime_instance_id=rid,
                order_sha256=order.order_sha256,
                fill_sha256=fill_sha,
                decision_sha256=order.decision_sha256,
                detail={"reason": "DECISION_ALREADY_APPLIED"},
            )
        return FillOutcome(
            kind="APPLY_OBLIGATION",
            runtime_instance_id=rid,
            order_sha256=order.order_sha256,
            fill_sha256=fill_sha,
            decision_sha256=order.decision_sha256,
            signal=reconstructed["signal"],
            verdict=reconstructed["verdict"],
            execution_price=reconstructed["execution_price"],
            detail={"k1_resume": True, "before_advance": True},
        )

    def _reconstruct_apply_inputs(self, order: VirtualOrder,
                                  fill: VirtualFill) -> Mapping:
        """ED-22 Option A: сборка frozen-объектов из recovery_inputs
        fill_created + lineage-верификация ДО apply (R §8.2; сц.13)."""
        record = None
        for candidate in self._journal.records_of_kind("fill_created"):
            payload = candidate.get("payload") or {}
            fill_payload = payload.get("fill") or {}
            if fill_payload.get("fill_sha256") == fill.fill_sha256:
                record = candidate
                break
        if record is None:
            raise ExecutionEvaluationError(
                "recovery_inputs: fill_created запись не найдена "
                f"(fill_sha256={fill.fill_sha256[:12]}…)")
        payload = record.get("payload") or {}
        inputs = payload.get("recovery_inputs")
        if not isinstance(inputs, Mapping):
            raise ExecutionEvaluationError(
                "recovery_inputs отсутствуют/дефектны — K1-завершение "
                "невозможно: fail-closed (сц.10-12 §12.2; никакого "
                "fallback к иному источнику данных)")
        try:
            signal = reconstruct_signal(inputs.get("signal"))
            verdict = reconstruct_verdict(inputs.get("verdict"))
            price = reconstruct_execution_price(inputs.get("execution_price"))
        except Exception as error:
            raise ExecutionEvaluationError(
                f"реконструкция входов apply() не удалась: "
                f"{type(error).__name__}: {error}") from error
        # lineage-сверка против родословной ордера (сц.13)
        if signal.signal_sha256 != order.signal_sha256 or \
                signal.decision_sha256 != order.decision_sha256:
            raise ExecutionEvaluationError(
                "реконструированный SignalRecord не совпадает с "
                "родословной ордера (lineage mismatch) — отказ ДО apply")
        if verdict.verdict_sha256 != order.verdict_sha256:
            raise ExecutionEvaluationError(
                "реконструированный RiskVerdict не совпадает с "
                "родословной ордера (lineage mismatch) — отказ ДО apply")
        if price.execution_price_sha256 != \
                fill.execution_price.execution_price_sha256:
            raise ExecutionEvaluationError(
                "реконструированный ExecutionPrice не совпадает с "
                "identity цены филла — отказ ДО apply")
        validate_signal_verdict_pair(signal, verdict)
        return {"signal": signal, "verdict": verdict,
                "execution_price": price}

    # --- Шаг 3 протокола: confirm_fill_applied (ED-10; §4.6; §3.3) ---------------

    def confirm_fill_applied(self, fill_sha256: str,
                             transition: PositionTransition, *,
                             processing_timestamp: Optional[str] = None
                             ) -> Mapping:
        """Верификация якорей перехода (EVENT_ORDERING §3.3; публичные
        поля DC-7) + append fill_applied; no-op при РОВНО том же
        transition_binding (идемпотентность LIFECYCLE §2.2/§3)."""
        self._require_operational()
        if not is_hex64(fill_sha256):
            raise ExecutionInputError(
                f"fill_sha256: ожидается SHA-256 hexdigest; получено "
                f"{fill_sha256!r}")
        if not isinstance(transition, PositionTransition):
            raise ExecutionInputError(
                "transition: ожидается DC-7 PositionTransition "
                f"(virtual_position); получено "
                f"{type(transition).__name__}")
        fill = self._fills.get(fill_sha256)
        if fill is None:
            raise ExecutionStateError(
                f"confirm_fill_applied: филл {fill_sha256[:12]}… не "
                "зарегистрирован")
        order = self._orders.get(fill.order_sha256)
        if order is None:
            raise ExecutionStateError(
                "confirm_fill_applied: ордер "
                f"{fill.order_sha256[:12]}… не зарегистрирован")
        rid = order.runtime_instance_id
        binding = {
            "transition_sha256": transition.transition_sha256,
            "position_id": transition.position_id,
            "transition_kind": transition.transition_kind,
            "decision_sha256": transition.decision_sha256,
            "signal_sha256": transition.signal_sha256,
            "verdict_sha256": transition.verdict_sha256,
            "stream_epoch": transition.stream_epoch,
            "state_version_after": transition.state_version_after,
            "execution_price_sha256": transition.execution_price_sha256,
            "applied_watermark": list(_wm_tuple(
                self._state_source.applied_watermark(rid)))
            if self._state_source.applied_watermark(rid) is not None
            else None,
        }
        if fill.state == "APPLIED":
            existing = self._last_fill_applied_record(fill_sha256)
            if existing is not None and \
                    (existing.get("payload") or {}).get(
                        "transition_binding") == binding:
                # идемпотентный no-op: возврат существующей записи
                return existing
            self._block_instance(rid, "PROTOCOL_VIOLATION", {
                "reason": "CONFLICTING_CONFIRM",
                "fill_sha256": fill_sha256,
                "note": "конфликт confirm (LIFECYCLE §3): "
                        "transition_binding различается",
            })
            raise ExecutionStateError(
                "confirm_fill_applied: конфликтный confirm для филла "
                f"{fill_sha256[:12]}… (transition_binding различается)")
        if fill.state != "CREATED" or order.state != "FILLED":
            raise ExecutionStateError(
                "confirm_fill_applied: недопустимое состояние "
                f"(fill={fill.state!r}, order={order.state!r}) — "
                "закрытый автомат (ED-3)")
        # --- верификация якорей перехода (§3.3) -----------------------------
        expected = {
            "runtime_instance_id": rid,
            "decision_sha256": order.decision_sha256,
            "signal_sha256": order.signal_sha256,
            "verdict_sha256": order.verdict_sha256,
            "stream_epoch": order.stream_epoch,
            "state_version_after": order.state_version_after,
            "event_id": order.event_id,
            "sequence_number": order.sequence_number,
            "execution_price_sha256":
                fill.execution_price.execution_price_sha256,
        }
        mismatches = []
        for field, expected_value in expected.items():
            actual = getattr(transition, field, None)
            if actual != expected_value:
                mismatches.append((field, actual, expected_value))
        if mismatches:
            self._block_instance(rid, "PROTOCOL_VIOLATION", {
                "reason": "TRANSITION_ANCHOR_MISMATCH",
                "fill_sha256": fill_sha256,
                "mismatches": [[field, repr(actual), repr(expected_value)]
                               for field, actual, expected_value
                               in mismatches],
                "note": "§3.3: якоря перехода не совпали — Outcome 3 "
                        "(R §6.5)",
            })
            raise ExecutionStateError(
                "верификация якорей перехода (§3.3) провалилась: "
                f"{mismatches}")
        if transition.transition_kind not in (VP_OPENED, VP_CLOSED):
            self._block_instance(rid, "PROTOCOL_VIOLATION", {
                "reason": "NON_STATE_CHANGING_TRANSITION",
                "transition_kind": transition.transition_kind,
            })
            raise ExecutionStateError(
                "переход не является state-changing: "
                f"{transition.transition_kind!r}")
        applied = _wm_tuple(self._state_source.applied_watermark(rid))
        if applied != self._s_anchor(order):
            self._block_instance(rid, "PROTOCOL_VIOLATION", {
                "reason": "APPLIED_WATERMARK_MISMATCH",
                "fill_sha256": fill_sha256,
                "applied_watermark": list(applied)
                if applied is not None else None,
                "expected": list(self._s_anchor(order)),
                "note": "applied watermark != S-якорю после apply "
                        "(§3.1.1 шаг 3)",
            })
            raise ExecutionStateError(
                "applied watermark != S-якорю после apply "
                f"({applied!r} != {self._s_anchor(order)!r})")
        record = self._journal.append(
            "fill_applied", rid,
            {"fill_sha256": fill_sha256,
             "order_sha256": order.order_sha256,
             "transition_binding": binding},
            processing_timestamp=processing_timestamp)
        fill = fill.with_state("APPLIED", transition_binding=binding)
        self._fills[fill_sha256] = fill
        order = order.with_state("APPLIED")
        self._orders[order.order_sha256] = order
        return record

    def _last_fill_applied_record(self, fill_sha256: str
                                  ) -> Optional[Mapping]:
        for record in reversed(self._journal.records_of_kind("fill_applied")):
            if (record.get("payload") or {}).get("fill_sha256") \
                    == fill_sha256:
                return record
        return None

    # --- GROUP F: RESET (ED-12; ED-25; R §5) --------------------------------------

    def on_reset(self, notice: ResetNotice, *,
                 processing_timestamp: Optional[str] = None,
                 fill_evidence: Optional[Mapping] = None) -> Mapping:
        """Шаги 1-3 RESET-протокола (ED-12 + ED25 Outcome-инспекция;
        R §5.1). Шаг 4 (vpm.on_reset) — glue. RESET не очищает историю
        ExecutionJournal; отменяет старые PENDING заявки причиной RESET
        (не EXECUTION_WINDOW_EXPIRED); при расхождении — fail-closed.

        fill_evidence — Mapping fill_sha256 → JointFillEvidence для
        КАЖДОГО незавершённого FILLED-филла rid (R §5.2: решение о филле
        CREATED-без-ack — ВСЕГДА через протокол трёх исходов §6 ДО
        vpm.on_reset; отсутствие доказательства → RESET приостанавливается
        fail-closed — RK1-повторная доставка разрешена)."""
        self._require_operational()
        if not isinstance(notice, ResetNotice):
            raise ExecutionInputError(
                "notice обязан быть DC-2 ResetNotice (decision_stream "
                f"H.7.0); получено {type(notice).__name__}")
        rid = notice.runtime_instance_id
        require_non_empty_str(rid, "ResetNotice.runtime_instance_id")
        require_int(notice.stream_epoch_after,
                    "ResetNotice.stream_epoch_after", minimum=1)
        # CORRECTION F (ТЗ §2; Дефект A): публичный on_reset для УЖЕ
        # карантинного rid (INV-20 EXECUTION_BLOCKED quarantine,
        # Correction D) — КОНТРОЛИРУЕМЫЙ audit-only РЕЗУЛЬТАТ РОВНО
        # здесь, ДО любых мутаций, ДО поиска существующей RESET-сводки
        # и ДО обработки филлов: ни отмен PENDING-ордеров, ни
        # order_cancelled, ни reset_cancelled записи, ни очистки
        # внутренних реестров; карантин НЕ снимается; восстановление
        # или повторная обработка не запускаются. Публичная сигнатура
        # метода НЕ изменена (возврат Mapping — как штатная сводка).
        # Protocol-glue (composition._reset_protocol) отсекает
        # карантин РАНЬШЕ (Correction E, reset_skips); этот guard
        # защищает ПРЯМОЙ публичный вызов on_reset.
        if rid in self._blocked_rids:
            return {
                "skipped": True,
                "reason": "EXECUTION_BLOCKED_QUARANTINE",
                "runtime_instance_id": rid,
                "reset_anchors": {
                    "stream_epoch_after": notice.stream_epoch_after,
                    "state_version_after": notice.state_version_after,
                    "trigger": notice.trigger,
                    "event_id": notice.event_id,
                    "sequence_number": notice.sequence_number,
                },
            }

        # DC-2(б): повтор notice → no-op (возврат существующей сводки)
        existing = self._existing_reset_summary(rid, notice)
        if existing is not None:
            return existing

        cancelled: list = []
        # --- Шаг 2: отмена ВСЕХ outstanding (PENDING) old-epoch ордеров ----
        for order in self.pending_orders(rid):
            cancelled_order, kind = lifecycle.transition_order(
                order, "CANCELLED")
            if kind is None:   # pragma: no cover
                raise ExecutionStateError(
                    "неожиданный идемпотентный исход RESET-отмены")
            self._journal.append(
                "order_cancelled", rid,
                {"order_sha256": cancelled_order.order_sha256,
                 "cancellation_reason": "RESET",
                 "state": cancelled_order.state,
                 "reset_anchors": {
                     "stream_epoch_after": notice.stream_epoch_after,
                     "state_version_after": notice.state_version_after,
                     "trigger": notice.trigger,
                     "event_id": notice.event_id,
                     "sequence_number": notice.sequence_number,
                 }},
                processing_timestamp=processing_timestamp)
            self._orders[cancelled_order.order_sha256] = cancelled_order
            cancelled.append(cancelled_order.order_sha256)

        # --- Шаг 3: Outcome-инспекция незавершённых филлов ДО vpm.on_reset -
        unresolved: list = []
        for fill in self._fills.values():
            if fill.runtime_instance_id != rid or fill.state != "CREATED":
                continue
            evidence = (fill_evidence or {}).get(fill.fill_sha256)
            if evidence is None:
                unresolved.append(fill.fill_sha256)
                continue
            self.resolve_incomplete_fill(fill.fill_sha256,
                                         joint_evidence=evidence,
                                         processing_timestamp=
                                         processing_timestamp)
        if unresolved:
            # RK1: RESET приостанавливается fail-closed; повторная
            # доставка ResetNotice с доказательствами разрешена
            raise ExecutionStateError(
                "RESET приостановлен (R §5.1 шаг 3): незавершённые "
                "FILLED-филлы требуют Outcome-инспекции по протоколу "
                f"трёх исходов до vpm.on_reset; unresolved_fills="
                f"{unresolved}")

        # --- сводная запись reset_cancelled ---------------------------------
        voided = [fill.fill_sha256 for fill in self._fills.values()
                  if fill.runtime_instance_id == rid
                  and fill.state == "VOIDED"]
        applied_fills = [fill.fill_sha256 for fill in self._fills.values()
                         if fill.runtime_instance_id == rid
                         and fill.state == "APPLIED"]
        summary = {
            "runtime_instance_id": rid,
            "stream_epoch_after": notice.stream_epoch_after,
            "state_version_after": notice.state_version_after,
            "trigger": notice.trigger,
            "cancelled_orders": cancelled,
            "voided_fills": voided,
            "applied_fills_recovery": applied_fills,
            "digest": self._journal.digest_for(rid),
        }
        record = self._journal.append(
            "reset_cancelled", rid, summary,
            processing_timestamp=processing_timestamp)
        # DC-2(а): реестры движка сбрасываемого экземпляра очищаются для
        # новой эпохи (ключи старой эпохи структурно недостижимы — N-14);
        # журнальная история сохраняется
        stale_keys = [key for key in self._decisions
                      if key[0] == rid
                      and key[1] < notice.stream_epoch_after]
        for key in stale_keys:
            del self._decisions[key]
        return record

    def _existing_reset_summary(self, rid: str,
                                notice: ResetNotice) -> Optional[Mapping]:
        for record in reversed(
                self._journal.records_of_kind("reset_cancelled")):
            payload = record.get("payload") or {}
            if payload.get("runtime_instance_id") == rid and \
                    payload.get("stream_epoch_after") == \
                    notice.stream_epoch_after:
                return record
        return None

    def verify_reset_consistency(self, rid: str) -> Mapping:
        """Шаг 5 RESET-протокола (R §5.1 шаг 5): публичные проверки —
        reset_version_anchor(rid) == notice.state_version_after;
        confirmed == OPEN; отсутствуют outstanding old-epoch ордера;
        расхождение любой стороны → execution_blocked (шаг 6).

        CORRECTION F (ТЗ §3; Дефект B): ВСЕ сравнения — только ПОСЛЕ
        строгих проверок типов (никаких int()-преобразований, скрывающих
        исходный тип; bool НЕ является int; числовые строки не
        принимаются):
          * reset_version_anchor — РОВНО None | НАСТОЯЩИЙ int;
          * epoch_floor — НАСТОЯЩИЙ int (None = поле необязательно в
            данном RESET-контексте — семантика сохранена);
          * notice.stream_epoch_after (журнальная сводка) — обязательный
            НАСТОЯЩИЙ int >= 1 (контракт ResetNotice);
          * notice.state_version_after — РОВНО None | НАСТОЯЩИЙ int
            (контракт ResetNotice);
        некорректный тип/структура → типовой mismatch в списке → тот же
        fail-closed путь `_block_instance(PROTOCOL_VIOLATION,
        RESET_CONSISTENCY_MISMATCH)` — некорректный якорь НИКОГДА не
        превращается в успешное подтверждение RESET. Для корректных
        значений семантика проверок НЕ изменена."""
        self._require_operational()
        require_non_empty_str(rid, "rid")
        summary_record = None
        for record in reversed(
                self._journal.records_of_kind("reset_cancelled")):
            if (record.get("payload") or {}).get("runtime_instance_id") \
                    == rid:
                summary_record = record
                break
        if summary_record is None:
            raise ExecutionStateError(
                f"verify_reset_consistency: reset_cancelled запись для "
                f"rid {rid!r} не найдена — VERIFY не к чему")
        payload = summary_record.get("payload") or {}
        notice_epoch_after = payload.get("stream_epoch_after")
        notice_version_after = payload.get("state_version_after")
        mismatches: list = []
        # CORRECTION F (ТЗ §3 п.3/п.4): notice-якоря журнальной сводки —
        # СТРОГАЯ форма ДО любых сравнений (повреждённая/подменённая
        # сводка не превращается в успешное подтверждение RESET)
        notice_epoch_ok = isinstance(notice_epoch_after, int) and \
            not isinstance(notice_epoch_after, bool)
        if not notice_epoch_ok:
            mismatches.append({
                "check": "notice_epoch_after_type",
                "expected": "int >= 1 (контракт ResetNotice; bool "
                            "НЕ является int)",
                "actual": repr(notice_epoch_after),
            })
        elif notice_epoch_after < 1:
            mismatches.append({
                "check": "notice_epoch_after_type",
                "expected": "int >= 1 (контракт ResetNotice)",
                "actual": repr(notice_epoch_after),
            })
        notice_version_ok = notice_version_after is None or (
            isinstance(notice_version_after, int)
            and not isinstance(notice_version_after, bool))
        if not notice_version_ok:
            mismatches.append({
                "check": "notice_version_after_type",
                "expected": "None | int (контракт ResetNotice; bool "
                            "НЕ является int)",
                "actual": repr(notice_version_after),
            })
        reset_anchor = self._state_source.reset_version_anchor(rid)
        # CORRECTION F (ТЗ §3 п.1): reset_version_anchor — РОВНО None |
        # НАСТОЯЩИЙ int (bool НЕ является int); сравнение ТОЛЬКО после
        # проверки формы (раньше reset_anchor=True сравнивался с
        # notice_version_after=1 как равный — True == 1 в Python —
        # и некорректный якорь «подтверждал» RESET)
        reset_anchor_ok = reset_anchor is None or (
            isinstance(reset_anchor, int)
            and not isinstance(reset_anchor, bool))
        if not reset_anchor_ok:
            mismatches.append({
                "check": "reset_version_anchor_type",
                "expected": "None | int (bool НЕ является int)",
                "actual": repr(reset_anchor),
            })
        elif notice_version_ok and \
                reset_anchor != notice_version_after:
            mismatches.append({
                "check": "reset_version_anchor",
                "expected": notice_version_after,
                "actual": reset_anchor,
            })
        confirmed = _wm_tuple(self._state_source.confirmed_watermark(rid))
        if confirmed is not None:
            mismatches.append({
                "check": "confirmed_watermark_is_open",
                "expected": None,
                "actual": list(confirmed),
            })
        epoch_floor = self._state_source.epoch_floor(rid)
        # CORRECTION F (ТЗ §3 п.2/п.5): epoch_floor — НАСТОЯЩИЙ int
        # (bool/строки запрещены); никаких int()-преобразований;
        # None = поле необязательно в данном RESET-контексте (семантика
        # сохранена); сравнение только после проверки формы и только с
        # валидным notice_epoch_after
        epoch_floor_ok = epoch_floor is None or (
            isinstance(epoch_floor, int)
            and not isinstance(epoch_floor, bool))
        if epoch_floor is not None and not epoch_floor_ok:
            mismatches.append({
                "check": "epoch_floor_type",
                "expected": "int (bool/числовые строки запрещены; "
                            "None = поле необязательно)",
                "actual": repr(epoch_floor),
            })
        elif epoch_floor_ok and notice_epoch_ok and \
                epoch_floor is not None and \
                epoch_floor != notice_epoch_after:
            mismatches.append({
                "check": "epoch_floor",
                "expected": notice_epoch_after,
                "actual": epoch_floor,
            })
        if self.pending_orders(rid):
            mismatches.append({
                "check": "no_outstanding_orders",
                "actual": [order.order_sha256
                           for order in self.pending_orders(rid)],
            })
        if mismatches:
            self._block_instance(rid, "PROTOCOL_VIOLATION", {
                "reason": "RESET_CONSISTENCY_MISMATCH",
                "mismatches": mismatches,
                "note": "R §5.1 шаг 6: расхождение любой стороны → "
                        "execution_blocked",
            })
        return {
            "consistent": not mismatches,
            "runtime_instance_id": rid,
            "mismatches": mismatches,
            "reset_epoch_after": notice_epoch_after,
            "reset_version_after": notice_version_after,
        }

    # --- GROUP F: протокол трёх исходов (R §6; ED-25) + K2a (R §6.7; ED-30) -----

    def resolve_incomplete_fill(self, fill_sha256: str, *,
                                joint_evidence: JointFillEvidence,
                                processing_timestamp: Optional[str] = None
                                ) -> Mapping:
        """Решение по незавершённому филлу по шести-состояному протоколу
        (R §6.2; ED-25) с обязательной K2a-реконструкцией для E2
        (РОВНО семь шагов §6.7; ED-30). Движок потребляет СОВМЕСТНОЕ
        доказательство glue (реестры И PositionJournal) и публичные
        read-результаты PositionStateSource."""
        self._require_operational()
        if not isinstance(joint_evidence, JointFillEvidence):
            raise ExecutionInputError(
                "joint_evidence: ожидается JointFillEvidence (R §6.2); "
                f"получено {type(joint_evidence).__name__}")
        fill = self._fills.get(fill_sha256)
        if fill is None:
            raise ExecutionStateError(
                f"resolve_incomplete_fill: филл {fill_sha256[:12]}… не "
                "зарегистрирован")
        order = self._orders.get(fill.order_sha256)
        if order is None:
            raise ExecutionStateError(
                "resolve_incomplete_fill: ордер "
                f"{fill.order_sha256[:12]}… не зарегистрирован")
        rid = order.runtime_instance_id
        # identity-сверка доказательства с реестрами движка (fail-closed)
        if joint_evidence.fill_sha256 != fill_sha256 or \
                joint_evidence.order_sha256 != order.order_sha256 or \
                joint_evidence.runtime_instance_id != rid or \
                joint_evidence.decision_sha256 != order.decision_sha256:
            raise ExecutionInputError(
                "JointFillEvidence не совпадает с реестрами движка "
                "(fail-closed identity-сверка)")
        # Идемпотентность: повторное решение по тому же филлу — no-op
        if fill.state != "CREATED":
            existing = self._last_outcome_record(fill_sha256)
            if existing is not None:
                return existing
            raise ExecutionStateError(
                "resolve_incomplete_fill: филл "
                f"{fill_sha256[:12]}… в состоянии {fill.state!r} без "
                "исходной записи — несогласованность")
        # --- шести-состояная классификация (R §6.2) --------------------------
        outcome, payload = self._six_state_decision(fill, order,
                                                    joint_evidence)
        record = self._append_outcome_record(outcome, payload,
                                             processing_timestamp)
        return record

    def _six_state_decision(self, fill: VirtualFill, order: VirtualOrder,
                            evidence: JointFillEvidence
                            ) -> "tuple[str, Mapping]":
        rid = order.runtime_instance_id
        s_anchor = list(self._s_anchor(order))
        # --- E4: reset-окно (M6a) → Outcome 3 ЕДИНСТВЕННОЕ поведение v1
        # (ED-29 ратифицирован PHASE 1.7: ни re-delivery ResetNotice, ни
        # реконструкция RESET через VPM recover НЕ разрешены)
        if evidence.reset_window_incomplete:
            return "OUTCOME_3_EXECUTION_BLOCKED", {
                "fill_sha256": fill.fill_sha256,
                "order_sha256": order.order_sha256,
                "classification": "E4",
                "reason": "RESET_APPEND_BEFORE_STATE_WINDOW",
                "note": "ED-29: Outcome 3 — единственное поведение v1; "
                        "НИ re-delivery ResetNotice, НИ реконструкция "
                        "RESET через VPM recover НЕ разрешены; "
                        "E2-запущенный технический replay E4 НЕ разрешает",
            }
        # --- E3: реестры показуют переход (K2 — операционное состояние
        # показуемо публично)
        registries_transition = None
        if evidence.registries_transition_found:
            registries_transition = \
                self._state_source.transition_for(rid,
                                                  order.decision_sha256)
        if evidence.registries_transition_found:
            if registries_transition is None:
                return "OUTCOME_3_EXECUTION_BLOCKED", {
                    "fill_sha256": fill.fill_sha256,
                    "order_sha256": order.order_sha256,
                    "classification": "E6",
                    "reason": "REGISTRY_EVIDENCE_CONTRADICTION",
                    "note": "evidence заявляет переход в реестрах, "
                            "transition_for()==None — противоречие "
                            "(Outcome 3)",
                }
            # verify якорей перехода (R §6.3; EVENT_ORDERING §3.3)
            try:
                self._verify_recovery_transition_anchors(
                    fill, order, registries_transition)
            except ExecutionStateError as error:
                return "OUTCOME_3_EXECUTION_BLOCKED", {
                    "fill_sha256": fill.fill_sha256,
                    "order_sha256": order.order_sha256,
                    "classification": "E6",
                    "reason": "TRANSITION_ANCHOR_MISMATCH",
                    "detail": str(error),
                }
            applied = _wm_tuple(self._state_source.applied_watermark(rid))
            if applied != self._s_anchor(order):
                return "OUTCOME_3_EXECUTION_BLOCKED", {
                    "fill_sha256": fill.fill_sha256,
                    "order_sha256": order.order_sha256,
                    "classification": "E6",
                    "reason": "APPLIED_WATERMARK_MISMATCH",
                    "applied_watermark": list(applied)
                    if applied is not None else None,
                }
            return "OUTCOME_1_APPLIED", {
                "fill_sha256": fill.fill_sha256,
                "order_sha256": order.order_sha256,
                "classification": "E3",
                "transition_binding": {
                    "transition_sha256":
                        registries_transition.transition_sha256,
                    "position_id": registries_transition.position_id,
                    "transition_kind":
                        registries_transition.transition_kind,
                    "decision_sha256":
                        registries_transition.decision_sha256,
                    "signal_sha256": registries_transition.signal_sha256,
                    "verdict_sha256":
                        registries_transition.verdict_sha256,
                    "stream_epoch": registries_transition.stream_epoch,
                    "state_version_after":
                        registries_transition.state_version_after,
                    "execution_price_sha256":
                        registries_transition.execution_price_sha256,
                    "applied_watermark": list(applied),
                },
            }
        # --- E2: реестры пусты, переход ТОЛЬКО в PJ → K2a (РОВНО семь
        # шагов §6.7; ED-30) — ack ТОЛЬКО после успешной реконструкции +
        # перепроверки (INV-21)
        if evidence.pj_transition_found:
            if evidence.pj_transition_count != 1:
                return "OUTCOME_3_EXECUTION_BLOCKED", {
                    "fill_sha256": fill.fill_sha256,
                    "order_sha256": order.order_sha256,
                    "classification": "E6",
                    "reason": "AMBIGUOUS_PJ_CANDIDATES",
                    "pj_transition_count": evidence.pj_transition_count,
                    "note": "несколько кандидатов одного decision — "
                            "неоднозначность (R §6.5)",
                }
            # Шаги 1-2 выполнены glue (evidence); Шаг 3 — реконструкция
            # glue (vpm.recover()); Шаги 4-6 — перепроверка движком:
            if evidence.vpm_recover_performed is not True:
                return "OUTCOME_3_EXECUTION_BLOCKED", {
                    "fill_sha256": fill.fill_sha256,
                    "order_sha256": order.order_sha256,
                    "classification": "E2",
                    "reason": "K2A_RECONSTRUCTION_NOT_PERFORMED",
                    "note": "INV-21/ED-30: ack fill_applied в состоянии "
                            "E2 РАЗРЕШЁН ТОЛЬКО после успешного "
                            "публичного vpm.recover() (РОВНО ОДИН "
                            "глобальный проход на сессию; glue-шаг)",
                }
            if evidence.vpm_recovery_status != \
                    D.RECOVERY_STATUS_RECOVERED:
                return "OUTCOME_3_EXECUTION_BLOCKED", {
                    "fill_sha256": fill.fill_sha256,
                    "order_sha256": order.order_sha256,
                    "classification": "E2",
                    "reason": "K2A_RECOVERY_STATUS_NOT_RECOVERED",
                    "vpm_recovery_status": evidence.vpm_recovery_status,
                    "note": "§6.7 шаг 4: recovery_status == RECOVERED "
                            "обязателен; отказ → Outcome 3",
                }
            if not self._state_source.is_applied(rid,
                                                 order.decision_sha256):
                return "OUTCOME_3_EXECUTION_BLOCKED", {
                    "fill_sha256": fill.fill_sha256,
                    "order_sha256": order.order_sha256,
                    "classification": "E2",
                    "reason": "K2A_TRANSITION_NOT_EXPOSED",
                    "note": "§6.7 шаг 5: is_applied() обязан "
                            "экспонировать переход после прохода",
                }
            transition = self._state_source.transition_for(
                rid, order.decision_sha256)
            if transition is None:
                return "OUTCOME_3_EXECUTION_BLOCKED", {
                    "fill_sha256": fill.fill_sha256,
                    "order_sha256": order.order_sha256,
                    "classification": "E2",
                    "reason": "K2A_TRANSITION_NOT_EXPOSED",
                }
            pj_payload = evidence.pj_transition_payload or {}
            if transition.transition_sha256 != \
                    pj_payload.get("transition_sha256"):
                return "OUTCOME_3_EXECUTION_BLOCKED", {
                    "fill_sha256": fill.fill_sha256,
                    "order_sha256": order.order_sha256,
                    "classification": "E2",
                    "reason": "K2A_IDENTITY_MISMATCH",
                    "note": "§6.7 шаг 5: transition_for() обязан быть "
                            "identity-равен PJ-записи",
                }
            try:
                self._verify_recovery_transition_anchors(
                    fill, order, transition)
            except ExecutionStateError as error:
                return "OUTCOME_3_EXECUTION_BLOCKED", {
                    "fill_sha256": fill.fill_sha256,
                    "order_sha256": order.order_sha256,
                    "classification": "E2",
                    "reason": "TRANSITION_ANCHOR_MISMATCH",
                    "detail": str(error),
                }
            applied = _wm_tuple(self._state_source.applied_watermark(rid))
            if applied != self._s_anchor(order):
                return "OUTCOME_3_EXECUTION_BLOCKED", {
                    "fill_sha256": fill.fill_sha256,
                    "order_sha256": order.order_sha256,
                    "classification": "E2",
                    "reason": "APPLIED_WATERMARK_MISMATCH",
                    "note": "§6.7 шаг 6: applied_watermark(rid) == "
                            "(S.epoch, S.state_version_after)",
                }
            return "OUTCOME_1_APPLIED", {
                "fill_sha256": fill.fill_sha256,
                "order_sha256": order.order_sha256,
                "classification": "E2",
                "k2a": True,
                "transition_binding": {
                    "transition_sha256": transition.transition_sha256,
                    "position_id": transition.position_id,
                    "transition_kind": transition.transition_kind,
                    "decision_sha256": transition.decision_sha256,
                    "signal_sha256": transition.signal_sha256,
                    "verdict_sha256": transition.verdict_sha256,
                    "stream_epoch": transition.stream_epoch,
                    "state_version_after": transition.state_version_after,
                    "execution_price_sha256":
                        transition.execution_price_sha256,
                    "applied_watermark": list(applied),
                },
            }
        # --- E1: реестры пусты И перехода в PJ НЕТ → Outcome 2 ТОЛЬКО при
        # полном независимом доказательстве отсутствия (R §6.4; ED-31(C))
        if evidence.pj_continuity_verified and \
                evidence.pj_candidate_records_verified:
            if not evidence.registries_transition_found and \
                    not evidence.pj_transition_found and \
                    not evidence.reset_window_incomplete:
                return "OUTCOME_2_VOIDED", {
                    "fill_sha256": fill.fill_sha256,
                    "order_sha256": order.order_sha256,
                    "classification": "E1",
                    "evidence": {
                        "is_applied": self._state_source.is_applied(
                            rid, order.decision_sha256),
                        "transition_for": None,
                        "pj_transition_found": False,
                        "pj_continuity_verified":
                            evidence.pj_continuity_verified,
                        "pj_candidate_records_verified":
                            evidence.pj_candidate_records_verified,
                        "note": "СОВМЕСТНОЕ доказательство неприменения "
                                "(реестры И PositionJournal — R §6.2 E1; "
                                "§6.4)",
                    },
                }
        # --- E6 / непоказуемость → Outcome 3 (R §6.5)
        return "OUTCOME_3_EXECUTION_BLOCKED", {
            "fill_sha256": fill.fill_sha256,
            "order_sha256": order.order_sha256,
            "classification": "E6",
            "reason": "CONSISTENCY_UNPROVABLE",
            "note": "согласованность непоказуема (R §6.5): совместное "
                    "доказательство отсутствия перехода неполно",
        }

    def _verify_recovery_transition_anchors(self, fill: VirtualFill,
                                            order: VirtualOrder,
                                            transition: PositionTransition
                                            ) -> None:
        expected = {
            "runtime_instance_id": order.runtime_instance_id,
            "decision_sha256": order.decision_sha256,
            "signal_sha256": order.signal_sha256,
            "verdict_sha256": order.verdict_sha256,
            "stream_epoch": order.stream_epoch,
            "state_version_after": order.state_version_after,
            "event_id": order.event_id,
            "sequence_number": order.sequence_number,
            "execution_price_sha256":
                fill.execution_price.execution_price_sha256,
        }
        mismatches = []
        for field, expected_value in expected.items():
            actual = getattr(transition, field, None)
            if actual != expected_value:
                mismatches.append((field, actual, expected_value))
        if mismatches:
            raise ExecutionStateError(
                "якоря перехода не совпали: "
                f"{[(name, repr(actual), repr(expected)) for name, actual, expected in mismatches]}")
        if transition.transition_kind not in (VP_OPENED, VP_CLOSED):
            raise ExecutionStateError(
                "переход не является state-changing: "
                f"{transition.transition_kind!r}")

    def _append_outcome_record(self, outcome: str, payload: Mapping,
                               processing_timestamp: Optional[str]
                               ) -> Mapping:
        rid = payload.get("order_runtime_instance_id")
        del rid
        # rid берётся из филла/ордера в момент записи (append-before-state)
        fill_sha256 = payload["fill_sha256"]
        fill = self._fills[fill_sha256]
        order = self._orders[fill.order_sha256]
        rid = order.runtime_instance_id
        if outcome == "OUTCOME_1_APPLIED":
            binding = dict(payload["transition_binding"])
            record = self._journal.append(
                "fill_applied", rid,
                {"fill_sha256": fill_sha256,
                 "order_sha256": order.order_sha256,
                 "transition_binding": binding,
                 "recovery": True,
                 "classification": payload.get("classification"),
                 "k2a": bool(payload.get("k2a", False))},
                processing_timestamp=processing_timestamp)
            fill = fill.with_state("APPLIED", transition_binding=binding)
            self._fills[fill_sha256] = fill
            order = order.with_state("APPLIED")
            self._orders[order.order_sha256] = order
            return record
        if outcome == "OUTCOME_2_VOIDED":
            record = self._journal.append(
                "fill_voided", rid,
                {"fill_sha256": fill_sha256,
                 "order_sha256": order.order_sha256,
                 "reason": "VERIFIED_NON_APPLICATION",
                 "evidence": jsonable_copy(dict(payload.get("evidence")
                                                or {})),
                 "classification": payload.get("classification"),
                 "note": "ордер заморожен FILLED (LIFECYCLE §1.3; ED-3)"},
                processing_timestamp=processing_timestamp)
            fill = fill.with_state("VOIDED")
            self._fills[fill_sha256] = fill
            return record
        # OUTCOME_3_EXECUTION_BLOCKED
        record = self._block_instance(rid, "PROTOCOL_VIOLATION", {
            "reason": payload.get("reason", "CONSISTENCY_UNPROVABLE"),
            "fill_sha256": fill_sha256,
            "order_sha256": order.order_sha256,
            "classification": payload.get("classification"),
            "detail": jsonable_copy({key: value for key, value
                                     in payload.items()
                                     if key not in ("fill_sha256",
                                                    "order_sha256")}),
        })
        return record
    def _last_outcome_record(self, fill_sha256: str) -> Optional[Mapping]:
        for kind in ("fill_applied", "fill_voided"):
            for record in reversed(self._journal.records_of_kind(kind)):
                if (record.get("payload") or {}).get("fill_sha256") \
                        == fill_sha256:
                    return record
        return None

    # --- GROUP F: recover() — replay СОБСТВЕННОГО ExecutionJournal ----------------

    def recover(self) -> None:
        """Replay СОБСТВЕННОГО ExecutionJournal (ED-11; PD-13-зеркало;
        R §3.1). PHASE 1.7 (исправление 6.3): recover() восстанавливает
        РОВНО собственный ExecutionJournal; VPM RESET сверяется только
        через определённые публичные API и протоколы; внешний источник
        состояния НЕ вводится. Движок vpm.recover() НЕ вызывает
        (BOUNDARIES §2.1)."""
        records = self._journal.all_records()
        # verify_continuity() ВСЕГО журнала (без аргументов; ED-31)
        self._journal.verify_continuity()
        for record in records:
            self._journal.verify_record(record)
        if self._recovery_status in (
                D.RECOVERY_STATUS_RECOVERED,
                D.RECOVERY_STATUS_RECOVERED_EMPTY):
            # идемпотентный no-op: повторный recover() после успешного —
            # не создаёт дубликатов recovery_ack (recovery-цикл запрещён)
            return
        # --- rebuild реестров из верифицированных записей -------------------
        orders: dict = {}
        decisions: dict = {}
        order_context: dict = {}
        fills: dict = {}
        fills_by_order: dict = {}
        instruments: dict = {}
        blocked: list = []
        for record in records:
            kind = record.get("kind")
            payload = record.get("payload") or {}
            rid = record.get("runtime_instance_id")
            if kind == "order_created":
                order_payload = dict(payload.get("order") or {})
                order = VirtualOrder(**{
                    "runtime_instance_id": order_payload["runtime_instance_id"],
                    "execution_run_id": order_payload["execution_run_id"],
                    "instrument_id": order_payload["instrument_id"],
                    "decision_sha256": order_payload["decision_sha256"],
                    "signal_sha256": order_payload["signal_sha256"],
                    "verdict_sha256": order_payload["verdict_sha256"],
                    "stream_epoch": order_payload["stream_epoch"],
                    "state_version_after":
                        order_payload["state_version_after"],
                    "event_id": order_payload["event_id"],
                    "event_type": order_payload["event_type"],
                    "sequence_number": order_payload["sequence_number"],
                    "signal_kind": order_payload["signal_kind"],
                    "side": order_payload["side"],
                    "quantity": order_payload["quantity"],
                    "quantity_basis": order_payload["quantity_basis"],
                    "order_policy_version":
                        order_payload["order_policy_version"],
                    "execution_config_sha256":
                        order_payload["execution_config_sha256"],
                    "created_event_binding":
                        dict(order_payload["created_event_binding"]),
                    "eligible_bar_binding":
                        dict(order_payload["eligible_bar_binding"]),
                    "state": order_payload.get("state", "PENDING"),
                    "order_sha256": order_payload["order_sha256"],
                })
                # смена config identity при непустом EJ ЗАПРЕЩЕНА
                # (ED-18 п.4; U-7; OD-14-зеркало)
                if order.execution_config_sha256 != self.config_sha256:
                    raise ExecutionStateError(
                        "recover(): запись order_created несёт "
                        "execution_config_sha256 "
                        f"{order.execution_config_sha256!r}, движок — "
                        f"{self.config_sha256!r}; смена config identity "
                        "при непустом журнале ЗАПРЕЩЕНА (ED-18 п.4)")
                orders[order.order_sha256] = order
                decisions[(order.runtime_instance_id, order.stream_epoch,
                           order.decision_sha256)] = order.order_sha256
                instruments.setdefault(order.runtime_instance_id,
                                       order.instrument_id)
            elif kind == "fill_created":
                fill_payload = dict(payload.get("fill") or {})
                # филл реконструируется из payload + lineage-проверок
                # (цена — из recovery_inputs: ED-22; повторный вызов
                # provider на recovery НЕ существует)
                inputs = payload.get("recovery_inputs") or {}
                try:
                    price = reconstruct_execution_price(
                        inputs.get("execution_price"))
                except Exception as error:
                    raise ExecutionStateError(
                        "recover(): reconstruction recovery_inputs "
                        f"не удалась ({type(error).__name__}: {error}) — "
                        "дефект журнала; fail-closed UNRECOVERED "
                        "(PD-13-зеркало; сц.10-12 §12.2)") from error
                fill = VirtualFill(
                    order_sha256=fill_payload["order_sha256"],
                    quantity=fill_payload["quantity"],
                    execution_price=price,
                    execution_config_sha256=
                    fill_payload["execution_config_sha256"],
                    runtime_instance_id=fill_payload["runtime_instance_id"],
                    decision_sha256=fill_payload["decision_sha256"],
                    state="CREATED",
                    fill_sha256=fill_payload["fill_sha256"],
                )
                fills[fill.fill_sha256] = fill
                fills_by_order[fill.order_sha256] = fill.fill_sha256
                base_order = orders.get(fill.order_sha256)
                if base_order is None:
                    raise ExecutionStateError(
                        "recover(): fill_created без oрдера — дефект "
                        "журнала (fail-closed)")
                orders[base_order.order_sha256] = \
                    base_order.with_state("FILLED")
            elif kind == "fill_applied":
                fill_sha = payload.get("fill_sha256")
                fill = fills.get(fill_sha)
                if fill is None:
                    raise ExecutionStateError(
                        "recover(): fill_applied без fill_created — "
                        "дефект журнала (fail-closed)")
                binding = dict(payload.get("transition_binding") or {})
                fills[fill_sha] = fill.with_state(
                    "APPLIED", transition_binding=binding)
                base_order = orders.get(fill.order_sha256)
                if base_order is None:
                    raise ExecutionStateError(
                        "recover(): fill_applied без ордера — дефект "
                        "журнала")
                orders[base_order.order_sha256] = \
                    base_order.with_state("APPLIED")
            elif kind == "order_cancelled":
                sha = payload.get("order_sha256")
                base_order = orders.get(sha)
                if base_order is None:
                    raise ExecutionStateError(
                        "recover(): order_cancelled без order_created — "
                        "дефект журнала (fail-closed)")
                orders[sha] = base_order.with_state("CANCELLED")
            elif kind == "fill_voided":
                fill_sha = payload.get("fill_sha256")
                fill = fills.get(fill_sha)
                if fill is None:
                    raise ExecutionStateError(
                        "recover(): fill_voided без fill_created — "
                        "дефект журнала (fail-closed)")
                fills[fill_sha] = fill.with_state("VOIDED")
            elif kind == "execution_blocked":
                if rid is not None and rid not in blocked:
                    blocked.append(rid)
            elif kind in ("order_not_created", "reset_cancelled",
                          "recovery_ack", "execution_protocol_violation",
                          "execution_evaluation_error"):
                pass   # диагностические/сводные записи; состояния не меняют
            else:   # pragma: no cover — закрытый словарь
                raise ExecutionStateError(
                    f"recover(): неизвестный kind {kind!r}")
        # финальная целостность: каждый FILLED-ордер обязан иметь филл
        for sha, order in orders.items():
            if order.state == "FILLED" and sha not in fills_by_order:
                raise ExecutionStateError(
                    "recover(): FILLED-ордер без fill_created — дефект "
                    "журнала (fail-closed)")
        self._orders = orders
        self._decisions = decisions
        self._order_context = order_context
        self._fills = fills
        self._fills_by_order = fills_by_order
        self._instruments_by_rid = instruments
        self._blocked_rids = blocked
        self._recovery_status = (
            D.RECOVERY_STATUS_RECOVERED_EMPTY if not records
            else D.RECOVERY_STATUS_RECOVERED)
        self._journal.append("recovery_ack", None, {
            "recovery_status": self._recovery_status,
            "replayed_records": len(records),
            "orders": len(orders),
            "fills": len(fills),
            "blocked_rids": list(blocked),
            "note": "ED-11: replay СОБСТВЕННОГО ExecutionJournal; "
                    "RECOVERY_ACK",
        })

    # --- восстановление контекста пары для K1-resume после recover() -------

    def bind_order_context(self, order_sha256: str,
                           signal: SignalRecord,
                           verdict: RiskVerdict) -> None:
        """ЯВНАЯ привязка исходной пары (signal, verdict) к ордеру после
        recover()-replay (EJ хранит recovery_inputs; PENDING-ордера,
        созданные до сбоя, восстанавливают контекст для K1-resume через
        fill_created recovery_inputs — bind_order_context для
        PENDING-ордеров не используется; метод существует для
        восстановления пары ФИЛЛА при APPLY_OBLIGATION reconstruction).
        Никакого скрытого состояния: привязка идемпотентна и верифицирует
        lineage."""
        self._require_operational()
        order = self._orders.get(order_sha256)
        if order is None:
            raise ExecutionStateError(
                f"bind_order_context: ордер {order_sha256[:12]}… не "
                "зарегистрирован")
        if not isinstance(signal, SignalRecord) or \
                not isinstance(verdict, RiskVerdict):
            raise ExecutionInputError(
                "bind_order_context: ожидаются SignalRecord/RiskVerdict")
        if signal.signal_sha256 != order.signal_sha256 or \
                signal.decision_sha256 != order.decision_sha256 or \
                verdict.verdict_sha256 != order.verdict_sha256:
            raise ExecutionInputError(
                "bind_order_context: lineage mismatch — привязка "
                "отвергнута (никакой тихой подмены)")
        self._order_context[order_sha256] = (signal, verdict)


__all__ = [
    "ExecutionEngine",
    "PositionStateSource",
    "PositionStateSourceUnavailable",
]
