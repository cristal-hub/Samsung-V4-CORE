# audit_ledger/ledger.py
# SAMSUNG V4 — STAGE H.7.4 IMPLEMENTATION. Groups C/D/E/F/G — AUDITLEDSER:
# genesis (OD-2), observe/observe_many (ингест — единственный канал
# записи chain), дедуп слой-записей (IDEMPOTENCY §1.1; OD-4), реестр
# LEDGER-операций по ledger_operation_id (IDEMPOTENCY §1.2; OD-15),
# append-only hash-chain (HASH_CHAIN §2–§5), reconcile/reconcile_digest_
# only (HASH_CHAIN §6), verify_chain, checkpoint (OD-11), recover
# (RESET_AND_RECOVERY §3), audit_summary (OD-13=B), UNRECOVERED-гейты.
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# ГРАНИЦЫ (PUBLIC_API §5; AL-серия): Ledger — пассивный наблюдатель и
# ЕДИНСТВЕННЫЙ писатель глобальной audit-chain (AL-1); читает слои
# ТОЛЬКО через публичный JournalDigestSource-протокол (S-12-зеркало);
# никаких импортов H5/decision_engine/слоёв; никаких часов/случайности/
# I/O/сети/потоков в ядре (N-20; AST-гейт); никакой записи в layer-
# журналы; никакой авто-коррекции инцидентов; RESET не очищает audit
# (AL-11); восстановление — только из собственного AuditJournal (AL-12).
#
# Только stdlib + принятая база H.2 (validators).

from __future__ import annotations

from typing import Any, List, Mapping, Optional, Sequence, Tuple

from validators.canonical import canonical_sha256
from validators.immutability import jsonable_copy

from . import dictionaries as D
from . import reconcile as R
from .errors import (
    AuditConfigError,
    AuditEvaluationError,
    AuditInputError,
    AuditStateError,
)
from .journal import AuditJournal, journal_record_identity_payload
from .model import (
    AuditOperationPolicy,
    AuditRecord,
    ChainVerificationReport,
    ReconciliationReport,
    RunIdentity,
    compute_audit_sha256,
    extract_anchors,
    is_hex64,
    project_identity,
    recompute_source_record_sha256,
    validate_layer_record,
)

# Позиция «до первой записи» в отчётах/снимках (OD-5: индексы с нуля;
# пустая chain не имеет последней записи — маркер -1; не является
# фиктивным значением данных).
EMPTY_CHAIN_POSITION = -1


class _SourceUnavailableError(Exception):
    """ВНУТРЕННИЙ сигнал контроля потока (НЕ публичный API; никогда не
    покидает reconcile()): отказ all_records() у источника, слой
    которого однозначно атрибутируем по закрытому реестру имён
    РЕАЛЬНЫХ журналов (reconcile.py). Отказ источника НЕ подменяется
    пустым набором записей и НЕ трактуется как пустой журнал; несёт
    слой атрибуции — reconcile() фиксирует SOURCE_UNAVAILABLE ПОСЛЕ
    атрибуции (граница №1 §8 API_REFERENCE: reconcile-инцидент
    невозможен ДО атрибуции слоя)."""

    def __init__(self, layer: str, detail: str) -> None:
        super().__init__(detail)
        self.layer = layer


