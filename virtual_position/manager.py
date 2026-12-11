# virtual_position/manager.py
# SAMSUNG V4 — STAGE H.7.3 IMPLEMENTATION. Groups E/F — PUBLIC FACADE
# VIRTUAL POSITION MANAGER (PUBLIC_API_AND_DEPENDENCIES §3;
# PUBLIC_API_PROPOSAL §2; PD-13/PD-17/PD-20; CORRECTION-1/2/3; H.7.3.4
# сценарий B + гейт C-1…C-10 — glue-исполнение на публичных API).
#
# CORRECTIVE PATCH H7.3.1 (решения владельца, ТЗ «H7.3.1 Corrective
# Integrity & Recovery Patch»):
#   1. JOURNALED ADVANCE CONFIRMATION (ТЗ §2): каждый принятый advance,
#      продвигающий confirmed watermark, журналируется append-only
#      записью `advance_confirmation` (protocol/watermark-запись; НЕ
#      transition/accounting); append СТРОГО ДО мутации состояния;
#      recover() восстанавливает confirmed watermark из ВСЕХ источников,
#      вкл. advance_confirmation (устраняет дефект восстановления C-5).
#   2. ПУБЛИЧНЫЙ API РОВНО по PUBLIC_API §3 (ТЗ §3): set_policy() и
#      публичный параметр конструктора slots НЕ утверждены и удалены;
#      слоты — внутренний механизм _register_slot_identity.
#   3. ПУСТОЙ РЕЕСТР (ТЗ §4): recover() пустого журнала НЕ создаёт
#      completion-запись с runtime_instance_id=None (None — резерв
#      дефектов, не идентичность пустого реестра).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# КАНОНИЧЕСКИЙ ПРОТОКОЛ (PD-20; advance-only; CORRECTION-2):
#   advance() — ЕДИНСТВЕННЫЙ канал подтверждения события, ДО контекста;
#   apply() — только при allowed=True и confirmed == (S.epoch,
#   S.state_version_after) РОВНО; applied продвигается ТОЛЬКО успешным
#   state-changing переходом, РОВНО ОДИН РАЗ, внутри apply; диагностические
#   исходы applied НЕ двигают; цена валидируется ТОЛЬКО по якорям сигнала
#   (Блокер №2 — без watermark-зависимости).
#
# ЯКОРНАЯ МОДЕЛЬ (CORRECTION-1; H.7.3.4):
#   reset_version_anchor A = ResetNotice.state_version_after (None →
#   BASELINE_UNRESOLVED fail-closed); первое ОБЫЧНОЕ событие новой эпохи
#   == A+2 РОВНО — ТОЛЬКО сценарий A (обычный RESET; обязательный
#   initialize() потребляет A+1 — доказано H7_3_3_RESET_VERSION_TRACE);
#   сценарий B (snapshot/restore после событий эпохи): следующее событие
#   == K+1 от ВОССТАНОВЛЕННОГО watermark — НЕ A+2 (возобновление доставки
#   — только после явного start() H.3 → ACTIVE и RECOVERY_CONSISTENCY
#   gate; RECOVERED ≠ RECOVERY_CONSISTENCY_PASSED); bootstrap эпохи 1 —
#   first-observation с нижней границей v ≥ 2 (документированная
#   зависимость glue); повтор advance(v ≤ confirmed) — идемпотентный
#   no-op; GAP не «додумывается» (fail-closed, слой приостановлен до
#   RESET — P-24).
#
# ДВА РЕЕСТРА ИДЕМПОТЕНТНОСТИ (PD-17): state-registry (rid, epoch,
# decision_sha256) — занимают ТОЛЬКО успешные {OPENED, CLOSED,
# RESET_CLEARING}; диагностический дедуп (rid, epoch, decision_sha256,
# kind) — повтор (решение × kind) → no-op БЕЗ новой строки журнала.
# Реестры НИКОГДА не смешиваются; очищаются при RESET; восстанавливаются
# replay'ем. Синтетический decision-ключ RESET_CLEARING:
# canonical_sha256({rid, epoch_after, "reset_clearing"}).
#
# RECOVERY (PD-13): детерминированный replay ТОЛЬКО из СОБСТВЕННОГО
# PositionJournal; ОБА watermark'а и якорь каждой эпохи восстанавливаются
# НЕЗАВИСИМО (приравнивание applied←confirmed запрещено); подтверждённые
# OPENED/CLOSED/RESET_CLEARING повторно НЕ применяются; дефект журнала →
# UNRECOVERED fail-closed; H3 snapshot не источник/доказательство
# восстановления VPM (I-6); восстановленный watermark НЕ подгоняется
# (I-7).
#
# Только stdlib + публичные API принятых пакетов
# (decision_engine bootstrap → decision_stream DC-2 →
# signal_interpretation DC-5 → risk_gate DC-6; прецедент risk_gate).

from __future__ import annotations

from typing import Any, Mapping, Optional, Tuple

from validators.immutability import jsonable_copy

# Bootstrap принятых путей ДО собственных импортов (прецедент
# risk_gate/__init__.py): decision_engine поднимает корни H.2/H.3.
import decision_engine  # noqa: F401  (bootstrap принятых путей базы)
import decision_stream  # noqa: F401  (публичный API H.7.0 — DC-2)
import signal_interpretation  # noqa: F401  (публичный API H.7.1 — DC-5)
import risk_gate  # noqa: F401  (публичный API H.7.2 — DC-6)

from decision_stream.notices import ResetNotice
from risk_gate.verdict import RiskVerdict
from signal_interpretation.model import SignalRecord

from . import dictionaries as D
from .canonical import (
    is_finite_number,
    is_hex64,
    reset_clearing_decision_key,
    watermark_after_payload,
)
from .errors import (
    PositionConfigError,
    PositionEvaluationError,
    PositionInputError,
    PositionStateError,
)
from .journal import PositionJournal
from .model import SlotIdentity, VirtualPosition
from .policy import PositionOperationPolicy
from .pricing import ExecutionPrice, MarketDataView, PriceRejection
from .state_machine import (
    build_closed_occurrence,
    build_cleared_occurrence,
    build_opened_occurrence,
    build_state_snapshot,
    build_transition,
    check_transition,
    event_anchor_from_notice,
    event_anchor_from_signal,
    resolve_transition_kind,
    slot_key_sha256_for,
)
from .views import build_portfolio_view, build_position_view

ROUTABLE_SIGNAL_KINDS_FOR_VPM: tuple = ("ENTRY_SIGNAL", "EXIT_SIGNAL")

_CONFIRMINED_OPEN = "OPEN"


def _watermark_key(value) -> Tuple[int, int]:
    return (int(value[0]), int(value[1]))


class _SlotState:
    """Мутабельное состояние ОДНОГО слота (FLAT/OPEN + активное
    вхождение). Иммутабельная история — в PositionJournal."""

    __slots__ = ("status", "occurrence", "last_transition_anchor")

    def __init__(self) -> None:
        self.status: str = D.FLAT
        self.occurrence: Optional[VirtualPosition] = None
        self.last_transition_anchor: Optional[Mapping] = None


class _InstanceState:
    """Мутабельное состояние ЭКЗЕМПЛЯРА (per-rid): watermark'и + якорь
    эпохи (PD-20), слоты, агрегаты эпохи (PD-14), ДВА реестра (PD-17)."""

    __slots__ = (
        "stream_epoch", "reset_version_anchor", "confirmed", "applied",
        "reset_seen", "slots", "period_pnl", "consecutive_losses",
        "position_seq_counter", "state_registry", "diag_registry",
        "diag_transitions", "transition_map",
    )

    def __init__(self) -> None:
        self.stream_epoch: Optional[int] = None
        self.reset_version_anchor: Optional[int] = None
        self.confirmed: Any = _CONFIRMINED_OPEN
        self.applied: Optional[Tuple[int, int]] = None
        self.reset_seen: bool = False
        self.slots: dict = {}
        self.period_pnl: float = 0.0
        self.consecutive_losses: int = 0
        self.position_seq_counter: int = 0
        # state-registry: ключ (epoch, decision_sha256) — rid фиксирует
        # словарь экземпляров (PD-17).
        self.state_registry: set = set()
        # диагностический дедуп: (epoch, decision_sha256, kind)
        self.diag_registry: set = set()
        self.diag_transitions: dict = {}
        self.transition_map: dict = {}

    def reset_ephemeral(self) -> None:
        """Очистка мутабельного состояния экземпляра (DC-2(а); PD-14):
        реестры, счётчики, watermark'и; журнал НЕ очищается (DC-2(б))."""
        self.confirmed = _CONFIRMINED_OPEN
        self.applied = None
        self.slots = {}
        self.period_pnl = 0.0
        self.consecutive_losses = 0
        self.position_seq_counter = 0
        self.state_registry = set()
        self.diag_registry = set()
        self.diag_transitions = {}
        self.transition_map = {}

    def is_baseline_unresolved(self) -> bool:
        """BASELINE_UNRESOLVED (F-4; NQ-3/NQ-4): ТЕКУЩАЯ эпоха открыта
        api-RESET'ом БЕЗ якоря (reset_seen=True, anchor=None,
        confirmed="OPEN") — advance/apply заблокированы до RESET с
        якорем или recover. Bootstrap (сброса не было) НЕ является
        baseline-unresolved: действует first-observation-модель
        нижней границы v ≥ 2 (EVENT_ORDERING §1.3.8)."""
        return (self.reset_seen
                and self.reset_version_anchor is None
                and self.confirmed == _CONFIRMINED_OPEN)


