# exit_contracts/exit_result_adapter.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE B.
# ExitResult Adapter — fail-closed scaffolding с ПУСТОЙ таблицей.
#
# НОРМАТИВНАЯ ОСНОВА:
#   * Ратификация владельца OD-2 §2.1: отдельный адаптер переводит
#     ExitResult в существующую границу решения; адаптер — distinct
#     boundary, не внутри и не через модификацию защищённого Decision
#     Engine; fail-closed; никаких truthiness/implicit coercion/
#     default-to-false.
#   * Ратификация OD-2 §2.2 (binding): ФИНАЛЬНОЕ торговое отображение
#     статусов/исходов ExitResult в True/False/indeterminate НЕ
#     РАТИФИЦИРОВАНО. Реализация НЕ имеет права вывести его из
#     документов или выбрать «для удобства».
#   * Спецификация HE-P16 §7: адаптер = две половины — fail-closed
#     scaffolding (реализуемо сейчас) и mapping table (пустая до
#     ратификации владельцем; owner decision §7.4/§12.1).
#
# ГЛАВНОЕ ОГРАНИЧЕНИЕ STAGE B (ТЗ §8):
#   Таблица преобразования exit_bool_mapping_v0_empty ПУСТАЯ. Поэтому:
#     MAPPED_TRUE и MAPPED_FALSE НЕ ДОСТИЖИМЫ ни для одного торгового
#     исхода. Никаких будущих маппингов под видом удобного default.
#   Поведение при пустой таблице (ТЗ §8.3):
#     любой non-EVALUATED        -> NO_BOOL;
#     NO_POSITION                -> NO_BOOL (никогда не False);
#     NO_EXIT                    -> NO_BOOL (маппинг не ратифицирован);
#     EXIT_CANDIDATE_FULL        -> NO_BOOL (маппинг не ратифицирован);
#     EXIT_CANDIDATE_PARTIAL     -> NO_BOOL (заморожен до OD-7);
#     PROTECTIVE_LEVEL_UPDATED   -> NO_BOOL (структурно никогда не True);
#     ERROR                      -> NO_BOOL;
#     неизвестный/повреждённый конверт -> ADAPTATION_ERROR;
#     несовпадение self-hash     -> ADAPTATION_ERROR;
#     отсутствие записи в таблице -> NO_BOOL.
#   Никакой truthiness; никакого bool(value); никакого implicit coercion;
#   никакого missing->False; никакого default mapping; никакого
#   самостоятельного решения торговой семантики.
#
# ЧЕТЫРЁХЗНАЧНАЯ ТАКСОНОМИЯ (§7.2):
#   MAPPED_TRUE      — детерминированное True: ТОЛЬКО после ратификации
#                      таблицы владельцем (в Stage B недостижимо);
#   MAPPED_FALSE     — детерминированное False: ТОЛЬКО после ратификации
#                      (в Stage B недостижимо);
#   NO_BOOL          — индетерминизм: bool-значения НЕ существует для
#                      этого результата (нормальный статус-зависимый
#                      путь; wiring Stage F опускает ключ целиком ->
#                      существующий INDETERMINATE-путь E-47 без изменения
#                      evaluator'а);
#   ADAPTATION_ERROR — контрактное нарушение приёма (тип, подмена хеша,
#                      неизвестные значения); в wiring опускает ключ и
#                      журналируется в provenance; никогда не bool.
#
# ЧИСТОТА (§7.1): детерминированная чистая функция
#   (ExitResult, MappingRules, PolicyBinding) -> AdaptedExitDecision.
#   Никаких VPM чтений/записей; никаких стратегических параметров;
#   никакого изобретения исходов; никаких часов/случайности; никаких
#   ордеров/fills/positions/execution commands/broker requests.
#   Граница Decision Engine: НЕ импортирует и НЕ меняет decision_engine.
#   Wiring-интеграция — Stage F, не Stage B.
#
# ГРАНИЦЫ ИМПОРТА: stdlib, exit_result.py, errors.py, versioning.py.
#   ЗАПРЕЩЕНО: virtual_position, decision_engine, execution-слои,
#   broker/network/candidate (§15.2; AST-тест закрепляет).
#
# CORRECTION 01 (A): MappingRules владеет СОБСТВЕННОЙ защитной копией
#   таблицы, обёрнутой в неизменяемое представление (MappingProxyType).
#   Мутация исходного словаря вызывающей стороны после создания правил
#   и/или адаптера больше НЕ может изменить поведение адаптера — обход
#   fail-closed политики OD-2 через внешнюю ссылку невозможен.
#   Строгая валидация ключей/значений сохранена без изменений.

