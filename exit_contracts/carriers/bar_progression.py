# exit_contracts/carriers/bar_progression.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE E — CORRECTION 01.
#
# ПРИМЕЧАНИЕ О ПУТИ (не изменено Correction 01): row E спецификации §16.2
#   предлагает корневой путь exit_contracts/bar_progression.py. Фактический
#   путь — подпакет carriers/: Stage B protected-тест
#   test_import_surface_no_stray_package_files пинит корень пакета ровно
#   восемью модулями, и корневой файл потребовал бы изменения protected
#   Stage B файла ВНЕ Stage E allowlist. Подпакет — прецедент providers/
#   (row C); поверхностный пин Stage B остаётся нетронутым и зелёным.
#
# FR-1 — носитель закрытой bar-прогрессии: ФОРМАТ (вариант 3 — stateful
# счётчик, обновляемый ТОЛЬКО caller-certified принятыми qualifying
# BAR_CLOSED).
#
# НОРМАТИВНАЯ ОСНОВА:
#   * HE-P15 §6.8.1 (четыре понятия; закрытая bar-прогрессия — отдельная
#     логическая последовательность), §6.8.2 (НОРМАТИВНЫЙ ЗАПРЕТ: общая
#     runtime sequence_number НЕ интерпретируется как счётчик закрытых
#     баров — нигде, ни разностью, ни индексом), §6.8.3 (вариант 3:
#     stateful счётчик в состоянии блока), §6.8.4 (FUTURE CONTRACT
#     REQUIREMENTS: не-барные события не двигают прогрессию; только
#     принятый qualifying BAR_CLOSED двигает прогрессию; дубликат не
#     двигает дважды; replay даёт идентичную прогрессию; recovery
#     восстанавливает ту же прогрессию).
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
# ЧТО ИСПРАВЛЯЕТ CORRECTION 01 (дефекты поставки Task E-01):
#   A. ПОЛНАЯ identity-привязка носителя. Раньше носитель был привязан
#      только к block_instance_id + якорю события входа. Теперь payload
#      несёт carrier_identity {runtime_instance_id, execution_run_id,
#      instrument_id, stream_epoch}: restore требует ТОЧНОГО совпадения
#      всех identity-полей (продолжение состояния другого runtime,
#      execution run, инструмента или эпохи — типизированный отказ);
#      advance требует точного совпадения identity события с identity
#      носителя. bool не принимается вместо int; отсутствующее/лишнее
#      поле — отказ; никакой подстановки значений по умолчанию.
#      TC-3 внешняя четырёхполевая схема StateDocument НЕ изменена:
#      identity-расширение живёт в строго валидируемом payload носителя.
#   B. CALLER CERTIFICATION. Старый API advance(document, *, event_id,
#      sequence_number, event_type) принимал произвольные аргументы:
#      передача строки "BAR_CLOSED" не доказывала, что событие реально
#      принято вызывающим historical/runtime слоем. Теперь advance
#      принимает ТОЛЬКО иммутабельный объект CertifiedAcceptedEvent
#      (event_id, event_type, sequence_number, runtime_instance_id,
#      execution_run_id, instrument_id, stream_epoch, acceptance_status),
#      который доверенный вызывающий слой обязан построить ТОЛЬКО после
#      фактического принятия события. Carrier проверяет структуру,
#      точные типы, полный identity-набор, статус принятия и event_type.
#      Инкремент возможен ТОЛЬКО при: acceptance_status ==
#      CALLER_ACCEPTANCE_STATUS_ACCEPTED; полном identity-совпадении с
#      носителем; event_type == BAR_CLOSED; корректном каузальном
#      порядке sequence (см. idempotency-семантику).
#
#      ГРАНИЦА ДОВЕРИЯ (честная формулировка): CertifiedAcceptedEvent —
#      это КОНТРАКТ ДОВЕРИЯ между слоями, а НЕ криптографическое
#      доказательство факта принятия события. Обычный Python-объект
#      технически может быть построен любым кодом; carrier проверяет
#      структуру, типы, identity и certification-контракт, но НЕ может
#      доказать, что доверенный слой действительно принял событие.
#      Ответственность за создание объекта ТОЛЬКО после реального
#      принятия события лежит на доверенном вызывающем слое (historical
#      event driver / runtime). Этой границей носитель НЕ становится
#      HistoricalEventDriver: carrier не читает historical dataset, не
#      подключается к брокеру, не устанавливает сам факт доставки
#      события и не валидирует provenance DeliveryReport.
#   C. ИДЕМПОТЕНТНОСТЬ (FR-4 уточнена). Точный повтор последнего
#      применённого события (тот же event_id + тот же sequence_number +
#      полная identity + acceptance_status accepted + event_type ==
#      BAR_CLOSED) — идемпотентный NO-OP: возвращается ТОТ ЖЕ
#      логический документ, progression_count НЕ увеличивается.
#      Конфликтующий повтор (тот же event_id, но другой sequence или
#      другая identity) — типизированный отказ. Повтор более старого
#      события (не последнего применённого) — типизированный отказ
#      (каузальный порядок: sequence старого события < последнего
#      provenance). Out-of-order событие — отказ. Sequence gaps
#      разрешены; разность sequence НИГДЕ не вычисляется.
#   D. СЧЁТЧИК (без изменений по существу, закреплено тестами):
#      progression_count стартует с нуля, увеличивается строго на 1 за
#      каждый валидный caller-certified qualifying BAR_CLOSED, никогда
#      не вычисляется из разности sequence, сохраняется и
#      восстанавливается без пересчёта (HE-P15 §6.8.2).
#   E. STREAM EPOCH. Носитель хранит stream_epoch в carrier_identity.
#      Несовпадение эпохи при advance (identity события) или restore
#      (expected_stream_epoch) — типизированный отказ. Никакого
#      автоматического сброса или переноса состояния между эпохами.
#      Явный reset — отдельный акт публичной инфраструктуры H.3
#      (with_reset, epoch+1) и НИКОГДА не является скрытым поведением
#      самого carrier (носитель не содержит reset-пути).
#
# ВЕРСИЯ ФОРМАТА: bar_progression_state_v2 (Correction 01). Формат v1
#   (поставка Task E-01) НЕ совместим по payload-схеме; по OD-10 любая
#   другая версия (старая И новая) — типизированный отказ БЕЗ миграции.
#
# НЕЗАВИСИМОСТЬ ОТ sequence_number (§6.8.2 — машинно проверяемая):
#   * progression_count инкрементируется РОВНО на 1 за новый принятый
#     qualifying BAR_CLOSED (advance); ни один API модуля не принимает
#     разностей/дельт sequence и не вычисляет счётчик из sequence_number;
#   * sequence_number хранится ТОЛЬКО как provenance последнего
#     инкремента (last_bar_sequence_number), якоря входа и в составе
#     события — для порядка/каузальности/дедупа, НЕ как бар-счётчик.
#
# ГРАНИЦЫ ИМПОРТА (§15.2/§15.4 — ЖЁСТКОЕ ТРЕБОВАНИЕ):
#   stdlib, exit_contracts.errors, exit_contracts.state_document,
#   H.2 canonical/immutability. Запрещены (AST-тест): strategy_runtime,
#   historical_engine, exit_glue, VPM/decision_engine, virtual_*,
#   audit_ledger, execution_audit_glue, брокер/сетевые модули,
#   clock/random.
#
# ЦЕЛОСТНОСТЬ: внутреннего хеша НЕТ (§6.3.4/§6.3.1 [PROPOSAL-REJECTED]) —
#   целостность storage/snapshot обеспечивает envelope-механика H.3
#   (tamper -> StateIntegrityError, E-C3/E-C4); формат добавляет
#   структурную строгость (версия, identity, схема payload,
#   консистентность нулевого состояния, каузальный порядок provenance).

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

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
# Correction 01: v2 — полная identity-привязка + caller certification.
BAR_PROGRESSION_STATE_SCHEMA_VERSION = "bar_progression_state_v2"

