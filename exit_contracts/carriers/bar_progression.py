# exit_contracts/carriers/bar_progression.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE E.
#
# ПРИМЕЧАНИЕ О ПУТИ (отклонение от [PROPOSAL]): row E спецификации §16.2
#   предлагает корневой путь exit_contracts/bar_progression.py. Фактический
#   путь — подпакет carriers/: Stage B protected-тест
#   test_import_surface_no_stray_package_files пинит корень пакета ровно
#   восемью модулями, и корневой файл потребовал бы изменения protected
#   Stage B файла ВНЕ Stage E allowlist (§6 переходного задания: стоп/
#   предложение). Подпакет — прецедент providers/ (row C); поверхностный
#   пин Stage B остаётся нетронутым и зелёным. Минимальная альтернатива
#   для владельца: внести 'bar_progression' в PRODUCTION_MODULES/
#   production list test_import_boundaries.py и переместить модуль в
#   корень пакета отдельным разрешением.
# FR-1 — носитель закрытой bar-прогрессии: ФОРМАТ (вариант 3 — stateful
# счётчик, обновляемый ТОЛЬКО принятыми qualifying BAR_CLOSED).
#
# НОРМАТИВНАЯ ОСНОВА:
#   * HE-P15 §6.8.1 (четыре понятия; закрытая bar-прогрессия — отдельная
#     логическая последовательность), §6.8.2 (НОРМАТИВНЫЙ ЗАПРЕТ:
#     общая runtime sequence_number НЕ интерпретируется как счётчик
#     закрытых баров — нигде, ни разностью, ни индексом), §6.8.3
#     (вариант 3: stateful счётчик в состоянии блока; рекомендация
#     PROPOSAL, принятая для Stage E как формат), §6.8.4 (FUTURE
#     CONTRACT REQUIREMENTS, реализуемые этим модулем на уровне
#     формата: не-барные события не двигают прогрессию; только принятый
#     qualifying BAR_CLOSED двигает прогрессию; дубликат не двигает
#     дважды; replay даёт идентичную прогрессию; recovery восстанавливает
#     ту же прогрессию).
#   * HE-P16 спецификация: §6.3 (TC-3 StateDocument — документ-носитель),
#     §6.8 (бан sequence-вывода рестейт), §16.2 row E (FR-1 carrier
#     format module; формат-only; counting conventions stay OD-3),
#     §1200 Stage E (FR-1 carrier format + FR-4 idempotency guarantees
#     as contract machinery).
#   * OD-10 (ратифицирован): строгий restore, никаких миграций/repair/
#     reset-fallback; OD-3: НЕ РЕШЁН — никакие конвенции подсчёта
#     (входной бар, начало счёта, граница max_bars, сессионные влияния)
#     этим форматом НЕ задаются и НЕ кодируются.
#
# ЧТО ЭТОТ МОДУЛЬ ДЕЛАЕТ (формат-only):
#   * BarProgressionAnchor — identity-привязка носителя к событию входа
#     в позицию (opened_event_anchor: event_id + sequence_number —
#     ПОРЯДОК события входа, E-77; НЕ бар-счётчик).
#   * BarProgressionCodec.build_initial — начальный документ TC-3 с
#     нулевой прогрессией и зафиксированным якорем.
#   * BarProgressionCodec.advance — ЕДИНСТВЕННЫЙ путь инкремента:
#     строго +1 за вызов, ТОЛЬКО event_type == BAR_CLOSED; отказ
#     типизирован для: не-барного события (S-18.4 — не-барные события
#     никогда не двигают прогрессию), дубликата event_id (FR-4: bar-
#     уровень двойного счёта; дедуп протокола E-12 — отдельный уровень),
#     не-монотонного sequence_number (stale/replayed бар), дефектных
#     типов аргументов. Возвращает НОВЫЙ StateDocument (иммутабельность
#     ATD-5; никакой мутации на месте).
#   * BarProgressionCodec.restore — строгий restore: StateDocumentCodec
#     (version gate -> block identity -> schema) + строгая payload-схема
#     носителя + identity-привязка к ожидаемому якорю. Любое отклонение —
#     типизированный отказ; частичное восстановление запрещено.
#   * BarProgressionState — замороженное read-only представление
#     восстановленной прогрессии (as_jsonable — provenance).
#
# ЧТО ЭТОТ МОДУЛЬ НЕ ДЕЛАЕТ (OD-3 unresolved — сохраняется):
#   * не решает, считается ли входной бар; не задаёт начало счёта;
#   * не задаёт границу/семантику max_bars_in_position;
#   * не задаёт сессионные конвенции (SESSION_* события ОТКЛОНЯЮТСЯ как
#     инкремент — влияние сессий на подсчёт остаётся у владельца);
#   * НЕ хранит wall-clock/длительности; payload торгово-нейтрален.
#
# НЕЗАВИСИМОСТЬ ОТ sequence_number (§6.8.2 — машинно проверяемая):
#   * progression_count инкрементируется РОВНО на 1 за принятый
#     qualifying BAR_CLOSED (advance); ни один API модуля не принимает
#     разностей/дельт sequence и не вычисляет счётчик из sequence_number;
#   * sequence_number хранится ТОЛЬКО как provenance последнего
#     инкремента (last_bar_sequence_number) и якоря входа — для порядка/
#     каузальности/дедупа, НЕ как бар-счётчик (запрет §6.8.2 не нарушен:
#     разность номеров НИГДЕ не вычисляется).
#
# ГРАНИЦЫ ИМПОРТА (§15.2/§15.4 — ЖЁСТКОЕ ТРЕБОВАНИЕ, как у state_document;
#   форма импортов — прецедент providers/ row C: абсолютные self-package):
#   stdlib, exit_contracts.errors, exit_contracts.state_document,
#   H.2 canonical/immutability.
#   strategy_runtime НЕ ИМПОРТИРУЕТСЯ: формат — чистая библиотека;
#   snapshot/restore идут через существующую механику H.3 без изменений.
#
# ЦЕЛОСТНОСТЬ: внутреннего хеша НЕТ (§6.3.4/§6.3.1 [PROPOSAL-REJECTED]) —
#   целостность storage/snapshot обеспечивает envelope-механика H.3
#   (tamper -> StateIntegrityError, E-C3/E-C4); формат добавляет
#   структурную строгость (версия, identity, схема payload, консистентность
#   нулевого состояния, монотонность provenance).

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Optional

