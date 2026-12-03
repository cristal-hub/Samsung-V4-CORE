# risk_gate/verdict.py
# SAMSUNG V4 — STAGE H.7.2.5. Risk Gate — контракт DC-6 RiskVerdict,
# ЗАКРЫТЫЕ словари VERDICT_STATUS_VALUES и RISK_REASON_CODES
# (DATA_CONTRACTS_H7_2.md §2/§4.2/§4.3; инварианты §2.3 —
# УТВЕРЖДЕНЫ ВЛАДЕЛЬЦЕМ, H.7.2.4).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# Формат: frozen dataclass + as_dict() (JSON-безопасный),
# самоверификация identity в конструкторе (прецедент DC-5 [ФАКТ,
# signal_interpretation/model.py:238-246]).
# verdict_sha256 = canonical_sha256(identity payload) — все поля §2.1,
# кроме самого sha; порядок ключей канонический (sort_keys [ФАКТ
# canonical.py H.2]). Identity без системного времени, случайности и
# локальных счётчиков (V-9=B; S-9).
#
# processing_timestamp в RiskVerdict НЕ существует (V-9=B): опциональная
# метка владельца хранится только в записи Risk Journal как не-identity
# поле записи и исключается из record_sha256 и digest'ов (§2.2).
#
# Нарушение любого правила согласованности §2.3 →
# RiskGateEvaluationError (дефект сборки ОДНОГО элемента; вердикт не
# существует).
#
# Смысл исходов (§2 ТЗ H.7.2.1; ARCHITECTURE_H7_2.md §1): PERMITTED
# (для любого signal_kind) означает ТОЛЬКО «кандидат прошёл применимые
# проверки Risk Gate и может быть передан следующему
# инфраструктурному слою» — НЕ создание позиции, НЕ исполнение сделки,
# НЕ команда закрытия и НЕ ордер.
#
# Только stdlib; никаких I/O, сети, системного времени, случайности.

from __future__ import annotations

import re
import math
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping

from validators.canonical import canonical_sha256
from validators.immutability import deep_freeze, jsonable_copy

from .errors import RiskGateEvaluationError
from .policy import RISK_CONSTRAINT_GROUPS

HEX64_PATTERN = re.compile(r"^[0-9a-f]{64}$")

# --- ЗАКРЫТЫЙ словарь статусов (DATA_CONTRACTS §4.3) -----------------
VERDICT_PERMITTED = "PERMITTED"
VERDICT_BLOCKED = "BLOCKED"
VERDICT_INDETERMINATE = "INDETERMINATE"
VERDICT_ERROR = "ERROR"

VERDICT_STATUS_VALUES: tuple = (
    VERDICT_PERMITTED,
    VERDICT_BLOCKED,
    VERDICT_INDETERMINATE,
    VERDICT_ERROR,
)

# --- ЗАКРЫТЫЙ словарь причин (DATA_CONTRACTS §4.2) -------------------
RISK_ALLOWED = "RISK_ALLOWED"
RISK_POLICY_ABSENT = "RISK_POLICY_ABSENT"
RISK_POLICY_DENIED = "RISK_POLICY_DENIED"
RISK_LIMIT_EXCEEDED = "RISK_LIMIT_EXCEEDED"
RISK_STATE_UNAVAILABLE = "RISK_STATE_UNAVAILABLE"
RISK_INTEGRITY_VIOLATION = "RISK_INTEGRITY_VIOLATION"
RISK_INTERNAL_ERROR = "RISK_INTERNAL_ERROR"

RISK_REASON_CODES: tuple = (
    RISK_ALLOWED,
    RISK_POLICY_ABSENT,
    RISK_POLICY_DENIED,
    RISK_LIMIT_EXCEEDED,
    RISK_STATE_UNAVAILABLE,
    RISK_INTEGRITY_VIOLATION,
    RISK_INTERNAL_ERROR,
)

# Статус → допустимые причины (§2.3 правила 2–5).
REASON_CODES_BY_STATUS: Mapping[str, tuple] = MappingProxyType({
    VERDICT_PERMITTED: (RISK_ALLOWED,),
    VERDICT_BLOCKED: (RISK_POLICY_ABSENT, RISK_POLICY_DENIED,
                      RISK_LIMIT_EXCEEDED),
    VERDICT_INDETERMINATE: (RISK_STATE_UNAVAILABLE,),
    VERDICT_ERROR: (RISK_INTEGRITY_VIOLATION,),
})

