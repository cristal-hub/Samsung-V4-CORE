# audit_ledger/model.py
# SAMSUNG V4 — STAGE H.7.4 IMPLEMENTATION. Group A — МОДЕЛИ, CANONICAL
# IDENTITY (правило P-ID), RunIdentity, AuditRecord, AuditOperationPolicy,
# ReconciliationReport, ChainVerificationReport, структурная валидация
# слой-записей и пересчёт source identity
# (AUDIT_RECORD_MODEL_H7_4 §2–§10; DATA_CONTRACTS_H7_4 §3–§7).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# КОНВЕНЦИИ наследуются [ФАКТ H.2/H.7.x]: canonical_json/canonical_sha256
# (sort_keys, separators (",",":"), ensure_ascii=True, allow_nan=False —
# validators/canonical.py); deep_freeze/jsonable_copy
# (validators/immutability.py). H7.4 НЕ переопределяет канонизацию —
# переиспользует принятую (AL-10; прецедент virtual_position/canonical.py).
#
# ЕДИНСТВЕННОЕ правило identity-проекции Ledger'а — P-ID
# (AUDIT_RECORD_MODEL §3.2): ключ "processing_timestamp" исключается
# РЕКУРСИВНО на всех уровнях вложенности; иные поля НЕ исключаются.
# P-ID управляет ВСЕМИ identity-хешами Ledger'а (audit_sha256;
# record_sha256/digest собственного журнала). Слой-хеши (record_sha256
# записи слоя при верификации; ожидаемые digest слоя при reconcile)
# вычисляются РОВНО по контрактным композициям ИСТОЧНИКОВ, БЕЗ P-ID
# (AUDIT_RECORD_MODEL §3.3 — строгая развязка семейств хешей).
#
# Только stdlib + принятая публичная база H.2 (validators).

from __future__ import annotations

import re
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Mapping, Optional, Tuple

from validators.canonical import canonical_sha256
from validators.ids import ID_PATTERN, SEMVER_PATTERN
from validators.immutability import deep_freeze, jsonable_copy

from . import dictionaries as D
from .errors import AuditConfigError, AuditInputError, AuditStateError

# hex64 — SHA-256 hexdigest (прецедент _require_hex64 H.5/H.7.0/H.7.1/
# risk_gate; локальная константа — прецедент virtual_position/canonical.py:
# H7.4 ядро НЕ импортирует H3 strategy_runtime — PUBLIC_API §5.2).
HEX64_PATTERN = re.compile(r"^[0-9a-f]{64}$")


def is_hex64(value: Any) -> bool:
    """True — значение является SHA-256 hexdigest (64 hex-символа)."""
    return isinstance(value, str) and HEX64_PATTERN.match(value) is not None


# ---------------------------------------------------------------- #
# Правило P-ID — ЕДИНСТВЕННАЯ identity-проекция Ledger'а
# (AUDIT_RECORD_MODEL §3.2)
# ---------------------------------------------------------------- #


def project_identity(value: Any) -> Any:
    """P-ID: рекурсивное исключение РОВНО ключа "processing_timestamp"
    на каждом уровне вложенности (в отображениях непосредственно и в
    отображениях внутри списков); остальные поля НЕ исключаются
    (event_time, record_sha256, transition_sha256, record_index и т.д.
    сохраняются в identity-представлении — корректировка PHASE 1.1 №1).

    Вход — чистые JSON-структуры (jsonable_copy); выход — чистые
    JSON-структуры. Чистая детерминированная функция содержимого.
    """
    if isinstance(value, Mapping):
        return {key: project_identity(item) for key, item in value.items()
                if key != "processing_timestamp"}
    if isinstance(value, (list, tuple)):
        return [project_identity(item) for item in value]
    return value


def compute_audit_sha256(identity_payload: Mapping) -> str:
    """audit_sha256 = canonical_sha256(project_identity(identity_payload))
    (AUDIT_RECORD_MODEL §3.3): identity_payload → jsonable_copy →
    project_identity → canonical_json H.2 → SHA-256."""
    return canonical_sha256(
        project_identity(jsonable_copy(dict(identity_payload))))


# ---------------------------------------------------------------- #
# AL-1 RunIdentity — идентичность прогона (DATA_CONTRACTS §3)
# ---------------------------------------------------------------- #

# Состав РОВНО AL-1: публичные поля RunSpec БЕЗ created_at_utc
# [ФАКТ run_registry.py:109-127 _IDENTITY_FIELDS].
RUN_IDENTITY_UPSTREAM_FIELDS: Tuple[str, ...] = (
    "execution_run_id",
    "strategy_id",
    "strategy_version",
    "definition_sha256",
    "profile_id",
    "profile_version",
    "profile_hash",
    "config_hash",
    "passport_sha256",
    "block_catalog_sha256",
    "assembler_version",
    "data_source_id",
)

RUN_IDENTITY_HASH_FIELDS: Tuple[str, ...] = (
    "definition_sha256",
    "profile_hash",
    "config_hash",
    "passport_sha256",
    "block_catalog_sha256",
)