# Тип события, ЕДИНСТВЕННОГО двигающего прогрессию (контракт события
# H.3 §6; строковый литерал протокола — константа формата без импорта
# strategy_runtime; прецедент EVENT_TYPE_BAR_CLOSED провайдера Stage D).
EVENT_TYPE_BAR_CLOSED = "BAR_CLOSED"

# Единственный допустимый статус caller certification (см. §B заголовка:
# контракт доверия между слоями, НЕ криптографическое доказательство).
CALLER_ACCEPTANCE_STATUS_ACCEPTED = "accepted"

# Ровно пять ключей payload носителя (строгая схема; неизвестные и
# недостающие ключи отклоняются; никакой schema-tolerant merging).
_PAYLOAD_KEYS = frozenset({
    "carrier_identity", "progression_count", "last_bar_event_id",
    "last_bar_sequence_number", "opened_event_anchor",
})

# Ровно четыре ключа identity-блока носителя (Correction 01 §A).
_IDENTITY_KEYS = frozenset({
    "runtime_instance_id", "execution_run_id", "instrument_id",
    "stream_epoch",
})

# Ровно два ключа якоря события входа (E-77: порядок события входа).
_ANCHOR_KEYS = frozenset({"event_id", "sequence_number"})


def _fail_invalid(message: str) -> StateDocumentInvalidError:
    return StateDocumentInvalidError(f"BarProgression: {message}")


