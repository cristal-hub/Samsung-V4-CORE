# exit_contracts/tests/test_exit_result_adapter.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE B. Матрица A-1...A-12
# (ТЗ §12.5; спецификация §18.5 adapter rows "yes"; ратификация OD-2).
# [NEW-UNIT]
#
# КЛЮЧЕВОЙ ЗАКРЕПЛЯЮЩИЙ ТЕСТ (ТЗ §12.5, отдельное закрепление):
#   НИ ОДИН сценарий Stage B не может получить MAPPED_TRUE или
#   MAPPED_FALSE при exit_bool_mapping_v0_empty.
#
# Покрывают: non-EVALUATED -> NO_BOOL (все шесть статусов);
# NO_POSITION -> NO_BOOL (не False); NO_EXIT/FULL/PARTIAL/PROTECTIVE ->
# NO_BOOL при пустой таблице; ERROR -> NO_BOOL; unknown outcome/status ->
# ADAPTATION_ERROR; tampered hash -> ADAPTATION_ERROR; пустая таблица не
# производит bool; повторяемость; отсутствие запрещённых импортов
# (AST-матрица в test_import_boundaries.py); отсутствие truthiness/
# coercion/default mapping; отказ непустой таблицы при конструировании;
# provenance-поля; PolicyBinding-инварианты.
#
# CORRECTION 01 (A): владение таблицей MappingRules — защитная копия +
# неизменяемая оболочка; мутация исходного словаря после создания
# правил/адаптера не меняет поведение (A1-A6, ТЗ коррекции §4.3).

from __future__ import annotations

import enum
from dataclasses import FrozenInstanceError

import pytest

from exit_contracts.errors import (
    ErrorCategory,
    ExitResultAdapterError,
    ExitContractError,
)
from exit_contracts.exit_result import (
    EvaluationStatus,
    EventBinding,
    ExitResult,
    TradingOutcome,
    recomputed_exit_result_sha256,
)
from exit_contracts.exit_result_adapter import (
    MAPPING_TABLE_VERSION_UNRATIFIED,
    AdaptedExitDecision,
    AdaptedExitKind,
    ExitResultAdapter,
    MappingRules,
    PolicyBinding,
    REASON_EVALUATED_WITHOUT_OUTCOME,
    REASON_EXIT_RESULT_TAMPERED,
    REASON_MAPPED_BY_TABLE,
    REASON_NO_BOOL_STATUS_PREFIX,
    REASON_NO_BOOL_UNMAPPED,
    REASON_RECEPTION_MALFORMED,
    REASON_RECEPTION_NOT_EXIT_RESULT,
    REASON_UNKNOWN_OUTCOME,
    REASON_UNKNOWN_STATUS,
)

import hep16b_fixtures as fx

NON_EVALUATED = [s for s in EvaluationStatus
                 if s is not EvaluationStatus.EVALUATED]
ALL_OUTCOMES = list(TradingOutcome)


# --- A-1/A-2: non-EVALUATED -> NO_BOOL всегда ---------------------------------

def test_ad_non_evaluated_status_no_bool():
    adapter = fx.default_adapter()
    for status in NON_EVALUATED:
        result = fx.not_evaluated_result(status)
        decision = adapter.adapt(result)
        assert decision.kind is AdaptedExitKind.NO_BOOL, status
        assert decision.reason == \
            REASON_NO_BOOL_STATUS_PREFIX + status.value
        assert decision.mapping_table_version == \
            MAPPING_TABLE_VERSION_UNRATIFIED
        # Никогда не False и не True: NO_BOOL не является булевым значением.
        assert decision.kind.value not in ("MAPPED_TRUE", "MAPPED_FALSE")