from __future__ import annotations

import enum
from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping, Optional

from .errors import ExitResultAdapterError
from .exit_result import (
    EventBinding,
    EvaluationStatus,
    ExitResult,
    TradingOutcome,
    recomputed_exit_result_sha256,
)
from .versioning import (
    MAPPING_TABLE_VERSION_UNRATIFIED,
    SUPPORTED_MAPPING_TABLE_VERSIONS,
    require_supported_version,
)


class AdaptedExitKind(enum.Enum):
    """Четырёхзначная таксономия результата адаптации (§7.2)."""

    MAPPED_TRUE = "MAPPED_TRUE"            # только после ратификации таблицы
    MAPPED_FALSE = "MAPPED_FALSE"          # только после ратификации таблицы
    NO_BOOL = "NO_BOOL"                    # bool-значения не существует
    ADAPTATION_ERROR = "ADAPTATION_ERROR"  # контрактное нарушение приёма


# --- стабильные machine-readable reason-коды (пиннинг тестами) -------------

REASON_RECEPTION_NOT_EXIT_RESULT = "ADAPTATION_RECEPTION_NOT_EXIT_RESULT"
REASON_RECEPTION_MALFORMED = "ADAPTATION_RECEPTION_MALFORMED_ENVELOPE"
REASON_EXIT_RESULT_TAMPERED = "ADAPTATION_EXIT_RESULT_SELF_HASH_MISMATCH"
REASON_UNKNOWN_STATUS = "ADAPTATION_UNKNOWN_STATUS"
REASON_UNKNOWN_OUTCOME = "ADAPTATION_UNKNOWN_OUTCOME"
REASON_EVALUATED_WITHOUT_OUTCOME = "ADAPTATION_EVALUATED_WITHOUT_OUTCOME"
REASON_MAPPED_BY_TABLE = "MAPPED_BY_RATIFIED_TABLE_ENTRY"
REASON_NO_BOOL_UNMAPPED = "NO_BOOL_UNMAPPED_OUTCOME_EMPTY_TABLE"

# Префикс статус-зависимых NO_BOOL-причин: NO_BOOL_STATUS_<STATUS_VALUE>
# (словарь статусов закрыт — коды стабильны и перечислимы).
REASON_NO_BOOL_STATUS_PREFIX = "NO_BOOL_STATUS_"


@dataclass(frozen=True)
class AdaptedExitDecision:
    """Типизированный результат адаптации (§7.2).

    НЕ сигнал, НЕ bool, НЕ ордер: только таксономия + причина +
    provenance (sha256 исходного результата, привязка к событию, версия
    таблицы) — каждое будущее bool трассируемо к точному исходному
    результату и набору правил (§7.1 provenance preservation).
    """

    kind: AdaptedExitKind
    reason: str                       # стабильный machine-readable код
    exit_result_sha256: str
    event_binding: Optional[EventBinding]
    mapping_table_version: str

    def __post_init__(self) -> None:
        if not isinstance(self.kind, AdaptedExitKind):
            raise ExitResultAdapterError(
                f"AdaptedExitDecision: поле 'kind': ожидается "
                f"AdaptedExitKind; получено {self.kind!r}")
        if isinstance(self.reason, bool) or \
                not isinstance(self.reason, str) or not self.reason:
            raise ExitResultAdapterError(
                f"AdaptedExitDecision: поле 'reason': ожидается непустая "
                f"строка; получено {self.reason!r}")
        if isinstance(self.exit_result_sha256, bool) or \
                not isinstance(self.exit_result_sha256, str):
            raise ExitResultAdapterError(
                f"AdaptedExitDecision: поле 'exit_result_sha256': "
                f"ожидается строка; получено "
                f"{self.exit_result_sha256!r} (тип "
                f"{type(self.exit_result_sha256).__name__})")
        if self.kind is AdaptedExitKind.ADAPTATION_ERROR:
            # Приём не состоялся: исходный конверт мог отсутствовать или
            # быть недостоверным. Пустая строка — честное "отсутствие
            # верифицируемого provenance" (никогда — синтетический хеш).
            pass
        elif not self.exit_result_sha256:
            raise ExitResultAdapterError(
                "AdaptedExitDecision: для MAPPED_*/NO_BOOL обязателен "
                "exit_result_sha256 верифицированного исходного конверта "
                "(provenance preservation, §7.1)")
        if self.kind is AdaptedExitKind.ADAPTATION_ERROR:
            if self.event_binding is not None and \
                    not isinstance(self.event_binding, EventBinding):
                raise ExitResultAdapterError(
                    f"AdaptedExitDecision: поле 'event_binding': при "
                    f"ADAPTATION_ERROR допустимы None или EventBinding; "
                    f"получено {type(self.event_binding).__name__}")
        elif not isinstance(self.event_binding, EventBinding):
            raise ExitResultAdapterError(
                f"AdaptedExitDecision: поле 'event_binding': ожидается "
                f"EventBinding из верифицированного конверта; получено "
                f"{type(self.event_binding).__name__}")
        if isinstance(self.mapping_table_version, bool) or \
                not isinstance(self.mapping_table_version, str) or \
                not self.mapping_table_version:
            raise ExitResultAdapterError(
                f"AdaptedExitDecision: поле 'mapping_table_version': "
                f"ожидается непустая строка; получено "
                f"{self.mapping_table_version!r}")