def _fail_identity(message: str) -> StateDocumentIdentityError:
    return StateDocumentIdentityError(f"BarProgression: {message}")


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
class CertifiedAcceptedEvent:
    """Иммутабельное caller-certified представление ПРИНЯТОГО события.

    Строится ДОВЕРЕННЫМ вызывающим слоем (historical event driver /
    runtime) ТОЛЬКО после фактического принятия события и подтверждения
    его квалификации. Carrier проверяет структуру, точные типы, полный
    identity-набор, acceptance_status и event_type.

    ЧЕСТНАЯ ГРАНИЦА ДОВЕРИЯ: это контракт доверия между слоями, а НЕ
    криптографическое доказательство принятия события. Техническая
    конструкция объекта не доказывает факт принятия — ответственность
    за корректность certification лежит на доверенном слое.

    Поля:
      event_id            — идентификатор события (непустая строка);
      event_type          — строковый тип события (carrier инкрементирует
                            ТОЛЬКО "BAR_CLOSED"; другие типы — отказ);
      sequence_number     — каузальный порядок события в runtime-потоке
                            (int >= 1; НЕ бар-счётчик, §6.8.2);
      runtime_instance_id — identity runtime-инстанса;
      execution_run_id    — identity execution run;
      instrument_id       — identity инструмента;
      stream_epoch        — эпоха потока (int >= 1);
      acceptance_status   — явный статус принятия вызывающим слоем;
                            единственное допустимое carrier значение —
                            CALLER_ACCEPTANCE_STATUS_ACCEPTED ("accepted");
                            поле ОБЯЗАТЕЛЬНОЕ (без значения по умолчанию:
                            certification не может быть подставлена
                            молча).
    """

    event_id: str
    event_type: str
    sequence_number: int
    runtime_instance_id: str
    execution_run_id: str
    instrument_id: str
    stream_epoch: int
    acceptance_status: str

    def __post_init__(self) -> None:
        # Строгие типы; bool не принимается вместо int; пустые строки
        # запрещены. Значения по умолчанию отсутствуют BY DESIGN.
        _require_identifier(self.event_id, "event_id")
        _require_identifier(self.event_type, "event_type")
        _require_positive_int(self.sequence_number, "sequence_number")
        _require_identifier(self.runtime_instance_id,
                            "runtime_instance_id")
        _require_identifier(self.execution_run_id, "execution_run_id")
        _require_identifier(self.instrument_id, "instrument_id")
        _require_positive_int(self.stream_epoch, "stream_epoch")
        _require_identifier(self.acceptance_status, "acceptance_status")

    def as_jsonable(self) -> Mapping[str, Any]:
        return jsonable_copy({
            "event_id": self.event_id,
            "event_type": self.event_type,
            "sequence_number": self.sequence_number,
            "runtime_instance_id": self.runtime_instance_id,
            "execution_run_id": self.execution_run_id,
            "instrument_id": self.instrument_id,
            "stream_epoch": self.stream_epoch,
            "acceptance_status": self.acceptance_status,
        })


