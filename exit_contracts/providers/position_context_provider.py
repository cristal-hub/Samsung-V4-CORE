# exit_contracts/providers/position_context_provider.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE C.
# PositionContext Provider — read-only мост между публичным состоянием VPM
# и конвертом TC-1 (PositionContext).
#
# НОРМАТИВНАЯ ОСНОВА:
#   * Ратификация владельца OD-2b §3.1: параллельный неизменяемый канал
#     PositionContext; точное равенство шести компонентного якоря;
#     FLAT/OPEN/INVALID/MISSING различимы; никакой подмены нулями;
#     BlockExecutionContext v1 не меняется.
#   * Спецификация HE-P16 §8 (четырнадцать дизайн-пунктов; §8.2 жёсткие
#     запреты; §8.3 публичный API), §6.1 (TC-1), §15.2/§15.3 (модуль и
#     направление зависимостей), §15.4 (запреты импорта).
#   * Инварианты §19: I-3 (точный якорь), I-8 (VPM — единственный
#     источник lifecycle), I-13 (отсутствие данных никогда не ноль),
#     I-2 (никакого lookahead).
#
# АРХИТЕКТУРНАЯ РОЛЬ (§8):
#   Провайдер — ТОЛЬКО чтение. VPM остаётся единственным владельцем
#   позиции (I-8); провайдер не поддерживает параллельного состояния
#   позиции (§8.1(2)), не кэширует конверты между событиями, не читает
#   состояние «вперёд» (N-1: момент вызова определяет wiring, §8.1(5)).
#   Ошибки — типизированные статусы (§8.1(13)); исключения фасада
#   содержатся на границе провайдера и преобразуются в MISSING/INVALID.
#
# РЕКОНЦИЛЯЦИЯ ИМПОРТНЫХ ГРАНИЦ (спецификация §15.2/§8.3; ТЗ Stage C §6):
#   Провайдер НЕ импортирует virtual_position вовсе: источник данных
#   абстрагирован узким read-only фасадом VirtualPositionReadFacade
#   (абстрактный интерфейс ЭТОГО модуля), конкретная реализация фасада
#   поверх РОВНО публичных API VPM живёт в exit_glue (Stage C wiring).
#   Это сохраняет провайдер тестируемым на замороженных fixture-фасадах
#   (§8.3) и делает граф зависимостей ациклическим: провайдер зависит
#   только от Stage B контракта (position_context) и stdlib.
#   Фасад возвращает данные в форме публичных объектов VPM (PositionView:
#   duck-typed атрибуты) и кортежей записей журнала VPM; строковые
#   литералы публичного словаря VPM ("OPEN"/"FLAT"/"OPENED"/"transition")
#   закреплены тестом консистентности с virtual_position.dictionaries
#   (test_position_context_provider.py).
#
# РЕКОНЦИЛЯЦИЯ ПОЛЯ ПОЗИЦИИ position_seq (спецификация §6.1.1:
#   «Source (VPM public surface): position_seq»):
#   [FACT] PositionView (virtual_position/model.py:594-611) НЕ несёт
#   position_seq. Публичные носители position_seq в VPM: VirtualPosition
#   (model.py:160; недоступен извне manager'а), PositionTransition
#   (model.py:377) и журнал переходов (публичный канал manager.journal /
#   PositionJournal.journal_for(rid), записи самоверифицируемы
#   journal.verify_record). Для OPEN-вида провайдер выбирает из журнала
#   РОВНО ОДНУ запись OPENED-перехода, совпадающую с видом по
#   (position_id, stream_epoch), и берёт position_seq оттуда; 0 или >1
#   совпадений — fail-closed INVALID. Это чтение публичного,
#   самоверифицируемого источника VPM, а НЕ вторая инстанция истины:
#   данные журнала перекрёстно сверяются с видом (identity-тройка,
#   якорь открытия) до использования.
#
# РЕКОНЦИЛЯЦИЯ ШЕСТОЙ КОМПОНЕНТЫ ЯКОРЯ state_sha256 ↔
#   position_state_sha256 (ТЗ Stage C §3; спецификация §6.1.1/§6.1.4):
#   [FACT] Публичный API VPM НЕ предоставляет аксессора хеша состояния
#   позиции (PositionView не несёт хеша; manager не публикует state hash;
#   хеш-примитивы canonical.py обслуживают identity payload'ы переходов).
#   Ратифицированная семантика (§6.1.1, примечание о переименовании):
#   шестая компонента якоря state_sha256 И ЕСТЬ position_state_sha256
#   конверта — канонический sha256 ПОЛНОГО контрактного представления
#   закреплённого состояния, вычисляемый Stage B фабрикой
#   (PositionContextFactory; H.2 canonical_sha256) по заголовку+секции.
#   Никакого второго хеш-алгоритма не создаётся; никакой «заменяющий»
#   хеш из неполного вида не считается. Маппинг:
#     VPM public state (PositionView + watermark + запись журнала OPENED)
#         ↓ полное фабрично-валидированное отображение в TC-1
#     PositionContextFactory.build_open / build_flat
#         ↓ position_state_sha256 = canonical_sha256(header+section)
#     PositionContext.position_state_sha256 == якорная компонента
#     state_sha256 (закрепляется wiring'ом на момент provisioning).
#
# ДВА РЕЖИМА ЯКОРЯ (ТЗ Stage C §6.3/§9; спецификация §6.1.3 класс B):
#   * ProvisioningAnchor — пять компонент, поставляемых composition
#     context (identity×3 + stream_epoch + state_version). Хеш НЕ
#     известен composition ДО чтения; он закрепляется из построенного
#     фабрикой конверта (основной производственный поток provisioning).
#   * ExpectedAnchor — шесть компонент (вкл. state_sha256): поток
#     проверки/приёма (pinned-hash): повторное чтение обязано дать РОВНО
#     тот же хеш, иначе INVALID (PINNED_HASH_MISMATCH) — P-7; старые
#     конверты против новых якорей не проходят (I-3).
#
# ГРАНИЦЫ ИМПОРТА (§15.4; ТЗ §11): stdlib + exit_contracts.position_context.
#   ЗАПРЕЩЕНО: virtual_position, decision_engine, decision_stream,
#   signal_interpretation, risk_gate, virtual_execution,
#   execution_audit_glue, strategy_runtime, broker/network/candidate,
#   exit_glue (AST-тест закрепляет).

