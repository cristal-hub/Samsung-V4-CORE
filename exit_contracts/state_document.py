# exit_contracts/state_document.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE B. TC-3 — StateDocument.
#
# НОРМАТИВНАЯ ОСНОВА:
#   * Ратификация владельца OD-10 §4.1: строгий, версионированный,
#     identity-привязанный, самоверифицируемый контракт состояния;
#     НИКАКИХ автоматических миграций, compatibility guessing, silent
#     repair, implicit reset; fail-closed на неподдерживаемых версиях
#     (старых И новых), повреждённых хешах, несовпадении identity,
#     отсутствующих обязательных полях, частичных/неизвестных/структурно
#     недопустимых состояниях. Любой reset — отдельный явный
#     provenance-акт, НИКОГДА fallback восстановления.
#   * HE-P15 ATD-5 (формат state-документа), §6.4 (stateful contract),
#     §6.3.3 спецификации HE-P16 (таблица поведения strict restore).
#
# РАЗДЕЛЕНИЕ ОТВЕТСТВЕННОСТИ (§6.3.1 — четыре слоя):
#   1. Хранение/транзакции RuntimeState — H.3 strategy_runtime
#      (PROTECTED; не изменяется; snapshot envelope v2, tamper ->
#      StateIntegrityError, версия -> StateVersionMismatch).
#   2. Семантика payload (ExitState) — будущий stateful exit block
#      (Stage G/H per block).
#   3. Формат документа + строгая валидация — ЭТОТ МОДУЛЬ (Stage B:
#      формат; Stage E: lifecycle). НЕ второй runtime state engine.
#   4. Restore-валидация — этот модуль + существующий restore-путь H.3
#      без изменений.
#
# БЕЗ ВНУТРЕННЕГО ХЕША (§6.3.4/ТЗ §6.4): целостность обеспечивает
#   существующая snapshot-envelope механика H.3 (E-C3/E-C4), покрывающая
#   весь RuntimeState включая block payloads. Внутренний per-payload хеш
#   был рассмотрен и ОТКЛОНЁН [PROPOSAL-REJECTED]: дублировал бы
#   integrity-механизм конверта внутри каждой транзакции обновления
#   блока и создавал второй state engine.
#
# STRICT RESTORE (таблица §6.3.3 — все отказы fail-closed):
#   неподдерживаемая старая/новая версия -> StateDocumentVersionError
#   (миграции НЕВОЗМОЖНЫ по конструкции);
#   identity mismatch                     -> StateDocumentIdentityError;
#   отсутствующее обязательное поле       -> StateDocumentInvalidError;
#   неизвестное/лишнее поле               -> StateDocumentInvalidError
#                                            (никакой discard-and-continue);
#   структурно недопустимый документ      -> StateDocumentInvalidError;
#   неверный scope                        -> StateDocumentInvalidError;
#   повреждённый/не-JSON payload          -> StateDocumentInvalidError.
#
# ГРАНИЦЫ ИМПОРТА (спецификация §6.3.4/§15.2 — ЖЁСТКОЕ ТРЕБОВАНИЕ):
#   stdlib, собственные подмодули, H.2 canonical/immutability.
#   strategy_runtime НЕ ИМПОРТИРУЕТСЯ — формат — чистая библиотека,
#   потребляемая блоками и (позже) wiring glue; restore идёт через
#   существующий snapshot/restore H.3 без изменений.
#
# CORRECTION 01 (B): порядок проверок decode() приведён к нормативному
#   §6.3.4: (1) version gate -> (2) identity check -> (3) schema
#   validation. Ошибки версии и identity имеют приоритет над ошибками
#   схемы: неизвестная версия + дефект схемы -> StateDocumentVersionError;
#   несовпадение identity + дефект схемы -> StateDocumentIdentityError.
#   Формат документа, strict restore, запрет миграций/repair/reset и
#   типы ошибок для отдельных дефектов НЕ изменились.
#
# STAGE E (lifecycle, ТЗ Stage E; спецификация §6.3.1 слой 3 «Stage B
#   (формат) / E (lifecycle)», §16.2 row E): добавлены РОВНО две
#   lifecycle-операции codec — persist() (строгая персистенция: каноническая
#   deep-frozen JSON-safe форма для storage-слоя H.3 RuntimeState.blocks) и
#   load() (строгая загрузка из storage: делегирование decode() с той же
#   политикой OD-10). Это ЕДИНСТВЕННЫЙ lifecycle-путь формата:
#   build -> persist -> [H.3 snapshot/restore без изменений] -> load ->
#   (обновление payload — ТОЛЬКО слой 2, блок-владелец) -> persist -> ...
#   Никакой новой семантики, миграций, repair, reset-fallback, значений по
#   умолчанию; поведение существующих build/encode/decode/StateDocument НЕ
#   изменено. Reset — отдельный явный protocol-акт H.3 (with_reset,
#   epoch+1), НИКОГДА не вызывается как fallback загрузки.

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from validators.canonical import validate_json_value
from validators.immutability import deep_freeze, jsonable_copy

