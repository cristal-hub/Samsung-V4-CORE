# risk_gate/gate.py
# SAMSUNG V4 — STAGE H.7.2.5. Risk Gate — компонент RiskGate: конвейер
# проверки check(), реестр профилей, реестр идемпотентности, floor
# эпохи, apply_reset() (ARCHITECTURE_H7_2.md §2/§4; решения RQ-1…RQ-12
# — APPROVED, H.7.2.4; V-11=ACCEPT — имя RiskGate утверждено,
# H.6.2.1).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# ГРАНИЦА (ARCHITECTURE §1/§10; §3/§12 ТЗ): Risk Gate — НЕ исполнитель
# и НЕ торговая стратегия: не генерирует ENTRY/EXIT сигналы, не
# вычисляет индикаторы, не меняет стратегию, не выполняет торговые
# операции, не создаёт реальные/виртуальные ордера, не управляет
# брокерским счётом. PERMITTED (для любого signal_kind) означает
# ТОЛЬКО «кандидат прошёл применимые проверки Risk Gate и может быть
# передан следующему инфраструктурному слою» — НЕ создание позиции,
# НЕ исполнение сделки, НЕ команда закрытия (§5.1/§5.2 ТЗ H.7.2.1).
#
# КАНОНический ПОРЯДОК ОЦЕНКИ check() (ARCHITECTURE §4;
# H7_2_3_CANONICAL_EVALUATION_PRECEDENCE.md §2 — обязателен и
# одинаков для всех реализаций):
#   1. Типовая валидация входа (SignalRecord): невалидный сигнал —
#      RiskGateInputError (ноль побочных эффектов). Контекст на шаге 1
#      НЕ анализируется: context — RiskContext ИЛИ None, он опционален;
#      любая структурная проверка ПЕРЕДАННОГО объекта — канонический
#      шаг 4 (класс A).
#   2. Протокол маршрутизации: signal_kind ∈ {ENTRY_SIGNAL,
#      EXIT_SIGNAL}; NO_SIGNAL/ERROR_SIGNAL → RiskGateInputError
#      (матрица H.6.2 §5: Risk Gate для них НЕ вызывается; защита
#      глубины поверх glue-оркестрации).
#   3. Guard-ы состояния Risk Gate (S-3/N-14):
#      a) изоляция эпохи: signal.stream_epoch < floor экземпляра →
#         RiskGateStateError;
#      b) идемпотентность (ключ signal_sha256, реестр ФИНАЛЬНЫХ
#         вердиктов): финальный вердикт для signal_sha256 уже
#         существует в текущей эпохе → RiskGateStateError (ERROR-исходы
#         слот НЕ занимают — повтор после исправления контекста
#         возможен).
#   4. Структурная проверка ПЕРЕДАННОГО RiskContext (класс A;
#      выполняется для ЛЮБОГО переданного контекста независимо от
#      signal_kind и наличия профиля): нарушение собственного контракта
#      объекта → RiskGateInputError: вердикт НЕ создаётся, записей нет,
#      реестр НЕ мутирует (EXIT-исключение из ENTRY-групп не освобождает
#      переданный контекст от собственного структурного контракта).
#   5. Связка и свежесть ПЕРЕДАННОГО контекста (класс B; применима
#      ТОЛЬКО если контекст передан и прошёл класс A, для ENTRY и EXIT
#      одинаково; context=None — шаг пропускается, отсутствие контекста
#      НЕ является mismatch; класс B выполняется ДО развилки по
#      signal_kind и ДО проверки наличия профиля — приоритетнее
#      RISK_POLICY_ABSENT):
#      a) связка: runtime_instance_id/execution_run_id/instrument_id
#         контекста == полям сигнала — иначе ERROR-исход
#         RISK_INTEGRITY_VIOLATION (чужой контекст);
#      b) свежесть (без системных часов; предикат F-1 — СТРОГОЕ
#         РАВЕНСТВО, RQ-5): stream_epoch == signal.stream_epoch И
#         state_version == signal.state_version_after — иначе ERROR-исход
#         RISK_INTEGRITY_VIOLATION (несвежий/опережающий контекст;
#         look-ahead исключён).
#      Нарушение целостности — НЕ финальный вердикт: реестр
#      идемпотентности НЕ занимает (повтор после исправления контекста
#      возможен), фиксируется в журнале kind=
#      risk_gate_integrity_violation (audit-only). ERROR-исход возможен
#      и при ОТСУТСТВУЮЩЕМ профиле — RISK_POLICY_ABSENT его не заменяет.
#   6. Развилка по signal_kind (только после шагов 4–5):
#      EXIT_SIGNAL — integrity-only pass-through: риск-группы НЕ
#      оцениваются (путь EXIT физически не содержит сравнений с
#      лимитами входа); RiskProfile НЕ требуется, RiskContext НЕ
#      требуется; финальный вердикт PERMITTED (RISK_ALLOWED;
#      evaluation_complete=True; risk_context_sha256=None при
#      отсутствии контекста — фиктивный хеш запрещён); BLOCKED/
#      INDETERMINATE для EXIT не существуют (RQ-1 A — APPROVED).
#      ENTRY_SIGNAL → шаг 7.
#   7. ENTRY — проверка наличия RiskProfile (только после успешных
#      шагов 4–5): профиль отсутствует → финальный вердикт BLOCKED
#      (RISK_POLICY_ABSENT; fail-closed — преемственность DC-6 H.6.2;
#      RQ-1 касается ТОЛЬКО EXIT); регистрируется как финальный (шаг 9).
#      Профиль есть → шаг 8.
#   8. ENTRY — оценка ВКЛЮЧЁННЫХ групп (канонический порядок — lex по
#      коду группы):
#      данных группы нет (контекст не передан или раздел не объявлен) →
#        финальный вердикт INDETERMINATE (RISK_STATE_UNAVAILABLE;
#        группы — в not_evaluated_groups; RQ-3/RQ-6); отсутствующие
#        данные НИКОГДА не интерпретируются как ноль, пустая экспозиция
#        или «позиций нет»;
#      сработал лимит (observed >= limit для MAX_*; observed < limit
#        для MIN_PERIOD_PNL) → финальный вердикт BLOCKED
#        (RISK_LIMIT_EXCEEDED; запись в triggered_constraints);
#      все включённые группы пройдены → финальный вердикт PERMITTED
#        (RISK_ALLOWED).
#      Семантика полноты (единственная, детерминированная): если
#      ХОТЯ БЫ ОДНА включённая группа не может быть достоверно оценена
#      из-за отсутствующих данных — исход INDETERMINATE
#      (not_evaluated_groups = все такие группы; triggered_constraints
#      пуст — инвариант §2.3.9 DATA_CONTRACTS: непустой
#      triggered_constraints ⇒ BLOCKED; сравнения при неполной оценке
#      не фиксируются; fail-closed: allowed=False в обоих случаях).
#   9. Мутации состояния (только после успешной оценки):
#      финальный вердикт (PERMITTED/BLOCKED/INDETERMINATE): реестр
#      идемпотентности rid += signal_sha256 → verdict; RiskJournal +=
#      запись kind="verdict" (payload = RiskVerdict.as_dict());
#      ERROR-исход класса B (шаг 5): реестр НЕ изменяется;
#      RiskJournal += запись kind="risk_gate_integrity_violation"
#      (audit-only);
#      класс A (шаг 4): ни вердикта, ни записи журнала, ни мутаций.
#
# ДЕТЕРМИНИЗМ (§7 ARCHITECTURE; V-9=B; S-9): verdict_sha256 —
# canonical_sha256 identity-payload (все поля вердикта, кроме самого
# sha); одинаковые (SignalRecord, RiskProfile, RiskContext) →
# бит-в-бит одинаковый вердикт; системное время, случайность и
# локальные счётчики в identity отсутствуют.
#
# ИДЕМПОТЕНТНОСТЬ/RESET/ИЗОЛЯЦИЯ (§7 ARCHITECTURE; FAIL_CLOSED §5):
# ключ — signal_sha256 в пределах (runtime_instance_id, текущая эпоха);
# реестр держит ФИНАЛЬНЫЕ вердикты (PERMITTED/BLOCKED/INDETERMINATE);
# повтор → RiskGateStateError; RESET (DC-2) очищает реестр и floor
# ТОЛЬКО указанного rid; журнал сохраняется; повтор RESET —
# идемпотентный no-op + audit-запись; профиль RESET'ом не удаляется,
# смена профиля допустима только при пустом реестре эпохи (RQ-9);
# реестры keyed по rid — изоляция экземпляров (S-5).
#
# Только stdlib; никаких I/O, сети, системного времени, случайности.