from __future__ import annotations

import abc
import enum
from dataclasses import dataclass
from typing import Any, Mapping, Optional, Tuple, Union

from exit_contracts.position_context import (
    PositionContext,
    PositionContextFactory,
    PositionSection,
)


# --- статусы провайдера (§8.1(13); ТЗ §6.1) ---------------------------------

class ProviderStatus(enum.Enum):
    """Закрытый четырёхзначный статус провайдера (§6.1.2; ТЗ §0).

    Пятый статус НЕ изобретается; INVALID/MISSING не конвертируются в
    FLAT; отсутствие данных не подменяется нулями (I-13)."""

    OPEN = "OPEN"
    FLAT = "FLAT"
    MISSING = "MISSING"
    INVALID = "INVALID"


# --- стабильные машинные коды причин (пиннинг тестами) -----------------------

# причины фасада (закрытый словарь FacadeReadError.reason)
FACADE_POSITION_VIEW_UNAVAILABLE = "POSITION_VIEW_UNAVAILABLE"
FACADE_POSITION_VIEW_AMBIGUOUS = "POSITION_VIEW_AMBIGUOUS"
FACADE_POSITION_VIEW_INVALID = "POSITION_VIEW_INVALID"
FACADE_STATE_WATERMARK_UNAVAILABLE = "STATE_WATERMARK_UNAVAILABLE"
FACADE_POSITION_JOURNAL_UNAVAILABLE = "POSITION_JOURNAL_UNAVAILABLE"
FACADE_POSITION_JOURNAL_TAMPERED = "POSITION_JOURNAL_TAMPERED"

# причины результатов MISSING
REASON_VIEW_UNAVAILABLE = "POSITION_VIEW_UNAVAILABLE"
REASON_WATERMARK_UNAVAILABLE = "STATE_WATERMARK_UNAVAILABLE"
REASON_JOURNAL_UNAVAILABLE = "POSITION_JOURNAL_UNAVAILABLE"

# причины результатов INVALID
REASON_SLOT_AMBIGUOUS = "AMBIGUOUS_POSITION_SLOT"       # ТЗ §7.2: точное имя
REASON_VIEW_INVALID = "POSITION_VIEW_INVALID"
REASON_VIEW_MALFORMED = "POSITION_VIEW_MALFORMED"
REASON_UNSUPPORTED_STATUS = "UNSUPPORTED_POSITION_STATUS"
REASON_CONTRADICTORY_FLAT = "CONTRADICTORY_FLAT_VIEW"
REASON_MISSING_FIELD_PREFIX = "MISSING_FIELD_"           # + имя поля
REASON_INVALID_FIELD_PREFIX = "INVALID_FIELD_"           # + имя поля
REASON_CONTRADICTORY_EPOCH = "CONTRADICTORY_POSITION_EPOCH"
REASON_SEQ_UNRESOLVABLE = "POSITION_SEQ_UNRESOLVABLE"
REASON_SEQ_AMBIGUOUS = "AMBIGUOUS_POSITION_SEQ"
REASON_OPEN_ANCHOR_MISMATCH = "OPEN_ANCHOR_MISMATCH"
REASON_RUNTIME_IDENTITY_MISMATCH = "RUNTIME_IDENTITY_MISMATCH"
REASON_RUN_IDENTITY_MISMATCH = "RUN_IDENTITY_MISMATCH"
REASON_INSTRUMENT_MISMATCH = "INSTRUMENT_MISMATCH"
REASON_STALE_EPOCH = "STALE_STREAM_EPOCH"
REASON_STALE_VERSION = "STALE_STATE_VERSION"
REASON_HASH_MISMATCH = "PINNED_HASH_MISMATCH"
REASON_SECTION_INVALID = "SECTION_INVALID"
REASON_JOURNAL_TAMPERED = "POSITION_JOURNAL_TAMPERED"

# публичные строковые литералы контракта данных VPM, на которые опирается
# провайдер (duck-typed boundary; закреплены тестом консистентности словарей)
VPM_STATUS_OPEN = "OPEN"
VPM_STATUS_FLAT = "FLAT"
VPM_TRANSITION_KIND_OPENED = "OPENED"
VPM_JOURNAL_KIND_TRANSITION = "transition"

