# historical_engine/carrier_integration.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE F1.
# CARRIER INTEGRATION — интеграция Stage E носителя закрытой bar-
# прогрессии с реальным runtime processing (ТЗ Stage F1 §6.2/§6.3/§6.4).
#
# СОСТАВ:
#   * BarProgressionCarrierRuntime — контур носителя одного runtime
#     instance: build_initial при открытии, advance ТОЛЬКО
#     caller-certified принятыми BAR_CLOSED (через ЕДИНСТВЕННЫЙ
#     доверенный producer historical_engine/event_certification.py),
#     persist в RuntimeState.blocks[block_instance_id], строгий restore
#     после snapshot — ВСЁ через СУЩЕСТВУЮЩИЕ публичные API H.3
#     (RuntimeState.with_committed_event, build_snapshot_envelope,
#     validate_snapshot_envelope, rebuild_state_from_payload) и
#     НЕИЗМЕНЁННЫЙ Stage E carrier (BarProgressionCodec). Прецедент —
#     Stage E S-23 (test_s23_real_h3_snapshot_restore_roundtrip_carrier).
#   * CertifiedProgressionSink — runtime_sink для штатного HE-2 драйвера
#     (HistoricalEventDriver): протокол синглтон-батча, РЕАЛЬНАЯ
#     обработка SequentialEventLoop.run (EventDispatcher ->
#     RuntimeInstance.process_event), сертификация ТОЛЬКО после
#     успешного DispatchOutcome, отказ -> результат возвращается
#     драйверу как есть (HE-2-A STOPPED_RUNTIME_REJECTION, без
#     повторов), отказ контура -> исключение (STOPPED_DELIVERY_ERROR).
#   * AcceptedBarParity + capture в observe_accepted (Correction 02/03) —
#     доверенное наблюдение payload ПРИНЯТОГО BAR_CLOSED события, снятое
#     ТОЛЬКО с объекта события, фактически обработанного runtime, ПОСЛЕ
#     успешного DispatchOutcome и успешной сертификации; хранится
#     контуром параллельно ленте сертификации (1:1, сегментная
#     семантика как у certification_log).
#     CORRECTION 03 (trusted observation): наблюдение — ПОДЛИННОЕ
#     свидетельство, а не «объект с правильными цифрами»: (а) полное
#     provenance из РЕАЛЬНЫХ объектов (event_id, sequence_number,
#     runtime_instance_id — из DispatchOutcome, execution_run_id,
#     instrument_id, stream_epoch — из RuntimeEvent); (б) закрытая
#     сборка — публичный конструктор отказывает
#     (PARITY_TRUST_TOKEN_INVALID): объект создаёт ТОЛЬКО приватная
#     фабрика _accepted_bar_parity с приватным токеном доверия модуля;
#     (в) самоподтверждение — детерминированный sha256 канонического
#     payload всех полей; корреляция ПЕРЕСЧИТЫВАЕТ дайджест (подмена
#     любого поля — даже обходом __setattr__ через object.__setattr__ —
#     обнаруживается fail-closed PARITY_INTEGRITY_MISMATCH); (г)
#     иммутабельность: __slots__ без __dict__, __setattr__/__delattr__
#     отказывают, свойства read-only; (д) восстановление сериализованных
#     наблюдений мульти-сегментного прогона — только через
#     restore_trusted_parity (schema + пересчёт дайджеста: произвольные
#     восстановленные данные не доверяются — PARITY_RESTORE_*).
#     ЧЕСТНАЯ ГРАНИЦА (аналогично границе сертификации producer'а):
#     защита действует в рамках ШТАТНОГО публичного API; код,
#     намеренно импортирующий приватные примитивы модуля (токен/фабрика/
#     дайджест), находится вне модели доверия — это задокументированное
#     ограничение, а не заявленная криптографическая гарантия. Никаких
#     секретов, случайности и недетерминированных идентификаторов не
#     вводится: дайджест — отпечаток самосогласованности содержимого,
#     НЕ подпись.
#     CORRECTION 03R (remediation независимого аудита Correction 03;
#     закрытие остаточных обходов B-4, B-5, B-6, B-8):
#     (е) RUNTIME WITNESS (B-5, главный дефект): наблюдение строится
#         ТОЛЬКО если committed-состояние привязанного экземпляра
#         (публичный state_payload()) ПОДТВЕРЖДАЕТ факт обработки
#         ИМЕННО этого события ПО ВСЕМ ПЯТИ журнальным полям
#         last_event (Correction 03R.1: event_id, event_type,
#         event_time, sequence_number, source), events_processed ==
#         sequence_number события; для BAR_CLOSED — также last_bar
#         committed-состояния == payload["bar"] по всем пяти OHLCV.
#         Подмена «runtime обработал A — вызывающий передал B» (та же
#         trace-identity, другой payload) для BAR_CLOSED отказывается
#         ДО попадания в журнал — PARITY_RUNTIME_WITNESS_MISMATCH.
#         Для не-барных событий witness отказывает при расхождении
#         журнальных полей; payload-проверка НЕ заявляется (payload
#         не-барного события не входит в committed-состояние H.3 —
#         известное ограничение GAP-AUD-01).
#         Корреляция дополнительно сверяет ПОСЛЕДНЕЕ наблюдение ленты
#         с last_bar носителя И живого экземпляра (два независимых
#         свидетельства) — CORRELATION_LAST_BAR_WITNESS_MISMATCH.
#         Честная граница witness: равенство payload последнего
#         фактического коммита экземпляра и наблюдаемого события
#         доказывается ТОЛЬКО для BAR_CLOSED; для не-барных событий —
#         только связка пяти журнальных полей (GAP-AUD-01); это
#         детерминированная архитектурная связка ВНУТРИ процесса,
#         НЕ криптографическое доказательство и НЕ защита от
#         произвольного контроля процесса (слой 3).
#     (ж) АВТОРИТЕТНЫЙ ЖУРНАЛ (B-4): единственный источник истины
#         parity-журнала — живая лента контура (parity_log). Явно
#         переданный parity_records обязан СООТВЕТСТВОВАТЬ живому
#         журналу своим хвостом (последние len(parity_log) позиций —
#         те же объекты или бит-в-бит равные содержимо+дайджест) —
#         CORRELATION_PARITY_JOURNAL_MISMATCH. Прямая перезапись
#         внутренних лент контура обычным присваиванием отказывает
#         (охрана __setattr__ защищённых полей); технически возможный
#         обход слоя 3 (object.__setattr__) обнаруживается на
#         корреляции проверками подлинности/соответствия.
#     (з) IDENTITY СЕРТИФИКАТОВ (B-7): каждый сертификат ленты
#         сверяется со всеми четырьмя identity-полями контура
#         (runtime_instance_id/execution_run_id/instrument_id/
#         stream_epoch) — CORRELATION_CERTIFICATE_CARRIER_MISMATCH.
#     (и) НОЛЬ СРАВНЕНИЙ (B-8): correlation с нулём фактических
#         parity-сравнений (пустой сравниваемый объём) — typed refusal
#         CORRELATION_NO_PARITY_COMPARISON; VERIFIED при нуле сравнений
#         невозможен (RESEARCH-задание: предпочтителен typed refusal).
#     (к) ФАБРИКА: типовые гварды (RuntimeEvent/DispatchOutcome) в
#         самой доверенной фабрике; defensive-валидация payload
#         выделена в _validated_parity_bar_values (та же семантика
#         PARITY_PAYLOAD_INVALID).
#   * correlate_delivery_report — пост-фактум сверка (F0-OD-C ВАРИАНТ
#     C1 — ACCEPTED владельцем) завершённого DeliveryReport с лентой
#     сертификации, лентой parity-наблюдений и состоянием носителя:
#     identity-поля КАЖДОЙ позиции + ВСЕ ПЯТЬ OHLCV-полей (Correction
#     02 — payload parity реализована, не заявлена голословно).
#
# ЦЕПОЧКА ДОКАЗАТЕЛЬСТВА PAYLOAD PARITY (Correction 02; аудит
# HE_P16_STAGE_F1_CORRECTION_02_PAYLOAD_PARITY_AUDIT.md):
#   (1) RuntimeEvent — frozen dataclass, payload deep-frozen на
#       сборке (events.py:351, validators.immutability.deep_freeze):
#       mutation невозможна — любая попытка TypeError; OHLCV —
#       скаляры float/int, разделяемые замороженной структурой;
#   (2) HistoricalEventDriver._stream_events снимает OHLCV записи
#       отчёта из event.payload["bar"] ТОГО ЖЕ объекта события
#       плана (event_driver.py:500-512); run() передаёт sink'у
#       РОВНО ЭТОТ объект (self._plan, event_driver.py:570);
#   (3) CertifiedProgressionSink передаёт батч в loop.run БЕЗ
#       изменений; SequentialEventLoop -> EventDispatcher.dispatch ->
#       RuntimeInstance.process_event принимают объект как есть
#       (event_loop.py:259, dispatcher.py:207);
#   (4) DispatchOutcome привязан к ЭТОМУ событию полным набором
#       журнальных полей append-only trace (event_certification.py);
#   (5) parity-наблюдение снимается в observe_accepted ПОСЛЕ
#       успешного исхода из ТОГО ЖЕ замороженного payload — если бы
#       payload мог измениться между построением плана и принятием,
#       корреляция зафиксировала бы расхождение (это и есть
#       проверяемое свойство, а не предположение);
#   (6) независимое свидетельство на стороне runtime: committed
#       RuntimeState экземпляра хранит last_bar = принятый payload
#       ["bar"] (instance.py:497-500) — доступно публично через
#       state_payload() и проверяется тестами как перекрёстный
#       свидетель.
#
# РЕШЕНИЕ ВЛАДЕЛЬЦА OD-F1-C01-01 — ACCEPTED, ВАРИАНТ A (Correction
# 02; реестр HE_P16_STAGE_F1_OWNER_DECISION_REGISTER.md): неатомарность
# двух коммитов ПРИНЯТА как архитектурная граница Stage F1; crash-
# window признан допустимым; strict restore обязан обнаруживать
# рассогласование и завершаться fail-closed; автоматическое
# восстановление/исправление/догоняющее продвижение carrier и
# молчаливое принятие несовпадающих состояний ЗАПРЕЩЕНЫ; атомарность
# НЕ заявляется. Будущий durable persistence обязан сохранять пару
# (RuntimeInstance, carrier state) одной согласованной записью.
#
# ЧЕСТНЫЕ ГРАНИЦЫ F1 (не выдавать за большее):
#   * контур ведёт СОБСТВЕННЫЙ контейнер состояния на публичных классах
#     H.3 (RuntimeState) с РОВНО ОДНИМ block_instance_id, принадлежащим
#     контуру (F0-AR-3); состояние ЖИВОГО RuntimeInstance не
#     модифицируется (для этого потребовались бы production block
#     executor и изменение Definition — вне скоупа F1);
#   * МОДЕЛЬ КОММИТОВ (Correction 01, замечание 1 — честно, без
#     завышения): коммит реального RuntimeInstance выполняется ВНУТРИ
#     SequentialEventLoop.run (dispatcher -> process_event ->
#     self._state = new_state, instance.py:519), коммит контура — в
#     observe_accepted ПОСЛЕ возврата loop.run: ДВА ОТДЕЛЬНЫХ коммита
#     РАЗНЫХ контейнеров. Атомарность МЕЖДУ ними НЕ обеспечивается и в
#     границах F1 не может быть обеспечена: (а) обращение порядка
#     невозможно — сертификация F0-OD-B требует доказанного факта
#     принятия (запись append-only журнала появляется только после
#     коммита экземпляра); (б) встраивание коммита контура в коммит
#     экземпляра требует изменения защищённой архитектуры H.3
#     (production block executor / Definition — вне скоупа F1; см.
#     GAP-F1-C01-01, OD-F1-C01-01). Терминация в окне оставляет
#     экземпляр впереди контура ровно на одно событие (направление
#     единственно возможное); живой процесс синхронизируется
#     завершением observe_accepted, а на границе долговечности
#     рассогласование пары снапшотов владельца обнаруживается
#     fail-closed зеркалом курсора строгого restore
#     (CONTOUR_RESTORE_CURSOR_MISMATCH, оба направления;
#     доказательства: test_stage_f1_correction01_audit.py, сценарии
#     рестарта A/B и reverse-direction; продолжение
#     test_stage_f1_correction02_decision_a.py — контракт
#     OD-F1-C01-01 вариант A: без auto-repair, без догоняющего
#     продвижения, без молчаливого принятия);
#   * PositionContextWiring НЕ подключается, composition root НЕ
#     изменяется (F0-OD-A — отложено на F2), EXECUTION_DISABLED не
#     активируется;
#   * якорь (opened_event_anchor) — явный аргумент сборки контура
#     (identity-привязка носителя, E-77); его семантическая привязка к
#     событию входа в позицию — OD-3/F2, здесь НЕ решается и НЕ
#     кодируется;
#   * контур не следует сбросам (RESET_REQUESTED) — typed refusal
#     (никаких скрытых reset/migration/fallback, OD-10).
#
# ГРАНИЦЫ ИМПОРТА (ТЗ Stage F1 §9; AST-тест): stdlib, strategy_runtime,
#   runtime_orchestration (dispatcher/event_loop), exit_contracts
#   (carriers/state_document), historical_engine.event_certification
#   (единственный импортёр producer'а), historical_engine.event_driver
#   (только EventDriverInputError для протокола sink). ЗАПРЕЩЕНЫ:
#   decision_engine, decision_stream, signal_interpretation, risk_gate,
#   virtual_position, virtual_execution, exit_glue, audit_ledger,
#   execution_audit_glue, historical_engine.virtual_integration,
#   брокерские/сетевые модули, clock/random, environment.
#
# БЕЗОПАСНОСТЬ: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
#   NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION. Детерминизм:
#   без wall-clock, случайности, сети.