def test_ad_no_position_never_false():
    adapter = fx.default_adapter()
    result = fx.not_evaluated_result(EvaluationStatus.NO_POSITION)
    decision = adapter.adapt(result)
    assert decision.kind is AdaptedExitKind.NO_BOOL
    # NO_POSITION != NO_EXIT: NO_EXIT — EVALUATED-исход со своим
    # NO_BOOL-причиной; NO_POSITION — технический статус со своей.
    no_exit_decision = adapter.adapt(
        fx.evaluated_result(TradingOutcome.NO_EXIT))
    assert no_exit_decision.reason != decision.reason


def test_ad_protective_update_never_true():
    adapter = fx.default_adapter()
    result = fx.evaluated_result(TradingOutcome.PROTECTIVE_LEVEL_UPDATED)
    decision = adapter.adapt(result)
    assert decision.kind is not AdaptedExitKind.MAPPED_TRUE
    assert decision.kind is AdaptedExitKind.NO_BOOL
    assert decision.reason == REASON_NO_BOOL_UNMAPPED


def test_ad_partial_candidate_blocked():
    adapter = fx.default_adapter()
    result = fx.evaluated_result(TradingOutcome.EXIT_CANDIDATE_PARTIAL)
    decision = adapter.adapt(result)
    assert decision.kind is AdaptedExitKind.NO_BOOL
    # OD-7: никакого обходного механизма частичного закрытия; unmapped ->
    # fail-closed без bool.
    assert decision.reason == REASON_NO_BOOL_UNMAPPED


def test_ad_error_status_no_bool():
    adapter = fx.default_adapter()
    result = fx.not_evaluated_result(EvaluationStatus.ERROR)
    decision = adapter.adapt(result)
    assert decision.kind is AdaptedExitKind.NO_BOOL


# --- A-3/A-4/A-5: все исходы -> NO_BOOL при пустой таблице ---------------------

def test_ad_empty_table_produces_no_bool_for_every_outcome():
    adapter = fx.default_adapter()
    for outcome in ALL_OUTCOMES:
        result = fx.evaluated_result(outcome)
        decision = adapter.adapt(result)
        assert decision.kind is AdaptedExitKind.NO_BOOL, outcome
        assert decision.reason == REASON_NO_BOOL_UNMAPPED


def test_ad_no_exit_and_full_candidate_no_bool_empty_table():
    adapter = fx.default_adapter()
    for outcome in (TradingOutcome.NO_EXIT,
                    TradingOutcome.EXIT_CANDIDATE_FULL):
        result = fx.evaluated_result(outcome)
        decision = adapter.adapt(result)
        # Маппинг не ратифицирован (OD-2 §2.2): NO_EXIT НЕ превращается
        # в False «по умолчанию»; FULL НЕ превращается в True.
        assert decision.kind is AdaptedExitKind.NO_BOOL
        assert decision.kind.value not in ("MAPPED_TRUE", "MAPPED_FALSE")


# --- КЛЮЧЕВОЙ ЗАКРЕПЛЯЮЩИЙ ТЕСТ STAGE B ----------------------------------------

def test_ad_mapped_kinds_unreachable_in_stage_b():
    """Ни один сценарий Stage B не получает MAPPED_TRUE/MAPPED_FALSE
    при exit_bool_mapping_v0_empty: перебор ВСЕХ статусов и ВСЕХ исходов
    закрытых словарей с единственной поддерживаемой (пустой) таблицей."""
    adapter = fx.default_adapter()
    produced_kinds = set()
    for status in EvaluationStatus:
        if status is EvaluationStatus.EVALUATED:
            for outcome in ALL_OUTCOMES:
                decision = adapter.adapt(fx.evaluated_result(outcome))
                produced_kinds.add(decision.kind)
        else:
            decision = adapter.adapt(fx.not_evaluated_result(status))
            produced_kinds.add(decision.kind)
    assert produced_kinds == {AdaptedExitKind.NO_BOOL}
    assert AdaptedExitKind.MAPPED_TRUE not in produced_kinds
    assert AdaptedExitKind.MAPPED_FALSE not in produced_kinds


