# execution_audit_glue/coordinator.py
# SAMSUNG V4 — H7.4/H7.5 INTEGRATION — STAGE 3 — EXTERNAL EXECUTION
# AUDIT GLUE. ExecutionAuditCoordinator — внешний координационный слой,
# доставляющий записи РЕАЛЬНОГО ExecutionJournal (H7.5) в заранее
# созданный AuditLedger (H7.4) под политикой ap_v2_execution.
#
# IMPLEMENTATION V1 / READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION
# ONLY / NO LIVE ORDERS / NO BROKER EXECUTION / NO REAL MONEY.
#
# ГЛАВНЫЙ ПРИНЦИП (ТЗ Stage 3 §1/§8): glue СВЯЗЫВАЕТ два принятых слоя
# внешним безопасным координатором, НЕ изменяя ни один из них и НЕ
# создавая новых гарантий, которых архитектура пока не доказывает.
# Glue — отдельный пакет ВНЕ audit_ledger/ и virtual_execution/
# (ТЗ §2.1); ЕДИНСТВЕННЫЙ компонент, которому разрешено импортировать
# ОБА пакета (ТЗ §2.2; ED-19 между ядрами сохраняется — см. тест №16).
#
# РАТИФИЦИРОВАННЫЙ ПРОТОКОЛ (ТЗ §2.4–§2.9; IMPLEMENTATION_SPECIFICATION
# §6 «Glue protocol»; OWNER_RATIFICATION_RECORD §3 EI-T1=D/EI-T1b=A/
# EI-T1d=A/EI-Q1=A/EI-Q2=A/EI-Q4=A):
#   шаг 1  records = execution_journal.all_records() — ЕДИНСТВЕННЫЙ
#          источник истины; glue НЕ кеширует записи и НЕ хранит
#          собственную копию журнала;
#   шаг 2  структурная проверка glue: форма ответа (Sequence of
#          Mapping) и непрерывность record_index 0..n-1 (доставляется
#          ТОЛЬКО непрерывный суффикс в порядке all_records(); дыра —
#          НЕ доставлять вовсе);
#   шаг 3  суффикс (record_index > watermark) передаётся VERBATIM, без
#          переупаковки/фильтрации/сортировки, в порядке all_records():
#          ledger.observe_many("EXECUTION", suffix);
#   шаг 4  report = ledger.reconcile(execution_journal) — после КАЖДОЙ
#          (в т.ч. пустой) порции; успешное состояние — ТОЛЬКО
#          RECONCILED (ТЗ §2.7);
#   шаг 5  ТОЛЬКО после успешной сверки обновляется внутреннее
#          состояние координатора (watermark = record_index последней
#          записи журнала) — ТЗ §2.4 п.5.
#
# WATERMARK (ТЗ §2.5): in-memory, ОДИН на связанный экземпляр EJ,
# стартово −1; НЕ источник истины (источник — all_records()); при
# неопределённом результате доставки watermark НЕ двигается, повторное
# чтение all_records() и повторная доставка опираются на СУЩЕСТВУЮЩУЮ
# дедупликацию Ledger (layer, record_sha256) — повторы безопасны.
# Никакой долговременной базы/файла состояния/manifest; восстановление
# после перезапуска процесса НЕ обещается (H7.6).
#
# FAIL-CLOSED И QUARANTINE (ТЗ §2.8): при ЛЮБОЙ ошибке структурной
# проверки, доставки или сверки координатор: прекращает доставку через
# данный экземпляр (состояние QUARANTINED), сохраняет диагностическую
# причину, передаёт ошибку вызывающему коду (исключения H7.4/H7.5 —
# КАК ЕСТЬ, без обёртывания; собственные ошибки glue — errors.py),
# не исправляет журнал, не меняет записи источника, не повторяет
# доставку автоматически, не запускает восстановление. Quarantine
# касается ТОЛЬКО glue-канала: состояние H7.5 и сам движок не
# затрагиваются (glue не вызывает НИ ОДНОЙ мутирующей операции H7.5 —
# тест №17). Восстановление канала — отдельное действие владельца
# после диагностики (новый экземпляр координатора); автоматической
# процедуры снятия quarantine НЕТ.
#
# НЕАТОМАРНОСТЬ (ТЗ §2.9): атомарная транзакция EJ↔Ledger НЕ
# заявляется. Если Ledger принял часть записей, а glue получил ошибку
# до обновления watermark, повторная доставка (новым вызовом/новым
# экземпляром после владельческого разбора) безопасно опирается на
# дедупликацию Ledger; видимость атомарности не создаётся.
#
# IMPORT-ПОРЯДОК (production-прецедент audit_ledger/__init__):
# audit_ledger импортируется РАНЬШЕ virtual_execution — bootstrap H.2
# (validators) выполняется принятой стороной H7.4 (audit_ledger/
# __init__._bootstrap_validators_path); собственный sys.path-glue
# пакет НЕ добавляет.
#
# Только stdlib + публичные API принятых пакетов H7.4/H7.5.

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Optional, Sequence, Tuple