@dataclass(frozen=True)
class MappingRules:
    """Таблица преобразования (owner-owned половина, §7.4).

    table_version — версия набора правил; outcome_to_bool — ТОЛЬКО
    явные записи (без wildcard'ов и default'ов). В Stage B поддерживается
    ровно одна версия: exit_bool_mapping_v0_empty с ПУСТОЙ таблицей
    (ратификация OD-2 §2.2: финальное отображение — отдельное owner
    decision; внедрить нератифицированный маппинг через конструктор
    НЕВОЗМОЖНО — конструктор отклоняет непустую таблицу, см.
    ExitResultAdapter.__init__).

    CORRECTION 01 (A) — владение таблицей:
      MappingRules хранит СОБСТВЕННУЮ защитную копию переданного
      отображения (снимок на момент создания), обёрнутую в неизменяемое
      представление MappingProxyType. Гарантии после успешного создания:
        * мутация исходного словаря вызывающей стороны НЕ меняет
          MappingRules и НЕ меняет уже созданный ExitResultAdapter;
        * присваивание/удаление элементов публичного поля отклоняется
          (TypeError/AttributeError); присваивание самого поля отклонено
          frozen-датаclass'ом;
        * публичное чтение не выдаёт изменяемую внутреннюю ссылку.
      Только буквальные True/False, только точные ключи TradingOutcome,
      неизвестные ключи/wildcard'ы/строки запрещены; пустая таблица
      допустима. Frozen dataclass сам по себе не защищает вложенный
      mapping — потому защитная копия + неизменяемая оболочка.
    """

    table_version: str
    outcome_to_bool: Mapping

    def __post_init__(self) -> None:
        if isinstance(self.outcome_to_bool, bool) or \
                not isinstance(self.outcome_to_bool, Mapping):
            raise ExitResultAdapterError(
                f"MappingRules: поле 'outcome_to_bool': ожидается "
                f"отображение TradingOutcome -> bool; получено "
                f"{type(self.outcome_to_bool).__name__}")
        # CORRECTION 01 (A): снимок-владение. Валидация выполняется на
        # собственной копии (не на ссылке вызывающей стороны): объект
        # либо создаётся с неизменяемым снимком, либо не создаётся вовсе.
        # dict(...) — неглубокая копия достаточна: ключи — члены закрытого
        # enum, значения — буквальные bool (проверяется ниже).
        owned = MappingProxyType(dict(self.outcome_to_bool))
        for key, value in owned.items():
            if not isinstance(key, TradingOutcome):
                raise ExitResultAdapterError(
                    f"MappingRules: ключ {key!r} вне закрытого словаря "
                    f"TradingOutcome (только явные записи; никаких "
                    f"wildcard'ов)")
            if value is not True and value is not False:
                raise ExitResultAdapterError(
                    f"MappingRules: значение для {key.value} должно быть "
                    f"буквально True/False (никакой truthiness-коэрции); "
                    f"получено {value!r} (тип {type(value).__name__})")
        object.__setattr__(self, "outcome_to_bool", owned)