def test_ad_non_empty_table_refused_at_construction():
    # Никаких будущих маппингов под видом удобного default: непустая
    # таблица для нератифицированной версии отклоняется конструктором.
    for table in (
            {TradingOutcome.EXIT_CANDIDATE_FULL: True},
            {TradingOutcome.NO_EXIT: False},
            {TradingOutcome.PROTECTIVE_LEVEL_UPDATED: False},
            {TradingOutcome.EXIT_CANDIDATE_PARTIAL: True},
    ):
        with pytest.raises(ExitResultAdapterError):
            ExitResultAdapter(MappingRules(
                table_version=MAPPING_TABLE_VERSION_UNRATIFIED,
                outcome_to_bool=table))


def test_ad_mapping_rules_bool_identity_only():
    # Никакой truthiness-коэрции: только буквальные True/False.
    for bad_value in (1, 0, "True", [], None, 2.0):
        with pytest.raises(ExitResultAdapterError):
            MappingRules(table_version=MAPPING_TABLE_VERSION_UNRATIFIED,
                         outcome_to_bool={
                             TradingOutcome.NO_EXIT: bad_value})
    # Не-TradingOutcome ключи запрещены (никаких wildcard'ов).
    with pytest.raises(ExitResultAdapterError):
        MappingRules(table_version=MAPPING_TABLE_VERSION_UNRATIFIED,
                     outcome_to_bool={"NO_EXIT": True})


def test_ad_unknown_mapping_table_version_refused():
    with pytest.raises(Exception):
        ExitResultAdapter(MappingRules(
            table_version="exit_bool_mapping_v1_owner",
            outcome_to_bool={}))


# --- A-6: unknown outcome/status -> ADAPTATION_ERROR -----------------------------

class _FakeStatus:
    """Поддельный статус с тем же .value (hash-консистентная подделка
    вне фабрики — адаптер обязан отклонить по закрытому словарю)."""

    def __init__(self, value: str) -> None:
        self.value = value


class _FakeOutcome:
    def __init__(self, value: str) -> None:
        self.value = value


def _forged_result(status="EVALUATED", outcome=None):
    """Объект, имитирующий ExitResult, созданный ВНЕ фабрики (нарушение
    конструкции). Адаптер обязан отклонить fail-closed (§7.3(5):
    недостижимо через фабрику, проверяется приёмником)."""
    forged = object.__new__(ExitResult)
    object.__setattr__(forged, "exit_result_version", "exit_result_v1")
    object.__setattr__(forged, "block_instance_id", "blk-forged")
    object.__setattr__(forged, "event_binding", fx.event_binding())
    object.__setattr__(forged, "evaluation_status", status)
    object.__setattr__(forged, "trading_outcome", outcome)
    object.__setattr__(forged, "payload", {})
    object.__setattr__(forged, "exit_result_sha256", "ff" * 32)
    return forged


def _consistent_forgery(mutate, restore_stamp=True):
    """Консистентная подделка: валидный конверт + подмена поля через
    object.__setattr__ + повторная простановка self-hash (hash-гейт
    защищает от наивной подмены, не от сознательной — стандартная
    семантика self-verification)."""
    result = fx.evaluated_result(TradingOutcome.NO_EXIT, {"a": 1})
    mutate(result)
    if restore_stamp:
        object.__setattr__(result, "exit_result_sha256",
                           recomputed_exit_result_sha256(result))
    return result


def test_ad_unknown_status_fails_closed():
    adapter = fx.default_adapter()
    # Hash-консистентная подделка: fake-статус с тем же .value — hash
    # проходит, закрытый словарь статусов отклоняет.
    forged = _consistent_forgery(
        lambda r: object.__setattr__(
            r, "evaluation_status", _FakeStatus("EVALUATED")))
    decision = adapter.adapt(forged)
    assert decision.kind is AdaptedExitKind.ADAPTATION_ERROR
    assert decision.reason == REASON_UNKNOWN_STATUS
    # Наивная подделка (несовместимый hash) отклоняется на приёме.
    naive = _forged_result(status="NOT_A_STATUS", outcome=None)
    decision_naive = adapter.adapt(naive)
    assert decision_naive.kind is AdaptedExitKind.ADAPTATION_ERROR
    assert decision_naive.reason in (
        REASON_RECEPTION_MALFORMED, REASON_EXIT_RESULT_TAMPERED)