RUN_IDENTITY_FIELDS: Tuple[str, ...] = (
    RUN_IDENTITY_UPSTREAM_FIELDS + ("run_identity_sha256",)
)


def _fail_config(message: str) -> None:
    raise AuditConfigError(message)


def _require_id_field(value: Any, field_name: str,
                      error: type) -> str:
    if not isinstance(value, str) or not ID_PATTERN.match(value):
        raise error(
            f"{field_name}: ожидается snake_case идентификатор "
            "^[a-z][a-z0-9_]{2,63}$ (валидация как в H.2/H.3 "
            f"[ФАКТ run_registry.py]); получено {value!r}")
    return value


def _require_semver_field(value: Any, field_name: str,
                          error: type) -> str:
    if not isinstance(value, str) or not SEMVER_PATTERN.match(value):
        raise error(
            f"{field_name}: ожидается строгая SemVer 'MAJOR.MINOR.PATCH' "
            f"[ФАКТ run_registry.py]; получено {value!r}")
    return value


def _require_hex64_field(value: Any, field_name: str,
                         error: type) -> str:
    if not is_hex64(value):
        raise error(
            f"{field_name}: ожидается SHA-256 hexdigest (64 hex-символа, "
            f"lowercase); получено {value!r}")
    return value


def run_identity_payload_of(mapping: Mapping) -> Mapping:
    """12 upstream-полей AL-1 (без run_identity_sha256) из Mapping."""
    return {name: mapping[name] for name in RUN_IDENTITY_UPSTREAM_FIELDS}


def validate_run_identity_mapping(mapping: Mapping, *,
                                  error: type = AuditConfigError) -> Mapping:
    """Валидация Mapping-формы RunIdentity (13 полей AL-1; fail-closed):
    состав закрыт, типы/паттерны как в RunSpec.__post_init__
    [ФАКТ run_registry.py], run_identity_sha256 == canonical_sha256(12
    upstream-полей БЕЗ самого поля). Возвращает jsonable-копию."""
    if not isinstance(mapping, Mapping):
        raise error("run_identity: ожидается Mapping (AL-1, 13 полей)")
    keys = set(mapping.keys())
    expected_keys = set(RUN_IDENTITY_FIELDS)
    if keys != expected_keys:
        missing = sorted(expected_keys - keys)
        extra = sorted(keys - expected_keys)
        raise error(
            "run_identity: состав РОВНО AL-1 (13 полей; DATA_CONTRACTS "
            f"§3); отсутствуют {missing}; лишние {extra}")
    for name in ("execution_run_id", "strategy_id", "profile_id"):
        _require_id_field(mapping[name], f"run_identity.{name}", error)
    for name in ("strategy_version", "profile_version",
                 "assembler_version"):
        _require_semver_field(mapping[name],
                              f"run_identity.{name}", error)
    for name in RUN_IDENTITY_HASH_FIELDS:
        _require_hex64_field(mapping[name],
                             f"run_identity.{name}", error)
    data_source_id = mapping["data_source_id"]
    if not isinstance(data_source_id, str) or not data_source_id.strip() \
            or len(data_source_id) > 128:
        raise error(
            "run_identity.data_source_id: ожидается непустая строка до "
            f"128 символов [ФАКТ run_registry.py]; получено "
            f"{data_source_id!r}")
    expected = canonical_sha256(run_identity_payload_of(mapping))
    actual = mapping["run_identity_sha256"]
    if not is_hex64(actual) or actual != expected:
        raise error(
            "run_identity.run_identity_sha256 не соответствует "
            f"пересчёту по AL-1 (ожидалось {expected!r}, получено "
            f"{actual!r}) — fail-closed")
    return jsonable_copy(dict(mapping))


@dataclass(frozen=True)
class RunIdentity:
    """AL-1 — идентичность прогона (frozen; DATA_CONTRACTS §3).

    Сборка glue из ПУБЛИЧНЫХ полей RunSpec (OD-6; прямой импорт
    runtime_orchestration ядром Ledger ЗАПРЕЩЁН — N-11-зеркало).
    run_identity_sha256 вычисляется конструктором и верифицируется
    (fail-closed): канонический payload 12 upstream-полей БЕЗ самого
    поля — эквивалент RunSpec.identity_payload()/run_spec_sha256()
    [ФАКТ run_registry.py]. ИММУТАБЕЛЕН и един для всей audit-chain.
    """

    execution_run_id: str
    strategy_id: str
    strategy_version: str
    definition_sha256: str
    profile_id: str
    profile_version: str
    profile_hash: str
    config_hash: str
    passport_sha256: str
    block_catalog_sha256: str
    assembler_version: str
    data_source_id: str
    run_identity_sha256: Optional[str] = None

    def __post_init__(self) -> None:
        values = {name: getattr(self, name)
                  for name in RUN_IDENTITY_UPSTREAM_FIELDS}
        for name in ("execution_run_id", "strategy_id", "profile_id"):
            _require_id_field(values[name], name, AuditConfigError)
        for name in ("strategy_version", "profile_version",
                     "assembler_version"):
            _require_semver_field(values[name], name, AuditConfigError)
        for name in RUN_IDENTITY_HASH_FIELDS:
            _require_hex64_field(values[name], name, AuditConfigError)
        if not isinstance(values["data_source_id"], str) \
                or not values["data_source_id"].strip() \
                or len(values["data_source_id"]) > 128:
            _fail_config(
                "data_source_id: ожидается непустая строка до 128 "
                f"символов [ФАКТ run_registry.py]; получено "
                f"{values['data_source_id']!r}")
        expected = canonical_sha256(values)
        provided = self.run_identity_sha256
        if provided is None:
            object.__setattr__(self, "run_identity_sha256", expected)
        elif not is_hex64(provided) or provided != expected:
            _fail_config(
                "run_identity_sha256 не соответствует пересчёту по AL-1 "
                f"(ожидалось {expected!r}, получено {provided!r}) — "
                "fail-closed")

    def as_dict(self) -> Mapping:
        """Полный 13-полевый AL-1 Mapping (jsonable, независимая
        копия)."""
        payload = {name: getattr(self, name)
                   for name in RUN_IDENTITY_FIELDS}
        return jsonable_copy(payload)

    @classmethod
    def from_mapping(cls, mapping: Mapping) -> "RunIdentity":
        """Сборка из Mapping-формы с верификацией run_identity_sha256
        (fail-closed; состав РОВНО AL-1)."""
        validated = validate_run_identity_mapping(mapping)
        return cls(**validated)