from validators.immutability import deep_freeze, jsonable_copy

from exit_contracts.errors import (
    StateDocumentIdentityError,
    StateDocumentInvalidError,
    StateDocumentVersionError,
)
from exit_contracts.state_document import (
    StateDocument,
    StateDocumentCodec,
)

# Версия state-документа семейства носителя закрытой bar-прогрессии
# (TC-3 §6.3.2: только точная константа; старая И новая -> отказ).
BAR_PROGRESSION_STATE_SCHEMA_VERSION = "bar_progression_state_v1"

# Тип события, ЕДИНСТВЕННОГО двигающего прогрессию (контракт события
# H.3 §6; строковый литерал протокола — константа формата без импорта
# strategy_runtime; прецедент EVENT_TYPE_BAR_CLOSED провайдера Stage D).
EVENT_TYPE_BAR_CLOSED = "BAR_CLOSED"

# Ровно четыре ключа payload носителя (строгая схема; неизвестные и
# недостающие ключи отклоняются; никакой schema-tolerant merging).
_PAYLOAD_KEYS = frozenset({
    "progression_count", "last_bar_event_id", "last_bar_sequence_number",
    "opened_event_anchor",
})

# Ровно два ключа якоря события входа (E-77: порядок события входа).
_ANCHOR_KEYS = frozenset({"event_id", "sequence_number"})


def _fail_invalid(message: str) -> StateDocumentInvalidError:
    return StateDocumentInvalidError(f"BarProgression: {message}")


def _require_identifier(value: object, field_name: str) -> str:
    if isinstance(value, bool) or not isinstance(value, str):
        raise _fail_invalid(
            f"поле {field_name!r}: ожидается непустая строка; получено "
            f"{value!r} (тип {type(value).__name__})")
    if not value:
        raise _fail_invalid(f"поле {field_name!r}: пустая строка запрещена")
    return value