from __future__ import annotations

import hashlib  # Correction 03: самоподтверждение parity-наблюдения (AST-allowlist расширен явно)
import json     # Correction 03: каноническая сериализация payload дайджеста

from typing import Any, Mapping, Optional, Sequence, Tuple

from runtime_orchestration.dispatcher import DispatchOutcome
from runtime_orchestration.event_loop import EventLoopResult, \
    SequentialEventLoop

from exit_contracts.carriers import (
    BAR_PROGRESSION_STATE_SCHEMA_VERSION,
    EVENT_TYPE_BAR_CLOSED,
    BarProgressionCodec,
    BarProgressionState,
    CertifiedAcceptedEvent,
)
from exit_contracts.state_document import StateDocument, StateDocumentCodec

from historical_engine.event_certification import certify_accepted_bar_closed
from historical_engine.event_driver import EventDriverInputError

from strategy_runtime.events import (InvalidEvent, RuntimeEvent,
                                     RuntimeEventType,
                                     validate_bar_payload)
from strategy_runtime.instance import RuntimeInstance
from strategy_runtime.state import (
    RuntimeState,
    build_snapshot_envelope,
    rebuild_state_from_payload,
    validate_snapshot_envelope,
)

__all__ = [
    "CARRIER_INTEGRATION_REASON_CODES",
    "CarrierIntegrationError",
    "CorrelationMismatchError",
    "AcceptedBarParity",
    "BarProgressionCarrierRuntime",
    "CertifiedProgressionSink",
    "correlate_delivery_report",
    "restore_trusted_parity",
]


# --- типизированные отказы контура (fail-closed) ---------------------------------

CARRIER_INTEGRATION_REASON_CODES = (
    "CONTOUR_BLOCK_INSTANCE_ID_INVALID",
    "CONTOUR_INSTANCE_NOT_RUNTIME_INSTANCE",
    "CONTOUR_STREAM_EPOCH_INVALID",
    "CONTOUR_STREAM_EPOCH_MISMATCH",
    "CONTOUR_INSTRUMENT_MISMATCH",
    "CONTOUR_SEQUENCE_CONTINUITY_MISMATCH",
    "CONTOUR_RESET_NOT_SUPPORTED",
    "CONTOUR_RESTORE_STATUS_UNSUPPORTED",
    "CONTOUR_RESTORE_IDENTITY_MISMATCH",
    "CONTOUR_RESTORE_STREAM_EPOCH_MISMATCH",
    "CONTOUR_RESTORE_CURSOR_MISMATCH",
    "SINK_BATCH_NOT_SINGLETON",
    "SINK_EVENT_NOT_RUNTIME_EVENT",
    "SINK_EVENT_LOOP_INVALID",
    "SINK_OUTCOME_SHAPE_INVALID",
    "SINK_UNBOUND_INSTANCE",
    "CORRELATION_REPORT_NOT_DELIVERED",
    "CORRELATION_REPORT_COUNTS_INCONSISTENT",
    "CORRELATION_RUN_MISMATCH",
    "CORRELATION_STREAM_EPOCH_MISMATCH",
    "CORRELATION_CERTIFICATES_VS_RECORDS_MISMATCH",
    "CORRELATION_PAYLOAD_MISMATCH",
    "CORRELATION_PARITY_COVERAGE_MISMATCH",
    "CORRELATION_PROGRESSION_MISMATCH",
    "PARITY_PAYLOAD_INVALID",
    # Correction 03 — подлинность parity-наблюдения (closed dict расширен,
    # прежние коды без изменений):
    "PARITY_TRUST_TOKEN_INVALID",
    "PARITY_PROVENANCE_INVALID",
    "PARITY_OBSERVATION_UNTRUSTED",
    "PARITY_INTEGRITY_MISMATCH",
    "PARITY_RESTORE_SHAPE_INVALID",
    "PARITY_RESTORE_INTEGRITY_MISMATCH",
    # Correction 03R — runtime witness, авторитетный журнал, identity
    # сертификатов, ноль сравнений (closed dict расширен, прежние коды
    # без изменений):
    "PARITY_RUNTIME_WITNESS_MISMATCH",
    "CORRELATION_LAST_BAR_WITNESS_MISMATCH",
    "CORRELATION_CERTIFICATE_CARRIER_MISMATCH",
    "CORRELATION_PARITY_JOURNAL_MISMATCH",
    "CORRELATION_NO_PARITY_COMPARISON",
)


class CarrierIntegrationError(Exception):
    """Отказ контура носителя (fail-closed; документ и состояние не
    изменяются). reason_code — из закрытого словаря; refusal никогда
    не превращается в False/None/0/truthiness (ТЗ §6.2)."""

    def __init__(self, message: str, *, reason_code: str) -> None:
        if reason_code not in CARRIER_INTEGRATION_REASON_CODES:
            raise ValueError(
                f"reason_code {reason_code!r} вне закрытого словаря "
                "CARRIER_INTEGRATION_REASON_CODES (fail-closed)")
        super().__init__(message)
        self.reason_code = reason_code


class CorrelationMismatchError(CarrierIntegrationError):
    """Пост-фактум сверка не сошлась: лента сертификации != принятый
    поток DeliveryReport/состояние носителя (parity-нарушение)."""


def _fail(reason_code: str, detail: str) -> CarrierIntegrationError:
    return CarrierIntegrationError(
        f"carrier integration: {reason_code}: {detail}",
        reason_code=reason_code)


# --- payload parity: ДОВЕРЕННОЕ наблюдение принятого payload (Correction 03) ------

# Сравниваемые OHLCV-поля (ровно пять; порядок фиксирован).
_PARITY_FIELDS = ("open", "high", "low", "close", "volume")

# Полное provenance-наблюдение (Correction 03): идентификация источника
# наблюдения — все шесть identity-полей, взятые ТОЛЬКО из реальных
# объектов доверенного пути (RuntimeEvent + DispatchOutcome), ни одно из
# которых не поставляется вызывающим кодом.
_PARITY_PROVENANCE_FIELDS = ("event_id", "sequence_number",
                             "runtime_instance_id", "execution_run_id",
                             "instrument_id", "stream_epoch")

# Версия схемы сериализованной формы наблюдения (restore_trusted_parity).
ACCEPTED_BAR_PARITY_SCHEMA_VERSION = "accepted_bar_parity_v1"

_SERIALIZED_PARITY_KEYS = frozenset(
    ("schema_version",) + _PARITY_PROVENANCE_FIELDS + _PARITY_FIELDS
    + ("integrity_sha256",))


