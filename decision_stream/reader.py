# decision_stream/reader.py
# SAMSUNG V4 — STAGE H.7.0. Decision Stream Reader — типизированное,
# детерминированное и идемпотентное потребление результатов Decision
# Engine H.6 и записей его журнала (ТЗ H.7.0; архитектурная основа —
# принятые H.6.2 + H.6.2.1; решения владельца V-8=A, V-9=B, V-12=A,
# V-11=ACCEPT обязательны).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# ДВА РЕЖИМА (ТЗ H.7.0 §3):
#   A. INLINE consumption — приём фактически обработанных данных:
#      RuntimeEvent; DispatchOutcome H.5; DecisionResult или None;
#      публичный DecisionEngine H.6; информация о DecisionStateError,
#      если она возникла при вызове decide(). Reader НЕ вызывает
#      decide() самостоятельно и НЕ запускает EventLoop.
#   B. Journal replay — повторное чтение существующего DecisionJournal
#      через ПУБЛИЧНЫЕ методы all_records(); journal_for(
#      runtime_instance_id); digest() / digest_for(). Обращение к
#      приватному _records и другим приватным полям H.6/H.5 запрещено.
#
# ОБА режима формируют согласованные типизированные записи DC-1…DC-4.
# Повторное чтение уже обработанных записей не создаёт повторных
# элементов:
#   * replay-путь — курсоры чтения (global_cursor по all_records();
#     курсор по экземпляру для journal_for-пути, очищаемый RESET'ом
#     экземпляра и восстанавливаемый лениво по отпечаткам) + реестр
#     отпечатков обработанных записей источника;
#   * привязка replay к ОБЪЕКТУ-источнику (H.7.0.1): первый вызов
#     replay()/replay_instance() привязывает Reader к конкретному
#     ОБЪЕКТУ DecisionJournal (сравнение ссылок `is`; НЕ digest, НЕ
#     содержимое, НЕ длина — append-only журнал закономерно растёт,
#     а равный по содержимому другой объект отклоняется так же);
#     последующие вызовы replay()/replay_instance() обязаны использовать
#     тот же объект-источник — другой объект журнала отклоняется
#     ReaderInputError'ом ДО обработки и продвижения курсоров;
#     привязка — состояние уровня Reader'а и RESET'ом отдельного
#     экземпляра не очищается; техническая идентичность объекта НЕ
#     входит в хеши, DC-1…DC-4 и записи журнала Reader'а;
#   * переключение INLINE ↔ JOURNAL — общие реестры выданных
#     (decision_sha256 / (rid, stream_epoch_after) / причины
#     приостановки / ключи delivery_failure / ключи cadence): запись,
#     уже выданная через другой режим, пропускается БЕЗ повторной
#     выдачи (история выданных decision_sha256/RESET-эпох —
#     append-only и RESET'ом не очищается);
#   * повтор УЖЕ ВЫДАННОГО решения через INLINE-вход (новый вызов
#     consume() с тем же decision_sha256) — отказ с диагностикой и
#     ЛОКАЛЬНОЙ приостановкой соответствующего экземпляра Reader'а
#     (зеркало P-19; это НЕ команда на изменение DecisionEngine
#     или H.3).
#
# IDENTITY (ТЗ H.7.0 §5): сервисные записи H.6 могут не содержать
# execution_run_id/instrument_id — Reader разрешает их ТОЛЬКО через
# явно переданную владельцем привязку runtime_instance_id → instance /
# RunSpec. Запрещено угадывать identity, подставлять фиктивные
# значения, использовать инструмент другого экземпляра, молча
# пропускать неизвестную привязку. Неизвестная/неоднозначная привязка
# — fail-closed ошибка с диагностикой. Для DeliveryFailureNotice с
# NO_INSTANCE_FOR_KEY runtime_instance_id сохраняется nullable (DC-4).
# DC-1 берёт execution_run_id/instrument_id ИЗ РЕЗУЛЬТАТА [ФАКТ];
# привязка сверяется с ними (расхождение — расстройка).
#
# RESET (ТЗ H.7.0 §6): очищает изменяемые реестры и курсоры
# КОНКРЕТНОГО экземпляра; переводит Reader на новую эпоху
# (reader_epoch + 1, floor эпохи = stream_epoch_after); сохраняет всю
# append-only историю; не очищает историю других экземпляров.
# Существующая семантика DecisionStateError H.6 сохраняется без
# изменений.
#
# ВРЕМЯ (ТЗ H.7.0 §7; V-9=B; уточнение H.7.0.1): event_time — только
# из исходного события; processing_timestamp — допускается как
# отдельное не-identity поле на границе потребления (передаётся
# владельцем), не участвует в decision_sha256, identity и хешах
# записей Reader'а. ЗАПИСИ ЖУРНАЛА H.6 (DecisionJournal) НЕ СОДЕРЖАТ
# поля processing_timestamp [ФАКТ decision_journal.py] — при replay
# оно НЕ восстанавливается из источника: в записях Reader'а
# сохраняется ТОЛЬКО явно переданная владельцем метка ДАННОГО вызова
# replay()/replay_instance() либо None. Reader никогда не генерирует
# системное время.
#
# БЕЗОПАСНОСТЬ (ТЗ H.7.0 §10): только stdlib и публичные API принятых
# компонентов; никаких lifecycle-вызовов H.3/H.5; никаких приватных
# полей; никаких сигналов/позиций/ордеров; никаких сетевых,
# брокерских, файловых, внешних I/O-операций; никакого системного
# времени в вычислительной логике; Reader — инфраструктура чтения и
# доставки результатов, не торговый компонент.

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Mapping, Optional, Tuple

from validators.canonical import canonical_sha256
from validators.immutability import jsonable_copy

from decision_engine.decision_engine import DecisionEngine
from decision_engine.decision_journal import (
    DecisionJournal,
    H5_DELIVERY_REASON_CODES,
)
from decision_engine.decision_model import DecisionResult
from decision_engine.errors import DecisionStateError
from runtime_orchestration.dispatcher import DispatchOutcome
from runtime_orchestration.run_registry import RunSpec
from strategy_runtime.events import RuntimeEvent

from .errors import (
    ReaderConfigError,
    ReaderEvaluationError,
    ReaderInputError,
    ReaderStateError,
)
from .events import (
    DECISION_KIND_VALUES,
    SOURCE_INLINE,
    SOURCE_JOURNAL,
    DecisionEvent,
)
from .journal import (
    RECORD_KIND_CADENCE_NOT_SELECTED,
    RECORD_KIND_DECISION,
    RECORD_KIND_DELIVERY_FAILURE,
    RECORD_KIND_READER_EVALUATION_ERROR,
    RECORD_KIND_RESET,
    RECORD_KIND_SUSPENSION,
    RECORD_KIND_SUSPENSION_OBSERVATION,
    ReaderJournal,
)
from .notices import (
    RESET_TRIGGER_API,
    RESET_TRIGGER_EVENT,
    SUSPENSION_ORIGIN_DECIDE_RAISED,
    SUSPENSION_ORIGIN_STATE_FLAG,
    DeliveryFailureNotice,
    ResetNotice,
    SuspensionNotice,
)

# ЗАКРЫТЫЙ словарь причин доставки H.5 — единый источник из принятого
# decision_engine (никаких локальных копий словаря).
_H5_REASON_CODES = H5_DELIVERY_REASON_CODES

# kind записей журнала H.6 с решением (kind записи = значение закрытой
# таксономии Q-6 [ФАКТ decision_journal.py:43-61]).
DECISION_RECORD_KINDS = frozenset(DECISION_KIND_VALUES)

# kind сервисных записей журнала H.6 (ТЗ §3B: все ЧЕТЫРЕ вида записей;
# [ФАКТ decision_journal.py:37-41]).
H6_RECORD_KIND_CADENCE = "cadence_not_selected"
H6_RECORD_KIND_RESET = "reset"
H6_RECORD_KIND_DELIVERY_FAILURE = "delivery_failure"

_H6_KIND_TO_STREAM: Dict[str, str] = {
    H6_RECORD_KIND_CADENCE: RECORD_KIND_CADENCE_NOT_SELECTED,
    H6_RECORD_KIND_RESET: RECORD_KIND_RESET,
    H6_RECORD_KIND_DELIVERY_FAILURE: RECORD_KIND_DELIVERY_FAILURE,
}
for _kind in DECISION_RECORD_KINDS:
    _H6_KIND_TO_STREAM[_kind] = RECORD_KIND_DECISION

_MAX_DIAGNOSTIC_LENGTH = 400