class AuditLedger:
    """H.7.4 Audit & Accounting Ledger — единственный владелец и
    писатель глобальной audit-chain (DC-9; AL-1). Пассивный наблюдатель:
    не источник решений, не торговые вычисления, не записи в другие
    слои (N-10).

    Bootstrap (PUBLIC_API §8): RunIdentity + AuditOperationPolicy →
    конструктор (валидация; audit_config_sha256; RECOVERED_EMPTY при
    пустом журнале / UNRECOVERED при непустом) → при необходимости
    recover() → только после этого observe/reconcile/checkpoint
    легальны.
    """

    def __init__(self, *, run_identity: RunIdentity | Mapping,
                 policy: AuditOperationPolicy | Mapping,
                 journal: Optional[AuditJournal] = None) -> None:
        """fail-closed: некорректная RunIdentity/политика →
        AuditConfigError; policy frozen; audit_config_sha256
        верифицируется. При непустом журнале стартует в статусе
        UNRECOVERED (PD-13-зеркало): до recover() операции записи
        недоступны. Пустой журнал — RECOVERED_EMPTY. run_identity
        журнала сверяется бит-в-бит (чужой прогон → AuditStateError);
        смена audit config при непустом журнале → AuditConfigError
        (OD-14; genesis-привязка audit_policy_version + совместимость
        enabled_layers с записями chain)."""
        if isinstance(run_identity, RunIdentity):
            identity = run_identity
        elif isinstance(run_identity, Mapping):
            identity = RunIdentity.from_mapping(run_identity)
        else:
            raise AuditConfigError(
                "run_identity: ожидается RunIdentity или Mapping формы "
                f"AL-1 (DATA_CONTRACTS §3); получено "
                f"{type(run_identity).__name__}")
        if isinstance(policy, AuditOperationPolicy):
            policy_obj = policy
        elif isinstance(policy, Mapping):
            policy_obj = AuditOperationPolicy.from_mapping(policy)
        else:
            raise AuditConfigError(
                "policy: ожидается AuditOperationPolicy или Mapping "
                f"(AL-5, DATA_CONTRACTS §7); получено "
                f"{type(policy).__name__}")
        if journal is not None and not isinstance(journal, AuditJournal):
            # Структурный допуск для контролируемых тестовых источников
            # (реальный публичный протокол журнала); production-glue
            # передаёт РЕАЛЬНЫЙ AuditJournal.
            for method in ("all_records", "count", "count_for",
                           "digest", "digest_for", "verify_record",
                           "verify_continuity", "journal_for"):
                if not callable(getattr(journal, method, None)):
                    raise AuditConfigError(
                        "journal: ожидается AuditJournal (публичный "
                        f"протокол AL-2); отсутствует метод {method!r}")
        self._run_identity = identity
        self._policy = policy_obj
        self._journal = journal if journal is not None else AuditJournal()
        self._genesis = self._compute_genesis()
        self._chain: List[AuditRecord] = []
        self._dedup_registry: dict = {}
        self._op_registry: dict = {}
        self._anchor: str = self._genesis
        if self._journal.count() == 0:
            self._recovery_status: str = D.RECOVERY_RECOVERED_EMPTY
        else:
            self._recovery_status = D.RECOVERY_UNRECOVERED
            self._bind_nonempty_journal()

    # --- внутренние: genesis/привязка ---------------------------------------

    def _compute_genesis(self) -> str:
        """genesis_sha256 = canonical_sha256({genesis: GENESIS_MARKER,
        run_identity_sha256, audit_policy_version}) (OD-2; HASH_CHAIN
        §2): детерминирован, без времени/случайности; два Ledger'а с
        разными run_identity/политикой дают РАЗНЫЙ genesis."""
        return canonical_sha256({
            "genesis": D.GENESIS_MARKER,
            "run_identity_sha256": self._run_identity.run_identity_sha256,
            "audit_policy_version": self._policy.audit_policy_version,
        })

    def _bind_nonempty_journal(self) -> None:
        """Предварительная привязка непустого журнала (PUBLIC_API §3
        __init__): run_identity первой записи сверяется бит-в-бит
        (чужой прогон → AuditStateError; RUN_IDENTITY_MISMATCH);
        genesis-привязка конфигурации применяется ТОЛЬКО к
        структурно самосогласованной первой записи (смена audit config
        при непустом журнале → AuditConfigError — OD-14). Повреждённая
        первая запись (audit_sha256 не сходится) НЕ диагностируется
        здесь — fail-closed верификация recover() сообщит точную
        причину (GENESIS_MISMATCH/AUDIT_SHA_MISMATCH и т.д.);
        совместимость enabled_layers с фактами chain."""
        records = self._journal.all_records()
        first = records[0]
        if not isinstance(first, Mapping):
            return  # структурный дефект выявит recover() (fail-closed)
        payload = first.get("payload")
        if not isinstance(payload, Mapping):
            return
        stored_identity = payload.get("run_identity")
        if isinstance(stored_identity, Mapping):
            if jsonable_copy(dict(stored_identity)) != \
                    self._run_identity.as_dict():
                raise AuditStateError(
                    "run_identity журнала не совпадает с конфигурацией "
                    "бит-в-бит — чужой прогон не «продолжается» "
                    "(RUN_IDENTITY_MISMATCH; AL-13; "
                    "RESET_AND_RECOVERY §3.3 №3)")
        try:
            AuditRecord.from_mapping(payload)
        except Exception:
            return  # повреждённая запись — диагностика recover()
        prev_first = payload.get("prev_audit_sha256")
        if is_hex64(prev_first) and prev_first != self._genesis:
            raise AuditConfigError(
                "смена audit config при непустом журнале запрещена "
                "(OD-14; PD-17-зеркало): genesis конфигурации не "
                "совпадает с prev_audit_sha256 первой записи chain "
                "(audit_policy_version привязан genesis — HASH_CHAIN §2; "
                "GENESIS_MISMATCH-семантика)")
        for jrec in records:
            if not isinstance(jrec, Mapping):
                continue
            jpayload = jrec.get("payload")
            if not isinstance(jpayload, Mapping):
                continue
            layer = jpayload.get("layer")
            if isinstance(layer, str) and \
                    layer not in self._policy.enabled_layers:
                raise AuditConfigError(
                    "смена audit config при непустом журнале запрещена "
                    f"(OD-14): слой {layer!r} имеет записи в chain, но "
                    "отсутствует в enabled_layers конфигурации")

    # --- восстановление (PD-13-зеркало; RESET_AND_RECOVERY §3) --------------

    def recover(self) -> None:
        """Детерминированный replay СОБСТВЕННОГО AuditJournal:
        непрерывность record_index, верификация chain от genesis,
        пересборка реестра дедупа слой-записей и реестра LEDGER-операций;
        дефект → AuditStateError (UNRECOVERED; fail-closed; никакой
        частичный реставрации). БЕЗ обращения к слой-журналам
        (собственный журнал — единственный источник восстановления;
        mirror TF-11). Повторный recover() — no-op (перепроверка)."""
        journal_records = self._journal.all_records()
        # §3.3 шаг 1: непрерывность record_index (дыра → fail-closed).
        self._journal.verify_continuity()
        # §3.3 шаг 2: верификация chain — структура записей, audit_index,
        # prev-сцепка, пересчёт audit_sha256 по ЕДИНОЙ проекции P-ID.
        chain: List[AuditRecord] = []
        prev_hash = self._genesis
        for position, jrec in enumerate(journal_records):
            if not isinstance(jrec, Mapping):
                raise AuditStateError(
                    f"AuditJournal[{position}]: запись не является "
                    "Mapping — дефект журнала (JOURNAL_DEFECT); "
                    "UNRECOVERED")
            self._journal.verify_record(jrec)
            payload = jrec.get("payload")
            try:
                record = AuditRecord.from_mapping(payload)
            except AuditStateError:
                raise
            except Exception as exc:  # структурный дефект payload
                raise AuditStateError(
                    f"AuditJournal[{position}].payload: структурный "
                    f"дефект AuditRecord ({exc}) — JOURNAL_DEFECT; "
                    "UNRECOVERED") from exc
            if record.audit_index != position:
                raise AuditStateError(
                    "audit_index непрерывен 0..n-1 (иначе "
                    f"INDEX_DISCONTINUITY): позиция {position} несёт "
                    f"audit_index={record.audit_index!r} — fail-closed")
            if record.prev_audit_sha256 != prev_hash:
                reason = (D.REASON_GENESIS_MISMATCH if position == 0
                          else D.REASON_PREV_LINK_MISMATCH)
                raise AuditStateError(
                    f"верификация chain: {reason} на позиции {position} "
                    f"(ожидалось {prev_hash!r}, получено "
                    f"{record.prev_audit_sha256!r}) — UNRECOVERED; "
                    "никакой авто-коррекции")
            # audit_sha256 уже пересчитан/верифицирован конструктором
            # (единое правило P-ID — AUDIT_RECORD_MODEL §3.3).
            chain.append(record)
            prev_hash = record.audit_sha256
        # §3.3 шаг 3: run_identity всех записей == конфигурации
        # бит-в-бит (чужой прогон не «продолжается»).
        config_identity = self._run_identity.as_dict()
        for record in chain:
            if jsonable_copy(dict(record.run_identity)) != config_identity:
                raise AuditStateError(
                    f"run_identity записи audit_index="
                    f"{record.audit_index} не совпадает с конфигурацией "
                    "бит-в-бит — RUN_IDENTITY_MISMATCH → UNRECOVERED "
                    "(чужой прогон; AL-13)")
        # §3.3 шаг 4: пересборка реестров (IDEMPOTENCY §1.1/§1.2).
        dedup_registry: dict = {}
        op_registry: dict = {}
        for record in chain:
            if record.layer == D.LAYER_LEDGER:
                self._verify_ledger_operation_id(record)
                op_id = record.payload["ledger_operation_id"]
                if op_id in op_registry:
                    raise AuditStateError(
                        "дубликат ledger_operation_id в chain "
                        f"({op_id!r}) — DUPLICATE_CONFLICT; UNRECOVERED "
                        "(fail-closed)")
                op_registry[op_id] = record
            else:
                key = (record.layer, record.record_sha256)
                if key in dedup_registry:
                    raise AuditStateError(
                        "дубликат ключа дедуп-реестра в chain "
                        f"{key!r} — DUPLICATE_CONFLICT; UNRECOVERED "
                        "(fail-closed; конфликт «тот же ключ, другое "
                        "содержимое» невозможен по построению — "
                        "IDEMPOTENCY §1.1)")
                dedup_registry[key] = record
        # Успех → RECOVERED (+ идемпотентная перепроверка при повторе).
        self._chain = chain
        self._dedup_registry = dedup_registry
        self._op_registry = op_registry
        self._anchor = prev_hash
        self._recovery_status = (D.RECOVERY_RECOVERED if chain
                                 else D.RECOVERY_RECOVERED_EMPTY)

    def _verify_ledger_operation_id(self, record: AuditRecord) -> None:
        """Пересчёт ledger_operation_id из payload по закрытым per-kind
        формам §6.2 и сверка со значением в payload (IDEMPOTENCY §1.2;
        несовпадение → JOURNAL_DEFECT → fail-closed)."""
        kind = record.record_kind
        if kind not in D.LEDGER_RECORD_KINDS:
            raise AuditStateError(
                f"LEDGER-запись audit_index={record.audit_index}: kind "
                f"{kind!r} вне закрытого словаря LEDGER_RECORD_KINDS "
                f"{list(D.LEDGER_RECORD_KINDS)} — JOURNAL_DEFECT "
                "(fail-closed)")
        payload = record.payload
        op_id_stored = payload.get("ledger_operation_id")
        scope_fields = D.LEDGER_OP_SCOPE_FIELDS[kind]
        missing = [name for name in scope_fields if name not in payload]
        if missing:
            raise AuditStateError(
                f"LEDGER-запись audit_index={record.audit_index}: payload "
                f"не несёт полный op_scope {missing} (закрытая per-kind "
                "форма §6.2) — JOURNAL_DEFECT (fail-closed)")
        op_id_expected = D.ledger_operation_id(
            kind, D.op_scope_of(kind, payload))
        if op_id_stored != op_id_expected or not is_hex64(op_id_stored):
            raise AuditStateError(
                f"LEDGER-запись audit_index={record.audit_index}: "
                "ledger_operation_id не сходится с пересчётом из "
                f"op_scope (ожидалось {op_id_expected!r}, получено "
                f"{op_id_stored!r}) — JOURNAL_DEFECT → UNRECOVERED "
                "(fail-closed; RESET_AND_RECOVERY §3.4 №8)")

    # --- гейты и внутренние проверки -----------------------------------------

    def _require_ready(self) -> None:
        """UNRECOVERED-гейт (RESET_AND_RECOVERY §3.2): только recover();
        observe/reconcile/checkpoint/чтение chain → AuditStateError
        («нельзя притворяться, что состояние сохранилось» — PD-13)."""
        if self._recovery_status == D.RECOVERY_UNRECOVERED:
            raise AuditStateError(
                "операция недоступна при UNRECOVERED: журнал непустой и "
                "recover() не завершён (PD-13-зеркало; "
                "RESET_AND_RECOVERY §3.2) — выполните recover()")

    def _validate_observe_layer(self, layer: Any) -> str:
        """Закрытые границы layer (IDEMPOTENCY §2 №5/№6/№7):
        unknown layer / layer="LEDGER" / disabled-слой → AuditInputError
        (fail-closed, не тихий пропуск).

        STAGE 1 EI-11: безусловная fail-closed ветка «layer EXECUTION:
        резерв H.7.5» (база ledger.py:357-360) УДАЛЕНА. При действующей
        v1-политике observe("EXECUTION", …) по-прежнему завершается
        AuditInputError — через ОБЩИЙ disabled-layer контроль ниже
        (EXECUTION отсутствует в V1_ENABLED_LAYERS); никаких обходов
        disabled-layer контроля. Реальная доступность EXECUTION —
        только с политикой v2 (Stage 2)."""
        if not isinstance(layer, str) or layer not in D.AUDIT_LAYERS:
            raise AuditInputError(
                f"layer {layer!r} вне закрытого словаря AUDIT_LAYERS "
                f"{list(D.AUDIT_LAYERS)} (расширение — отдельное решение "
                "владельца, N-20)")
        if layer == D.LAYER_LEDGER:
            raise AuditInputError(
                "observe(\"LEDGER\") запрещён: LEDGER-записи создаются "
                "ТОЛЬКО операциями самого Ledger'а (AL-TF-10; "
                "корректировка PHASE 1.1 №4; generic-ingest отсутствует)")
        if layer not in self._policy.enabled_layers:
            raise AuditInputError(
                f"layer {layer!r} выключен в enabled_layers конфигурации "
                "— fail-closed, не тихий пропуск (DATA_CONTRACTS §7)")
        return layer

    @staticmethod
    def _validate_processing_timestamp(value: Any) -> None:
        if value is not None and \
                (not isinstance(value, str) or not value):
            raise AuditInputError(
                "processing_timestamp: ожидается непустая строка (метка "
                f"владельца, V-9=B) или None; получено {value!r}")

    @staticmethod
    def _validate_rid(value: Any) -> None:
        if value is not None and \
                (not isinstance(value, str) or not value):
            raise AuditInputError(
                "runtime_instance_id: ожидается непустая строка или "
                f"None; получено {value!r}")

    # --- ингест (единственный канал записи chain; PUBLIC_API §3) -------------

    def observe(self, layer: str, record: Mapping[str, Any], *,
                processing_timestamp: Optional[str] = None) -> AuditRecord:
        """Наблюдение ОДНОЙ слой-записи (порядок — T-1 glue). Валидация
        per-layer (AUDIT_RECORD_MODEL §4) → пересчёт record_sha256 по
        контракту ИСТОЧНИКА → дедуп (layer, record_sha256 hex64) →
        append chain. Повтор → no-op (возвращает AuditRecord новой
        записи или РОВНО ту же ранее записанную AuditRecord). Дефект
        хеша → LEDGER-инцидент + AuditEvaluationError (запись в chain
        НЕ попадает). Структурно некорректный вход → AuditInputError
        (НОЛЬ эффектов)."""
        self._require_ready()
        layer = self._validate_observe_layer(layer)
        self._validate_processing_timestamp(processing_timestamp)
        record_json = validate_layer_record(layer, record)
        return self._observe_validated(layer, record_json,
                                       processing_timestamp)

    def observe_many(self, layer: str, records: Sequence[Mapping], *,
                     processing_timestamp: Optional[str] = None) -> tuple:
        """Пакетное наблюдение (типично: all_records() слоя);
        идемпотентно; порядок сохраняется. Структурная валидация ВСЕХ
        элементов выполняется ДО первого append (класс A — ноль
        эффектов на отказ валидации любого элемента); дефект хеша
        элемента → LEDGER-инцидент + AuditEvaluationError (записи до
        дефектного элемента — полные зафиксированные факты; повторный
        вызов после исправления источника идемпотентен)."""
        self._require_ready()
        layer = self._validate_observe_layer(layer)
        self._validate_processing_timestamp(processing_timestamp)
        if isinstance(records, (str, bytes, Mapping)) or \
                not isinstance(records, Sequence):
            raise AuditInputError(
                "records: ожидается последовательность Mapping-записей "
                f"слоя (форма all_records()); получено "
                f"{type(records).__name__}")
        sequence = tuple(records)
        validated = [validate_layer_record(layer, record)
                     for record in sequence]
        results = []
        for record_json in validated:
            results.append(self._observe_validated(layer, record_json,
                                                   processing_timestamp))
        return tuple(results)

    def _observe_validated(self, layer: str, record_json: Mapping,
                           processing_timestamp: Optional[str]) -> AuditRecord:
        """Верифицированный путь наблюдения: пересчёт source identity →
        дедуп → сборка AuditRecord → АТОМАРНЫЙ append (все проверки до
        первой мутации; append журнала — единственная мутация,
        реестры/якорь обновляются сразу после — без частичных
        состояний; AL-TF-17)."""
        claimed = record_json["record_sha256"]
        recomputed = recompute_source_record_sha256(layer, record_json)
        if recomputed != claimed:
            # §2 №3: дефектная запись НЕ попадает в chain; инцидент
            # фиксирует ТОЛЬКО заявленный/пересчитанный хеш и причину
            # (БЕЗ внедрения дефектного payload — AL-TF-14); ключ
            # дедуп-реестра НЕ занимает (повтор после исправления
            # источника легален).
            self._record_integrity_incident(
                reason_code=D.REASON_LAYER_RECORD_SHA_MISMATCH,
                subject_layer=layer,
                subject_record_sha256=claimed,
                recomputed_record_sha256=recomputed,
                runtime_instance_id=record_json["runtime_instance_id"])
            raise AuditEvaluationError(
                f"слой-запись {layer}: пересчёт record_sha256 не сошёлся "
                f"(заявлено {claimed!r}, пересчитано {recomputed!r}) — "
                "дефектная запись в chain НЕ попадает; LEDGER-инцидент "
                "ledger_integrity_violation зафиксирован (AuditRecord "
                "MODEL §4 п.2)")
        key = (layer, recomputed)
        existing = self._dedup_registry.get(key)
        if existing is not None:
            # §1.1: повторная доставка ТОЙ ЖЕ слой-записи → no-op БЕЗ
            # новой audit-записи; детерминированный ответ.
            return existing
        decision_sha256, event_id, stream_epoch = extract_anchors(
            layer, record_json["kind"], record_json["payload"])
        audit_record = AuditRecord(
            audit_index=len(self._chain),
            layer=layer,
            record_kind=record_json["kind"],
            record_sha256=recomputed,
            decision_sha256=decision_sha256,
            runtime_instance_id=record_json["runtime_instance_id"],
            event_id=event_id,
            stream_epoch=stream_epoch,
            payload=record_json,
            run_identity=self._run_identity.as_dict(),
            event_time=record_json.get("event_time"),
            processing_timestamp=processing_timestamp,
            prev_audit_sha256=self._anchor,
        )
        self._journal.append(
            kind=audit_record.record_kind,
            runtime_instance_id=audit_record.runtime_instance_id,
            event_time=audit_record.event_time,
            payload=audit_record.as_dict(),
        )
        # --- commit (атомарный; после append реестры не могут отказать)
        self._chain.append(audit_record)
        self._anchor = audit_record.audit_sha256
        self._dedup_registry[key] = audit_record
        return audit_record

    # --- LEDGER-записи и реестр операций (OD-15) ------------------------------

    def _append_ledger_record(self, kind: str,
                              payload_scope_and_evidence: Mapping,
                              *,
                              runtime_instance_id: Optional[str],
                              ) -> AuditRecord:
        """Сборка и append собственной LEDGER-записи (layer=LEDGER;
        record_sha256=None — OD-3; ledger_operation_id в payload — §6.1).
        Повтор РОВНО идентичной операции (op_id присутствует в реестре
        §1.2) → no-op: возвращается РОВНО ранее записанная AuditRecord
        (детерминированный ответ; IDEMPOTENCY §1.2)."""
        payload = jsonable_copy(dict(payload_scope_and_evidence))
        op_id = D.ledger_operation_id(
            kind, D.op_scope_of(kind, payload))
        existing = self._op_registry.get(op_id)
        if existing is not None:
            return existing
        payload["ledger_operation_id"] = op_id
        audit_record = AuditRecord(
            audit_index=len(self._chain),
            layer=D.LAYER_LEDGER,
            record_kind=kind,
            record_sha256=None,
            decision_sha256=None,
            runtime_instance_id=runtime_instance_id,
            event_id=None,
            stream_epoch=None,
            payload=payload,
            run_identity=self._run_identity.as_dict(),
            event_time=None,
            processing_timestamp=None,
            prev_audit_sha256=self._anchor,
        )
        self._journal.append(
            kind=kind,
            runtime_instance_id=runtime_instance_id,
            event_time=None,
            payload=audit_record.as_dict(),
        )
        self._chain.append(audit_record)
        self._anchor = audit_record.audit_sha256
        self._op_registry[op_id] = audit_record
        return audit_record

    def _record_integrity_incident(self, *, reason_code: str,
                                   subject_layer: Optional[str],
                                   subject_record_sha256: Optional[str],
                                   recomputed_record_sha256: Optional[str],
                                   runtime_instance_id: Optional[str]
                                   ) -> AuditRecord:
        """LEDGER-инцидент ledger_integrity_violation (AUDIT_RECORD_MODEL
        §6): payload содержит ТОЛЬКО причину/хеши/subject (БЕЗ внедрения
        дефектного содержимого — AL-TF-14); detected_at_audit_index —
        доказательное поле вне op_scope (§6.2). Идемпотентность
        инцидента — §1.2 (РОВНО тот же дефект повторно → no-op)."""
        payload = {
            "reason_code": reason_code,
            "subject_layer": subject_layer,
            "subject_record_sha256": subject_record_sha256,
            "recomputed_record_sha256": recomputed_record_sha256,
            "runtime_instance_id": runtime_instance_id,
            "detected_at_audit_index": (
                self._chain[-1].audit_index if self._chain
                else EMPTY_CHAIN_POSITION),
        }
        return self._append_ledger_record(
            D.LEDGER_KIND_INTEGRITY_VIOLATION, payload,
            runtime_instance_id=runtime_instance_id)

    # --- сверка (N-10; DC-9 [ФАКТ]; HASH_CHAIN §6) ----------------------------

    def reconcile(self, source, *,
                  runtime_instance_id: Optional[str] = None
                  ) -> ReconciliationReport:
        """Сверка слой-журнала с chain (доингест хвоста → полнота →
        digest; HASH_CHAIN §6.1). source — объект публичного
        журнального протокола §4. Итог — ReconciliationReport +
        LEDGER-записи (факт сверки — ledger_reconciliation; инциденты —
        ledger_digest_mismatch/ledger_completeness_violation; статус
        SOURCE_UNAVAILABLE — инцидент-запись ledger_reconciliation с
        соответствующим статусом, В Т.Ч. отказ all_records() у
        РЕАЛЬНОГО журнала после атрибуции слоя (корректировка PHASE
        2.1 №2: отказ НЕ подменяется пустым журналом); идемпотентность
        §1.2, OD-15). НИКАКОЙ авто-коррекции."""
        self._require_ready()
        self._validate_rid(runtime_instance_id)
        # Атрибуция источника слою (закрытая процедура — reconcile.py).
        try:
            records = self._source_all_records(source)
        except _SourceUnavailableError as unavailable:
            # Отказ all_records() у РЕАЛЬНОГО журнала: слой
            # атрибутируем однозначно по закрытому реестру имён, но
            # записи недоступны → SOURCE_UNAVAILABLE ПОСЛЕ атрибуции
            # (корректировка PHASE 2.1 №2; граница №1 §8). Отказ НЕ
            # подменяется пустым набором: никакого доингеста
            # фиктивного журнала, никакого ложного
            # RECONCILED/MISMATCH_COUNT; expected/actual/source_count
            # = None (AL-3; None ≠ 0); observed_count — РЕАЛЬНОЕ число
            # записей слоя, уже отражённых в chain (не фиктивный 0).
            layer = unavailable.layer
            observed_count = sum(
                1 for record in self._chain
                if record.layer == layer and
                (runtime_instance_id is None or
                 record.runtime_instance_id == runtime_instance_id))
            checked_at = (self._chain[-1].audit_index if self._chain
                          else EMPTY_CHAIN_POSITION)
            return self._finish_reconciliation(
                layer=layer, source_id=None,
                runtime_instance_id=runtime_instance_id,
                status=D.STATUS_SOURCE_UNAVAILABLE,
                expected_digest=None, actual_digest=None,
                observed_count=observed_count, source_count=None,
                checked_at=checked_at, incident_kind=None)
        layer = self._resolve_source_layer(source, records)
        # Доингест хвоста (HASH_CHAIN §6.1 шаг 1): записи источника,
        # ещё не отражённые в chain, наблюдаются через observe_many —
        # устраняет ложные расхождения отставания.
        self.observe_many(layer, records)
        observed_payloads = [
            record.payload for record in self._chain
            if record.layer == layer and
            (runtime_instance_id is None or
             record.runtime_instance_id == runtime_instance_id)]
        observed_count = len(observed_payloads)
        checked_at = (self._chain[-1].audit_index if self._chain
                      else EMPTY_CHAIN_POSITION)
        # Полнота (шаг 2).
        source_count = self._source_count(source, runtime_instance_id)
        if source_count is None:
            return self._finish_reconciliation(
                layer=layer, source_id=None,
                runtime_instance_id=runtime_instance_id,
                status=D.STATUS_SOURCE_UNAVAILABLE,
                expected_digest=None, actual_digest=None,
                observed_count=observed_count, source_count=None,
                checked_at=checked_at, incident_kind=None)
        expected_digest = R.expected_layer_digest(layer, observed_payloads)
        if source_count != observed_count:
            # MISMATCH_COUNT: возникает ПОСЛЕ успешного доингеста, если
            # source_count и observed_count расходятся; в частности,
            # это может означать, что в chain присутствуют записи,
            # отсутствующие в текущем источнике, либо что счётчики
            # источника расходятся с фактическим содержимым (проверяемое
            # условие — source_count != observed_count на L630).
            # Дайджесты фиксируются честно (ожидаемый — из наблюдённой
            # последовательности, фактический — публичный digest
            # источника).
            actual_digest = self._source_digest(source,
                                                runtime_instance_id)
            if actual_digest is None:
                return self._finish_reconciliation(
                    layer=layer, source_id=None,
                    runtime_instance_id=runtime_instance_id,
                    status=D.STATUS_SOURCE_UNAVAILABLE,
                    expected_digest=None, actual_digest=None,
                    observed_count=observed_count, source_count=None,
                    checked_at=checked_at, incident_kind=None)
            return self._finish_reconciliation(
                layer=layer, source_id=None,
                runtime_instance_id=runtime_instance_id,
                status=D.STATUS_MISMATCH_COUNT,
                expected_digest=expected_digest,
                actual_digest=actual_digest,
                observed_count=observed_count,
                source_count=source_count,
                checked_at=checked_at,
                incident_kind=D.LEDGER_KIND_COMPLETENESS_VIOLATION)
        # Digest (шаг 3) — РОВНО по контрактной композиции источника,
        # БЕЗ проекции P-ID (HASH_CHAIN §6.1).
        actual_digest = self._source_digest(source, runtime_instance_id)
        if actual_digest is None:
            return self._finish_reconciliation(
                layer=layer, source_id=None,
                runtime_instance_id=runtime_instance_id,
                status=D.STATUS_SOURCE_UNAVAILABLE,
                expected_digest=None, actual_digest=None,
                observed_count=observed_count, source_count=None,
                checked_at=checked_at, incident_kind=None)
        status = (D.STATUS_RECONCILED if actual_digest == expected_digest
                  else D.STATUS_MISMATCH_DIGEST)
        return self._finish_reconciliation(
            layer=layer, source_id=None,
            runtime_instance_id=runtime_instance_id,
            status=status,
            expected_digest=expected_digest,
            actual_digest=actual_digest,
            observed_count=observed_count,
            source_count=source_count,
            checked_at=checked_at,
            incident_kind=(None if status == D.STATUS_RECONCILED
                           else D.LEDGER_KIND_DIGEST_MISMATCH))

    def reconcile_digest_only(self, source, *,
                              expected_digest: str,
                              runtime_instance_id: Optional[str] = None
                              ) -> ReconciliationReport:
        """Digest-only сверка ВНЕШНЕГО источника без per-record identity
        (H.6 DecisionJournal; OD-10; HASH_CHAIN §6.2). Отчёт:
        layer=None, source_id="DECISION_JOURNAL" (DIGEST_ONLY_SOURCES);
        scope — digest()/digest_for(runtime_instance_id) источника;
        source_count из count()/count_for(); observed_count — None
        (per-record наблюдения источника не существует); MISMATCH_COUNT
        не применим. expected_digest — hex64, ПРЕДОСТАВЛЯЕТСЯ владельцем
        (Ledger НЕ вычисляет и не выдумывает его — AL-6); отсутствие
        базлайна → AuditInputError (fail-closed). Идемпотентность —
        §1.2 (OD-15)."""
        self._require_ready()
        self._validate_rid(runtime_instance_id)
        if not is_hex64(expected_digest):
            raise AuditInputError(
                "expected_digest: ожидается SHA-256 hexdigest, "
                "ПРЕДОСТАВЛЕННЫЙ владельцем (базлайн; Ledger не "
                "вычисляет и не выдумывает digest H.6 — AL-6, "
                "HASH_CHAIN §6.2); получено "
                f"{expected_digest!r}")
        checked_at = (self._chain[-1].audit_index if self._chain
                      else EMPTY_CHAIN_POSITION)
        actual_digest = self._source_digest(source, runtime_instance_id)
        source_count = self._source_count(source, runtime_instance_id)
        if actual_digest is None or source_count is None:
            return self._finish_reconciliation(
                layer=None, source_id=D.DIGEST_ONLY_DECISION_JOURNAL,
                runtime_instance_id=runtime_instance_id,
                status=D.STATUS_SOURCE_UNAVAILABLE,
                expected_digest=None, actual_digest=None,
                observed_count=None, source_count=None,
                checked_at=checked_at, incident_kind=None)
        status = (D.STATUS_RECONCILED if actual_digest == expected_digest
                  else D.STATUS_MISMATCH_DIGEST)
        return self._finish_reconciliation(
            layer=None, source_id=D.DIGEST_ONLY_DECISION_JOURNAL,
            runtime_instance_id=runtime_instance_id,
            status=status,
            expected_digest=expected_digest,
            actual_digest=actual_digest,
            observed_count=None,
            source_count=source_count,
            checked_at=checked_at,
            incident_kind=(None if status == D.STATUS_RECONCILED
                           else D.LEDGER_KIND_DIGEST_MISMATCH))

    # --- служебные вызовы источника (fail-closed → SOURCE_UNAVAILABLE) -------

    @staticmethod
    def _source_all_records(source) -> Tuple[Mapping, ...]:
        """all_records() источника — fail-closed БЕЗ подмены отказа
        пустым набором (корректировка PHASE 2.1 №2):
          - отказ вызова у РЕАЛЬНОГО журнала (имя класса в закрытом
            реестре reconcile.py) → _SourceUnavailableError со слоем
            атрибуции: источник недоступен, но слой известен —
            reconcile() зафиксирует SOURCE_UNAVAILABLE ПОСЛЕ атрибуции;
          - отказ вызова у неатрибутируемого источника → AuditInputError
            (retryable; инцидент по закрытой форме §6.2 не заполняем
            честно — layer неизвестен; «успеха по умолчанию» нет —
            AL-TF-15);
          - None/не-Sequence результат — нарушение контрактной формы
            входа (PUBLIC_API §4) → AuditInputError; None НЕ трактуется
            как пустой журнал (fail-closed, ноль эффектов).
        Пустая Sequence — легальный пустой журнал (RECONCILED 0==0)."""
        try:
            records = source.all_records()
        except Exception as exc:
            class_layer = R.REAL_JOURNAL_CLASS_NAMES.get(
                type(source).__name__)
            if class_layer is None:
                raise AuditInputError(
                    "источник сверки не отвечает публичным API "
                    f"all_records() ({type(exc).__name__}: {exc}) и "
                    "неатрибутируем по имени класса — дефект вызова; "
                    "повтор после восстановления источника") from exc
            raise _SourceUnavailableError(
                class_layer,
                f"источник {type(source).__name__} (слой {class_layer}) "
                f"отказал в all_records() ({type(exc).__name__}: {exc}) "
                "— отказ источника НЕ трактуется как пустой журнал; "
                "SOURCE_UNAVAILABLE после атрибуции слоя") from exc
        if records is None:
            raise AuditInputError(
                "all_records(): ожидается последовательность записей "
                "(tuple); получено None — нарушение контрактной формы "
                "входа (None НЕ трактуется как пустой журнал; "
                "fail-closed)")
        if isinstance(records, (str, bytes, Mapping)) or \
                not isinstance(records, Sequence):
            raise AuditInputError(
                "all_records(): ожидается последовательность записей "
                f"(tuple); получено {type(records).__name__} — дефект "
                "вызова")
        return tuple(records)

    def _source_count(self, source,
                      runtime_instance_id: Optional[str]) -> Optional[int]:
        try:
            value = (source.count() if runtime_instance_id is None
                     else source.count_for(runtime_instance_id))
        except Exception:
            return None
        if isinstance(value, bool) or not isinstance(value, int) or \
                value < 0:
            return None
        return value

    def _source_digest(self, source,
                       runtime_instance_id: Optional[str]) -> Optional[str]:
        try:
            value = (source.digest() if runtime_instance_id is None
                     else source.digest_for(runtime_instance_id))
        except Exception:
            return None
        if not is_hex64(value):
            return None
        return value

    def _resolve_source_layer(self, source,
                              records: Tuple[Mapping, ...]) -> str:
        layer = R.infer_source_layer(source, records)
        return layer

    def _finish_reconciliation(self, *, layer: Optional[str],
                               source_id: Optional[str],
                               runtime_instance_id: Optional[str],
                               status: str,
                               expected_digest: Optional[str],
                               actual_digest: Optional[str],
                               observed_count: Optional[int],
                               source_count: Optional[int],
                               checked_at: int,
                               incident_kind: Optional[str],
                               ) -> ReconciliationReport:
        """Фиксация результата сверки: ReconciliationReport (AL-3) +
        LEDGER-запись ledger_reconciliation (факт — успех и инцидент) +
        при MISMATCH_* — LEDGER-инцидент соответствующего kind
        (AUDIT_RECORD_MODEL §6; HASH_CHAIN §6.1 шаг 4). Идемпотентность
        обеих записей — реестр §1.2 (РОВНО идентичный повтор результата
        → no-op; РАЗНЫЙ результат → новая запись — маскировка
        невозможна, AL-TF-20)."""
        report = ReconciliationReport(
            layer=layer,
            source_id=source_id,
            runtime_instance_id=runtime_instance_id,
            status=status,
            expected_digest=expected_digest,
            actual_digest=actual_digest,
            observed_count=observed_count,
            source_count=source_count,
            checked_at_audit_index=checked_at,
        )
        reconciliation_payload = dict(report.as_dict())
        reconciliation_payload.pop("checked_at_audit_index")
        self._append_ledger_record(
            D.LEDGER_KIND_RECONCILIATION, reconciliation_payload,
            runtime_instance_id=runtime_instance_id)
        if incident_kind is not None:
            self._append_ledger_record(
                incident_kind, dict(reconciliation_payload),
                runtime_instance_id=runtime_instance_id)
        return report

    # --- чтение chain -----------------------------------------------------------

    def audit_records(self) -> Tuple[AuditRecord, ...]:
        """Все записи chain (порядок audit_index; frozen AuditRecord)."""
        self._require_ready()
        return tuple(self._chain)

    def audit_for(self, runtime_instance_id: str) -> Tuple[AuditRecord, ...]:
        """Записи экземпляра (порядок chain; записи с
        runtime_instance_id=None не принадлежат ни одному экземпляру —
        None-семантика сохранена)."""
        self._require_ready()
        self._validate_rid(runtime_instance_id)
        return tuple(record for record in self._chain
                     if record.runtime_instance_id == runtime_instance_id)

    def audit_count(self) -> int:
        self._require_ready()
        return len(self._chain)

    def audit_count_for(self, runtime_instance_id: str) -> int:
        self._require_ready()
        self._validate_rid(runtime_instance_id)
        return len(self.audit_for(runtime_instance_id))

    def audit_digest(self) -> str:
        """Канонический digest всей chain (mirror journal.digest() —
        одна последовательность; DATA_CONTRACTS §4)."""
        self._require_ready()
        return self._journal.digest()

    def audit_digest_for(self, runtime_instance_id: str) -> str:
        self._require_ready()
        self._validate_rid(runtime_instance_id)
        return self._journal.digest_for(runtime_instance_id)

    def last_audit_sha256(self) -> str:
        """Текущий якорь chain (genesis при пустой chain — PUBLIC_API
        §3)."""
        self._require_ready()
        return self._anchor

    def observed_count(self, layer: str) -> int:
        """Число записей слоя, отражённых в chain (dedup-реестр §1.1)."""
        self._require_ready()
        if not isinstance(layer, str) or layer not in D.AUDIT_LAYERS:
            raise AuditInputError(
                f"layer {layer!r} вне закрытого словаря AUDIT_LAYERS")
        return sum(1 for record in self._chain
                   if record.layer == layer)

    def observed_count_for(self, layer: str,
                           runtime_instance_id: str) -> int:
        self._require_ready()
        if not isinstance(layer, str) or layer not in D.AUDIT_LAYERS:
            raise AuditInputError(
                f"layer {layer!r} вне закрытого словаря AUDIT_LAYERS")
        self._validate_rid(runtime_instance_id)
        return sum(1 for record in self._chain
                   if record.layer == layer and
                   record.runtime_instance_id == runtime_instance_id)

    # --- сводки (N-10; OD-13=B — единственная сводка v1) -------------------

    def audit_summary(self) -> Mapping:
        """Детерминированная READ-ONLY сводка по СОБСТВЕННОЙ chain:
        {audit_count, by_layer, by_record_kind, by_runtime_instance_id,
        count_without_instance}. Никаких торговых вычислений (N-10);
        отсутствующее значение не подменяется (None-семантика:
        безынстансные записи — в count_without_instance, фиктивный
        ключ-заменитель НЕ вводится). position_accounting_summary в v1
        ОТСУТСТВУЕТ (deferred scope — OD-13=B)."""
        self._require_ready()
        by_layer: dict = {}
        by_record_kind: dict = {}
        by_runtime_instance_id: dict = {}
        count_without_instance = 0
        for record in self._chain:
            by_layer[record.layer] = by_layer.get(record.layer, 0) + 1
            kinds = by_record_kind.setdefault(record.layer, {})
            kinds[record.record_kind] = \
                kinds.get(record.record_kind, 0) + 1
            if record.runtime_instance_id is None:
                count_without_instance += 1
            else:
                by_runtime_instance_id[record.runtime_instance_id] = \
                    by_runtime_instance_id.get(
                        record.runtime_instance_id, 0) + 1
        return {
            "audit_count": len(self._chain),
            "by_layer": {layer: by_layer[layer]
                         for layer in sorted(by_layer)},
            "by_record_kind": {
                layer: {kind: kinds[kind] for kind in sorted(kinds)}
                for layer, kinds in sorted(by_record_kind.items())},
            "by_runtime_instance_id": {
                rid: by_runtime_instance_id[rid]
                for rid in sorted(by_runtime_instance_id)},
            "count_without_instance": count_without_instance,
        }

    # --- целостность (HASH_CHAIN §4) ----------------------------------------

    def _chain_violation_incident(self, reason_code: str,
                                  subject: Mapping,
                                  recomputed: Optional[str],
                                  position: int) -> AuditRecord:
        """LEDGER-инцидент BROKEN-верификации (причина/позиция БЕЗ
        внедрения подозрительного содержимого — HASH_CHAIN §4)."""
        return self._record_integrity_incident(
            reason_code=reason_code,
            subject_layer=subject.get("layer"),
            subject_record_sha256=subject.get("record_sha256"),
            recomputed_record_sha256=recomputed,
            runtime_instance_id=subject.get("runtime_instance_id"))

    def verify_chain(self) -> ChainVerificationReport:
        """Полная проверка chain (HASH_CHAIN §4 — полный проход O(n),
        check-major по нумерации §4); BROKEN — тоже возвращает отчёт +
        LEDGER-инцидент (не «тихо»); никакой авто-коррекции."""
        self._require_ready()
        payloads: List[Mapping] = []
        for jrec in self._journal.all_records():
            payload = jrec.get("payload") if isinstance(jrec, Mapping) \
                else None
            if not isinstance(payload, Mapping) or \
                    set(payload.keys()) != set(
                        ("audit_index", "layer", "record_kind",
                         "record_sha256", "decision_sha256",
                         "runtime_instance_id", "event_id",
                         "stream_epoch", "payload", "run_identity",
                         "event_time", "processing_timestamp",
                         "prev_audit_sha256", "audit_sha256")):
                raise AuditStateError(
                    "verify_chain: структура записи журнала дефектна — "
                    "payload не является 14-полевым AuditRecord; "
                    "fail-closed (расследование владельцем)")
            payloads.append(payload)
        # 1. audit_index непрерывен 0..n-1.
        for position, payload in enumerate(payloads):
            if payload["audit_index"] != position:
                self._chain_violation_incident(
                    D.REASON_INDEX_DISCONTINUITY, payload,
                    self._recompute_audit_sha(payload), position)
                return ChainVerificationReport(
                    status="BROKEN",
                    broken_audit_index=position,
                    reason_code=D.REASON_INDEX_DISCONTINUITY)
        # 2. run_identity каждой записи == конфигурации бит-в-бит.
        config_identity = self._run_identity.as_dict()
        for position, payload in enumerate(payloads):
            if jsonable_copy(dict(payload["run_identity"])) != \
                    config_identity:
                self._chain_violation_incident(
                    D.REASON_RUN_IDENTITY_MISMATCH, payload,
                    self._recompute_audit_sha(payload), position)
                return ChainVerificationReport(
                    status="BROKEN",
                    broken_audit_index=position,
                    reason_code=D.REASON_RUN_IDENTITY_MISMATCH)
        # 3. record[0].prev_audit_sha256 == genesis_sha256.
        if payloads:
            first = payloads[0]
            if first["prev_audit_sha256"] != self._genesis:
                self._chain_violation_incident(
                    D.REASON_GENESIS_MISMATCH, first,
                    self._recompute_audit_sha(first), 0)
                return ChainVerificationReport(
                    status="BROKEN", broken_audit_index=0,
                    reason_code=D.REASON_GENESIS_MISMATCH)
        # 4. Для k >= 1: prev-сцепка.
        for position in range(1, len(payloads)):
            payload = payloads[position]
            if payload["prev_audit_sha256"] != \
                    payloads[position - 1]["audit_sha256"]:
                self._chain_violation_incident(
                    D.REASON_PREV_LINK_MISMATCH, payload,
                    self._recompute_audit_sha(payload), position)
                return ChainVerificationReport(
                    status="BROKEN",
                    broken_audit_index=position,
                    reason_code=D.REASON_PREV_LINK_MISMATCH)
        # 5. audit_sha256 каждой записи пересчитывается по
        #    identity-payload через ЕДИНУЮ проекцию P-ID.
        for position, payload in enumerate(payloads):
            expected = self._recompute_audit_sha(payload)
            if payload["audit_sha256"] != expected:
                self._chain_violation_incident(
                    D.REASON_AUDIT_SHA_MISMATCH, payload, expected,
                    position)
                return ChainVerificationReport(
                    status="BROKEN",
                    broken_audit_index=position,
                    reason_code=D.REASON_AUDIT_SHA_MISMATCH)
        return ChainVerificationReport(status="VERIFIED")

    @staticmethod
    def _recompute_audit_sha(payload: Mapping) -> str:
        identity_payload = {name: payload[name]
                            for name in payload.keys()
                            if name != "audit_sha256"}
        return compute_audit_sha256(identity_payload)

    # --- внешний якорь (OD-11; HASH_CHAIN §8) --------------------------------

    def checkpoint(self) -> AuditRecord:
        """LEDGER-запись ledger_chain_checkpoint {audit_index,
        audit_digest} — снимок chain на момент вызова (OD-11; HASH_CHAIN
        §8). Снимок покрывает ФАКТОВУЮ chain — записи, НЕ являющиеся
        ledger_chain_checkpoint (иначе повтор операции после restart/
        recover не мог бы быть no-op'ом: Сценарий 3 IDEMPOTENCY §7.3
        требует op_scope «audit_index=12 и audit_digest не сменились»
        при chain, уже содержащей прежний checkpoint):
          audit_index — ФАКТИЧЕСКИЙ audit_index последней фактовой
            AuditRecord в ОБЩЕЙ chain, а НЕ количество фактовых записей:
            между фактами могут находиться предыдущие LEDGER
            checkpoint-записи (корректировка PHASE 2.1 №1); −1 ТОЛЬКО
            при пустой фактовой chain;
          audit_digest — canonical digest последовательности identity-форм
            фактических записей журнала в порядке chain.
        Верификация снимка владельцем (HASH_CHAIN §8): genesis → chain
        до audit_index (checkpoint-записи пропускаются) → сравнение
        audit_digest. Повтор при неизменной фактовой chain → no-op
        (реестр §1.2); новые фактовые записи → новый op_scope → новый
        корректный факт."""
        self._require_ready()
        fact_records = [jrec for jrec in self._journal.all_records()
                        if jrec.get("kind") !=
                        D.LEDGER_KIND_CHAIN_CHECKPOINT]
        fact_chain = [record for record in self._chain
                      if record.record_kind !=
                      D.LEDGER_KIND_CHAIN_CHECKPOINT]
        # audit_index — фактический audit_index последней фактовой
        # AuditRecord в общей chain (НЕ len(fact_records) - 1: предыдущие
        # checkpoint-записи между фактами смещают нумерацию chain;
        # корректировка PHASE 2.1 №1).
        audit_index = (fact_chain[-1].audit_index if fact_chain
                       else EMPTY_CHAIN_POSITION)
        fact_digest = canonical_sha256([
            journal_record_identity_payload(jrec)
            for jrec in fact_records])
        return self._append_ledger_record(
            D.LEDGER_KIND_CHAIN_CHECKPOINT,
            {"audit_index": audit_index,
             "audit_digest": fact_digest},
            runtime_instance_id=None)

    # --- свойства -------------------------------------------------------------

    @property
    def journal(self) -> AuditJournal:
        """Собственный append-only AuditJournal (AL-2)."""
        return self._journal

    @property
    def config_sha256(self) -> str:
        """audit_config_sha256 конфигурации (N-22)."""
        return self._policy.audit_config_sha256

    @property
    def recovery_status(self) -> str:
        """UNRECOVERED | RECOVERED_EMPTY | RECOVERED
        (RESET_AND_RECOVERY §3.2)."""
        return self._recovery_status


__all__ = ["AuditLedger", "EMPTY_CHAIN_POSITION"]