def _finite_number(value: Any) -> bool:
    """Строго число (int/float, bool запрещён), конечное (без
    NaN/±Infinity). Без импортов сверх allowlist: NaN обнаруживается
    самонеравенством, бесконечности — сравнением с float("inf")."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    if value != value:  # NaN
        return False
    return value != float("inf") and value != float("-inf")


def _validated_parity_provenance(
        *, event_id: Any, sequence_number: Any,
        runtime_instance_id: Any, execution_run_id: Any,
        instrument_id: Any, stream_epoch: Any) -> "dict[str, Any]":
    """Строгая валидация provenance-полей наблюдения (Correction 03).

    Поля приходят ТОЛЬКО из реальных объектов доверенного пути; проверка
    типов — defensive-глубина (fail-closed: частично валидного
    наблюдения не существует)."""
    for name, value in (("event_id", event_id),
                        ("runtime_instance_id", runtime_instance_id),
                        ("execution_run_id", execution_run_id),
                        ("instrument_id", instrument_id)):
        if not isinstance(value, str) or not value.strip():
            raise _fail(
                "PARITY_PROVENANCE_INVALID",
                f"provenance['{name}']: ожидается непустая строка; "
                f"получено {value!r}")
    for name, value in (("sequence_number", sequence_number),
                        ("stream_epoch", stream_epoch)):
        if isinstance(value, bool) or not isinstance(value, int) or \
                value < 1:
            raise _fail(
                "PARITY_PROVENANCE_INVALID",
                f"provenance['{name}']: ожидается int >= 1 (bool "
                f"запрещён); получено {value!r}")
    return {
        "event_id": event_id,
        "sequence_number": sequence_number,
        "runtime_instance_id": runtime_instance_id,
        "execution_run_id": execution_run_id,
        "instrument_id": instrument_id,
        "stream_epoch": stream_epoch,
    }


def _parity_integrity_payload(
        provenance: "Mapping[str, Any]",
        ohlcv: "Mapping[str, Any]") -> "dict[str, Any]":
    """Канонический payload самоподтверждения (Correction 03):
    схема + полное provenance + все пять OHLCV. Детерминирован."""
    payload: "dict[str, Any]" = {
        "schema_version": ACCEPTED_BAR_PARITY_SCHEMA_VERSION}
    payload.update({field: provenance[field]
                    for field in _PARITY_PROVENANCE_FIELDS})
    payload.update({field: ohlcv[field] for field in _PARITY_FIELDS})
    return payload


def _parity_integrity_sha256(payload: "Mapping[str, Any]") -> str:
    """Дайджест самоподтверждения: sha256 канонического JSON (sort_keys,
    компактные разделители; allow_nan=False — NaN/Inf в payload
    невозможны по построению). Это ОТПЕЧАТОК самосогласованности
    содержимого, а НЕ криптографическая подпись: секрета не существует,
    защита действует в рамках штатного публичного API (см. честную
    границу в шапке модуля)."""
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=True,
                           separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class _ParityTrustToken:
    """Приватный маркер доверия (Correction 03): экземпляр существует
    РОВНО один — приватная константа модуля; имя класса не экспортируется
    (__all__ его не содержит). Свежий экземпляр, созданный извне, токеном
    НЕ является (проверка identity в конструкторе наблюдения)."""

    __slots__ = ()


_PARITY_TRUST_TOKEN = _ParityTrustToken()


class AcceptedBarParity:
    """ДОВЕРЕННОЕ иммутабельное наблюдение payload ОДНОГО ПРИНЯТОГО
    BAR_CLOSED события (Correction 02; усилено Correction 03).

    МОДЕЛЬ ПОДЛИННОСТИ (Correction 03):
      * сборка ТОЛЬКО приватной фабрикой _accepted_bar_parity — из
        payload объекта RuntimeEvent, фактически обработанного runtime,
        ПОСЛЕ успешного DispatchOutcome и успешной сертификации
        (вызывается в observe_accepted); альтернативных источников нет:
        ни отчёт, ни caller-supplied значения не принимаются;
      * публичный конструктор ЗАКРЫТ: обязательный аргумент trust —
        приватный токен модуля; любой внешний вызов -> typed refusal
        PARITY_TRUST_TOKEN_INVALID (произвольный объект «с правильными
        цифрами» создать через штатный API невозможно);
      * полное provenance (шесть identity-полей) — только из реальных
        объектов: event_id/sequence_number/execution_run_id/
        instrument_id/stream_epoch из RuntimeEvent,
        runtime_instance_id из DispatchOutcome;
      * значения — RAW значения замороженного payload["bar"] (без
        округления/допусков/нормализации);
      * самоподтверждение: integrity_sha256 — детерминированный дайджест
        канонического payload ВСЕХ полей; корреляция пересчитывает
        дайджест при каждой сверке — ин-плейс мутация любого поля
        (включая обход __setattr__ через object.__setattr__) обнаруживается
        fail-closed PARITY_INTEGRITY_MISMATCH;
      * иммутабельность: __slots__ без __dict__, __setattr__/__delattr__
        отказывают (AttributeError), свойства read-only; backing
        storage как отдельного изменяемого объекта НЕ существует
        (значения — иммутабельные скаляры внутри иммутабельного
        объекта);
      * сериализованная форма as_dict() (полное provenance + дайджест)
        восстанавливается ТОЛЬКО через restore_trusted_parity —
        пересчёт дайджеста обязателен (произвольные восстановленные
        данные не доверяются).

    Сегментная семантика совпадает с certification_log: строгий restore
    начинает ленту заново (наблюдения прежних сегментов конкатенирует
    владелец — те же правила, что для ленты сертификатов); после
    рестарта процесс не обязан держать прежние объекты Python:
    конкатенация выполняется по сериализованным формам через
    restore_trusted_parity.
    """

    __slots__ = ("_trust", "_event_id", "_sequence_number",
                 "_runtime_instance_id", "_execution_run_id",
                 "_instrument_id", "_stream_epoch",
                 "_open", "_high", "_low", "_close", "_volume",
                 "_integrity_sha256")

    def __init__(self, *, trust: Any, event_id: str,
                 sequence_number: int, runtime_instance_id: str,
                 execution_run_id: str, instrument_id: str,
                 stream_epoch: int, open: float, high: float,
                 low: float, close: float, volume: float) -> None:
        # 1) ЗАКРЫТАЯ СБОРКА: только приватный токен доверия модуля.
        if trust is not _PARITY_TRUST_TOKEN:
            raise _fail(
                "PARITY_TRUST_TOKEN_INVALID",
                "AcceptedBarParity может быть создан ТОЛЬКО доверенной "
                "фабрикой контура (приватный токен доверия); "
                f"передан токен {type(trust).__name__} — внешнее "
                "конструирование наблюдения запрещено (Correction 03)")
        # 2) provenance — строгая валидация (defensive-глубина; в
        #    доверенном пути поля приходят из реальных объектов).
        provenance = _validated_parity_provenance(
            event_id=event_id, sequence_number=sequence_number,
            runtime_instance_id=runtime_instance_id,
            execution_run_id=execution_run_id,
            instrument_id=instrument_id, stream_epoch=stream_epoch)
        # 3) OHLCV — строго числа, конечные, bool запрещён.
        ohlcv: "dict[str, Any]" = {}
        for field, value in (("open", open), ("high", high),
                             ("low", low), ("close", close),
                             ("volume", volume)):
            if not _finite_number(value):
                raise _fail(
                    "PARITY_PAYLOAD_INVALID",
                    f"payload['bar']['{field}']={value!r} — не конечное "
                    "число (bool/NaN/Inf/не-число запрещены)")
            ohlcv[field] = value
        # 4) дайджест самоподтверждения по ВСЕМ полям.
        integrity = _parity_integrity_sha256(
            _parity_integrity_payload(provenance, ohlcv))
        # 5) иммутабельная сборка (минуя охраняемый __setattr__).
        object.__setattr__(self, "_trust", trust)
        for field in _PARITY_PROVENANCE_FIELDS:
            object.__setattr__(self, f"_{field}", provenance[field])
        for field in _PARITY_FIELDS:
            object.__setattr__(self, f"_{field}", ohlcv[field])
        object.__setattr__(self, "_integrity_sha256", integrity)

    # --- охрана иммутабельности (Correction 03) -----------------------------------

    def __setattr__(self, name: str, value: Any) -> None:
        raise AttributeError(
            f"AcceptedBarParity иммутабельно (Correction 03): запись "
            f"{name!r} запрещена; наблюдение создаётся только "
            "доверенной фабрикой контура")

    def __delattr__(self, name: str) -> None:
        raise AttributeError(
            f"AcceptedBarParity иммутабельно (Correction 03): удаление "
            f"{name!r} запрещено")

    # --- read-only доступ -----------------------------------------------------------

    @property
    def event_id(self) -> str:
        return self._event_id

    @property
    def sequence_number(self) -> int:
        return self._sequence_number

    @property
    def runtime_instance_id(self) -> str:
        return self._runtime_instance_id

    @property
    def execution_run_id(self) -> str:
        return self._execution_run_id

    @property
    def instrument_id(self) -> str:
        return self._instrument_id

    @property
    def stream_epoch(self) -> int:
        return self._stream_epoch

    @property
    def open(self) -> float:
        return self._open

    @property
    def high(self) -> float:
        return self._high

    @property
    def low(self) -> float:
        return self._low

    @property
    def close(self) -> float:
        return self._close

    @property
    def volume(self) -> float:
        return self._volume

    @property
    def integrity_sha256(self) -> str:
        """Дайджест самоподтверждения (Correction 03; публично для
        диагностики и round-trip проверки сериализованной формы)."""
        return self._integrity_sha256

    def provenance_payload(self) -> "dict[str, Any]":
        """Полное provenance-представление (шесть identity-полей)."""
        return {field: getattr(self, field)
                for field in _PARITY_PROVENANCE_FIELDS}

    def as_dict(self) -> "dict[str, Any]":
        """JSON-совместимая сериализованная форма (Correction 03:
        схема + полное provenance + OHLCV + дайджест); восстанавливается
        ТОЛЬКО через restore_trusted_parity."""
        payload = _parity_integrity_payload(
            self.provenance_payload(),
            {field: getattr(self, field) for field in _PARITY_FIELDS})
        payload["integrity_sha256"] = self._integrity_sha256
        return payload

    def __eq__(self, other: Any) -> bool:
        if not isinstance(other, AcceptedBarParity):
            return NotImplemented
        return self.as_dict() == other.as_dict()

    def __hash__(self) -> int:
        return hash((self._event_id, self._sequence_number,
                     self._runtime_instance_id, self._execution_run_id,
                     self._instrument_id, self._stream_epoch,
                     self._open, self._high, self._low,
                     self._close, self._volume, self._integrity_sha256))

    def __repr__(self) -> str:
        return (f"AcceptedBarParity(event_id={self._event_id!r}, "
                f"sequence_number={self._sequence_number})")


def _validated_parity_bar_values(*, event_id: str,
                                 payload: Any) -> "dict[str, Any]":
    """Defensive-валидация payload принятого BAR_CLOSED события.

    Защитная глубина: структура payload повторно проверяется ШТАТНЫМ
    публичным валидатором H.3 validate_bar_payload (тем же, которым
    событие проверялось на сборке — никакой дублирующей логики и
    никакого ослабления); любое нарушение — typed refusal
    PARITY_PAYLOAD_INVALID (для реально принятого BAR_CLOSED недостижимо
    по контракту сборки H.3, но fail-closed обязан существовать и в
    defensive-слое). Выделена отдельной функцией (Correction 03R),
    чтобы defensive-тесты могли проверять её напрямую на синтетических
    носителях payload ([FIXTURE]): H.3 запрещает сборку RuntimeEvent с
    некорректным payload, поэтому через реальное событие этот слой
    недостижим."""
    if not isinstance(payload, Mapping) or "bar" not in payload:
        raise _fail(
            "PARITY_PAYLOAD_INVALID",
            f"событие {event_id!r}: payload без 'bar' — "
            "контракт BAR_CLOSED нарушен (fail-closed; для события, "
            "прошедшего сборку H.3, недостижимо)")
    bar = payload["bar"]
    try:
        validate_bar_payload(bar, "parity.bar")
    except InvalidEvent as exc:
        raise _fail(
            "PARITY_PAYLOAD_INVALID",
            f"событие {event_id!r}: штатный валидатор H.3 "
            f"отклонил payload['bar'] ({exc})") from exc
    values: "dict[str, Any]" = {}
    for field in _PARITY_FIELDS:
        value = bar[field]
        if not _finite_number(value):
            raise _fail(
                "PARITY_PAYLOAD_INVALID",
                f"событие {event_id!r}: payload['bar']['{field}']"
                f"={value!r} — не конечное число (bool/NaN/Inf запрещены)")
        values[field] = value
    return values


def _accepted_bar_parity(event: Any, outcome: Any) -> AcceptedBarParity:
    """ДОВЕРЕННАЯ фабрика parity-наблюдения (Correction 03; усилено
    Correction 03R).

    Источник — РОВНО payload объекта события, обработанного runtime
    (заморожен на сборке H.3; см. цепочку доказательства в шапке
    модуля). Provenance — ТОЛЬКО из реальных объектов доверенного пути:
    event_id/sequence_number/execution_run_id/instrument_id/stream_epoch
    из RuntimeEvent, runtime_instance_id из DispatchOutcome; никаких
    caller-supplied identity. CORRECTION 03R: типовые гварды
    (RuntimeEvent/DispatchOutcome) выполняются В САМОЙ фабрике (а не
    только в observe_accepted) — прямая приватная сборка наблюдения с
    синтетическим носителем payload отказывает типизированным refusal
    (повышение стоимости обхода T2.5; честная граница слоя 3 —
    документирована в шапке модуля). Defensive-валидация payload —
    _validated_parity_bar_values (та же семантика
    PARITY_PAYLOAD_INVALID).
    """
    if not isinstance(event, RuntimeEvent):
        raise _fail(
            "SINK_EVENT_NOT_RUNTIME_EVENT",
            f"event: ожидается RuntimeEvent (контракт H.3); получено "
            f"{type(event).__name__} — наблюдение строится ТОЛЬКО из "
            "реального события доверенного пути (Correction 03R)")
    if not isinstance(outcome, DispatchOutcome):
        raise _fail(
            "SINK_OUTCOME_SHAPE_INVALID",
            f"outcome: ожидается DispatchOutcome (H.5); получено "
            f"{type(outcome).__name__} — provenance['runtime_instance_"
            "id'] берётся ТОЛЬКО из реального исхода (Correction 03R)")
    values = _validated_parity_bar_values(
        event_id=event.event_id, payload=event.payload)
    return AcceptedBarParity(
        trust=_PARITY_TRUST_TOKEN,
        event_id=event.event_id,
        sequence_number=event.sequence_number,
        runtime_instance_id=outcome.runtime_instance_id,
        execution_run_id=event.execution_run_id,
        instrument_id=event.instrument_id,
        stream_epoch=event.stream_epoch,
        open=values["open"], high=values["high"], low=values["low"],
        close=values["close"], volume=values["volume"])


def restore_trusted_parity(mapping: Mapping[str, Any]) -> AcceptedBarParity:
    """Восстановление сериализованного parity-наблюдения (Correction 03;
    публичный API мульти-сегментного прогона).

    Предназначение: после рестарта процесс НЕ обязан держать прежние
    объекты Python — владелец передаёт между сегментами сериализованные
    формы (AcceptedBarParity.as_dict()); произвольные восстановленные
    данные БЕЗ проверки не доверяются: (1) структура — ровно ожидаемый
    набор ключей, версия схемы, строгие типы (PARITY_RESTORE_SHAPE_
    INVALID); (2) самоподтверждение — дайджест пересчитывается по
    содержимому и обязан совпасть с переданным integrity_sha256
    (PARITY_RESTORE_INTEGRITY_MISMATCH — подмена ЛЮБОГО поля
    сериализованной формы обнаруживается); (3) результат — полноценное
    доверенное наблюдение (создано фабричным путём с приватным токеном),
    которое корреляция всё равно дополнительно сверяет с сертификатом
    позиции (provenance) и записью отчёта (OHLCV).

    Честная граница: как и для живых наблюдений, защита действует в
    рамках штатного API — код, намеренно импортирующий приватные
    примитивы дайджеста, вне модели доверия (см. шапку модуля)."""
    if not isinstance(mapping, Mapping):
        raise _fail(
            "PARITY_RESTORE_SHAPE_INVALID",
            f"restore: ожидается Mapping (сериализованная форма "
            f"as_dict()); получено {type(mapping).__name__}")
    unexpected = set(mapping) - _SERIALIZED_PARITY_KEYS
    missing = _SERIALIZED_PARITY_KEYS - set(mapping)
    if unexpected or missing:
        raise _fail(
            "PARITY_RESTORE_SHAPE_INVALID",
            f"restore: набор ключей сериализованной формы нарушен "
            f"(лишние={sorted(unexpected)}, отсутствующие="
            f"{sorted(missing)})")
    if mapping["schema_version"] != ACCEPTED_BAR_PARITY_SCHEMA_VERSION:
        raise _fail(
            "PARITY_RESTORE_SHAPE_INVALID",
            f"restore: schema_version {mapping['schema_version']!r} != "
            f"{ACCEPTED_BAR_PARITY_SCHEMA_VERSION!r}")
    stored_digest = mapping["integrity_sha256"]
    if not isinstance(stored_digest, str) or len(stored_digest) != 64 \
            or any(char not in "0123456789abcdef" for char in
                   stored_digest):
        raise _fail(
            "PARITY_RESTORE_SHAPE_INVALID",
            f"restore: integrity_sha256 {stored_digest!r} — ожидается "
            "hex64-строка")
    try:
        provenance = _validated_parity_provenance(
            event_id=mapping["event_id"],
            sequence_number=mapping["sequence_number"],
            runtime_instance_id=mapping["runtime_instance_id"],
            execution_run_id=mapping["execution_run_id"],
            instrument_id=mapping["instrument_id"],
            stream_epoch=mapping["stream_epoch"])
    except CarrierIntegrationError as exc:
        # Контракт restore: ЛЮБОЕ нарушение структуры/типов
        # сериализованной формы — PARITY_RESTORE_SHAPE_INVALID.
        raise _fail(
            "PARITY_RESTORE_SHAPE_INVALID",
            f"restore: provenance сериализованной формы некорректен "
            f"({exc})") from exc
    ohlcv: "dict[str, Any]" = {}
    for field in _PARITY_FIELDS:
        value = mapping[field]
        if not _finite_number(value):
            raise _fail(
                "PARITY_RESTORE_SHAPE_INVALID",
                f"restore: поле '{field}'={value!r} — не конечное число "
                "(bool/NaN/Inf/не-число запрещены)")
        ohlcv[field] = value
    recomputed = _parity_integrity_sha256(
        _parity_integrity_payload(provenance, ohlcv))
    if stored_digest != recomputed:
        raise _fail(
            "PARITY_RESTORE_INTEGRITY_MISMATCH",
            f"restore: дайджест содержимого {recomputed!r} != переданному "
            f"{stored_digest!r} — сериализованная форма подменена или "
            "повреждена (fail-closed)")
    return AcceptedBarParity(
        trust=_PARITY_TRUST_TOKEN,
        event_id=provenance["event_id"],
        sequence_number=provenance["sequence_number"],
        runtime_instance_id=provenance["runtime_instance_id"],
        execution_run_id=provenance["execution_run_id"],
        instrument_id=provenance["instrument_id"],
        stream_epoch=provenance["stream_epoch"],
        open=ohlcv["open"], high=ohlcv["high"], low=ohlcv["low"],
        close=ohlcv["close"], volume=ohlcv["volume"])


# --- контур носителя одного runtime instance -------------------------------------

# Защищённые внутренние поля контура (Correction 03R, B-4): обычное
# присваивание извне отказывает (охрана __setattr__). ВНУТРЕННИЕ записи
# выполняются object.__setattr__ ТОЛЬКО в контролируемых точках
# (сборка, транзакционный коммит observe, строгий restore). Честная
# граница: технически возможный обход слоя 3 (object.__setattr__) не
# блокируется — он обнаруживается на корреляции проверками подлинности
# наблюдений (токен/дайджест/provenance) и соответствия лент живому
# авторитетному журналу (см. шапку модуля).
_CARRIER_PROTECTED_ATTRS = frozenset((
    "_block_instance_id", "_instance", "_stream_epoch", "_instrument_id",
    "_execution_run_id", "_runtime_instance_id", "_anchor", "_document",
    "_state", "_certificates", "_parity",
))


class BarProgressionCarrierRuntime:
    """Контур Stage E носителя закрытой bar-прогрессии для ОДНОГО
    runtime instance (F0-AR-3: block_instance_id принадлежит контуру).

    Документ носителя живёт в RuntimeState.blocks[block_instance_id]
    (публичный storage-слой H.3); каждый ПРИНЯТЫЙ реальным runtime
    event коммитится через RuntimeState.with_committed_event ВМЕСТЕ с
    текущей persisted-формой документа (атомарная согласованность
    «событие <-> carrier state», прецедент Stage E S-23). Инкремент
    прогрессии — ТОЛЬКО BarProgressionCodec.advance с сертификатом
    доверенного producer'а; правила Stage E не изменяются (identity,
    идемпотентность, gaps, out-of-order, typed refusal).

    CORRECTION 03R: parity_log — ЕДИНСТВЕННЫЙ авторитетный источник
    parity-журнала; прямая перезапись внутренних лент/состояний
    контура обычным присваиванием отказывает (охрана __setattr__
    защищённых полей — слой 1/2; обход слоя 3 обнаруживается на
    корреляции). BAR_CLOSED наблюдается ТОЛЬКО при подтверждении
    RUNTIME WITNESS'ом (committed-состояние привязанного экземпляра
    доказывает факт обработки ИМЕННО этого события с ИМЕННО этим
    payload — закрытие B-5; см. _verify_runtime_witness).

    Restore — строгий (OD-10): validate_snapshot_envelope (tamper ->
    StateIntegrityError), равенство identity конверта identity
    привязанного экземпляра, rebuild_state_from_payload, строгий
    BarProgressionCodec.restore с ПОЛНЫМ expected_* набором; никаких
    миграций/repair/reset-fallback.
    """

    def __setattr__(self, name: str, value: Any) -> None:
        if name in _CARRIER_PROTECTED_ATTRS:
            raise AttributeError(
                f"BarProgressionCarrierRuntime: запись {name!r} запрещена "
                "(Correction 03R: внутреннее состояние контура — "
                "авторитетный источник лент сертификации/parity; "
                "внешняя перезапись journals/state отказывает; "
                "изменение возможно только штатными методами контура)")
        object.__setattr__(self, name, value)

    def __init__(self, *, block_instance_id: str, instance: RuntimeInstance,
                 stream_epoch: int,
                 opened_event_anchor: Mapping[str, Any]) -> None:
        """Сборка контура: build_initial с полной identity привязанного
        РЕАЛЬНОГО RuntimeInstance и явным якорем.

        block_instance_id — идентификатор блока-владельца носителя
        (неизменяемая identity контура); instance — реальный экземпляр
        H.3 (источник identity; обработку событий ведёт штатный
        dispatcher, контур состояние экземпляра не модифицирует);
        stream_epoch — ожидаемый поток событий (int >= 1; проверяется
        на каждом событии; сбросы контуром не отслеживаются);
        opened_event_anchor — {"event_id", "sequence_number"} якоря
        входа (E-77; семантика входа — OD-3/F2, здесь не решается).
        """
        if not isinstance(block_instance_id, str) or \
                not block_instance_id.strip():
            raise _fail(
                "CONTOUR_BLOCK_INSTANCE_ID_INVALID",
                f"block_instance_id: ожидается непустая строка; "
                f"получено {block_instance_id!r}")
        if not isinstance(instance, RuntimeInstance):
            raise _fail(
                "CONTOUR_INSTANCE_NOT_RUNTIME_INSTANCE",
                f"instance: ожидается RuntimeInstance (H.3); получено "
                f"{type(instance).__name__}")
        if isinstance(stream_epoch, bool) or \
                not isinstance(stream_epoch, int) or stream_epoch < 1:
            raise _fail(
                "CONTOUR_STREAM_EPOCH_INVALID",
                f"stream_epoch: ожидается int >= 1; получено "
                f"{stream_epoch!r}")
        # Внутренние записи защищённых полей — ТОЛЬКО через
        # object.__setattr__ (охрана __setattr__, Correction 03R).
        object.__setattr__(self, "_block_instance_id", block_instance_id)
        object.__setattr__(self, "_instance", instance)
        object.__setattr__(self, "_stream_epoch", stream_epoch)
        object.__setattr__(self, "_instrument_id", instance.instrument_id)
        object.__setattr__(self, "_execution_run_id",
                           instance.execution_run_id)
        object.__setattr__(self, "_runtime_instance_id",
                           instance.runtime_instance_id)
        object.__setattr__(self, "_anchor", dict(opened_event_anchor))
        # Stage E carrier: build_initial с полной identity (НЕИЗМЕНЁННЫЙ
        # контракт; валидация якоря и identity — внутри носителя).
        document: StateDocument = BarProgressionCodec.build_initial(
            block_instance_id=block_instance_id,
            runtime_instance_id=self._runtime_instance_id,
            execution_run_id=self._execution_run_id,
            instrument_id=self._instrument_id,
            stream_epoch=stream_epoch,
            opened_event_anchor=opened_event_anchor,
        )
        object.__setattr__(self, "_document", document)
        # Собственный контейнер состояния на ПУБЛИЧНОМ классе H.3:
        # РОВНО ОДИН блок-владелец (integrity_check зафиксирует состав).
        state = RuntimeState(
            state_version=1,
            event_stream_epoch=stream_epoch,
            block_states={block_instance_id:
                          BarProgressionCodec.persist(document)},
        )
        state.integrity_check((block_instance_id,), (block_instance_id,))
        object.__setattr__(self, "_state", state)
        # Лента сертификации (пустая на сборке; тип: Tuple[CertifiedAcceptedEvent, ...]).
        object.__setattr__(self, "_certificates", ())
        # Лента parity-наблюдений payload принятых BAR_CLOSED (Correction
        # 02; 1:1 с лентой сертификации, сегментная семантика — см.
        # parity_log; тип: Tuple[AcceptedBarParity, ...]).
        object.__setattr__(self, "_parity", ())

    # --- read-only представления ---------------------------------------------------

    @property
    def block_instance_id(self) -> str:
        return self._block_instance_id

    @property
    def runtime_instance_id(self) -> str:
        return self._runtime_instance_id

    @property
    def execution_run_id(self) -> str:
        return self._execution_run_id

    @property
    def instrument_id(self) -> str:
        return self._instrument_id

    @property
    def stream_epoch(self) -> int:
        return self._stream_epoch

    @property
    def certification_log(self) -> "Tuple[CertifiedAcceptedEvent, ...]":
        """Лента сертификатов, выданных ЭТИМ контуром в порядке
        сертификации (после restore журнал начинается заново: восстановленный
        payload несёт счётчик и provenance последнего инкремента, но не
        runtime-объекты прежних сертификатов)."""
        return tuple(self._certificates)

    @property
    def parity_log(self) -> "Tuple[AcceptedBarParity, ...]":
        """Лента ДОВЕРЕННЫХ parity-наблюдений payload принятых
        BAR_CLOSED событий (Correction 02; усилено Correction 03) в
        порядке принятия; ПОЗИЦИОННО 1:1 с certification_log (каждый
        сертификат обязан иметь ровно одно наблюдение — снимаются в
        одном observe_accepted доверенной фабрикой контура). Сегментная
        семантика как у certification_log: строгий restore начинает
        ленту заново; для мульти-сегментного прогона владелец
        конкатенирует ленты сегментов (те же правила, что и для
        сертификатов) и передаёт их в correlate_delivery_report
        параметром parity_records; после рестарта процесса конкатенация
        выполняется по сериализованным формам (as_dict) через
        restore_trusted_parity — произвольные восстановленные данные
        не доверяются."""
        return tuple(self._parity)

    def state_payload(self) -> Mapping[str, Any]:
        """Read-only canonical payload контейнерного состояния
        (публичный RuntimeState.payload; для диагностики/parity)."""
        return self._state.payload()

    def state_sha256(self) -> str:
        """Детерминированный отпечаток контейнерного состояния."""
        return self._state.state_sha256()

    def progression_view(self) -> BarProgressionState:
        """Read-only представление прогрессии ЧЕРЕЗ СТРОГИЙ restore
        текущей storage-формы (каждый вызов заново доказывает, что
        живой block state реставрируем с полной identity)."""
        return BarProgressionCodec.restore(
            self._state.block_states[self._block_instance_id],
            expected_block_instance_id=self._block_instance_id,
            expected_runtime_instance_id=self._runtime_instance_id,
            expected_execution_run_id=self._execution_run_id,
            expected_instrument_id=self._instrument_id,
            expected_stream_epoch=self._stream_epoch,
            expected_opened_event_anchor=self._anchor,
        )

    # --- наблюдение принятых событий -----------------------------------------------

    def observe_accepted(self, *, event: RuntimeEvent,
                         outcome: DispatchOutcome) \
            -> "Optional[CertifiedAcceptedEvent]":
        """Обработка ОДНОГО принятого реальным runtime события.

        Контракт:
          * BAR_CLOSED — сертификация доверенным producer'ом (только
            после успешного DispatchOutcome; отказ producer'а
            пробрасывается как есть — типизированный refusal, никакого
            перевода в False/None/0), parity-наблюдение payload
            ПРИНЯТОГО события (Correction 02: снимается ТОЛЬКО здесь,
            с объекта события, обработанного runtime; никакие
            caller-supplied OHLCV не принимаются), advance НЕИЗМЕНЁННОГО
            Stage E носителя, коммит события и persisted-формы документа
            ОДНИМ with_committed_event (атомарность ВНУТРИ
            контейнерного состояния контура, прецедент S-23). Сам
            этот коммит — ВТОРОЙ из двух (первый — коммит реального
            экземпляра внутри loop.run; окно между ними не атомарно —
            РЕШЕНИЕ ВЛАДЕЛЬЦА OD-F1-C01-01, ВАРИАНТ A ACCEPTED:
            неатомарность принята как граница F1, crash-window
            обнаруживается строгим restore fail-closed; автоматическое
            восстановление/догоняющее продвижение запрещены).
            Возвращает сертификат.
          * другой ПРИНЯТЫЙ тип события — commit состояния БЕЗ
            прогрессии (§6.8.4: не-барные события не двигают
            прогрессию); возвращает None (это НЕ refusal — контракт
            «не-барные события не сертифицируются и не инкрементируют»).
          * отказ (outcome не успешный / kind=="reset") — typed refusal,
            документ и состояние не изменяются.

        Любая ошибка (producer/advance/commit) пробрасывается: caller
        (sink/драйвер) останавливает прогон; частичных коммитов нет.
        """
        if not isinstance(event, RuntimeEvent):
            raise _fail(
                "SINK_EVENT_NOT_RUNTIME_EVENT",
                f"event: ожидается RuntimeEvent; получено "
                f"{type(event).__name__}")
        if not isinstance(outcome, DispatchOutcome):
            raise _fail(
                "SINK_OUTCOME_SHAPE_INVALID",
                f"outcome: ожидается DispatchOutcome; получено "
                f"{type(outcome).__name__}")
        if not outcome.accepted or outcome.reason_code != "OK":
            # Отказанное событие НИКОГДА не продвигает carrier и не
            # коммитится (HE-2-A: прогон останавливается драйвером).
            raise _fail(
                "SINK_OUTCOME_SHAPE_INVALID",
                f"событие {event.event_id!r}: observe_accepted вызван "
                f"для не-accepted исхода (accepted={outcome.accepted!r}, "
                f"reason_code={outcome.reason_code!r}) — отклонённые "
                "события не продвигают carrier")
        if outcome.kind == "reset":
            # Явный отказ (никакого скрытого reset/переноса между
            # эпохами, OD-10); HE-2 не доставляет RESET_REQUESTED.
            raise _fail(
                "CONTOUR_RESET_NOT_SUPPORTED",
                f"событие {event.event_id!r}: accepted kind='reset' — "
                "контур F1 не следует сбросам потока (скрытый reset/"
                "миграция запрещены OD-10); продолжение требует явного "
                "пересобранного контура новой эпохи (owner action)")
        if outcome.kind != "event":
            raise _fail(
                "SINK_OUTCOME_SHAPE_INVALID",
                f"событие {event.event_id!r}: неизвестный kind "
                f"{outcome.kind!r} — fail-closed")
        if event.instrument_id != self._instrument_id:
            raise _fail(
                "CONTOUR_INSTRUMENT_MISMATCH",
                f"событие {event.event_id!r}: instrument_id "
                f"{event.instrument_id!r} != инструмента контура "
                f"{self._instrument_id!r}")
        if event.stream_epoch != self._state.event_stream_epoch:
            raise _fail(
                "CONTOUR_STREAM_EPOCH_MISMATCH",
                f"событие {event.event_id!r}: stream_epoch "
                f"{event.stream_epoch} != потока контура "
                f"{self._state.event_stream_epoch} — перенос состояния "
                "между эпохами запрещён")
        if event.sequence_number != self._state.events_processed + 1:
            # Зеркало инварианта курсора H.3 — инвариант ПОЛНОТЫ
            # НАБЛЮДЕНИЯ контура; семантика Stage E НЕ изменена
            # (Correction 01, замечание 2). Три РАЗНЫХ контракта:
            #   (a) H.3 RuntimeInstance: непрерывность ПРИНЯТОГО потока —
            #       process_event отклоняет событие с sequence_number
            #       != last + 1 (OutOfOrderEvent -> dispatcher ->
            #       H3_REJECTED, instance.py:453-461): gap-события не
            #       доходят до контура через реальную обработку (sink
            #       возвращает отказ драйверу как есть и НЕ наблюдает);
            #   (b) H.3 RuntimeState: integrity_check структурно требует
            #       last_event.sequence_number == events_processed
            #       (state.py:312-318) — коммит gap-события в
            #       контейнерный RuntimeState контура невозможен в
            #       принципе;
            #   (c) Stage E BarProgressionState: gaps РАЗРЕШЕНЫ
            #       (§6.8.2; bar_progression.py:451-452 — «разности
            #       sequence_number НИГДЕ не вычисляются»); носитель
            #       НЕ изменён — контур просто не доходит до gap-пути
            #       носителя, т.к. обязан наблюдать ВЕСЬ принятый поток
            #       (или быть восстановленным на той же точке).
            # Отказ здесь = использование контура с пропуском наблюдения
            # (например, наблюдение только BAR_CLOSED при принятых
            # не-барных событиях): fail-closed В ТОЧКЕ наблюдения с
            # типизированной причиной контура, а не отложенный
            # StateIntegrityError на коммите и не молчаливая
            # рассинхронизация зеркала курсора при restore.
            raise _fail(
                "CONTOUR_SEQUENCE_CONTINUITY_MISMATCH",
                f"событие {event.event_id!r}: sequence_number "
                f"{event.sequence_number} != events_processed + 1 "
                f"({self._state.events_processed + 1}) — контур "
                "пропустил принятые события (fail-closed)")

        certificate: Optional[CertifiedAcceptedEvent] = None
        observation: Optional[AcceptedBarParity] = None
        document = self._document
        if event.event_type is RuntimeEventType.BAR_CLOSED:
            # 1) сертификат — ТОЛЬКО после доказанного принятия
            #    (доверенный producer; отказ пробрасывается как есть).
            certificate = certify_accepted_bar_closed(
                event=event, outcome=outcome, instance=self._instance)
            # 1b) RUNTIME WITNESS (Correction 03R, B-5): committed-
            #     состояние привязанного экземпляра обязано подтвердить
            #     обработку ИМЕННО этого события с ИМЕННО этим payload.
            #     ПОСЛЕ сертификации (порядок: trace-связка исхода ->
            #     payload-связка коммита) и ДО снятия наблюдения:
            #     подмена события при совпадающей trace-identity не
            #     доходит до журнала контура.
            self._verify_runtime_witness(event, bar_payload=True)
            # 1c) parity-наблюдение payload (Correction 02/03): снимается
            #     ТОЛЬКО здесь — с объекта события, фактически
            #     обработанного runtime, ПОСЛЕ успешного исхода,
            #     успешной сертификации и подтверждения runtime
            #     witness'ом; полное provenance — из реальных объектов
            #     (event + outcome); альтернативных источников нет,
            #     публичное конструирование закрыто (Correction 03).
            observation = _accepted_bar_parity(event, outcome)
            # 2) НЕИЗМЕНЁННЫЙ Stage E носитель: правила (identity/
            #    идемпотентность/gaps/out-of-order) — внутри носителя.
            document = BarProgressionCodec.advance(
                self._document, event=certificate)
        else:
            # 1b') RUNTIME WITNESS для НЕ-БАРНЫХ событий (Correction 03R,
            #      self-review): bind ПЯТИ журнальных полей last_event и
            #      курсора экземпляра — observe чужого исхода с другим
            #      event_id/sequence/type/time/source отказывает;
            #      payload не-барного события НЕ сравнивается (не входит
            #      в committed-состояние H.3; GAP-AUD-01), last_bar не
            #      проверяется (не обновляется не-барным событием).
            self._verify_runtime_witness(event, bar_payload=False)

        # 3) атомарный commit: событие + persisted-форма документа
        #    (прецедент S-23; семантика курсора зеркалит H.3).
        session_open = self._state.session_open
        if event.event_type is RuntimeEventType.SESSION_STARTED:
            session_open = True
        elif event.event_type is RuntimeEventType.SESSION_ENDED:
            session_open = False
        last_price = float(event.payload["price"]) \
            if event.event_type is RuntimeEventType.MARKET_DATA_UPDATE \
            else self._state.last_price
        last_bar = dict(event.payload["bar"]) \
            if event.event_type is RuntimeEventType.BAR_CLOSED \
            else self._state.last_bar
        new_state = self._state.with_committed_event(
            event,
            block_updates={self._block_instance_id:
                           BarProgressionCodec.persist(document)},
            new_state_version=self._state.state_version + 1,
            session_open=session_open,
            last_price=last_price,
            last_bar=last_bar,
        )
        new_state.integrity_check(
            (self._block_instance_id,), (self._block_instance_id,))
        # Транзакционность: внутренние ссылки меняются ТОЛЬКО после
        # успешного integrity_check нового состояния (внутренние записи
        # защищённых полей — object.__setattr__, Correction 03R).
        object.__setattr__(self, "_state", new_state)
        object.__setattr__(self, "_document", document)
        if certificate is not None:
            object.__setattr__(self, "_certificates",
                               self._certificates + (certificate,))
            object.__setattr__(self, "_parity",
                               self._parity + (observation,))
        return certificate

    # --- runtime witness (Correction 03R, B-5) -------------------------------------

    def _verify_runtime_witness(self, event: RuntimeEvent,
                                *, bar_payload: bool) -> None:
        """RUNTIME WITNESS (Correction 03R; закрытие B-5): независимое
        свидетельство стороны runtime перед снятием parity-наблюдения и
        (Correction 03R self-review) перед ЛЮБЫМ коммитом контура.

        Committed-состояние ПРИВЯЗАННОГО экземпляра (публичный
        state_payload(); last_event пишется при КАЖДОМ коммите,
        last_bar копируется из payload["bar"] при коммите BAR_CLOSED —
        instance.py:497-508) обязано доказывать, что:
          (1) экземпляр имеет committed-состояние;
          (2) ПОСЛЕДНИЙ коммит экземпляра — ИМЕННО наблюдаемое событие
              ПО ВСЕМ ПЯТИ журнальным полям last_event (Correction
              03R.1; RuntimeState.with_committed_event формирует ровно
              event_id/event_type/event_time/sequence_number/source —
              state.py): каждое поле переданного RuntimeEvent обязано
              совпасть с соответствующим полем last_event; дополнительно
              events_processed == event.sequence_number — witness
              свежий и принадлежит этому событию, а не «похожему»;
              подмена event_type/event_time/source при совпадающих
              event_id/sequence_number отказывается ( Correction 03R
              проверяла только event_id+sequence_number);
          (3) [только BAR_CLOSED] last_bar committed-состояния ==
              payload["bar"] наблюдаемого события по ВСЕМ ПЯТИ OHLCV-
              полям — payload, фактически закоммиченный runtime,
              совпадает с payload, из которого снимается наблюдение.
          Для не-барных событий (3) НЕ применяется и payload-проверка
          НЕ ЗАЯВЛЯЕТСЯ: payload не-барного события не входит в
          committed-состояние H.3 (last_bar не обновляется), поэтому
          witness его не сравнивает. Для не-барных событий witness
          доказывает ТОЛЬКО (1)-(2): подмена ЛЮБОГО из пяти журнальных
          полей и observe чужого исхода того же sequence_number
          отказываются; подмена ТОЛЬКО payload (например price в
          MARKET_DATA_UPDATE) при полностью совпадающих пяти
          журнальных полях witness'ом НЕ обнаруживается — известное
          ограничение, зарегистрировано как GAP-AUD-01
          (HE_P16_STAGE_F1_GAP_REGISTER.md, OPEN / KNOWN LIMITATION).

        Этим для BAR_CLOSED исключается атака B-5: «runtime фактически
        обработал событие с payload A, вызывающий передаёт в
        observe_accepted событие с теми же trace-видимыми полями
        (event_id/sequence/time/source/epoch — certification их
        проверяет), но другим payload B» — сертификация такая пара
        проходит (payload в trace не входит, честная граница H.3), а
        witness отказывает по расхождению payload (3). Для не-барных
        событий witness отказывает только при расхождении журнальных
        полей (2); payload-вариант той же атаки при совпадающих пяти
        полях не детектируется (см. выше; GAP-AUD-01).

        Отказ — typed refusal PARITY_RUNTIME_WITNESS_MISMATCH с точной
        причиной; наблюдение при отказе НЕ строится, состояние контура
        не изменяется.

        ЧЕСТНАЯ ГРАНИЦА (RESEARCH-задание B-5; формулировка уточнена
        документационной правкой интеграции 03R1 — GAP-AUD-01): witness
        доказывает «payload наблюдаемого события == payload последнего
        фактического коммита экземпляра, и этот коммит — то же событие
        по журнальным полям» ТОЛЬКО для BAR_CLOSED — единственного
        типа, чей payload (last_bar) входит в committed-состояние H.3.
        Для не-барных событий равенство payload НЕ доказывается и НЕ
        заявляется (заявляется только связка пяти журнальных полей
        last_event и свежесть курсора). Он НЕ является
        криптографической подписью и не защищает от произвольного
        контроля процесса (слой 3 может подменить внутреннее состояние
        экземпляра — вне модели доверия); для повторных событий с
        ОДИНАКОВЫМ OHLCV, но разными метаданными связку обеспечивает
        ПОЛНЫЙ набор журнальных полей
        (event_id+sequence+time+source) сертификации и witness'а, а не
        равенство значений бара.
        """
        witness = self._instance.state_payload()
        if witness is None:
            raise _fail(
                "PARITY_RUNTIME_WITNESS_MISMATCH",
                f"событие {event.event_id!r}: привязанный экземпляр не "
                "имеет committed-состояния — факт обработки события не "
                "доказан (runtime witness отсутствует; fail-closed)")
        last_event = witness.get("last_event")
        if not isinstance(last_event, Mapping):
            raise _fail(
                "PARITY_RUNTIME_WITNESS_MISMATCH",
                f"событие {event.event_id!r}: committed-состояние "
                "экземпляра без last_event (нет ни одного коммита) — "
                "факт обработки события не доказан (fail-closed)")
        # Correction 03R.1: ПОЛНАЯ связка last_event по ВСЕМ ПЯТИ
        # журнальным полям (authoritative RuntimeState.with_committed_
        # event формирует ровно пять: event_id, event_type, event_time,
        # sequence_number, source — state.py). Проверка только
        # event_id+sequence (Correction 03R) не доказывала
        # соответствие остальных полей: подмена event_type/event_time/
        # source при совпадающих event_id/sequence_number доходила до
        # witness'а нераспознанной. Теперь любое расхождение ЛЮБОГО из
        # пяти полей — typed refusal с именем поля и обоими значениями.
        # События-подделки B при genuinely обработанном A отказываются
        # независимо от того, какие поля подменены.
        for field, event_value in (
                ("event_id", event.event_id),
                ("event_type", event.event_type.value),
                ("event_time", event.event_time),
                ("sequence_number", event.sequence_number),
                ("source", event.source)):
            witness_value = last_event.get(field)
            if witness_value != event_value:
                raise _fail(
                    "PARITY_RUNTIME_WITNESS_MISMATCH",
                    f"событие {event.event_id!r}: поле '{field}' "
                    f"переданного события ({event_value!r}) != last_event "
                    f"последнего коммита экземпляра ({witness_value!r}) "
                    "— последний коммит принадлежит другому событию, "
                    "witness устарел, либо передано подменённое событие "
                    "при совпадающих остальных журнальных полях "
                    "(Correction 03R.1; fail-closed)")
        if witness.get("events_processed") != event.sequence_number:
            raise _fail(
                "PARITY_RUNTIME_WITNESS_MISMATCH",
                f"событие {event.event_id!r}: events_processed "
                f"экземпляра {witness.get('events_processed')!r} != "
                f"sequence_number события {event.sequence_number!r} — "
                "курсор экземпляра не подтверждает обработку этого "
                "события (fail-closed)")
        if not bar_payload:
            return
        witness_last_bar = witness.get("last_bar")
        if not isinstance(witness_last_bar, Mapping):
            raise _fail(
                "PARITY_RUNTIME_WITNESS_MISMATCH",
                f"событие {event.event_id!r}: committed-состояние "
                "экземпляра без last_bar — BAR_CLOSED не коммитился "
                "этим экземпляром (runtime witness отсутствует; "
                "fail-closed)")
        payload = event.payload
        event_bar = payload["bar"] if isinstance(payload, Mapping) \
            else None
        for field in _PARITY_FIELDS:
            witness_value = witness_last_bar.get(field)
            event_value = event_bar.get(field) \
                if isinstance(event_bar, Mapping) else None
            if witness_value != event_value:
                raise _fail(
                    "PARITY_RUNTIME_WITNESS_MISMATCH",
                    f"событие {event.event_id!r}: payload события "
                    f"расходится с committed last_bar экземпляра по "
                    f"полю '{field}': событие {event_value!r} != "
                    f"witness {witness_value!r} — runtime фактически "
                    "обработал ДРУГОЙ payload (подмена события при "
                    "совпадающей trace-identity; B-5; fail-closed)")

    # --- snapshot / strict restore (OD-10) --------------------------------------------

    def snapshot(self) -> Mapping[str, Any]:
        """Snapshot контура: штатный конверт H.3 (build_snapshot_envelope)
        с identity привязанного экземпляра; глубоко заморожен, штамп
        целостности покрывает identity+status+state (tamper ->
        StateIntegrityError при загрузке)."""
        return build_snapshot_envelope(
            self._instance.identity.as_dict(), "ACTIVE", self._state)

    def restore_snapshot(self, envelope: Mapping[str, Any]) -> None:
        """СТРОГИЙ restore контура из snapshot-конверта (без миграций/
        repair/fallback; OD-10).

        Порядок: (1) validate_snapshot_envelope — структура, версия
        схемы, штамп целостности (tamper -> StateIntegrityError);
        (2) статус конверта РОВНО "ACTIVE" (единственный статус, который
        контур пишет); (3) identity конверта == identity привязанного
        экземпляра (включая runtime_instance_id/execution_run_id/
        instrument_id — точное равенство всех полей); (4)
        rebuild_state_from_payload + integrity_check; (5) stream epoch
        восстановленного состояния == ожидаемому потоку контура;
        (5a) зеркало курсора H.3: events_processed/last_event
        восстановленного состояния == живому курсору привязанного
        экземпляра (ловит подмену курсора в пере-штампованном конверте
        и рассинхронизацию контура с экземпляром; в рестарте владелец
        восстанавливает экземпляр из его собственного snapshot'а
        ПЕРВЫМ); (6) строгий BarProgressionCodec.restore storage-формы
        носителя с ПОЛНЫМ expected_* набором (block + carrier identity +
        якорь); (7) StateDocumentCodec.load — документ бит-в-бит.
        Внутреннее состояние заменяется ТОЛЬКО после прохождения всех
        шагов (частичный restore невозможен).
        """
        identity_payload, status, state_payload = \
            validate_snapshot_envelope(envelope)
        if status != "ACTIVE":
            raise _fail(
                "CONTOUR_RESTORE_STATUS_UNSUPPORTED",
                f"restore: lifecycle_status конверта {status!r} != "
                "'ACTIVE' — контур восстанавливается только из "
                "собственных ACTIVE-снимков (fail-closed)")
        if identity_payload != self._instance.identity.as_dict():
            raise _fail(
                "CONTOUR_RESTORE_IDENTITY_MISMATCH",
                "restore: identity конверта не совпадает с identity "
                "привязанного экземпляра (восстановление чужого/"
                "изменённого состояния запрещено)")
        restored_state = rebuild_state_from_payload(
            state_payload,
            (self._block_instance_id,), (self._block_instance_id,))
        restored_state.integrity_check(
            (self._block_instance_id,), (self._block_instance_id,))
        if restored_state.event_stream_epoch != self._stream_epoch:
            raise _fail(
                "CONTOUR_RESTORE_STREAM_EPOCH_MISMATCH",
                f"restore: event_stream_epoch состояния "
                f"{restored_state.event_stream_epoch} != потока контура "
                f"{self._stream_epoch} — перенос между эпохами "
                "запрещён (OD-10)")
        # Кросс-проверка согласованности с РЕАЛЬНЫМ привязанным
        # экземпляром (зеркало курсора H.3): контур обязан
        # восстанавливаться на ТОЙ ЖЕ точке потока, где находится
        # экземпляр (в сценарии рестарта владелец сначала
        # восстанавливает экземпляр из его собственного snapshot'а).
        # Проверка ловит: подмену курсора в пере-штампованном конверте
        # (штамп пересчитан подделывателем с доступом к примитивам H.2
        # — доверенный слой, но зеркало курсора независимо от штампа)
        # и рассинхронизацию контура с экземпляром (использование без
        # observe части принятого потока).
        live_state = self._instance.state_payload()
        if live_state is None:
            raise _fail(
                "CONTOUR_RESTORE_CURSOR_MISMATCH",
                "restore: привязанный экземпляр не имеет состояния "
                "(не инициализирован) — контур не может доказать "
                "согласованность курсора (fail-closed)")
        if restored_state.events_processed != \
                live_state["events_processed"]:
            raise _fail(
                "CONTOUR_RESTORE_CURSOR_MISMATCH",
                f"restore: events_processed состояния "
                f"{restored_state.events_processed} != курсора "
                f"привязанного экземпляра "
                f"{live_state['events_processed']} — восстановление на "
                "чужой точке потока запрещено (зеркало курсора H.3; "
                "в рестарте владелец восстанавливает экземпляр первым)")
        restored_last_event = restored_state.last_event
        live_last_event = live_state["last_event"]
        if (restored_last_event is None) != (live_last_event is None):
            raise _fail(
                "CONTOUR_RESTORE_CURSOR_MISMATCH",
                "restore: last_event состояния и экземпляра "
                "расходятся (None vs запись) — восстановление на "
                "чужой точке потока запрещено")
        if restored_last_event is not None and \
                restored_last_event.get("event_id") != \
                live_last_event.get("event_id"):
            raise _fail(
                "CONTOUR_RESTORE_CURSOR_MISMATCH",
                f"restore: last_event.event_id состояния "
                f"{restored_last_event.get('event_id')!r} != "
                f"экземпляра {live_last_event.get('event_id')!r} — "
                "восстановление на чужой точке потока запрещено")
        stored = restored_state.block_states[self._block_instance_id]
        # Строгий restore носителя (Stage E, полная identity + якорь).
        BarProgressionCodec.restore(
            stored,
            expected_block_instance_id=self._block_instance_id,
            expected_runtime_instance_id=self._runtime_instance_id,
            expected_execution_run_id=self._execution_run_id,
            expected_instrument_id=self._instrument_id,
            expected_stream_epoch=self._stream_epoch,
            expected_opened_event_anchor=self._anchor,
        )
        # Документ бит-в-бит (тот же OD-10 decode: version -> identity
        # -> schema; отказ — типизированный, частичное восстановление
        # запрещено).
        document = StateDocumentCodec.load(
            stored,
            expected_schema_version=BAR_PROGRESSION_STATE_SCHEMA_VERSION,
            expected_block_instance_id=self._block_instance_id)
        # Все шаги пройдены — атомарная замена внутренних объектов
        # (внутренние записи защищённых полей — object.__setattr__,
        # Correction 03R). Ленты сертификации/parity начинаются заново
        # (сегментная семантика; никакого auto-repair/догоняющего
        # восстановления, OD-10 / OPTION A).
        object.__setattr__(self, "_state", restored_state)
        object.__setattr__(self, "_document", document)
        object.__setattr__(self, "_certificates", ())
        object.__setattr__(self, "_parity", ())


# --- sink для штатного HE-2 драйвера ---------------------------------------------

class CertifiedProgressionSink:
    """runtime_sink HistoricalEventDriver (HE-2) -> РЕАЛЬНАЯ обработка
    SequentialEventLoop.run -> сертификация принятых BAR_CLOSED ->
    контур носителя. Возвращает фактический EventLoopResult драйверу
    (семантика проверки HE-2-A сохраняется: has_failures ->
    STOPPED_RUNTIME_REJECTION, без повторов и без сертификата).

    Fail-closed: синглтон-батч (тот же протокол, что и принятый
    HistoricalExecutionSink); исход обязан быть РОВНО один (P-7);
    экземпляр-адресат обязан быть привязан к контуру (SINK_UNBOUND_
    INSTANCE); отказ контура/producer'а пробрасывается (драйвер
    классифицирует STOPPED_DELIVERY_ERROR; никакого скрытия).
    """

    def __init__(self, *, event_loop: SequentialEventLoop,
                 carriers: Mapping[str, BarProgressionCarrierRuntime]) \
            -> None:
        if not isinstance(event_loop, SequentialEventLoop):
            raise _fail(
                "SINK_EVENT_LOOP_INVALID",
                f"event_loop: ожидается SequentialEventLoop (H.5); "
                f"получено {type(event_loop).__name__}")
        if not isinstance(carriers, Mapping) or not carriers:
            raise _fail(
                "SINK_UNBOUND_INSTANCE",
                "carriers: ожидается непустое отображение "
                "{runtime_instance_id: BarProgressionCarrierRuntime}")
        prepared: "dict[str, BarProgressionCarrierRuntime]" = {}
        for key, carrier in carriers.items():
            if not isinstance(carrier, BarProgressionCarrierRuntime):
                raise _fail(
                    "SINK_UNBOUND_INSTANCE",
                    f"carriers[{key!r}]: ожидается "
                    "BarProgressionCarrierRuntime; получено "
                    f"{type(carrier).__name__}")
            if key != carrier.runtime_instance_id:
                raise _fail(
                    "SINK_UNBOUND_INSTANCE",
                    f"carriers: ключ {key!r} не равен "
                    f"runtime_instance_id контура "
                    f"{carrier.runtime_instance_id!r} (fail-closed)")
            prepared[key] = carrier
        self._event_loop = event_loop
        self._carriers = prepared

    @property
    def carriers(self) -> Mapping[str, BarProgressionCarrierRuntime]:
        return dict(self._carriers)

    def __call__(self, batch: Sequence[Any]) -> EventLoopResult:
        # --- синглтон-батч HE-2 (протокол принятого sink'а) -----------
        if not isinstance(batch, Sequence) or \
                isinstance(batch, (str, bytes)):
            raise EventDriverInputError(
                "sink: ожидается последовательность RuntimeEvent")
        events = tuple(batch)
        if len(events) != 1:
            raise _fail(
                "SINK_BATCH_NOT_SINGLETON",
                f"ожидается РОВНО один RuntimeEvent (синглтон-батч "
                f"HE-2); получено {len(events)}")
        event = events[0]
        if not isinstance(event, RuntimeEvent):
            raise _fail(
                "SINK_EVENT_NOT_RUNTIME_EVENT",
                f"event: ожидается RuntimeEvent (контракт H.3); "
                f"получено {type(event).__name__}")

        # --- РЕАЛЬНАЯ обработка: loop -> dispatcher -> process_event --
        result = self._event_loop.run(events)

        # --- отказ -> результат драйверу как есть (HE-2-A); carrier
        #     не продвигается, состояние не изменяется ----------------
        if result.has_failures or result.failed_count > 0:
            return result

        outcomes = tuple(result.outcomes)
        if len(outcomes) != 1:
            raise _fail(
                "SINK_OUTCOME_SHAPE_INVALID",
                f"успешный батч обязан давать РОВНО один исход (P-7); "
                f"получено {len(outcomes)}")
        outcome = outcomes[0]
        carrier = self._carriers.get(outcome.runtime_instance_id)
        if carrier is None:
            raise _fail(
                "SINK_UNBOUND_INSTANCE",
                f"исход указывает на runtime_instance_id "
                f"{outcome.runtime_instance_id!r}, не привязанный к "
                "контуру носителя (fail-closed: событие принято "
                "экземпляром вне контура)")
        # Отказ контура/producer'а пробрасывается как есть
        # (типизированный refusal; драйвер остановит прогон).
        carrier.observe_accepted(event=event, outcome=outcome)
        return result


# --- пост-фактум сверка с завершённым DeliveryReport (F0-OD-C, C1) ---------------

def correlate_delivery_report(
        *, certificates: Sequence[CertifiedAcceptedEvent],
        carrier: BarProgressionCarrierRuntime,
        report: Any,
        parity_records: "Optional[Sequence[AcceptedBarParity]]" = None
        ) -> Mapping[str, Any]:
    """Пост-фактум паритет-сверка (F0-OD-C вариант C1): завершённый
    DeliveryReport против ленты сертификации, ленты parity-наблюдений
    payload и текущего состояния носителя.

    certificates — ПОЛНАЯ лента сертификатов логического прогона для
    данного носителя (в порядке сертификации; при прогоне с restore —
    конкатенация лент контуров всех сегментов).

    parity_records (Correction 02; усилено Correction 03/03R) — ПОЛНАЯ
    лента parity-наблюдений payload (AcceptedBarParity) того же
    логического прогона; None означает «взять carrier.parity_log()»
    (односегментный прогон). Мульти-сегментный прогон передаёт
    конкатенацию лент сегментов — те же правила, что и для
    сертификатов; после рестарта процесса сегменты конкатенируются по
    сериализованным формам через restore_trusted_parity (произвольные
    восстановленные данные не доверяются: схема + пересчёт
    самоподтверждающего дайджеста). Correction 03: каждое наблюдение
    дополнительно проверяется на ПОДЛИННОСТЬ — доверенное
    происхождение (приватный токен), самоподтверждение (пересчёт
    дайджеста), полная provenance-привязка к сертификату позиции и к
    identity контура; совпадения event_id/sequence_number недостаточно.

    CORRECTION 03R — АВТОРИТЕТНЫЙ ЖУРНАЛ (B-4): единственный источник
    истины parity-журнала — живая лента контура (carrier.parity_log).
    Явно переданный parity_records обязан СООТВЕТСТВОВАТЬ живому
    журналу своим хвостом: последние len(carrier.parity_log) позиций
    переданной ленты обязаны быть теми же объектами (identity `is`)
    ИЛИ бит-в-бит равными содержимо+дайджест (as_dict) — расхождение —
    CORRELATION_PARITY_JOURNAL_MISMATCH. «Историческая» голова
    конкатенации (сегменты прежних эпох контура до restore/рестарта)
    привязывается provenance-проверками подлинности КАЖДОЙ позиции к
    genuine-сертификатам и identity контура. После restore живой
    журнал пуст — голова конкатенации проверяется исключительно
    позиционными привязками (честная граница документирована).

    CORRECTION 03R — IDENTITY СЕРТИФИКАТОВ (B-7): каждый сертификат
    переданной ленты обязан принадлежать ИМЕННО этому контуру — все
    четыре identity-поля (runtime_instance_id/execution_run_id/
    instrument_id/stream_epoch) сверяются с контуром по КАЖДОЙ
    позиции; чужой genuine-сертификат (другой контур) —
    CORRELATION_CERTIFICATE_CARRIER_MISMATCH.

    CORRECTION 03R — RUNTIME WITNESS КОРРЕЛЯЦИИ (B-5/B-6): при
    непустом живом журнале ПОСЛЕДНЕЕ наблюдение ленты обязано
    совпадать по всем пяти OHLCV с last_bar носителя И с last_bar
    committed-состояния живого привязанного экземпляра (два
    независимых свидетельства) — расхождение —
    CORRELATION_LAST_BAR_WITNESS_MISMATCH. Для «исторической» головы
    payload-witness недоступен (живое состояние хранит только
    последний бар) — граница документирована; голова покрыта
    сертификацией (trace), provenance-привязкой и самоподтверждением.

    CORRECTION 03R — НОЛЬ СРАВНЕНИЙ (B-8): корреляция с нулевым
    сравниваемым объёмом (нет BAR_CLOSED записей данного инструмента)
    — typed refusal CORRELATION_NO_PARITY_COMPARISON; VERIFIED при
    нуле фактических сравнений невозможен.

    Расхождение длины лент, подмена/перестановка/повторное
    использование наблюдения или нарушение самоподтверждения —
    CORRELATION_PARITY_COVERAGE_MISMATCH / PARITY_OBSERVATION_UNTRUSTED /
    PARITY_INTEGRITY_MISMATCH (fail-closed: наблюдение payload —
    обязательный доверенный свидетель, «частичный parity» не
    объявляется).

    Строгая сверка:
      * status отчёта РОВНО "DELIVERED" (parity на остановленном
        прогоне не объявляется);
      * prepared == delivered == len(events) (контракт Stage D);
      * execution_run_id / stream_epoch отчёта == identity носителя;
      * по каждой позиции: event_id, sequence_number, instrument_id,
        stream_epoch, event_type сертификата == записи отчёта
        (порядок записей отчёта = порядок сертификации);
      * нет лишних и нет пропущенных сертификатов;
      * PAYLOAD PARITY (Correction 02): по каждой позиции ВСЕ ПЯТЬ
        OHLCV-полей записи отчёта (open/high/low/close/volume) ==
        значениям parity-наблюдения, снятого контуром с payload
        ПРИНЯТОГО события в момент observe_accepted. Сравнение
        строгое: типы (int/float, bool запрещён), конечность
        (NaN/±Infinity запрещены), точное равенство значений — БЕЗ
        округления, допусков и нормализации (действующие контракты
        допусков не определяют; оба источника — RAW значения одного
        и того же замороженного payload, см. цепочку доказательства
        в шапке модуля). Расхождение/некорректное значение —
        CORRELATION_PAYLOAD_MISMATCH;
      * progression_view носителя: progression_count == len(лента),
        last_bar_* == последний сертификат.

    ОБЪЁМ СРАВНЕНИЯ (Correction 01, замечание 3): producer сертифицирует
    ТОЛЬКО BAR_CLOSED (F0-OD-B; event_certification.py), поэтому из
    записей отчёта сравниваются ТОЛЬКО принятые BAR_CLOSED записи
    данного инструмента (event_type == EVENT_TYPE_BAR_CLOSED).
    Контракт самого отчёта это допускает: DeliveryReport.events —
    записи ДОСТАВЛЕННЫХ (принятых runtime) событий с полем event_type;
    штатный HE-2 драйвер формирует только BAR_CLOSED записи
    (event_driver.py: _stream_events пропускает не-барные события,
    сессионные события источника отключены — §7 HE-2), но report —
    контрактный слой доставки, а не «только бары»: принятые события
    других типов (гипотетическая композиция) имеют РАВНОЕ право быть
    в отчёте. Такая non-BAR запись НЕ считается пропущенным
    сертификатом и НЕ двигает прогрессию (не-барные события не
    сертифицируются и не инкрементируют — §6.8.4); она честно видна в
    сводке (non_bar_closed_records_skipped) — никакой маскировки.

    Возвращает детерминированную сводку (payload_parity="VERIFIED" —
    parity объявляется ТОЛЬКО при фактически выполненном сравнении
    всех полей); любое расхождение в СРАВНИВАЕМОМ объёме —
    CorrelationMismatchError (никакой «частичной паритетности»).

    ОГРАНИЧЕНИЯ (документированы честно): DeliveryRecord не несёт
    runtime_instance_id — поуровневая сверка поля выполняется по
    run-level execution_run_id отчёта; привязка сертификатов к
    конкретному экземпляру доказана в момент сертификации (trace
    producer'а) и здесь не пересчитывается.
    """
    from historical_engine.event_driver import DeliveryReport

    if not isinstance(report, DeliveryReport):
        raise _fail(
            "CORRELATION_REPORT_NOT_DELIVERED",
            f"report: ожидается DeliveryReport (HE-2); получено "
            f"{type(report).__name__}")
    if report.status != "DELIVERED":
        raise _fail(
            "CORRELATION_REPORT_NOT_DELIVERED",
            f"report.status={report.status!r} != 'DELIVERED' — parity "
            "не объявляется на остановленном прогоне")
    if report.prepared_event_count != report.delivered_count or \
            report.delivered_count != len(report.events):
        raise _fail(
            "CORRELATION_REPORT_COUNTS_INCONSISTENT",
            f"отчёт несогласован: prepared={report.prepared_event_count}, "
            f"delivered={report.delivered_count}, len(events)="
            f"{len(report.events)} (контракт Stage D нарушен)")
    if report.execution_run_id != carrier.execution_run_id:
        raise CorrelationMismatchError(
            "correlation: execution_run_id отчёта "
            f"{report.execution_run_id!r} != носителя "
            f"{carrier.execution_run_id!r}",
            reason_code="CORRELATION_RUN_MISMATCH")
    if report.stream_epoch != carrier.stream_epoch:
        raise CorrelationMismatchError(
            "correlation: stream_epoch отчёта "
            f"{report.stream_epoch} != носителя {carrier.stream_epoch}",
            reason_code="CORRELATION_STREAM_EPOCH_MISMATCH")

    certificates = tuple(certificates)
    # ОБЪЁМ СРАВНЕНИЯ = объём сертификации producer'а: только принятые
    # BAR_CLOSED записи данного инструмента (Correction 01, замечание 3;
    # F0-OD-B). Не-барные записи инструмента — вне сертификационного
    # объёма: не parity-отказ и не двигатель прогрессии (§6.8.4);
    # счётчик пропущенных — в сводку (честно, без маскировки).
    records: "list[Any]" = []
    non_bar_closed_records_skipped = 0
    for record in report.events:
        if record.instrument_id != carrier.instrument_id:
            continue
        if record.event_type != EVENT_TYPE_BAR_CLOSED:
            non_bar_closed_records_skipped += 1
            continue
        records.append(record)
    records = tuple(records)
    if len(certificates) != len(records):
        raise CorrelationMismatchError(
            f"correlation: лента сертификации ({len(certificates)}) != "
            f"принятый поток отчёта ({len(records)}) для инструмента "
            f"{carrier.instrument_id!r} — "
            + ("есть пропущенные сертификаты"
               if len(certificates) < len(records)
               else "есть лишние сертификаты"),
            reason_code="CORRELATION_CERTIFICATES_VS_RECORDS_MISMATCH")
    # --- НОЛЬ СРАВНЕНИЙ (Correction 03R, B-8): VERIFIED без фактических
    #     сравнений невозможен — пустой сравниваемый объём (пустой отчёт,
    #     отсутствие BAR_CLOSED записей данного инструмента, пустая лента
    #     сертификации) — typed refusal, а не «успешная проверка».
    if not records:
        raise _fail(
            "CORRELATION_NO_PARITY_COMPARISON",
            f"correlation: сравниваемый объём пуст "
            f"(records=0, certificates={len(certificates)}) — payload "
            "parity объявляется ТОЛЬКО после фактического сравнения "
            "всех пяти OHLCV-полей КАЖДОЙ позиции; ноль сравнений не "
            "может означать успешную проверку (fail-closed)")

    # --- IDENTITY СЕРТИФИКАТОВ (Correction 03R, B-7): каждый сертификат
    #     ленты обязан принадлежать ИМЕННО этому контуру (все четыре
    #     identity-поля, КАЖДАЯ позиция). Чужой genuine-сертификат —
    #     отказ даже при побитово совпадающих event_id (детерминированная
    #     схема event_id не является доказательством происхождения).
    for position, certificate in enumerate(certificates):
        for field in ("runtime_instance_id", "execution_run_id",
                      "instrument_id", "stream_epoch"):
            if getattr(certificate, field) != getattr(carrier, field):
                raise CorrelationMismatchError(
                    f"correlation: позиция {position}: сертификат "
                    f"{certificate.event_id!r}: identity '{field}' "
                    f"{getattr(certificate, field)!r} != identity контура "
                    f"{getattr(carrier, field)!r} — сертификат другого "
                    "контура/инструмента/потока/прогона (fail-closed)",
                    reason_code="CORRELATION_CERTIFICATE_CARRIER_MISMATCH")

    # --- PAYLOAD PARITY (Correction 02): лента наблюдений payload ----
    authoritative_journal = carrier.parity_log
    passed_explicit_journal = parity_records is not None
    if parity_records is None:
        parity_records = authoritative_journal
    parity_records = tuple(parity_records)
    if len(parity_records) != len(certificates):
        raise CorrelationMismatchError(
            f"correlation: лента parity-наблюдений ({len(parity_records)})"
            f" != лента сертификации ({len(certificates)}) — покрытие "
            "payload-свидетельствами неполно (мульти-сегментный прогон "
            "обязан передать конкатенацию лент сегментов параметром "
            "parity_records; сегментная семантика как у сертификатов)",
            reason_code="CORRELATION_PARITY_COVERAGE_MISMATCH")

    for position, (certificate, record) in \
            enumerate(zip(certificates, records)):
        if certificate.event_id != record.event_id:
            raise CorrelationMismatchError(
                f"correlation: позиция {position}: event_id сертификата "
                f"{certificate.event_id!r} != записи отчёта "
                f"{record.event_id!r}",
                reason_code="CORRELATION_CERTIFICATES_VS_RECORDS_MISMATCH")
        if certificate.sequence_number != record.sequence_number:
            raise CorrelationMismatchError(
                f"correlation: позиция {position}: sequence_number "
                f"сертификата {certificate.sequence_number} != записи "
                f"отчёта {record.sequence_number}",
                reason_code="CORRELATION_CERTIFICATES_VS_RECORDS_MISMATCH")
        if certificate.instrument_id != record.instrument_id:
            raise CorrelationMismatchError(
                f"correlation: позиция {position}: instrument_id "
                f"сертификата {certificate.instrument_id!r} != записи "
                f"отчёта {record.instrument_id!r}",
                reason_code="CORRELATION_CERTIFICATES_VS_RECORDS_MISMATCH")
        if certificate.stream_epoch != record.stream_epoch:
            raise CorrelationMismatchError(
                f"correlation: позиция {position}: stream_epoch "
                f"сертификата {certificate.stream_epoch} != записи "
                f"отчёта {record.stream_epoch}",
                reason_code="CORRELATION_CERTIFICATES_VS_RECORDS_MISMATCH")
        if certificate.event_type != record.event_type:
            raise CorrelationMismatchError(
                f"correlation: позиция {position}: event_type "
                f"сертификата {certificate.event_type!r} != записи "
                f"отчёта {record.event_type!r}",
                reason_code="CORRELATION_CERTIFICATES_VS_RECORDS_MISMATCH")

        # --- PAYLOAD PARITY (Correction 02/03): ВСЕ ПЯТЬ OHLCV-полей ---
        # ШАГ 1 (Correction 02; харденинг Correction 03R): наблюдение
        # обязано быть настоящим AcceptedBarParity и привязанным к
        # ЭТОМУ сертификату по event_id/sequence_number (позиционное
        # 1:1). Чтение атрибутов устойчиво к «пустым» объектам
        # (object.__new__: слоты не заполнены) — typed refusal вместо
        # случайного AttributeError; в сообщении не используется repr
        # объекта (может быть несобираемым).
        observation = parity_records[position]
        observation_event_id = getattr(observation, "event_id", None)
        observation_sequence = getattr(observation, "sequence_number",
                                       None)
        if not isinstance(observation, AcceptedBarParity) or \
                observation_event_id != certificate.event_id or \
                observation_sequence != certificate.sequence_number:
            raise CorrelationMismatchError(
                f"correlation: позиция {position}: parity-наблюдение "
                f"[{type(observation).__name__} "
                f"event_id={observation_event_id!r}/"
                f"sequence={observation_sequence!r}] не привязано к "
                f"сертификату "
                f"{certificate.event_id!r}/"
                f"{certificate.sequence_number} (порядок лент нарушен "
                "или подмена наблюдения)",
                reason_code="CORRELATION_PARITY_COVERAGE_MISMATCH")
        # ШАГ 2 (Correction 03): ПОДЛИННОСТЬ наблюдения.
        # 2a) доверенное происхождение: объект обязан быть ТОЧНО
        #     классом доверенного наблюдения (точная проверка типа
        #     закрывает подмену свойств подклассом) и нести приватный
        #     токен доверия модуля — через штатный публичный API такой
        #     объект создать невозможно (публичный конструктор закрыт);
        #     отказ здесь возможен только для объекта, собранного в
        #     обход публичной поверхности (вне модели доверия). Чтение
        #     маркера устойчиво к «пустым» объектам (object.__new__):
        #     отсутствующий маркер — typed refusal, а не случайный
        #     AttributeError (Correction 03R).
        if type(observation) is not AcceptedBarParity or \
                getattr(observation, "_trust", None) is not \
                _PARITY_TRUST_TOKEN:
            raise CorrelationMismatchError(
                f"correlation: позиция {position}: parity-наблюдение "
                f"{observation!r} не несёт маркера доверенного "
                "происхождения — объект создан вне доверенной фабрики "
                "контура (Correction 03/03R)",
                reason_code="PARITY_OBSERVATION_UNTRUSTED")
        # 2b) самоподтверждение: дайджест ПЕРЕСЧИТЫВАЕТСЯ по текущему
        #     содержимому и обязан совпасть с записанным при сборке.
        #     Любая ин-плейс мутация ЛЮБОГО поля (включая обход
        #     __setattr__ через object.__setattr__) делает дайджест
        #     несовпадающим — подмена обнаруживается fail-closed.
        #     Содержимое, некорректное для канонизации (NaN/±Inf после
        #     ин-плейс подмены), — ТОЖЕ typed refusal (никакого
        #     «случайного» ValueError вне закрытого словаря причин).
        try:
            recomputed = _parity_integrity_sha256(
                _parity_integrity_payload(
                    observation.provenance_payload(),
                    {field: getattr(observation, field)
                     for field in _PARITY_FIELDS}))
        except ValueError as exc:
            raise CorrelationMismatchError(
                f"correlation: позиция {position}: самоподтверждение "
                f"parity-наблюдения {observation.event_id!r} невозможно: "
                f"содержимое некорректно для канонизации ({exc}) — "
                "значение вне домена (NaN/±Inf) после сборки (подмена "
                "обнаружена; Correction 03)",
                reason_code="PARITY_INTEGRITY_MISMATCH") from exc
        if getattr(observation, "_integrity_sha256", None) != recomputed:
            raise CorrelationMismatchError(
                f"correlation: позиция {position}: самоподтверждение "
                f"parity-наблюдения {observation.event_id!r} нарушено "
                f"(записанный дайджест "
                f"{getattr(observation, '_integrity_sha256', None)!r} "
                f"!= пересчитанному {recomputed!r}) — содержимое "
                "наблюдения изменено после доверенной сборки или "
                "объект собран в обход фабрики (Correction 03/03R)",
                reason_code="PARITY_INTEGRITY_MISMATCH")
        # 2c) ПОЛНАЯ provenance-привязка к сертификату позиции: не
        #     только event_id/sequence_number (шаг 1), но и
        #     runtime_instance_id/execution_run_id/instrument_id/
        #     stream_epoch — наблюдение другого инструмента, другого
        #     потока, другого прогона или другого экземпляра
        #     отвергается даже при совпадающих event_id/sequence.
        for field in ("runtime_instance_id", "execution_run_id",
                      "instrument_id", "stream_epoch"):
            if getattr(observation, field) != getattr(certificate, field):
                raise CorrelationMismatchError(
                    f"correlation: позиция {position}: parity-наблюдение "
                    f"{observation.event_id!r}: provenance '{field}' "
                    f"{getattr(observation, field)!r} != сертификату "
                    f"{getattr(certificate, field)!r} — наблюдение не "
                    "привязано к сертификату позиции (подмена/перестановка/"
                    "повторное использование)",
                    reason_code="CORRELATION_PARITY_COVERAGE_MISMATCH")
        # 2d) provenance против identity КОНТУРА (defense in depth):
        #     даже при подменённой ленте сертификатов наблюдение чужого
        #     контура/инструмента/потока/прогона не проходит.
        if observation.runtime_instance_id != \
                carrier.runtime_instance_id or \
                observation.execution_run_id != carrier.execution_run_id \
                or observation.instrument_id != carrier.instrument_id or \
                observation.stream_epoch != carrier.stream_epoch:
            raise CorrelationMismatchError(
                f"correlation: позиция {position}: parity-наблюдение "
                f"{observation.event_id!r} принадлежит другой паре "
                "(экземпляр/прогон/инструмент/эпоха), чем контур "
                f"{carrier.runtime_instance_id!r}/"
                f"{carrier.execution_run_id!r}/{carrier.instrument_id!r}/"
                f"{carrier.stream_epoch} (Correction 03)",
                reason_code="CORRELATION_PARITY_COVERAGE_MISMATCH")
        # ШАГ 3 (Correction 02): содержательное сравнение ВСЕХ пяти
        # OHLCV-полей с записью отчёта (строгое, без округления).
        for field in _PARITY_FIELDS:
            record_value = getattr(record, field)
            if not _finite_number(record_value):
                raise CorrelationMismatchError(
                    f"correlation: позиция {position} "
                    f"({certificate.event_id!r}): поле '{field}' записи "
                    f"отчёта {record_value!r} — не конечное число "
                    "(bool/NaN/Inf/не-число запрещены; сравнение "
                    "payload строгое)",
                    reason_code="CORRELATION_PAYLOAD_MISMATCH")
            accepted_value = getattr(observation, field)
            if record_value != accepted_value:
                raise CorrelationMismatchError(
                    f"correlation: позиция {position} "
                    f"({certificate.event_id!r}): payload parity "
                    f"нарушен по полю '{field}': запись отчёта "
                    f"{record_value!r} != OHLCV ПРИНЯТОГО события "
                    f"{accepted_value!r} (сравнение строгое, без "
                    "округления и допусков)",
                    reason_code="CORRELATION_PAYLOAD_MISMATCH")

    # --- СООТВЕТСТВИЕ АВТОРИТЕТНОМУ ЖУРНАЛУ (Correction 03R, B-4) ----
    # Переданная лента обязана соответствовать живому журналу контура
    # своим хвостом (последние len(журнал) позиций — те же объекты или
    # бит-в-бит равное содержимо+дайджест): внешняя последовательность
    # не может стать источником данных вместо реального авторитетного
    # журнала. Позиционный цикл выше уже доказал подлинность и
    # привязку КАЖДОГО наблюдения; эта проверка дополнительно связывает
    # ленту с ЖИВЫМИ объектами журнала контура. После restore живой
    # журнал пуст — «историческая» голова конкатенации проверена
    # позиционными привязками (честная граница документирована).
    if parity_records is not None and len(authoritative_journal) > 0:
        tail_length = len(authoritative_journal)
        tail = parity_records[-tail_length:]
        for offset, (passed, live) in enumerate(zip(tail,
                                                    authoritative_journal)):
            same = passed is live or (
                isinstance(passed, AcceptedBarParity)
                and passed.as_dict() == live.as_dict())
            if not same:
                raise CorrelationMismatchError(
                    f"correlation: позиция хвоста {-tail_length + offset}: "
                    "переданное parity-наблюдение не соответствует "
                    "авторитетному живому журналу контура "
                    f"(parity_log[{offset}]) — внешняя лента не может "
                    "заменить живой журнал (Correction 03R; fail-closed)",
                    reason_code="CORRELATION_PARITY_JOURNAL_MISMATCH")

    # --- RUNTIME WITNESS ПОСЛЕДНЕГО БАРА (Correction 03R, B-5/B-6) ----
    # При непустом живом журнале ПОСЛЕДНЕЕ наблюдение ленты обязано
    # совпадать по всем пяти OHLCV с last_bar НОСИТЕЛЯ и с last_bar
    # committed-состояния ЖИВОГО привязанного экземпляра (два
    # независимых свидетельства стороны runtime). Ловит подмену
    # payload последнего события (в т.ч. прошедшую в журнал через
    # прямой observe — см. observe-time witness) и отрыв ленты от
    # живого контура. Для «исторической» головы payload-witness
    # недоступен (живое состояние хранит только последний бар) —
    # честная граница; голова покрыта сертификацией (trace),
    # provenance-привязкой и самоподтверждением.
    if len(authoritative_journal) > 0:
        last_observation = parity_records[-1]
        contour_last_bar = carrier.state_payload().get("last_bar")
        instance_payload = carrier._instance.state_payload()
        instance_last_bar = instance_payload.get("last_bar") \
            if isinstance(instance_payload, Mapping) else None
        for source_name, witness_bar in (
                ("носителя (carrier.state_payload)", contour_last_bar),
                ("живого экземпляра (state_payload)", instance_last_bar)):
            if not isinstance(witness_bar, Mapping):
                raise CorrelationMismatchError(
                    "correlation: runtime witness последнего бара "
                    f"отсутствует ({source_name}) при непустом живом "
                    "журнале parity — лента не привязана к живому "
                    "контуру (Correction 03R; fail-closed)",
                    reason_code="CORRELATION_LAST_BAR_WITNESS_MISMATCH")
            for field in _PARITY_FIELDS:
                observed_value = getattr(last_observation, field)
                witness_value = witness_bar.get(field)
                if observed_value != witness_value:
                    raise CorrelationMismatchError(
                        "correlation: witness последнего бара: "
                        f"наблюдение {last_observation.event_id!r} "
                        f"расходится с last_bar {source_name} по полю "
                        f"'{field}': наблюдение {observed_value!r} != "
                        f"witness {witness_value!r} — лента parity не "
                        "соответствует фактически обработанному "
                        "потоку (Correction 03R; fail-closed)",
                        reason_code="CORRELATION_LAST_BAR_WITNESS_MISMATCH")

    progression = carrier.progression_view()
    last_certificate = certificates[-1] if certificates else None
    expected_last_id = (last_certificate.event_id
                        if last_certificate is not None else None)
    expected_last_sequence = (last_certificate.sequence_number
                              if last_certificate is not None else None)
    if progression.progression_count != len(certificates) or \
            progression.last_bar_event_id != expected_last_id or \
            progression.last_bar_sequence_number != expected_last_sequence:
        raise CorrelationMismatchError(
            "correlation: состояние носителя не соответствует ленте "
            f"сертификации (count={progression.progression_count}, "
            f"last={progression.last_bar_event_id!r}/"
            f"{progression.last_bar_sequence_number!r}; ожидается "
            f"count={len(certificates)}, last={expected_last_id!r}/"
            f"{expected_last_sequence!r})",
            reason_code="CORRELATION_PROGRESSION_MISMATCH")

    return {
        "status": "CORRELATED",
        "instrument_id": carrier.instrument_id,
        "execution_run_id": carrier.execution_run_id,
        "stream_epoch": carrier.stream_epoch,
        "certificate_count": len(certificates),
        "record_count": len(records),
        "non_bar_closed_records_skipped": non_bar_closed_records_skipped,
        "report_records_total": len(report.events),
        "progression_count": progression.progression_count,
        "last_bar_event_id": progression.last_bar_event_id,
        "last_bar_sequence_number": progression.last_bar_sequence_number,
        "first_record_event_id":
            records[0].event_id if records else None,
        "last_record_event_id":
            records[-1].event_id if records else None,
        # PAYLOAD PARITY (Correction 02): объявляется ТОЛЬКО потому,
        # что сравнение ВСЕХ пяти полей КАЖДОЙ позиции фактически
        # выполнено выше (любое расхождение -> CorrelationMismatchError,
        # до этой строки код не доходит). Correction 03: каждое
        # наблюдение дополнительно проверено на подлинность
        # (доверенное происхождение + самоподтверждение дайджестом +
        # полная provenance-привязка к сертификату и контуру).
        # Correction 03R: ноль сравнений невозможен (typed refusal
        # выше); лента связана с авторитетным живым журналом (хвост);
        # последний бар доказан двумя runtime-свидетельствами.
        "payload_parity": "VERIFIED",
        "parity_observation_count": len(parity_records),
        "parity_fields_compared": len(_PARITY_FIELDS) * len(records),
        "parity_provenance_fields": len(_PARITY_PROVENANCE_FIELDS),
        "parity_trust_model": "trusted_observation_v1",
        # Correction 03R (диагностика модели доверия; детерминированные
        # значения):
        "parity_journal_source":
            "carrier_parity_log" if not passed_explicit_journal
            else "caller_supplied_journal_matched",
        "parity_journal_tail_verified":
            len(authoritative_journal),
        "parity_runtime_witness":
            "verified" if len(authoritative_journal) > 0
            else "not_applicable_empty_live_journal",
    }