# обязательные (в OPEN-виде) атрибуты публичного объекта PositionView
_OPEN_VIEW_ATTRS = (
    "position_id", "direction", "opened_qty", "remaining_qty",
    "avg_entry_price", "accrued_entry_fee", "fees_paid_total",
    "realized_pnl", "opened_event_anchor", "stream_epoch",
)

# ключи E-77 якоря открытия, сверяемые с записью журнала OPENED
_OPENED_ANCHOR_CHECK_KEYS = ("event_id", "event_type", "sequence_number",
                             "stream_epoch", "state_version_after")

# трансляция причин фасада в закрытый словарь причин результата
# (ТЗ §7.2: reason = AMBIGUOUS_POSITION_SLOT для неоднозначного слота)
_FACADE_REASON_TO_RESULT_REASON = {
    FACADE_POSITION_VIEW_AMBIGUOUS: REASON_SLOT_AMBIGUOUS,
    FACADE_POSITION_VIEW_INVALID: REASON_VIEW_INVALID,
    FACADE_POSITION_JOURNAL_TAMPERED: REASON_JOURNAL_TAMPERED,
}

_MISSING = object()


# --- локальные строгие валидаторы якорей (fail-closed; никакой коэрции) -----

def _require_identifier(value: object, field_name: str) -> str:
    if isinstance(value, bool) or not isinstance(value, str) or not value:
        raise ValueError(
            f"{field_name}: ожидается непустая строка; получено {value!r} "
            f"(тип {type(value).__name__})")
    return value


