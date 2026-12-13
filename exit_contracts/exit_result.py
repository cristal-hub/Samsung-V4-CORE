# exit_contracts/exit_result.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE B. TC-4 — ExitResult.
#
# НОРМАТИВНАЯ ОСНОВА:
#   * Ратификация владельца OD-2 §2.1: Exit Blocks produce structured,
#     versioned ExitResult; отдельный адаптер переводит в существующую
#     границу решения; защищённые Decision Engine, DecisionInput,
#     DecisionResult НЕ меняются; никакого скрытого bool-преобразования
#     внутри Exit Blocks; никаких truthiness/implicit coercion/
#     default-to-false; NO_POSITION != NO_EXIT; PROTECTIVE_LEVEL_UPDATED
#     никогда не становится exit-сигналом; non-EVALUATED не становится
#     обычным False; partial-close исходы недоступны до OD-7.
#   * HE-P15 ATD-6 (конверт), §6.5 (статусы/исходы), ATD-9 (provenance).
#   * Спецификация HE-P16 §6.4 (точная схема, словари, инварианты).
#
# РАЗДЕЛЕНИЕ ТЕХНИЧЕСКОГО СТАТУСА И ТОРГОВОГО ИСХОДА (§6.4.1):
#   evaluation_status — завершилась ли ТЕХНИЧЕСКИ оценка;
#   trading_outcome   — какой ТОРГОВЫЙ исход получен, если оценка
#                       действительно состоялась.
#   trading_outcome присутствует тогда и только тогда, когда
#   evaluation_status == EVALUATED (обе стороны условия проверяются при
#   конструировании; нарушение — ExitResultInvalidError).
#
# СЛОВАРИ (закрытые; расширение = новая версия exit_result_v2 + JUSTIFICATION):
#   evaluation_status: EVALUATED, INSUFFICIENT_DATA, INVALID_CONTEXT,
#                      NO_POSITION, DUPLICATE_EVENT, BLOCKED_EVALUATION,
#                      ERROR. NO_POSITION — единственное обоснованное
#                      дополнение к проекту HE-P15 §6.5 (ратификация
#                      требует различать NO_POSITION и NO_EXIT
#                      структурно; §6.4.2 — финальное подтверждение
#                      словаря принадлежит owner-решению по маппингу,
#                      §12.1/§7.6).
#   trading_outcome:   NO_EXIT, EXIT_CANDIDATE_FULL,
#                      EXIT_CANDIDATE_PARTIAL, PROTECTIVE_LEVEL_UPDATED.
#                      НАЛИЧИЕ ЗНАЧЕНИЯ В ENUM НЕ ОЗНАЧАЕТ разрешения
#                      производить его реальным executor'ом:
#                      EXIT_CANDIDATE_PARTIAL заморожен до OD-7;
#                      PROTECTIVE_LEVEL_UPDATED — никогда не True.
#
# КРИТИЧЕСКИЕ РАЗЛИЧИЯ (структурные инварианты, ТЗ Stage B §7.4):
#   NO_POSITION != NO_EXIT; NO_POSITION не означает False;
#   INSUFFICIENT_DATA / INVALID_CONTEXT / ERROR не означают False;
#   PROTECTIVE_LEVEL_UPDATED никогда не становится True;
#   partial close не получает обходного механизма.
#   Семантика Decision Engine НЕ меняется: этот модуль ничего не знает
#   о Decision Engine и не импортирует его.
#
# EVENTBINDING (ATD-6; §6.4.5): provenance конкретного события
#   {event_id, sequence_number, stream_epoch, state_version_after}.
#   sequence_number — порядок/каузальность события; НИКОГДА не
#   интерпретируется как bar counter (§6.8.2).
#
# PAYLOAD И HASH (§6.4.6): payload — ТОЛЬКО JSON-safe provenance
#   (например вычисленный уровень, использованные хеши контекстов);
#   payload сам по себе НЕ является сигналом. exit_result_sha256 —
#   canonical sha256 канонического представления БЕЗ самого hash-поля.
#
# ГРАНИЦЫ ИМПОРТА: stdlib, собственные подмодули, H.2 validators.
#   ЗАПРЕЩЕНО: decision_engine и любые другие пакеты репозитория.

from __future__ import annotations

import enum
from dataclasses import dataclass, field
from typing import Any, Mapping, Optional

from validators.canonical import canonical_sha256
from validators.immutability import deep_freeze, jsonable_copy

