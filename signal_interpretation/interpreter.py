# signal_interpretation/interpreter.py
# SAMSUNG V4 — STAGE H.7.1. Signal Interpreter — типизированное,
# детерминированное и идемпотентное преобразование DC-1 DecisionEvent
# (H.7.0) в DC-5 SignalRecord (ТЗ H.7.1 §1–§4; архитектурная основа —
# принятые H.6.2 + H.6.2.1; решения владельца V-11=ACCEPT, V-12=A,
# V-9=B обязательны).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# НАЗНАЧЕНИЕ (ТЗ H.7.1 §1): детерминированная интерпретация результата
# Decision Engine БЕЗ изменения его логики. Interpreter получает
# типизированный DC-1 DecisionEvent из decision_stream (H.7.0) и
# формирует типизированный DC-5 SignalRecord по ЗАКРЫТОЙ таблице
# интерпретации v1 (policy.py). Он НЕ вызывает decide(), НЕ обращается
# к DecisionEngine/EventLoop/Dispatcher за исходными решениями, НЕ
# импортирует приватные поля H.6/H.7.0 и НЕ изменяет принятые
# компоненты (ТЗ H.7.1 §3). Интерфейс работает с DC-1, а не добывает
# исходные решения самостоятельно.
#
# ОБРАБОТКА DECISION_ERROR (ТЗ H.7.1 §12, V-12=A): DECISION_ERROR →
# ERROR_SIGNAL — audit/diagnostic результат. Interpreter НЕ
# приостанавливает экземпляр автоматически, НЕ блокирует следующие
# независимые решения, НЕ вводит собственной приостановки и НЕ меняет
# семантику DecisionStateError/RESET (H.6/H.7.0). ERROR_SIGNAL не
# подменяется значением EXIT_REJECTED/NO_SIGNAL.
#
# ИДЕМПОТЕНТНОСТЬ (ТЗ H.7.1 §8): один decision_sha256 порождает не
# более одного SignalRecord в пределах экземпляра и ТЕКУЩЕЙ ЭПОХИ
# (реестр по runtime_instance_id; RESET очищает реестр экземпляра —
# ключи новой эпохи структурно свежие, записи старой эпохи отклоняются
# floor-проверкой S-3/N-14 — «в пределах текущей эпохи»). Повтор —
# InterpreterStateError; ранее созданная запись не изменяется; реестр
# изолирован по runtime_instance_id (одинаковые решения разных
# экземпляров не конфликтуют). signal_sha256 НЕ используется как ключ
# входной идемпотентности (ТЗ §8: только decision_sha256).
#
# RESET (ТЗ H.7.1 §9): DC-2 ResetNotice очищает изменяемый реестр
# идемпотентности ТОЛЬКО указанного runtime_instance_id; другие
# экземпляры не затрагиваются; SignalRecord не удаляются из истории;
# append-only журнал не очищается; фиктивный SignalRecord не
# создаётся. Повтор того же RESET (runtime_instance_id,
# stream_epoch_after — ключ идемпотентности DC-2 [ФАКТ]) —
# идемпотентный no-op + audit-only запись (прецедент повторного
# SuspensionNotice H.7.0). RESET с stream_epoch_after ниже текущего
# floor — InterpreterStateError (внеочередной/устаревший RESET).
#
# ДЕТЕРМИНИЗМ: signal_sha256 — canonical_sha256 identity-payload всех
# полей DC-5, кроме самого signal_sha256 (ТЗ §7); никакой настройки,
# случайности, системного времени; одинаковый DC-1 + одинаковая
# политика → одинаковый SignalRecord.
#
# Только stdlib; никаких I/O, сети, системного времени, случайности.

from __future__ import annotations

from typing import Any, Dict, Mapping, Optional

from validators.canonical import canonical_sha256
from validators.immutability import jsonable_copy

from decision_stream.events import DecisionEvent
from decision_stream.notices import ResetNotice

from .errors import (
    InterpreterError,
    InterpreterEvaluationError,
    InterpreterInputError,
    InterpreterStateError,
)
from .journal import (
    RECORD_KIND_INTERPRETER_EVALUATION_ERROR,
    RECORD_KIND_RESET,
    RECORD_KIND_RESET_REPEAT,
    RECORD_KIND_SIGNAL,
    SignalJournal,
)
from .model import SignalRecord
from .policy import (
    EXIT_STATUS_VALUES,
    ENTRY_STATUS_VALUES,
    INTERPRETATION_POLICY_VERSION,
    check_status_consistency,
    interpret_decision,
)

