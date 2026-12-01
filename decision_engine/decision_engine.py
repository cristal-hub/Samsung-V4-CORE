# decision_engine/decision_engine.py
# SAMSUNG V4 — STAGE H.6.1. Decision Engine. Оркестратор решения
# (ТЗ §5.9; P-10, P-17, P-18..P-20, P-24, P-25; Q-1, Q-2, Q-5, Q-6, Q-7).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# Единственная публичная точка вычисления:
#   DecisionEngine(config, definition, profile,
#                  specification_registry).decide(input) -> DecisionResult
#
# Порядок decide() (неизменен):
#   1. типовая проверка DecisionInput;
#   2. кросс-проверка identity входа и проверка каденции/типа события;
#   3. SESSION_* → NO_DECISION / SESSION_BOUNDARY;
#   4. RESET (kind="reset") → сброс DecisionState без торгового решения;
#   5. событие не выбрано каденцией → диагностическая запись
#      CADENCE_NOT_SELECTED (решения нет);
#   6. дедупликация (P-19);
#   7. вычисление условий; 8. mandatory; 9. veto; 10. scoring;
#   11. exit; 12. сборка immutable DecisionResult; 13. запись в журнал.
#
# DecisionEvaluationError перехватывается на уровне ОДНОГО решения →
# DECISION_ERROR (обработка независимых последующих событий
# продолжается). DecisionConfigError/DecisionInputError НЕ маскируются.
# DecisionStateError (коррекции H.6.1.1/H.6.1.2/H.6.1.3, P-23/P-24)
# НЕ маскируется и НЕ превращается в DECISION_ERROR: экземпляр
# приостанавливается до внешнего сброса владельцем (RESET kind="reset"
# восстанавливает), исходная ошибка выбрасывается дальше; журнал
# append-only; обычный DecisionResult (включая DECISION_ERROR) для
# такого события НЕ создаётся. Коррекция H.6.1.2 (Blocker №3): единый
# безопасный механизм обновления состояния (_apply_state_updates_safely)
# применяет эту семантику НА ЛЮБОМ пути — при успешном вычислении, при
# обработке DecisionEvaluationError/DecisionResultError/общего Exception
# и при дедуп-регистрации P-19 (исключение, возникшее внутри
# обработчика, не перехватывается соседним except того же try — поэтому
# механизм встроен в каждый путь обновления состояния). Коррекция
# H.6.1.3: в трёх обработчиках ошибок обновление состояния выполняется
# ПЕРЕД созданием error-результата — при DecisionStateError объект
# DECISION_ERROR вообще не строится (порядок операций исключает
# создание DECISION_ERROR для события, завершившегося StateError).
#
# Q-7 (§6.10; коррекции H.6.1.1/H.6.1.2): неопределённая exit-логика
# (INDETERMINATE) даёт NO_DECISION / EXIT_INDETERMINATE и имеет
# ПРИОРИТЕТ над ЛЮБЫМ исходом entry-логики (коррекция H.6.1.2,
# Blocker №1): ENTRY_CANDIDATE при неопределённом exit запрещён
# (неопределённость не может стать разрешением на вход), ENTRY_REJECTED
# при неопределённом exit также запрещён. EXIT_REJECTED — только при
# полном достоверном вычислении всех правил без срабатываний.
# Отсутствие exit-логики (NOT_EVALUATED) — штатная entry-семантика.
#
# Трасса (коррекция H.6.1.2, Blocker №2): итоговый conditions_trace
# содержит диагностические записи И entry-условий, И exit-правил
# (каждое exit-правило — в нормативной схеме записи трассы §3.2:
# идентификатор правила, экземпляр, выход, предикат is_true, значение,
# исход, причина); объединение детерминировано, без дубликатов;
# публичная схема DecisionResult и алгоритм decision_sha256
# (canonical_sha256 по payload, без системного времени) не меняются —
# трасса входит в payload и детерминированно влияет на hash.
#
# Никаких lifecycle-вызовов H.3, I/O, системного времени, случайности,
# сети, брокера.

from __future__ import annotations

from typing import Any, Dict, Mapping, Optional, Tuple

from parameter_profiles.model import ParameterProfile
from parameter_profiles.validate import validate_profile
from strategy_definitions.model import DefinitionDocument
from block_registry.registry import BlockRegistry

from decision_engine.condition_evaluator import (
    ConditionEvaluator,
    StateView,
    build_condition_key,
)
from decision_engine.decision_config import (
    CADENCE_BAR_ONLY,
    DecisionConfig,
    compute_decision_config_sha256,
)
from decision_engine.decision_input import DecisionInput
from decision_engine.decision_journal import DecisionJournal
from decision_engine.decision_model import (
    CATEGORY_REASON_SETS,
    DecisionKind,
    DecisionReason,
    DecisionResult,
    DecisionResultError,
    EntryDecisionPart,
    EntryPartStatus,
    ExitDecisionPart,
    ExitPartStatus,
    ConditionTraceEntry,
    build_decision_result,
)
from decision_engine.errors import (
    DecisionConfigError,
    DecisionEvaluationError,
    DecisionInputError,
    DecisionStateError,
)
from decision_engine.logic_evaluator import (
    EntryLogicEvaluator,
    ExitLogicEvaluator,
)
from decision_engine.scoring_evaluator import ScoringEvaluator