from __future__ import annotations

from typing import Any, Dict, Mapping, Optional

from validators.canonical import canonical_sha256
from validators.immutability import jsonable_copy

from decision_stream.notices import ResetNotice
from signal_interpretation import (
    SIGNAL_KIND_ENTRY_SIGNAL,
    SIGNAL_KIND_EXIT_SIGNAL,
)
from signal_interpretation.model import SignalRecord

from .context import RiskContext, validate_context_structure
from .errors import (
    RiskGateError,
    RiskGateConfigError,
    RiskGateEvaluationError,
    RiskGateInputError,
    RiskGateStateError,
)
from .journal import (
    RECORD_KIND_RESET,
    RECORD_KIND_RESET_REPEAT,
    RECORD_KIND_RISK_GATE_EVALUATION_ERROR,
    RECORD_KIND_RISK_GATE_INTEGRITY_VIOLATION,
    RECORD_KIND_VERDICT,
    RiskJournal,
)
from .policy import (
    GROUP_OBSERVED_FIELDS,
    GROUP_REQUIRED_SECTIONS,
    MIN_PERIOD_PNL,
    RISK_CONSTRAINT_GROUPS,
    RiskProfile,
)
from .verdict import (
    RISK_ALLOWED,
    RISK_INTEGRITY_VIOLATION,
    RISK_LIMIT_EXCEEDED,
    RISK_POLICY_ABSENT,
    RISK_STATE_UNAVAILABLE,
    VERDICT_BLOCKED,
    VERDICT_ERROR,
    VERDICT_INDETERMINATE,
    VERDICT_PERMITTED,
    RiskVerdict,
)