# Поля identity-payload (ВСЕ поля §2.1, кроме самого verdict_sha256;
# порядок в canonical JSON не значим — sort_keys).
VERDICT_IDENTITY_PAYLOAD_FIELDS: tuple = (
    "signal_sha256",
    "decision_sha256",
    "decision_config_sha256",
    "runtime_instance_id",
    "execution_run_id",
    "instrument_id",
    "event_id",
    "event_type",
    "sequence_number",
    "stream_epoch",
    "state_version_after",
    "signal_kind",
    "risk_policy_version",
    "risk_policy_sha256",
    "risk_context_sha256",
    "verdict_status",
    "allowed",
    "reason_code",
    "triggered_constraints",
    "not_evaluated_groups",
    "not_applicable_groups",
    "evaluation_complete",
)


def _fail(message: str) -> None:
    """Нарушение инварианта сборки DC-6 → RiskGateEvaluationError
    (дефект сборки одного элемента; вердикт не существует)."""
    raise RiskGateEvaluationError(message)


def _is_finite_number(value: Any) -> bool:
    """Конечное число (bool запрещён; NaN/±Infinity запрещены)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return math.isfinite(value)


def _require_hex64(value: Any, field_name: str, *, nullable: bool) -> None:
    if value is None:
        if nullable:
            return
        _fail(f"RiskVerdict.{field_name}: ожидается SHA-256 hexdigest; "
              f"получено None")
        return
    if not isinstance(value, str) or not HEX64_PATTERN.match(value):
        _fail(f"RiskVerdict.{field_name}: ожидается SHA-256 hexdigest "
              f"(64 hex-символа){' или None' if nullable else ''}; "
              f"получено {value!r}")


@dataclass(frozen=True)
class RiskVerdict:
    """DC-6 — иммутабельный вердикт Risk Gate (DATA_CONTRACTS §2;
    УТВЕРЖДЁН ВЛАДЕЛЬЦЕМ — H.7.2.4).

    Поля родословной наследуются из DC-5 SignalRecord БЕЗ пересчёта и
    подмены (S-4 — полная родословная «вердикт → сигнал → решение →
    событие»); signal_kind — verbatim из проверяемого DC-5 (§2.3.13).
    risk_policy_* — пара (version, sha) профиля, ДЕЙСТВОВАВШЕГО на
    момент проверки (для ENTRY — применённого; для EXIT —
    зарегистрированного, к оценке не применённого); None ⇔ профиль не
    зарегистрирован (§2.3.6/§2.3.7). risk_context_sha256 — identity
    ПЕРЕДАННОГО контекста; None ⇔ контекст не был передан/не
    использовался; фиктивный SHA-256 для отсутствующего контекста
    ЗАПРЕЩЁН (§2.3.8).

    PERMITTED — только «риск-политика разрешила дальнейшую передачу
    кандидата»: позиция не создана, сделка не исполнена, размер
    позиции не рассчитан, ордер брокеру не разрешён; EXIT PERMITTED —
    НЕ команда закрытия позиции (§1 ARCHITECTURE_H7_2.md)."""

    verdict_sha256: str
    signal_sha256: str
    decision_sha256: str
    decision_config_sha256: str
    runtime_instance_id: str
    execution_run_id: str
    instrument_id: str
    event_id: str
    event_type: str
    sequence_number: int
    stream_epoch: int
    state_version_after: int
    signal_kind: str
    risk_policy_version: Optional[str]
    risk_policy_sha256: Optional[str]
    risk_context_sha256: Optional[str]
    verdict_status: str
    allowed: bool
    reason_code: str
    triggered_constraints: tuple = ()
    not_evaluated_groups: tuple = ()
    not_applicable_groups: tuple = ()
    evaluation_complete: bool = False

    def __post_init__(self) -> None:
        # --- формат полей (дефект сборки → EvaluationError) --------------
        _require_hex64(self.verdict_sha256, "verdict_sha256",
                       nullable=False)
        _require_hex64(self.signal_sha256, "signal_sha256", nullable=False)
        _require_hex64(self.decision_sha256, "decision_sha256",
                       nullable=False)
        _require_hex64(self.decision_config_sha256,
                       "decision_config_sha256", nullable=False)
        for field_name in ("runtime_instance_id", "execution_run_id",
                           "instrument_id", "event_id", "event_type"):
            if not isinstance(getattr(self, field_name), str) or \
                    not getattr(self, field_name):
                _fail(f"RiskVerdict.{field_name}: ожидается непустая "
                      "строка; получено "
                      f"{getattr(self, field_name)!r}")
        if isinstance(self.sequence_number, bool) or \
                not isinstance(self.sequence_number, int) or \
                self.sequence_number < 1:
            _fail(f"RiskVerdict.sequence_number: ожидается int ≥ 1; "
                  f"получено {self.sequence_number!r}")
        if isinstance(self.stream_epoch, bool) or \
                not isinstance(self.stream_epoch, int) or \
                self.stream_epoch < 1:
            _fail(f"RiskVerdict.stream_epoch: ожидается int ≥ 1; "
                  f"получено {self.stream_epoch!r}")
        if isinstance(self.state_version_after, bool) or \
                not isinstance(self.state_version_after, int):
            _fail(f"RiskVerdict.state_version_after: ожидается int "
                  f"(bool запрещён); получено "
                  f"{self.state_version_after!r}")
        if not isinstance(self.signal_kind, str) or not self.signal_kind:
            _fail(f"RiskVerdict.signal_kind: ожидается непустая строка; "
                  f"получено {self.signal_kind!r}")
        if self.verdict_status not in VERDICT_STATUS_VALUES:
            _fail(f"RiskVerdict.verdict_status {self.verdict_status!r} "
                  f"вне ЗАКРЫТОГО словаря {list(VERDICT_STATUS_VALUES)} "
                  "(дополнительные значения запрещены)")
        if self.reason_code not in RISK_REASON_CODES:
            _fail(f"RiskVerdict.reason_code {self.reason_code!r} вне "
                  f"ЗАКРЫТОГО словаря {list(RISK_REASON_CODES)} "
                  "(дополнительные значения запрещены)")
        if not isinstance(self.allowed, bool):
            _fail(f"RiskVerdict.allowed: ожидается строго bool; "
                  f"получено {self.allowed!r}")
        if not isinstance(self.evaluation_complete, bool):
            _fail("RiskVerdict.evaluation_complete: ожидается строго "
                  f"bool; получено {self.evaluation_complete!r}")
        for list_name in ("triggered_constraints", "not_evaluated_groups",
                          "not_applicable_groups"):
            value = getattr(self, list_name)
            if not isinstance(value, tuple):
                _fail(f"RiskVerdict.{list_name}: ожидается tuple; "
                      f"получено {type(value).__name__}")
            if list_name == "triggered_constraints":
                for entry in value:
                    if not isinstance(entry, Mapping):
                        _fail("RiskVerdict.triggered_constraints: элементы "
                              "обязаны быть Mapping "
                              "{group_code, observed, limit}; получено "
                              f"{entry!r}")
                    if set(entry.keys()) != {"group_code", "observed",
                                             "limit"}:
                        _fail("RiskVerdict.triggered_constraints: элемент "
                              "обязан содержать ровно поля "
                              "{group_code, observed, limit}; получено "
                              f"{entry!r}")
                    group_code = entry["group_code"]
                    if not isinstance(group_code, str) or \
                            group_code not in RISK_CONSTRAINT_GROUPS:
                        _fail("RiskVerdict.triggered_constraints: "
                              f"group_code {group_code!r} вне ЗАКРЫТОГО "
                              f"реестра {list(RISK_CONSTRAINT_GROUPS)}")
                    for numeric in ("observed", "limit"):
                        if not _is_finite_number(entry[numeric]):
                            _fail("RiskVerdict.triggered_constraints: "
                                  f"{numeric} обязан быть конечным числом; "
                                  f"получено {entry[numeric]!r}")
            else:
                for group_code in value:
                    if not isinstance(group_code, str) or \
                            group_code not in RISK_CONSTRAINT_GROUPS:
                        _fail(f"RiskVerdict.{list_name}: код группы "
                              f"{group_code!r} вне ЗАКРЫТОГО реестра "
                              f"{list(RISK_CONSTRAINT_GROUPS)}")
        # --- lex-порядок (детерминизм; §2.1) ------------------------------
        for list_name in ("triggered_constraints", "not_evaluated_groups",
                          "not_applicable_groups"):
            value = getattr(self, list_name)
            if list_name == "triggered_constraints":
                codes = [entry["group_code"] for entry in value]
            else:
                codes = list(value)
            if codes != sorted(codes):
                _fail(f"RiskVerdict.{list_name}: ожидается порядок lex по "
                      f"group_code; получено {codes!r}")
            if len(set(codes)) != len(codes):
                _fail(f"RiskVerdict.{list_name}: дубликаты кодов групп "
                      f"запрещены; получено {codes!r}")
        # --- правила согласованности §2.3 (fail-closed конструктор) ------
        # 1. allowed ⇔ verdict_status=PERMITTED
        if self.allowed != (self.verdict_status == VERDICT_PERMITTED):
            _fail("RiskVerdict §2.3.1: allowed ⇔ verdict_status=PERMITTED "
                  f"нарушено (allowed={self.allowed!r}, "
                  f"verdict_status={self.verdict_status!r})")
        # 2. PERMITTED ⇒ RISK_ALLOWED и evaluation_complete=True
        if self.verdict_status == VERDICT_PERMITTED and \
                (self.reason_code != RISK_ALLOWED or
                 self.evaluation_complete is not True):
            _fail("RiskVerdict §2.3.2: PERMITTED ⇒ reason_code=RISK_ALLOWED "
                  "и evaluation_complete=True нарушено")
        # 3. BLOCKED ⇒ причина из набора; RISK_POLICY_ABSENT только ENTRY
        if self.verdict_status == VERDICT_BLOCKED and \
                self.reason_code not in REASON_CODES_BY_STATUS[VERDICT_BLOCKED]:
            _fail("RiskVerdict §2.3.3: BLOCKED ⇒ reason_code ∈ "
                  f"{list(REASON_CODES_BY_STATUS[VERDICT_BLOCKED])}; "
                  f"получено {self.reason_code!r}")
        if self.reason_code == RISK_POLICY_ABSENT and \
                self.signal_kind != "ENTRY_SIGNAL":
            _fail("RiskVerdict §2.3.3: RISK_POLICY_ABSENT возникает "
                  "ТОЛЬКО для ENTRY (EXIT без профиля — pass-through, "
                  f"RQ-1); получено signal_kind={self.signal_kind!r}")
        # 4. INDETERMINATE ⇒ RISK_STATE_UNAVAILABLE, not_evaluated непуст,
        #    evaluation_complete=False; только ENTRY
        if self.verdict_status == VERDICT_INDETERMINATE:
            if self.reason_code != RISK_STATE_UNAVAILABLE or \
                    len(self.not_evaluated_groups) == 0 or \
                    self.evaluation_complete is not False:
                _fail("RiskVerdict §2.3.4: INDETERMINATE ⇒ "
                      "RISK_STATE_UNAVAILABLE, непустой "
                      "not_evaluated_groups, evaluation_complete=False "
                      "нарушено")
            if self.signal_kind != "ENTRY_SIGNAL":
                _fail("RiskVerdict §2.3.4: INDETERMINATE возможен ТОЛЬКО "
                      f"для ENTRY; получено signal_kind="
                      f"{self.signal_kind!r} (для EXIT применимых групп "
                      "нет)")
        # 5. ERROR ⇒ RISK_INTEGRITY_VIOLATION и evaluation_complete=False
        if self.verdict_status == VERDICT_ERROR and \
                (self.reason_code != RISK_INTEGRITY_VIOLATION or
                 self.evaluation_complete is not False):
            _fail("RiskVerdict §2.3.5: ERROR ⇒ RISK_INTEGRITY_VIOLATION и "
                  "evaluation_complete=False нарушено")
        # 6. RISK_POLICY_ABSENT ⇒ risk_policy_version is None и
        #    risk_policy_sha256 is None
        if self.reason_code == RISK_POLICY_ABSENT and \
                (self.risk_policy_version is not None or
                 self.risk_policy_sha256 is not None):
            _fail("RiskVerdict §2.3.6: RISK_POLICY_ABSENT ⇒ "
                  "risk_policy_version=None и risk_policy_sha256=None "
                  "нарушено")
        # 7. пара (version, sha) согласована: оба None или оба не-None
        if (self.risk_policy_version is None) != \
                (self.risk_policy_sha256 is None):
            _fail("RiskVerdict §2.3.7: risk_policy_version и "
                  "risk_policy_sha256 согласованы (оба None или оба "
                  "не-None) — нарушено")
        # 8. risk_context_sha256 None ⇔ контекст не передан (проверка
        #    формы; фиктивный хеш запрещён)
        _require_hex64(self.risk_policy_sha256, "risk_policy_sha256",
                       nullable=True)
        _require_hex64(self.risk_context_sha256, "risk_context_sha256",
                       nullable=True)
        # 9. triggered_constraints непуст ⇒ BLOCKED (RISK_LIMIT_EXCEEDED)
        if len(self.triggered_constraints) > 0 and \
                (self.verdict_status != VERDICT_BLOCKED or
                 self.reason_code != RISK_LIMIT_EXCEEDED):
            _fail("RiskVerdict §2.3.9: непустой triggered_constraints ⇒ "
                  "verdict_status=BLOCKED (RISK_LIMIT_EXCEEDED) нарушено")
        # 10. пересечения групп запрещены
        triggered = frozenset(entry["group_code"]
                              for entry in self.triggered_constraints)
        overlap_te = triggered & frozenset(self.not_evaluated_groups)
        overlap_ta = triggered & frozenset(self.not_applicable_groups)
        overlap_ea = frozenset(self.not_evaluated_groups) & \
            frozenset(self.not_applicable_groups)
        if overlap_te or overlap_ta or overlap_ea:
            _fail("RiskVerdict §2.3.10: группа не может одновременно "
                  "находиться в triggered_constraints / "
                  "not_evaluated_groups / not_applicable_groups "
                  f"(пересечения: {sorted(overlap_te | overlap_ta | overlap_ea)!r})")
        # 11. EXIT: not_applicable = ПОЛНЫЙ реестр шести групп;
        #     not_evaluated/triggered пусты; статус ∈ {PERMITTED, ERROR}
        if self.signal_kind == "EXIT_SIGNAL":
            full_registry = tuple(sorted(RISK_CONSTRAINT_GROUPS))
            if self.not_applicable_groups != full_registry or \
                    len(self.not_evaluated_groups) > 0 or \
                    len(self.triggered_constraints) > 0:
                _fail("RiskVerdict §2.3.11: EXIT_SIGNAL ⇒ "
                      "not_applicable_groups = полный реестр шести групп, "
                      "not_evaluated_groups и triggered_constraints пусты "
                      "нарушено (pass-through — ARCHITECTURE §6)")
            if self.verdict_status not in (VERDICT_PERMITTED, VERDICT_ERROR):
                _fail("RiskVerdict §2.3.11: EXIT никогда не блокируется и "
                      "не делается неопределимым риск-ограничениями "
                      f"(verdict_status={self.verdict_status!r}; "
                      "допустимо PERMITTED/ERROR)")
        # 12. ENTRY: включённая группа профиля не входит в
        #     not_applicable_groups (проверка формы: включённость
        #     проверяется Risk Gate на этапе сборки; здесь — недопустимость
        #     одновременного «оценена и в not_applicable» исключена
        #     правилом 10; полная сверка с профилем — домен сборки)
        # 13. signal_kind совпадает с DC-5 — проверяется сборкой (gate);
        #     здесь — только форма (непустая строка, проверена выше).
        # --- deep-freeze структурных полей (READ ONLY DATA; tuple
        #     сохраняется, элементы Mapping → mappingproxy) ---------------
        object.__setattr__(
            self, "triggered_constraints",
            deep_freeze(self.triggered_constraints))
        object.__setattr__(
            self, "not_evaluated_groups",
            deep_freeze(self.not_evaluated_groups))
        object.__setattr__(
            self, "not_applicable_groups",
            deep_freeze(self.not_applicable_groups))
        # --- верификация identity (fail-closed) ---------------------------
        expected = canonical_sha256({
            key: jsonable_copy(getattr(self, key))
            for key in VERDICT_IDENTITY_PAYLOAD_FIELDS
        })
        if self.verdict_sha256 != expected:
            _fail("RiskVerdict.verdict_sha256 не соответствует canonical "
                  f"payload (ожидается {expected!r}; получено "
                  f"{self.verdict_sha256!r}; sha вычисляется от canonical "
                  "payload всех полей, кроме самого verdict_sha256)")

    def as_dict(self) -> Mapping[str, Any]:
        """Плоский JSON-словарь вердикта (прецедент as_dict H.2/H.7.x)."""
        return {
            key: jsonable_copy(getattr(self, key))
            for key in ("verdict_sha256",) + VERDICT_IDENTITY_PAYLOAD_FIELDS
        }