# Типы событий H.3 (закрытый набор [ФАКТ])
EVENT_MARKET_DATA = "MARKET_DATA_UPDATE"
EVENT_BAR_CLOSED = "BAR_CLOSED"
EVENT_SESSION_STARTED = "SESSION_STARTED"
EVENT_SESSION_ENDED = "SESSION_ENDED"
EVENT_RESET_REQUESTED = "RESET_REQUESTED"

SESSION_EVENT_TYPES = (EVENT_SESSION_STARTED, EVENT_SESSION_ENDED)


class DecisionEngine:
    """Вычислительный слой решений H.6 (не торговый робот).

    Конструктор: проверка конфигурации → validate_profile РОВНО ОДИН
    раз (принятый контракт H.2, P-17) → кросс-проверка identity/hash
    (при переданном instance, G-05) → проверка порога Q-1 → проверка
    выходных привязок (P-1/P-2) → вычисление decision_config_sha256
    (G-10) → фиксация множества condition_key (P-13.6).
    """

    def __init__(self, config: DecisionConfig,
                 definition: DefinitionDocument,
                 profile: ParameterProfile,
                 specification_registry: BlockRegistry,
                 *, instance=None,
                 state: Optional[Any] = None,
                 journal: Optional[DecisionJournal] = None) -> None:
        # --- 1. типовые проверки конфигурации/артефактов -------------------
        if not isinstance(config, DecisionConfig):
            raise DecisionConfigError(
                "config обязан быть DecisionConfig (decision_engine)")
        if not isinstance(definition, DefinitionDocument):
            raise DecisionConfigError(
                "definition обязан быть DefinitionDocument (H.2)")
        if not isinstance(profile, ParameterProfile):
            raise DecisionConfigError(
                "profile обязан быть ParameterProfile (H.2)")
        if not isinstance(specification_registry, BlockRegistry):
            raise DecisionConfigError(
                "specification_registry обязан быть BlockRegistry (H.2)")

        self._config = config
        self._definition = definition
        self._registry = specification_registry
        self._state = state if state is not None else _new_state()
        self._journal = journal if journal is not None else DecisionJournal()

        # --- 2. validate_profile РОВНО ОДИН раз (P-17, G-06) ---------------
        try:
            self._validated = validate_profile(
                profile, definition, specification_registry)
        except Exception as exc:
            raise DecisionConfigError(
                f"validate_profile отклонил профиль "
                f"{profile.profile_id!r}/{profile.profile_version!r} для "
                f"стратегии {definition.strategy_id!r}: "
                f"{type(exc).__name__}: {exc} (P-17/G-06)") from exc

        # --- 3. кросс-проверка identity/hash (P-17/G-05) --------------------
        if instance is not None:
            self._check_instance_identity(instance)

        # --- 4. проверка порога Q-1 (при наличии scoring_groups) -----------
        self._threshold_value: Optional[float] = None
        scoring_groups = self._entry_logic_groups()
        if scoring_groups:
            self._threshold_value = self._validate_threshold_q1(
                scoring_groups)

        # --- 5. проверка выходных привязок (P-1/P-2) ------------------------
        (self._effective_condition_outputs,
         self._effective_rule_outputs,
         self._condition_keys) = self._resolve_bindings()

        # --- 6. decision_config_sha256 (P-1.3/G-10) --------------------------
        self._decision_config_sha256 = compute_decision_config_sha256(
            definition_sha256=definition.definition_sha256(),
            profile_hash=self._validated.profile_hash,
            config_hash=self._validated.config_hash,
            effective_condition_bindings=self._effective_condition_outputs,
            effective_rule_bindings=self._effective_rule_outputs,
            scoring_threshold_param=config.scoring_threshold_param,
            cadence_mode=config.cadence_mode,
            policy_version=config.policy_version,
        )

        # --- 7. фиксация множества condition_key (P-13.6) --------------------
        self._state.register_expected_condition_keys(self._condition_keys)

        # --- 8. вычислители ---------------------------------------------------
        self._condition_evaluator = ConditionEvaluator()
        self._scoring_evaluator = ScoringEvaluator(
            self._condition_evaluator,
            self._config.scoring_threshold_param
            if scoring_groups else None)
        self._entry_evaluator = EntryLogicEvaluator(
            self._condition_evaluator, self._scoring_evaluator)
        self._exit_evaluator = ExitLogicEvaluator()

    # --- публичные свойства ---------------------------------------------------

    @property
    def config(self) -> DecisionConfig:
        return self._config

    @property
    def definition(self) -> DefinitionDocument:
        return self._definition

    @property
    def state(self):
        """Состояние решений H.6 (DecisionState) — только в памяти."""
        return self._state

    @property
    def journal(self) -> DecisionJournal:
        """Append-only журнал решений (публичный интерфейс записи — P-26)."""
        return self._journal

    @property
    def profile_hash(self) -> str:
        return self._validated.profile_hash

    @property
    def config_hash(self) -> str:
        return self._validated.config_hash

    @property
    def definition_sha256(self) -> str:
        return self._definition.definition_sha256()

    @property
    def decision_config_sha256(self) -> str:
        return self._decision_config_sha256

    @property
    def condition_keys(self) -> Tuple[Tuple, ...]:
        """Множество condition_key, выведенное из замороженных входов."""
        return tuple(self._condition_keys)

    @property
    def normalized_params(self) -> Mapping[str, Any]:
        return self._validated.normalized_params

    # --- конструирование: проверки ---------------------------------------------

    def _entry_logic_groups(self):
        entry_logic = self._definition.entry_logic
        if not entry_logic:
            return None
        return entry_logic.get("scoring_groups") or None

    def _validate_threshold_q1(self, scoring_groups) -> float:
        """Q-1 [ЗАФИКСИРОВАНО]: имя порога — явное поле конфигурации;
        параметр обязан существовать в normalized_params, быть
        int|float (не bool) и конечным; иначе DecisionConfigError ПРИ
        КОНСТРУИРОВАНИИ. Никакого порога по умолчанию (D-08/D-14/D-15).
        """
        name = self._config.scoring_threshold_param
        if not name:
            raise DecisionConfigError(
                "в definition присутствуют scoring_groups, но "
                "scoring_threshold_param не задан в конфигурации (Q-1: "
                "явное имя порога обязательно; никакого глобального "
                "имени и значения по умолчанию)")
        normalized = self._validated.normalized_params
        if name not in normalized:
            raise DecisionConfigError(
                f"параметр порога {name!r} (scoring_threshold_param) "
                "отсутствует в normalized_params (Q-1/D-08: параметр "
                "обязан существовать; никакого порога по умолчанию)")
        value = normalized[name]
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise DecisionConfigError(
                f"значение порога {name!r}={value!r} не является числом "
                f"int|float (bool не допускается; Q-1/D-14)")
        if not (value == value) or value in (float("inf"),
                                             float("-inf")):
            raise DecisionConfigError(
                f"значение порога {name!r}={value!r} не конечно "
                f"(Q-1/D-15)")
        return float(value)

    def _block_outputs_of(self, instance_id: str) -> Tuple[str, ...]:
        block = self._definition.block_by_instance(instance_id)
        if block is None:
            raise DecisionConfigError(
                f"логика ссылается на неизвестный экземпляр "
                f"{instance_id!r} (definition валиден схемой H.2; "
                "защита глубины)")
        registration = self._registry.require(block.block_id,
                                              block.block_version)
        return tuple(registration.outputs)

    def _resolve_output(self, *, subject_id: str, key: str,
                        declared_output: Optional[str],
                        where: str) -> str:
        """P-1/P-2: явная привязка против BlockRegistration.outputs;
        одновыходный блок — привязка опциональна (единственный output);
        многовыходный без привязки — DecisionConfigError (fail-closed)."""
        outputs = self._block_outputs_of(subject_id)
        if declared_output is not None:
            if declared_output not in outputs:
                raise DecisionConfigError(
                    f"{where}: привязка {key!r} → output "
                    f"{declared_output!r} не входит в объявленные "
                    f"outputs {list(outputs)} блока-субъекта "
                    f"{subject_id!r} (J-02)")
            return declared_output
        if len(outputs) == 1:
            return outputs[0]      # правило одновыходного блока P-2
        raise DecisionConfigError(
            f"{where}: блок-субъект {subject_id!r} объявляет несколько "
            f"outputs {list(outputs)}, явная привязка для {key!r} "
            "обязательна (G-1/P-1/P-2/F-08); никакой эвристики выбора")

    def _resolve_bindings(self) -> Tuple[Dict[str, str], Dict[str, str],
                                         Tuple[Tuple, ...]]:
        """Обход всех условий/правил definition: эффективные привязки,
        ключи P-13.0, консистентность оператора/операнда (A-06)."""
        condition_outputs: Dict[str, str] = {}
        rule_outputs: Dict[str, str] = {}
        keys: list = []
        bindings = self._config.output_bindings

        for condition in self._iter_conditions():
            condition_id = str(condition["condition_id"])
            instance_id = str(condition["instance_id"])
            where = f"condition {condition_id!r} (instance {instance_id!r})"
            declared = bindings.condition_bindings.get(condition_id)
            output_name = self._resolve_output(
                subject_id=instance_id, key=condition_id,
                declared_output=declared, where=where)
            # Конфликтующие привязки одного condition_id отклоняются
            # (P-13.0, свойство 1)
            existing = condition_outputs.get(condition_id)
            if existing is not None and existing != output_name:
                raise DecisionConfigError(
                    f"конфликтующие привязки condition_id "
                    f"{condition_id!r}: {existing!r} и {output_name!r} "
                    "(P-13.0: fail-closed)")
            condition_outputs[condition_id] = output_name
            operator = str(condition.get("operator"))
            if operator in ("is_true", "is_false") and \
                    condition.get("operand_param"):
                raise DecisionConfigError(
                    f"{where}: оператору {operator!r} operand_param "
                    "запрещён схемой H.2 (A-06: конфигурация "
                    "отклонена до исполнения)")
            if operator not in ("is_true", "is_false") and \
                    not condition.get("operand_param"):
                raise DecisionConfigError(
                    f"{where}: оператор {operator!r} обязан иметь "
                    "operand_param (схема H.2)")
            keys.append(build_condition_key(condition, output_name))

        exit_logic = self._definition.exit_logic
        for rule in ((exit_logic.get("rules") or []) if exit_logic else []):
            rule_id = str(rule["rule_id"])
            instance_id = str(rule["instance_id"])
            where = f"exit rule {rule_id!r} (instance {instance_id!r})"
            declared = bindings.rule_bindings.get(rule_id)
            output_name = self._resolve_output(
                subject_id=instance_id, key=rule_id,
                declared_output=declared, where=where)
            existing = rule_outputs.get(rule_id)
            if existing is not None and existing != output_name:
                raise DecisionConfigError(
                    f"конфликтующие привязки rule_id {rule_id!r}: "
                    f"{existing!r} и {output_name!r} (P-1 fail-closed)")
            rule_outputs[rule_id] = output_name

        # Дубликаты полных кортежей допустимы (P-13.9); множество —
        # без повторов, детерминированный порядок
        unique_keys = tuple(sorted(set(keys), key=repr))
        return condition_outputs, rule_outputs, unique_keys

    def _iter_conditions(self):
        entry_logic = self._definition.entry_logic
        if not entry_logic:
            return
        for section in ("mandatory", "veto"):
            for node in (entry_logic.get(section) or []):
                yield from self._iter_condition_nodes(node)
        for group in (entry_logic.get("scoring_groups") or []):
            for condition in (group.get("conditions") or []):
                yield condition

    def _iter_condition_nodes(self, node: Mapping[str, Any]):
        if "group_id" in node:
            for child in (node.get("children") or []):
                yield from self._iter_condition_nodes(child)
            return
        yield node

    def _check_instance_identity(self, instance) -> None:
        """P-17/G-05: validated.profile_hash/config_hash обязаны
        совпасть с публичными свойствами instance; расхождение —
        DecisionConfigError (собирается не тот артефакт-набор)."""
        if instance.profile_hash != self._validated.profile_hash or \
                instance.config_hash != self._validated.config_hash:
            raise DecisionConfigError(
                f"кросс-проверка identity (P-17/G-05): hash-и профиля "
                f"движка (profile_hash={self._validated.profile_hash[:12]}"
                f"…, config_hash={self._validated.config_hash[:12]}…) не "
                f"совпадают с публичными свойствами экземпляра "
                f"{instance.runtime_instance_id!r} "
                f"(profile_hash={instance.profile_hash[:12]}…, "
                f"config_hash={instance.config_hash[:12]}…)")
        if instance.definition_hash != self._definition.definition_sha256():
            raise DecisionConfigError(
                f"кросс-проверка identity (P-17/G-05): definition_hash "
                f"экземпляра {instance.runtime_instance_id!r} не "
                "совпадает с definition движка")

    # --- decide ------------------------------------------------------------------

    def decide(self, decision_input: DecisionInput) -> (
            Optional[DecisionResult]):
        """Единственная публичная точка вычисления решения.

        Для входа kind="reset" выполняет сброс DecisionState и
        возвращает None (торговое решение не формируется, Q-5).

        DecisionStateError при вычислении (коррекция H.6.1.1, P-23/
        P-24) приостанавливает решения экземпляра и выбрасывается
        дальше: DECISION_ERROR не создаётся, запись решения в журнал
        не выполняется; обработка восстанавливается только внешним
        сбросом владельца (kind="reset")."""
        # --- 1. типовая проверка входа (J-01) ------------------------------
        if not isinstance(decision_input, DecisionInput):
            raise DecisionInputError(
                f"decide принимает только DecisionInput, получено "
                f"{type(decision_input).__name__} (P-23)")

        instance = decision_input.instance
        event = decision_input.event
        outcome = decision_input.outcome
        rid = decision_input.runtime_instance_id

        # --- 2a. кросс-проверка identity входа (P-17) ----------------------
        self._check_instance_identity(instance)

        # --- 2b. согласованность входа --------------------------------------
        self._check_input_consistency(decision_input)

        # --- 3. RESET → сброс без торгового решения (Q-5/P-13.4) ------------
        # Сброс выполняется ДО проверки приостановки: RESET — это внешний
        # пересброс владельца, снимающий приостановку (P-24/H-07).
        if decision_input.kind == "reset":
            self._state.on_reset(rid)
            self._journal.append_reset(
                runtime_instance_id=rid, event=event, outcome=outcome)
            return None

        # --- 3b. приостановка решений (P-24) ---------------------------------
        if self._state.is_suspended(rid):
            raise DecisionStateError(
                f"решения экземпляра {rid!r} приостановлены до внешнего "
                f"сброса владельцем: "
                f"{self._state.suspension_reason(rid)!r} (P-24/H-07)")

        event_type = event.event_type.value

        # --- 4. SESSION_* → NO_DECISION / SESSION_BOUNDARY (Q-5) -----------
        if event_type in SESSION_EVENT_TYPES:
            result = self._build_boundary_result(
                decision_input, reason_code="SESSION_BOUNDARY")
            self._journal.append_decision(result)
            return result

        # --- 3b. каденция Q-5: не выбранное событие — без решения -----------
        if self._config.cadence_mode == CADENCE_BAR_ONLY and \
                event_type == EVENT_MARKET_DATA:
            self._journal.append_cadence_not_selected(
                runtime_instance_id=rid, event=event, outcome=outcome)
            return None

        # --- 4. дедупликация (P-19; дубликат → приостановка) -----------------
        # Единая семантика коррекции H.6.1.2 (Blocker №3): любой путь
        # обновления состояния приостанавливает экземпляр при
        # DecisionStateError и выбрасывает исходную ошибку дальше.
        try:
            self._state.register_event(rid, int(event.stream_epoch),
                                       event.event_id)
        except DecisionStateError as exc:
            self._suspend_on_state_error(rid, exc)
            raise

        # --- 5..13. вычисление решения (изоляция одного решения, P-24) ------
        updates: list = []
        trace: list = []
        try:
            state_view = StateView(self._state, rid,
                                   int(event.stream_epoch))

            # 7-10: entry-гейты (условия → mandatory → veto → scoring)
            entry_evaluation = self._entry_evaluator.evaluate(
                self._definition.entry_logic,
                resolved_outputs=self._effective_condition_outputs,
                block_outputs=decision_input.block_outputs,
                normalized_params=self._validated.normalized_params,
                state_view=state_view,
                threshold_value=self._threshold_value,
            )
            trace.extend(entry_evaluation.trace)
            updates.extend(entry_evaluation.state_updates)

            # 11: exit-гейт (каждое решение, независимо от entry — P-16.6)
            exit_evaluation = self._exit_evaluator.evaluate(
                self._definition.exit_logic,
                resolved_rule_outputs=self._effective_rule_outputs,
                block_outputs=decision_input.block_outputs,
            )

            # Диагностика exit-логики — в итоговую трассу результата
            # (коррекция H.6.1.2, Blocker №2): записи правил в
            # нормативной схеме записи трассы, без потери идентификаторов
            # правил, значений/исходов и причин INDETERMINATE
            trace.extend(_exit_trace_entries(exit_evaluation))

            # Применение наблюдений CROSSES (P-13.7): после вычислимых
            # решений; при INDETERMINATE запись сохранялась (обновления
            # нет). Идемпотентно для полных дубликатов кортежа (P-13.9).
            # Единый безопасный механизм (коррекция H.6.1.2, Blocker №3)
            self._apply_state_updates_safely(rid, int(event.stream_epoch),
                                             updates, event)

            # 12: сборка immutable DecisionResult (первичное поле —
            # приоритет DECISION_ERROR > EXIT_* > ENTRY_* > NO_DECISION)
            result = self._build_result(
                decision_input, entry_evaluation, exit_evaluation,
                tuple(trace))
        except DecisionStateError as exc:
            # P-23/P-24 (коррекция H.6.1.1): ошибка состояния решений НЕ
            # маскируется в DECISION_ERROR и не перехватывается общим
            # except Exception: обычный DecisionResult не создаётся,
            # запись решения в журнал не выполняется (журнал остаётся
            # append-only); экземпляр приостанавливается до явного
            # внешнего сброса владельцем (P-24/H-07); RESET kind="reset"
            # сохраняет предусмотренное восстановление; исходная
            # DecisionStateError выбрасывается дальше без изменения.
            self._suspend_on_state_error(rid, exc)
            raise
        except DecisionEvaluationError as exc:
            # Коррекция H.6.1.3: обновление состояния из обработчика —
            # тот же безопасный механизм (H.6.1.2, Blocker №3), НО теперь
            # ПЕРЕД созданием error-результата. Если обновление состояния
            # выбрасывает DecisionStateError — экземпляр приостанавливается
            # (_apply_state_updates_safely) и ошибка выбрасывается
            # вызывающему коду: обычный DecisionResult (включая
            # DECISION_ERROR) для данного события НЕ создаётся, запись
            # решения в журнал не выполняется. Исключение, возникшее
            # внутри обработчика, не перехватывается соседним except
            # того же try. Только при УСПЕШНОМ обновлении состояния
            # создаётся предусмотренный DECISION_ERROR.
            self._apply_state_updates_safely(rid, int(event.stream_epoch),
                                             updates, event)
            result = self._build_error_result(
                decision_input, tuple(trace),
                reason_code="DECISION_INTERNAL_ERROR", detail=str(exc))
        except DecisionResultError as exc:
            # Коррекция H.6.1.3: тот же порядок операций — состояние
            # прежде error-результата (см. комментарий выше).
            self._apply_state_updates_safely(rid, int(event.stream_epoch),
                                             updates, event)
            result = self._build_error_result(
                decision_input, tuple(trace),
                reason_code="DECISION_INTERNAL_ERROR", detail=str(exc))
        except Exception as exc:   # fail-closed изоляция одного решения
            # Коррекция H.6.1.3: тот же порядок операций — состояние
            # прежде error-результата (см. комментарий выше).
            self._apply_state_updates_safely(rid, int(event.stream_epoch),
                                             updates, event)
            result = self._build_error_result(
                decision_input, tuple(trace),
                reason_code="DECISION_INTERNAL_ERROR",
                detail=f"{type(exc).__name__}: {exc}")

        # 13: запись в журнал (через согласованный публичный интерфейс)
        self._journal.append_decision(result)
        return result

    # --- служебные методы decide ------------------------------------------------

    def _check_input_consistency(self, decision_input: DecisionInput) -> None:
        instance = decision_input.instance
        event = decision_input.event
        outcome = decision_input.outcome
        if event.instrument_id != instance.instrument_id or \
                event.execution_run_id != instance.execution_run_id:
            raise DecisionInputError(
                f"событие {event.event_id!r} "
                f"(instrument={event.instrument_id!r}, run="
                f"{event.execution_run_id!r}) не соответствует "
                f"экземпляру {instance.runtime_instance_id!r} "
                f"(instrument={instance.instrument_id!r}, run="
                f"{instance.execution_run_id!r})")
        if outcome.runtime_instance_id is not None and \
                outcome.runtime_instance_id != \
                instance.runtime_instance_id:
            raise DecisionInputError(
                "outcome указывает на другой runtime_instance_id")
        if decision_input.kind == "reset":
            if outcome.kind != "reset":
                raise DecisionInputError(
                    "DecisionInput.kind='reset' требует DispatchOutcome "
                    "kind='reset'")
            if outcome.stream_epoch_after != event.stream_epoch + 1:
                raise DecisionInputError(
                    f"stream_epoch_after={outcome.stream_epoch_after} не "
                    f"равен event.stream_epoch+1="
                    f"{event.stream_epoch + 1} (RESET H.3 [ФАКТ])")
            return
        if outcome.kind != "event" or not outcome.accepted:
            raise DecisionInputError(
                "DecisionInput.kind='event' требует accepted DispatchOutcome "
                "kind='event'")
        if event.event_type.value == EVENT_RESET_REQUESTED:
            raise DecisionInputError(
                "RESET_REQUESTED доставляется как исход kind='reset'")
        if outcome.stream_epoch_after != event.stream_epoch:
            raise DecisionInputError(
                f"несогласованный stream_epoch события {event.event_id!r}: "
                f"event={event.stream_epoch}, outcome="
                f"{outcome.stream_epoch_after} (P-13.5)")

    def _apply_state_updates(self, runtime_instance_id: str,
                             stream_epoch: int, updates, event) -> None:
        for update in updates:
            condition_key = update["condition_key"]
            self._state.store_prev(
                runtime_instance_id, stream_epoch, condition_key,
                prev_value=update["prev_value"],
                prev_operand_value=update["prev_operand_value"],
                prev_event_id=event.event_id,
                prev_sequence_number=event.sequence_number)

    def _apply_state_updates_safely(self, runtime_instance_id: str,
                                    stream_epoch: int, updates,
                                    event) -> None:
        """Единый безопасный механизм обновления состояния (коррекция
        H.6.1.2, Blocker №3, P-23/P-24): ЛЮБОЙ DecisionStateError на
        ЛЮБОМ пути обновления состояния — при обычном успешном
        вычислении, при обновлении состояния из обработчиков
        DecisionEvaluationError/DecisionResultError/общего Exception,
        при дедуп-регистрации P-19 — приостанавливает решения
        соответствующего runtime_instance_id и выбрасывается вызывающему
        коду БЕЗ изменения исходного исключения. Широкое подавление
        исключений не используется: перехватывается ТОЛЬКО
        DecisionStateError; остальные ошибки состояния не существуют по
        иерархии P-23. Идемпотентно по приостановке (_suspend_on_state_error).
        """
        try:
            self._apply_state_updates(runtime_instance_id, stream_epoch,
                                      updates, event)
        except DecisionStateError as exc:
            self._suspend_on_state_error(runtime_instance_id, exc)
            raise

    def _suspend_on_state_error(self, runtime_instance_id: str,
                                exc: DecisionStateError) -> None:
        """P-24: приостановка решений экземпляра после DecisionStateError.

        Идемпотентно: если экземпляр уже приостановлен, существующая
        причина сохраняется. Снимается только внешним сбросом владельца
        (decide(kind="reset") → DecisionState.on_reset); журнал решений
        при этом не очищается (append-only, P-26)."""
        if not self._state.is_suspended(runtime_instance_id):
            self._state.suspend(
                runtime_instance_id,
                f"DecisionStateError при вычислении решения: {exc}")

    def _build_result(self, decision_input: DecisionInput,
                      entry_evaluation, exit_evaluation,
                      trace) -> DecisionResult:
        instance = decision_input.instance
        event = decision_input.event

        entry_part = EntryDecisionPart(
            status=entry_evaluation.status,
            reasons=tuple(entry_evaluation.reasons))
        exit_part = ExitDecisionPart(
            status=exit_evaluation.status,
            reasons=tuple(exit_evaluation.reasons),
            fired_rules=tuple(exit_evaluation.fired_rules),
            primary_rule=exit_evaluation.primary_rule)

        decision, reasons = self._primary_decision(
            entry_evaluation, exit_evaluation)

        return build_decision_result(
            decision=decision,
            reasons=reasons,
            entry_part=entry_part,
            exit_part=exit_part,
            score=entry_evaluation.score,
            threshold=entry_evaluation.threshold,
            conditions_trace=_merge_trace_unique(trace),
            runtime_instance_id=instance.runtime_instance_id,
            execution_run_id=instance.execution_run_id,
            instrument_id=instance.instrument_id,
            event_id=event.event_id,
            event_type=event.event_type.value,
            sequence_number=event.sequence_number,
            stream_epoch=event.stream_epoch,
            state_version_after=decision_input.state_version_after,
            decision_config_sha256=self._decision_config_sha256,
        )

    def _primary_decision(self, entry_evaluation, exit_evaluation) -> (
            Tuple[str, Tuple[DecisionReason, ...]]):
        """Первичное поле decision: DECISION_ERROR >
        EXIT_CANDIDATE/EXIT_REJECTED > NO_DECISION/EXIT_INDETERMINATE
        (Q-7: приоритет над любым исходом entry — коррекция H.6.1.2) >
        ENTRY_REJECTED/ENTRY_CANDIDATE > NO_DECISION (агрегация штатных
        причин, G-9/P-27); полная картина — в частях результата."""
        exit_status = exit_evaluation.status
        entry_status = entry_evaluation.status
        if exit_status == ExitPartStatus.FIRED.value:
            return DecisionKind.EXIT_CANDIDATE.value, \
                tuple(exit_evaluation.reasons)
        if exit_status == ExitPartStatus.NOT_FIRED.value:
            # Q-7: все правила достоверно оценены, ни одно не сработало
            return DecisionKind.EXIT_REJECTED.value, \
                tuple(exit_evaluation.reasons)
        if exit_status == ExitPartStatus.INDETERMINATE.value:
            # Q-7 (§6.10; коррекции H.6.1.1/H.6.1.2, Blocker №1):
            # exit-логика существует и её оценка неопределённа →
            # NO_DECISION / EXIT_INDETERMINATE. Правило имеет ПРИОРИТЕТ
            # над ЛЮБЫМ исходом entry-логики: ENTRY_CANDIDATE при
            # неопределённом exit запрещён (неопределённость не может
            # стать разрешением на вход); ENTRY_REJECTED при
            # неопределённом exit также запрещён (неопределённость exit
            # не может стать достоверной блокировкой entry);
            # EXIT_REJECTED при неопределённости запрещён (Q-7).
            # Фактические статусы частей сохраняются (entry_part —
            # PASSED или BLOCKED, exit_part — INDETERMINATE),
            # подробности правил — в trace (P-26).
            return DecisionKind.NO_DECISION.value, \
                (DecisionReason(code="EXIT_INDETERMINATE"),)
        if entry_status == EntryPartStatus.BLOCKED.value:
            return DecisionKind.ENTRY_REJECTED.value, \
                tuple(entry_evaluation.reasons)
        if entry_status == EntryPartStatus.PASSED.value:
            # exit NOT_EVALUATED: exit-логика отсутствует в definition —
            # это НЕ неопределённая exit-логика, штатная entry-семантика
            # сохраняется (Q-7)
            return DecisionKind.ENTRY_CANDIDATE.value, \
                tuple(entry_evaluation.reasons)
        # NO_DECISION: агрегация штатных причин (закрытый набор Q-6)
        reasons: list = []
        for evaluation in (entry_evaluation, exit_evaluation):
            for reason in evaluation.reasons:
                if reason.code in CATEGORY_REASON_SETS[
                        DecisionKind.NO_DECISION.value] and \
                        reason.code != "NOT_EVALUATED":
                    reasons.append(reason)
        if not reasons:
            reasons = [DecisionReason(code="NOT_EVALUATED")]
        return DecisionKind.NO_DECISION.value, tuple(reasons)

    def _build_boundary_result(self, decision_input: DecisionInput,
                               *, reason_code: str) -> DecisionResult:
        """NO_DECISION для границ сессии (Q-5/P-18): гейты не
        оценивались; SESSION_* не формируют торговых решений."""
        instance = decision_input.instance
        event = decision_input.event
        not_evaluated = DecisionReason(code="NOT_EVALUATED")
        return build_decision_result(
            decision=DecisionKind.NO_DECISION.value,
            reasons=(DecisionReason(code=reason_code),),
            entry_part=EntryDecisionPart(
                status=EntryPartStatus.NOT_EVALUATED.value,
                reasons=(not_evaluated,)),
            exit_part=ExitDecisionPart(
                status=ExitPartStatus.NOT_EVALUATED.value,
                reasons=(not_evaluated,)),
            score=None,
            threshold=None,
            conditions_trace=(),
            runtime_instance_id=instance.runtime_instance_id,
            execution_run_id=instance.execution_run_id,
            instrument_id=instance.instrument_id,
            event_id=event.event_id,
            event_type=event.event_type.value,
            sequence_number=event.sequence_number,
            stream_epoch=event.stream_epoch,
            state_version_after=decision_input.state_version_after,
            decision_config_sha256=self._decision_config_sha256,
        )

    def _build_error_result(self, decision_input: DecisionInput,
                            trace, *, reason_code: str,
                            detail: str) -> DecisionResult:
        """DECISION_ERROR: вычисление не завершено; никогда не
        сопровождается ENTRY_*/EXIT_* (P-25/J-04); причины частей —
        NOT_EVALUATED; полная диагностика — в conditions_trace."""
        instance = decision_input.instance
        event = decision_input.event
        not_evaluated = DecisionReason(code="NOT_EVALUATED")
        return build_decision_result(
            decision=DecisionKind.DECISION_ERROR.value,
            reasons=(DecisionReason(code=reason_code),),
            entry_part=EntryDecisionPart(
                status=EntryPartStatus.NOT_EVALUATED.value,
                reasons=(not_evaluated,)),
            exit_part=ExitDecisionPart(
                status=ExitPartStatus.NOT_EVALUATED.value,
                reasons=(not_evaluated,)),
            score=None,
            threshold=None,
            conditions_trace=_merge_trace_unique(trace),
            runtime_instance_id=instance.runtime_instance_id,
            execution_run_id=instance.execution_run_id,
            instrument_id=instance.instrument_id,
            event_id=event.event_id,
            event_type=event.event_type.value,
            sequence_number=event.sequence_number,
            stream_epoch=event.stream_epoch,
            state_version_after=decision_input.state_version_after,
            decision_config_sha256=self._decision_config_sha256,
        )


