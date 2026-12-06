# virtual_execution/dictionaries.py
# SAMSUNG V4 — STAGE H.7.5 IMPLEMENTATION V1 (GROUP A — FOUNDATION).
# Закрытые словари слоя исполнения (ARCHITECTURE_H7_5 §8.2; ED-13;
# ратифицированы владельцем PHASE 1.7).
#
# IMPLEMENTATION V1 / READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION
# ONLY / NO LIVE ORDERS / NO BROKER EXECUTION / NO REAL MONEY.
#
# ПРАВИЛО ЗАКРЫТЫХ СЛОВАРЕЙ (N-20; ТЗ §5 п.7): неизвестное значение —
# ошибка, а не молчаливое принятие. Расширение словаря — ТОЛЬКО решение
# владельца. Причина ELIGIBLE_BAR_NOT_PROCESSED УДАЛЕНА из
# CANCELLATION_REASONS (U-4/ED-6 ратифицированы PHASE 1.7 — skip-политика;
# причина не имела триггера; удаление до реализации N-20-совместимо).
#
# Только stdlib; никаких wall-clock/случайности/сети/потоков (N-20).

from __future__ import annotations

# --- жизненный цикл ордера/филла (ED-3; VIRTUAL_ORDER_LIFECYCLE §1/§2) -------

ORDER_STATE_VALUES: tuple = ("PENDING", "FILLED", "APPLIED", "CANCELLED")
FILL_STATE_VALUES: tuple = ("CREATED", "APPLIED", "VOIDED")

# --- side и количество (ED-2/ED-9; ARCHITECTURE §4.2) -------------------------

ORDER_SIDE_VALUES: tuple = ("BUY", "SELL")
ORDER_QUANTITY_BASIS_VALUES: tuple = (
    "POLICY_FIXED_VALUE", "POLICY_MAPPING", "EXIT_REMAINING_POSITION",
)

# --- причины отмены (ED-27/ED-8/U-4; VIRTUAL_ORDER_LIFECYCLE §4) --------------
# PHASE 1.7 (U-4, ратифицировано): причина ELIGIBLE_BAR_NOT_PROCESSED
# УДАЛЕНА — skip-политика ED-6 ратифицирована; причина не имела триггера.

CANCELLATION_REASONS: tuple = (
    "RESET",
    "EXECUTION_WINDOW_EXPIRED",
    "PRICE_EVIDENCE_UNAVAILABLE",
    "PRICE_EVIDENCE_INVALID",
)

# --- kinds журнала (ED-13; ARCHITECTURE §8.2; РОВНО 11) ------------------------

EXECUTION_RECORD_KINDS: tuple = (
    "order_created",
    "fill_created",
    "fill_applied",
    "order_cancelled",
    "reset_cancelled",
    "recovery_ack",
    "order_not_created",
    "fill_voided",
    "execution_blocked",
    "execution_protocol_violation",
    "execution_evaluation_error",
)

EXECUTION_JOURNAL_SOURCES: tuple = ("EXECUTION",)

# --- закрытые причины order_not_created (ED-18/ED-21/U-11; LIFECYCLE §7) -------

EXECUTION_REASON_CODES: tuple = (
    "EXECUTION_NOT_PERMITTED",
    "OUTSTANDING_ORDER_EXISTS",
    "POSITION_OPEN_ENTRY_IGNORED",
    "NO_OPEN_POSITION_EXIT",
    "QUANTITY_UNAVAILABLE",
    "DIRECTION_UNAVAILABLE",
    "PRICE_EVIDENCE_UNAVAILABLE",
    "PRICE_EVIDENCE_INVALID",
    "DUPLICATE_CONTENT_NOOP",
    "CONFLICTING_REQUEST",
    "PROTOCOL_VIOLATION",
    "JOURNAL_DEFECT",
    # ED-21/U-11 (ратифицированы PHASE 1.7):
    "POSITION_VIEW_UNAVAILABLE",
    "POSITION_VIEW_STALE",
    "POSITION_VIEW_AMBIGUOUS",
    "POSITION_VIEW_INVALID",
)

# --- причины отказов чтения Position View (CORRECTION A; ED-21/U-11) ----------
# ПОДМНОЖЕСТВО ратифицированного EXECUTION_REASON_CODES (НИКАКИХ новых
# значений — N-20): закрытый набор причин отказов чтения Position View
# для диагностических order_not_created-записей risk-фазы composition
# root (ARCHITECTURE_H7_5 §4.7.7; запись appended движком — единственным
# писателем журнала).