@dataclass(frozen=True)
class BarProgressionIdentity:
    """Иммутабельная полная identity-привязка носителя (Correction 01 §A).

    Ровно четыре поля: runtime_instance_id, execution_run_id,
    instrument_id, stream_epoch (int >= 1, bool запрещён). Сравнение
    носителя, событий и ожиданий restore — ТОЛЬКО точное совпадение
    каждого поля; частичная identity запрещена схемой.
    """

    runtime_instance_id: str
    execution_run_id: str
    instrument_id: str
    stream_epoch: int

    def __post_init__(self) -> None:
        _require_identifier(self.runtime_instance_id,
                            "carrier_identity.runtime_instance_id")
        _require_identifier(self.execution_run_id,
                            "carrier_identity.execution_run_id")
        _require_identifier(self.instrument_id,
                            "carrier_identity.instrument_id")
        _require_positive_int(self.stream_epoch,
                              "carrier_identity.stream_epoch")

    def as_jsonable(self) -> Mapping[str, Any]:
        return jsonable_copy({
            "runtime_instance_id": self.runtime_instance_id,
            "execution_run_id": self.execution_run_id,
            "instrument_id": self.instrument_id,
            "stream_epoch": self.stream_epoch,
        })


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
    ТОЛЬКО методом advance (строго +1 за новый caller-certified
    BAR_CLOSED); last_bar_event_id/last_bar_sequence_number — provenance
    последнего инкремента (порядок/дедуп/каузальность), НЕ бар-счётчик
    (§6.8.2). Полная identity-привязка (Correction 01 §A): block
    instance + runtime instance + execution run + instrument + stream
    epoch + якорь события входа.
    """

    block_instance_id: str
    runtime_instance_id: str
    execution_run_id: str
    instrument_id: str
    stream_epoch: int
    opened_event_anchor: BarProgressionAnchor
    progression_count: int
    last_bar_event_id: "str | None"
    last_bar_sequence_number: "int | None"

    def as_jsonable(self) -> Mapping[str, Any]:
        return jsonable_copy({
            "block_instance_id": self.block_instance_id,
            "runtime_instance_id": self.runtime_instance_id,
            "execution_run_id": self.execution_run_id,
            "instrument_id": self.instrument_id,
            "stream_epoch": self.stream_epoch,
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
    Reset — отдельный явный акт публичной инфраструктуры H.3 (with_reset,
    epoch+1); carrier не содержит никакого reset-пути.
    """

    # --- сборка ------------------------------------------------------------------

    @staticmethod
    def build_initial(*, block_instance_id: str,
                      runtime_instance_id: str, execution_run_id: str,
                      instrument_id: str, stream_epoch: int,
                      opened_event_anchor: Mapping[str, Any]) -> StateDocument:
        """Начальный документ носителя: progression_count == 0, инкрементов
        не было (last_* == None), ПОЛНАЯ identity-привязка зафиксирована
        (block instance + runtime instance + execution run + instrument +
        stream epoch) и якорь входа зафиксирован.

        opened_event_anchor — отображение {event_id, sequence_number}
        (ровно эти ключи; строгие типы). Все identity-аргументы
        обязательны (значения по умолчанию отсутствуют BY DESIGN).
        Документ создаётся через StateDocumentCodec.build (TC-3;
        scope instance-scoped).
        """
        identity = BarProgressionCodec._build_identity({
            "runtime_instance_id": runtime_instance_id,
            "execution_run_id": execution_run_id,
            "instrument_id": instrument_id,
            "stream_epoch": stream_epoch,
        })
        anchor = BarProgressionCodec._build_anchor(opened_event_anchor)
        return StateDocumentCodec.build(
            state_schema_version=BAR_PROGRESSION_STATE_SCHEMA_VERSION,
            block_instance_id=block_instance_id,
            payload={
                "carrier_identity": identity.as_jsonable(),
                "progression_count": 0,
                "last_bar_event_id": None,
                "last_bar_sequence_number": None,
                "opened_event_anchor": anchor.as_jsonable(),
            },
        )

    # --- единственный путь инкремента ---------------------------------------------

    @staticmethod
    def advance(document: StateDocument, *,
                event: CertifiedAcceptedEvent) -> StateDocument:
        """Инкремент прогрессии РОВНО на 1 — ТОЛЬКО новым
        caller-certified принятым qualifying BAR_CLOSED с ПОЛНЫМ
        identity-совпадением с носителем. Идемпотентность: точный повтор
        последнего применённого события — NO-OP.

        Отказы (типизированные, fail-closed, документ не изменяется):
          * документ не TC-3 StateDocument семейства носителя или его
            payload не проходит схему носителя -> StateDocumentInvalidError;
          * event не CertifiedAcceptedEvent (в т.ч. dict/None/произвольный
            набор полей) -> StateDocumentInvalidError — malformed
            certification, никакой duck-typing;
          * acceptance_status != CALLER_ACCEPTANCE_STATUS_ACCEPTED
            (rejected/pending/произвольный) -> StateDocumentInvalidError
            (не-принятое событие никогда не двигает прогрессию);
          * event.event_type != BAR_CLOSED (MARKET_DATA_UPDATE, SESSION_*,
            RESET_REQUESTED, неизвестный тип) -> StateDocumentInvalidError —
            не-барные события НИКОГДА не двигают прогрессию (§6.8.4);
          * identity события (runtime_instance_id / execution_run_id /
            instrument_id / stream_epoch) не совпадает ТОЧНО с
            carrier_identity носителя -> StateDocumentIdentityError
            (чужой runtime / execution run / инструмент / эпоха);
          * конфликтующий повтор: event_id совпадает с last_bar_event_id,
            но sequence_number другой -> StateDocumentInvalidError;
          * повтор более старого события / out-of-order:
            event.event_id != last_bar_event_id при sequence_number <=
            last_bar_sequence_number -> StateDocumentInvalidError
            (stale/replayed бар; старый дубликат не является последним
            применённым событием).

        Идемпотентный NO-OP: event_id == last_bar_event_id AND
        sequence_number == last_bar_sequence_number AND identity совпала
        (проверено выше) AND acceptance_status accepted AND
        event_type == BAR_CLOSED -> возвращается ТОТ ЖЕ документ,
        progression_count НЕ увеличивается (FR-4: точный повтор не
        двигает счётчик дважды).

        Успех (новое событие): НОВЫЙ StateDocument (старый остаётся
        нетронутым); progression_count + 1; last_bar_* — provenance
        инкремента. Sequence gaps разрешены; разности sequence_number
        НИГДЕ не вычисляются (§6.8.2).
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
        carrier_identity = BarProgressionCodec._build_identity(
            payload["carrier_identity"])
        anchor = BarProgressionCodec._build_anchor(
            payload["opened_event_anchor"])
        # 2) caller certification: строго типизированный иммутабельный
        #    объект (никакого duck-typing; dict с теми же ключами — отказ)
        if not isinstance(event, CertifiedAcceptedEvent):
            raise _fail_invalid(
                f"advance: ожидается CertifiedAcceptedEvent (caller "
                f"certification); получено {type(event).__name__} — "
                f"произвольные event-поля запрещены (Correction 01 §B)")
        # 3) статус принятия: единственный допустимый — accepted
        if event.acceptance_status != CALLER_ACCEPTANCE_STATUS_ACCEPTED:
            raise _fail_invalid(
                f"caller certification не принята: acceptance_status "
                f"{event.acceptance_status!r} != "
                f"{CALLER_ACCEPTANCE_STATUS_ACCEPTED!r} — инкремент "
                f"допустим ТОЛЬКО событием, принятым доверенным "
                f"вызывающим слоем; документ не изменён")
        # 4) ТОЛЬКО BAR_CLOSED двигает прогрессию (§6.8.4)
        if event.event_type != EVENT_TYPE_BAR_CLOSED:
            raise _fail_invalid(
                f"event_type {event.event_type!r} не двигает закрытую "
                f"bar-прогрессию: инкремент допустим ТОЛЬКО принятым "
                f"qualifying {EVENT_TYPE_BAR_CLOSED} (§6.8.3 вариант 3, "
                f"§6.8.4); документ не изменён")
        # 5) ПОЛНАЯ identity-привязка события к носителю (Correction 01 §A)
        if event.runtime_instance_id != carrier_identity.runtime_instance_id:
            raise _fail_identity(
                f"identity-привязка нарушена: runtime_instance_id события "
                f"{event.runtime_instance_id!r} != носителя "
                f"{carrier_identity.runtime_instance_id!r} — отказ "
                f"fail-closed; документ не изменён")
        if event.execution_run_id != carrier_identity.execution_run_id:
            raise _fail_identity(
                f"identity-привязка нарушена: execution_run_id события "
                f"{event.execution_run_id!r} != носителя "
                f"{carrier_identity.execution_run_id!r} — отказ "
                f"fail-closed; документ не изменён")
        if event.instrument_id != carrier_identity.instrument_id:
            raise _fail_identity(
                f"identity-привязка нарушена: instrument_id события "
                f"{event.instrument_id!r} != носителя "
                f"{carrier_identity.instrument_id!r} — отказ fail-closed; "
                f"документ не изменён")
        if event.stream_epoch != carrier_identity.stream_epoch:
            raise _fail_identity(
                f"identity-привязка нарушена: stream_epoch события "
                f"{event.stream_epoch!r} != носителя "
                f"{carrier_identity.stream_epoch!r} — перенос состояния "
                f"между эпохами запрещён (Correction 01 §E); документ "
                f"не изменён")
        # 6) idempotency / каузальный порядок provenance (Correction 01 §C)
        last_event_id = payload["last_bar_event_id"]
        last_sequence = payload["last_bar_sequence_number"]
        if last_event_id is not None and event.event_id == last_event_id:
            if event.sequence_number == last_sequence:
                # ТОЧНЫЙ повтор последнего применённого события:
                # идемпотентный NO-OP (FR-4). Identity события уже
                # совпала с носителем (шаг 5); тип и статус проверены
                # (шаги 3-4). Возвращается ТОТ ЖЕ логический документ;
                # progression_count НЕ увеличивается.
                return document
            raise _fail_invalid(
                f"конфликтующий повтор: event_id {event.event_id!r} уже "
                f"двигал прогрессию с sequence_number "
                f"{last_sequence!r}, повтор передаёт sequence_number "
                f"{event.sequence_number!r} — один event_id не может "
                f"иметь два sequence (FR-4, Correction 01 §C); документ "
                f"не изменён")
        if last_sequence is not None and \
                event.sequence_number <= last_sequence:
            raise _fail_invalid(
                f"out-of-order / старый дубликат: sequence_number "
                f"{event.sequence_number!r} <= last_bar_sequence_number "
                f"{last_sequence!r} при другом event_id "
                f"(stale/replayed BAR_CLOSED, повтор более старого "
                f"события) — отказ; документ не изменён")
        # 7) новый иммутабельный документ (строго +1; identity и якорь
        #    неизменны)
        return StateDocumentCodec.build(
            state_schema_version=BAR_PROGRESSION_STATE_SCHEMA_VERSION,
            block_instance_id=document.block_instance_id,
            payload={
                "carrier_identity": carrier_identity.as_jsonable(),
                "progression_count": payload["progression_count"] + 1,
                "last_bar_event_id": event.event_id,
                "last_bar_sequence_number": event.sequence_number,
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
                expected_runtime_instance_id: str,
                expected_execution_run_id: str,
                expected_instrument_id: str,
                expected_stream_epoch: int,
                expected_opened_event_anchor: Mapping[str, Any]) \
            -> BarProgressionState:
        """Строгий restore носителя из storage/snapshot (fail-closed).

        Порядок: (1) TC-3 version gate + block identity + schema
        (StateDocumentCodec.load; OD-10); (2) строгая payload-схема
        носителя (ровно 5 ключей, строгие типы, консистентность
        нулевого состояния, строгая схема identity-блока и якоря);
        (3) ПОЛНАЯ identity-привязка (Correction 01 §A/§E):
        expected_runtime_instance_id / expected_execution_run_id /
        expected_instrument_id / expected_stream_epoch /
        expected_opened_event_anchor обязаны ТОЧНО совпасть с
        carrier_identity / якорем носителя — несовпадение ЛЮБОГО поля ->
        StateDocumentIdentityError (продолжение состояния другого
        runtime, execution run, инструмента или эпохи запрещено;
        новая позиция -> build_initial). Все expected_* аргументы
        обязательны (значения по умолчанию отсутствуют BY DESIGN).
        Частичное восстановление запрещено; reset-fallback невозможен.
        """
        expected_block_instance_id = _require_identifier(
            expected_block_instance_id, "expected_block_instance_id")
        expected_runtime_instance_id = _require_identifier(
            expected_runtime_instance_id, "expected_runtime_instance_id")
        expected_execution_run_id = _require_identifier(
            expected_execution_run_id, "expected_execution_run_id")
        expected_instrument_id = _require_identifier(
            expected_instrument_id, "expected_instrument_id")
        expected_stream_epoch = _require_positive_int(
            expected_stream_epoch, "expected_stream_epoch")
        expected_anchor = BarProgressionCodec._build_anchor(
            expected_opened_event_anchor)
        document = StateDocumentCodec.load(
            raw,
            expected_schema_version=BAR_PROGRESSION_STATE_SCHEMA_VERSION,
            expected_block_instance_id=expected_block_instance_id)
        payload = BarProgressionCodec._validate_payload(document.payload)
        carrier_identity = BarProgressionCodec._build_identity(
            payload["carrier_identity"])
        payload_anchor = BarProgressionCodec._build_anchor(
            payload["opened_event_anchor"])
        # Полная identity-привязка (Correction 01 §A/§E): каждое поле —
        # точное совпадение; любое несовпадение — typed refusal.
        if carrier_identity.runtime_instance_id != \
                expected_runtime_instance_id:
            raise _fail_identity(
                f"identity-привязка нарушена: носитель принадлежит "
                f"runtime_instance_id="
                f"{carrier_identity.runtime_instance_id!r}, восстановление "
                f"требует {expected_runtime_instance_id!r} — отказ "
                f"fail-closed")
        if carrier_identity.execution_run_id != expected_execution_run_id:
            raise _fail_identity(
                f"identity-привязка нарушена: носитель принадлежит "
                f"execution_run_id={carrier_identity.execution_run_id!r}, "
                f"восстановление требует {expected_execution_run_id!r} — "
                f"отказ fail-closed")
        if carrier_identity.instrument_id != expected_instrument_id:
            raise _fail_identity(
                f"identity-привязка нарушена: носитель принадлежит "
                f"instrument_id={carrier_identity.instrument_id!r}, "
                f"восстановление требует {expected_instrument_id!r} — "
                f"отказ fail-closed")
        if carrier_identity.stream_epoch != expected_stream_epoch:
            raise _fail_identity(
                f"identity-привязка нарушена: носитель принадлежит "
                f"stream_epoch={carrier_identity.stream_epoch!r}, "
                f"восстановление требует {expected_stream_epoch!r} — "
                f"перенос состояния между эпохами запрещён (Correction 01 "
                f"§E); отказ fail-closed")
        if payload_anchor != expected_anchor:
            raise _fail_identity(
                f"identity-привязка якоря нарушена: носитель привязан к "
                f"{payload_anchor.as_jsonable()!r}, восстановление "
                f"требует {expected_anchor.as_jsonable()!r} — отказ "
                f"fail-closed (новая позиция -> build_initial, никакой "
                f"автопривязки)")
        return BarProgressionState(
            block_instance_id=document.block_instance_id,
            runtime_instance_id=carrier_identity.runtime_instance_id,
            execution_run_id=carrier_identity.execution_run_id,
            instrument_id=carrier_identity.instrument_id,
            stream_epoch=carrier_identity.stream_epoch,
            opened_event_anchor=payload_anchor,
            progression_count=payload["progression_count"],
            last_bar_event_id=payload["last_bar_event_id"],
            last_bar_sequence_number=payload["last_bar_sequence_number"],
        )

    # --- строгие суб-схемы payload носителя --------------------------------------

    @staticmethod
    def _build_identity(raw: Any) -> BarProgressionIdentity:
        """Строгая схема identity-блока (Correction 01 §A): ровно 4 ключа;
        строгие типы (bool не int; пустые строки запрещены)."""
        if not isinstance(raw, Mapping):
            raise _fail_invalid(
                f"carrier_identity: ожидается отображение "
                f"{{runtime_instance_id, execution_run_id, instrument_id, "
                f"stream_epoch}}; получено {type(raw).__name__}")
        unknown = sorted(set(raw.keys()) - _IDENTITY_KEYS)
        if unknown:
            raise _fail_invalid(
                f"carrier_identity: неизвестные ключи (fail-closed): "
                f"{unknown}")
        missing = sorted(_IDENTITY_KEYS - set(raw.keys()))
        if missing:
            raise _fail_invalid(
                f"carrier_identity: отсутствуют обязательные ключи: "
                f"{missing} (частичная identity запрещена)")
        return BarProgressionIdentity(
            runtime_instance_id=_require_identifier(
                raw["runtime_instance_id"],
                "carrier_identity.runtime_instance_id"),
            execution_run_id=_require_identifier(
                raw["execution_run_id"],
                "carrier_identity.execution_run_id"),
            instrument_id=_require_identifier(
                raw["instrument_id"], "carrier_identity.instrument_id"),
            stream_epoch=_require_positive_int(
                raw["stream_epoch"], "carrier_identity.stream_epoch"),
        )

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
        ровно 5 ключей; строгие типы (bool не int); консистентность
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
        BarProgressionCodec._build_identity(raw["carrier_identity"])
        BarProgressionCodec._build_anchor(raw["opened_event_anchor"])
        return deep_freeze(jsonable_copy(dict(raw)))