def _exit_trace_entries(exit_evaluation) -> Tuple[ConditionTraceEntry, ...]:
    """Диагностические записи exit-правил в нормативной схеме записи
    conditions_trace (коррекция H.6.1.2, Blocker №2).

    ExitLogicEvaluator оценивает правила по привязанным выходам
    (предикат — достоверный bool-true, P-15). Каждая запись правила
    переводится в ConditionTraceEntry нормативной схемы §3.2 без потери
    предусмотренной архитектурой диагностической информации:
    condition_id — идентификатор правила (rule_id), instance_id,
    output_name, operator — предикат правила is_true (bool-сигнал по
    привязке, G-4/P-15), value — фактическое значение выхода,
    operand — None (у exit-правила операнда нет), outcome — исход
    (TRUE/FALSE/INDETERMINATE), reason — причина (EXIT_RULE_FIRED /
    EXIT_VALUE_MISSING / EXIT_TYPE_MISMATCH / None). Порядок записей —
    порядок оценки правил (priority asc, rule_id asc — Q-4).
    exit NOT_EVALUATED (exit-логика отсутствует) записей не создаёт.
    Публичная схема DecisionResult не меняется."""
    entries: list = []
    for record in (getattr(exit_evaluation, "trace", ()) or ()):
        entries.append(ConditionTraceEntry(
            condition_id=str(record["rule_id"]),
            instance_id=str(record["instance_id"]),
            output_name=str(record["output_name"]),
            operator="is_true",
            value=record.get("value"),
            operand=None,
            outcome=str(record["outcome"]),
            reason=record.get("reason"),
        ))
    return tuple(entries)


def _merge_trace_unique(entries) -> Tuple[ConditionTraceEntry, ...]:
    """Детерминированное объединение трасс entry-условий и exit-правил
    без дубликатов (коррекция H.6.1.2, Blocker №2).

    Порядок первого вхождения сохраняется (entry-гейты в порядке
    mandatory → veto → scoring, затем exit-правила в порядке оценки
    Q-4); дубликат — запись, равная по ВСЕМ полям нормативной схемы
    (сравнение по значению, frozen dataclass); порядок стабилен при
    повторном одинаковом входе. Трассы малы — линейно-квадратичное
    сравнение допустимо; никакой сортировки, меняющей порядок
    диагностики, не выполняется."""
    unique: list = []
    for entry in entries:
        if entry not in unique:
            unique.append(entry)
    return tuple(unique)


def _new_state():
    from decision_engine.decision_state import DecisionState
    return DecisionState()