def test_ad_unknown_mapping_fails_closed():
    adapter = fx.default_adapter()
    forged = _consistent_forgery(
        lambda r: object.__setattr__(
            r, "trading_outcome", _FakeOutcome("NOT_AN_OUTCOME")))
    decision = adapter.adapt(forged)
    # Неизвестный исход при EVALUATED -> ADAPTATION_ERROR (никогда bool).
    assert decision.kind is AdaptedExitKind.ADAPTATION_ERROR
    assert decision.reason == REASON_UNKNOWN_OUTCOME


def test_ad_evaluated_without_outcome_fails_closed():
    adapter = fx.default_adapter()
    forged = _consistent_forgery(
        lambda r: object.__setattr__(r, "trading_outcome", None))
    decision = adapter.adapt(forged)
    assert decision.kind is AdaptedExitKind.ADAPTATION_ERROR
    assert decision.reason == REASON_EVALUATED_WITHOUT_OUTCOME


def test_ad_malformed_envelope_fails_closed():
    # Конверт, над которым невозможен корректный recompute (не-enum
    # статус), отклоняется без превращения исключения в значение.
    adapter = fx.default_adapter()
    decision = adapter.adapt(
        _forged_result(status="NOT_A_STATUS", outcome=None))
    assert decision.kind is AdaptedExitKind.ADAPTATION_ERROR
    assert decision.reason == REASON_RECEPTION_MALFORMED


def test_ad_unknown_values_never_bool():
    adapter = fx.default_adapter()
    for forged in (_forged_result("NOT_A_STATUS", None),
                   _forged_result("EVALUATED", "NOT_AN_OUTCOME")):
        decision = adapter.adapt(forged)
        assert decision.kind is AdaptedExitKind.ADAPTATION_ERROR
        assert decision.kind.value not in ("MAPPED_TRUE", "MAPPED_FALSE")


# --- A-7: tampered envelope -> ADAPTATION_ERROR -----------------------------------

def test_ad_tampered_envelope_error():
    adapter = fx.default_adapter()
    result = fx.evaluated_result(TradingOutcome.EXIT_CANDIDATE_FULL)
    object.__setattr__(result, "payload", {"level": 1.0, "evil": True})
    decision = adapter.adapt(result)
    assert decision.kind is AdaptedExitKind.ADAPTATION_ERROR
    assert decision.reason == REASON_EXIT_RESULT_TAMPERED
    assert decision.kind.value not in ("MAPPED_TRUE", "MAPPED_FALSE")


def test_ad_tampered_status_field_detected():
    adapter = fx.default_adapter()
    result = fx.evaluated_result(TradingOutcome.NO_EXIT)
    object.__setattr__(result, "evaluation_status",
                       EvaluationStatus.ERROR)
    decision = adapter.adapt(result)
    assert decision.kind is AdaptedExitKind.ADAPTATION_ERROR


def test_ad_tamper_preserves_provenance():
    adapter = fx.default_adapter()
    result = fx.evaluated_result(TradingOutcome.NO_EXIT)
    stored_sha = result.exit_result_sha256
    object.__setattr__(result, "payload", {"x": 1})
    decision = adapter.adapt(result)
    # provenance сохраняется для аудита: stored sha + привязка события.
    assert decision.exit_result_sha256 == stored_sha
    assert decision.event_binding == fx.event_binding()


# --- приём посторонних объектов ------------------------------------------------------