def _require_index_int(value: object, field_name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(
            f"{field_name}: ожидается int >= 1 (bool запрещён); получено "
            f"{value!r} (тип {type(value).__name__})")
    return value


def _require_hex64(value: object, field_name: str) -> str:
    if isinstance(value, bool) or not isinstance(value, str) or \
            len(value) != 64:
        raise ValueError(
            f"{field_name}: ожидается SHA-256 hexdigest (64 hex-символа); "
            f"получено {value!r}")
    try:
        int(value, 16)
    except ValueError as exc:
        raise ValueError(
            f"{field_name}: ожидается SHA-256 hexdigest; получено "
            f"{value!r}") from exc
    return value


# --- якоря (ТЗ §6.3; спецификация §6.1.1/§6.1.3) -----------------------------

@dataclass(frozen=True)
class ProvisioningAnchor:
    """Пять компонент якоря, поставляемых composition context (ТЗ §6.3:
    «The expected anchor must be supplied by the existing composition
    context; the provider must not invent its own expected identity»).

    Шестая компонента (state_sha256) в потоке provisioning НЕ известна
    composition до чтения VPM: она закрепляется из хеша построенного
    фабрикой конверта (см. реконциляцию в заголовке модуля). Строгая
    валидация: bool не принимается как int, пустые идентификаторы
    запрещены, float-подобных подстановок нет, обязательных значений
    по умолчанию нет.
    """

    runtime_instance_id: str
    execution_run_id: str
    instrument_id: str
    stream_epoch: int
    state_version: int

    def __post_init__(self) -> None:
        _require_identifier(self.runtime_instance_id, "runtime_instance_id")
        _require_identifier(self.execution_run_id, "execution_run_id")
        _require_identifier(self.instrument_id, "instrument_id")
        _require_index_int(self.stream_epoch, "stream_epoch")
        _require_index_int(self.state_version, "state_version")


@dataclass(frozen=True)
class ExpectedAnchor:
    """Полный шести-компонентный ожидаемый якорь (ТЗ §6.3; §6.1.3 класс
    B): все шесть значений РОВНО; несовпадение любой — отказ fail-closed.

    state_sha256 — ожидаемый закреплённый хеш состояния (член
    ратифицированного якоря; семантика = position_state_sha256 конверта,
    см. реконциляцию в заголовке). Потоки: приём/повторная проверка/
    реплей (P-6/P-7; adversarial §13(15))."""

    runtime_instance_id: str
    execution_run_id: str
    instrument_id: str
    stream_epoch: int
    state_version: int
    state_sha256: str

    def __post_init__(self) -> None:
        _require_identifier(self.runtime_instance_id, "runtime_instance_id")
        _require_identifier(self.execution_run_id, "execution_run_id")
        _require_identifier(self.instrument_id, "instrument_id")
        _require_index_int(self.stream_epoch, "stream_epoch")
        _require_index_int(self.state_version, "state_version")
        _require_hex64(self.state_sha256, "state_sha256")

    @classmethod
    def pinned_from(cls, provisioning: ProvisioningAnchor, *,
                    state_sha256: str) -> "ExpectedAnchor":
        """Полный якорь из пяти компонент composition + закреплённого
        хеша (операция wiring: pin после provisioning)."""
        if not isinstance(provisioning, ProvisioningAnchor):
            raise ValueError(
                "pinned_from: ожидается ProvisioningAnchor; получено "
                f"{type(provisioning).__name__}")
        return cls(
            runtime_instance_id=provisioning.runtime_instance_id,
            execution_run_id=provisioning.execution_run_id,
            instrument_id=provisioning.instrument_id,
            stream_epoch=provisioning.stream_epoch,
            state_version=provisioning.state_version,
            state_sha256=state_sha256,
        )


# --- read-only фасад (ТЗ §6.4; спецификация §8.3) ----------------------------

class FacadeReadError(Exception):
    """Типизированный отказ публичного чтения VPM (закрытый словарь
    reason; прецедент классификации композиционного корня
    virtual_execution/composition.py VpmPositionStateSource, коррекция C
    §3.1: единообразная таблица отказов; исходное исключение сохраняется
    цепочкой __cause__). Никогда не превращает отказ чтения в «нет
    позиции»/«0»/валидный ответ (fail-open запрещён)."""

    def __init__(self, reason: str, detail: str) -> None:
        super().__init__(f"{reason}: {detail}")
        self.reason = reason
        self.detail = detail


class VirtualPositionReadFacade(abc.ABC):
    """Узкий read-only интерфейс над публичными API VPM (§8.3).

    Методы основаны на реальном источнике [FACT]:
      * read_position_view  — VirtualPositionManager.position_view(rid)
        (manager.py:1755); None — задокументированное условие «view для
        rid не может быть произведён» (неизвестный rid);
      * read_state_watermark —
        VirtualPositionManager.confirmed_watermark(rid) (manager.py:1735):
        авторитетная подтверждённая пара (stream_epoch, state_version);
        None — задокументированное условие «эпоха открыта, подтверждений
        ещё нет» (confirmed == OPEN-сентинел);
      * read_position_journal — VirtualPositionManager.journal /
        PositionJournal.journal_for(rid) (journal.py:129): кортеж
        самоверифицируемых записей (реконциляция position_seq, см.
        заголовок модуля).

    ЗАПРЕЩЕНО раскрывать (ТЗ §6.4): apply / close / open / update /
    mutate / reset / restore / advance или любую иную мутацию
    (AST-тест закрепляет). Фасад — адаптер, НЕ второй manager.
    """

    @abc.abstractmethod
    def read_position_view(self, rid: str) -> Optional[Any]:
        """Публичный PositionView для rid или None (view недоступен)."""

    @abc.abstractmethod
    def read_state_watermark(self, rid: str) -> Optional[Tuple[int, int]]:
        """Авторитетная пара (stream_epoch, state_version) VPM или None
        (эпоха открыта, подтверждений нет — задокументированное
        публичное условие VPM)."""

    @abc.abstractmethod
    def read_position_journal(self, rid: str) -> Tuple[Mapping, ...]:
        """Кортеж записей журнала переходов VPM для rid (публичный
        самоверифицируемый канал; используется для position_seq и
        перекрестных identity-проверок OPEN-вида)."""


# --- результат провайдера (ТЗ §6.2; спецификация §8.3) -----------------------

@dataclass(frozen=True)
class PositionContextResult:
    """Неизменяемый типизированный результат провайдера (§8.1(13)).

    Инварианты закрепляются при конструировании (ТЗ §6.2):
      OPEN/FLAT -> контекст PositionContext обязателен, reason=None;
      MISSING/INVALID -> context=None, reason обязателен (непустая
      строка). Никаких truthiness-проверок статуса; никаких неявных
      преобразований."""

    status: ProviderStatus
    context: Optional[PositionContext]
    reason: Optional[str]

    def __post_init__(self) -> None:
        if not isinstance(self.status, ProviderStatus):
            raise ValueError(
                "PositionContextResult: поле 'status': ожидается "
                f"ProviderStatus; получено {self.status!r}")
        if self.status in (ProviderStatus.OPEN, ProviderStatus.FLAT):
            if not isinstance(self.context, PositionContext):
                raise ValueError(
                    f"PositionContextResult: статус {self.status.value} "
                    "требует PositionContext; получено "
                    f"{type(self.context).__name__}")
            if self.reason is not None:
                raise ValueError(
                    "PositionContextResult: OPEN/FLAT не несут reason "
                    f"(получено {self.reason!r})")
        else:
            if self.context is not None:
                raise ValueError(
                    f"PositionContextResult: статус "
                    f"{self.status.value} не несёт контекста (§6.1.2: "
                    "конверта не существует); получено "
                    f"{type(self.context).__name__}")
            if isinstance(self.reason, bool) or \
                    not isinstance(self.reason, str) or not self.reason:
                raise ValueError(
                    f"PositionContextResult: статус "
                    f"{self.status.value} требует непустой typed reason; "
                    f"получено {self.reason!r}")


# --- провайдер (ТЗ §6; спецификация §8) --------------------------------------

class PositionContextProvider:
    """Read-only провайдер TC-1 (§8): один вызов build_for_event() —
    одно чтение VPM, один конверт, один закреплённый якорь.

    * Не хранит позиционного состояния; не кэширует конверты
      (§8.1(2); P-11): каждый вызов заново читает фасад.
    * Ошибки фасада содержатся и преобразуются в типизированные статусы
      (§8.1(13)); неожиданные классификации не маскируются под FLAT.
    * Строгие проверки без коэрции: bool не int, NaN/Infinity
      отклоняются, пустые идентификаторы отклоняются, никакой подмены
      нулями (P-5; I-13).
    """

    def __init__(self, vpm_read: VirtualPositionReadFacade,
                 expected: Union[ProvisioningAnchor, ExpectedAnchor]) -> None:
        if not isinstance(vpm_read, VirtualPositionReadFacade):
            raise ValueError(
                "PositionContextProvider: 'vpm_read': ожидается "
                f"VirtualPositionReadFacade; получено "
                f"{type(vpm_read).__name__}")
        if not isinstance(expected, (ProvisioningAnchor, ExpectedAnchor)):
            raise ValueError(
                "PositionContextProvider: 'expected': ожидается "
                "ProvisioningAnchor или ExpectedAnchor; получено "
                f"{type(expected).__name__}")
        self._vpm_read = vpm_read
        self._expected = expected

    # --- служебные конструкторы результатов ---------------------------------

    @staticmethod
    def _missing(reason: str, detail: str) -> PositionContextResult:
        return PositionContextResult(status=ProviderStatus.MISSING,
                                     context=None,
                                     reason=f"{reason}: {detail}")

    @staticmethod
    def _invalid(reason: str, detail: str) -> PositionContextResult:
        return PositionContextResult(status=ProviderStatus.INVALID,
                                     context=None,
                                     reason=f"{reason}: {detail}")

    def _facade_failure(self, error: FacadeReadError,
                        operation: str) -> PositionContextResult:
        """Единая классификация отказов фасада (прецедент CORRECTION C
        §3.1: таблица отказов едина для всех публичных чтений; ни одно
        чтение не может дать fail-open результат). Коды фасада
        транслируются в закрытый словарь причин результата (ТЗ §7.2:
        точное имя AMBIGUOUS_POSITION_SLOT)."""
        detail = f"{operation}: {error.detail}"
        mapped = _FACADE_REASON_TO_RESULT_REASON.get(error.reason, error.reason)
        if error.reason in (FACADE_POSITION_VIEW_UNAVAILABLE,
                            FACADE_STATE_WATERMARK_UNAVAILABLE,
                            FACADE_POSITION_JOURNAL_UNAVAILABLE):
            # источник недоступен/данных нет -> MISSING (никогда не FLAT)
            return self._missing(mapped, detail)
        # AMBIGUOUS / INVALID / TAMPERED: данные есть, но им нельзя
        # доверять -> INVALID (никогда не FLAT, никогда не ремонт)
        return self._invalid(mapped, detail)

    # --- основная операция ---------------------------------------------------

    def build_for_event(self) -> PositionContextResult:
        """Одно N-1 чтение: view + watermark (+ журнал для OPEN) ->
        конверт TC-1 -> проверка якоря -> типизированный результат.

        Момент вызова определяет закрепляемое состояние (§8.1(5)): wiring
        вызывает провайдера ПОСЛЕ начала обработки события N (committed
        состояние = N-1) и ДО исполнения блоков; провайдер не читает
        состояние «вперёд» и не кэширует результат."""
        anchor = self._expected
        rid = anchor.runtime_instance_id

        # 1) публичный вид VPM -------------------------------------------
        try:
            view = self._vpm_read.read_position_view(rid)
        except FacadeReadError as error:
            return self._facade_failure(error, "read_position_view")
        if view is None:
            # задокументированное условие «view не может быть произведён»
            # (неизвестный rid) -> MISSING (§5.4; никогда не FLAT)
            return self._missing(
                REASON_VIEW_UNAVAILABLE,
                f"read_position_view({rid!r}) -> None: вид недоступен")

        # 2) авторитетная пара (stream_epoch, state_version) --------------
        try:
            watermark = self._vpm_read.read_state_watermark(rid)
        except FacadeReadError as error:
            return self._facade_failure(error, "read_state_watermark")
        if watermark is None:
            return self._missing(
                REASON_WATERMARK_UNAVAILABLE,
                f"read_state_watermark({rid!r}) -> None: эпоха открыта "
                "без подтверждений — авторитетная версия VPM недоступна "
                "(задокументированное публичное условие VPM)")
        if isinstance(watermark, bool) or not isinstance(watermark, tuple) \
                or len(watermark) != 2:
            return self._invalid(
                REASON_VIEW_INVALID,
                f"read_state_watermark({rid!r}): ожидается кортеж "
                f"(stream_epoch, state_version); получено {watermark!r}")
        wm_epoch, wm_version = watermark
        try:
            wm_epoch = _require_index_int(wm_epoch, "watermark.stream_epoch")
            wm_version = _require_index_int(wm_version,
                                            "watermark.state_version")
        except ValueError as error:
            return self._invalid(REASON_VIEW_INVALID,
                                 f"read_state_watermark({rid!r}): {error}")

        # 3) структурная классификация вида --------------------------------
        view_status = getattr(view, "status", _MISSING)
        if view_status is _MISSING or isinstance(view_status, bool) or \
                not isinstance(view_status, str):
            return self._invalid(
                REASON_VIEW_MALFORMED,
                f"view для {rid!r}: отсутствует/невалиден атрибут "
                f"'status' ({view_status!r})")
        if view_status == VPM_STATUS_FLAT:
            return self._build_flat(rid, view, wm_epoch, wm_version)
        if view_status == VPM_STATUS_OPEN:
            return self._build_open(rid, view, wm_epoch, wm_version)
        return self._invalid(
            REASON_UNSUPPORTED_STATUS,
            f"view для {rid!r}: статус {view_status!r} вне поддерживаемых "
            f"{VPM_STATUS_OPEN!r}/{VPM_STATUS_FLAT!r} "
            "(§5.5; никакой нормализации)")

    # --- FLAT -----------------------------------------------------------------

    def _build_flat(self, rid: str, view: Any, wm_epoch: int,
                    wm_version: int) -> PositionContextResult:
        # Защитная сверка: FLAT-вид обязан не нести вхождения (прецедент
        # FLAT=None model.py:617-624); противоречивый вид — INVALID.
        for attr in ("position_id", "direction", "opened_qty",
                     "remaining_qty", "avg_entry_price"):
            value = getattr(view, attr, _MISSING)
            if value is not None:
                return self._invalid(
                    REASON_CONTRADICTORY_FLAT,
                    f"view для {rid!r}: статус FLAT несёт {attr}="
                    f"{value!r} — противоречивый вид (никакой "
                    "нормализации, §5.5)")
        context = self._construct_context(
            rid, has_position=False, section=None,
            wm_epoch=wm_epoch, wm_version=wm_version)
        if isinstance(context, PositionContextResult):
            return context
        return PositionContextResult(status=ProviderStatus.FLAT,
                                     context=context, reason=None)

    # --- OPEN -----------------------------------------------------------------

    def _build_open(self, rid: str, view: Any, wm_epoch: int,
                    wm_version: int) -> PositionContextResult:
        # 3a) поле за полем; точная идентификация отсутствующего поля
        # (ТЗ §5.2/P-4); никакой подмены нулями/умолчаниями (I-13).
        extracted: dict = {}
        for attr in _OPEN_VIEW_ATTRS:
            value = getattr(view, attr, _MISSING)
            if value is _MISSING or value is None:
                return self._invalid(
                    REASON_MISSING_FIELD_PREFIX + attr,
                    f"OPEN-вид для {rid!r}: обязательное поле '{attr}' "
                    "отсутствует (никаких подстановок, §5.2)")
            extracted[attr] = value

        # 3b) строгие типы/значения (bool не int; NaN/Infinity запрещены)
        position_id = extracted["position_id"]
        if isinstance(position_id, bool) or not isinstance(position_id, str) \
                or len(position_id) != 64:
            return self._invalid(
                REASON_INVALID_FIELD_PREFIX + "position_id",
                f"OPEN-вид для {rid!r}: 'position_id' обязан быть "
                f"SHA-256 hexdigest (64 символа); получено "
                f"{position_id!r}")
        direction = extracted["direction"]
        if direction not in ("LONG", "SHORT"):
            return self._invalid(
                REASON_INVALID_FIELD_PREFIX + "direction",
                f"OPEN-вид для {rid!r}: 'direction' {direction!r} вне "
                "закрытого словаря LONG/SHORT")

        def _finite_float(attr: str, *, positive: bool,
                          non_negative: bool) -> Optional[float]:
            value = extracted[attr]
            if isinstance(value, bool) or \
                    not isinstance(value, (int, float)):
                return None
            number = float(value)
            if number != number or number in (float("inf"),
                                              float("-inf")):
                return None  # NaN / ±Infinity отклонены (P-5)
            if positive and not number > 0:
                return None
            if non_negative and not number >= 0:
                return None
            return number

        field_rules = (
            ("opened_qty", True, False),
            ("remaining_qty", True, False),
            ("avg_entry_price", True, False),
            ("accrued_entry_fee", False, True),
            ("fees_paid_total", False, True),
            ("realized_pnl", False, False),
        )
        for attr, positive, non_negative in field_rules:
            if _finite_float(attr, positive=positive,
                             non_negative=non_negative) is None:
                requirement = "конечным числом"
                if positive:
                    requirement = "конечным числом > 0 (никаких нулей)"
                elif non_negative:
                    requirement = "конечным числом >= 0"
                return self._invalid(
                    REASON_INVALID_FIELD_PREFIX + attr,
                    f"OPEN-вид для {rid!r}: '{attr}' обязан быть "
                    f"{requirement}; получено {extracted[attr]!r}")
        view_epoch = extracted["stream_epoch"]
        if isinstance(view_epoch, bool) or not isinstance(view_epoch, int) \
                or view_epoch < 1:
            return self._invalid(
                REASON_INVALID_FIELD_PREFIX + "stream_epoch",
                f"OPEN-вид для {rid!r}: 'stream_epoch' обязан быть "
                f"int >= 1; получено {view_epoch!r}")
        if view_epoch != wm_epoch:
            return self._invalid(
                REASON_CONTRADICTORY_EPOCH,
                f"OPEN-вид для {rid!r}: stream_epoch позиции "
                f"{view_epoch!r} != авторитетной эпохи экземпляра VPM "
                f"{wm_epoch!r} — противоречивый вид (позиция не может "
                "быть открыта в чужой эпохе)")
        anchor_mapping = extracted["opened_event_anchor"]
        if not isinstance(anchor_mapping, Mapping):
            return self._invalid(
                REASON_INVALID_FIELD_PREFIX + "opened_event_anchor",
                f"OPEN-вид для {rid!r}: 'opened_event_anchor' обязан "
                f"быть отображением; получено "
                f"{type(anchor_mapping).__name__}")

        # 4) position_seq из публичного самоверифицируемого журнала VPM
        # (реконциляция: PositionView не несёт position_seq [FACT])
        try:
            records = self._vpm_read.read_position_journal(rid)
        except FacadeReadError as error:
            return self._facade_failure(error, "read_position_journal")
        seq_result = self._resolve_position_seq(
            rid, anchor_mapping, records, extracted["position_id"],
            view_epoch)
        if isinstance(seq_result, PositionContextResult):
            return seq_result
        position_seq = seq_result

        # 5) сборка секции ТОЛЬКО через Stage B контракт (вся жёсткая
        # валидация фабрики — никаких дублированных ослаблений)
        try:
            section = PositionSection(
                position_id=extracted["position_id"],
                position_side=direction,
                entry_price=float(extracted["avg_entry_price"]),
                opened_event_anchor=dict(anchor_mapping),
                opened_qty=float(extracted["opened_qty"]),
                accrued_entry_fee=float(extracted["accrued_entry_fee"]),
                stream_epoch=view_epoch,
                position_seq=position_seq,
                remaining_qty=float(extracted["remaining_qty"]),
                fees_paid_total=float(extracted["fees_paid_total"]),
                realized_pnl=float(extracted["realized_pnl"]),
                status=VPM_STATUS_OPEN,
            )
        except Exception as error:  # фабрика отклонила секцию — fail-closed
            return self._invalid(
                REASON_SECTION_INVALID,
                f"OPEN-вид для {rid!r}: секция отклонена контрактом "
                f"TC-1: {type(error).__name__}: {error}")

        context = self._construct_context(
            rid, has_position=True, section=section,
            wm_epoch=wm_epoch, wm_version=wm_version)
        if isinstance(context, PositionContextResult):
            return context
        return PositionContextResult(status=ProviderStatus.OPEN,
                                     context=context, reason=None)

    # --- журнал: position_seq + перекрестные проверки ------------------------

    def _resolve_position_seq(self, rid: str, anchor_mapping: Mapping,
                              records: Tuple[Mapping, ...],
                              position_id: str,
                              view_epoch: int) -> Union[int,
                                                        PositionContextResult]:
        """Выбор РОВНО ОДНОЙ записи OPENED-перехода по (position_id,
        stream_epoch) + перекрестные identity/anchor-сверки (VPM —
        единственный источник истины; журнал — публичный канал VPM)."""
        if not isinstance(records, tuple):
            return self._invalid(
                REASON_VIEW_INVALID,
                f"read_position_journal({rid!r}): ожидается кортеж "
                f"записей; получено {type(records).__name__}")
        matches = []
        for record in records:
            if not isinstance(record, Mapping):
                return self._invalid(
                    REASON_VIEW_INVALID,
                    f"read_position_journal({rid!r}): запись журнала "
                    f"не является отображением: {type(record).__name__}")
            if record.get("kind") != VPM_JOURNAL_KIND_TRANSITION:
                continue
            payload = record.get("payload")
            if not isinstance(payload, Mapping):
                continue
            if payload.get("transition_kind") != \
                    VPM_TRANSITION_KIND_OPENED:
                continue
            if payload.get("position_id") != position_id:
                continue
            if payload.get("stream_epoch") != view_epoch:
                continue
            matches.append(payload)
        if len(matches) == 0:
            return self._invalid(
                REASON_SEQ_UNRESOLVABLE,
                f"OPEN-вид для {rid!r}: в журнале VPM нет OPENED-перехода "
                f"для position_id={position_id[:16]}… эпохи {view_epoch} — "
                "вид и журнал противоречивы (fail-closed)")
        if len(matches) > 1:
            return self._invalid(
                REASON_SEQ_AMBIGUOUS,
                f"OPEN-вид для {rid!r}: в журнале VPM более одного "
                f"OPENED-перехода для position_id={position_id[:16]}… "
                f"эпохи {view_epoch} ({len(matches)}) — неоднозначно "
                "(fail-closed)")
        payload = matches[0]

        # перекрестные identity-проверки (два независимых источника:
        # composition anchor vs данные VPM) — P-6/adversarial §13(6-8)
        identity_checks = (
            (REASON_RUNTIME_IDENTITY_MISMATCH, "runtime_instance_id",
             payload.get("runtime_instance_id")),
            (REASON_RUN_IDENTITY_MISMATCH, "execution_run_id",
             payload.get("execution_run_id")),
            (REASON_INSTRUMENT_MISMATCH, "instrument_id",
             payload.get("instrument_id")),
        )
        for reason, field, actual in identity_checks:
            expected_value = getattr(self._expected, field)
            if actual != expected_value:
                return self._invalid(
                    reason,
                    f"OPEN-вид для {rid!r}: запись OPENED-перехода несёт "
                    f"{field}={actual!r}, composition anchor требует "
                    f"{expected_value!r} — VPM-данные чужого экземпляра")
        position_seq = payload.get("position_seq")
        if isinstance(position_seq, bool) or \
                not isinstance(position_seq, int) or position_seq < 1:
            return self._invalid(
                REASON_SEQ_UNRESOLVABLE,
                f"OPEN-вид для {rid!r}: position_seq в записи OPENED-"
                f"перехода {position_seq!r} не является int >= 1")
        # сверка якоря открытия вида с записью OPENED-перехода
        for key in _OPENED_ANCHOR_CHECK_KEYS:
            if payload.get(key) != anchor_mapping.get(key):
                return self._invalid(
                    REASON_OPEN_ANCHOR_MISMATCH,
                    f"OPEN-вид для {rid!r}: opened_event_anchor.{key}="
                    f"{anchor_mapping.get(key)!r} != запись журнала "
                    f"{payload.get(key)!r} — противоречивые источники")
        return position_seq

    # --- сборка конверта + класс B (точное равенство якоря) ------------------

    def _construct_context(self, rid: str, *, has_position: bool,
                           section: Optional[PositionSection],
                           wm_epoch: int,
                           wm_version: int) -> Union[PositionContext,
                                                     PositionContextResult]:
        anchor = self._expected
        # Якорь: авторитетная пара VPM против composition-ожидания
        # (два независимых источника; P-6) — точное равенство, никаких
        # допусков (I-3).
        if wm_epoch != anchor.stream_epoch:
            return self._invalid(
                REASON_STALE_EPOCH,
                f"якорь stream_epoch: VPM подтверждённый {wm_epoch!r} != "
                f"ожидаемого composition {anchor.stream_epoch!r} — "
                "закреплённое состояние stale (fail-closed)")
        if wm_version != anchor.state_version:
            return self._invalid(
                REASON_STALE_VERSION,
                f"якорь state_version: VPM подтверждённый {wm_version!r} "
                f"!= ожидаемого composition {anchor.state_version!r} — "
                "закреплённое состояние stale (fail-closed)")
        # Конверт строит ТОЛЬКО Stage B фабрика (хеш/валидация — фабрика;
        # никакого второго хеша, §10).
        try:
            if has_position:
                context = PositionContextFactory.build_open(
                    section,
                    runtime_instance_id=anchor.runtime_instance_id,
                    execution_run_id=anchor.execution_run_id,
                    instrument_id=anchor.instrument_id,
                    stream_epoch=wm_epoch,
                    state_version=wm_version)
            else:
                context = PositionContextFactory.build_flat(
                    runtime_instance_id=anchor.runtime_instance_id,
                    execution_run_id=anchor.execution_run_id,
                    instrument_id=anchor.instrument_id,
                    stream_epoch=wm_epoch,
                    state_version=wm_version)
        except Exception as error:
            return self._invalid(
                REASON_SECTION_INVALID,
                f"конверт отклонён фабрикой TC-1: "
                f"{type(error).__name__}: {error}")
        # Pinned-hash режим (ExpectedAnchor): повторное чтение обязано
        # дать РОВНО закреплённый хеш (P-7; реплей старого конверта
        # против нового якоря невозможен, I-3).
        if isinstance(anchor, ExpectedAnchor) and \
                context.position_state_sha256 != anchor.state_sha256:
            return self._invalid(
                REASON_HASH_MISMATCH,
                f"position_state_sha256 построенного конверта "
                f"{context.position_state_sha256[:16]}… != закреплённого "
                f"ожидания {anchor.state_sha256[:16]}… — состояние "
                "изменилось с момента закрепления (fail-closed)")
        return context


__all__ = [
    "ProviderStatus",
    "PositionContextResult",
    "PositionContextProvider",
    "VirtualPositionReadFacade",
    "FacadeReadError",
    "ProvisioningAnchor",
    "ExpectedAnchor",
    "FACADE_POSITION_VIEW_UNAVAILABLE",
    "FACADE_POSITION_VIEW_AMBIGUOUS",
    "FACADE_POSITION_VIEW_INVALID",
    "FACADE_STATE_WATERMARK_UNAVAILABLE",
    "FACADE_POSITION_JOURNAL_UNAVAILABLE",
    "FACADE_POSITION_JOURNAL_TAMPERED",
    "REASON_VIEW_UNAVAILABLE",
    "REASON_WATERMARK_UNAVAILABLE",
    "REASON_JOURNAL_UNAVAILABLE",
    "REASON_SLOT_AMBIGUOUS",
    "REASON_VIEW_INVALID",
    "REASON_VIEW_MALFORMED",
    "REASON_UNSUPPORTED_STATUS",
    "REASON_CONTRADICTORY_FLAT",
    "REASON_MISSING_FIELD_PREFIX",
    "REASON_INVALID_FIELD_PREFIX",
    "REASON_CONTRADICTORY_EPOCH",
    "REASON_SEQ_UNRESOLVABLE",
    "REASON_SEQ_AMBIGUOUS",
    "REASON_OPEN_ANCHOR_MISMATCH",
    "REASON_RUNTIME_IDENTITY_MISMATCH",
    "REASON_RUN_IDENTITY_MISMATCH",
    "REASON_INSTRUMENT_MISMATCH",
    "REASON_STALE_EPOCH",
    "REASON_STALE_VERSION",
    "REASON_HASH_MISMATCH",
    "REASON_SECTION_INVALID",
    "REASON_JOURNAL_TAMPERED",
    "VPM_STATUS_OPEN",
    "VPM_STATUS_FLAT",
    "VPM_TRANSITION_KIND_OPENED",
    "VPM_JOURNAL_KIND_TRANSITION",
]