@dataclass(frozen=True)
class InstanceBinding:
    """Явная привязка владельца: runtime_instance_id → identity прогона.

    Удобная форма для glue-кода; эквивалентна передаче объекта
    экземпляра с публичными свойствами runtime_instance_id/
    instrument_id/execution_run_id (прецедент FakeInstance H.6)."""

    runtime_instance_id: str
    instrument_id: str
    execution_run_id: str

    def __post_init__(self) -> None:
        for field_name in ("runtime_instance_id", "instrument_id",
                           "execution_run_id"):
            value = getattr(self, field_name)
            if not isinstance(value, str) or not value:
                raise ReaderConfigError(
                    f"InstanceBinding.{field_name}: ожидается непустая "
                    f"строка; получено {value!r}")


class _Binding:
    """Нормализованная привязка (внутреннее представление)."""

    __slots__ = ("execution_run_id", "instrument_id", "form")

    def __init__(self, *, execution_run_id: str,
                 instrument_id: Optional[str], form: str) -> None:
        self.execution_run_id = execution_run_id
        self.instrument_id = instrument_id
        self.form = form


def _normalize_binding(key: str, value: Any) -> _Binding:
    """Нормализация привязки владельца (fail-closed, ТЗ §5).

    Допустимые формы: объект-экземпляр с публичными свойствами
    runtime_instance_id/instrument_id/execution_run_id (H.3
    RuntimeInstance, InstanceBinding, duck-typed); RunSpec H.5 —
    разрешает execution_run_id (instrument_id у RunSpec отсутствует
    [ФАКТ run_registry.py:108-127] — сервисные записи, требующие
    instrument_id, отклоняются с диагностикой; передайте привязку
    экземпляра)."""
    if not isinstance(key, str) or not key:
        raise ReaderConfigError(
            f"ключ привязки обязан быть непустой строкой; получено "
            f"{key!r}")
    if isinstance(value, RunSpec):
        if not isinstance(value.execution_run_id, str) or \
                not value.execution_run_id:
            raise ReaderConfigError(
                f"привязка {key!r}: RunSpec.execution_run_id обязан "
                "быть непустой строкой")
        return _Binding(execution_run_id=value.execution_run_id,
                        instrument_id=None, form="run_spec")
    if isinstance(value, InstanceBinding):
        if value.runtime_instance_id != key:
            raise ReaderConfigError(
                f"привязка: ключ {key!r} не равен runtime_instance_id "
                f"{value.runtime_instance_id!r} (fail-closed: "
                "расхождение ключа и identity — прецедент "
                "EventDispatcher H.5)")
        return _Binding(execution_run_id=value.execution_run_id,
                        instrument_id=value.instrument_id,
                        form="instance")
    if all(hasattr(value, attribute) for attribute in
           ("runtime_instance_id", "instrument_id",
            "execution_run_id")):
        if value.runtime_instance_id != key:
            raise ReaderConfigError(
                f"привязка: ключ {key!r} не равен runtime_instance_id "
                f"{value.runtime_instance_id!r} (fail-closed: "
                "расхождение ключа и identity)")
        execution_run_id = value.execution_run_id
        instrument_id = value.instrument_id
        if not isinstance(execution_run_id, str) or not execution_run_id:
            raise ReaderConfigError(
                f"привязка {key!r}: execution_run_id обязан быть "
                f"непустой строкой; получено {execution_run_id!r}")
        if not isinstance(instrument_id, str) or not instrument_id:
            raise ReaderConfigError(
                f"привязка {key!r}: instrument_id обязан быть непустой "
                f"строкой; получено {instrument_id!r}")
        return _Binding(execution_run_id=execution_run_id,
                        instrument_id=instrument_id, form="instance")
    raise ReaderConfigError(
        f"неизвестная форма привязки для {key!r}: ожидается "
        "объект-экземпляр (публичные runtime_instance_id/"
        "instrument_id/execution_run_id), InstanceBinding или RunSpec")


def _short(text: str) -> str:
    return text if len(text) <= _MAX_DIAGNOSTIC_LENGTH else \
        text[:_MAX_DIAGNOSTIC_LENGTH] + "…"