class VirtualPositionManager:
    """Публичный фасад VPM (PUBLIC_API §3). Один manager обслуживает
    несколько зарегистрированных слотов (DOMAIN_MODEL §7); watermark'и/
    якоря/агрегаты/реестры — per-rid; конфигурация — ОДНА политика
    (position_config_sha256; политика привязывается при конструировании,
    frozen; публичного канала смены НЕТ — H7.3.1)."""

    def __init__(self, *, policy: PositionOperationPolicy,
                 journal: Optional[PositionJournal] = None) -> None:
        """fail-closed: неполная/некорректная политика →
        PositionConfigError (вкл. отсутствие обязательных fees-сумм —
        PD-8); policy frozen; position_config_sha256 верифицируется.
        Публичная сигнатура — РОВНО по PUBLIC_API_AND_DEPENDENCIES §3
        (H7.3.1: дополнительный публичный параметр `slots` НЕ утверждён
        владельцем и удалён; конфигурация слотов — внутренняя деталь
        реализации, регистрация — только внутренний механизм
        `_register_slot_identity`, fail-closed).
        При непустом журнале стартует в статусе UNRECOVERED (PD-13): до
        recover() операции недоступны. Пустой журнал — RECOVERED_EMPTY."""
        if not isinstance(policy, PositionOperationPolicy):
            raise PositionConfigError(
                "policy: ожидается PositionOperationPolicy (VP-2); "
                f"получено {type(policy).__name__}")
        if journal is not None and not isinstance(journal, PositionJournal):
            raise PositionConfigError(
                "journal: ожидается PositionJournal (VP-3) или None")
        self._policy = policy
        self._journal = journal if journal is not None else PositionJournal()
        self._slots: dict = {}
        self._instances: dict = {}
        if self._journal.count() == 0:
            self._recovery_status: str = D.RECOVERY_STATUS_RECOVERED_EMPTY
        else:
            # Непустой журнал: «притворное» состояние невозможно (PD-13)
            self._recovery_status = D.RECOVERY_STATUS_UNRECOVERED

    def _register_slot_identity(self, runtime_instance_id: str,
                                identity: SlotIdentity) -> None:
        """ВНУТРЕННЯЯ регистрация slot-identity владельца (rid →
        SlotIdentity{definition_sha256, profile_hash}).

        НЕ публичный API (H7.3.1: публичный параметр `slots` и публичные
        методы регистрации слотов не утверждены PUBLIC_API §3; настройка
        слотов — внутренняя деталь реализации). DC-5 не несёт definition/
        profile identity [ФАКТ], а PD-1 требует их в payload position_id;
        отсутствие регистрации rid → PositionInputError при операциях
        (fail-closed; никакого вывода identity из данных).
        Повторная регистрация ТОГО ЖЕ rid: идентичная identity — no-op;
        отличающаяся identity → PositionConfigError (никакой тихой
        подмены; runtime instance isolation и position ownership
        сохранены)."""
        if not isinstance(runtime_instance_id, str) or not runtime_instance_id:
            raise PositionConfigError(
                "_register_slot_identity: rid обязан быть непустой "
                f"строкой; получено {runtime_instance_id!r}")
        if not isinstance(identity, SlotIdentity):
            raise PositionConfigError(
                f"_register_slot_identity[{runtime_instance_id!r}]: "
                f"ожидается SlotIdentity; получено "
                f"{type(identity).__name__}")
        registered = self._slots.get(runtime_instance_id)
        if registered is not None:
            if registered.as_dict() == identity.as_dict():
                return  # идемпотентный no-op
            raise PositionConfigError(
                f"_register_slot_identity[{runtime_instance_id!r}]: "
                "повторная регистрация с отличающейся identity запрещена "
                "(никакой тихой подмены slot-identity)")
        self._slots[runtime_instance_id] = identity

    def register_slot_identity(self, *, runtime_instance_id: str,
                               identity: SlotIdentity) -> None:
        """R6(a) — публичная регистрация slot-identity — контракт C-2
        (документ 4 §5; OD-H76-2; разрешение OD-NEW-3 ACCEPT WITH
        STRICT SCOPE — ратификация 2026-12-09). НОВЫЙ публичный метод
        (поставка R6-IMPLEMENTATION-01); приватный
        _register_slot_identity сохраняется КАК ЕСТЬ (ни одна его
        строка не изменена).

        Чистое делегирование существующему _register_slot_identity —
        никаких новых правил регистрации, никакого обхода существующей
        проверки:
          * повторная регистрация ТОГО ЖЕ rid с ИДЕНТИЧНОЙ identity —
            идемпотентный no-op;
          * тот же rid с ОТЛИЧАЮЩЕЙСЯ identity — отказ
            (PositionConfigError; никакой тихой подмены slot-identity);
          * некорректные аргументы — отказ (та же валидация приватного
            метода).

        Используется владельческой композицией восстановления H7.6 для
        регистрации slot identities ИЗ КОНФИГУРАЦИИ ЗАПУСКА (Mode N:
        metadata v1 slot identities не несёт — закрытая схема R4-A не
        расширяется; план R5 §19.1 п.2; Stage 0 §6 п.1 в Mode
        N-сужении)."""
        self._register_slot_identity(runtime_instance_id, identity)

    # ------------------------------------------------------------------
    # внутренние хелперы
    # ------------------------------------------------------------------

    @property
    def journal(self) -> PositionJournal:
        return self._journal

    @property
    def config_sha256(self) -> str:
        return self._policy.position_config_sha256

    @property
    def recovery_status(self) -> str:
        """UNRECOVERED | RECOVERED_EMPTY | RECOVERED (PD-13).
        RECOVERY_CONSISTENCY_PASSED/UNPROVEN — внешняя резолюция гейта,
        фиксируется glue на публичных API (не статус VPM)."""
        return self._recovery_status

    def _instance(self, runtime_instance_id: str,
                  *, create: bool = False) -> Optional[_InstanceState]:
        instance = self._instances.get(runtime_instance_id)
        if instance is None and create:
            instance = _InstanceState()
            self._instances[runtime_instance_id] = instance
        return instance

    def _require_registered(self, runtime_instance_id: str) -> None:
        if not isinstance(runtime_instance_id, str) or \
                not runtime_instance_id:
            raise PositionInputError(
                "runtime_instance_id: ожидается непустая строка; получено "
                f"{runtime_instance_id!r}")
        if runtime_instance_id not in self._slots:
            raise PositionInputError(
                f"runtime_instance_id {runtime_instance_id!r} не "
                "зарегистрирован в конфигурации manager'а (slot-identity "
                "владельца обязательна — fail-closed; никакого вывода "
                "identity из данных)")

    def _require_operational(self) -> None:
        if self._recovery_status != D.RECOVERY_STATUS_RECOVERED and \
                self._recovery_status != D.RECOVERY_STATUS_RECOVERED_EMPTY:
            raise PositionStateError(
                "VirtualPositionManager: операции недоступны в статусе "
                "UNRECOVERED (PD-13; до успешного recover() «притворное» "
                "состояние невозможно)")

    def _require_not_baseline(self, instance: _InstanceState,
                              operation: str) -> None:
        if instance.is_baseline_unresolved():
            raise PositionStateError(
                f"{operation}: экземпляр заблокирован — BASELINE_UNRESOLVED "
                "(api-RESET без якоря; advance/apply запрещены до RESET с "
                "якорем или recover — F-4/NQ-4)",
                reason=D.BASELINE_UNRESOLVED)

    def _slot_for_signal(self, instance: _InstanceState, signal) -> tuple:
        """Slot-ключ-зеркало H.3 (DOMAIN_MODEL §1): (rid, run, instrument,
        definition, profile); definition/profile — из зарегистрированной
        SlotIdentity."""
        identity = self._slots[signal.runtime_instance_id]
        return (signal.runtime_instance_id, signal.execution_run_id,
                signal.instrument_id, identity.definition_sha256,
                identity.profile_hash)

    def _slot_state(self, instance: _InstanceState, slot_key: tuple,
                    *, create: bool = False) -> _SlotState:
        slot = instance.slots.get(slot_key)
        if slot is None and create:
            slot = _SlotState()
            instance.slots[slot_key] = slot
        return slot

    def _journal_transition(self, transition, *,
                            source: str,
                            processing_timestamp: Optional[str]) -> None:
        self._journal.append(
            D.JOURNAL_KIND_TRANSITION, source,
            transition.runtime_instance_id,
            transition.as_dict(),
            event_time=None,
            processing_timestamp=processing_timestamp)

    def _journal_protocol_violation(self, *, reason: Optional[str],
                                    operation: str,
                                    runtime_instance_id: str,
                                    detail: str,
                                    stream_epoch: Optional[int] = None,
                                    state_version: Optional[int] = None,
                                    decision_sha256: Optional[str] = None,
                                    signal_sha256: Optional[str] = None,
                                    processing_timestamp: Optional[str] =
                                    None) -> None:
        self._journal.append(
            D.JOURNAL_KIND_PROTOCOL_VIOLATION, D.JOURNAL_SOURCE_PROTOCOL,
            runtime_instance_id,
            {
                "reason": reason,
                "operation": operation,
                "detail": detail,
                "stream_epoch": stream_epoch,
                "state_version": state_version,
                "decision_sha256": decision_sha256,
                "signal_sha256": signal_sha256,
            },
            event_time=None,
            processing_timestamp=processing_timestamp)

    def _journal_evaluation_error(self, *, detail: str,
                                  runtime_instance_id: str,
                                  decision_sha256: Optional[str],
                                  signal_sha256: Optional[str],
                                  expected_kind: Optional[str],
                                  stage: str,
                                  processing_timestamp: Optional[str] =
                                  None) -> None:
        self._journal.append(
            D.JOURNAL_KIND_POSITION_EVALUATION_ERROR,
            D.JOURNAL_SOURCE_EVALUATION,
            runtime_instance_id,
            {
                "error": detail,
                "decision_sha256": decision_sha256,
                "signal_sha256": signal_sha256,
                "expected_kind": expected_kind,
                "stage": stage,
            },
            event_time=None,
            processing_timestamp=processing_timestamp)

    def _journal_advance_confirmation(self, instance: _InstanceState,
                                      runtime_instance_id: str,
                                      stream_epoch: int,
                                      state_version: int) -> None:
        """H7.3.1 — append-only запись `advance_confirmation` (ТЗ §2.2):
        protocol/watermark-запись принятого подтверждённого продвижения
        VPM по последовательности событий. НЕ position transition и НЕ
        accounting event. Вызывается ДО мутации оперативного состояния
        (append-before-state): отказ append оставляет watermark без
        подтверждения (ТЗ §2.4). Payload содержит поля однозначного
        восстановления (существующая watermark-модель VPM, DATA_
        CONTRACTS §4.2): stream_epoch; подтверждённый sequence
        (state_version); canonical watermark_after {applied, confirmed,
        reset_version_anchor} ПОСЛЕ продвижения (bootstrap anchor /
        identity — reset_version_anchor; None для bootstrap-эпохи без
        сброса). runtime_instance identity — штатное поле записи журнала.
        Никаких новых альтернативных источников истины; никакой
        processing-метки (advance не принимает её по PUBLIC_API §3;
        V-9=B)."""
        payload = {
            "stream_epoch": int(stream_epoch),
            "state_version": int(state_version),
            "watermark_after": watermark_after_payload(
                applied=instance.applied,
                confirmed=(int(stream_epoch), int(state_version)),
                reset_version_anchor=instance.reset_version_anchor),
        }
        self._journal.append(
            D.JOURNAL_KIND_ADVANCE_CONFIRMATION,
            D.JOURNAL_SOURCE_PROTOCOL,
            runtime_instance_id,
            payload,
            event_time=None,
            processing_timestamp=None)

    # ------------------------------------------------------------------
    # протокол порядка (PD-20; advance-only)
    # ------------------------------------------------------------------

    def advance(self, runtime_instance_id: str, stream_epoch: int,
                state_version: int) -> None:
        """Подтверждение обработки обычного события конвейером (БЕЗ
        позиционных действий) — ЕДИНСТВЕННЫЙ канал подтверждения
        (CORRECTION-2). Правила (EVENT_ORDERING §1/§5):
          * первое событие после RESET (сценарий A; статус "OPEN"):
            v == reset_version_anchor + 2 РОВНО;
          * последующие: v == confirmed + 1;
          * сценарий B (после snapshot/restore): v == confirmed + 1 от
            ВОССТАНОВЛЕННОГО watermark (K+1 при K) — возобновление
            доставки только после явного start() H.3 (ACTIVE) и
            RECOVERY_CONSISTENCY gate (RECOVERY_CONSISTENCY_PASSED);
          * bootstrap (первая эпоха, сброса не было): first-observation,
            нижняя граница v ≥ 2;
          * v ≤ confirmed (та же эпоха) → идемпотентный no-op (F-2,
            без журнальной записи);
          * v > confirmed+1 (или v ≠ A+2 на открытии) → PositionStateError
            (GAP_DETECTED) + protocol_violation; слой приостановлен до
            RESET (P-24);
          * чужая эпоха → PositionStateError (EPOCH_MISMATCH);
          * BASELINE_UNRESOLVED → PositionStateError.
        JOURNALED ADVANCE CONFIRMATION (H7.3.1, решение владельца ТЗ §2):
        КАЖДЫЙ принятый advance, продвигающий confirmed watermark,
        append-only журналируется записью `advance_confirmation` —
        protocol/watermark-запись (НЕ position transition, НЕ accounting
        event: не открывает/не закрывает позицию, не меняет количество/
        направление, не создаёт PnL/комиссию, не является ENTRY/EXIT, не
        подменяет DecisionEvent/подтверждение H3, не создаёт bootstrap
        anchor). АТОМАРНОСТЬ: СНАЧАЛА успешная append-запись в журнал,
        ТОЛЬКО ПОТОМ фиксация нового confirmed watermark в оперативном
        состоянии (append-before-state; отказ append → watermark НЕ
        считается подтверждённо продвинутым). Повтор/отставание (v ≤
        confirmed) — идемпотентный no-op без записи; семантика
        NO_SIGNAL/ERROR_SIGNAL не меняется: отсутствие позиционного
        перехода остаётся отсутствием перехода (SIGNAL_INTEGRATION §4/§5).
        Продвижение за пределы подтверждённого upstream watermark
        невозможно: GAP-класс отклоняется ДО записи (запись получает
        только валидное подтверждение; EVENT_ORDERING F-1/F-2)."""
        self._require_operational()
        self._require_registered(runtime_instance_id)
        if isinstance(stream_epoch, bool) or not isinstance(stream_epoch,
                                                            int) or \
                stream_epoch < 1:
            raise PositionInputError(
                f"advance.stream_epoch: ожидается int ≥ 1 (bool запрещён); "
                f"получено {stream_epoch!r}")
        if isinstance(state_version, bool) or not isinstance(state_version,
                                                             int) or \
                state_version < 1:
            raise PositionInputError(
                f"advance.state_version: ожидается int ≥ 1 (bool запрещён); "
                f"получено {state_version!r}")
        instance = self._instance(runtime_instance_id, create=True)
        self._require_not_baseline(instance, "advance")
        if instance.stream_epoch is not None and \
                stream_epoch != instance.stream_epoch:
            self._journal_protocol_violation(
                reason=D.EPOCH_MISMATCH, operation="advance",
                runtime_instance_id=runtime_instance_id,
                detail=f"advance эпоха {stream_epoch} != текущей "
                       f"{instance.stream_epoch}",
                stream_epoch=stream_epoch, state_version=state_version)
            raise PositionStateError(
                f"advance: EPOCH_MISMATCH — смена эпохи ТОЛЬКО через "
                f"on_reset (смежность +1); получена эпоха {stream_epoch} "
                f"при текущей {instance.stream_epoch}",
                reason=D.EPOCH_MISMATCH)
        if instance.confirmed == _CONFIRMINED_OPEN:
            if instance.reset_seen:
                # Сценарий A: первое событие эпохи == A+2 РОВНО
                anchor = instance.reset_version_anchor
                if state_version != anchor + 2:
                    self._journal_protocol_violation(
                        reason=D.GAP_DETECTED, operation="advance",
                        runtime_instance_id=runtime_instance_id,
                        detail=f"первое событие эпохи {stream_epoch}: "
                               f"v={state_version} != A+2={anchor + 2} "
                               "(сценарий A; версии A/A+1 потреблены "
                               "сбросом и initialize — обычным событием "
                               "не порождаются)",
                        stream_epoch=stream_epoch,
                        state_version=state_version)
                    raise PositionStateError(
                        f"advance: GAP_DETECTED — первое событие эпохи "
                        f"обязано нести v == A+2 == {anchor + 2} РОВНО "
                        f"(сценарий A); получено {state_version}",
                        reason=D.GAP_DETECTED)
            else:
                # Bootstrap эпохи 1: first-observation, нижняя граница v ≥ 2
                if state_version < 2:
                    self._journal_protocol_violation(
                        reason=D.GAP_DETECTED, operation="advance",
                        runtime_instance_id=runtime_instance_id,
                        detail=f"bootstrap эпохи {stream_epoch}: "
                               f"v={state_version} < нижней границы 2",
                        stream_epoch=stream_epoch,
                        state_version=state_version)
                    raise PositionStateError(
                        f"advance: GAP_DETECTED — bootstrap first-"
                        f"observation требует v ≥ 2; получено "
                        f"{state_version}",
                        reason=D.GAP_DETECTED)
            # H7.3.1: СНАЧАЛА append advance_confirmation, ПОТОМ мутация
            # (append-before-state; отказ append → watermark не двигается)
            self._journal_advance_confirmation(
                instance, runtime_instance_id, stream_epoch, state_version)
            instance.stream_epoch = stream_epoch
            instance.confirmed = (stream_epoch, state_version)
            return
        # Внутри эпохи: confirmed — кортеж
        confirmed_epoch, confirmed_version = instance.confirmed
        if state_version <= confirmed_version:
            # F-2: идемпотентный no-op (повтор/отставание той же эпохи)
            return
        if state_version == confirmed_version + 1:
            # H7.3.1: СНАЧАЛА append advance_confirmation, ПОТОМ мутация
            self._journal_advance_confirmation(
                instance, runtime_instance_id, stream_epoch, state_version)
            instance.confirmed = (stream_epoch, state_version)
            return
        self._journal_protocol_violation(
            reason=D.GAP_DETECTED, operation="advance",
            runtime_instance_id=runtime_instance_id,
            detail=f"v={state_version} > confirmed+1="
                   f"{confirmed_version + 1} (пропуск не «додумывается»)",
            stream_epoch=stream_epoch, state_version=state_version)
        raise PositionStateError(
            f"advance: GAP_DETECTED — v={state_version} > "
            f"confirmed+1={confirmed_version + 1}; GAP не «додумывается»; "
            "слой экземпляра приостановлен до RESET (P-24)",
            reason=D.GAP_DETECTED)

    # ------------------------------------------------------------------
    # основная операция (guards 0–9; LIFECYCLE §3)
    # ------------------------------------------------------------------

    def apply(self, signal: SignalRecord, verdict: RiskVerdict,
              execution_price: Optional[ExecutionPrice], *,
              view: Optional[MarketDataView] = None,
              processing_timestamp: Optional[str] = None
              ) -> "object":
        """Применение разрешённого кандидата (guards 0–9 — все проверки
        ДО мутаций, PD-17). Возврат — frozen PositionTransition (в т.ч.
        диагностический исход; исключение — нарушение протокола/структуры:
        НИКАКОГО перехода, ERROR_MODEL §3)."""
        # --- guard 0: recovery / baseline ---------------------------------
        self._require_operational()
        # --- guard 1: структурная валидация (класс A; НОЛЬ эффектов) ------
        if not isinstance(signal, SignalRecord):
            raise PositionInputError(
                "apply.signal: ожидается DC-5 SignalRecord (H.7.1); "
                f"получено {type(signal).__name__}")
        if not isinstance(verdict, RiskVerdict):
            raise PositionInputError(
                "apply.verdict: ожидается DC-6 RiskVerdict (H.7.2); "
                f"получено {type(verdict).__name__}")
        if execution_price is not None and \
                not isinstance(execution_price, ExecutionPrice):
            raise PositionInputError(
                "apply.execution_price: ожидается ExecutionPrice (VP-5) "
                f"или None; получено {type(execution_price).__name__}")
        if view is not None and not isinstance(view, MarketDataView):
            raise PositionInputError(
                "apply.view: ожидается MarketDataView (VP-1) или None; "
                f"получено {type(view).__name__}")
        if processing_timestamp is not None and \
                (not isinstance(processing_timestamp, str) or
                 not processing_timestamp):
            raise PositionInputError(
                "apply.processing_timestamp: ожидается непустая строка "
                "(метка владельца) или None; VPM НЕ вычисляет метки "
                "(V-9=B)")
        if signal.signal_kind not in ROUTABLE_SIGNAL_KINDS_FOR_VPM:
            raise PositionInputError(
                f"apply.signal.signal_kind {signal.signal_kind!r}: VPM "
                "допускает ТОЛЬКО кандидатов {ENTRY_SIGNAL, EXIT_SIGNAL} "
                "(NO_SIGNAL/ERROR_SIGNAL в VPM не поступают — "
                "SIGNAL_INTEGRATION_CONTRACT §1; mirror ROUTABLE_"
                "SIGNAL_KINDS)")
        self._require_registered(signal.runtime_instance_id)
        instance = self._instance(signal.runtime_instance_id, create=True)
        # --- guard 0b: BASELINE_UNRESOLVED --------------------------------
        self._require_not_baseline(instance, "apply")
        # --- guard 2: связка пары (AI-3; ERROR_MODEL §2.2) ----------------
        mismatch = []
        if verdict.signal_sha256 != signal.signal_sha256:
            mismatch.append("signal_sha256")
        if verdict.decision_sha256 != signal.decision_sha256:
            mismatch.append("decision_sha256")
        if verdict.decision_config_sha256 != signal.decision_config_sha256:
            mismatch.append("decision_config_sha256")
        if verdict.signal_kind != signal.signal_kind:
            mismatch.append("signal_kind")
        for field_name in ("runtime_instance_id", "execution_run_id",
                           "instrument_id", "event_id", "event_type",
                           "sequence_number", "stream_epoch",
                           "state_version_after"):
            if getattr(verdict, field_name) != getattr(signal, field_name):
                mismatch.append(field_name)
        if mismatch:
            detail = ("apply: рассинхрон пары (DC-5, DC-6) по полям "
                      f"{mismatch} — «частично согласованной пары не "
                      "существует» (зеркало P-23; TF-02)")
            self._journal_protocol_violation(
                reason=None, operation="apply",
                runtime_instance_id=signal.runtime_instance_id,
                detail=detail,
                stream_epoch=signal.stream_epoch,
                state_version=signal.state_version_after,
                decision_sha256=signal.decision_sha256,
                signal_sha256=signal.signal_sha256,
                processing_timestamp=processing_timestamp)
            raise PositionStateError(detail)
        # --- guard 3: протокол применения ---------------------------------
        if verdict.allowed is not True:
            detail = ("apply: verdict.allowed=False — применение "
                      "запрещено протоколом DC-7 (AI-2; PERMITTED ≠ "
                      "позиция); попытка применить allowed=False — "
                      "ошибка СОСТОЯНИЯ, не переход")
            self._journal_protocol_violation(
                reason=None, operation="apply",
                runtime_instance_id=signal.runtime_instance_id,
                detail=detail,
                stream_epoch=signal.stream_epoch,
                state_version=signal.state_version_after,
                decision_sha256=signal.decision_sha256,
                signal_sha256=signal.signal_sha256,
                processing_timestamp=processing_timestamp)
            raise PositionStateError(detail)
        if instance.confirmed == _CONFIRMINED_OPEN or \
                _watermark_key(instance.confirmed) != \
                (signal.stream_epoch, signal.state_version_after):
            detail = ("apply: PREFIX_NOT_CONFIRMED — confirmed "
                      f"{instance.confirmed!r} != "
                      f"(signal.stream_epoch, signal.state_version_after) "
                      f"= {(signal.stream_epoch, signal.state_version_after)!r} "
                      "РОВНО (advance-first, CORRECTION-2; шаг 3 выполнен "
                      "glue ДО контекста)")
            self._journal_protocol_violation(
                reason=D.PREFIX_NOT_CONFIRMED, operation="apply",
                runtime_instance_id=signal.runtime_instance_id,
                detail=detail,
                stream_epoch=signal.stream_epoch,
                state_version=signal.state_version_after,
                decision_sha256=signal.decision_sha256,
                signal_sha256=signal.signal_sha256,
                processing_timestamp=processing_timestamp)
            raise PositionStateError(detail, reason=D.PREFIX_NOT_CONFIRMED)
        # --- guard 4: статусные guard'ы ------------------------------------
        if signal.stream_epoch != instance.stream_epoch:
            detail = (f"apply: EPOCH_MISMATCH — signal.stream_epoch "
                      f"{signal.stream_epoch} != текущей "
                      f"{instance.stream_epoch}")
            self._journal_protocol_violation(
                reason=D.EPOCH_MISMATCH, operation="apply",
                runtime_instance_id=signal.runtime_instance_id,
                detail=detail,
                stream_epoch=signal.stream_epoch,
                state_version=signal.state_version_after,
                decision_sha256=signal.decision_sha256,
                signal_sha256=signal.signal_sha256,
                processing_timestamp=processing_timestamp)
            raise PositionStateError(detail, reason=D.EPOCH_MISMATCH)
        state_key = (signal.stream_epoch, signal.decision_sha256)
        if state_key in instance.state_registry:
            detail = ("apply: дубликат применённого state-changing "
                      f"решения {signal.decision_sha256!r} в эпохе "
                      f"{signal.stream_epoch} (PD-17; TF-03) — повторная "
                      "подача НЕ мутирует состояние; распознавание "
                      "«уже применено» — is_applied()/transition_for()")
            self._journal_protocol_violation(
                reason=None, operation="apply",
                runtime_instance_id=signal.runtime_instance_id,
                detail=detail,
                stream_epoch=signal.stream_epoch,
                state_version=signal.state_version_after,
                decision_sha256=signal.decision_sha256,
                signal_sha256=signal.signal_sha256,
                processing_timestamp=processing_timestamp)
            raise PositionStateError(detail)
        # --- guard 5: валидация ExecutionPrice (по якорям сигнала) --------
        slot_key = self._slot_for_signal(instance, signal)
        slot = self._slot_state(instance, slot_key, create=True)
        policy = self._policy
        identity = self._slots[signal.runtime_instance_id]
        diag_key = (signal.stream_epoch, signal.decision_sha256)
        watermark_payload_before = watermark_after_payload(
            applied=instance.applied, confirmed=instance.confirmed,
            reset_version_anchor=instance.reset_version_anchor)
        price_error: Optional[PriceRejection] = None
        if execution_price is None:
            price_error = PriceRejection(
                D.PRICE_UNAVAILABLE,
                "ExecutionPrice отсутствует (PD-6: обязательная цена "
                "перехода; отсутствие — диагностический отказ, не "
                "исключение; retry после получения цены)")
        else:
            from .pricing import validate_execution_price_causality
            try:
                validate_execution_price_causality(
                    execution_price, signal, policy=policy)
            except PriceRejection as rejection:
                price_error = rejection
        if price_error is not None:
            return self._diagnostic_outcome(
                instance=instance, slot=slot, slot_key=slot_key,
                signal=signal, verdict=verdict,
                kind=D.EXECUTION_PRICE_REJECTED,
                data_unavailable_reason=price_error.reason,
                rejection_reason=None,
                watermark_payload=watermark_payload_before,
                processing_timestamp=processing_timestamp,
                extra_payload={
                    "price_error_detail": str(price_error),
                })
        # --- guard 6: резолюция политики (только ветка OPENED) -------------
        transition_kind = resolve_transition_kind(signal.signal_kind,
                                                  slot.status)
        direction: Optional[str] = None
        quantity: Optional[float] = None
        if transition_kind == D.OPENED:
            direction = policy.direction_for(signal.instrument_id)
            if direction is None:
                return self._diagnostic_outcome(
                    instance=instance, slot=slot, slot_key=slot_key,
                    signal=signal, verdict=verdict,
                    kind=D.POSITION_DATA_UNAVAILABLE,
                    data_unavailable_reason=D.DIRECTION_UNAVAILABLE,
                    rejection_reason=None,
                    watermark_payload=watermark_payload_before,
                    processing_timestamp=processing_timestamp,
                    extra_payload={
                        "detail": "direction_policy OWNER_MAPPING не "
                                  f"содержит instrument_id "
                                  f"{signal.instrument_id!r} (PD-3; "
                                  "никакого auto-LONG)"
                    })
            quantity = policy.quantity_for(signal.instrument_id)
            if quantity is None:
                return self._diagnostic_outcome(
                    instance=instance, slot=slot, slot_key=slot_key,
                    signal=signal, verdict=verdict,
                    kind=D.POSITION_DATA_UNAVAILABLE,
                    data_unavailable_reason=D.QUANTITY_UNAVAILABLE,
                    rejection_reason=None,
                    watermark_payload=watermark_payload_before,
                    processing_timestamp=processing_timestamp,
                    extra_payload={
                        "detail": "quantity_policy не содержит "
                                  f"instrument_id {signal.instrument_id!r} "
                                  "(PD-4; FORBIDDEN_QUANTITY_SOURCES "
                                  "недостижимы)"
                    })
        # --- guard 7: ветвление signal_kind × статус -----------------------
        check_transition(transition_kind, slot.status)
        anchor = event_anchor_from_signal(signal)
        try:
            if transition_kind == D.ENTRY_IGNORED_POSITION_OPEN:
                return self._diagnostic_outcome(
                    instance=instance, slot=slot, slot_key=slot_key,
                    signal=signal, verdict=verdict,
                    kind=D.ENTRY_IGNORED_POSITION_OPEN,
                    data_unavailable_reason=None, rejection_reason=None,
                    watermark_payload=watermark_payload_before,
                    processing_timestamp=processing_timestamp,
                    extra_payload={
                        "detail": "ENTRY при открытом вхождении слота — "
                                  "диагностический no-op (PD-2; без "
                                  "пирамидинга/усреднения)"
                    })
            if transition_kind == D.EXIT_IGNORED_NO_POSITION:
                return self._diagnostic_outcome(
                    instance=instance, slot=slot, slot_key=slot_key,
                    signal=signal, verdict=verdict,
                    kind=D.EXIT_IGNORED_NO_POSITION,
                    data_unavailable_reason=None, rejection_reason=None,
                    watermark_payload=watermark_payload_before,
                    processing_timestamp=processing_timestamp,
                    extra_payload={
                        "detail": "EXIT при FLAT — диагностический no-op "
                                  "(PD-18; V-6: записываемая диагностическая "
                                  "категория, не ошибка)"
                    })
            if transition_kind == D.OPENED:
                return self._apply_opened(
                    instance=instance, slot=slot, slot_key=slot_key,
                    signal=signal, verdict=verdict,
                    execution_price=execution_price, view=view,
                    direction=direction, quantity=quantity, anchor=anchor,
                    identity=identity, processing_timestamp=
                    processing_timestamp)
            if transition_kind == D.CLOSED:
                return self._apply_closed(
                    instance=instance, slot=slot, slot_key=slot_key,
                    signal=signal, verdict=verdict,
                    execution_price=execution_price, view=view,
                    anchor=anchor, identity=identity,
                    processing_timestamp=processing_timestamp)
            # UNSUPPORTED_OPERATION: PD-5 — публичный канал частичных
            # операций в v1 отсутствует (EXIT закрывает всё; ENTRY@OPEN →
            # ENTRY_IGNORED); kind поддержан FSM-таблицей и закрытым
            # словарём (расширение канала — отдельное решение владельца).
            raise PositionEvaluationError(
                f"transition_kind {transition_kind!r} недостижим через "
                "публичный apply() v1 (PD-5; см. conformance matrix)")
        except PositionEvaluationError as exc:
            # guard 8: дефект сборки ОДНОГО элемента (audit-only;
            # состояние НЕ менялось — все сборки до шага 9)
            self._journal_evaluation_error(
                detail=str(exc),
                runtime_instance_id=signal.runtime_instance_id,
                decision_sha256=signal.decision_sha256,
                signal_sha256=signal.signal_sha256,
                expected_kind=transition_kind, stage="transition_assembly",
                processing_timestamp=processing_timestamp)
            raise
        # --- guard 9 (фиксация) выполняется в _apply_* ---------------------

    # --- диагностический исход (ERROR_MODEL §3) ----------------------------

    def _diagnostic_outcome(self, *, instance: _InstanceState, slot,
                            slot_key: tuple, signal, verdict, kind: str,
                            data_unavailable_reason: Optional[str],
                            rejection_reason: Optional[str],
                            watermark_payload: Mapping,
                            processing_timestamp: Optional[str],
                            extra_payload: Optional[Mapping] = None):
        diag_key = (signal.stream_epoch, signal.decision_sha256, kind)
        if diag_key in instance.diag_registry:
            # PD-17: повтор (решение × kind) → no-op БЕЗ новой строки
            return instance.diag_transitions[diag_key]
        snapshot = build_state_snapshot(slot.status, slot.occurrence)
        position_key = slot_key_sha256_for(
            runtime_instance_id=slot_key[0],
            execution_run_id=slot_key[1],
            instrument_id=slot_key[2],
            definition_sha256=slot_key[3],
            profile_hash=slot_key[4],
            stream_epoch=signal.stream_epoch)
        payload_extra = dict(extra_payload) if extra_payload else {}
        try:
            transition = build_transition(
                transition_kind=kind,
                runtime_instance_id=slot_key[0],
                execution_run_id=slot_key[1],
                instrument_id=slot_key[2],
                definition_sha256=slot_key[3],
                profile_hash=slot_key[4],
                position_id=None,
                position_key_sha256=position_key,
                position_seq=None,
                decision_sha256=signal.decision_sha256,
                signal_sha256=signal.signal_sha256,
                verdict_sha256=verdict.verdict_sha256,
                event_id=signal.event_id,
                event_type=signal.event_type,
                sequence_number=signal.sequence_number,
                stream_epoch=signal.stream_epoch,
                state_version_after=signal.state_version_after,
                before_state=snapshot,
                after_state=snapshot,
                qty_delta=None,
                price=None,
                price_basis=None,
                execution_price_sha256=None,
                fees_amount=None,
                realized_pnl_delta=None,
                pnl_unresolved=False,
                position_policy_version=self._policy.position_policy_version,
                position_config_sha256=self._policy.position_config_sha256,
                data_unavailable_reason=data_unavailable_reason,
                rejection_reason=rejection_reason,
                watermark_after=watermark_payload,
                processing_timestamp=processing_timestamp)
        except PositionEvaluationError as exc:
            self._journal_evaluation_error(
                detail=str(exc),
                runtime_instance_id=slot_key[0],
                decision_sha256=signal.decision_sha256,
                signal_sha256=signal.signal_sha256,
                expected_kind=kind, stage="diagnostic_assembly",
                processing_timestamp=processing_timestamp)
            raise
        instance.diag_registry.add(diag_key)
        instance.diag_transitions[diag_key] = transition
        self._journal_transition(
            transition, source=D.JOURNAL_SOURCE_SIGNAL,
            processing_timestamp=processing_timestamp)
        return transition

    # --- state-changing ветки (шаги 8–9) ------------------------------------

    def _build_common_transition_fields(self, *, slot_key: tuple,
                                        signal, verdict) -> Mapping:
        return {
            "runtime_instance_id": slot_key[0],
            "execution_run_id": slot_key[1],
            "instrument_id": slot_key[2],
            "definition_sha256": slot_key[3],
            "profile_hash": slot_key[4],
            "decision_sha256": signal.decision_sha256,
            "signal_sha256": signal.signal_sha256,
            "verdict_sha256": verdict.verdict_sha256,
        }

    def _apply_opened(self, *, instance: _InstanceState, slot, slot_key: tuple,
                      signal, verdict, execution_price, view,
                      direction: str, quantity: float, anchor: Mapping,
                      identity: SlotIdentity,
                      processing_timestamp: Optional[str]):
        position_seq = instance.position_seq_counter + 1
        occurrence = build_opened_occurrence(
            runtime_instance_id=slot_key[0],
            execution_run_id=slot_key[1],
            instrument_id=slot_key[2],
            definition_sha256=slot_key[3],
            profile_hash=slot_key[4],
            stream_epoch=signal.stream_epoch,
            position_seq=position_seq,
            direction=direction,
            quantity=quantity,
            execution_price=execution_price,
            entry_fee_amount=self._policy.fees_policy.entry_fee_amount,
            opened_event_anchor=anchor,
            decision_sha256=signal.decision_sha256,
            signal_sha256=signal.signal_sha256,
            verdict_sha256=verdict.verdict_sha256,
            execution_price_sha256=execution_price.execution_price_sha256,
            position_config_sha256=self._policy.position_config_sha256)
        before_snapshot = None  # OPENED: before_state=None (§4.2)
        after_snapshot = build_state_snapshot(D.OPEN, occurrence)
        watermark = watermark_after_payload(
            applied=(signal.stream_epoch, signal.state_version_after),
            confirmed=instance.confirmed,
            reset_version_anchor=instance.reset_version_anchor)
        transition = build_transition(
            transition_kind=D.OPENED,
            position_id=occurrence.position_id,
            position_key_sha256=None,
            position_seq=position_seq,
            event_id=signal.event_id,
            event_type=signal.event_type,
            sequence_number=signal.sequence_number,
            stream_epoch=signal.stream_epoch,
            state_version_after=signal.state_version_after,
            before_state=before_snapshot,
            after_state=after_snapshot,
            qty_delta=quantity,
            price=execution_price.price,
            price_basis=D.OWNER_EXPLICIT,
            execution_price_sha256=execution_price.execution_price_sha256,
            fees_amount=self._policy.fees_policy.entry_fee_amount,
            realized_pnl_delta=None,
            pnl_unresolved=False,
            position_policy_version=self._policy.position_policy_version,
            position_config_sha256=self._policy.position_config_sha256,
            data_unavailable_reason=None,
            rejection_reason=None,
            watermark_after=watermark,
            processing_timestamp=processing_timestamp,
            **self._build_common_transition_fields(
                slot_key=slot_key, signal=signal, verdict=verdict))
        # --- шаг 9: фиксация (ЕДИНСТВЕННОЕ место мутаций; CORRECTION-2) ----
        self._journal_transition(
            transition, source=D.JOURNAL_SOURCE_SIGNAL,
            processing_timestamp=processing_timestamp)
        instance.state_registry.add(
            (signal.stream_epoch, signal.decision_sha256))
        instance.transition_map[
            (signal.stream_epoch, signal.decision_sha256)] = transition
        instance.position_seq_counter = position_seq
        slot.status = D.OPEN
        slot.occurrence = occurrence
        slot.last_transition_anchor = jsonable_copy(anchor)
        instance.applied = (signal.stream_epoch, signal.state_version_after)
        self._check_watermark_invariant(instance)
        return transition

    def _apply_closed(self, *, instance: _InstanceState, slot,
                      slot_key: tuple, signal, verdict, execution_price,
                      view, anchor: Mapping, identity: SlotIdentity,
                      processing_timestamp: Optional[str]):
        occurrence = slot.occurrence
        exit_fee = self._policy.fees_policy.exit_fee_amount
        closed, realized_delta = build_closed_occurrence(
            occurrence, execution_price,
            exit_fee_amount=exit_fee,
            closed_event_anchor=anchor,
            decision_sha256=signal.decision_sha256,
            signal_sha256=signal.signal_sha256,
            verdict_sha256=verdict.verdict_sha256,
            execution_price_sha256=execution_price.execution_price_sha256)
        before_snapshot = build_state_snapshot(D.OPEN, occurrence)
        after_snapshot = build_state_snapshot(D.CLOSED_STATUS, closed)
        watermark = watermark_after_payload(
            applied=(signal.stream_epoch, signal.state_version_after),
            confirmed=instance.confirmed,
            reset_version_anchor=instance.reset_version_anchor)
        transition = build_transition(
            transition_kind=D.CLOSED,
            position_id=closed.position_id,
            position_key_sha256=None,
            position_seq=closed.position_seq,
            event_id=signal.event_id,
            event_type=signal.event_type,
            sequence_number=signal.sequence_number,
            stream_epoch=signal.stream_epoch,
            state_version_after=signal.state_version_after,
            before_state=before_snapshot,
            after_state=after_snapshot,
            qty_delta=0.0 - occurrence.remaining_qty,
            price=execution_price.price,
            price_basis=D.OWNER_EXPLICIT,
            execution_price_sha256=execution_price.execution_price_sha256,
            fees_amount=exit_fee,
            realized_pnl_delta=realized_delta,
            pnl_unresolved=False,
            position_policy_version=self._policy.position_policy_version,
            position_config_sha256=self._policy.position_config_sha256,
            data_unavailable_reason=None,
            rejection_reason=None,
            watermark_after=watermark,
            processing_timestamp=processing_timestamp,
            **self._build_common_transition_fields(
                slot_key=slot_key, signal=signal, verdict=verdict))
        # --- шаг 9: фиксация -------------------------------------------------
        self._journal_transition(
            transition, source=D.JOURNAL_SOURCE_SIGNAL,
            processing_timestamp=processing_timestamp)
        instance.state_registry.add(
            (signal.stream_epoch, signal.decision_sha256))
        instance.transition_map[
            (signal.stream_epoch, signal.decision_sha256)] = transition
        slot.status = D.FLAT
        slot.occurrence = None
        slot.last_transition_anchor = jsonable_copy(anchor)
        instance.applied = (signal.stream_epoch, signal.state_version_after)
        # агрегаты эпохи (PD-14): period_pnl += realized_delta; streak
        if realized_delta < 0:
            instance.consecutive_losses += 1
        elif realized_delta > 0:
            instance.consecutive_losses = 0
        else:  # BREAKEVEN (delta == 0) — без изменений (легальный исход)
            pass
        instance.period_pnl = instance.period_pnl + realized_delta
        self._check_watermark_invariant(instance)
        return transition

    def _check_watermark_invariant(self, instance: _InstanceState) -> None:
        """Пост-инвариант F-7/I-1: applied ≤ confirmed (лексикография);
        WATERMARK_INCONSISTENT → PositionEvaluationError (audit-only;
        невозможно по построению, но контролируется)."""
        if instance.applied is None:
            return
        applied = _watermark_key(instance.applied)
        if instance.confirmed == _CONFIRMINED_OPEN:
            inconsistent = True
        else:
            confirmed = _watermark_key(instance.confirmed)
            inconsistent = applied > confirmed
        if inconsistent:
            rid = next((key for key, value in self._instances.items()
                        if value is instance), None)
            detail = (f"WATERMARK_INCONSISTENT: applied "
                      f"{instance.applied!r} > confirmed "
                      f"{instance.confirmed!r} (F-7/I-1)")
            self._journal_evaluation_error(
                detail=detail, runtime_instance_id=rid or "",
                decision_sha256=None, signal_sha256=None,
                expected_kind=None, stage="watermark_invariant")
            raise PositionEvaluationError(detail)

    # ------------------------------------------------------------------
    # RESET (DC-2 (а)(б)(в); PD-11/PD-20; NQ-7)
    # ------------------------------------------------------------------

    def on_reset(self, notice: ResetNotice, *,
                 processing_timestamp: Optional[str] = None
                 ) -> Optional:
        """DC-2 (а)(б)(в): валидация эпохи (смежность +1; устаревший →
        StateError; повтор → no-op + observation); якорь новой эпохи:
        reset_version_anchor = notice.state_version_after (None →
        BASELINE_UNRESOLVED — fail-closed; CORRECTION-1: якорь — ВЕРСИЯ
        САМОГО СБРОСА); confirmed := "OPEN"; applied → None; при OPEN —
        RESET_CLEARING (PD-11: без цены/комиссии/PnL; pnl_unresolved=True;
        pre-reset снимок с accrued_entry_fee и fees_paid_total —
        сохранены); журнал сохранён. Возврат: RESET_CLEARING | None."""
        self._require_operational()
        if not isinstance(notice, ResetNotice):
            raise PositionInputError(
                "on_reset.notice: ожидается DC-2 ResetNotice (H.7.0); "
                f"получено {type(notice).__name__}")
        if processing_timestamp is not None and \
                (not isinstance(processing_timestamp, str) or
                 not processing_timestamp):
            raise PositionInputError(
                "on_reset.processing_timestamp: ожидается непустая строка "
                "или None (метка владельца; VPM не вычисляет метки)")
        self._require_registered(notice.runtime_instance_id)
        instance = self._instance(notice.runtime_instance_id, create=True)
        epoch_after = notice.stream_epoch_after
        if instance.stream_epoch is not None and \
                epoch_after == instance.stream_epoch:
            # повтор RESET той же эпохи (ключ (rid, stream_epoch_after))
            if notice.state_version_after == instance.reset_version_anchor:
                self._journal.append(
                    D.JOURNAL_KIND_POSITION_RESET_OBSERVATION,
                    D.JOURNAL_SOURCE_RESET, notice.runtime_instance_id,
                    {
                        "reset_repeat": True,
                        "stream_epoch_after": epoch_after,
                        "state_version_after": notice.state_version_after,
                        "trigger": notice.trigger,
                        "position_cleared": False,
                        "pre_reset_slot": None,
                    },
                    event_time=None,
                    processing_timestamp=processing_timestamp)
                return None
            detail = (
                f"on_reset: CONFLICTING_RESET — повторный notice эпохи "
                f"{epoch_after} с якорем {notice.state_version_after!r} "
                f"при уже зафиксированном {instance.reset_version_anchor!r} "
                "(F-11/R13; две версии одного сброса; разрешение — "
                "владелец, NQ-7)")
            self._journal_protocol_violation(
                reason=D.CONFLICTING_RESET, operation="on_reset",
                runtime_instance_id=notice.runtime_instance_id,
                detail=detail,
                stream_epoch=epoch_after,
                state_version=notice.state_version_after,
                processing_timestamp=processing_timestamp)
            raise PositionStateError(detail, reason=D.CONFLICTING_RESET)
        if instance.stream_epoch is not None and \
                epoch_after != instance.stream_epoch + 1:
            detail = (
                f"on_reset: EPOCH_MISMATCH — смежность +1 обязательна "
                f"(H.3 инкрементирует эпоху строго на 1 за сброс); "
                f"notice.stream_epoch_after={epoch_after} при текущей "
                f"{instance.stream_epoch}")
            self._journal_protocol_violation(
                reason=D.EPOCH_MISMATCH, operation="on_reset",
                runtime_instance_id=notice.runtime_instance_id,
                detail=detail,
                stream_epoch=epoch_after,
                state_version=notice.state_version_after,
                processing_timestamp=processing_timestamp)
            raise PositionStateError(detail, reason=D.EPOCH_MISMATCH)
        if notice.state_version_after is None:
            # api-RESET без якоря → BASELINE_UNRESOLVED (fail-closed;
            # NQ-4: glue обязан передавать фактическую версию).
            # DC-2(а)(б)(в) применяются (эпоха/реестры/watermark'и;
            # RESET_CLEARING при OPEN), anchor=None блокирует
            # advance/apply до RESET с якорем или recover (F-4);
            # StateError сигнализирует caller'у немедленно.
            self._journal_protocol_violation(
                reason=D.BASELINE_UNRESOLVED, operation="on_reset",
                runtime_instance_id=notice.runtime_instance_id,
                detail="on_reset: BASELINE_UNRESOLVED — ResetNotice."
                       "state_version_after is None (api-сброс без "
                       "якоря; NQ-4: glue обязан передавать фактическую "
                       "state_version_after); сброс применён с "
                       "anchor=None; advance/apply заблокированы до "
                       "RESET с якорем или recover",
                stream_epoch=epoch_after,
                state_version=None,
                processing_timestamp=processing_timestamp)
            self._apply_reset_state(
                instance, notice=notice, epoch_after=epoch_after,
                cleared_transition=None, pre_reset_snapshot=None)
            raise PositionStateError(
                "on_reset: BASELINE_UNRESOLVED — api-сброс без якоря; "
                "экземпляр заблокирован (advance/apply → PositionState"
                "Error) до RESET с якорем или recover (F-4/NQ-4)",
                reason=D.BASELINE_UNRESOLVED)
        # --- применение RESET (DC-2 (а)(б)(в)) ------------------------------
        cleared_transition: Optional = None
        pre_reset_snapshot: Optional[Mapping] = None
        open_slot_key: Optional[tuple] = None
        for slot_key, slot in sorted(instance.slots.items()):
            if slot.status == D.OPEN:
                open_slot_key = slot_key
                pre_reset_snapshot = build_state_snapshot(
                    D.OPEN, slot.occurrence)
        notice_anchor = event_anchor_from_notice(notice)
        synthetic_decision = reset_clearing_decision_key(
            runtime_instance_id=notice.runtime_instance_id,
            stream_epoch_after=epoch_after)
        if open_slot_key is not None:
            slot = instance.slots[open_slot_key]
            cleared = build_cleared_occurrence(
                slot.occurrence,
                closed_event_anchor=notice_anchor,
                decision_sha256=synthetic_decision)
            after_snapshot = build_state_snapshot(D.CLEARED, cleared)
            watermark = watermark_after_payload(
                applied=None, confirmed=_CONFIRMINED_OPEN,
                reset_version_anchor=notice.state_version_after)
            cleared_transition = build_transition(
                transition_kind=D.RESET_CLEARING,
                position_id=cleared.position_id,
                position_key_sha256=None,
                position_seq=cleared.position_seq,
                event_id=notice.event_id,
                event_type=None,
                sequence_number=notice.sequence_number,
                stream_epoch=epoch_after,
                state_version_after=notice.state_version_after,
                before_state=pre_reset_snapshot,
                after_state=after_snapshot,
                qty_delta=0.0 - slot.occurrence.remaining_qty,
                price=None,
                price_basis=None,
                execution_price_sha256=None,
                fees_amount=None,
                realized_pnl_delta=None,
                pnl_unresolved=True,
                position_policy_version=self._policy.position_policy_version,
                position_config_sha256=self._policy.position_config_sha256,
                data_unavailable_reason=None,
                rejection_reason=None,
                watermark_after=watermark,
                processing_timestamp=processing_timestamp,
                runtime_instance_id=open_slot_key[0],
                execution_run_id=open_slot_key[1],
                instrument_id=open_slot_key[2],
                definition_sha256=open_slot_key[3],
                profile_hash=open_slot_key[4],
                decision_sha256=synthetic_decision,
                signal_sha256=None,
                verdict_sha256=None)
        # 1) reset-наблюдение (переключение эпохи; якорь A для replay)
        self._journal.append(
            D.JOURNAL_KIND_POSITION_RESET_OBSERVATION,
            D.JOURNAL_SOURCE_RESET, notice.runtime_instance_id,
            {
                "reset_repeat": False,
                "stream_epoch_after": epoch_after,
                "state_version_after": notice.state_version_after,
                "trigger": notice.trigger,
                "position_cleared": cleared_transition is not None,
                "pre_reset_slot": (
                    jsonable_copy(pre_reset_snapshot)
                    if pre_reset_snapshot is not None else None),
            },
            event_time=None,
            processing_timestamp=processing_timestamp)
        # 2) RESET_CLEARING при OPEN (PD-11; pre-reset снимок в payload
        #    навсегда — before_state)
        if cleared_transition is not None:
            self._journal_transition(
                cleared_transition, source=D.JOURNAL_SOURCE_RESET,
                processing_timestamp=processing_timestamp)
        # 3) мутации состояния (DC-2(а); PD-14; CORRECTION-1/2)
        self._apply_reset_state(
            instance, notice=notice, epoch_after=epoch_after,
            cleared_transition=cleared_transition,
            pre_reset_snapshot=pre_reset_snapshot)
        return cleared_transition

    def _apply_reset_state(self, instance: _InstanceState, *, notice,
                           epoch_after: int, cleared_transition,
                           pre_reset_snapshot) -> None:
        """Мутации состояния при RESET (DC-2(а); PD-14; CORRECTION-1/2):
        epoch/anchor/watermark'и/реестры/счётчики/слот; журнал НЕ
        очищается (DC-2(б))."""
        synthetic_decision = reset_clearing_decision_key(
            runtime_instance_id=notice.runtime_instance_id,
            stream_epoch_after=epoch_after)
        instance.stream_epoch = epoch_after
        instance.reset_version_anchor = notice.state_version_after
        instance.reset_seen = True
        instance.reset_ephemeral()
        if cleared_transition is not None:
            instance.state_registry.add((epoch_after, synthetic_decision))
            instance.transition_map[(epoch_after, synthetic_decision)] = \
                cleared_transition
        self._check_watermark_invariant(instance)

    # ------------------------------------------------------------------
    # восстановление (PD-13; H.7.3.4 сценарий B)
    # ------------------------------------------------------------------

    def recover(self) -> None:
        """Детерминированный replay СОБСТВЕННОГО журнала: state-changing
        переходы (перепроверка хешей/инвариантов; подтверждённые
        OPENED/CLOSED/RESET_CLEARING повторно НЕ применяются —
        state-registry), диагностические записи, ОБА watermark'а И
        reset_version_anchor каждой эпохи (из on_reset-записей и
        advance_confirmation-записей — H7.3.1: подтверждённый watermark
        восстанавливается из ВСЕХ нормативно допустимых источников,
        вкл. принятыми advance'ами без позиционного перехода —
        EVENT_ORDERING §1.3.6, I-5; повторное проигрывание всех ранее
        подтверждённых событий от bootstrap anchor ради watermark'а
        НЕ требуется); оба watermark'а восстанавливаются НЕЗАВИСИМО.
        Успех → RECOVERED + position_recovery_completed (digest-якорь).
        Пустой журнал → RECOVERED_EMPTY БЕЗ completion-записи (H7.3.1
        ТЗ §4.1: None — резерв дефектов/отсутствующей идентичности,
        НЕ идентичность пустого реестра; никакой фиктивной записи и
        никакого придуманного runtime identity); completion-записи
        создаются ТОЛЬКО для достоверных runtime_instance_id записей
        журнала. Восстановление ТОЛЬКО из СОБСТВЕННОГО PositionJournal
        (H3 snapshot не источник/доказательство; I-6). RECOVERED ≠
        RECOVERY_CONSISTENCY_PASSED. Дефект журнала → PositionStateError
        (UNRECOVERED; никакого частичного восстановления/«догадок»)."""
        records = self._journal.all_records()
        self._instances = {}
        try:
            self._journal.verify_continuity()
            for record in records:
                self._journal.verify_record(record)
                self._replay_record(record, rid=record.get(
                    "runtime_instance_id"))
        except PositionStateError:
            self._instances = {}
            self._recovery_status = D.RECOVERY_STATUS_UNRECOVERED
            raise
        self._recovery_status = (
            D.RECOVERY_STATUS_RECOVERED_EMPTY if self._journal.count() == 0
            else D.RECOVERY_STATUS_RECOVERED)
        digest_anchor = self._journal.digest()
        rids = sorted({record.get("runtime_instance_id")
                       for record in records
                       if record.get("runtime_instance_id") is not None})
        # H7.3.1 ТЗ §4.1: НИКАКОЙ completion-записи с
        # runtime_instance_id=None (резерв дефектов, не идентичность
        # пустого реестра); никакой фиктивной записи ради «завершения»
        # recovery; никакой генерации runtime identity.
        for rid in rids:
            self._journal.append(
                D.JOURNAL_KIND_POSITION_RECOVERY_COMPLETED,
                D.JOURNAL_SOURCE_RECOVERY, rid,
                {
                    "digest_anchor": digest_anchor,
                    "recovered_records": len(records),
                    "recovery_status": self._recovery_status,
                    "note": "RECOVERED != RECOVERY_CONSISTENCY_PASSED "
                            "(гейт согласованности — исполнение glue на "
                            "публичных API, H.7.3.4 §2)",
                },
                event_time=None,
                processing_timestamp=None)

    def _replay_record(self, record: Mapping, *, rid: Optional[str]) -> None:
        kind = record.get("kind")
        payload = self._journal.rebuild_payload(record)
        if kind == D.JOURNAL_KIND_TRANSITION:
            self._replay_transition(payload)
            return
        if kind == D.JOURNAL_KIND_POSITION_RESET_OBSERVATION:
            self._replay_reset_observation(payload, rid=rid)
            return
        if kind == D.JOURNAL_KIND_ADVANCE_CONFIRMATION:
            # H7.3.1: восстановление confirmed watermark из принятых
            # advance'ов без позиционного перехода (ТЗ §2.5)
            self._replay_advance_confirmation(payload, rid=rid)
            return
        # protocol_violation / position_evaluation_error /
        # position_data_violation / position_recovery_completed —
        # audit-only записи; state НЕ меняют.
        return

    def _replay_advance_confirmation(self, payload: Mapping,
                                     *, rid: Optional[str]) -> None:
        """Replay advance_confirmation (H7.3.1 ТЗ §2.5): confirmed
        watermark восстанавливается из записи; applied/anchor
        переносятся из payload (НЕЗАВИСИМО; приравнивание запрещено —
        R11). Fail-closed проверки целостности журнала: неизвестная
        структура, рассинхрон confirmed ↔ (epoch, version), конфликт
        (тот же ключ с несовместимым содержимым), чужая/пропущенная
        эпоха, несоответствие applied/anchor текущему replay-состоянию
        (порча/перестановка записей не «додумывается» — PD-13/I-7)."""
        if not rid:
            raise PositionStateError(
                "recover: advance_confirmation без runtime_instance_id — "
                "дефект журнала (fail-closed)")
        stream_epoch = payload.get("stream_epoch")
        state_version = payload.get("state_version")
        wm = payload.get("watermark_after")
        # строгая схема payload (зеркало TypeError-поведения replay
        # переходов: неполный/избыточный payload — дефект журнала;
        # подмена содержимого не проходит молча — TF-10/S-10)
        if set(payload.keys()) != {"stream_epoch", "state_version",
                                   "watermark_after"}:
            raise PositionStateError(
                "recover: advance_confirmation payload — ожидаются ровно "
                "ключи {stream_epoch, state_version, watermark_after}; "
                f"получено {sorted(payload.keys())} — дефект журнала "
                "(fail-closed)")
        for name, value in (("stream_epoch", stream_epoch),
                            ("state_version", state_version)):
            if isinstance(value, bool) or not isinstance(value, int) or \
                    value < 1:
                raise PositionStateError(
                    "recover: advance_confirmation." + name +
                    " — ожидается int ≥ 1; получено "
                    f"{value!r} — дефект журнала (fail-closed)")
        if not isinstance(wm, Mapping) or "confirmed" not in wm or \
                "applied" not in wm or "reset_version_anchor" not in wm:
            raise PositionStateError(
                "recover: advance_confirmation.watermark_after — ожидается "
                f"Mapping {{applied, confirmed, reset_version_anchor}}; "
                f"получено {wm!r} — дефект журнала (fail-closed)")
        confirmed_value = wm.get("confirmed")
        confirmed_form_ok = (
            isinstance(confirmed_value, (list, tuple)) and
            len(confirmed_value) == 2 and
            all(not isinstance(part, bool) and isinstance(part, int) and
                part >= 1 for part in confirmed_value))
        if not confirmed_form_ok:
            raise PositionStateError(
                "recover: advance_confirmation.watermark_after.confirmed "
                f"— некорректная форма {confirmed_value!r} — дефект "
                "журнала (fail-closed)")
        if (int(confirmed_value[0]) != stream_epoch or
                int(confirmed_value[1]) != state_version):
            raise PositionStateError(
                "recover: advance_confirmation — рассинхрон confirmed "
                f"{confirmed_value!r} с (stream_epoch={stream_epoch}, "
                f"state_version={state_version}) — конфликтующее "
                "подтверждение; дефект журнала (fail-closed; ТЗ §2.4)")
        instance = self._instance_for_rid(rid)
        # непрерывность эпохи (перестановка/чужая эпоха не «додумываются»)
        if instance.stream_epoch is None:
            instance.stream_epoch = stream_epoch
        elif instance.stream_epoch != stream_epoch:
            raise PositionStateError(
                "recover: advance_confirmation эпохи "
                f"{stream_epoch} при восстановленной "
                f"{instance.stream_epoch} — дефект журнала (fail-closed)")
        # непрерывность версии — зеркало live-правил advance() (F-1/F-2)
        current = instance.confirmed
        if current == _CONFIRMINED_OPEN:
            if instance.reset_seen:
                anchor = instance.reset_version_anchor
                if anchor is None or state_version != anchor + 2:
                    raise PositionStateError(
                        "recover: advance_confirmation первого события "
                        f"эпохи {stream_epoch}: v={state_version} != "
                        f"A+2={None if anchor is None else anchor + 2} "
                        "— дефект журнала (fail-closed)")
            elif state_version < 2:
                raise PositionStateError(
                    "recover: advance_confirmation bootstrap: "
                    f"v={state_version} < нижней границы 2 — дефект "
                    "журнала (fail-closed)")
        else:
            confirmed_epoch, confirmed_version = current
            if confirmed_epoch != stream_epoch:
                raise PositionStateError(
                    "recover: advance_confirmation эпохи "
                    f"{stream_epoch} при confirmed эпохи "
                    f"{confirmed_epoch} — дефект журнала (fail-closed)")
            if state_version != confirmed_version + 1:
                raise PositionStateError(
                    "recover: advance_confirmation — конфликтующее/дубльное "
                    f"подтверждение (E, {state_version}) при confirmed "
                    f"(E, {confirmed_version}) — дефект журнала "
                    "(fail-closed; ТЗ §2.4)")
        # advance НЕ двигает applied/anchor — сверка с replay-состоянием
        applied_value = wm.get("applied")
        expected_applied = (
            None if instance.applied is None
            else [int(instance.applied[0]), int(instance.applied[1])])
        if applied_value != expected_applied:
            raise PositionStateError(
                "recover: advance_confirmation.applied "
                f"{applied_value!r} != восстановленного "
                f"{expected_applied!r} — дефект журнала (fail-closed)")
        anchor_value = wm.get("reset_version_anchor")
        if anchor_value != instance.reset_version_anchor:
            raise PositionStateError(
                "recover: advance_confirmation.reset_version_anchor "
                f"{anchor_value!r} != восстановленного "
                f"{instance.reset_version_anchor!r} — дефект журнала "
                "(fail-closed)")
        # фиксация (только после всех проверок)
        instance.confirmed = (stream_epoch, state_version)
        if anchor_value is not None:
            instance.reset_version_anchor = int(anchor_value)
            instance.reset_seen = True

    def _instance_for_rid(self, runtime_instance_id: str) \
            -> _InstanceState:
        instance = self._instances.get(runtime_instance_id)
        if instance is None:
            instance = _InstanceState()
            self._instances[runtime_instance_id] = instance
        return instance

    def _replay_reset_observation(self, payload: Mapping,
                                  *, rid: Optional[str]) -> None:
        # rid — из записи журнала (runtime_instance_id записи); payload
        # наблюдения его не дублирует
        if not rid:
            raise PositionStateError(
                "recover: reset-наблюдение без runtime_instance_id — "
                "дефект журнала (fail-closed)")
        instance = self._instance_for_rid(rid)
        epoch_after = payload.get("stream_epoch_after")
        anchor = payload.get("state_version_after")
        if payload.get("reset_repeat"):
            return  # no-op повтор (audit-only)
        instance.stream_epoch = epoch_after
        instance.reset_version_anchor = anchor
        instance.reset_seen = True
        instance.reset_ephemeral()

    def _replay_transition(self, payload: Mapping) -> None:
        # Перепроверка инвариантов/хеша: реконструкция PositionTransition
        # (fail-closed конструктор верифицирует transition_sha256)
        try:
            transition = PositionTransition(**{
                key: value for key, value in payload.items()
                if key != "processing_timestamp"
            }, processing_timestamp=payload.get("processing_timestamp"))
        except PositionEvaluationError as exc:
            raise PositionStateError(
                "recover: дефект журнала — переход не проходит "
                f"переверификацию инвариантов: {exc}") from exc
        except TypeError as exc:
            raise PositionStateError(
                f"recover: дефект журнала — payload перехода неполон/ "
                f"избыточен: {exc}") from exc
        rid = transition.runtime_instance_id
        instance = self._instance_for_rid(rid)
        epoch = transition.stream_epoch
        decision = transition.decision_sha256
        state_key = (epoch, decision)
        # ОБА watermark'а + якорь — ИЗ PAYLOAD (watermark_after);
        # НЕЗАВИСИМО (приравнивание applied←confirmed запрещено — R11)
        wm = transition.watermark_after
        confirmed_value = wm.get("confirmed")
        applied_value = wm.get("applied")
        anchor_value = wm.get("reset_version_anchor")
        if confirmed_value == "OPEN":
            instance.confirmed = _CONFIRMINED_OPEN
        else:
            instance.confirmed = (int(confirmed_value[0]),
                                  int(confirmed_value[1]))
        instance.applied = (None if applied_value is None
                            else (int(applied_value[0]),
                                  int(applied_value[1])))
        if anchor_value is not None:
            instance.reset_version_anchor = int(anchor_value)
            instance.reset_seen = True
        if transition.stream_epoch is not None and \
                instance.stream_epoch is None:
            instance.stream_epoch = transition.stream_epoch
        if transition.transition_kind in D.STATE_CHANGING_KINDS:
            instance.state_registry.add(state_key)
            instance.transition_map[state_key] = transition
        else:
            instance.diag_registry.add(
                (epoch, decision, transition.transition_kind))
            instance.diag_transitions[
                (epoch, decision, transition.transition_kind)] = transition
            return  # диагностические записи state НЕ меняют
        if transition.transition_kind == D.RESET_CLEARING:
            return  # слот уже FLAT (эпоха переключена reset-наблюдением)
        slot_key = (rid, transition.execution_run_id,
                    transition.instrument_id, transition.definition_sha256,
                    transition.profile_hash)
        slot = self._slot_state(instance, slot_key, create=True)
        after = transition.after_state
        if transition.transition_kind == D.OPENED:
            direction = self._policy.direction_for(transition.instrument_id)
            quantity = self._policy.quantity_for(transition.instrument_id)
            if direction is None or quantity is None:
                raise PositionStateError(
                    "recover: политика не восстанавливает direction/"
                    f"quantity для instrument_id "
                    f"{transition.instrument_id!r} (дефект журнала/"
                    "политики; бит-в-бит восстановление невозможно)")
            occurrence = VirtualPosition(
                position_id=transition.position_id,
                runtime_instance_id=rid,
                execution_run_id=transition.execution_run_id,
                instrument_id=transition.instrument_id,
                definition_sha256=transition.definition_sha256,
                profile_hash=transition.profile_hash,
                stream_epoch=transition.stream_epoch,
                position_seq=transition.position_seq,
                direction=direction,
                opened_qty=quantity,
                remaining_qty=after.get("remaining_qty"),
                avg_entry_price=after.get("avg_entry_price"),
                accrued_entry_fee=after.get("accrued_entry_fee"),
                realized_pnl=after.get("realized_pnl"),
                fees_paid_total=after.get("fees_paid_total"),
                status=D.OPEN,
                closed_by=None,
                pnl_unresolved=False,
                opened_event_anchor={
                    "event_id": transition.event_id,
                    "event_type": transition.event_type,
                    "sequence_number": transition.sequence_number,
                    "stream_epoch": transition.stream_epoch,
                    "state_version_after": transition.state_version_after,
                    "event_time": None,
                },
                closed_event_anchor=None,
                opened_signal_sha256=transition.signal_sha256,
                closed_signal_sha256=None,
                opened_verdict_sha256=transition.verdict_sha256,
                closed_verdict_sha256=None,
                opened_execution_price_sha256=transition
                    .execution_price_sha256,
                closed_execution_price_sha256=None,
                last_decision_sha256=decision,
                position_config_sha256=transition.position_config_sha256)
            slot.status = D.OPEN
            slot.occurrence = occurrence
            slot.last_transition_anchor = jsonable_copy(
                occurrence.opened_event_anchor)
            if transition.position_seq is not None:
                instance.position_seq_counter = max(
                    instance.position_seq_counter, transition.position_seq)
            return
        # CLOSED: слот → FLAT; агрегаты эпохи (PD-14) из realized_delta
        slot.status = D.FLAT
        slot.occurrence = None
        slot.last_transition_anchor = jsonable_copy({
            "event_id": transition.event_id,
            "event_type": transition.event_type,
            "sequence_number": transition.sequence_number,
            "stream_epoch": transition.stream_epoch,
            "state_version_after": transition.state_version_after,
            "event_time": None,
        })
        if transition.realized_pnl_delta is not None and \
                transition.stream_epoch == instance.stream_epoch:
            instance.period_pnl = instance.period_pnl + \
                transition.realized_pnl_delta
            if transition.realized_pnl_delta < 0:
                instance.consecutive_losses += 1
            elif transition.realized_pnl_delta > 0:
                instance.consecutive_losses = 0

    # ------------------------------------------------------------------
    # чтение состояния (read-only)
    # ------------------------------------------------------------------

    def is_applied(self, rid: str, decision_sha256: str) -> bool:
        instance = self._instances.get(rid)
        if instance is None:
            return False
        for epoch, decision in instance.state_registry:
            if decision == decision_sha256:
                return True
        return False

    def transition_for(self, rid: str,
                       decision_sha256: str) -> Optional:
        instance = self._instances.get(rid)
        if instance is None:
            return None
        matches = [transition
                   for (epoch, decision), transition
                   in instance.transition_map.items()
                   if decision == decision_sha256]
        if not matches:
            return None
        return sorted(matches, key=lambda t: t.stream_epoch)[-1]

    def epoch_floor(self, rid: str) -> Optional[int]:
        instance = self._instances.get(rid)
        if instance is None or instance.stream_epoch is None:
            return None
        return instance.stream_epoch

    def reset_version_anchor(self, rid: str) -> Optional[int]:
        instance = self._instances.get(rid)
        if instance is None:
            return None
        return instance.reset_version_anchor

    def confirmed_watermark(self, rid: str) -> Optional[Tuple[int, int]]:
        instance = self._instances.get(rid)
        if instance is None or instance.confirmed == _CONFIRMINED_OPEN:
            return None
        return _watermark_key(instance.confirmed)

    def applied_watermark(self, rid: str) -> Optional[Tuple[int, int]]:
        instance = self._instances.get(rid)
        if instance is None or instance.applied is None:
            return None
        return _watermark_key(instance.applied)

    def _open_occurrences(self, rid: str):
        instance = self._instances.get(rid)
        if instance is None:
            return []
        return [slot.occurrence for slot_key, slot
                in sorted(instance.slots.items())
                if slot.status == D.OPEN and slot.occurrence is not None]

    def position_view(self, rid: str) -> Optional:
        instance = self._instances.get(rid)
        if instance is None:
            return None
        open_slots = [(slot_key, slot) for slot_key, slot
                      in sorted(instance.slots.items())
                      if slot.status == D.OPEN and slot.occurrence is not None]
        stream_epoch = instance.stream_epoch
        if len(open_slots) == 0:
            # FLAT — подтверждённое отсутствие вхождения; якорь последнего
            # перехода — из последнего известного слота (или None)
            anchors = [slot.last_transition_anchor
                       for _, slot in sorted(instance.slots.items())]
            last_anchor = anchors[-1] if anchors else None
            return build_position_view(
                D.FLAT, None, last_transition_anchor=last_anchor,
                stream_epoch=stream_epoch)
        if len(open_slots) > 1:
            raise PositionInputError(
                f"position_view({rid!r}): >1 открытых слотов — v1 view "
                "требует селектор слота (H.5 dispatch гарантирует один "
                "активный слот на rid [ФАКТ]; мульти-слотовый view — "
                "отдельное решение владельца)")
        slot_key, slot = open_slots[0]
        return build_position_view(
            slot.status, slot.occurrence,
            last_transition_anchor=slot.last_transition_anchor,
            stream_epoch=slot.occurrence.stream_epoch)

    def portfolio_view(self, rid: str, *,
                       mark=None) -> PortfolioView:
        """Read-only снимок для адаптера RiskContext (PD-16).
        mark-зависимые поля — только от валидной ReferencePrice; иначе
        None + completeness-причина. VPM НЕ строит RiskContext."""
        self._require_registered(rid)
        instance = self._instance(rid)
        if instance is None:
            instance = _InstanceState()
            self._instances[rid] = instance
        open_occurrences = self._open_occurrences(rid)
        if len(open_occurrences) > 1:
            raise PositionInputError(
                f"portfolio_view({rid!r}): >1 открытых слотов — v1 view "
                "требует селектор слота (см. conformance matrix)")
        cleared_unresolved = self._last_cleared_unresolved(rid)
        if mark is not None and not hasattr(mark, "reference_price_sha256"):
            raise PositionInputError(
                "portfolio_view.mark: ожидается ReferencePrice (VP-6) или "
                f"None (ExecutionPrice НЕ заменяет mark — PD-6); получено "
                f"{type(mark).__name__}")
        return build_portfolio_view(
            runtime_instance_id=rid,
            open_occurrences=open_occurrences,
            cleared_unresolved_present=cleared_unresolved,
            confirmed=instance.confirmed,
            applied=instance.applied,
            reset_version_anchor=instance.reset_version_anchor,
            reset_seen=instance.reset_seen,
            stream_epoch=instance.stream_epoch,
            period_pnl=instance.period_pnl,
            consecutive_losses=instance.consecutive_losses,
            mark=mark,
            exit_fee_amount=self._policy.fees_policy.exit_fee_amount)

    def _last_cleared_unresolved(self, rid: str) -> bool:
        """PNL_UNRESOLVED_PRESENT: в ТЕКУЩЕЙ эпохе экземпляра существует
        CLEARED-вхождение (pnl_unresolved=True) — отражается в
        completeness (не влияет на period_pnl/consecutive_losses)."""
        instance = self._instances.get(rid)
        if instance is None:
            return False
        for record in reversed(self._journal.journal_for(rid)):
            if record.get("kind") != D.JOURNAL_KIND_TRANSITION:
                continue
            payload = record.get("payload") or {}
            if payload.get("transition_kind") == D.RESET_CLEARING and \
                    payload.get("stream_epoch") == instance.stream_epoch:
                return True
            if payload.get("transition_kind") == D.RESET_CLEARING:
                return False
        return False

    def state_snapshot(self) -> Mapping[str, Any]:
        """Детерминированный JSON-снимок (реестры, watermark'и,
        reset_version_anchor, slot-состояния, статус восстановления;
        данные RECOVERY_CONSISTENCY gate — протокол §2; сортировка
        ключей канонического JSON делает порядок незначимым)."""
        instances = {}
        for rid in sorted(self._instances):
            instance = self._instances[rid]
            slots = {}
            for slot_key in sorted(instance.slots):
                slot = instance.slots[slot_key]
                slots["|".join(slot_key)] = {
                    "status": slot.status,
                    "occurrence": (
                        slot.occurrence.as_dict()
                        if slot.occurrence is not None else None),
                    "last_transition_anchor": (
                        jsonable_copy(slot.last_transition_anchor)
                        if slot.last_transition_anchor is not None else None),
                }
            instances[rid] = {
                "stream_epoch": instance.stream_epoch,
                "reset_version_anchor": instance.reset_version_anchor,
                "confirmed_watermark": (
                    "OPEN" if instance.confirmed == _CONFIRMINED_OPEN
                    else [instance.confirmed[0], instance.confirmed[1]]),
                "applied_watermark": (
                    None if instance.applied is None
                    else [instance.applied[0], instance.applied[1]]),
                "reset_seen": instance.reset_seen,
                "period_pnl": instance.period_pnl,
                "consecutive_losses": instance.consecutive_losses,
                "position_seq_counter": instance.position_seq_counter,
                "state_registry": sorted(
                    [epoch, decision]
                    for epoch, decision in instance.state_registry),
                "diagnostic_registry": sorted(
                    [epoch, decision, kind]
                    for epoch, decision, kind in instance.diag_registry),
                "slots": slots,
            }
        return {
            "recovery_status": self._recovery_status,
            "position_policy_version":
                self._policy.position_policy_version,
            "position_config_sha256": self._policy.position_config_sha256,
            "journal_count": self._journal.count(),
            "journal_digest": self._journal.digest(),
            "registered_slots": sorted(self._slots),
            "slot_identities": {rid: self._slots[rid].as_dict()
                                for rid in sorted(self._slots)},
            "instances": instances,
        }

    # ------------------------------------------------------------------
    # привязка политики (PD-17; NQ-8; H7.3.1 ТЗ §3.1)
    # ------------------------------------------------------------------
    # H7.3.1 (решение владельца): публичный метод set_policy() НЕ входит
    # в утверждённый публичный API H7.3.1 (PUBLIC_API_AND_DEPENDENCIES §3
    # его не перечисляет) и УДАЛЁН; альтернативный публичный метод с
    # аналогичной функциональностью не вводится. Привязка политики:
    #   * policy фиксируется при конструировании (frozen dataclass;
    #     приватное хранение self._policy — публичного канала мутации
    #     НЕТ; неявное изменение активной policy в обход утверждённого
    #     жизненного цикла невозможно);
    #   * position_config_sha256 постоянен для времени жизни manager'а и
    #     переносится КАЖДЫМ переходом (PD-17; N-22);
    #   * правила PD-17 «смена position_config_sha256 при непустом
    #     state-реестре запрещена» и NQ-8 (окно после подтверждённого
    #     RESET и пустого реестра) исполняются на уровне владельца:
    #     смена конфигурации — КОНСТРУИРОВАНИЕ нового manager'а с новой
    #     политикой (в окне пустого реестра; восстановление — recover()
    #     из собственного журнала; направление/количество для
    #     восстанавливаемых вхождений обязаны резолвиться, иначе
    #     fail-closed). Внутренний механизм смены конфигурации VPM не
    #     требуется: ни одна внутренняя операция не мутирует policy.


# локальный импорт для аннотации (без цикла в рантайме)
from .model import PositionTransition  # noqa: E402


__all__ = ["VirtualPositionManager", "ROUTABLE_SIGNAL_KINDS_FOR_VPM"]