from .errors import (
    StateDocumentIdentityError,
    StateDocumentInvalidError,
    StateDocumentVersionError,
)

# Scope фиксируется константой: состояние блока instance-scoped,
# cross-instance документы запрещены (ATD-5).
STATE_DOCUMENT_SCOPE_RUNTIME_INSTANCE = "runtime_instance"

# Ровно четыре поля схемы документа (ATD-5; §6.3.2): неизвестные и
# недостающие ключи отклоняются (strict schema; никакой толерантности).
_STATE_DOCUMENT_KEYS = frozenset({
    "state_schema_version", "block_instance_id", "scope", "payload",
})

_FACTORY_TOKEN = object()


def _fail_invalid(message: str) -> StateDocumentInvalidError:
    return StateDocumentInvalidError(f"StateDocument: {message}")


def _require_identifier(value: object, field_name: str) -> str:
    if isinstance(value, bool) or not isinstance(value, str):
        raise _fail_invalid(
            f"поле {field_name!r}: ожидается непустая строка; получено "
            f"{value!r} (тип {type(value).__name__})")
    if not value:
        raise _fail_invalid(f"поле {field_name!r}: пустая строка запрещена")
    return value


def _validate_payload_json_safe(value: object, field_name: str) -> None:
    """JSON-безопасность payload (fail-closed без «тихой» сериализации).

    validate_json_value (примитив H.2 canonical) отклоняет NaN/Infinity,
    set/bytes/объекты/циклы. Ошибка конвертируется в типизированный
    отказ StateDocument (никогда — в успешное значение).
    """
    try:
        validate_json_value(value, field_name)
    except Exception as exc:
        raise _fail_invalid(
            f"поле {field_name!r}: payload обязан быть JSON-safe "
            f"отображением: {exc}") from exc


@dataclass(frozen=True)
class StateDocument:
    """Документ состояния stateful-блока (ATD-5; §6.3.2).

    {state_schema_version, block_instance_id, scope, payload}.
    payload — торгово-нейтральный словарь блока (семантика — слой 2,
    будущий ExitState Stage G/H), глубокo заморожен. Внутреннего хеша
    НЕТ (см. заголовок модуля). Никаких скрытых полей.
    """

    state_schema_version: str
    block_instance_id: str
    scope: str
    payload: Mapping
    _creation_token: object = field(repr=False, compare=False, default=None)

    def __post_init__(self) -> None:
        if self._creation_token is not _FACTORY_TOKEN:
            raise _fail_invalid(
                "прямой вызов конструктора запрещён: документ создаётся "
                "только через StateDocumentCodec (fail-closed)")
        version = _require_identifier(self.state_schema_version,
                                      "state_schema_version")
        if version != self.state_schema_version:
            raise _fail_invalid(
                "state_schema_version не прошёл нормализацию")  # pragma: no cover
        _require_identifier(self.block_instance_id, "block_instance_id")
        if self.scope != STATE_DOCUMENT_SCOPE_RUNTIME_INSTANCE:
            raise _fail_invalid(
                f"поле 'scope': допустимо только "
                f"{STATE_DOCUMENT_SCOPE_RUNTIME_INSTANCE!r} (state "
                f"instance-scoped; cross-instance документы запрещены, "
                f"ATD-5); получено {self.scope!r}")
        if not isinstance(self.payload, Mapping):
            raise _fail_invalid(
                f"поле 'payload': ожидается отображение; получено "
                f"{type(self.payload).__name__}")
        _validate_payload_json_safe(jsonable_copy(dict(self.payload)),
                                    "payload")
        object.__setattr__(
            self, "payload", deep_freeze(jsonable_copy(dict(self.payload))))

    def as_jsonable(self) -> Mapping:
        """JSON-safe представление документа (provenance/trace)."""
        return jsonable_copy({
            "state_schema_version": self.state_schema_version,
            "block_instance_id": self.block_instance_id,
            "scope": self.scope,
            "payload": jsonable_copy(dict(self.payload)),
        })