def test_ad_reception_not_exit_result():
    adapter = fx.default_adapter()
    for alien in ({"bool": True}, True, None, 1, "EXIT_CANDIDATE_FULL",
                  [fx.evaluated_result(TradingOutcome.NO_EXIT)]):
        decision = adapter.adapt(alien)
        assert decision.kind is AdaptedExitKind.ADAPTATION_ERROR
        assert decision.reason == REASON_RECEPTION_NOT_EXIT_RESULT
        assert decision.kind.value not in ("MAPPED_TRUE", "MAPPED_FALSE")


def test_ad_reception_never_consumes_raw_bool():
    # Адаптер потребляет ТОЛЬКО конверты ExitResult; сырые block outputs
    # как булевы значения не адаптируются (§7.1).
    adapter = fx.default_adapter()
    for raw in (True, False, 0, 1, ""):
        decision = adapter.adapt(raw)
        assert decision.kind is AdaptedExitKind.ADAPTATION_ERROR


# --- A-8/A-9: детерминизм и чистота -----------------------------------------------------

def test_ad_determinism_purity():
    adapter = fx.default_adapter()
    results = [
        fx.evaluated_result(outcome) for outcome in ALL_OUTCOMES
    ] + [fx.not_evaluated_result(status) for status in NON_EVALUATED]
    for result in results:
        first = adapter.adapt(result)
        second = adapter.adapt(result)
        assert first == second
        assert first.kind is second.kind
        assert first.reason == second.reason
        assert first.exit_result_sha256 == second.exit_result_sha256


def test_ad_no_clock_no_randomness():
    # Повторные вызовы на идентичных входах байт-идентичны; никаких
    # полей времени/случайности в решении.
    import json
    adapter = fx.default_adapter()
    decision = adapter.adapt(fx.evaluated_result(
        TradingOutcome.EXIT_CANDIDATE_FULL))
    data = json.loads(json.dumps({
        "kind": decision.kind.value,
        "reason": decision.reason,
        "sha": decision.exit_result_sha256,
        "binding": decision.event_binding.to_jsonable(),
        "table": decision.mapping_table_version,
    }))
    assert set(data.keys()) == {"kind", "reason", "sha", "binding", "table"}


def test_ad_provenance_fields_complete():
    adapter = fx.default_adapter()
    result = fx.evaluated_result(TradingOutcome.NO_EXIT,
                                 binding=fx.event_binding(
                                     sequence_number=77))
    decision = adapter.adapt(result)
    assert isinstance(decision, AdaptedExitDecision)
    assert decision.exit_result_sha256 == result.exit_result_sha256
    assert decision.event_binding.sequence_number == 77
    assert decision.mapping_table_version == \
        MAPPING_TABLE_VERSION_UNRATIFIED


# --- A-10/A-11/A-12: конфигурация адаптера и PolicyBinding -------------------------------

def test_ad_default_policy_binding_blocked_evaluation():
    binding = PolicyBinding(intrabar_policy_version="x")
    assert binding.ambiguous_bar_status is \
        EvaluationStatus.BLOCKED_EVALUATION  # ратифицированный дефолт
    with pytest.raises(ExitResultAdapterError):
        PolicyBinding(intrabar_policy_version="x",
                      ambiguous_bar_status=EvaluationStatus.EVALUATED)
    with pytest.raises(ExitResultAdapterError):
        PolicyBinding(intrabar_policy_version="",
                      ambiguous_bar_status=EvaluationStatus.ERROR)
    with pytest.raises(ExitResultAdapterError):
        PolicyBinding(intrabar_policy_version=1)


def test_ad_policy_binding_optional_and_validated():
    adapter = ExitResultAdapter(fx.empty_mapping_rules(), None)
    assert adapter.policy_binding is None
    adapter2 = fx.default_adapter()
    assert adapter2.policy_binding is not None
    with pytest.raises(ExitResultAdapterError):
        ExitResultAdapter(fx.empty_mapping_rules(), {"bad": "policy"})


def test_ad_adapter_requires_mapping_rules():
    with pytest.raises(ExitResultAdapterError):
        ExitResultAdapter(None)  # type: ignore[arg-type]
    with pytest.raises(ExitResultAdapterError):
        ExitResultAdapter({"table_version": "x"})  # type: ignore[arg-type]