# Маршрутизируемые signal_kind (ЗАКРЫТЫЙ Signal Dictionary, V-11=ACCEPT;
# локальных копий словаря не создаётся — только публичные константы
# источника signal_interpretation).
ROUTABLE_SIGNAL_KINDS: tuple = (
    SIGNAL_KIND_ENTRY_SIGNAL,
    SIGNAL_KIND_EXIT_SIGNAL,
)


def _short(text: str) -> str:
    """Короткий фрагмент диагностики (прецедент _short Reader'а/
    Interpreter'а H.7.0/H.7.1)."""
    return text if len(text) <= 240 else text[:237] + "..."


def _require_processing_timestamp(value: Optional[str]) -> None:
    """processing_timestamp — метка ВЛАДЕЛЬЦА по политике V-9=B:
    непустая строка или None; Risk Gate не обращается к системным
    часам (прецедент _require_processing_timestamp H.7.0/H.7.1)."""
    if value is not None and (not isinstance(value, str) or not value):
        raise RiskGateInputError(
            "processing_timestamp: ожидается непустая строка (метка "
            "владельца по политике V-9=B) или None; Risk Gate не "
            "обращается к системным часам")


class RiskGate:
    """Risk Gate H.7.2 (инфраструктурный, V-11=ACCEPT).

    Детерминированная, проверяемая и fail-closed проверка
    допустимости сигнала в соответствии с утверждённым профилем риска
    (RiskProfile — данные владельца) и контекстом (RiskContext —
    предоставляется извне glue-оркестрацией, RQ-4). Никаких
    собственных торговых правил, порогов и риск-политик: все
    численные пороги — ТОЛЬКО из RiskProfile владельца; Risk Gate
    сравнивает «наблюдаемое значение контекста против лимита» без
    вычислений сверх сравнения (RISK_POLICY_MODEL §3).

    Конструктор НЕ принимает параметров: настраиваемых торговых
    параметров H.7.2 не содержит (прецедент SignalInterpreter.
    __init__ [ФАКТ]; пороги приходят ТОЛЬКО с RiskProfile владельца).
    """

    def __init__(self) -> None:
        # --- изменяемые реестры (изоляция по runtime_instance_id) --------
        # зарегистрированные RiskProfile (данные владельца); смена —
        # только при пустом реестре текущей эпохи (RQ-9 A — APPROVED)
        self._profiles: Dict[str, RiskProfile] = {}
        # реестр идемпотентности ФИНАЛЬНЫХ вердиктов:
        # signal_sha256 → RiskVerdict (в пределах экземпляра и текущей
        # эпохи; очищается RESET'ом экземпляра — FAIL_CLOSED §1;
        # ERROR-исходы слот НЕ занимают)
        self._processed: Dict[str, Dict[str, RiskVerdict]] = {}
        # floor эпохи экземпляра = stream_epoch_after последнего
        # применённого RESET (S-3/N-14)
        self._epoch_floor: Dict[str, int] = {}
        # история применённых RESET'ов: rid → {stream_epoch_after} —
        # ключ идемпотентности DC-2 [ФАКТ]; НЕ очищается
        self._applied_resets: Dict[str, set] = {}
        self._journal = RiskJournal()

    # --- публичные свойства ------------------------------------------------

    @property
    def journal(self) -> RiskJournal:
        """Append-only журнал проверок Risk Gate (DATA_CONTRACTS §6)."""
        return self._journal

    # --- регистрация политики (RQ-9 A — APPROVED) ---------------------------

    def set_profile(self, runtime_instance_id: str,
                    profile: RiskProfile) -> None:
        """Регистрация/замена профиля экземпляра (RQ-7/RQ-8/RQ-9).

        Некорректный профиль — RiskGateConfigError ДО любых мутаций
        (PUBLIC_API §4). Правило смены (RQ-9 A — APPROVED, H.7.2.4):
        профиль с ИНЫМ risk_policy_sha256 регистрируется только при
        пустом реестре идемпотентности текущей эпохи (граница RESET /
        до первого сигнала); иначе — RiskGateStateError, состояние не
        изменяется. Повторная регистрация того же профиля (совпадение
        sha) — идемпотентный no-op. Профиль действует строго в пределах
        своего runtime_instance_id (RQ-8; изоляция S-5)."""
        if not isinstance(runtime_instance_id, str) or \
                not runtime_instance_id:
            raise RiskGateConfigError(
                "runtime_instance_id: ожидается непустая строка "
                f"(scope профиля — RQ-8); получено "
                f"{runtime_instance_id!r}")
        if not isinstance(profile, RiskProfile):
            raise RiskGateConfigError(
                "profile обязан быть RiskProfile (risk_gate H.7.2; "
                f"DATA_CONTRACTS §3); получено "
                f"{type(profile).__name__}")
        existing = self._profiles.get(runtime_instance_id)
        if existing is not None:
            if existing.risk_policy_sha256 == profile.risk_policy_sha256:
                # повторная регистрация того же профиля — no-op (RQ-9)
                return
            # смена профиля: только при пустом реестре идемпотентности
            # текущей эпохи (граница RESET / до первого сигнала эпохи)
            if self._processed.get(runtime_instance_id):
                raise RiskGateStateError(
                    f"смена профиля при непустом реестре идемпотентности "
                    f"текущей эпохи запрещена (RQ-9 A — APPROVED): "
                    f"runtime_instance_id={runtime_instance_id!r} имеет "
                    f"{len(self._processed[runtime_instance_id])} "
                    "финально обработанных сигналов; действующий профиль "
                    f"{existing.risk_policy_sha256!r} не может быть "
                    f"заменён на {profile.risk_policy_sha256!r} до "
                    "границы RESET; состояние не изменяется")
        self._profiles[runtime_instance_id] = profile

    def profile_for(self, runtime_instance_id: str) -> \
            Optional[RiskProfile]:
        """Зарегистрированный профиль экземпляра (или None)."""
        return self._profiles.get(runtime_instance_id)

    # --- основная проверка ----------------------------------------------------

    def check(self, signal: SignalRecord,
              context: Optional[RiskContext] = None, *,
              processing_timestamp: Optional[str] = None) -> RiskVerdict:
        """Конвейер проверки §4 ARCHITECTURE_H7_2.md (канонический
        порядок — H7_2_3_CANONICAL_EVALUATION_PRECEDENCE.md §2).

        context опционален (редакция H.7.2.1): для EXIT не требуется
        (integrity-only pass-through, RQ-1); для ENTRY с включёнными
        группами отсутствие контекста/разделов → INDETERMINATE
        (RQ-3/RQ-6); переданный контекст проходит структурную проверку
        (класс A — канонический шаг 4) и связку/предикат свежести F-1
        со СТРОГИМ равенством (класс B — шаг 5; RQ-5). Fail-closed:
        отказ до успешной оценки не мутирует состояние. Повтор
        signal_sha256 с финальным вердиктом — RiskGateStateError
        (ERROR-исходы реестр не занимают — повтор после исправления
        контекста возможен). processing_timestamp — метка владельца
        (V-9=B): не-identity поле записи журнала; Risk Gate часы не
        читает."""
        # --- 1. типовая валидация входа (SignalRecord) ---------------------
        if not isinstance(signal, SignalRecord):
            raise RiskGateInputError(
                "signal обязан быть DC-5 SignalRecord "
                f"(signal_interpretation H.7.1); получено "
                f"{type(signal).__name__}")
        _require_processing_timestamp(processing_timestamp)
        rid = signal.runtime_instance_id
        # Контекст на шаге 1 НЕ анализируется (опционален; любая
        # структурная проверка ПЕРЕДАННОГО объекта — канонический шаг 4).

        # --- 2. протокол маршрутизации сигналов ----------------------------
        if signal.signal_kind not in ROUTABLE_SIGNAL_KINDS:
            raise RiskGateInputError(
                f"signal_kind {signal.signal_kind!r} не подлежит "
                f"проверке Risk Gate (маршрутизируются только "
                f"{list(ROUTABLE_SIGNAL_KINDS)}; NO_SIGNAL/ERROR_SIGNAL — "
                "RiskGateInputError по протоколу: Risk Gate для них НЕ "
                "вызывается — матрица H.6.2 §5; V-12=A: ERROR_SIGNAL не "
                "преобразуется в ENTRY/EXIT; ноль побочных эффектов)")

        # --- 3a. guard изоляции эпохи (S-3/N-14) ----------------------------
        floor = self._epoch_floor.get(rid)
        if floor is not None and signal.stream_epoch < floor:
            raise RiskGateStateError(
                f"запись старой эпохи потока: stream_epoch="
                f"{signal.stream_epoch} ниже floor {floor} экземпляра "
                f"{rid!r} (после RESET обрабатываются только записи "
                "текущей эпохи; S-3/N-14; fail-closed)")

        # --- 3b. guard идемпотентности (ключ signal_sha256; реестр
        #        ФИНАЛЬНЫХ вердиктов — ERROR-исходы слот НЕ занимают) ------
        if signal.signal_sha256 in self._processed.get(rid, {}):
            raise RiskGateStateError(
                f"повторная проверка сигнала с финальным вердиктом: "
                f"signal_sha256={signal.signal_sha256!r} уже имеет "
                f"финальный вердикт "
                f"{self._processed[rid][signal.signal_sha256].verdict_sha256!r} "
                f"в пределах экземпляра {rid!r} и текущей эпохи (второго "
                "финального вердикта не существует; ERROR-исходы слот НЕ "
                "занимают — повтор после исправления контекста возможен)")

        # --- шаги 4–9 (оценка; изоляция неожиданного дефекта) --------------
        try:
            return self._evaluate(signal, context, processing_timestamp)
        except RiskGateEvaluationError as exc:
            self._append_evaluation_diagnostic(
                phase="check", runtime_instance_id=rid, exc=exc)
            raise
        except RiskGateError:
            # Input/State ошибки не изолируются и НЕ маскируются
            # (прецедент коррекций H.6.1.1–H.6.1.3)
            raise
        except Exception as exc:   # защита глубины: неожиданный дефект
            self._append_evaluation_diagnostic(
                phase="check", runtime_instance_id=rid, exc=exc)
            raise RiskGateEvaluationError(
                f"дефект оценки Risk Gate для "
                f"signal_sha256={signal.signal_sha256!r}: "
                f"{type(exc).__name__}: {_short(str(exc))} "
                "(изолируется на уровне ОДНОГО элемента; прецедент "
                "DECISION_ERROR/P-24)") from exc

    # --- шаги 4–9 канонического конвейера (без мутаций до успешной
    # --- оценки; вызывается ТОЛЬКО из check() после guard-ов) ---------------

    def _evaluate(self, signal: SignalRecord,
                  context: Optional[RiskContext],
                  processing_timestamp: Optional[str]) -> RiskVerdict:
        rid = signal.runtime_instance_id

        # --- 4. структурная проверка ПЕРЕДАННОГО RiskContext (класс A) -----
        if context is not None:
            # Класс A выполняется для ЛЮБОГО переданного контекста
            # независимо от signal_kind и наличия профиля (ред. H.7.2.3:
            # канонический шаг 4 — после guard-ов состояния, до классов
            # B/C). Нарушение → RiskGateInputError: вердикт НЕ создаётся,
            # записей нет, реестр НЕ мутирует.
            validate_context_structure(context)

        # --- 5. связка и свежесть ПЕРЕДАННОГО контекста (класс B) ----------
        if context is not None:
            violation = self._integrity_violation(signal, context)
            if violation is not None:
                # ERROR-исход: НЕ финальный вердикт — реестр НЕ занимает
                # (повтор после исправления контекста возможен);
                # audit-only запись kind=risk_gate_integrity_violation.
                # Поля групп — по signal_kind (инвариант §2.3.11
                # DATA_CONTRACTS: для EXIT not_applicable = ПОЛНЫЙ
                # реестр шести групп, not_evaluated пуст; для ENTRY
                # включённая группа профиля не входит в
                # not_applicable — §2.3.12).
                if signal.signal_kind == SIGNAL_KIND_EXIT_SIGNAL:
                    not_evaluated: tuple = ()
                    not_applicable: tuple = tuple(
                        sorted(RISK_CONSTRAINT_GROUPS))
                else:
                    not_evaluated = self._entry_unevaluated_groups(rid)
                    not_applicable = self._not_applicable_for_entry(rid)
                verdict = self._assemble_verdict(
                    signal,
                    verdict_status=VERDICT_ERROR,
                    reason_code=RISK_INTEGRITY_VIOLATION,
                    allowed=False,
                    evaluation_complete=False,
                    risk_policy=self._profiles.get(rid),
                    risk_context_sha256=context.risk_context_sha256,
                    not_evaluated_groups=not_evaluated,
                    not_applicable_groups=not_applicable,
                )
                self._journal.append(
                    kind=RECORD_KIND_RISK_GATE_INTEGRITY_VIOLATION,
                    runtime_instance_id=rid,
                    payload=self._integrity_record_payload(verdict,
                                                           violation),
                    processing_timestamp=processing_timestamp,
                )
                return verdict

        # --- 6. развилка по signal_kind (только после шагов 4–5) -----------
        if signal.signal_kind == SIGNAL_KIND_EXIT_SIGNAL:
            verdict = self._exit_verdict(signal, context)
        else:
            # --- 7/8. ENTRY: наличие профиля → оценка включённых групп ----
            verdict = self._entry_verdict(signal, context)

        # --- 9. мутации состояния (только после успешной оценки) -----------
        # ПОРЯДОК: audit-запись ПЕРЕД реестром (audit-first) — любой
        # отказ после сборки вердикта (включая дефект сериализации
        # payload) оставляет реестр НЕИЗМЕННЫМ, как требует
        # FAIL_CLOSED §4 (EvaluationError → «без изменений, повтор
        # возможен»); неконсистентность «реестр без аудита» исключена.
        self._journal.append(
            kind=RECORD_KIND_VERDICT,
            runtime_instance_id=rid,
            payload=verdict.as_dict(),
            processing_timestamp=processing_timestamp,
        )
        self._processed.setdefault(rid, {})[signal.signal_sha256] = verdict
        return verdict

    # --- класс B: связка и свежесть (строгое равенство F-1, RQ-5) --------

    def _integrity_violation(self, signal: SignalRecord,
                             context: RiskContext) -> Optional[Mapping]:
        """Сравнение СТРУКТУРНО ВАЛИДНОГО контекста (класс A пройден) с
        проверяемым DC-5: связка идентификаторов и свежесть F-1
        (СТРОГОЕ равенство stream_epoch и state_version_after —
        RQ-5 A — APPROVED; look-ahead исключён). None — нарушений нет;
        иначе — детерминированное структурированное описание нарушения
        (без свободного текста; для audit-записи журнала)."""
        mismatched = []
        if context.runtime_instance_id != signal.runtime_instance_id:
            mismatched.append("runtime_instance_id")
        if context.execution_run_id != signal.execution_run_id:
            mismatched.append("execution_run_id")
        if context.instrument_id != signal.instrument_id:
            mismatched.append("instrument_id")
        stream_epoch_equal = context.stream_epoch == signal.stream_epoch
        state_version_equal = \
            context.state_version == signal.state_version_after
        if mismatched or not stream_epoch_equal or not state_version_equal:
            return {
                "mismatched_binding_fields": tuple(sorted(mismatched)),
                "stream_epoch_equal": stream_epoch_equal,
                "state_version_equal": state_version_equal,
            }
        return None

    def _integrity_record_payload(self, verdict: RiskVerdict,
                                  violation: Mapping) -> Mapping:
        """Payload audit-записи ERROR-исхода: полный RiskVerdict.as_dict()
        + причина нарушения (структурированная, без свободного текста —
        DATA_CONTRACTS §6.2)."""
        payload = dict(jsonable_copy(verdict.as_dict()))
        payload["integrity_violation"] = {
            "mismatched_binding_fields":
                list(violation["mismatched_binding_fields"]),
            "stream_epoch_equal": violation["stream_epoch_equal"],
            "state_version_equal": violation["state_version_equal"],
        }
        return payload

    # --- EXIT: integrity-only pass-through (RQ-1 A — APPROVED) ------------

    def _exit_verdict(self, signal: SignalRecord,
                      context: Optional[RiskContext]) -> RiskVerdict:
        """EXIT-исход: риск-группы НЕ оцениваются (путь EXIT физически
        не содержит сравнений с лимитами входа — §6 ARCHITECTURE);
        RiskProfile НЕ требуется, RiskContext НЕ требуется; финальный
        вердикт PERMITTED (RISK_ALLOWED; evaluation_complete=True);
        BLOCKED/INDETERMINATE для EXIT не существуют. Инварианты
        DC-6 §2.3.11: not_applicable_groups = ПОЛНЫЙ реестр шести групп;
        not_evaluated_groups/triggered_constraints пусты. Зарегистриро-
        ванный профиль к оценке EXIT не применяется, но фиксируется в
        вердикте как действовавшая политика (risk_policy_*)."""
        return self._assemble_verdict(
            signal,
            verdict_status=VERDICT_PERMITTED,
            reason_code=RISK_ALLOWED,
            allowed=True,
            evaluation_complete=True,
            risk_policy=self._profiles.get(signal.runtime_instance_id),
            risk_context_sha256=(context.risk_context_sha256
                                 if context is not None else None),
            not_applicable_groups=tuple(sorted(RISK_CONSTRAINT_GROUPS)),
        )

    # --- ENTRY: наличие профиля (шаг 7) → оценка включённых групп
    # --- (шаг 8) ------------------------------------------------------------

    def _entry_verdict(self, signal: SignalRecord,
                       context: Optional[RiskContext]) -> RiskVerdict:
        rid = signal.runtime_instance_id
        profile = self._profiles.get(rid)

        # --- 7. ENTRY без RiskProfile: финальный BLOCKED /
        #        RISK_POLICY_ABSENT (fail-closed — преемственность DC-6
        #        H.6.2; RQ-1 касается ТОЛЬКО EXIT; класс C: отсутствие
        #        обязательных данных оценки НЕ превращается в
        #        RiskGateInputError) --------------------------------------
        if profile is None:
            return self._assemble_verdict(
                signal,
                verdict_status=VERDICT_BLOCKED,
                reason_code=RISK_POLICY_ABSENT,
                allowed=False,
                evaluation_complete=False,
                risk_policy=None,
                risk_context_sha256=(context.risk_context_sha256
                                     if context is not None else None),
                not_applicable_groups=tuple(sorted(RISK_CONSTRAINT_GROUPS)),
            )

        # --- 8. оценка ВКЛЮЧЁННЫХ групп (канонический порядок — lex по
        #        коду группы) ------------------------------------------------
        enabled = tuple(sorted(
            group_code for group_code, spec in profile.constraints.items()
            if spec.enabled))
        not_applicable = self._not_applicable_for_entry(rid)

        # данные группы нет (контекст не передан или раздел не объявлен)
        # → INDETERMINATE (RQ-3/RQ-6; класс C); отсутствующие данные
        # НИКОГДА не интерпретируются как ноль/пустая экспозиция/
        # «позиций нет»
        missing = tuple(
            group_code for group_code in enabled
            if context is None or
            GROUP_REQUIRED_SECTIONS[group_code]
            not in context.provided_sections)
        if missing:
            return self._assemble_verdict(
                signal,
                verdict_status=VERDICT_INDETERMINATE,
                reason_code=RISK_STATE_UNAVAILABLE,
                allowed=False,
                evaluation_complete=False,
                risk_policy=profile,
                risk_context_sha256=(context.risk_context_sha256
                                     if context is not None else None),
                not_evaluated_groups=missing,
                not_applicable_groups=not_applicable,
            )

        # все включённые группы имеют данные — сравнение «наблюдаемое
        # значение против лимита» (без вычислений сверх сравнения;
        # RISK_POLICY_MODEL §3). Контекст здесь гарантированно не None
        # (enabled непуст ⇒ missing пуст ⇒ контекст был передан), но
        # читается защитно (fail-closed).
        triggered = []
        for group_code in enabled:
            observed = getattr(context, GROUP_OBSERVED_FIELDS[group_code])
            limit = profile.constraints[group_code].limit
            if group_code == MIN_PERIOD_PNL:
                exceeded = observed < limit
            else:  # MAX_* — единственная другая форма группы реестра v1
                exceeded = observed >= limit
            if exceeded:
                triggered.append({
                    "group_code": group_code,
                    "observed": observed,
                    "limit": limit,
                })
        triggered_tuple = tuple(triggered)  # порядок lex — скан lex
        risk_context_sha256 = (context.risk_context_sha256
                               if context is not None else None)
        if triggered_tuple:
            return self._assemble_verdict(
                signal,
                verdict_status=VERDICT_BLOCKED,
                reason_code=RISK_LIMIT_EXCEEDED,
                allowed=False,
                evaluation_complete=True,
                risk_policy=profile,
                risk_context_sha256=risk_context_sha256,
                triggered_constraints=triggered_tuple,
                not_applicable_groups=not_applicable,
            )
        return self._assemble_verdict(
            signal,
            verdict_status=VERDICT_PERMITTED,
            reason_code=RISK_ALLOWED,
            allowed=True,
            evaluation_complete=True,
            risk_policy=profile,
            risk_context_sha256=risk_context_sha256,
            not_applicable_groups=not_applicable,
        )

    # --- служебные построители полей групп ---------------------------------

    def _not_applicable_for_entry(self, runtime_instance_id: str) -> tuple:
        """ENTRY: группы, НЕ ПОДЛЕЖАВШИЕ оценке — отсутствующие в
        профиле или явно отключённые владельцем (enabled=False;
        FAIL_CLOSED §2.1). Включённая группа профиля НИКОГДА не входит
        в not_applicable_groups (инвариант §2.3.12 DATA_CONTRACTS).
        Профиль не зарегистрирован → полный реестр шести групп."""
        profile = self._profiles.get(runtime_instance_id)
        if profile is None:
            return tuple(sorted(RISK_CONSTRAINT_GROUPS))
        return tuple(
            group_code for group_code in sorted(RISK_CONSTRAINT_GROUPS)
            if group_code not in profile.constraints or
            not profile.constraints[group_code].enabled)

    def _entry_unevaluated_groups(self, runtime_instance_id: str) -> tuple:
        """ENTRY + ERROR-исход класса B (оценка не состоялась):
        включённые группы профиля — «проверка требовалась, но не
        состоялась» (not_evaluated_groups; инвариант §2.3.12: ни одна
        включённая группа не входит в not_applicable_groups). Профиль
        не зарегистрирован → пусто."""
        profile = self._profiles.get(runtime_instance_id)
        if profile is None:
            return ()
        return tuple(sorted(
            group_code for group_code, spec in
            profile.constraints.items() if spec.enabled))

    # --- сборка DC-6 RiskVerdict (self-verifying identity) ------------------

    def _assemble_verdict(self, signal: SignalRecord, *,
                          verdict_status: str, reason_code: str,
                          allowed: bool, evaluation_complete: bool,
                          risk_policy: Optional[RiskProfile],
                          risk_context_sha256: Optional[str],
                          triggered_constraints: tuple = (),
                          not_evaluated_groups: tuple = (),
                          not_applicable_groups: tuple = ()) -> RiskVerdict:
        """Сборка DC-6 RiskVerdict: родословная — verbatim из DC-5
        (S-4; поля не переписываются); risk_policy_* — пара (version,
        sha) профиля, ДЕЙСТВОВАВШЕГО на момент проверки (оба None или
        оба не-None — §2.3.7); verdict_sha256 — canonical_sha256
        identity-payload (все поля, кроме самого sha). Нарушение
        инвариантов §2.3 конструктором → RiskGateEvaluationError
        (дефект сборки одного элемента; вердикт не существует)."""
        payload = {
            "signal_sha256": signal.signal_sha256,
            "decision_sha256": signal.decision_sha256,
            "decision_config_sha256": signal.decision_config_sha256,
            "runtime_instance_id": signal.runtime_instance_id,
            "execution_run_id": signal.execution_run_id,
            "instrument_id": signal.instrument_id,
            "event_id": signal.event_id,
            "event_type": signal.event_type,
            "sequence_number": signal.sequence_number,
            "stream_epoch": signal.stream_epoch,
            "state_version_after": signal.state_version_after,
            "signal_kind": signal.signal_kind,
            "risk_policy_version": (risk_policy.risk_policy_version
                                    if risk_policy is not None else None),
            "risk_policy_sha256": (risk_policy.risk_policy_sha256
                                   if risk_policy is not None else None),
            "risk_context_sha256": risk_context_sha256,
            "verdict_status": verdict_status,
            "allowed": allowed,
            "reason_code": reason_code,
            "triggered_constraints": tuple(triggered_constraints),
            "not_evaluated_groups": tuple(not_evaluated_groups),
            "not_applicable_groups": tuple(not_applicable_groups),
            "evaluation_complete": evaluation_complete,
        }
        verdict_sha256 = canonical_sha256(jsonable_copy(payload))
        return RiskVerdict(verdict_sha256=verdict_sha256, **payload)

    # --- изоляция дефекта оценки (прецедент DECISION_ERROR/P-24) ------------

    def _append_evaluation_diagnostic(self, *, phase: str,
                                      runtime_instance_id: Optional[str],
                                      exc: Optional[Exception] = None,
                                      detail: Optional[str] = None) -> \
            None:
        """Диагностическая audit-only запись дефекта ОДНОГО элемента;
        обработка независимых последующих элементов продолжается;
        StateError НЕ маскируется (в этот метод не попадает)."""
        payload = {
            "phase": phase,
            "runtime_instance_id": runtime_instance_id,
            "error_class": (type(exc).__name__ if exc is not None
                            else "RiskGateEvaluationError"),
            "detail": _short(str(exc)) if exc is not None else detail,
        }
        self._journal.append(
            kind=RECORD_KIND_RISK_GATE_EVALUATION_ERROR,
            runtime_instance_id=runtime_instance_id,
            payload=payload,
        )

    # --- RESET (DC-2; §5 FAIL_CLOSED; прецедент apply_reset H.7.1) ----------

    def apply_reset(self, notice: ResetNotice, *,
                    processing_timestamp: Optional[str] = None) -> None:
        """Обработка DC-2 ResetNotice: очистка реестра идемпотентности
        и floor ТОЛЬКО указанного rid; журнал и все ранее выданные
        вердикты сохраняются (append-only — S-11); другие экземпляры не
        затрагиваются (S-5); профиль НЕ удаляется — после RESET реестр
        эпохи пуст, окно законной смены профиля (RQ-9 A) до первого
        сигнала новой эпохи. Повтор того же RESET (runtime_instance_id,
        stream_epoch_after — ключ идемпотентности DC-2 [ФАКТ]) —
        идемпотентный no-op + audit-only запись kind=reset_repeat.
        RESET с stream_epoch_after ниже текущего floor —
        RiskGateStateError (внеочередной/устаревший RESET)."""
        if not isinstance(notice, ResetNotice):
            raise RiskGateInputError(
                f"notice обязан быть DC-2 ResetNotice "
                f"(decision_stream H.7.0); получено "
                f"{type(notice).__name__}")
        _require_processing_timestamp(processing_timestamp)
        rid = notice.runtime_instance_id
        epoch_after = notice.stream_epoch_after

        # внеочередной/устаревший RESET — fail-closed (S-3)
        floor = self._epoch_floor.get(rid)
        if floor is not None and epoch_after < floor:
            raise RiskGateStateError(
                f"устаревший RESET: stream_epoch_after={epoch_after} "
                f"ниже floor {floor} экземпляра {rid!r} (внеочередной "
                "RESET отклоняется; S-3; fail-closed)")

        # повтор того же RESET — идемпотентный no-op + audit-only запись
        if epoch_after in self._applied_resets.get(rid, set()):
            self._journal.append(
                kind=RECORD_KIND_RESET_REPEAT,
                runtime_instance_id=rid,
                payload={
                    "reset": notice.as_dict(),
                    "observation": "repeat_noop",
                },
                processing_timestamp=processing_timestamp,
            )
            return

        # применение RESET: очистка реестра идемпотентности и floor
        # ТОЛЬКО этого экземпляра; журнал сохраняется; профиль сохраняется
        cleared = len(self._processed.get(rid, {}))
        self._processed.pop(rid, None)
        self._epoch_floor[rid] = epoch_after
        self._applied_resets.setdefault(rid, set()).add(epoch_after)
        self._journal.append(
            kind=RECORD_KIND_RESET,
            runtime_instance_id=rid,
            payload={
                "reset": notice.as_dict(),
                "cleared_signals": cleared,
            },
            processing_timestamp=processing_timestamp,
        )

    # --- чтение состояния (диагностика/тесты) --------------------------------

    def is_processed(self, runtime_instance_id: str,
                     signal_sha256: str) -> bool:
        """Проверялся ли signal_sha256 данным экземпляром гейта в
        пределах текущей эпохи (после RESET — False)."""
        return signal_sha256 in self._processed.get(
            runtime_instance_id, {})

    def verdict_for(self, runtime_instance_id: str,
                    signal_sha256: str) -> Optional[RiskVerdict]:
        """Ранее выданный ФИНАЛЬНЫЙ вердикт для signal_sha256 (или
        None); ERROR-исходы и диагностические записи доступны через
        журнал (append-only) — FAIL_CLOSED §4; объект deep-frozen —
        возврат НЕ изменяет состояние."""
        return self._processed.get(runtime_instance_id, {}).get(
            signal_sha256)

    def epoch_floor(self, runtime_instance_id: str) -> Optional[int]:
        """Floor эпохи экземпляра (stream_epoch_after последнего
        применённого RESET; None — RESET не наблюдался)."""
        return self._epoch_floor.get(runtime_instance_id)

    def state_snapshot(self) -> Mapping[str, Any]:
        """Детерминированный JSON-снимок состояния (диагностика/тесты;
        JSON-безопасный, отсортированный; зеркала снимков H.7.1 [ФАКТ]).
        processed — mapping signal_sha256 → verdict_sha256 (реестр
        финальных вердиктов — FAIL_CLOSED §1)."""
        instances: Dict[str, Any] = {}
        for rid in sorted(set(self._processed) | set(self._epoch_floor)
                          | set(self._applied_resets)
                          | set(self._profiles)):
            processed = self._processed.get(rid, {})
            profile = self._profiles.get(rid)
            instances[rid] = {
                "processed": {
                    sha: verdict.verdict_sha256
                    for sha, verdict in sorted(processed.items())
                },
                "epoch_floor": self._epoch_floor.get(rid),
                "applied_resets": sorted(
                    self._applied_resets.get(rid, set())),
                "risk_policy_sha256": (profile.risk_policy_sha256
                                       if profile is not None else None),
            }
        return {
            "instances": instances,
            "journal_count": self._journal.count(),
            "journal_digest": self._journal.digest(),
        }