# ---------------------------------------------------------------- #
# AL-5 AuditOperationPolicy — конфигурация (DATA_CONTRACTS §7; N-22)
# ---------------------------------------------------------------- #

POLICY_FIELDS: Tuple[str, ...] = (
    "audit_policy_version",
    "enabled_layers",
    "verify_layer_record_sha256",
)


@dataclass(frozen=True)
class AuditOperationPolicy:
    """AL-5 — конфигурация Ledger'а (frozen; N-22).

    Правила v1 (DATA_CONTRACTS §7): enabled_layers — РОВНО
    {DECISION_STREAM, SIGNAL, RISK, POSITION, LEDGER} (EXECUTION
    недоступен до H.7.5); verify_layer_record_sha256=False ЗАПРЕЩЁН в
    v1 (ослабление целостности); audit_config_sha256 =
    canonical_sha256(payload блоков без самого поля). Неполная/
    некорректная конфигурация → AuditConfigError при конструировании.
    Смена audit_config_sha256 при непустом журнале → AuditConfigError
    (зеркало PD-17-policy-binding; OD-14).
    """

    audit_policy_version: str
    enabled_layers: Tuple[str, ...]
    verify_layer_record_sha256: bool = True
    audit_config_sha256: Optional[str] = None

    def __post_init__(self) -> None:
        version = self.audit_policy_version
        if not isinstance(version, str) or not version.strip():
            _fail_config(
                "audit_policy_version: ожидается непустая строка "
                f"(метка владельца); получено {version!r}")
        layers = self.enabled_layers
        if not isinstance(layers, tuple) or \
                not all(isinstance(item, str) for item in layers):
            _fail_config(
                "enabled_layers: ожидается кортеж значений AUDIT_LAYERS; "
                f"получено {layers!r}")
        if len(set(layers)) != len(layers):
            _fail_config(
                "enabled_layers: дубликаты значений запрещены; получено "
                f"{layers!r}")
        unknown = [item for item in layers if not D.is_known_layer(item)]
        if unknown:
            _fail_config(
                "enabled_layers: значения вне закрытого словаря "
                f"AUDIT_LAYERS {list(D.AUDIT_LAYERS)}: {unknown} "
                "(расширение словаря — отдельное решение владельца, "
                "N-20)")
        # STAGE 2 (EI-10; OI-4): гейт становится версионно-осведомлённым.
        # РОВНО ОДНА зарезервированная метка v2 "ap_v2_execution" требует
        # set(layers) == set(V2_ENABLED_LAYERS) (dictionaries.py, канонический
        # порядок AUDIT_LAYERS с EXECUTION; дубликаты/неизвестные слои/
        # не-tuple отсекаются общими валидаторами ВЫШЕ — без изменений).
        # ВСЕ остальные непустые метки (включая произвольные пользовательские)
        # сохраняют прежнюю v1-семантику и прежний текст ошибки ДОСЛОВНО.
        # Третьей версии, автоматического определения версии по составу
        # слоёв и fallback между версиями НЕ вводится; порядок/нормализация,
        # запрет verify_layer_record_sha256=False и формула
        # audit_config_sha256 ниже — без изменений (общие для v1 и v2).
        if version == "ap_v2_execution":
            if set(layers) != set(D.V2_ENABLED_LAYERS):
                _fail_config(
                    "enabled_layers: в v2 (ap_v2_execution) РОВНО "
                    f"{list(D.V2_ENABLED_LAYERS)} (Stage 2, OI-4; "
                    f"EI-2/EI-10; активация ТОЛЬКО на новой chain — "
                    f"OD-14); получено {list(layers)}")
        elif set(layers) != set(D.V1_ENABLED_LAYERS):
            _fail_config(
                "enabled_layers: в v1 РОВНО "
                f"{list(D.V1_ENABLED_LAYERS)} (DATA_CONTRACTS §7; "
                f"EXECUTION недоступен до H.7.5); получено {list(layers)}")
        if not isinstance(self.verify_layer_record_sha256, bool):
            _fail_config(
                "verify_layer_record_sha256: ожидается bool; получено "
                f"{self.verify_layer_record_sha256!r}")
        if self.verify_layer_record_sha256 is not True:
            _fail_config(
                "verify_layer_record_sha256=False ЗАПРЕЩЁН в v1 "
                "(ослабление целостности — решение владельца при "
                "необходимости; DATA_CONTRACTS §7)")
        # Нормализация порядка — детерминированный канонический кортеж.
        canonical_layers = tuple(
            layer for layer in D.AUDIT_LAYERS if layer in layers)
        if canonical_layers != tuple(layers):
            object.__setattr__(self, "enabled_layers", canonical_layers)
        expected = canonical_sha256({
            "audit_policy_version": version,
            "enabled_layers": list(canonical_layers),
            "verify_layer_record_sha256": self.verify_layer_record_sha256,
        })
        provided = self.audit_config_sha256
        if provided is None:
            object.__setattr__(self, "audit_config_sha256", expected)
        elif not is_hex64(provided) or provided != expected:
            _fail_config(
                "audit_config_sha256 не соответствует пересчёту по N-22 "
                f"(ожидалось {expected!r}, получено {provided!r}) — "
                "fail-closed")

    def as_dict(self) -> Mapping:
        return jsonable_copy({
            "audit_policy_version": self.audit_policy_version,
            "enabled_layers": list(self.enabled_layers),
            "verify_layer_record_sha256": self.verify_layer_record_sha256,
            "audit_config_sha256": self.audit_config_sha256,
        })

    @classmethod
    def from_mapping(cls, mapping: Mapping) -> "AuditOperationPolicy":
        if not isinstance(mapping, Mapping):
            _fail_config(
                "policy: ожидается Mapping формы AuditOperationPolicy")
        keys = set(mapping.keys())
        if keys != set(POLICY_FIELDS) | {"audit_config_sha256"}:
            expected_set = sorted(set(POLICY_FIELDS) |
                                  {"audit_config_sha256"})
            raise AuditConfigError(
                "policy: состав РОВНО "
                f"{expected_set}; получено {sorted(keys)}")
        return cls(
            audit_policy_version=mapping["audit_policy_version"],
            enabled_layers=tuple(mapping["enabled_layers"]),
            verify_layer_record_sha256=mapping[
                "verify_layer_record_sha256"],
            audit_config_sha256=mapping.get("audit_config_sha256"),
        )