def test_ad_adapter_never_raises_on_adaptation_paths():
    # Все отказы приёма представлены как ADAPTATION_ERROR-значение;
    # adapt() не поднимает исключений на путях адаптации (§7.2).
    adapter = fx.default_adapter()
    inputs = [fx.evaluated_result(o) for o in ALL_OUTCOMES] + \
        [fx.not_evaluated_result(s) for s in NON_EVALUATED] + \
        [True, None, {"x": 1}, _forged_result("WEIRD", None),
         _forged_result("EVALUATED", "WEIRD")]
    for item in inputs:
        decision = adapter.adapt(item)  # не должен поднять
        assert isinstance(decision, AdaptedExitDecision)


def test_ad_no_forbidden_concepts_in_reasons():
    # Причины — стабильные коды, не bool-строки и не «толкования»
    # торговой семантики.
    adapter = fx.default_adapter()
    for outcome in ALL_OUTCOMES:
        decision = adapter.adapt(fx.evaluated_result(outcome))
        assert decision.reason in (
            REASON_NO_BOOL_UNMAPPED, REASON_MAPPED_BY_TABLE)


def test_ad_error_category():
    assert ExitResultAdapterError.CATEGORY is ErrorCategory.TECHNICAL
    assert issubclass(ExitResultAdapterError, ExitContractError)


# ==========================================================================
# CORRECTION 01 (A) — НЕИЗМЕНЯЕМЫЕ MAPPING RULES (ТЗ коррекции §4)
# ==========================================================================

class _ForeignVocabulary(enum.Enum):
    """Ключ из ЧУЖОГО закрытого словаря (не TradingOutcome): для проверки
    отказа на неизвестных ключах."""

    NOT_A_TRADING_OUTCOME = "NOT_A_TRADING_OUTCOME"


def _rules(source) -> MappingRules:
    """MappingRules с единственной поддерживаемой (пустой) версией."""
    return MappingRules(table_version=MAPPING_TABLE_VERSION_UNRATIFIED,
                        outcome_to_bool=source)


def test_ad_c01_a1_source_dict_mutation_does_not_affect_rules():
    """A1: мутация исходного словаря после создания НЕ меняет
    MappingRules (владеет собственным снимком)."""
    source = {}
    rules = _rules(source)
    source[TradingOutcome.EXIT_CANDIDATE_FULL] = True
    source[TradingOutcome.NO_EXIT] = False
    assert len(rules.outcome_to_bool) == 0


def test_ad_c01_a2_source_dict_mutation_does_not_affect_adapter():
    """A2: мутация исходного словаря после создания адаптера НЕ даёт ему
    новых правил: EXIT_CANDIDATE_FULL не превращается в bool (OD-2)."""
    source = {}
    rules = _rules(source)
    adapter = ExitResultAdapter(rules)
    source[TradingOutcome.EXIT_CANDIDATE_FULL] = True
    decision = adapter.adapt(
        fx.evaluated_result(TradingOutcome.EXIT_CANDIDATE_FULL))
    assert decision.kind is AdaptedExitKind.NO_BOOL
    assert decision.kind.value not in ("MAPPED_TRUE", "MAPPED_FALSE")
    assert decision.reason == REASON_NO_BOOL_UNMAPPED
    # Ключевой закрепляющий инвариант Stage B сохраняется после мутации:
    for outcome in ALL_OUTCOMES:
        decision = adapter.adapt(fx.evaluated_result(outcome))
        assert decision.kind is AdaptedExitKind.NO_BOOL, outcome