from .errors import ExitResultInvalidError
from .versioning import EXIT_RESULT_V1, require_supported_version

_FACTORY_TOKEN = object()


class EvaluationStatus(enum.Enum):
    """Технический статус оценки (закрытый словарь; §6.4.2).

    Все значения, кроме EVALUATED, НЕ имеют trading_outcome и на границе
    адаптации никогда не превращаются в bool (никакого missing->False,
    никакого default-to-false — ратификация OD-2 §2.1(5)-(6)).
    """

    EVALUATED = "EVALUATED"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
    INVALID_CONTEXT = "INVALID_CONTEXT"
    NO_POSITION = "NO_POSITION"
    DUPLICATE_EVENT = "DUPLICATE_EVENT"
    BLOCKED_EVALUATION = "BLOCKED_EVALUATION"
    ERROR = "ERROR"


class TradingOutcome(enum.Enum):
    """Торговый исход завершённой оценки (закрытый словарь; §6.4.2).

    Проектный перечень HE-P15 §6.5 — НЕ ратифицированная торговая
    семантика: финальное bool-отображение каждого исхода — отдельное
    owner decision (§12.1/§7.6). EXIT_CANDIDATE_PARTIAL не получает
    никакого рабочего исполнения в Stage B (OD-7); PROTECTIVE_LEVEL_UPDATED
    структурно никогда не True (ратификация §2.1(4)).
    """

    NO_EXIT = "NO_EXIT"
    EXIT_CANDIDATE_FULL = "EXIT_CANDIDATE_FULL"
    EXIT_CANDIDATE_PARTIAL = "EXIT_CANDIDATE_PARTIAL"
    PROTECTIVE_LEVEL_UPDATED = "PROTECTIVE_LEVEL_UPDATED"


_NON_EVALUATED_STATUSES = frozenset(
    status for status in EvaluationStatus
    if status is not EvaluationStatus.EVALUATED)


def _fail_invalid(message: str) -> ExitResultInvalidError:
    return ExitResultInvalidError(f"{EXIT_RESULT_V1}: {message}")


@dataclass(frozen=True)
class EventBinding:
    """Provenance конкретного события (ATD-6; §6.4.5).

    Привязывает результат ровно к одному событию; существует для
    provenance и анализа дубликатной защиты — НИКОГДА не мера
    длительности в барах (§6.8.2). Поля проверяются по типам и
    допустимым значениям при конструировании.
    """

    event_id: str
    sequence_number: int
    stream_epoch: int
    state_version_after: int

    def __post_init__(self) -> None:
        if isinstance(self.event_id, bool) or \
                not isinstance(self.event_id, str) or not self.event_id:
            raise _fail_invalid(
                f"поле 'event_binding.event_id': ожидается непустая "
                f"строка; получено {self.event_id!r}")
        for name in ("sequence_number", "stream_epoch",
                     "state_version_after"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int):
                raise _fail_invalid(
                    f"поле 'event_binding.{name}': ожидается целое число "
                    f">= 0 (bool запрещён); получено {value!r} (тип "
                    f"{type(value).__name__})")
            if value < 0:
                raise _fail_invalid(
                    f"поле 'event_binding.{name}': отрицательное значение "
                    f"запрещено: {value!r}")

    def to_jsonable(self) -> Mapping:
        """JSON-safe копия привязки (для provenance/trace)."""
        return jsonable_copy({
            "event_id": self.event_id,
            "sequence_number": self.sequence_number,
            "stream_epoch": self.stream_epoch,
            "state_version_after": self.state_version_after,
        })