# ---------------------------------------------------------------- #
# Структурная валидация слой-записей (класс A) и пересчёт source
# identity — РОВНО контрактные композиции ИСТОЧНИКОВ, БЕЗ P-ID
# (AUDIT_RECORD_MODEL §4)
# ---------------------------------------------------------------- #

SIX_FIELD_REQUIRED_FIELDS: Tuple[str, ...] = (
    "record_index", "kind", "source", "runtime_instance_id",
    "event_time", "payload", "record_sha256", "processing_timestamp",
)

FOUR_FIELD_REQUIRED_FIELDS: Tuple[str, ...] = (
    "record_index", "kind", "runtime_instance_id", "payload",
    "record_sha256", "processing_timestamp",
)


def _require_input(condition: bool, message: str) -> None:
    if not condition:
        raise AuditInputError(message)


def _validate_common_field_types(record: Mapping) -> None:
    record_index = record["record_index"]
    _require_input(
        isinstance(record_index, int) and not isinstance(record_index, bool)
        and record_index >= 0,
        f"record_index: ожидается int >= 0; получено {record_index!r}")
    runtime_instance_id = record["runtime_instance_id"]
    _require_input(
        runtime_instance_id is None or
        (isinstance(runtime_instance_id, str) and runtime_instance_id),
        "runtime_instance_id: ожидается непустая строка или None "
        f"(None-семантика verbatim); получено {runtime_instance_id!r}")
    _require_input(isinstance(record["payload"], Mapping),
                   "payload: ожидается Mapping (полная verbatim-запись "
                   "слоя)")
    record_sha256 = record["record_sha256"]
    _require_input(is_hex64(record_sha256),
                   "record_sha256: ожидается SHA-256 hexdigest (64 "
                   f"hex-символа); получено {record_sha256!r}")
    processing_timestamp = record["processing_timestamp"]
    _require_input(
        processing_timestamp is None or
        (isinstance(processing_timestamp, str) and processing_timestamp),
        "processing_timestamp: ожидается непустая строка (метка "
        f"владельца) или None; получено {processing_timestamp!r}")