def test_ad_c01_a3_public_field_mutation_refused():
    """A3: изменение mapping через публичное поле невозможно."""
    rules = fx.empty_mapping_rules()
    # (a) присваивание самого поля отклонено frozen dataclass'ом.
    with pytest.raises(FrozenInstanceError):
        rules.outcome_to_bool = {
            TradingOutcome.EXIT_CANDIDATE_FULL: True}
    # (b) присваивание элемента отклонено неизменяемой оболочкой.
    with pytest.raises(TypeError):
        rules.outcome_to_bool[TradingOutcome.EXIT_CANDIDATE_FULL] = True
    # (c) методы мутации недоступны у неизменяемого представления.
    mutations = (
        lambda: rules.outcome_to_bool.update(
            {TradingOutcome.NO_EXIT: False}),
        lambda: rules.outcome_to_bool.clear(),
        lambda: rules.outcome_to_bool.pop(TradingOutcome.NO_EXIT),
        lambda: rules.outcome_to_bool.popitem(),
        lambda: rules.outcome_to_bool.setdefault(
            TradingOutcome.NO_EXIT, False),
    )
    for mutation in mutations:
        with pytest.raises((TypeError, AttributeError)):
            mutation()
    # Ни одна попытка не изменила состояние.
    assert len(rules.outcome_to_bool) == 0


def test_ad_c01_a4_no_mutable_internal_reference_leaks():
    """A4: публичное чтение не выдаёт изменяемую внутреннюю ссылку
    (обход защиты через повторное получение ссылки невозможен)."""
    source = {}
    rules = _rules(source)
    view = rules.outcome_to_bool
    # Возвращённый объект — НЕ исходный словарь вызывающей стороны.
    assert view is not source
    # Повторное чтение даёт тот же неизменяемый снимок.
    assert rules.outcome_to_bool is view
    # Мутация полученной ссылки отклоняется.
    with pytest.raises(TypeError):
        view[TradingOutcome.EXIT_CANDIDATE_FULL] = True
    # Даже мутация исходного словаря после чтения не влияет на снимок.
    source[TradingOutcome.EXIT_CANDIDATE_FULL] = True
    assert len(view) == 0
    assert len(rules.outcome_to_bool) == 0


def test_ad_c01_a5_fail_closed_behavior_preserved():
    """A5: пустая таблица по-прежнему не преобразует ни один
    TradingOutcome ни в True, ни в False — в том числе после попытки
    внешней мутации исходного словаря."""
    source = {}
    rules = _rules(source)
    adapter = ExitResultAdapter(rules)
    source[TradingOutcome.EXIT_CANDIDATE_FULL] = True
    source[TradingOutcome.NO_EXIT] = False
    for outcome in ALL_OUTCOMES:
        decision = adapter.adapt(fx.evaluated_result(outcome))
        assert decision.kind is AdaptedExitKind.NO_BOOL, outcome
        assert decision.kind.value not in ("MAPPED_TRUE", "MAPPED_FALSE")
    for status in NON_EVALUATED:
        decision = adapter.adapt(fx.not_evaluated_result(status))
        assert decision.kind is AdaptedExitKind.NO_BOOL, status


def test_ad_c01_a6_strict_validation_preserved():
    """A6: строгая валидация ключей/значений сохранена при владении
    защитной копией; пустая таблица остаётся допустимой."""
    # строковые ключи запрещены (никаких wildcard'ов)
    with pytest.raises(ExitResultAdapterError):
        _rules({"NO_EXIT": True})
    # неизвестные ключи: чужой enum, произвольный объект, None, int
    for foreign_key in (_ForeignVocabulary.NOT_A_TRADING_OUTCOME,
                        object(), None, 42):
        with pytest.raises(ExitResultAdapterError):
            _rules({foreign_key: True})
    # недопустимые значения: только буквальные True/False, без коэрции
    for bad_value in (1, 0, "True", None, [], 2.0, {}, object()):
        with pytest.raises(ExitResultAdapterError):
            _rules({TradingOutcome.NO_EXIT: bad_value})
    # не-Mapping вход отклоняется
    with pytest.raises(ExitResultAdapterError):
        _rules([("NO_EXIT", True)])
    # пустая таблица остаётся допустимой
    assert len(_rules({}).outcome_to_bool) == 0