@dataclass(frozen=True)
class ExitResult:
    """Конверт TC-4 (ATD-6; §6.4.1).

    Создание — ТОЛЬКО через ExitResultFactory (токен); частично-валидный
    конверт невозможен: iff-условие outcome присутствует тогда и только
    тогда, когда статус EVALUATED, проверяется в обе стороны.
    """

    exit_result_version: str
    block_instance_id: str
    event_binding: EventBinding
    evaluation_status: EvaluationStatus
    trading_outcome: Optional[TradingOutcome]
    payload: Mapping
    exit_result_sha256: str
    _creation_token: object = field(repr=False, compare=False, default=None)

    def __post_init__(self) -> None:
        if self._creation_token is not _FACTORY_TOKEN:
            raise _fail_invalid(
                "прямой вызов конструктора запрещён: конверт создаётся "
                "только через ExitResultFactory (fail-closed)")
        require_supported_version(
            self.exit_result_version, frozenset({EXIT_RESULT_V1}),
            contract="ExitResult", field="exit_result_version",
            block_instance_id=(
                self.block_instance_id
                if isinstance(self.block_instance_id, str) else None))
        if isinstance(self.block_instance_id, bool) or \
                not isinstance(self.block_instance_id, str) or \
                not self.block_instance_id:
            raise _fail_invalid(
                f"поле 'block_instance_id': ожидается непустая строка; "
                f"получено {self.block_instance_id!r}")
        if not isinstance(self.event_binding, EventBinding):
            raise _fail_invalid(
                f"поле 'event_binding': ожидается EventBinding; получено "
                f"{type(self.event_binding).__name__}")
        if not isinstance(self.evaluation_status, EvaluationStatus):
            raise _fail_invalid(
                f"поле 'evaluation_status': значение "
                f"{self.evaluation_status!r} вне закрытого словаря "
                f"{[s.value for s in EvaluationStatus]} (расширение "
                f"словаря = новая версия контракта + обоснование)")
        if self.evaluation_status is EvaluationStatus.EVALUATED:
            if not isinstance(self.trading_outcome, TradingOutcome):
                raise _fail_invalid(
                    "EVALUATED без trading_outcome запрещено "
                    f"(получено {self.trading_outcome!r}): исход "
                    f"присутствует тогда и только тогда, когда статус "
                    f"EVALUATED (§6.4.2)")
        else:
            if self.trading_outcome is not None:
                raise _fail_invalid(
                    f"trading_outcome при не-EVALUATED статусе "
                    f"{self.evaluation_status.value} запрещено "
                    f"(получено {self.trading_outcome!r}): исход "
                    f"присутствует тогда и только тогда, когда статус "
                    f"EVALUATED (§6.4.2)")
        if not isinstance(self.payload, Mapping):
            raise _fail_invalid(
                f"поле 'payload': ожидается отображение; получено "
                f"{type(self.payload).__name__}")

    @property
    def is_evaluated(self) -> bool:
        """Технический признак завершённости оценки (не сигнал)."""
        return self.evaluation_status is EvaluationStatus.EVALUATED

    def as_jsonable(self) -> Mapping:
        """Полное JSON-safe представление конверта (provenance/trace)."""
        return jsonable_copy({
            "exit_result_version": self.exit_result_version,
            "block_instance_id": self.block_instance_id,
            "event_binding": self.event_binding.to_jsonable(),
            "evaluation_status": self.evaluation_status.value,
            "trading_outcome": (
                self.trading_outcome.value
                if self.trading_outcome is not None else None),
            "payload": jsonable_copy(dict(self.payload)),
            "exit_result_sha256": self.exit_result_sha256,
        })


def _hash_payload(*, block_instance_id: str, event_binding: EventBinding,
                  evaluation_status: EvaluationStatus,
                  trading_outcome: Optional[TradingOutcome],
                  payload: Mapping) -> Mapping:
    """Канонический payload хеша БЕЗ exit_result_sha256 (ATD-9)."""
    return {
        "exit_result_version": EXIT_RESULT_V1,
        "block_instance_id": block_instance_id,
        "event_binding": event_binding.to_jsonable(),
        "evaluation_status": evaluation_status.value,
        "trading_outcome": (
            trading_outcome.value
            if trading_outcome is not None else None),
        "payload": jsonable_copy(dict(payload)),
    }


def recomputed_exit_result_sha256(result: ExitResult) -> str:
    """Пересчёт self-hash по текущим полям конверта (tamper detection)."""
    return canonical_sha256(_hash_payload(
        block_instance_id=result.block_instance_id,
        event_binding=result.event_binding,
        evaluation_status=result.evaluation_status,
        trading_outcome=result.trading_outcome,
        payload=result.payload,
    ))


def _freeze_payload(payload: Mapping) -> Mapping:
    """JSON-safe Mapping -> глубокo замороженная независимая копия.

    Payload — ТОЛЬКО JSON-safe provenance: NaN/Infinity, set/bytes/
    произвольные объекты/циклы отклоняются типизированным отказом.
    """
    if not isinstance(payload, Mapping):
        raise _fail_invalid(
            f"поле 'payload': ожидается отображение; получено "
            f"{type(payload).__name__}")
    try:
        return deep_freeze(jsonable_copy(dict(payload)))
    except Exception as exc:
        raise _fail_invalid(
            f"поле 'payload': значение не является JSON-safe "
            f"отображением (NaN/Infinity/не-JSON типы запрещены): "
            f"{exc}") from exc