POSITION_VIEW_REASONS: tuple = (
    "POSITION_VIEW_UNAVAILABLE",
    "POSITION_VIEW_STALE",
    "POSITION_VIEW_AMBIGUOUS",
    "POSITION_VIEW_INVALID",
)

# --- элигибильность цены v1 (ED-6; ARCHITECTURE §8.2) --------------------------

ELIGIBLE_PRICE_EVENT_KINDS: tuple = ("BAR_CLOSED",)

# --- отказ provider'а цены (ED-23; EXECUTION_PRICE_POLICY §1.2) ----------------

PRICE_EVIDENCE_UNAVAILABLE_REASONS: tuple = (
    "UNAVAILABLE", "INVALID_STRUCTURE", "INVALID_ANCHORS",
)

# --- сигнальные kind'ы, поступающие в движок (DC-5; ROUTABLE_SIGNAL_KINDS) -----

ROUTABLE_SIGNAL_KINDS: tuple = ("ENTRY_SIGNAL", "EXIT_SIGNAL")

# --- статус восстановления (ED-11; PD-13-зеркало [ФАКТ manager.py:274-279]) ----

RECOVERY_STATUS_UNRECOVERED = "UNRECOVERED"
RECOVERY_STATUS_RECOVERED_EMPTY = "RECOVERED_EMPTY"
RECOVERY_STATUS_RECOVERED = "RECOVERED"
RECOVERY_STATUS_VALUES: tuple = (
    RECOVERY_STATUS_UNRECOVERED,
    RECOVERY_STATUS_RECOVERED_EMPTY,
    RECOVERY_STATUS_RECOVERED,
)

# --- исходы fill-фазы события T (FillOutcome; ED-10 возврат обязательств) ------

FILL_OUTCOME_KINDS: tuple = (
    "APPLY_OBLIGATION",       # fill_created; обязательство vpm.apply у glue
    "ORDER_CANCELLED",        # штатная отмена ДО advance (закрытая причина)
    "EXECUTION_BLOCKED",      # fail-closed блокировка (INV-20/протокол)
    "EVALUATION_ERROR",       # дефект сборки/ошибка provider'а (ED-8/U-5)
)

# --- классификация шести-состояного протокола доказательств (R §6.2; ED-25) ---
# Внутреннее словарное имя класса состояния (НЕ kind журнала; N-20:
# журнальные kinds не расширяются — исходы фиксируются существующими
# execution_blocked/fill_applied/fill_voided записями).

SIX_STATE_CLASSES: tuple = ("E1", "E2", "E3", "E4", "E5", "E6")

# --- исходы протокола трёх исходов (R §6; ED-25) -------------------------------

OUTCOME_KINDS: tuple = ("OUTCOME_1_APPLIED", "OUTCOME_2_VOIDED",
                        "OUTCOME_3_EXECUTION_BLOCKED")

# --- результаты EXG-гейта per-rid (R §4.1; PHASE 1.7/1.8) ----------------------

EXG_RID_PASSED = "EXG_RID_PASSED"
EXG_RID_FAILED = "EXG_RID_FAILED"
SESSION_PASSED = "SESSION_PASSED"
SESSION_FAILED = "SESSION_FAILED"

# --- kind'ы вызовов VPM в watermark-трассировке (§3.1.1; диагностически) -------

VPM_OPS: tuple = ("advance", "apply", "on_reset")

# --- ратифицированные константы price-time (ED-24/U-14; P §7; P §2.3) ----------
# Значения берутся из ПРИНЯТОГО словаря virtual_position (единый источник
# словаря; никакого дубля-переопределения контракта).

__all__ = [
    "ORDER_STATE_VALUES",
    "FILL_STATE_VALUES",
    "ORDER_SIDE_VALUES",
    "ORDER_QUANTITY_BASIS_VALUES",
    "CANCELLATION_REASONS",
    "EXECUTION_RECORD_KINDS",
    "EXECUTION_JOURNAL_SOURCES",
    "EXECUTION_REASON_CODES",
    "POSITION_VIEW_REASONS",
    "ELIGIBLE_PRICE_EVENT_KINDS",
    "PRICE_EVIDENCE_UNAVAILABLE_REASONS",
    "ROUTABLE_SIGNAL_KINDS",
    "RECOVERY_STATUS_UNRECOVERED",
    "RECOVERY_STATUS_RECOVERED_EMPTY",
    "RECOVERY_STATUS_RECOVERED",
    "RECOVERY_STATUS_VALUES",
    "FILL_OUTCOME_KINDS",
    "SIX_STATE_CLASSES",
    "OUTCOME_KINDS",
    "EXG_RID_PASSED",
    "EXG_RID_FAILED",
    "SESSION_PASSED",
    "SESSION_FAILED",
    "VPM_OPS",
]