def validate_layer_record(layer: str, record: Mapping) -> Mapping:
    """Структурная валидация per-layer (класс A; AUDIT_RECORD_MODEL
    §4 п.1): обязательные поля записи слоя присутствуют и типизированы;
    kind — в закрытом kind-наборе слоя; record_sha256 — hex64.
    Несоответствие → AuditInputError (НОЛЬ побочных эффектов).
    Возвращает jsonable-копию записи."""
    _require_input(isinstance(record, Mapping),
                   "запись слоя: ожидается Mapping (verbatim-форма "
                   "all_records() слоя)")
    kinds = D.layer_record_kinds(layer)
    record_json = jsonable_copy(dict(record))
    kind = record_json.get("kind")
    _require_input(isinstance(kind, str) and kind in kinds,
                   f"kind {kind!r} вне закрытого набора записей слоя "
                   f"{layer} {list(kinds)} (расширение — отдельное "
                   "решение владельца, N-20)")
    profile = D.LAYER_STRUCTURAL_PROFILE[layer]
    required = (SIX_FIELD_REQUIRED_FIELDS if profile ==
                D.STRUCTURAL_PROFILE_SIX_FIELD else
                FOUR_FIELD_REQUIRED_FIELDS)
    missing = [name for name in required if name not in record_json]
    _require_input(not missing,
                   f"запись слоя {layer}: отсутствуют обязательные поля "
                   f"{missing} (форма all_records() [ФАКТ журнала])")
    _validate_common_field_types(record_json)
    if profile == D.STRUCTURAL_PROFILE_SIX_FIELD:
        source = record_json["source"]
        _require_input(isinstance(source, str) and source,
                       f"source: ожидается непустая строка (закрытый "
                       f"словарь источника слоя {layer}); получено "
                       f"{source!r}")
        event_time = record_json["event_time"]
        _require_input(
            event_time is None or
            (isinstance(event_time, str) and event_time),
            "event_time: ожидается непустая строка (verbatim из данных, "
            f"V-9=B) или None; получено {event_time!r}")
    return record_json


def recompute_source_record_sha256(layer: str, record: Mapping) -> str:
    """Пересчёт record_sha256 записи слоя — РОВНО по контрактной
    identity-композиции ИСТОЧНИКА (AUDIT_RECORD_MODEL §4 п.2; БЕЗ
    проекции P-ID — применение проекции к слой-проверке ЗАПРЕЩЕНО):
      six-field (ReaderJournal/PositionJournal) — canonical_sha256(
        {record_index, kind, source, runtime_instance_id, event_time,
        payload}), payload VERBATIM (вкл. вложенную метку уровня
        перехода); верхнеуровневые record_sha256/processing_timestamp
        вне состава (исключены ЯВНЫМ перечислением состава);
      four-field (SignalJournal/RiskJournal) — canonical_sha256(
        {record_index, kind, runtime_instance_id, payload}).
    Состав строится из полей ДОСТАВЛЕННОЙ записи."""
    composition = D.LAYER_SOURCE_COMPOSITION[layer]
    record_json = jsonable_copy(dict(record))
    if composition == D.SOURCE_COMPOSITION_SIX_FIELD:
        composition_payload = {
            "record_index": record_json["record_index"],
            "kind": record_json["kind"],
            "source": record_json["source"],
            "runtime_instance_id": record_json["runtime_instance_id"],
            "event_time": record_json["event_time"],
            "payload": record_json["payload"],
        }
    else:
        composition_payload = {
            "record_index": record_json["record_index"],
            "kind": record_json["kind"],
            "runtime_instance_id": record_json["runtime_instance_id"],
            "payload": record_json["payload"],
        }
    return canonical_sha256(jsonable_copy(composition_payload))


def extract_anchors(layer: str, kind: str,
                    payload: Mapping) -> Tuple[Optional[str],
                                               Optional[str],
                                               Optional[int]]:
    """Извлечение якорей по ЗАКРЫТОЙ per-kind таблице
    (AUDIT_RECORD_MODEL §5): поле отсутствует → None (никогда 0/
    фиктивное значение — инвариант None ≠ 0). Возвращает кортеж
    (decision_sha256, event_id, stream_epoch); типы якорей валидируются
    (hex64|None / непустая str|None / int|None)."""
    spec = D.ANCHOR_EXTRACTION[(layer, kind)]
    payload_json = jsonable_copy(dict(payload))
    decision_key = spec["decision_sha256"]
    decision = payload_json.get(decision_key) if decision_key else None
    if decision is not None and not is_hex64(decision):
        raise AuditInputError(
            f"payload.{decision_key}: ожидается SHA-256 hexdigest или "
            f"None; получено {decision!r}")
    event_key = spec["event_id"]
    event_id = payload_json.get(event_key) if event_key else None
    if event_id is not None and \
            (not isinstance(event_id, str) or not event_id):
        raise AuditInputError(
            f"payload.{event_key}: ожидается непустая строка или None; "
            f"получено {event_id!r}")
    epoch_key = spec["stream_epoch"]
    stream_epoch = payload_json.get(epoch_key) if epoch_key else None
    if stream_epoch is not None and \
            (not isinstance(stream_epoch, int) or
             isinstance(stream_epoch, bool)):
        raise AuditInputError(
            f"payload.{epoch_key}: ожидается int или None; получено "
            f"{stream_epoch!r}")
    return decision, event_id, stream_epoch