@dataclass(frozen=True)
class PolicyBinding:
    """Политическая привязка адаптера (§7.4; OD-12 shape).

    intrabar_policy_version — версия IntrabarPolicy (OD-1 НЕ решён:
    правило остаётся owner decision; версия — носитель будущей
    ратификации, не её замена);
    ambiguous_bar_status — статус, который адаптер/wiring обязан
    использовать при внутрибарной неоднозначности: ратифицированный
    дефолт BLOCKED_EVALUATION (SEMANTIC_OWNER, ATD-7) до OD-1.
    Любой не-EVALUATED статус допустим владельцем в будущем; EVALUATED
    запрещён по конструкции (неоднозначность никогда не «вычислена»).
    """

    intrabar_policy_version: str
    ambiguous_bar_status: EvaluationStatus = \
        EvaluationStatus.BLOCKED_EVALUATION

    def __post_init__(self) -> None:
        if isinstance(self.intrabar_policy_version, bool) or \
                not isinstance(self.intrabar_policy_version, str) or \
                not self.intrabar_policy_version:
            raise ExitResultAdapterError(
                f"PolicyBinding: поле 'intrabar_policy_version': "
                f"ожидается непустая строка; получено "
                f"{self.intrabar_policy_version!r}")
        if not isinstance(self.ambiguous_bar_status, EvaluationStatus):
            raise ExitResultAdapterError(
                f"PolicyBinding: поле 'ambiguous_bar_status': ожидается "
                f"EvaluationStatus; получено "
                f"{type(self.ambiguous_bar_status).__name__}")
        if self.ambiguous_bar_status is EvaluationStatus.EVALUATED:
            raise ExitResultAdapterError(
                "PolicyBinding: ambiguous_bar_status не может быть "
                "EVALUATED: внутрибарная неоднозначность никогда не "
                "является завершённой оценкой (fail-closed)")