class DecisionStreamReader:
    """Reader потока решений H.6 (инфраструктурный, V-8=A).

    Публикует типизированный поток DC-1 DecisionEvent, DC-2
    ResetNotice, DC-3 SuspensionNotice, DC-4 DeliveryFailureNotice;
    ведёт собственный append-only журнал потребления (ReaderJournal).
    Никакой интерпретации, никакого состояния позиции, никаких
    lifecycle-вызовов, никакой фильтрации по «важности» решения.
    """

    def __init__(self, *, bindings: Optional[Mapping[str, Any]] = None) \
            -> None:
        if bindings is not None and not isinstance(bindings, Mapping):
            raise ReaderConfigError(
                "bindings обязан быть отображением "
                "{runtime_instance_id: instance/RunSpec/"
                "InstanceBinding}")
        self._bindings: Dict[str, _Binding] = {}
        # Детерминированный порядок обхода по КЛЮЧУ (сортировка пар
        # целиком сравнивала бы значения и ломала бы защитную проверку
        # неоднозначности привязок TypeError'ом для неупорядочиваемых
        # объектов-экземпляров).
        for key, value in sorted((bindings or {}).items(),
                                 key=lambda item: item[0]):
            normalized = _normalize_binding(key, value)
            existing = self._bindings.get(key)
            if existing is not None and (
                    existing.execution_run_id
                    != normalized.execution_run_id
                    or existing.instrument_id
                    != normalized.instrument_id):
                raise ReaderConfigError(
                    f"неоднозначная привязка runtime_instance_id "
                    f"{key!r}: {existing.execution_run_id!r}/"
                    f"{existing.instrument_id!r} и "
                    f"{normalized.execution_run_id!r}/"
                    f"{normalized.instrument_id!r} (fail-closed: "
                    "identity экземпляра не угадывается)")
            self._bindings[key] = normalized

        self._journal = ReaderJournal()
        # --- изменяемые реестры (изоляция по runtime_instance_id) --------
        self._issued: Dict[str, Dict[str, Tuple[Any, ...]]] = {}
        self._issued_resets: Dict[str, set] = {}
        self._suspension_issued: Dict[str, set] = {}
        self._cadence_seen: Dict[str, set] = {}
        self._issued_failures: Dict[Tuple, bool] = {}
        self._reader_suspended: Dict[str, str] = {}
        self._reader_epoch: Dict[str, int] = {}
        self._epoch_floor: Dict[str, int] = {}
        # append-only ИСТОРИЯ выданного (RESET'ом не очищается; служит
        # для распознавания «уже обработанного» при повторном чтении)
        self._issued_history: Dict[str, set] = {}
        self._reset_history: Dict[str, set] = {}
        # --- курсоры чтения журнала ---------------------------------------
        self._global_cursor: Optional[int] = None
        self._instance_cursor: Dict[str, int] = {}
        self._consumed_source: set = set()
        # Привязка replay к ОБЪЕКТУ-источнику (H.7.0.1): устанавливается
        # первым вызовом replay()/replay_instance(); сравнение ссылок
        # (`is`); RESET отдельного экземпляра её НЕ очищает (состояние
        # уровня Reader'а); техническая идентичность объекта в хеши и
        # выходные контракты не входит.
        self._replay_source: Optional[DecisionJournal] = None

    # --- публичные свойства ----------------------------------------------------

    @property
    def journal(self) -> ReaderJournal:
        """Append-only журнал потребления (ТЗ H.7.0 §8)."""
        return self._journal

    def binding_for(self, runtime_instance_id: str) -> \
            Optional[Tuple[str, Optional[str]]]:
        """Нормализованная привязка экземпляра (диагностика/тесты)."""
        binding = self._bindings.get(runtime_instance_id)
        if binding is None:
            return None
        return binding.execution_run_id, binding.instrument_id

    def is_suspended(self, runtime_instance_id: str) -> bool:
        """ЛОКАЛЬНАЯ приостановка экземпляра Reader'а (не H.6/H.3)."""
        return runtime_instance_id in self._reader_suspended

    def suspension_reason(self, runtime_instance_id: str) -> \
            Optional[str]:
        return self._reader_suspended.get(runtime_instance_id)

    def reader_epoch(self, runtime_instance_id: str) -> int:
        """Номер эпохи Reader'а экземпляра (+1 на каждый RESET)."""
        return self._reader_epoch.get(runtime_instance_id, 0)

    def epoch_floor(self, runtime_instance_id: str) -> int:
        """stream_epoch_after последнего обработанного RESET
        экземпляра (записи с stream_epoch меньше floor принадлежат
        старой эпохе потока)."""
        return self._epoch_floor.get(runtime_instance_id, 0)

    def global_cursor(self) -> Optional[int]:
        """Позиция чтения в all_records() источника (None — источник
        ещё не открывался)."""
        return self._global_cursor

    def instance_cursor(self, runtime_instance_id: str) -> int:
        """Курсор journal_for-пути экземпляра (0 — записи не
        открывались этим путём)."""
        return self._instance_cursor.get(runtime_instance_id, 0)

    def consumed_source_records(self) -> int:
        """Число обработанных записей источника (отпечатки)."""
        return len(self._consumed_source)

    def source_digest(self, journal: DecisionJournal) -> \
            Mapping[str, Any]:
        """Digest источника через ПУБЛИЧНЫЕ digest()/digest_for() H.6
        (диагностика/сверка воспроизводимости; ТЗ §3B)."""
        if not isinstance(journal, DecisionJournal):
            raise ReaderInputError(
                "source_digest принимает только DecisionJournal (H.6)")
        per_instance = {
            record.get("runtime_instance_id"): journal.digest_for(
                record.get("runtime_instance_id"))
            for record in journal.all_records()
            if record.get("runtime_instance_id") is not None
        }
        return {
            "digest": journal.digest(),
            "digest_for": dict(sorted(per_instance.items())),
        }

    def reader_state_snapshot(self) -> Mapping[str, Any]:
        """Детерминированный снимок состояния Reader'а (диагностика/
        тесты; прецедент DecisionState.snapshot())."""
        instances: Dict[str, Any] = {}
        keys = sorted(set(self._bindings)
                      | set(self._reader_epoch)
                      | set(self._reader_suspended)
                      | set(self._issued)
                      | set(self._issued_resets)
                      | set(self._suspension_issued)
                      | set(self._cadence_seen)
                      | set(self._epoch_floor)
                      | set(self._instance_cursor))
        for rid in keys:
            instances[rid] = {
                "reader_epoch": self._reader_epoch.get(rid, 0),
                "epoch_floor": self._epoch_floor.get(rid, 0),
                "suspended": rid in self._reader_suspended,
                "suspension_reason": self._reader_suspended.get(rid),
                "issued_decisions": sorted(self._issued.get(rid, {})),
                "issued_resets": sorted(self._issued_resets.get(rid, ())),
                "suspension_reasons_issued": sorted(
                    self._suspension_issued.get(rid, ())),
                "cadence_seen": sorted(
                    repr(key) for key in self._cadence_seen.get(rid, ())),
                "instance_cursor": self._instance_cursor.get(rid, 0),
            }
        return {
            "global_cursor": self._global_cursor,
            "consumed_source_records": len(self._consumed_source),
            "replay_source_bound": self._replay_source is not None,
            "instances": instances,
        }

    # --- приостановка/ошибки состояния -----------------------------------------

    def _check_reader_not_suspended(self, runtime_instance_id: str) -> \
            None:
        """Блокировка обработки при ЛОКАЛЬНОЙ приостановке Reader'а
        (решения/отказы доставки). RESET НЕ блокируется — он
        единственный механизм снятия приостановки."""
        if self.is_suspended(runtime_instance_id):
            raise ReaderStateError(
                f"Reader экземпляра {runtime_instance_id!r} приостановлен "
                f"(локальная приостановка Reader'а): "
                f"{self.suspension_reason(runtime_instance_id)!r}; "
                "снятие — только через обработку ResetNotice этого "
                "экземпляра (внешний RESET владельца)")

    def _fail_state(self, runtime_instance_id: Optional[str],
                    message: str) -> None:
        """ReaderStateError + ЛОКАЛЬНАЯ приостановка экземпляра
        Reader'а (идемпотентно по причине — прецедент
        _suspend_on_state_error H.6). Это НЕ команда на изменение
        DecisionEngine или H.3; снимается только ResetNotice."""
        if runtime_instance_id is not None and \
                runtime_instance_id not in self._reader_suspended:
            self._reader_suspended[runtime_instance_id] = message
        raise ReaderStateError(message)

    def _append_evaluation_diagnostic(self, *, kind_phase: str,
                                      runtime_instance_id: Optional[str],
                                      exc: Exception,
                                      processing_timestamp: Optional[str],
                                      event_time: Optional[str] = None) \
            -> None:
        """Изоляция дефекта сборки ОДНОГО элемента (прецедент
        DECISION_ERROR): диагностическая audit-only запись; обработка
        независимых последующих элементов продолжается. StateError НЕ
        маскируется (в этот метод не попадает — перехват только
        ReaderEvaluationError и общих Exception)."""
        payload = {
            "phase": kind_phase,
            "runtime_instance_id": runtime_instance_id,
            "error_class": type(exc).__name__,
            "detail": _short(str(exc)),
        }
        self._journal.append(
            kind=RECORD_KIND_READER_EVALUATION_ERROR,
            source=SOURCE_INLINE if kind_phase == "consume"
            else SOURCE_JOURNAL,
            runtime_instance_id=runtime_instance_id,
            payload=payload,
            event_time=event_time,
            processing_timestamp=processing_timestamp,
        )

    # --- служебные проверки входа ----------------------------------------------

    @staticmethod
    def _require_processing_timestamp(value: Optional[str]) -> None:
        if value is not None and (
                not isinstance(value, str) or not value):
            raise ReaderInputError(
                "processing_timestamp: ожидается непустая строка "
                "(метка владельца по политике V-9=B) или None; Reader "
                "не обращается к системным часам")

    def _require_known_instance(self, runtime_instance_id: str) -> \
            _Binding:
        """Единственное требование для decision-записей: экземпляр
        обязан быть известен через явную привязку владельца
        (fail-closed: неизвестная привязка не пропускается молча)."""
        binding = self._bindings.get(runtime_instance_id)
        if binding is None:
            raise ReaderInputError(
                f"неизвестная привязка runtime_instance_id "
                f"{runtime_instance_id!r}: identity потребления "
                "разрешается ТОЛЬКО через явно переданную владельцем "
                "привязку; молча пропустить неизвестную привязку "
                "запрещено (ТЗ H.7.0 §5, fail-closed)")
        return binding

    def _require_full_binding(self, runtime_instance_id: str) -> _Binding:
        """Требование для СЕРВИСНЫХ записей: identity
        (execution_run_id/instrument_id) разрешается только через
        полную привязку экземпляра."""
        binding = self._require_known_instance(runtime_instance_id)
        if binding.instrument_id is None:
            raise ReaderInputError(
                f"привязка {runtime_instance_id!r} (RunSpec) не "
                "разрешает instrument_id: сервисные записи требуют "
                "identity прогона; передайте привязку экземпляра "
                "(instance/InstanceBinding) вместо RunSpec")
        return binding

    def _check_event_matches_binding(self, event: RuntimeEvent,
                                     binding: _Binding,
                                     runtime_instance_id: str) -> None:
        if event.instrument_id != binding.instrument_id or \
                event.execution_run_id != binding.execution_run_id:
            raise ReaderInputError(
                f"событие {event.event_id!r} (instrument="
                f"{event.instrument_id!r}, run="
                f"{event.execution_run_id!r}) не соответствует "
                f"привязке экземпляра {runtime_instance_id!r} "
                f"(instrument={binding.instrument_id!r}, run="
                f"{binding.execution_run_id!r}) (прецедент "
                "_check_input_consistency H.6)")

    def _check_stale_epoch(self, runtime_instance_id: str,
                           stream_epoch: Any) -> None:
        """Защита глубины: записи старой эпохи потока после RESET
        структурно недостижимы (прецедент OutOfOrderEvent H.3 / N-14).
        Повреждённый тип поля — тоже расстройка (StateError, не
        маскируется в ReaderEvaluationError)."""
        if isinstance(stream_epoch, bool) or \
                not isinstance(stream_epoch, int):
            self._fail_state(
                runtime_instance_id,
                f"повреждённая запись: stream_epoch {stream_epoch!r} "
                "не является int (fail-closed)")
        floor = self._epoch_floor.get(runtime_instance_id, 0)
        if stream_epoch < floor:
            self._fail_state(
                runtime_instance_id,
                f"запись старой эпохи потока: stream_epoch="
                f"{stream_epoch} меньше floor эпохи Reader'а {floor} "
                f"(экземпляр {runtime_instance_id!r}; после RESET "
                "записи прежнего потока структурно недостижимы — "
                "прецедент OutOfOrderEvent H.3/N-14)")

    # ==================================================================
    # РЕЖИМ A — INLINE consumption
    # ==================================================================

    def consume(self, *, event: RuntimeEvent, outcome: DispatchOutcome,
                result: Optional[DecisionResult], engine: DecisionEngine,
                decide_error: Optional[Exception] = None,
                processing_timestamp: Optional[str] = None) -> \
            Tuple[Any, ...]:
        """Потребление ОДНОГО фактически обработанного вызова decide().

        Возвращает кортеж выданных элементов потока (0 или 1):
          * решение → DC-1 DecisionEvent (включая DECISION_ERROR —
            обычный результат, V-12=A: автоматической приостановки
            нет);
          * RESET → DC-2 ResetNotice (ровно один на
            (runtime_instance_id, stream_epoch_after));
          * приостановка → DC-3 SuspensionNotice (первая с причиной;
            повторная — идемпотентный no-op + факт в аудите Reader'а);
          * отказ доставки → DC-4 DeliveryFailureNotice;
          * cadence_not_selected → БЕЗ элемента потока: audit-only
            запись в журнале Reader'а (ТЗ §4/§8);
          * внутренний дефект сборки одного элемента → диагностическая
            audit-only запись (прецедент DECISION_ERROR), поток
            продолжается.
        """
        # --- 1. типовые проверки входа (ReaderInputError) -----------------
        if not isinstance(event, RuntimeEvent):
            raise ReaderInputError(
                f"event обязан быть RuntimeEvent (H.3); получено "
                f"{type(event).__name__}")
        if not isinstance(outcome, DispatchOutcome):
            raise ReaderInputError(
                f"outcome обязан быть DispatchOutcome (H.5); получено "
                f"{type(outcome).__name__}")
        if result is not None and not isinstance(result, DecisionResult):
            raise ReaderInputError(
                f"result обязан быть DecisionResult или None; получено "
                f"{type(result).__name__}")
        if not isinstance(engine, DecisionEngine):
            raise ReaderInputError(
                f"engine обязан быть DecisionEngine (H.6, публичный "
                f"API); получено {type(engine).__name__}")
        if decide_error is not None and \
                not isinstance(decide_error, Exception):
            raise ReaderInputError(
                f"decide_error обязан быть Exception или None; "
                f"получено {type(decide_error).__name__}")
        self._require_processing_timestamp(processing_timestamp)
        if decide_error is not None and result is not None:
            raise ReaderInputError(
                "несогласованный вызов consume: decide() либо вернул "
                "результат, либо выбросил исключение — одновременно "
                "передавать result и decide_error запрещено "
                "(fail-closed)")
        if not outcome.accepted and result is not None:
            raise ReaderInputError(
                "не-accepted исход не формирует решения: result обязан "
                "быть None (P-22; решение не существует)")
        if not outcome.accepted and outcome.kind is not None:
            raise ReaderInputError(
                f"не-accepted исход обязан иметь kind=None; получено "
                f"kind={outcome.kind!r}")
        if outcome.accepted and outcome.reason_code != "OK":
            raise ReaderInputError(
                f"accepted исход обязан иметь reason_code='OK'; "
                f"получено {outcome.reason_code!r}")

        # --- 2. разрешение runtime_instance_id ----------------------------
        rid = outcome.runtime_instance_id
        if rid is not None and (not isinstance(rid, str) or not rid):
            raise ReaderInputError(
                f"outcome.runtime_instance_id обязан быть непустой "
                f"строкой или None; получено {rid!r}")
        if outcome.accepted and rid is None:
            raise ReaderInputError(
                "accepted исход без runtime_instance_id (H.5 "
                "гарантирует адресата для accepted исходов; "
                "fail-closed)")

        binding: Optional[_Binding] = None
        if rid is not None:
            binding = self._require_full_binding(rid)
            self._check_event_matches_binding(event, binding, rid)

        # --- 3. ветвление по исходу ----------------------------------------
        # ВАЖНО: ЛОКАЛЬНАЯ приостановка Reader'а НЕ блокирует RESET —
        # ResetNotice единственный механизм снятия приостановки
        # (зеркало H.6: сброс выполняется ДО проверки приостановки,
        # P-24/H-07 decision_engine.py:457-464).
        try:
            if not outcome.accepted:
                self._check_reader_not_suspended(rid)
                return self._consume_delivery_failure(
                    event=event, outcome=outcome, rid=rid,
                    processing_timestamp=processing_timestamp)
            if outcome.kind == "reset":
                return self._consume_reset(
                    event=event, outcome=outcome, rid=rid, binding=binding,
                    result=result, decide_error=decide_error,
                    processing_timestamp=processing_timestamp)
            if outcome.kind == "event":
                self._check_reader_not_suspended(rid)
                return self._consume_event(
                    event=event, outcome=outcome, rid=rid, binding=binding,
                    result=result, engine=engine,
                    decide_error=decide_error,
                    processing_timestamp=processing_timestamp)
            raise ReaderInputError(
                f"outcome.kind {outcome.kind!r} вне закрытого набора "
                "H.5 {'event', 'reset', None} (fail-closed)")
        except (ReaderStateError, ReaderInputError, ReaderConfigError):
            raise
        except ReaderEvaluationError as exc:
            self._append_evaluation_diagnostic(
                kind_phase="consume", runtime_instance_id=rid, exc=exc,
                processing_timestamp=processing_timestamp,
                event_time=event.event_time)
            return ()
        except Exception as exc:   # изоляция дефекта ОДНОГО элемента
            wrapped = ReaderEvaluationError(
                f"READER_INTERNAL_ERROR при сборке элемента (consume): "
                f"{type(exc).__name__}: {_short(str(exc))}")
            self._append_evaluation_diagnostic(
                kind_phase="consume", runtime_instance_id=rid,
                exc=wrapped, processing_timestamp=processing_timestamp,
                event_time=event.event_time)
            return ()

    # --- INLINE: решение / приостановка / каденция -----------------------------

    def _consume_event(self, *, event: RuntimeEvent,
                       outcome: DispatchOutcome, rid: str,
                       binding: _Binding,
                       result: Optional[DecisionResult],
                       engine: DecisionEngine,
                       decide_error: Optional[Exception],
                       processing_timestamp: Optional[str]) -> \
            Tuple[Any, ...]:
        if outcome.state_version_after is None or \
                outcome.stream_epoch_after is None:
            raise ReaderInputError(
                "accepted исход kind='event' без state_version_after/"
                "stream_epoch_after (прецедент build_input H.6)")
        if outcome.stream_epoch_after != event.stream_epoch:
            raise ReaderInputError(
                f"несогласованный stream_epoch события "
                f"{event.event_id!r}: event={event.stream_epoch}, "
                f"outcome={outcome.stream_epoch_after} (зеркало P-13.5)")
        if decide_error is not None:
            return self._consume_suspension(
                event=event, rid=rid, engine=engine,
                decide_error=decide_error,
                processing_timestamp=processing_timestamp)
        if result is None:
            # результат отсутствует: приостановка по публичному флагу
            # состояния (STATE_FLAG) или штатная каденция Q-5
            if engine.state.is_suspended(rid):
                return self._issue_suspension(
                    rid=rid,
                    reason=engine.state.suspension_reason(rid),
                    origin=SUSPENSION_ORIGIN_STATE_FLAG,
                    event_id=event.event_id,
                    stream_epoch=event.stream_epoch,
                    processing_timestamp=processing_timestamp,
                    event_time=event.event_time)
            return self._consume_cadence(
                event=event, outcome=outcome, rid=rid, engine=engine,
                processing_timestamp=processing_timestamp)

        # --- решение (DC-1) ------------------------------------------------
        if engine.state.is_suspended(rid):
            self._fail_state(
                rid,
                f"расстройка потребления: engine.state.is_suspended("
                f"{rid!r})=True при переданном результате решения "
                "(decide() при приостановке выбрасывает "
                "DecisionStateError и результат не возвращает; "
                "зеркало P-24)")
        self._check_decision_consistency(
            result=result, event=event, outcome=outcome, binding=binding,
            rid=rid)
        self._check_stale_epoch(rid, event.stream_epoch)
        sha = result.decision_sha256
        previous = self._issued.setdefault(rid, {}).get(sha)
        if previous is not None:
            self._fail_state(
                rid,
                f"повтор уже выданного решения: decision_sha256="
                f"{sha} ранее выдан для (runtime_instance_id={rid!r}, "
                f"event_id={previous[2]!r}, stream_epoch={previous[3]}, "
                f"decision={previous[5]!r}); повторная выдача "
                "DecisionEvent с тем же decision_sha256 запрещена "
                "(DC-1; зеркало P-19) — локальная приостановка "
                "экземпляра Reader'а")
        try:
            decision_event = DecisionEvent(
                decision_sha256=sha,
                runtime_instance_id=rid,
                execution_run_id=binding.execution_run_id,
                instrument_id=binding.instrument_id,
                event_id=event.event_id,
                event_type=event.event_type.value,
                sequence_number=event.sequence_number,
                stream_epoch=event.stream_epoch,
                state_version_after=outcome.state_version_after,
                decision=result.decision,
                result=result.as_dict(),
                decision_config_sha256=result.decision_config_sha256,
                source=SOURCE_INLINE,
            )
        except ReaderInputError as exc:
            # нарушение ФОРМАТА результата/конверта — расстройка
            # источника потребления (StateError); маскирование
            # StateError в InputError/EvaluationError запрещено
            self._fail_state(
                rid, f"расстройка источника решения (DC-1): {exc}")
        self._journal.append(
            kind=RECORD_KIND_DECISION, source=SOURCE_INLINE,
            runtime_instance_id=rid, payload=decision_event.as_dict(),
            event_time=event.event_time,
            processing_timestamp=processing_timestamp)
        identity = (
            sha, rid, event.event_id, event.stream_epoch,
            event.sequence_number, result.decision)
        self._issued[rid][sha] = identity
        self._issued_history.setdefault(rid, set()).add(sha)
        return (decision_event,)

    def _check_decision_consistency(self, *, result: DecisionResult,
                                    event: RuntimeEvent,
                                    outcome: DispatchOutcome,
                                    binding: _Binding, rid: str) -> None:
        """Перекрёстная сверка конверта DC-1 и источника (зеркало
        _check_input_consistency H.6); расхождение — расстройка
        состояния потребления (DC-1: ReaderStateError, fail-closed)."""
        checks = (
            ("runtime_instance_id", result.runtime_instance_id, rid),
            ("event_id", result.event_id, event.event_id),
            ("event_type", result.event_type, event.event_type.value),
            ("sequence_number", result.sequence_number,
             event.sequence_number),
            ("stream_epoch", result.stream_epoch, event.stream_epoch),
            ("state_version_after", result.state_version_after,
             outcome.state_version_after),
            ("execution_run_id", result.execution_run_id,
             binding.execution_run_id),
            ("instrument_id", result.instrument_id,
             binding.instrument_id),
        )
        for field_name, actual, expected in checks:
            if actual != expected:
                self._fail_state(
                    rid,
                    f"расхождение конверта DC-1 и источника: "
                    f"{field_name} результата {actual!r} ≠ ожидаемое "
                    f"{expected!r} (Reader перекрёстно проверяет; "
                    "расхождение не маскируется в DecisionEvent)")

    # --- INLINE: приостановка (DC-3) -------------------------------------------

    def _consume_suspension(self, *, event: RuntimeEvent, rid: str,
                            engine: DecisionEngine,
                            decide_error: Exception,
                            processing_timestamp: Optional[str]) -> \
            Tuple[Any, ...]:
        if not isinstance(decide_error, DecisionStateError):
            raise ReaderInputError(
                f"Reader принимает информацию ТОЛЬКО о "
                f"DecisionStateError (ТЗ H.7.0 §3/§9); получено "
                f"{type(decide_error).__name__}: {decide_error} — "
                "прочие ошибки decide() обрабатываются вызывающим "
                "кодом (DecisionConfigError/DecisionInputError не "
                "маскируются)")
        if not engine.state.is_suspended(rid):
            raise ReaderInputError(
                "DecisionStateError без приостановки экземпляра в "
                "DecisionState H.6 — несогласованная информация "
                "(семантика H.6: StateError приостанавливает решения "
                "экземпляра; fail-closed)")
        reason = engine.state.suspension_reason(rid)
        if reason is None:
            reason = str(decide_error)
        return self._issue_suspension(
            rid=rid, reason=reason,
            origin=SUSPENSION_ORIGIN_DECIDE_RAISED,
            event_id=event.event_id, stream_epoch=event.stream_epoch,
            processing_timestamp=processing_timestamp,
            event_time=event.event_time)

    def _issue_suspension(self, *, rid: str, reason: str, origin: str,
                          event_id: Optional[str],
                          stream_epoch: Optional[int],
                          processing_timestamp: Optional[str],
                          event_time: Optional[str]) -> Tuple[Any, ...]:
        if not isinstance(reason, str) or not reason:
            self._fail_state(
                rid,
                "приостановка экземпляра без причины в DecisionState "
                "H.6 — расстройка состояния (suspend() фиксирует "
                "причину; fail-closed)")
        notice = SuspensionNotice(
            runtime_instance_id=rid, reason=reason, origin=origin,
            event_id=event_id, stream_epoch=stream_epoch)
        if reason in self._suspension_issued.setdefault(rid, set()):
            # Повторное уведомление с той же причиной: повторного
            # события нет; факт повторного наблюдения — в аудите
            # Reader'а (DC-3, ТЗ §6).
            self._journal.append(
                kind=RECORD_KIND_SUSPENSION_OBSERVATION,
                source=SOURCE_INLINE,
                runtime_instance_id=rid, payload=notice.as_dict(),
                event_time=event_time,
                processing_timestamp=processing_timestamp)
            return ()
        self._journal.append(
            kind=RECORD_KIND_SUSPENSION,
            source=SOURCE_INLINE,
            runtime_instance_id=rid, payload=notice.as_dict(),
            event_time=event_time,
            processing_timestamp=processing_timestamp)
        self._suspension_issued[rid].add(reason)
        return (notice,)

    # --- INLINE: каденция (audit-only) ------------------------------------------

    def _consume_cadence(self, *, event: RuntimeEvent,
                         outcome: DispatchOutcome, rid: str,
                         engine: DecisionEngine,
                         processing_timestamp: Optional[str]) -> \
            Tuple[Any, ...]:
        """decide() вернул None без RESET и без приостановки —
        штатная фиксация каденции Q-5. Существование сервисной записи
        журнала H.6 проверяется через ПУБЛИЧНЫЙ journal_for
        (fail-closed: None без записи — расстройка потребления)."""
        service_record_found = False
        for record in engine.journal.journal_for(rid):
            if record.get("kind") == H6_RECORD_KIND_CADENCE and \
                    record.get("event_id") == event.event_id and \
                    record.get("stream_epoch") == event.stream_epoch:
                service_record_found = True
        if not service_record_found:
            self._fail_state(
                rid,
                f"decide() вернул None без сервисной записи журнала "
                f"H.6: cadence_not_selected для (event_id="
                f"{event.event_id!r}, stream_epoch="
                f"{event.stream_epoch}) не найдена в journal_for("
                f"{rid!r}) (потребление без записи — расстройка; "
                "fail-closed)")
        key = (rid, event.event_id, event.stream_epoch)
        if key in self._cadence_seen.setdefault(rid, set()):
            return ()
        payload = {
            "runtime_instance_id": rid,
            "event_id": event.event_id,
            "event_type": event.event_type.value,
            "sequence_number": event.sequence_number,
            "stream_epoch": event.stream_epoch,
            "state_version_after": outcome.state_version_after,
            "reason": "CADENCE_NOT_SELECTED",
        }
        self._journal.append(
            kind=RECORD_KIND_CADENCE_NOT_SELECTED, source=SOURCE_INLINE,
            runtime_instance_id=rid, payload=payload,
            event_time=event.event_time,
            processing_timestamp=processing_timestamp)
        self._cadence_seen[rid].add(key)
        return ()

    # --- INLINE: RESET (DC-2) ----------------------------------------------------

    def _consume_reset(self, *, event: RuntimeEvent,
                       outcome: DispatchOutcome, rid: str,
                       binding: _Binding,
                       result: Optional[DecisionResult],
                       decide_error: Optional[Exception],
                       processing_timestamp: Optional[str]) -> \
            Tuple[Any, ...]:
        if result is not None:
            raise ReaderInputError(
                "RESET не формирует решения: result обязан быть None "
                "(Q-5/P-13.4; fail-closed)")
        if decide_error is not None:
            raise ReaderInputError(
                "RESET не сопровождается DecisionStateError: "
                "decide(kind='reset') снимает приостановку внешним "
                "сбросом владельца (P-24); fail-closed")
        if outcome.stream_epoch_after is None:
            raise ReaderInputError(
                "RESET-исход без stream_epoch_after (H.3 RESET "
                "начинает новый поток; fail-closed)")
        if outcome.stream_epoch_after != event.stream_epoch + 1:
            raise ReaderInputError(
                f"stream_epoch_after={outcome.stream_epoch_after} не "
                f"равен event.stream_epoch+1={event.stream_epoch + 1} "
                "(DC-2; зеркальная проверка H.6 decision_engine.py:"
                "619-623)")
        self._check_stale_epoch(rid, event.stream_epoch)
        epoch_after = outcome.stream_epoch_after
        if epoch_after in self._issued_resets.get(rid, set()):
            self._fail_state(
                rid,
                f"повторная выдача RESET: (runtime_instance_id={rid!r}, "
                f"stream_epoch_after={epoch_after}) уже выдан (DC-2: "
                "повторная выдача одного RESET запрещена; зеркало "
                "P-19) — локальная приостановка экземпляра Reader'а")
        notice = ResetNotice(
            runtime_instance_id=rid, trigger=RESET_TRIGGER_EVENT,
            stream_epoch_after=epoch_after,
            state_version_after=outcome.state_version_after,
            event_id=event.event_id,
            sequence_number=event.sequence_number,
            execution_run_id=binding.execution_run_id,
            instrument_id=binding.instrument_id)
        self._journal.append(
            kind=RECORD_KIND_RESET, source=SOURCE_INLINE,
            runtime_instance_id=rid, payload=notice.as_dict(),
            event_time=event.event_time,
            processing_timestamp=processing_timestamp)
        self._issued_resets[rid] = {epoch_after}
        self._reset_history.setdefault(rid, set()).add(epoch_after)
        self._apply_reader_reset(rid, epoch_after)
        return (notice,)

    def _apply_reader_reset(self, rid: str, stream_epoch_after: int) \
            -> None:
        """RESET-семантика Reader'а (ТЗ §6): очистка изменяемых
        реестров и курсоров ТОЛЬКО этого экземпляра; новая эпоха;
        append-only история (журнал, _issued_history, _reset_history)
        сохраняется; соседние экземпляры не затронуты. Журнал
        Reader'а НЕ очищается."""
        self._issued.pop(rid, None)
        self._suspension_issued.pop(rid, None)
        self._cadence_seen.pop(rid, None)
        self._reader_suspended.pop(rid, None)
        self._instance_cursor.pop(rid, None)
        self._issued_failures = {
            key: value for key, value in self._issued_failures.items()
            if key[0] != rid
        }
        self._reader_epoch[rid] = self._reader_epoch.get(rid, 0) + 1
        self._epoch_floor[rid] = stream_epoch_after

    # --- INLINE: отказ доставки (DC-4) --------------------------------------------

    def _consume_delivery_failure(self, *, event: RuntimeEvent,
                                  outcome: DispatchOutcome,
                                  rid: Optional[str],
                                  processing_timestamp: Optional[str]) -> \
            Tuple[Any, ...]:
        reason_code = outcome.reason_code
        if reason_code not in _H5_REASON_CODES:
            raise ReaderInputError(
                f"недопустимый reason_code {reason_code!r} вне "
                f"ЗАКРЫТОГО словаря H.5 {sorted(_H5_REASON_CODES)} "
                "(коды доставки не смешиваются с кодами ошибок "
                "downstream; fail-closed)")
        notice = DeliveryFailureNotice(
            event_id=event.event_id,
            event_type=event.event_type.value,
            sequence_number=event.sequence_number,
            stream_epoch=event.stream_epoch,
            runtime_instance_id=rid,
            reason_code=reason_code,
            error=outcome.error)
        key = (rid, notice.event_id, notice.sequence_number,
               notice.stream_epoch, notice.reason_code)
        if key in self._issued_failures:
            message = (
                f"повторная выдача DeliveryFailureNotice: "
                f"(event_id={notice.event_id!r}, stream_epoch="
                f"{notice.stream_epoch}, reason_code="
                f"{notice.reason_code!r}) уже выдана (exactly-one-"
                "outcome-per-event H.5; fail-closed)")
            if rid is not None:
                self._fail_state(rid, message)
            raise ReaderStateError(message)
        self._journal.append(
            kind=RECORD_KIND_DELIVERY_FAILURE, source=SOURCE_INLINE,
            runtime_instance_id=rid, payload=notice.as_dict(),
            event_time=event.event_time,
            processing_timestamp=processing_timestamp)
        self._issued_failures[key] = True
        return (notice,)

    # ==================================================================
    # РЕЖИМ B — JOURNAL replay
    # ==================================================================

    def _bind_replay_source(self, journal: DecisionJournal) -> None:
        """Привязка replay к ОБЪЕКТУ-источнику (fail-closed, H.7.0.1).

        Первый вызов replay()/replay_instance() привязывает Reader к
        конкретному ОБЪЕКТУ DecisionJournal. Все последующие вызовы
        обоих методов обязаны использовать ТОТ ЖЕ объект: передача
        другого объекта журнала — ReaderInputError с диагностикой ДО
        любой обработки и без продвижения курсоров (без записей в
        журнал Reader'а). Проверка — по идентичности ОБЪЕКТА (`is`),
        НЕ по содержимому/длине/digest: append-only журнал закономерно
        растёт (digest не является идентификатором источника), а другой
        объект той же длины и с теми же записями отклоняется так же.
        Техническая идентичность объекта НЕ входит в хеши, контракты
        DC-1…DC-4 и записи журнала Reader'а. Привязка — состояние
        уровня Reader'а: RESET отдельного экземпляра её НЕ очищает;
        совместное использование replay() и replay_instance() для
        одного объекта-источника разрешено."""
        if self._replay_source is None:
            self._replay_source = journal
            return
        if journal is not self._replay_source:
            raise ReaderInputError(
                "источник replay не совпадает с привязанным объектом "
                "DecisionJournal: передан ДРУГОЙ объект журнала "
                "(привязка — по идентичности объекта, а не по "
                "содержимому/длине/digest: append-only журнал "
                "закономерно растёт, равный по содержимому другой "
                "объект отклоняется так же). Reader привязан к "
                "источнику первым вызовом replay()/replay_instance(); "
                "переключение источника между вызовами запрещено "
                "(fail-closed): обработка не выполнена, курсоры не "
                "продвинуты, журнал Reader'а не дополнен; продолжайте "
                "с тем же append-only журналом")

    def replay(self, journal: DecisionJournal, *,
               processing_timestamp: Optional[str] = None) -> \
            Tuple[Any, ...]:
        """Повторное чтение DecisionJournal через ПУБЛИЧНЫЙ
        all_records() от глобального курсора (только вперёд).

        Первый вызов replay()/replay_instance() привязывает Reader к
        объекту источника (см. _bind_replay_source); все последующие
        вызовы обоих методов обязаны использовать ТОТ ЖЕ объект
        DecisionJournal — другой объект отклоняется ReaderInputError'ом
        без обработки и продвижения курсоров. Тот же append-only
        журнал, продолжающий пополняться, обрабатывается корректно.

        Возвращает кортеж выданных элементов потока в порядке записей
        журнала (= порядок доставки H.5, T-1). Повторный вызов по тому
        же журналу выдаёт только НОВЫЕ записи (курсор; повторное
        чтение уже обработанных записей не создаёт повторных
        элементов). Записи delivery_failure с runtime_instance_id=None
        (NO_INSTANCE_FOR_KEY) доступны только на этом пути
        (journal_for фильтрует по экземпляру).

        processing_timestamp (V-9=B): метка владельца ДАННОГО вызова
        или None; запись журнала H.6 этого поля не содержит — из
        источника оно не восстанавливается; Reader системное время
        не генерирует."""
        if not isinstance(journal, DecisionJournal):
            raise ReaderInputError(
                f"journal обязан быть DecisionJournal (H.6, публичный "
                f"API); получено {type(journal).__name__}")
        self._bind_replay_source(journal)
        self._require_processing_timestamp(processing_timestamp)
        all_records = journal.all_records()
        if self._global_cursor is None:
            self._global_cursor = 0
        if len(all_records) < self._global_cursor:
            raise ReaderInputError(
                f"источник журнала меньше курсора чтения "
                f"({len(all_records)} < {self._global_cursor}): "
                "переключение источника между вызовами replay "
                "запрещено (fail-closed)")
        return self._replay_records(
            journal=journal,
            records=all_records[self._global_cursor:],
            processing_timestamp=processing_timestamp,
            per_instance_id=None)

    def replay_instance(self, journal: DecisionJournal,
                        runtime_instance_id: str, *,
                        processing_timestamp: Optional[str] = None) -> \
            Tuple[Any, ...]:
        """Повторное чтение записей ОДНОГО экземпляра через ПУБЛИЧНЫЙ
        journal_for(runtime_instance_id) (курсор по экземпляру; после
        RESET экземпляра курсор очищается и восстанавливается лениво
        по отпечаткам уже обработанных записей).

        Первый вызов replay()/replay_instance() привязывает Reader к
        объекту источника; подмена объекта в этом методе отклоняется
        ReaderInputError'ом без обработки и продвижения курсоров
        (см. _bind_replay_source). Совместное использование с replay()
        для одного и того же объекта-источника разрешено.

        Записи delivery_failure без runtime_instance_id на этом пути
        недостижимы структурно (journal_for фильтрует по экземпляру) —
        используйте replay() для полной трассы.

        processing_timestamp (V-9=B): метка владельца ДАННОГО вызова
        или None; из записи журнала H.6 не восстанавливается (поле в
        журнале H.6 отсутствует); Reader системное время не
        генерирует."""
        if not isinstance(journal, DecisionJournal):
            raise ReaderInputError(
                f"journal обязан быть DecisionJournal (H.6, публичный "
                f"API); получено {type(journal).__name__}")
        self._bind_replay_source(journal)
        self._require_processing_timestamp(processing_timestamp)
        if not isinstance(runtime_instance_id, str) or \
                not runtime_instance_id:
            raise ReaderInputError(
                "runtime_instance_id обязан быть непустой строкой")
        self._require_known_instance(runtime_instance_id)
        records = journal.journal_for(runtime_instance_id)
        cursor = self._instance_cursor.get(runtime_instance_id)
        if cursor is None:
            cursor = self._derive_instance_cursor(journal,
                                                  runtime_instance_id)
            self._instance_cursor[runtime_instance_id] = cursor
        return self._replay_records(
            journal=journal, records=records[cursor:],
            processing_timestamp=processing_timestamp,
            per_instance_id=runtime_instance_id)

    def _replay_records(self, *, journal: DecisionJournal,
                        records: Tuple[Mapping[str, Any], ...],
                        processing_timestamp: Optional[str],
                        per_instance_id: Optional[str]) -> Tuple[Any, ...]:
        emitted: list = []
        for record in records:
            fingerprint = self._fingerprint(record)
            if fingerprint in self._consumed_source:
                self._advance_cursors(record, journal=journal,
                                      per_instance_id=per_instance_id)
                continue   # уже обработана (другой путь replay)
            try:
                items = self._process_journal_record(
                    record, processing_timestamp=processing_timestamp)
            except (ReaderStateError, ReaderInputError,
                    ReaderConfigError):
                # fail-closed: запись не потреблена, курсор не
                # продвинут — возобновление возможно после устранения
                # причины (StateError не маскируется)
                raise
            except ReaderEvaluationError as exc:
                self._append_evaluation_diagnostic(
                    kind_phase="replay",
                    runtime_instance_id=self._rid_of(record), exc=exc,
                    processing_timestamp=processing_timestamp)
                self._consumed_source.add(fingerprint)
                self._advance_cursors(record, journal=journal,
                                      per_instance_id=per_instance_id)
                continue
            except Exception as exc:
                wrapped = ReaderEvaluationError(
                    f"READER_INTERNAL_ERROR при сборке элемента "
                    f"(replay): {type(exc).__name__}: "
                    f"{_short(str(exc))}")
                self._append_evaluation_diagnostic(
                    kind_phase="replay",
                    runtime_instance_id=self._rid_of(record),
                    exc=wrapped,
                    processing_timestamp=processing_timestamp)
                self._consumed_source.add(fingerprint)
                self._advance_cursors(record, journal=journal,
                                      per_instance_id=per_instance_id)
                continue
            self._consumed_source.add(fingerprint)
            self._advance_cursors(record, journal=journal,
                                  per_instance_id=per_instance_id)
            emitted.extend(items)
        return tuple(emitted)

    @staticmethod
    def _rid_of(record: Mapping[str, Any]) -> Optional[str]:
        rid = record.get("runtime_instance_id") \
            if isinstance(record, Mapping) else None
        return rid if isinstance(rid, str) else None

    def _derive_instance_cursor(self, journal: DecisionJournal,
                                runtime_instance_id: str) -> int:
        """Восстановление курсора экземпляра после RESET/очистки:
        число уже обработанных отпечатков среди записей экземпляра
        (детерминировано; чтение никогда не отматывается назад)."""
        return sum(
            1 for record in journal.journal_for(runtime_instance_id)
            if self._fingerprint(record) in self._consumed_source)

    def _advance_cursors(self, record: Mapping[str, Any], *,
                         journal: DecisionJournal,
                         per_instance_id: Optional[str]) -> None:
        if per_instance_id is None:
            if self._global_cursor is not None:
                self._global_cursor += 1
            rid = self._rid_of(record)
            if rid is not None:
                if rid in self._instance_cursor:
                    self._instance_cursor[rid] += 1
                else:
                    # ленивое восстановление курсора экземпляра: число
                    # уже обработанных отпечатков среди записей
                    # экземпляра (текущая запись уже добавлена)
                    self._instance_cursor[rid] = \
                        self._derive_instance_cursor(journal, rid)
        else:
            self._instance_cursor[per_instance_id] = \
                self._instance_cursor.get(per_instance_id, 0) + 1

    @staticmethod
    def _fingerprint(record: Mapping[str, Any]) -> str:
        return canonical_sha256(jsonable_copy(record))

    # --- обработка одной записи журнала H.6 --------------------------------------

    def _process_journal_record(self, record: Mapping[str, Any],
                                processing_timestamp: Optional[str]) -> \
            Tuple[Any, ...]:
        if not isinstance(record, Mapping):
            raise ReaderStateError(
                "повреждённая запись журнала H.6: ожидается Mapping "
                "(fail-closed)")
        kind = record.get("kind")
        rid = record.get("runtime_instance_id")
        if rid is not None and (not isinstance(rid, str) or not rid):
            raise ReaderStateError(
                f"повреждённая запись журнала H.6: runtime_instance_id "
                f"{rid!r} (fail-closed)")
        if kind not in _H6_KIND_TO_STREAM:
            message = (f"повреждённая запись журнала H.6: неизвестный "
                       f"kind {kind!r} (fail-closed)")
            if isinstance(rid, str):
                self._fail_state(rid, message)
            raise ReaderStateError(message)
        if rid is None:
            if kind != H6_RECORD_KIND_DELIVERY_FAILURE:
                raise ReaderStateError(
                    f"запись без runtime_instance_id допустима только "
                    f"для kind='delivery_failure' (NO_INSTANCE_FOR_KEY "
                    "[ФАКТ dispatcher.py:64-87]); получено kind="
                    f"{kind!r} (fail-closed)")
            return self._replay_delivery_failure(
                record, rid=None,
                processing_timestamp=processing_timestamp)
        # Политика привязок (ТЗ §5): identity-разрешение требуется
        # записям, у которых DC-контракт требует execution_run_id/
        # instrument_id (DC-2 Reset — полная привязка; DC-1 Decision —
        # существование экземпляра + сверка с result). DC-3/DC-4 не
        # содержат identity прогона — разрешение не требуется.
        # ЛОКАЛЬНАЯ приостановка Reader'а блокирует обработку записей
        # экземпляра, КРОМЕ reset-записи — ResetNotice единственный
        # механизм снятия приостановки (изоляция: соседние продолжают)
        if kind == H6_RECORD_KIND_RESET:
            return self._replay_reset(
                record, rid=rid,
                processing_timestamp=processing_timestamp)
        self._check_reader_not_suspended(rid)
        if kind == H6_RECORD_KIND_DELIVERY_FAILURE:
            return self._replay_delivery_failure(
                record, rid=rid,
                processing_timestamp=processing_timestamp)
        if kind == H6_RECORD_KIND_CADENCE:
            return self._replay_cadence(
                record, rid=rid,
                processing_timestamp=processing_timestamp)
        return self._replay_decision(
            record, rid=rid, processing_timestamp=processing_timestamp)

    # --- replay: решение ---------------------------------------------------------

    def _replay_decision(self, record: Mapping[str, Any], *, rid: str,
                         processing_timestamp: Optional[str]) -> \
            Tuple[Any, ...]:
        result = record.get("result")
        if not isinstance(result, Mapping):
            self._fail_state(
                rid,
                f"повреждённая запись журнала H.6: result не Mapping "
                f"(kind={record.get('kind')!r}; fail-closed)")
        for field_name in ("delivery_reason_code", "error"):
            if record.get(field_name) is not None:
                self._fail_state(
                    rid,
                    f"повреждённая запись журнала H.6: decision-запись "
                    f"с {field_name}={record.get(field_name)!r} "
                    "(fail-closed)")
        result = dict(result)
        self._check_record_result_consistency(record, result, rid)
        sha = result.get("decision_sha256")
        identity = (
            sha, rid, result.get("event_id"), result.get("stream_epoch"),
            result.get("sequence_number"), result.get("decision"))
        # 1. повторное чтение уже выданного решения (INLINE↔JOURNAL):
        #    повторных элементов нет; история выданного — append-only
        registry = self._issued.setdefault(rid, {})
        if sha in registry:
            if registry[sha] != identity:
                self._fail_state(
                    rid,
                    f"повреждённая запись журнала H.6: identity записи "
                    f"не совпадает с ранее выданным решением "
                    f"{sha} (fail-closed)")
            return ()
        # 2. история выданного (после RESET реестр эпохи очищен, но
        #    решение уже выдавалось в прежней эпохе) — пропуск без
        #    повторной выдачи и без ошибки («повторное чтение уже
        #    обработанных записей не создаёт повторных элементов»)
        if sha in self._issued_history.get(rid, set()):
            return ()
        # 3. неизвестная запись старой эпохи — расстройка (fail-closed)
        self._check_stale_epoch(rid, result.get("stream_epoch"))
        binding = self._require_known_instance(rid)
        if result.get("execution_run_id") != binding.execution_run_id:
            self._fail_state(
                rid,
                f"расхождение identity: result.execution_run_id "
                f"{result.get('execution_run_id')!r} ≠ привязка "
                f"{binding.execution_run_id!r} (fail-closed)")
        if binding.instrument_id is not None and \
                result.get("instrument_id") != binding.instrument_id:
            self._fail_state(
                rid,
                f"расхождение identity: result.instrument_id "
                f"{result.get('instrument_id')!r} ≠ привязка "
                f"{binding.instrument_id!r} (fail-closed)")
        try:
            decision_event = DecisionEvent(
                decision_sha256=sha,
                runtime_instance_id=rid,
                execution_run_id=result.get("execution_run_id"),
                instrument_id=result.get("instrument_id"),
                event_id=result.get("event_id"),
                event_type=result.get("event_type"),
                sequence_number=result.get("sequence_number"),
                stream_epoch=result.get("stream_epoch"),
                state_version_after=record.get("state_version_after"),
                decision=result.get("decision"),
                result=result,
                decision_config_sha256=result.get(
                    "decision_config_sha256"),
                source=SOURCE_JOURNAL,
            )
        except ReaderInputError as exc:
            # нарушение ФОРМАТА при сборке из записи источника —
            # повреждённая запись (расстройка источника), StateError;
            # маскирование StateError в InputError/EvaluationError
            # запрещено
            self._fail_state(
                rid, f"повреждённая запись журнала H.6: {exc}")
        self._journal.append(
            kind=RECORD_KIND_DECISION, source=SOURCE_JOURNAL,
            runtime_instance_id=rid, payload=decision_event.as_dict(),
            event_time=None,
            processing_timestamp=processing_timestamp)
        registry[sha] = identity
        self._issued_history.setdefault(rid, set()).add(sha)
        return (decision_event,)

    def _check_record_result_consistency(self, record: Mapping[str, Any],
                                         result: Mapping[str, Any],
                                         rid: str) -> None:
        """Перекрёстная сверка полей записи журнала H.6 и вложенного
        result (повреждённая запись — расстройка, StateError)."""
        checks = (
            ("runtime_instance_id", rid),
            ("event_id", result.get("event_id")),
            ("event_type", result.get("event_type")),
            ("sequence_number", result.get("sequence_number")),
            ("stream_epoch", result.get("stream_epoch")),
            ("state_version_after", result.get("state_version_after")),
            ("decision", result.get("decision")),
        )
        for field_name, result_value in checks:
            if record.get(field_name) != result_value:
                self._fail_state(
                    rid,
                    f"повреждённая запись журнала H.6: {field_name} "
                    f"записи {record.get(field_name)!r} ≠ result."
                    f"{field_name} {result_value!r} (fail-closed)")
        if record.get("kind") != result.get("decision"):
            self._fail_state(
                rid,
                f"повреждённая запись журнала H.6: kind записи "
                f"{record.get('kind')!r} ≠ result.decision "
                f"{result.get('decision')!r} (J-12; fail-closed)")

    # --- replay: RESET ------------------------------------------------------------

    def _replay_reset(self, record: Mapping[str, Any], *, rid: str,
                      processing_timestamp: Optional[str]) -> \
            Tuple[Any, ...]:
        for field_name in ("result", "decision",
                           "delivery_reason_code"):
            if record.get(field_name) is not None:
                self._fail_state(
                    rid,
                    f"повреждённая запись журнала H.6: reset-запись с "
                    f"{field_name}={record.get(field_name)!r} "
                    "(fail-closed)")
        event_id = record.get("event_id")
        sequence_number = record.get("sequence_number")
        record_epoch = record.get("stream_epoch")
        epoch_after = record.get("stream_epoch_after")
        if isinstance(epoch_after, bool) or \
                not isinstance(epoch_after, int):
            self._fail_state(
                rid,
                f"повреждённая запись журнала H.6: stream_epoch_after "
                f"{epoch_after!r} не является int (fail-closed)")
        if event_id is not None:
            trigger = RESET_TRIGGER_EVENT
            if sequence_number is None or record_epoch is None:
                self._fail_state(
                    rid,
                    "повреждённая запись журнала H.6: reset-запись "
                    "trigger='event' без sequence_number/stream_epoch "
                    "(fail-closed)")
            if isinstance(record_epoch, bool) or \
                    not isinstance(record_epoch, int):
                self._fail_state(
                    rid,
                    f"повреждённая запись журнала H.6: stream_epoch "
                    f"{record_epoch!r} не является int (fail-closed)")
            if epoch_after != record_epoch + 1:
                self._fail_state(
                    rid,
                    f"повреждённая запись журнала H.6: "
                    f"stream_epoch_after={epoch_after} не равен "
                    f"stream_epoch+1={record_epoch + 1} (DC-2; "
                    "fail-closed)")
        else:
            trigger = RESET_TRIGGER_API
            if sequence_number is not None or record_epoch is not None:
                self._fail_state(
                    rid,
                    "повреждённая запись журнала H.6: reset-запись "
                    "trigger='api' с event-полями (DC-2; fail-closed)")
        # повторное чтение уже выданного RESET (INLINE↔JOURNAL и
        # повторный replay): повторных элементов нет
        if epoch_after in self._issued_resets.get(rid, set()) or \
                epoch_after in self._reset_history.get(rid, set()):
            return ()
        # неизвестный RESET старой эпохи — расстройка (fail-closed)
        if event_id is not None:
            self._check_stale_epoch(rid, record_epoch)
        elif epoch_after <= self._epoch_floor.get(rid, 0):
            self._fail_state(
                rid,
                f"RESET старой эпохи: stream_epoch_after={epoch_after} "
                f"≤ floor эпохи Reader'а {self._epoch_floor.get(rid, 0)}"
                " (fail-closed)")
        binding = self._require_full_binding(rid)
        notice = ResetNotice(
            runtime_instance_id=rid, trigger=trigger,
            stream_epoch_after=epoch_after,
            state_version_after=record.get("state_version_after"),
            event_id=event_id, sequence_number=sequence_number,
            execution_run_id=binding.execution_run_id,
            instrument_id=binding.instrument_id)
        self._journal.append(
            kind=RECORD_KIND_RESET, source=SOURCE_JOURNAL,
            runtime_instance_id=rid, payload=notice.as_dict(),
            event_time=None,
            processing_timestamp=processing_timestamp)
        self._issued_resets[rid] = {epoch_after}
        self._reset_history.setdefault(rid, set()).add(epoch_after)
        self._apply_reader_reset(rid, epoch_after)
        return (notice,)

    # --- replay: отказ доставки ------------------------------------------------------

    def _replay_delivery_failure(self, record: Mapping[str, Any], *,
                                 rid: Optional[str],
                                 processing_timestamp: Optional[str]) -> \
            Tuple[Any, ...]:
        for field_name in ("result", "decision"):
            if record.get(field_name) is not None:
                message = (
                    f"повреждённая запись журнала H.6: "
                    f"delivery_failure-запись с {field_name}="
                    f"{record.get(field_name)!r} (fail-closed)")
                if rid is not None:
                    self._fail_state(rid, message)
                raise ReaderStateError(message)
        reason_code = record.get("delivery_reason_code")
        if reason_code not in _H5_REASON_CODES:
            message = (
                f"повреждённая запись журнала H.6: reason_code "
                f"{reason_code!r} вне ЗАКРЫТОГО словаря H.5 "
                f"{sorted(_H5_REASON_CODES)} (fail-closed)")
            if rid is not None:
                self._fail_state(rid, message)
            raise ReaderStateError(message)
        key = (rid, record.get("event_id"),
               record.get("sequence_number"), record.get("stream_epoch"),
               reason_code)
        if key in self._issued_failures:
            return ()   # повторное чтение уже выданного отказа
        try:
            notice = DeliveryFailureNotice(
                event_id=record.get("event_id"),
                event_type=record.get("event_type"),
                sequence_number=record.get("sequence_number"),
                stream_epoch=record.get("stream_epoch"),
                runtime_instance_id=rid,
                reason_code=reason_code,
                error=record.get("error"))
        except ReaderInputError as exc:
            message = f"повреждённая запись журнала H.6: {exc}"
            if rid is not None:
                self._fail_state(rid, message)
            raise ReaderStateError(message)
        self._journal.append(
            kind=RECORD_KIND_DELIVERY_FAILURE, source=SOURCE_JOURNAL,
            runtime_instance_id=rid, payload=notice.as_dict(),
            event_time=None,
            processing_timestamp=processing_timestamp)
        self._issued_failures[key] = True
        return (notice,)

    # --- replay: каденция (audit-only) -------------------------------------------------

    def _replay_cadence(self, record: Mapping[str, Any], *, rid: str,
                        processing_timestamp: Optional[str]) -> \
            Tuple[Any, ...]:
        for field_name in ("result", "delivery_reason_code"):
            if record.get(field_name) is not None:
                self._fail_state(
                    rid,
                    f"повреждённая запись журнала H.6: cadence-запись с "
                    f"{field_name}={record.get(field_name)!r} "
                    "(fail-closed)")
        key = (rid, record.get("event_id"), record.get("stream_epoch"))
        if key in self._cadence_seen.setdefault(rid, set()):
            return ()   # повторное чтение уже зафиксированного факта
        payload = {
            "runtime_instance_id": rid,
            "event_id": record.get("event_id"),
            "event_type": record.get("event_type"),
            "sequence_number": record.get("sequence_number"),
            "stream_epoch": record.get("stream_epoch"),
            "state_version_after": record.get("state_version_after"),
            "reason": "CADENCE_NOT_SELECTED",
        }
        self._journal.append(
            kind=RECORD_KIND_CADENCE_NOT_SELECTED, source=SOURCE_JOURNAL,
            runtime_instance_id=rid, payload=payload,
            event_time=None,
            processing_timestamp=processing_timestamp)
        self._cadence_seen[rid].add(key)
        return ()