# ---------------------------------------------------------------- #
# DC-9 AuditRecord — единый аудит-конверт (AUDIT_RECORD_MODEL §2)
# ---------------------------------------------------------------- #

AUDIT_RECORD_FIELDS: Tuple[str, ...] = (
    "audit_index",
    "layer",
    "record_kind",
    "record_sha256",
    "decision_sha256",
    "runtime_instance_id",
    "event_id",
    "stream_epoch",
    "payload",
    "run_identity",
    "event_time",
    "processing_timestamp",
    "prev_audit_sha256",
    "audit_sha256",
)


@dataclass(frozen=True)
class AuditRecord:
    """DC-9 — AuditRecord (frozen; AUDIT_RECORD_MODEL §2; закрытый
    состав v1 — 14 полей). Конструируется ТОЛЬКО AuditLedger (AL-1):
    ни один другой компонент не создаёт объекты DC-9.

    audit_sha256 = canonical_sha256(project_identity(identity_payload))
    — identity_payload = ВСЕ поля §2, кроме самого audit_sha256
    (вкл. верифицированное source identity — record_sha256 слоя);
    вычисляется конструктором и верифицируется при пересчёте
    (fail-closed; одно правило P-ID всюду — §3.3).
    """

    audit_index: int
    layer: str
    record_kind: str
    record_sha256: Optional[str]
    decision_sha256: Optional[str]
    runtime_instance_id: Optional[str]
    event_id: Optional[str]
    stream_epoch: Optional[int]
    payload: Mapping
    run_identity: Mapping
    event_time: Optional[str]
    processing_timestamp: Optional[str]
    prev_audit_sha256: str
    audit_sha256: Optional[str] = None

    def __post_init__(self) -> None:
        error = AuditInputError
        if not isinstance(self.audit_index, int) or \
                isinstance(self.audit_index, bool) or \
                self.audit_index < 0:
            raise error(
                f"audit_index: ожидается int >= 0; получено "
                f"{self.audit_index!r}")
        if not D.is_known_layer(self.layer):
            raise error(
                f"layer {self.layer!r} вне закрытого словаря AUDIT_LAYERS "
                f"{list(D.AUDIT_LAYERS)} (расширение — отдельное решение "
                "владельца, N-20)")
        kinds = D.layer_record_kinds(self.layer)
        if not isinstance(self.record_kind, str) or \
                self.record_kind not in kinds:
            raise error(
                f"record_kind {self.record_kind!r} вне закрытого набора "
                f"слоя {self.layer} {list(kinds)}")
        if self.layer == D.LAYER_LEDGER:
            if self.record_sha256 is not None:
                raise error(
                    "record_sha256 LEDGER-записи: РОВНО None (OD-3; "
                    "фиктивное значение запрещено — AUDIT_RECORD_MODEL "
                    f"§2/§9); получено {self.record_sha256!r}")
        elif not is_hex64(self.record_sha256):
            # STAGE 1 EI-9: безусловная fail-closed ветка «layer
            # EXECUTION: слой зарезервирован H.7.5» (база model.py:614-618)
            # УДАЛЕНА — EXECUTION-записи проходят общее правило hex64
            # record_sha256, как остальные слои-источники. Все прочие
            # проверки сохранены без изменений; LEDGER-ветка выше —
            # без изменений; v1-гейт политики (Stage 2) не затронут.
            raise error(
                "record_sha256 слой-записи: ожидается верифицированный "
                f"SHA-256 hexdigest; получено {self.record_sha256!r}")
        if self.decision_sha256 is not None and \
                not is_hex64(self.decision_sha256):
            raise error(
                "decision_sha256: ожидается SHA-256 hexdigest или None "
                f"(отсутствие якоря — честный None); получено "
                f"{self.decision_sha256!r}")
        if self.runtime_instance_id is not None and \
                (not isinstance(self.runtime_instance_id, str) or
                 not self.runtime_instance_id):
            raise error(
                "runtime_instance_id: ожидается непустая строка или None "
                f"(None-семантика сохранена); получено "
                f"{self.runtime_instance_id!r}")
        if self.event_id is not None and \
                (not isinstance(self.event_id, str) or not self.event_id):
            raise error(
                "event_id: ожидается непустая строка или None; получено "
                f"{self.event_id!r}")
        if self.stream_epoch is not None and \
                (not isinstance(self.stream_epoch, int) or
                 isinstance(self.stream_epoch, bool)):
            raise error(
                f"stream_epoch: ожидается int или None; получено "
                f"{self.stream_epoch!r}")
        if not isinstance(self.payload, Mapping):
            raise error(
                "payload: ожидается Mapping (полная verbatim-запись "
                "слоя / закрытая per-kind LEDGER-форма)")
        object.__setattr__(
            self, "payload",
            deep_freeze(jsonable_copy(dict(self.payload))))
        # run_identity — бит-в-бит валидируемая AL-1 Mapping-форма
        # (13 полей; пересчёт run_identity_sha256 — fail-closed).
        run_identity = validate_run_identity_mapping(
            self.run_identity, error=error)
        object.__setattr__(self, "run_identity", deep_freeze(run_identity))
        if self.event_time is not None and \
                (not isinstance(self.event_time, str) or
                 not self.event_time):
            raise error(
                "event_time: ожидается непустая строка (verbatim из "
                f"данных, V-9=B) или None; получено {self.event_time!r}")
        if self.processing_timestamp is not None and \
                (not isinstance(self.processing_timestamp, str) or
                 not self.processing_timestamp):
            raise error(
                "processing_timestamp: ожидается непустая строка (метка "
                f"владельца, V-9=B) или None; получено "
                f"{self.processing_timestamp!r}")
        if not is_hex64(self.prev_audit_sha256):
            raise error(
                "prev_audit_sha256: ожидается SHA-256 hexdigest "
                f"(genesis для первой записи); получено "
                f"{self.prev_audit_sha256!r}")
        expected = compute_audit_sha256(self.identity_payload())
        provided = self.audit_sha256
        if provided is None:
            object.__setattr__(self, "audit_sha256", expected)
        elif not is_hex64(provided) or provided != expected:
            raise AuditStateError(
                "audit_sha256 не соответствует пересчёту по единому "
                f"правилу P-ID (ожидалось {expected!r}, получено "
                f"{provided!r}) — fail-closed")

    def identity_payload(self) -> Mapping:
        """13-полевый identity payload (ВСЕ поля §2, кроме самого
        audit_sha256; вкл. верифицированное source identity — §3.4)."""
        payload = self.as_dict()
        payload.pop("audit_sha256")
        return payload

    def as_dict(self) -> Mapping:
        """Полный 14-полевый DC-9 Mapping (jsonable, независимая
        копия)."""
        return jsonable_copy({
            name: getattr(self, name) for name in AUDIT_RECORD_FIELDS
        })

    @classmethod
    def from_mapping(cls, mapping: Mapping) -> "AuditRecord":
        """Валидирующая сборка из Mapping-формы (recover(); состав
        РОВНО 14 полей DC-9; audit_sha256 верифицируется пересчётом —
        fail-closed)."""
        if not isinstance(mapping, Mapping):
            raise AuditStateError(
                "AuditRecord payload: ожидается Mapping (14 полей DC-9)")
        keys = set(mapping.keys())
        expected_keys = set(AUDIT_RECORD_FIELDS)
        if keys != expected_keys:
            missing = sorted(expected_keys - keys)
            extra = sorted(keys - expected_keys)
            raise AuditStateError(
                "AuditRecord payload: состав РОВНО 14 полей DC-9 "
                f"(AUDIT_RECORD_MODEL §2); отсутствуют {missing}; "
                f"лишние {extra}")
        return cls(**{name: mapping[name] for name in AUDIT_RECORD_FIELDS})