# Перекрёстно сверяемые поля DC-1 (зеркало checks Reader'а H.7.0;
# DC-1 гарантирует согласованность при конструировании — повторная
# сверка здесь защита глубины, fail-closed).
_ENVELOPE_CHECKS: tuple = (
    "decision_sha256",
    "runtime_instance_id",
    "execution_run_id",
    "instrument_id",
    "event_id",
    "event_type",
    "sequence_number",
    "stream_epoch",
    "state_version_after",
    "decision",
    "decision_config_sha256",
)


def _short(text: str) -> str:
    """Короткий фрагмент диагностики (прецедент _short Reader'а)."""
    return text if len(text) <= 240 else text[:237] + "..."


def _require_processing_timestamp(value: Optional[str]) -> None:
    """processing_timestamp — метка ВЛАДЕЛЬЦА по политике V-9=B:
    непустая строка или None; Interpreter не обращается к системным
    часам (прецедент _require_processing_timestamp H.7.0)."""
    if value is not None and (not isinstance(value, str) or not value):
        raise InterpreterInputError(
            "processing_timestamp: ожидается непустая строка (метка "
            "владельца по политике V-9=B) или None; Interpreter не "
            "обращается к системным часам")


class SignalInterpreter:
    """Signal Interpreter H.7.1 (инфраструктурный, V-11=ACCEPT).

    Принимает DC-1 DecisionEvent (decision_stream H.7.0) и формирует
    DC-5 SignalRecord по неизменяемой политике
    signal_interpretation_policy_v1; обрабатывает DC-2 ResetNotice.
    Ведёт собственный append-only журнал сигналов (SignalJournal).
    Никакой торговой логики: без стратегии, оптимизации, backtest,
    индикаторов, sizing, виртуальных позиций/ордеров, исполнения,
    брокерских операций (ТЗ H.7.1 §15); Interpreter не является Risk
    Gate или Position Manager.

    Конструктор НЕ принимает параметров: настраиваемых торговых
    параметров в H.7.1 не вводится (ТЗ H.7.1 §6); политика v1
    зафиксирована модульной константой и входит в signal_sha256.
    """

    def __init__(self) -> None:
        # --- изменяемые реестры (изоляция по runtime_instance_id) --------
        # decision_sha256 → SignalRecord (в пределах экземпляра и
        # текущей эпохи; очищается RESET'ом экземпляра — ТЗ §8/§9)
        self._processed: Dict[str, Dict[str, SignalRecord]] = {}
        # применённые RESET'ы: (rid → {stream_epoch_after}) — ключ
        # идемпотентности DC-2 [ФАКТ]; история применённых RESET'ов
        # НЕ очищается (повтор RESET — no-op по факту применения)
        self._applied_resets: Dict[str, set] = {}
        # floor эпохи экземпляра = stream_epoch_after последнего
        # применённого RESET (S-3/N-14: записи старой эпохи
        # недостижимы структурно)
        self._epoch_floor: Dict[str, int] = {}
        self._journal = SignalJournal()

    # --- публичные свойства ----------------------------------------------------

    @property
    def journal(self) -> SignalJournal:
        """Append-only журнал сигналов (ТЗ H.7.1 §10)."""
        return self._journal

    # --- чтение состояния (диагностика/тесты) ----------------------------------

    def is_processed(self, runtime_instance_id: str,
                     decision_sha256: str) -> bool:
        """Обрабатывался ли decision_sha256 данным экземпляром
        Interpreter'а в пределах текущей эпохи (после RESET — False)."""
        return decision_sha256 in self._processed.get(
            runtime_instance_id, {})

    def signal_for(self, runtime_instance_id: str,
                   decision_sha256: str) -> Optional[SignalRecord]:
        """Ранее созданный SignalRecord для decision_sha256 (или
        None); объект deep-frozen — возврат НЕ изменяет состояние."""
        return self._processed.get(runtime_instance_id, {}).get(
            decision_sha256)

    def epoch_floor(self, runtime_instance_id: str) -> Optional[int]:
        """Floor эпохи экземпляра (stream_epoch_after последнего
        применённого RESET; None — RESET не наблюдался)."""
        return self._epoch_floor.get(runtime_instance_id)

    def state_snapshot(self) -> Mapping[str, Any]:
        """Детерминированный снимок состояния (диагностика/тесты;
        JSON-безопасный, отсортированный; зеркала снимков H.3/H.6)."""
        instances: Dict[str, Any] = {}
        for rid in sorted(set(self._processed) | set(self._epoch_floor)
                          | set(self._applied_resets)):
            processed = self._processed.get(rid, {})
            instances[rid] = {
                "processed": {
                    sha: record.signal_sha256
                    for sha, record in sorted(processed.items())
                },
                "epoch_floor": self._epoch_floor.get(rid),
                "applied_resets": sorted(
                    self._applied_resets.get(rid, set())),
            }
        return {
            "interpretation_policy_version":
                INTERPRETATION_POLICY_VERSION,
            "instances": instances,
            "journal_count": self._journal.count(),
            "journal_digest": self._journal.digest(),
        }

    # --- интерпретация ----------------------------------------------------------

    def interpret(self, event: DecisionEvent, *,
                  processing_timestamp: Optional[str] = None) -> \
            SignalRecord:
        """Интерпретация ОДНОГО DC-1 DecisionEvent в DC-5 SignalRecord
        (ТЗ H.7.1 §4–§5).

        Fail-closed: некорректный или противоречивый вход отклоняется
        ДО любых мутаций состояния (реестр, журнал, floor не
        изменяются при отказе). Повтор decision_sha256 —
        InterpreterStateError (ТЗ §8). DECISION_ERROR → ERROR_SIGNAL
        — обычный audit/diagnostic результат, приостановки нет
        (V-12=A, ТЗ §12).
        """
        # --- 1. типовые проверки входа (InterpreterInputError) -----------
        if not isinstance(event, DecisionEvent):
            raise InterpreterInputError(
                f"event обязан быть DC-1 DecisionEvent "
                f"(decision_stream H.7.0); получено "
                f"{type(event).__name__}")
        _require_processing_timestamp(processing_timestamp)
        rid = event.runtime_instance_id

        # --- 2. изоляция эпохи (S-3/N-14; ТЗ §8 «в пределах … текущей
        #        эпохи») -----------------------------------------------------
        floor = self._epoch_floor.get(rid)
        if floor is not None and event.stream_epoch < floor:
            raise InterpreterStateError(
                f"запись старой эпохи потока: stream_epoch="
                f"{event.stream_epoch} ниже floor {floor} экземпляра "
                f"{rid!r} (после RESET обрабатываются только записи "
                "текущей эпохи; S-3/N-14; fail-closed)")

        # --- 3. идемпотентность (ТЗ §8) -----------------------------------
        existing = self._processed.get(rid, {}).get(event.decision_sha256)
        if existing is not None:
            raise InterpreterStateError(
                f"повторная интерпретация уже обработанного решения: "
                f"decision_sha256={event.decision_sha256!r} уже "
                f"порождён SignalRecord {existing.signal_sha256!r} в "
                f"пределах экземпляра {rid!r} и текущей эпохи (ТЗ "
                "H.7.1 §8: один decision_sha256 — не более одного "
                "SignalRecord; ранее созданная запись не изменяется)")

        # --- 4. сборка SignalRecord (все проверки ДО мутаций) -------------
        signal = self._assemble(event, rid)

        # --- 5. мутации состояния (только после успешной сборки) ----------
        self._processed.setdefault(rid, {})[event.decision_sha256] = signal
        self._journal.append(
            kind=RECORD_KIND_SIGNAL,
            runtime_instance_id=rid,
            payload=signal.as_dict(),
            processing_timestamp=processing_timestamp,
        )
        return signal

    def _assemble(self, event: DecisionEvent, rid: str) -> SignalRecord:
        """Сборка SignalRecord из DC-1 по политике v1 (без мутаций
        состояния). Все отказы — типизированные; неожиданный дефект
        сборки изолируется диагностической audit-only записью и
        InterpreterEvaluationError (прецедент DECISION_ERROR/P-24)."""
        try:
            return self._assemble_inner(event, rid)
        except InterpreterError:
            raise
        except Exception as exc:   # защита глубины: неожиданный дефект
            self._append_evaluation_diagnostic(
                phase="interpret", runtime_instance_id=rid, exc=exc)
            raise InterpreterEvaluationError(
                f"дефект сборки SignalRecord для "
                f"decision_sha256={event.decision_sha256!r}: "
                f"{type(exc).__name__}: {_short(str(exc))} "
                "(изолируется на уровне ОДНОГО элемента; прецедент "
                "DECISION_ERROR/P-24)") from exc

    def _assemble_inner(self, event: DecisionEvent, rid: str) -> \
            SignalRecord:
        result = event.result
        if not isinstance(result, Mapping):
            raise InterpreterStateError(
                "DC-1 DecisionEvent.result: ожидается Mapping (полный "
                "DecisionResult.as_dict(); fail-closed)")

        # --- согласованность конверта и result (зеркало P-23; защита
        #     глубины поверх гарантий DC-1) --------------------------------
        for field_name in _ENVELOPE_CHECKS:
            if field_name not in result:
                raise InterpreterStateError(
                    f"DC-1: result не содержит поле {field_name!r} "
                    "(полный DecisionResult.as_dict() обязателен; "
                    "fail-closed)")
            if result[field_name] != getattr(event, field_name):
                raise InterpreterStateError(
                    f"DC-1: расхождение конверта и результата: "
                    f"{field_name} конверта "
                    f"{getattr(event, field_name)!r} ≠ "
                    f"result.{field_name} {result[field_name]!r} "
                    "(зеркало P-23 fail-closed)")

        # --- части результата (полный result обязателен) ------------------
        if "entry_part" not in result or "exit_part" not in result:
            raise InterpreterStateError(
                "DC-1: result не содержит entry_part/exit_part (полный "
                "DecisionResult.as_dict() обязателен; зеркальная "
                "перекрёстная проверка Reader'а H.7.0; fail-closed)")
        entry_part = result["entry_part"]
        exit_part = result["exit_part"]
        if not isinstance(entry_part, Mapping):
            self._append_evaluation_diagnostic(
                phase="entry_part_shape", runtime_instance_id=rid,
                detail=f"entry_part: {type(entry_part).__name__}")
            raise InterpreterEvaluationError(
                f"дефект сборки: result.entry_part не Mapping "
                f"({type(entry_part).__name__}; зеркальный прецедент "
                "Reader'а H.7.0 — повреждённая структура изолируется "
                "как дефект сборки ОДНОГО элемента)")
        if not isinstance(exit_part, Mapping):
            self._append_evaluation_diagnostic(
                phase="exit_part_shape", runtime_instance_id=rid,
                detail=f"exit_part: {type(exit_part).__name__}")
            raise InterpreterEvaluationError(
                f"дефект сборки: result.exit_part не Mapping "
                f"({type(exit_part).__name__}; зеркальный прецедент "
                "Reader'а H.7.0 — повреждённая структура изолируется "
                "как дефект сборки ОДНОГО элемента)")
        if "status" not in entry_part or "status" not in exit_part:
            raise InterpreterStateError(
                "DC-1: result.entry_part/exit_part не содержат status "
                "(полный DecisionResult.as_dict() обязателен; "
                "fail-closed)")

        # --- закрытые словари статусов (ТЗ §11) ---------------------------
        entry_status = entry_part["status"]
        exit_status = exit_part["status"]
        if entry_status not in ENTRY_STATUS_VALUES:
            raise InterpreterInputError(
                f"entry_status {entry_status!r} вне закрытого набора "
                f"{list(ENTRY_STATUS_VALUES)} [ФАКТ EntryPartStatus "
                "H.6] (ТЗ H.7.1 §11: соответствие закрытым словарям)")
        if exit_status not in EXIT_STATUS_VALUES:
            raise InterpreterInputError(
                f"exit_status {exit_status!r} вне закрытого набора "
                f"{list(EXIT_STATUS_VALUES)} [ФАКТ ExitPartStatus "
                "H.6] (ТЗ H.7.1 §11: соответствие закрытым словарям)")

        # --- score/threshold (перенос без изменения; ТЗ §4/§6) ------------
        if "score" not in result or "threshold" not in result:
            raise InterpreterStateError(
                "DC-1: result не содержит score/threshold (полный "
                "DecisionResult.as_dict() обязателен; fail-closed)")
        score = result["score"]
        threshold = result["threshold"]
        for name, value in (("score", score), ("threshold", threshold)):
            if value is None:
                continue
            if isinstance(value, bool) or \
                    not isinstance(value, (int, float)):
                raise InterpreterInputError(
                    f"result.{name}: ожидается конечное число или None "
                    f"(переносится без изменения — ТЗ H.7.1 §4/§6); "
                    f"получено {value!r}")

        # --- ЗАКРЫТАЯ таблица интерпретации v1 (ТЗ §5) --------------------
        signal_kind = interpret_decision(event.decision)

        # --- согласованность decision ↔ статусы ↔ причины exit-части
        #     (DC-5: StateError; Q-7 — зеркало build_decision_result H.6,
        #     целевая коррекция H.7.1.1) -----------------------------------
        check_status_consistency(
            event.decision, entry_status, exit_status,
            exit_reasons=exit_part.get("reasons"))

        # --- сборка DC-5 (родословная — verbatim из DC-1; strength_basis
        #     v1 = None; ТЗ §4) ------------------------------------------------
        payload = {
            "decision_sha256": event.decision_sha256,
            "interpretation_policy_version":
                INTERPRETATION_POLICY_VERSION,
            "runtime_instance_id": event.runtime_instance_id,
            "execution_run_id": event.execution_run_id,
            "instrument_id": event.instrument_id,
            "event_id": event.event_id,
            "event_type": event.event_type,
            "sequence_number": event.sequence_number,
            "stream_epoch": event.stream_epoch,
            "state_version_after": event.state_version_after,
            "signal_kind": signal_kind,
            "entry_status": entry_status,
            "exit_status": exit_status,
            "score": score,
            "threshold": threshold,
            "strength_basis": None,
            "decision_config_sha256": event.decision_config_sha256,
        }
        signal_sha256 = canonical_sha256(jsonable_copy(payload))
        return SignalRecord(signal_sha256=signal_sha256, **payload)

    # --- RESET (ТЗ §9) -----------------------------------------------------------

    def apply_reset(self, notice: ResetNotice, *,
                    processing_timestamp: Optional[str] = None) -> None:
        """Обработка DC-2 ResetNotice (ТЗ H.7.1 §9).

        Очищает реестр идемпотентности ТОЛЬКО указанного
        runtime_instance_id; фиксирует floor эпохи
        (stream_epoch_after); другие экземпляры не затрагиваются;
        SignalRecord и журнал сохраняются (append-only); фиктивный
        SignalRecord не создаётся. Повтор того же RESET
        (runtime_instance_id, stream_epoch_after) — идемпотентный
        no-op + audit-only запись (прецедент повторного
        SuspensionNotice H.7.0)."""
        if not isinstance(notice, ResetNotice):
            raise InterpreterInputError(
                f"notice обязан быть DC-2 ResetNotice "
                f"(decision_stream H.7.0); получено "
                f"{type(notice).__name__}")
        _require_processing_timestamp(processing_timestamp)
        rid = notice.runtime_instance_id
        epoch_after = notice.stream_epoch_after

        # внеочередной/устаревший RESET — fail-closed (S-3)
        floor = self._epoch_floor.get(rid)
        if floor is not None and epoch_after < floor:
            raise InterpreterStateError(
                f"устаревший RESET: stream_epoch_after={epoch_after} "
                f"ниже floor {floor} экземпляра {rid!r} (внеочередной "
                "RESET отклоняется; S-3; fail-closed)")

        # повтор того же RESET — идемпотентный no-op + audit-only запись
        if epoch_after in self._applied_resets.get(rid, set()):
            self._journal.append(
                kind=RECORD_KIND_RESET_REPEAT,
                runtime_instance_id=rid,
                payload={
                    "reset": notice.as_dict(),
                    "observation": "repeat_noop",
                },
                processing_timestamp=processing_timestamp,
            )
            return

        # применение RESET: очистка реестра ТОЛЬКО этого экземпляра
        cleared = len(self._processed.get(rid, {}))
        self._processed.pop(rid, None)
        self._epoch_floor[rid] = epoch_after
        self._applied_resets.setdefault(rid, set()).add(epoch_after)
        self._journal.append(
            kind=RECORD_KIND_RESET,
            runtime_instance_id=rid,
            payload={
                "reset": notice.as_dict(),
                "cleared_decisions": cleared,
            },
            processing_timestamp=processing_timestamp,
        )

    # --- служебное --------------------------------------------------------------

    def _append_evaluation_diagnostic(self, *, phase: str,
                                      runtime_instance_id: Optional[str],
                                      exc: Optional[Exception] = None,
                                      detail: Optional[str] = None) -> \
            None:
        """Изоляция дефекта сборки ОДНОГО элемента (прецедент
        DECISION_ERROR): диагностическая audit-only запись; обработка
        независимых последующих элементов продолжается. StateError НЕ
        маскируется (в этот метод не попадает)."""
        payload = {
            "phase": phase,
            "runtime_instance_id": runtime_instance_id,
            "error_class": (type(exc).__name__ if exc is not None
                            else "InterpreterEvaluationError"),
            "detail": _short(str(exc)) if exc is not None else detail,
        }
        self._journal.append(
            kind=RECORD_KIND_INTERPRETER_EVALUATION_ERROR,
            runtime_instance_id=runtime_instance_id,
            payload=payload,
        )