class ExitResultAdapter:
    """Fail-closed scaffolding адаптера (§7.1-§7.3).

    Потребляет ТОЛЬКО конверты ExitResult (никогда — сырые block
    outputs как булевы). В Stage B принимает ровно одну таблицу:
    exit_bool_mapping_v0_empty, гарантированно пустую (конструктор
    отклоняет непустую outcome_to_bool как нератифицированное внедрение
    торговой семантики — ратификация OD-2 §2.2).
    """

    def __init__(self, mapping_rules: MappingRules,
                 policy_binding: Optional[PolicyBinding] = None) -> None:
        if not isinstance(mapping_rules, MappingRules):
            raise ExitResultAdapterError(
                f"ExitResultAdapter: 'mapping_rules': ожидается "
                f"MappingRules; получено {type(mapping_rules).__name__}")
        require_supported_version(
            mapping_rules.table_version,
            SUPPORTED_MAPPING_TABLE_VERSIONS,
            contract="ExitResultAdapter",
            field="table_version")
        if mapping_rules.table_version == MAPPING_TABLE_VERSION_UNRATIFIED:
            if len(mapping_rules.outcome_to_bool) != 0:
                raise ExitResultAdapterError(
                    "ExitResultAdapter: таблица "
                    f"{MAPPING_TABLE_VERSION_UNRATIFIED} обязана быть "
                    f"ПУСТОЙ: финальное bool-отображение исходов не "
                    f"ратифицировано (OD-2 §2.2); внедрение непустой "
                    f"таблицы — нератифицированное решение торговой "
                    f"семантики, отклонено fail-closed")
        if policy_binding is not None and \
                not isinstance(policy_binding, PolicyBinding):
            raise ExitResultAdapterError(
                f"ExitResultAdapter: 'policy_binding': ожидается "
                f"PolicyBinding или None; получено "
                f"{type(policy_binding).__name__}")
        self._mapping_rules = mapping_rules
        self._policy_binding = policy_binding

    # --- публичные свойства ------------------------------------------------

    @property
    def mapping_table_version(self) -> str:
        return self._mapping_rules.table_version

    @property
    def policy_binding(self) -> Optional[PolicyBinding]:
        return self._policy_binding

    # --- адаптация ---------------------------------------------------------

    def adapt(self, result: ExitResult) -> AdaptedExitDecision:
        """Чистая детерминированная адаптация (§7.2/§7.3).

        Ошибки НЕ поднимаются: каждое контрактное нарушение приёма
        представлено как ADAPTATION_ERROR c стабильной причиной; ни один
        путь не производит bool без явной ратифицированной записи
        таблицы; никакой truthiness/коэрции (значения MAPPED_* — только
        буквальные bool-записи ратифицированной таблицы, недостижимые в
        Stage B — тест закрепляет).
        """
        binding = getattr(result, "event_binding", None)
        source_sha = getattr(result, "exit_result_sha256", None)

        def decision(kind: AdaptedExitKind, reason: str) -> AdaptedExitDecision:
            # Единая точка сборки результата: provenance из исходного
            # конверта, когда он доступен.
            return AdaptedExitDecision(
                kind=kind,
                reason=reason,
                exit_result_sha256=(
                    source_sha if isinstance(source_sha, str)
                    and source_sha else ""),
                event_binding=binding,
                mapping_table_version=self._mapping_rules.table_version,
            )

        # 1) Приём: только валидный ExitResult (никогда — сырые значения).
        if not isinstance(result, ExitResult):
            return decision(AdaptedExitKind.ADAPTATION_ERROR,
                            REASON_RECEPTION_NOT_EXIT_RESULT)

        # 2) Самоверификация конверта (hash-first приём; §7.3(7)):
        #    подмена содержимого -> ADAPTATION_ERROR, никогда не адаптация.
        #    Конверт, над которым невозможен даже корректный recompute
        #    (подделка вне фабрики с не-enum полями), отклоняется как
        #    неисправимый (malformed) — исключение НЕ превращается в
        #    успешное значение (fail-closed, ТЗ §9(6)).
        try:
            recomputed = recomputed_exit_result_sha256(result)
        except Exception:
            return decision(AdaptedExitKind.ADAPTATION_ERROR,
                            REASON_RECEPTION_MALFORMED)
        if recomputed != result.exit_result_sha256:
            return decision(AdaptedExitKind.ADAPTATION_ERROR,
                            REASON_EXIT_RESULT_TAMPERED)

        status = result.evaluation_status
        if not isinstance(status, EvaluationStatus):
            # Достижимо только для подделанного объекта вне фабрики;
            # fail-closed, никогда не bool (§7.3(5)).
            return decision(AdaptedExitKind.ADAPTATION_ERROR,
                            REASON_UNKNOWN_STATUS)

        # 3) Не-EVALUATED -> NO_BOOL всегда (§7.3(1)): NO_POSITION != NO_EXIT
        #    (§7.3(2)); PROTECTIVE/partial-правила применимы только к
        #    EVALUATED. Никакой не-EVALUATED статус не становится False.
        if status is not EvaluationStatus.EVALUATED:
            return decision(
                AdaptedExitKind.NO_BOOL,
                REASON_NO_BOOL_STATUS_PREFIX + status.value)

        # 4) EVALUATED: исход обязателен (конструкция гарантирует;
        #    защита от подделок вне фабрики — fail-closed).
        outcome = result.trading_outcome
        if not isinstance(outcome, TradingOutcome):
            if outcome is None:
                return decision(AdaptedExitKind.ADAPTATION_ERROR,
                                REASON_EVALUATED_WITHOUT_OUTCOME)
            return decision(AdaptedExitKind.ADAPTATION_ERROR,
                            REASON_UNKNOWN_OUTCOME)

        # 5) Явный lookup в таблице: только буквальные записи (True/False
        #    по identity — никакой truthiness/коэрции int<->bool). При
        #    пустой v0-таблице lookup ВСЕГДА промахивается -> NO_BOOL
        #    (§7.4); MAPPED_* достижимы только после ратификации таблицы
        #    владельцем и расширения SUPPORTED_MAPPING_TABLE_VERSIONS.
        if outcome not in self._mapping_rules.outcome_to_bool:
            return decision(AdaptedExitKind.NO_BOOL, REASON_NO_BOOL_UNMAPPED)
        mapped = self._mapping_rules.outcome_to_bool.get(outcome)
        if mapped is True:
            return decision(AdaptedExitKind.MAPPED_TRUE,
                            REASON_MAPPED_BY_TABLE)
        if mapped is False:
            return decision(AdaptedExitKind.MAPPED_FALSE,
                            REASON_MAPPED_BY_TABLE)
        # Защитная ветвь: не-bool запись не проходит конструктор
        # MappingRules; fail-closed без коэрции (§7.3(8)).
        return decision(AdaptedExitKind.NO_BOOL, REASON_NO_BOOL_UNMAPPED)