# ---------------------------------------------------------------- #
# AL-3 ReconciliationReport (DATA_CONTRACTS §5)
# ---------------------------------------------------------------- #


@dataclass(frozen=True)
class ReconciliationReport:
    """AL-3 — результат сверки (frozen). Описание расхождения —
    СТРУКТУРНОЕ (без свободного текста, N-20). РОВНО одно из
    layer/source_id задано (H.6 DecisionJournal — digest-only источник
    с source_id, НЕ слой AUDIT_LAYERS — корректировка PHASE 1.1 №3).
    checked_at_audit_index — audit_index последней записи chain на
    момент сверки; -1 — маркер пустой chain (записей ещё нет; OD-5:
    индексы с нуля, позиция «до первой записи»)."""

    layer: Optional[str]
    source_id: Optional[str]
    runtime_instance_id: Optional[str]
    status: str
    expected_digest: Optional[str]
    actual_digest: Optional[str]
    observed_count: Optional[int]
    source_count: Optional[int]
    checked_at_audit_index: int

    def __post_init__(self) -> None:
        if self.layer is not None and \
                not D.is_known_layer(self.layer):
            raise AuditInputError(
                f"layer {self.layer!r} вне закрытого словаря "
                f"AUDIT_LAYERS")
        if self.source_id is not None and \
                self.source_id not in D.DIGEST_ONLY_SOURCES:
            raise AuditInputError(
                f"source_id {self.source_id!r} вне закрытого словаря "
                f"DIGEST_ONLY_SOURCES {list(D.DIGEST_ONLY_SOURCES)}")
        if (self.layer is None) == (self.source_id is None):
            raise AuditInputError(
                "РОВНО одно из layer/source_id задано (layer=None "
                "ТОЛЬКО для digest-only источника — DATA_CONTRACTS §5)")
        if self.runtime_instance_id is not None and \
                (not isinstance(self.runtime_instance_id, str) or
                 not self.runtime_instance_id):
            raise AuditInputError(
                "runtime_instance_id: ожидается непустая строка или "
                f"None; получено {self.runtime_instance_id!r}")
        if self.status not in D.RECONCILIATION_STATUSES:
            raise AuditInputError(
                f"status {self.status!r} вне закрытого словаря "
                f"RECONCILIATION_STATUSES "
                f"{list(D.RECONCILIATION_STATUSES)} (расширение — "
                "отдельное решение владельца, N-20)")
        for name in ("expected_digest", "actual_digest"):
            value = getattr(self, name)
            if value is not None and not is_hex64(value):
                raise AuditInputError(
                    f"{name}: ожидается SHA-256 hexdigest или None; "
                    f"получено {value!r}")
        if self.status == D.STATUS_SOURCE_UNAVAILABLE:
            if self.expected_digest is not None or \
                    self.actual_digest is not None:
                raise AuditInputError(
                    "SOURCE_UNAVAILABLE: expected_digest/actual_digest "
                    "РОВНО None (никаких значений-заглушек — AL-6; "
                    "None ≠ 0)")
            if self.source_id is not None and \
                    self.source_count is not None:
                raise AuditInputError(
                    "digest-only SOURCE_UNAVAILABLE: source_count РОВНО "
                    "None (публичный API недоступен)")
        else:
            if self.expected_digest is None or self.actual_digest is None:
                raise AuditInputError(
                    f"status {self.status}: expected_digest/actual_digest "
                    "обязательны (hex64; None — только при "
                    "SOURCE_UNAVAILABLE)")
        for name in ("observed_count", "source_count"):
            value = getattr(self, name)
            if value is not None and \
                    (not isinstance(value, int) or
                     isinstance(value, bool) or value < 0):
                raise AuditInputError(
                    f"{name}: ожидается int >= 0 или None; получено "
                    f"{value!r}")
        if self.source_id is not None and self.observed_count is not None:
            raise AuditInputError(
                "digest-only: observed_count РОВНО None (per-record "
                "наблюдения источника не существует — DATA_CONTRACTS §5)")
        if not isinstance(self.checked_at_audit_index, int) or \
                isinstance(self.checked_at_audit_index, bool) or \
                self.checked_at_audit_index < -1:
            raise AuditInputError(
                "checked_at_audit_index: ожидается int >= -1 (-1 — "
                f"маркер пустой chain); получено "
                f"{self.checked_at_audit_index!r}")

    def as_dict(self) -> Mapping:
        return jsonable_copy({
            "layer": self.layer,
            "source_id": self.source_id,
            "runtime_instance_id": self.runtime_instance_id,
            "status": self.status,
            "expected_digest": self.expected_digest,
            "actual_digest": self.actual_digest,
            "observed_count": self.observed_count,
            "source_count": self.source_count,
            "checked_at_audit_index": self.checked_at_audit_index,
        })