import audit_ledger as al
from audit_ledger import dictionaries as al_dicts
from virtual_execution import ExecutionJournal

from .errors import (
    GlueCompatibilityError,
    GlueProtocolError,
    GlueReconcileStatusError,
    GlueStateError,
)

# OI-4 (Stage 2) — РОВНО одна зарезервированная метка политики v2.
V2_POLICY_LABEL = "ap_v2_execution"

# Состояния координатора (закрытый словарь Stage 3; описание всех
# состояний — STAGE_3_IMPLEMENTATION_REPORT.md §6).
STATE_READY = "READY"
STATE_QUARANTINED = "QUARANTINED"

# In-memory watermark: стартовое значение и «пустой журнал» (все
# индексы 0-based, поэтому последний индекс == count-1 == -1 при
# пустом журнале).
INITIAL_WATERMARK = -1

# Слой-потребитель (закрытый словарь AUDIT_LAYERS H7.4; атрибуция
# источника — РЕАЛЬНОЕ имя класса ExecutionJournal в реестре
# audit_ledger/reconcile.py — Stage 1 EI-12).
DELIVERY_LAYER = al.LAYER_EXECUTION

# Форма ответа all_records(): контрактная форма входа observe_many
# (PUBLIC_API §4; ledger._source_all_records — тот же fail-closed
# допуск «None НЕ трактуется как пустой журнал»).
_FORM_FORBIDDEN_SCALARS = (str, bytes, Mapping)


@dataclass(frozen=True)
class DeliveryResult:
    """Итог ОДНОЙ успешной порции доставки (read-only отчёт glue).

    reconcile_report — verbatim ReconciliationReport H7.4 (публичный
    тип); reconcile_status — РОВНО "RECONCILED" (доставка возвращается
    ТОЛЬКО после успешной сверки — ТЗ §2.4 п.5/§2.7); delivered_records
    — длина доставленного суффикса (0 — повторная/пустая порция);
    journal_count — len(all_records()) на момент чтения;
    watermark_after — record_index последней записи журнала
    (count-1; −1 при пустом журнале); state — состояние координатора
    (РОВНО STATE_READY для успешного результата)."""

    delivered_records: int
    journal_count: int
    watermark_after: int
    reconcile_status: str
    reconcile_report: al.ReconciliationReport
    state: str