def _require_positive_int(value: object, field_name: str) -> int:
    """int >= 1; bool не принимается вместо int (True == 1 запрещён)."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise _fail_invalid(
            f"поле {field_name!r}: ожидается int >= 1 (bool не принимается "
            f"вместо int); получено {value!r}")
    return value


@dataclass(frozen=True)
class BarProgressionAnchor:
    """Якорь события входа в позицию (E-77: порядок события, НЕ бар-счёт).

    Identity-привязка носителя к позиции: restore с чужим якорем
    отвергается (продолжение носителя чужой позиции запрещено);
    конвенции подсчёта от якоря — OD-3 (здесь НЕ задаются).
    """

    event_id: str
    sequence_number: int

    def __post_init__(self) -> None:
        _require_identifier(self.event_id, "opened_event_anchor.event_id")
        _require_positive_int(self.sequence_number,
                              "opened_event_anchor.sequence_number")

    def as_jsonable(self) -> Mapping[str, Any]:
        return jsonable_copy({
            "event_id": self.event_id,
            "sequence_number": self.sequence_number,
        })


@dataclass(frozen=True)
class BarProgressionState:
    """Замороженное read-only представление восстановленной прогрессии.

    progression_count — счётчик qualifying закрытых баров, инкрементированный
    ТОЛЬКО методом advance (строго +1 за принятый BAR_CLOSED);
    last_bar_event_id/last_bar_sequence_number — provenance последнего
    инкремента (порядок/дедуп/каузальность), НЕ бар-счётчик (§6.8.2).
    """

    block_instance_id: str
    opened_event_anchor: BarProgressionAnchor
    progression_count: int
    last_bar_event_id: Optional[str]
    last_bar_sequence_number: Optional[int]

    def as_jsonable(self) -> Mapping[str, Any]:
        return jsonable_copy({
            "block_instance_id": self.block_instance_id,
            "opened_event_anchor": self.opened_event_anchor.as_jsonable(),
            "progression_count": self.progression_count,
            "last_bar_event_id": self.last_bar_event_id,
            "last_bar_sequence_number": self.last_bar_sequence_number,
        })


class BarProgressionCodec:
    """Формат FR-1 (вариант 3) поверх TC-3: strict build/advance/restore.

    Никаких миграций, repair, reset-fallback, удаления неизвестных полей,
    добавления отсутствующих, значений по умолчанию (ратифицированный
    OD-10; таблица поведения §6.3.3 применяется через StateDocumentCodec).
    """

    # --- сборка ------------------------------------------------------------------

    @staticmethod
    def build_initial(*, block_instance_id: str,
                      opened_event_anchor: Mapping[str, Any]) -> StateDocument:
        """Начальный документ носителя: progression_count == 0, инкрементов
        не было (last_* == None), якорь входа зафиксирован.

        opened_event_anchor — отображение {event_id, sequence_number}
        (ровно эти ключи; строгие типы). Документ создаётся через
        StateDocumentCodec.build (TC-3; scope instance-scoped).
        """
        anchor = BarProgressionCodec._build_anchor(opened_event_anchor)
        return StateDocumentCodec.build(
            state_schema_version=BAR_PROGRESSION_STATE_SCHEMA_VERSION,
            block_instance_id=block_instance_id,
            payload={
                "progression_count": 0,
                "last_bar_event_id": None,
                "last_bar_sequence_number": None,
                "opened_event_anchor": anchor.as_jsonable(),
            },
        )

    # --- единственный путь инкремента ---------------------------------------------

    @staticmethod
    def advance(document: StateDocument, *, event_id: str,
                sequence_number: int, event_type: str) -> StateDocument:
        """Инкремент прогрессии РОВНО на 1 — только принятым BAR_CLOSED.

        Отказы (типизированные, fail-closed, документ не изменяется):
          * документ не TC-3 StateDocument семейства носителя или его
            payload не проходит схему носителя -> StateDocumentInvalidError;
          * event_type != BAR_CLOSED (MARKET_DATA_UPDATE, SESSION_*,
            RESET_REQUESTED, неизвестный тип) -> StateDocumentInvalidError —
            не-барные события НИКОГДА не двигают прогрессию (§6.8.4);
          * дубликат: event_id совпадает с last_bar_event_id ->
            StateDocumentInvalidError (FR-4: двойной счёт на bar-уровне
            исключён; дедуп протокола E-12 — отдельный уровень защиты);
          * не-монотонный sequence_number (<= provenance последнего
            инкремента) -> StateDocumentInvalidError (stale/replayed бар);
          * дефектные аргументы (bool вместо int, пустой event_id,
            sequence < 1) -> StateDocumentInvalidError.

        Успех: НОВЫЙ StateDocument (старый остаётся нетронутым);
        progression_count + 1; last_bar_* — provenance инкремента.
        Разности sequence_number НИГДЕ не вычисляются (§6.8.2).
        """
        # 1) документ: семейство + схема payload (строго)
        if not isinstance(document, StateDocument):
            raise _fail_invalid(
                f"advance: ожидается StateDocument; получено "
                f"{type(document).__name__}")
        if document.state_schema_version != \
                BAR_PROGRESSION_STATE_SCHEMA_VERSION:
            raise StateDocumentVersionError(
                f"BarProgression: advance требует state_schema_version "
                f"{BAR_PROGRESSION_STATE_SCHEMA_VERSION!r}; получено "
                f"{document.state_schema_version!r} — строгая политика "
                f"OD-10 (никаких миграций)")
        payload = BarProgressionCodec._validate_payload(document.payload)
        anchor = BarProgressionCodec._build_anchor(
            payload["opened_event_anchor"])
        # 2) аргументы события: строгие типы (bool не int)
        event_id = _require_identifier(event_id, "event_id")
        sequence_number = _require_positive_int(sequence_number,
                                                "sequence_number")
        if isinstance(event_type, bool) or not isinstance(event_type, str):
            raise _fail_invalid(
                f"поле 'event_type': ожидается строковый тип события; "
                f"получено {event_type!r}")
        # 3) ТОЛЬКО BAR_CLOSED двигает прогрессию (§6.8.4)
        if event_type != EVENT_TYPE_BAR_CLOSED:
            raise _fail_invalid(
                f"event_type {event_type!r} не двигает закрытую bar-"
                f"прогрессию: инкремент допустим ТОЛЬКО принятым "
                f"qualifying {EVENT_TYPE_BAR_CLOSED} (§6.8.3 вариант 3, "
                f"§6.8.4); документ не изменён")
        # 4) FR-4: дубликат BAR_CLOSED не двигает прогрессию дважды
        last_event_id = payload["last_bar_event_id"]
        last_sequence = payload["last_bar_sequence_number"]
        if last_event_id is not None and event_id == last_event_id:
            raise _fail_invalid(
                f"дубликат инкремента: event_id {event_id!r} уже "
                f"двигал прогрессию (last_bar_event_id) — двойной счёт "
                f"запрещён (FR-4, §6.8.4); документ не изменён")
        # 5) монотонность provenance: stale/replayed бар отвергается
        if last_sequence is not None and sequence_number <= last_sequence:
            raise _fail_invalid(
                f"не-монотонный инкремент: sequence_number "
                f"{sequence_number!r} <= last_bar_sequence_number "
                f"{last_sequence!r} (stale/replayed BAR_CLOSED) — "
                f"отказ; документ не изменён")
        # 6) новый иммутабельный документ (строго +1; якорь неизменен)
        return StateDocumentCodec.build(
            state_schema_version=BAR_PROGRESSION_STATE_SCHEMA_VERSION,
            block_instance_id=document.block_instance_id,
            payload={
                "progression_count": payload["progression_count"] + 1,
                "last_bar_event_id": event_id,
                "last_bar_sequence_number": sequence_number,
                "opened_event_anchor": anchor.as_jsonable(),
            },
        )

    # --- storage / strict restore -----------------------------------------------

    @staticmethod
    def persist(document: StateDocument) -> Mapping[str, Any]:
        """Строгая персистенция носителя для RuntimeState.blocks (H.3):
        deep-frozen JSON-safe форма документа; без преобразований.
        """
        if not isinstance(document, StateDocument):
            raise _fail_invalid(
                f"persist: ожидается StateDocument; получено "
                f"{type(document).__name__}")
        if document.state_schema_version != \
                BAR_PROGRESSION_STATE_SCHEMA_VERSION:
            raise StateDocumentVersionError(
                f"BarProgression: persist требует state_schema_version "
                f"{BAR_PROGRESSION_STATE_SCHEMA_VERSION!r}; получено "
                f"{document.state_schema_version!r} (OD-10 strict)")
        BarProgressionCodec._validate_payload(document.payload)
        return StateDocumentCodec.persist(document)

    @staticmethod
    def restore(raw: Mapping[str, Any], *,
                expected_block_instance_id: str,
                expected_opened_event_anchor: Mapping[str, Any]) \
            -> BarProgressionState:
        """Строгий restore носителя из storage/snapshot (fail-closed).

        Порядок: (1) TC-3 version gate + block identity + schema
        (StateDocumentCodec.load; OD-10); (2) строгая payload-схема
        носителя (ровно 4 ключа, строгие типы, консистентность нулевого
        состояния); (3) identity-привязка к ожидаемому якорю входа —
        несовпадение -> StateDocumentIdentityError (продолжение носителя
        чужой позиции запрещено; новая позиция -> build_initial).
        Частичное восстановление запрещено; reset-fallback невозможен.
        """
        expected_block_instance_id = _require_identifier(
            expected_block_instance_id, "expected_block_instance_id")
        expected_anchor = BarProgressionCodec._build_anchor(
            expected_opened_event_anchor)
        document = StateDocumentCodec.load(
            raw,
            expected_schema_version=BAR_PROGRESSION_STATE_SCHEMA_VERSION,
            expected_block_instance_id=expected_block_instance_id)
        payload = BarProgressionCodec._validate_payload(document.payload)
        payload_anchor = BarProgressionCodec._build_anchor(
            payload["opened_event_anchor"])
        if payload_anchor != expected_anchor:
            raise StateDocumentIdentityError(
                f"BarProgression: identity-привязка якоря нарушена: "
                f"носитель привязан к "
                f"{payload_anchor.as_jsonable()!r}, восстановление "
                f"требует {expected_anchor.as_jsonable()!r} — отказ "
                f"fail-closed (новая позиция -> build_initial, никакой "
                f"автопривязки)")
        return BarProgressionState(
            block_instance_id=document.block_instance_id,
            opened_event_anchor=payload_anchor,
            progression_count=payload["progression_count"],
            last_bar_event_id=payload["last_bar_event_id"],
            last_bar_sequence_number=payload["last_bar_sequence_number"],
        )

    # --- строгая payload-схема носителя -------------------------------------------

    @staticmethod
    def _build_anchor(raw: Any) -> BarProgressionAnchor:
        if not isinstance(raw, Mapping):
            raise _fail_invalid(
                f"opened_event_anchor: ожидается отображение "
                f"{{event_id, sequence_number}}; получено "
                f"{type(raw).__name__}")
        unknown = sorted(set(raw.keys()) - _ANCHOR_KEYS)
        if unknown:
            raise _fail_invalid(
                f"opened_event_anchor: неизвестные ключи (fail-closed): "
                f"{unknown}")
        missing = sorted(_ANCHOR_KEYS - set(raw.keys()))
        if missing:
            raise _fail_invalid(
                f"opened_event_anchor: отсутствуют обязательные ключи: "
                f"{missing}")
        return BarProgressionAnchor(
            event_id=_require_identifier(raw["event_id"],
                                         "opened_event_anchor.event_id"),
            sequence_number=_require_positive_int(
                raw["sequence_number"],
                "opened_event_anchor.sequence_number"),
        )

    @staticmethod
    def _validate_payload(raw: Any) -> Mapping[str, Any]:
        """Строгая схема payload носителя (после TC-3 шагов 1-2):
        ровно 4 ключа; строгие типы (bool не int); консистентность
        нулевого состояния; отказ — StateDocumentInvalidError.
        """
        if not isinstance(raw, Mapping):
            raise _fail_invalid(
                f"payload: ожидается отображение носителя; получено "
                f"{type(raw).__name__}")
        unknown = sorted(set(raw.keys()) - _PAYLOAD_KEYS)
        if unknown:
            raise _fail_invalid(
                f"payload: неизвестные ключи носителя (fail-closed, "
                f"никакого discard-and-continue): {unknown}")
        missing = sorted(_PAYLOAD_KEYS - set(raw.keys()))
        if missing:
            raise _fail_invalid(
                f"payload: отсутствуют обязательные ключи носителя: "
                f"{missing} (частичное восстановление запрещено)")
        count = raw["progression_count"]
        if isinstance(count, bool) or not isinstance(count, int) or \
                count < 0:
            raise _fail_invalid(
                f"поле 'progression_count': ожидается int >= 0 (bool не "
                f"принимается вместо int); получено {count!r}")
        last_id = raw["last_bar_event_id"]
        last_sequence = raw["last_bar_sequence_number"]
        zero_state = count == 0
        has_last = last_id is not None or last_sequence is not None
        if zero_state and has_last:
            raise _fail_invalid(
                "консистентность нарушена: progression_count == 0, но "
                "last_bar_* присутствует (инкремент без счётчика)")
        if not zero_state:
            if last_id is None or last_sequence is None:
                raise _fail_invalid(
                    "консистентность нарушена: progression_count > 0, но "
                    "last_bar_event_id/last_bar_sequence_number "
                    "отсутствуют (счётчик без provenance инкремента)")
            _require_identifier(last_id, "last_bar_event_id")
            _require_positive_int(last_sequence,
                                  "last_bar_sequence_number")
        else:
            if last_id is not None:
                raise _fail_invalid(
                    f"поле 'last_bar_event_id': допустимо только None при "
                    f"progression_count == 0; получено {last_id!r}")
            if last_sequence is not None:
                raise _fail_invalid(
                    f"поле 'last_bar_sequence_number': допустимо только "
                    f"None при progression_count == 0; получено "
                    f"{last_sequence!r}")
        BarProgressionCodec._build_anchor(raw["opened_event_anchor"])
        return deep_freeze(jsonable_copy(dict(raw)))