# ---------------------------------------------------------------- #
# AL-4 ChainVerificationReport (DATA_CONTRACTS §6)
# ---------------------------------------------------------------- #


@dataclass(frozen=True)
class ChainVerificationReport:
    """AL-4 — результат проверки chain (frozen; HASH_CHAIN §4)."""

    status: str
    broken_audit_index: Optional[int] = None
    reason_code: Optional[str] = None

    def __post_init__(self) -> None:
        if self.status not in ("VERIFIED", "BROKEN"):
            raise AuditInputError(
                f"status {self.status!r} вне закрытого набора "
                "{VERIFIED, BROKEN} (DATA_CONTRACTS §6)")
        if self.status == "VERIFIED":
            if self.broken_audit_index is not None or \
                    self.reason_code is not None:
                raise AuditInputError(
                    "VERIFIED: broken_audit_index/reason_code РОВНО None")
        else:
            if not isinstance(self.broken_audit_index, int) or \
                    isinstance(self.broken_audit_index, bool) or \
                    self.broken_audit_index < 0:
                raise AuditInputError(
                    "BROKEN: broken_audit_index — int >= 0 (первая "
                    f"позиция, где проверка не сошлась); получено "
                    f"{self.broken_audit_index!r}")
            if self.reason_code not in D.CHAIN_VIOLATION_REASONS:
                raise AuditInputError(
                    f"reason_code {self.reason_code!r} вне закрытого "
                    f"словаря CHAIN_VIOLATION_REASONS "
                    f"{list(D.CHAIN_VIOLATION_REASONS)}")

    def as_dict(self) -> Mapping:
        return jsonable_copy({
            "status": self.status,
            "broken_audit_index": self.broken_audit_index,
            "reason_code": self.reason_code,
        })


__all__ = [
    "HEX64_PATTERN",
    "is_hex64",
    "project_identity",
    "compute_audit_sha256",
    "RUN_IDENTITY_FIELDS",
    "RUN_IDENTITY_UPSTREAM_FIELDS",
    "RUN_IDENTITY_HASH_FIELDS",
    "RunIdentity",
    "validate_run_identity_mapping",
    "run_identity_payload_of",
    "AuditOperationPolicy",
    "POLICY_FIELDS",
    "AuditRecord",
    "AUDIT_RECORD_FIELDS",
    "ReconciliationReport",
    "ChainVerificationReport",
    "validate_layer_record",
    "recompute_source_record_sha256",
    "extract_anchors",
    "SIX_FIELD_REQUIRED_FIELDS",
    "FOUR_FIELD_REQUIRED_FIELDS",
]