class ExitResultFactory:
    """Фабрика TC-4 (§6.4.5): валидный конверт либо типизированный отказ.

    Не знает о Decision Engine; не производит сигналов; не выбирает
    торговую семантику (исходы — только структуры для owner-маппинга).
    """

    @staticmethod
    def evaluated(block_instance_id: str, event_binding: EventBinding,
                  outcome: TradingOutcome,
                  payload: Mapping[str, Any]) -> ExitResult:
        """EVALUATED-результат: исход ОБЯЗАТЕЛЕН (iff-условие)."""
        if isinstance(block_instance_id, bool) or \
                not isinstance(block_instance_id, str) or \
                not block_instance_id:
            raise _fail_invalid(
                f"поле 'block_instance_id': ожидается непустая строка; "
                f"получено {block_instance_id!r}")
        if not isinstance(event_binding, EventBinding):
            raise _fail_invalid(
                f"поле 'event_binding': ожидается EventBinding; получено "
                f"{type(event_binding).__name__}")
        if not isinstance(outcome, TradingOutcome):
            raise _fail_invalid(
                f"поле 'outcome': значение {outcome!r} вне закрытого "
                f"словаря {[o.value for o in TradingOutcome]} (наличие "
                f"значения в enum НЕ означает разрешение производить "
                f"его реальным executor'ом; OD-7/маппинг — owner)")
        frozen_payload = _freeze_payload(payload)
        digest = canonical_sha256(_hash_payload(
            block_instance_id=block_instance_id,
            event_binding=event_binding,
            evaluation_status=EvaluationStatus.EVALUATED,
            trading_outcome=outcome,
            payload=frozen_payload,
        ))
        return ExitResult(
            exit_result_version=EXIT_RESULT_V1,
            block_instance_id=block_instance_id,
            event_binding=event_binding,
            evaluation_status=EvaluationStatus.EVALUATED,
            trading_outcome=outcome,
            payload=frozen_payload,
            exit_result_sha256=digest,
            _creation_token=_FACTORY_TOKEN,
        )

    @staticmethod
    def not_evaluated(block_instance_id: str, event_binding: EventBinding,
                      status: EvaluationStatus,
                      payload: Mapping[str, Any],
                      outcome: Optional[TradingOutcome] = None
                      ) -> ExitResult:
        """Не-EVALUATED результат: исход ЗАПРЕЩЁН.

        Любая попытка прикрепить outcome (в т.ч. через явный параметр
        outcome) — типизированный отказ: outcome присутствует только при
        EVALUATED (§6.4.2; оба направления iff-условия).
        """
        if isinstance(block_instance_id, bool) or \
                not isinstance(block_instance_id, str) or \
                not block_instance_id:
            raise _fail_invalid(
                f"поле 'block_instance_id': ожидается непустая строка; "
                f"получено {block_instance_id!r}")
        if not isinstance(event_binding, EventBinding):
            raise _fail_invalid(
                f"поле 'event_binding': ожидается EventBinding; получено "
                f"{type(event_binding).__name__}")
        if not isinstance(status, EvaluationStatus):
            raise _fail_invalid(
                f"поле 'status': значение {status!r} вне закрытого "
                f"словаря {[s.value for s in EvaluationStatus]}")
        if status is EvaluationStatus.EVALUATED:
            raise _fail_invalid(
                "not_evaluated: статус EVALUATED запрещён — используйте "
                "ExitResultFactory.evaluated с обязательным исходом")
        if outcome is not None:
            raise _fail_invalid(
                f"not_evaluated: попытка прикрепить trading_outcome "
                f"{outcome!r} к не-EVALUATED статусу "
                f"{status.value} запрещена (§6.4.2: исход присутствует "
                f"тогда и только тогда, когда статус EVALUATED)")
        frozen_payload = _freeze_payload(payload)
        digest = canonical_sha256(_hash_payload(
            block_instance_id=block_instance_id,
            event_binding=event_binding,
            evaluation_status=status,
            trading_outcome=None,
            payload=frozen_payload,
        ))
        return ExitResult(
            exit_result_version=EXIT_RESULT_V1,
            block_instance_id=block_instance_id,
            event_binding=event_binding,
            evaluation_status=status,
            trading_outcome=None,
            payload=frozen_payload,
            exit_result_sha256=digest,
            _creation_token=_FACTORY_TOKEN,
        )