class StateDocumentCodec:
    """Строгий codec формата (§6.3.4): strict encode / strict decode.

    Никаких миграций, repair, reset, удаления неизвестных полей,
    добавления отсутствующих, значений по умолчанию, частичного
    восстановления, schema-tolerant merging (ратифицированный OD-10).
    """

    @staticmethod
    def encode(document: StateDocument) -> Mapping[str, Any]:
        """Каноническое JSON-safe представление (для RuntimeState.blocks
        и snapshot-слоя H.3 без изменений)."""
        if not isinstance(document, StateDocument):
            raise _fail_invalid(
                f"encode: ожидается StateDocument; получено "
                f"{type(document).__name__}")
        return document.as_jsonable()

    @staticmethod
    def decode(raw: Mapping[str, Any], *, expected_schema_version: str,
               expected_block_instance_id: str) -> StateDocument:
        """Строгий decode в НОРМАТИВНОМ ПОРЯДКЕ §6.3.4 (CORRECTION 01 B):

          ШАГ 1 — version gate: наличие и допустимость
            state_schema_version. Отсутствующая версия — типизированный
            отказ; неизвестная/чужая версия — StateDocumentVersionError.
            Никакой миграции, никакого fallback, никакого
            автоматического исправления.
          ШАГ 2 — identity check: block_instance_id против
            expected_block_instance_id. Несовпадение —
            StateDocumentIdentityError; обнаруживается РАНЬШЕ ошибок
            schema-валидации.
          ШАГ 3 — schema validation: ТОЛЬКО после успешных шагов 1-2 —
            обязательные поля, неизвестные поля, типы, scope, payload,
            вложенная структура, JSON-safety. Нарушение схемы —
            StateDocumentInvalidError.

        Любое отклонение — типизированный отказ. Никогда не ремонтирует,
        не мигрирует, не отбрасывает поля, не подставляет значения по
        умолчанию (§6.3.3; ратифицированный OD-10).
        """
        # Валидация АРГУМЕНТОВ вызова (не схемы документа): имена
        # expected_* обязаны быть корректными идентификаторами.
        expected_schema_version = _require_identifier(
            expected_schema_version, "expected_schema_version")
        expected_block_instance_id = _require_identifier(
            expected_block_instance_id, "expected_block_instance_id")

        if not isinstance(raw, Mapping):
            raise _fail_invalid(
                f"decode: ожидается отображение документа; получено "
                f"{type(raw).__name__}")

        keys = set(raw.keys())

        # --- ШАГ 1: VERSION GATE (§6.3.4; ратифицированный OD-10) -------
        if "state_schema_version" not in keys:
            # Отсутствующая версия — типизированный отказ на гейте (до
            # identity и схемы); частичное восстановление запрещено.
            raise _fail_invalid(
                "отсутствует обязательное поле 'state_schema_version' "
                "(version gate §6.3.4; частичное восстановление "
                "запрещено)")
        raw_version = raw["state_schema_version"]
        if isinstance(raw_version, bool) or not isinstance(raw_version, str):
            raise StateDocumentVersionError(
                f"StateDocument: поле 'state_schema_version': ожидается "
                f"строковая версия; получено {raw_version!r} (тип "
                f"{type(raw_version).__name__}) — строгая политика OD-10: "
                f"неподдерживаемая версия -> отказ, никаких миграций")
        if raw_version != expected_schema_version:
            # Старая И новая версия — один и тот же строгий отказ
            # (ратификация OD-10 §4.1(3); §6.3.3).
            raise StateDocumentVersionError(
                f"StateDocument: неподдерживаемая state_schema_version "
                f"{raw_version!r}; ожидалась {expected_schema_version!r} — "
                f"никаких автоматических миграций, отказ fail-closed "
                f"(OD-10 strict)")

        # --- ШАГ 2: IDENTITY CHECK (ATD-5; E-15; OD-10 §4.1(3)) ----------
        if "block_instance_id" not in keys:
            # Отсутствующее обязательное identity-поле — типизированный
            # отказ на identity-шаге (до схемы).
            raise _fail_invalid(
                "отсутствует обязательное поле 'block_instance_id' "
                "(identity check §6.3.4; частичное восстановление "
                "запрещено)")
        raw_block_instance_id = raw["block_instance_id"]
        if isinstance(raw_block_instance_id, bool) or \
                not isinstance(raw_block_instance_id, str):
            raise _fail_invalid(
                f"поле 'block_instance_id': ожидается строка; получено "
                f"{raw_block_instance_id!r} (тип "
                f"{type(raw_block_instance_id).__name__})")
        if raw_block_instance_id != expected_block_instance_id:
            # Восстановление чужого состояния запрещено (ATD-5; E-15
            # линия identity-проверки). Выявляется РАНЬШЕ schema-ошибок.
            raise StateDocumentIdentityError(
                f"StateDocument: несовпадение identity: документ "
                f"принадлежит block_instance_id="
                f"{raw_block_instance_id!r}, восстановление требует "
                f"{expected_block_instance_id!r} — отказ fail-closed")

        # --- ШАГ 3: SCHEMA VALIDATION (после успешных шагов 1-2) ---------
        unknown = sorted(keys - _STATE_DOCUMENT_KEYS)
        if unknown:
            # Никакой толерантности и discard-and-continue (§6.3.3).
            raise _fail_invalid(
                f"неизвестные поля документа (fail-closed, никакого "
                f"discard-and-continue): {unknown}")
        missing = sorted(_STATE_DOCUMENT_KEYS - keys)
        if missing:
            raise _fail_invalid(
                f"отсутствуют обязательные поля документа: {missing} "
                f"(частичное восстановление запрещено)")

        raw_scope = raw["scope"]
        if raw_scope != STATE_DOCUMENT_SCOPE_RUNTIME_INSTANCE:
            raise _fail_invalid(
                f"поле 'scope': допустимо только "
                f"{STATE_DOCUMENT_SCOPE_RUNTIME_INSTANCE!r}; получено "
                f"{raw_scope!r}")

        raw_payload = raw["payload"]
        if not isinstance(raw_payload, Mapping):
            raise _fail_invalid(
                f"поле 'payload': ожидается отображение; получено "
                f"{type(raw_payload).__name__}")

        return StateDocumentCodec._build(
            state_schema_version=raw_version,
            block_instance_id=raw_block_instance_id,
            scope=raw_scope,
            payload=jsonable_copy(dict(raw_payload)),
        )

    @staticmethod
    def build(*, state_schema_version: str, block_instance_id: str,
              payload: Mapping[str, Any]) -> StateDocument:
        """Конструирование НОВОГО документа (Stage B API для блоков Stage G/H).

        Scope фиксируется константой; payload обязан быть JSON-safe
        отображением; строгая валидация без значений по умолчанию.
        """
        state_schema_version = _require_identifier(
            state_schema_version, "state_schema_version")
        block_instance_id = _require_identifier(
            block_instance_id, "block_instance_id")
        if not isinstance(payload, Mapping):
            raise _fail_invalid(
                f"поле 'payload': ожидается отображение; получено "
                f"{type(payload).__name__}")
        return StateDocumentCodec._build(
            state_schema_version=state_schema_version,
            block_instance_id=block_instance_id,
            scope=STATE_DOCUMENT_SCOPE_RUNTIME_INSTANCE,
            payload=jsonable_copy(dict(payload)),
        )

    # --- Stage E: lifecycle (TC-3 strict persistence) ------------------------

    @staticmethod
    def persist(document: StateDocument) -> Mapping[str, Any]:
        """Строгая персистенция (Stage E lifecycle): каноническая форма
        документа для storage-слоя H.3 (RuntimeState.blocks[block_instance_id]
        и snapshot state.blocks).

        Гарантии: ровно schema-поля документа; JSON-safe (валидация уже
        выполнена конструктором); deep-frozen (изменение сохранённой
        формы невозможно — TypeError на любой попытке записи); никаких
        преобразований, значений по умолчанию и «улучшений» (OD-10).
        Обратная операция — load() (тот же документ бит-в-бит по
        canonical-сравнению).
        """
        if not isinstance(document, StateDocument):
            raise _fail_invalid(
                f"persist: ожидается StateDocument; получено "
                f"{type(document).__name__}")
        return deep_freeze(document.as_jsonable())

    @staticmethod
    def load(stored: Mapping[str, Any], *, expected_schema_version: str,
             expected_block_instance_id: str) -> StateDocument:
        """Строгая загрузка из storage (Stage E lifecycle): делегирование
        decode() с нормативным порядком §6.3.4 (version gate -> identity ->
        schema) и той же политикой OD-10 (никаких миграций, repair,
        discard-and-continue, значений по умолчанию, reset-fallback).

        Отказ — типизированный (StateDocumentVersionError /
        StateDocumentIdentityError / StateDocumentInvalidError);
        частичное восстановление запрещено.
        """
        return StateDocumentCodec.decode(
            stored,
            expected_schema_version=expected_schema_version,
            expected_block_instance_id=expected_block_instance_id)

    @staticmethod
    def _build(*, state_schema_version: str, block_instance_id: str,
               scope: str, payload: Mapping[str, Any]) -> StateDocument:
        return StateDocument(
            state_schema_version=state_schema_version,
            block_instance_id=block_instance_id,
            scope=scope,
            payload=payload,
            _creation_token=_FACTORY_TOKEN,
        )