class ExecutionAuditCoordinator:
    """Внешний координатор доставки ExecutionJournal (H7.5) →
    AuditLedger (H7.4, ap_v2_execution).

    ХАРАКТЕРИСТИКА: glue НЕ создаёт H7.5 engine, НЕ создаёт торговые
    объекты, НЕ включает исполнение (ТЗ §2.3); конструктор получает
    УЖЕ созданные объекты и проверяет их совместимость; подмена v1→v2
    «незаметно» и автоматическое создание новой цепочки исключены.
    Один координатор связан с ОДНИМ экземпляром ExecutionJournal и
    ОДНИМ AuditLedger; watermark — per-экземпляр (ТЗ §2.5); никакой
    кросс-журнальной упорядоченности EJ↔PJ glue не заявляет
    (PI-2 NOT COVERED — IMPLEMENTATION_SPECIFICATION §6.4).

    СОВМЕСТИМОСТЬ (fail-closed, GlueCompatibilityError):
      1. execution_journal — isinstance РЕАЛЬНОГО публичного класса
         virtual_execution.ExecutionJournal (произвольные подмены/
         duck-typing двойники отклоняются — ТЗ §4 №15);
      2. ledger — isinstance РЕАЛЬНОГО публичного класса
         audit_ledger.AuditLedger;
      3. политика Ledger'а — РОВНО ap_v2_execution с набором
         V2_ENABLED_LAYERS и verify_layer_record_sha256=True:
         ledger.config_sha256 == audit_config_sha256 РЕФЕРЕНСНОЙ v2-
         политики, собранной тем же публичным конструктором
         AuditOperationPolicy (детерминизм формулы N-22 доказан
         Stage 2, тест K8: РОВНО одинаковый hash для одинаковых
         (версия, слои, verify) и РАЗНЫЙ для v1/иных меток/наборов/флага
         — равенство discriminирует РОВНО v2-совместимость через
         публичный API, без изменения audit_ledger и без дублирования
         формулы в glue);
      4. ledger.recovery_status ∈ {RECOVERED_EMPTY, RECOVERED} —
         UNRECOVERED-гейт H7.4 обязан быть снят владельцем ДО
         связывания (PD-13-зеркало; glue не вызывает recover() сам).

    ДЕЛЬТА ПУБЛИЧНОЙ ПОВЕРХНОСТИ: deliver() — единственная операция;
    свойства state/watermark/quarantine_reason/last_reconcile_status/
    execution_journal/ledger — read-only диагностика владельца.
    Никаких таймеров, фоновых потоков, wall-clock и сети (ТЗ §2.7)."""

    def __init__(self, *, execution_journal: ExecutionJournal,
                 ledger: al.AuditLedger) -> None:
        if not isinstance(execution_journal, ExecutionJournal):
            raise GlueCompatibilityError(
                "execution_journal: ожидается РЕАЛЬНЫЙ "
                "virtual_execution.ExecutionJournal (публичный класс "
                "H7.5; произвольные подмены источника отклоняются — "
                f"ТЗ Stage 3 §4 №15); получено "
                f"{type(execution_journal).__name__}")
        if not isinstance(ledger, al.AuditLedger):
            raise GlueCompatibilityError(
                "ledger: ожидается РЕАЛЬНЫЙ audit_ledger.AuditLedger "
                "(публичный класс H7.4); получено "
                f"{type(ledger).__name__}")
        reference_policy = al.AuditOperationPolicy(
            audit_policy_version=V2_POLICY_LABEL,
            enabled_layers=al_dicts.V2_ENABLED_LAYERS)
        if ledger.config_sha256 != reference_policy.audit_config_sha256:
            raise GlueCompatibilityError(
                "ledger: политика не РОВНО ap_v2_execution + "
                "V2_ENABLED_LAYERS + verify_layer_record_sha256=True "
                "(audit_config_sha256 не совпадает с референсной v2-"
                "политикой, собранной публичным конструктором "
                "AuditOperationPolicy; v1/иные метки и наборы "
                "отклоняются — ТЗ Stage 3 §2.3, §4 №2; подмена v1 на v2 "
                "«незаметно» невозможна)")
        if ledger.recovery_status not in (
                al_dicts.RECOVERY_RECOVERED_EMPTY,
                al_dicts.RECOVERY_RECOVERED):
            raise GlueCompatibilityError(
                f"ledger: recovery_status="
                f"{ledger.recovery_status!r} — операции записи "
                "недоступны до recover() (PD-13-зеркало); свяжите "
                "координатор с готовым Ledger'ом (recover() — "
                "действие владельца; glue recover() НЕ вызывает)")
        self._execution_journal = execution_journal
        self._ledger = ledger
        self._state: str = STATE_READY
        self._watermark: int = INITIAL_WATERMARK
        self._quarantine_reason: Optional[str] = None
        self._last_reconcile_status: Optional[str] = None

    # --- read-only диагностика владельца -------------------------------------

    @property
    def execution_journal(self) -> ExecutionJournal:
        """Связанный РЕАЛЬНЫЙ ExecutionJournal (read-only ссылка)."""
        return self._execution_journal

    @property
    def ledger(self) -> al.AuditLedger:
        """Связанный РЕАЛЬНЫЙ AuditLedger (read-only ссылка)."""
        return self._ledger

    @property
    def state(self) -> str:
        """РОВНО READY | QUARANTINED (закрытый словарь состояний)."""
        return self._state

    @property
    def watermark(self) -> int:
        """In-memory watermark: record_index последней УСПЕШНО
        свереной порции (стартово −1; НЕ источник истины — ТЗ §2.5)."""
        return self._watermark

    @property
    def quarantine_reason(self) -> Optional[str]:
        """Диагностическая причина quarantine (None, если не
        карантин; причина сохраняется на всё время жизни экземпляра)."""
        return self._quarantine_reason

    @property
    def last_reconcile_status(self) -> Optional[str]:
        """Статус последней УСПЕШНОЙ сверки (РОВНО RECONCILED или
        None, если успешных доставок ещё не было)."""
        return self._last_reconcile_status

    # --- протокол доставки (единственная операция; ТЗ §2.4) -------------------

    def deliver(self) -> DeliveryResult:
        """Одна порция доставки по ратифицированному протоколу §2.4:
        all_records() → структурная проверка glue → observe_many
        суффикса (verbatim, порядок all_records()) → reconcile(ej) →
        проверка РОВНО RECONCILED → и только затем watermark.

        Повторный вызов разрешён и безопасен (ТЗ §2.6): пустой суффикс
        → observe_many не вызывается; повтор reconcile с идентичным
        результатом — no-op реестра LEDGER-операций H7.4 (OD-15).

        Fail-closed (ТЗ §2.8): ЛЮБАЯ ошибка структурной проверки,
        доставки или сверки → QUARANTINED (терминально для данного
        экземпляра), диагностическая причина сохранена, ошибка передана
        вызывающему коду; watermark при этом НЕ двигается; никакой
        авто-коррекции источника и никаких авто-повторов. Исключения
        публичных API H7.4/H7.5 распространяются КАК ЕСТЬ."""
        if self._state == STATE_QUARANTINED:
            raise GlueStateError(
                "доставка запрещена: координатор в состоянии "
                "QUARANTINED (дальнейшая доставка через ЭТОТ экземпляр "
                "не выполняется — ТЗ Stage 3 §2.8, §4 №10); причина: "
                f"{self._quarantine_reason!r}; восстановление канала — "
                "отдельное действие владельца после диагностики "
                "(новый экземпляр координатора)")
        # Шаг 1: ЕДИНСТВЕННЫЙ источник истины — fresh all_records()
        # (glue НЕ кеширует записи; повторное чтение легально всегда).
        try:
            records = self._execution_journal.all_records()
        except Exception as exc:
            self._quarantine(
                "источник ExecutionJournal отказал в all_records(): "
                f"{type(exc).__name__}: {exc}")
            raise
        if records is None or \
                isinstance(records, _FORM_FORBIDDEN_SCALARS) or \
                not isinstance(records, Sequence):
            reason = (
                "структурная проверка glue: all_records() вернул "
                f"{type(records).__name__} вместо контрактной формы "
                "(Sequence of Mapping; None НЕ трактуется как пустой "
                "журнал — fail-closed) — доставка НЕ выполнялась")
            self._quarantine(reason)
            raise GlueProtocolError(reason)
        records = tuple(records)
        # Шаг 2: структурная проверка glue — непрерывность record_index
        # 0..n-1 (доставляется ТОЛЬКО непрерывный суффикс в порядке
        # all_records(); дыра/смещение в середине → перманентный
        # MISMATCH_DIGEST при последующей сверке, поэтому доставлять
        # ТАКУЮ порцию запрещено вовсе — CORRECTION A.1 A';
        # EI-T1). Проверка — только чтение verbatim-записей.
        for position, record in enumerate(records):
            if not isinstance(record, Mapping):
                reason = (
                    "структурная проверка glue: all_records()["
                    f"{position}] не является Mapping — контрактная "
                    "форма нарушена; доставка НЕ выполнялась")
                self._quarantine(reason)
                raise GlueProtocolError(reason)
            index = record.get("record_index")
            if isinstance(index, bool) or not isinstance(index, int) \
                    or index != position:
                reason = (
                    "структурная проверка glue: record_index журнала "
                    f"не непрерывен 0..n-1 (позиция {position}: "
                    f"record_index={index!r}) — доставляется ТОЛЬКО "
                    "непрерывный суффикс в порядке all_records() "
                    "(EI-T1; CORRECTION A.1 A'); доставка НЕ "
                    "выполнялась")
                self._quarantine(reason)
                raise GlueProtocolError(reason)
        # Шаг 3: суффикс (record_index > watermark) — VERBATIM, без
        # переупаковки/фильтрации/сортировки (обязательство glue №4):
        # элементы — РОВНО объекты all_records(); позиционный срез
        # легален, т.к. непрерывность уже проверена выше. Пустой
        # суффикс (повторная/пустая порция) — observe_many не
        # вызывается; дедупликация Ledger'а страхует повторную
        # доставку (ТЗ §2.4/§2.9).
        suffix: Tuple[Mapping, ...] = tuple(
            records[self._watermark + 1:])
        if suffix:
            try:
                self._ledger.observe_many(DELIVERY_LAYER, suffix)
            except Exception as exc:
                self._quarantine(
                    "доставка observe_many(\"EXECUTION\") не удалась: "
                    f"{type(exc).__name__}: {exc} (ошибка публичного "
                    "API H7.4 передана как есть; watermark НЕ "
                    "двинут; неопределённый результат доставки "
                    "закрывается повторной доставкой через "
                    "существующую дедупликацию — ТЗ §2.5/§2.9)")
                raise
        # Шаг 4: сверка после КАЖДОЙ (в т.ч. пустой) порции (ТЗ §2.7).
        try:
            report = self._ledger.reconcile(self._execution_journal)
        except Exception as exc:
            self._quarantine(
                "сверка reconcile(execution_journal) не удалась: "
                f"{type(exc).__name__}: {exc} (ошибка публичного "
                "API H7.4 передана как есть; watermark НЕ двинут)")
            raise
        if report.status != al_dicts.STATUS_RECONCILED:
            reason = (
                "сверка вернула статус "
                f"{report.status!r} вместо РОВНО RECONCILED — "
                "проблема целостности интеграционного канала (ТЗ "
                f"§2.7; expected_digest={report.expected_digest!r}, "
                f"actual_digest={report.actual_digest!r}, "
                f"observed_count={report.observed_count!r}, "
                f"source_count={report.source_count!r}); никакой "
                "интерпретации причины и никакого авто-лечения")
            self._quarantine(reason)
            raise GlueReconcileStatusError(reason)
        # Шаг 5: ТОЛЬКО после успешной сверки обновляется внутреннее
        # состояние (ТЗ §2.4 п.5). После RECONCILED chain отражает
        # РОВНО полный журнал (source_count == observed_count ==
        # len(records); доингест H7.4 закрыл любой хвост), поэтому
        # watermark = record_index последней записи = len(records)-1
        # (−1 при пустом журнале — INITIAL_WATERMARK без изменений).
        self._watermark = len(records) - 1
        self._last_reconcile_status = report.status
        return DeliveryResult(
            delivered_records=len(suffix),
            journal_count=len(records),
            watermark_after=self._watermark,
            reconcile_status=report.status,
            reconcile_report=report,
            state=self._state,
        )

    # --- внутреннее -------------------------------------------------------------

    def _quarantine(self, reason: str) -> None:
        """Перевод канала в QUARANTINED (ТЗ §2.8): остановка доставки,
        сохранение диагностической причины. БЕЗ изменения источника,
        БЕЗ исправлений журнала, БЕЗ авто-повторов, БЕЗ снятия
        карантина; H7.5 не затрагивается."""
        self._state = STATE_QUARANTINED
        self._quarantine_reason = reason


__all__ = [
    "V2_POLICY_LABEL",
    "STATE_READY",
    "STATE_QUARANTINED",
    "INITIAL_WATERMARK",
    "DELIVERY_LAYER",
    "DeliveryResult",
    "ExecutionAuditCoordinator",
]
